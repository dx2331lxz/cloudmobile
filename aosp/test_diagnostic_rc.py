"""Offline regression tests for Android 17 diagnostic init overlays."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from container17.diagnostic.prepare_rc import (
    init_rc, logd_rc, odsign_rc, offline_triggers, service_caps, zygote_rc,
)
from container17.diagnostic import prepare_rc


INIT = """# Cgroups are mounted right before early-init
    start ueventd
    exec_start apexd-bootstrap
    perform_apex_config
    mount binder binder /dev/binderfs stats=global
    mkdir /mnt/secure 0700
    write /proc/sys/kernel/panic_on_oops 1
    start logd
    start servicemanager
# Healthd can trigger a full boot
    setprop apexd.status ""
    restart apexd
    wait_for_prop apexd.status activated
    exec_start apexd-snapshotde
    start logd-reinit
"""

LOGD = """service logd /system/bin/logd
    socket logd stream 0666 logd logd
    socket logdr seqpacket 0666 logd logd
    socket logdw dgram+passcred 0222 logd logd
    file /proc/kmsg r
    file /dev/kmsg w
    user logd
    capabilities SYSLOG AUDIT_CONTROL
    onrestart setprop logd.ready false

service logd-reinit /system/bin/logd --reinit
    disabled

# Limit SELinux denial generation, defaulting to 5/second
service logd-auditctl /system/bin/auditctl -r ${persist.logd.audit.rate:-5}
    oneshot
    disabled
    user logd
    group logd
    capabilities AUDIT_CONTROL

on fs
    chmod 0644 /dev/event-log-tags

on property:sys.boot_completed=1
    start logd-auditctl

on property:persist.logd.audit.rate=*
    start logd-auditctl
"""


class DiagnosticRcTests(unittest.TestCase):
    def test_zygote_pair_stages_only_the_default_user_view(self):
        dirs = ("", "/0", "/0/self", "/0/emulated", "/0/emulated/0")
        layout = "".join(f"    mkdir /mnt/user{d} 0755 root root\n" for d in dirs)
        storage = "    mount none /mnt/user/0 /storage bind rec\n    mount none none /storage slave rec\n"
        source = layout + "    mkdir /mnt/runtime 0700 root root\n    trigger boot\n" + storage
        self.assertEqual(prepare_rc.user_storage(source), layout + storage)
        for bad in (source.replace("0755", "0777"), source + storage,
                    source.replace("slave", "shared"), source.replace("/mnt/user ", "/mnt/users ")):
            with self.assertRaises(ValueError):
                prepare_rc.user_storage(bad)

    def test_controls_only_set_one_property_on_matching_service(self):
        script = Path(__file__).resolve().parent / "container17/diagnostic/service_probe.sh"
        mock = """
            source "$1"
            isolated=$2
            log=$4/fixture
            require_empty() { [[ ! -e "$log.$1" ]]; }
            inside() {
                case "$1" in
                    setprop) echo "$2=$3"; echo "$3" > "$log.$2" ;;
                    getprop) cat "$log.$2" ;;
                    *) return 3 ;;
                esac
            }
            configure_service_control "$3"
        """
        for name, mode, prop in (("zygote", "zygote-no-gl-preload", "ro.zygote.disable_gl_preload"),
                                 ("zygote", "zygote-pair", "ro.zygote.disable_gl_preload"),
                                 ("lmkd", "lmkd-delay", "ro.lmk.delay_monitors_until_boot")):
            for target in (name, "zygote_secondary", "surfaceflinger"):
                with TemporaryDirectory() as directory:
                    result = subprocess.run(["bash", "-eu", "-c", mock, "test", str(script), target,
                                             mode, directory], text=True, capture_output=True)
                    self.assertEqual(result.returncode, 0 if target == name else 2, result.stderr)
                    self.assertEqual(result.stdout, f"{prop}=true\n" if target == name else "")

    def test_admin_capability_is_opt_in_for_zygote_pair_only(self):
        script = Path(__file__).resolve().parent / "container17/diagnostic/service_probe.sh"
        for mode, bound, expected in (
                ("zygote-pair", "00000000a02405fb", 0),
                ("zygote-pair", "00000000a00405fb", 1),
                ("zygote-pair", "00000000a0a405fb", 1),
                ("zygote-pair", "00000010a02405fb", 1),
                ("zygote-pair-input", "00000010a02405fb", 0),
                ("zygote-pair-input", "00000000a02405fb", 1),
                ("zygote-pair-input", "00000018a02405fb", 1),
                ("zygote-pair-input", "00000010a00405fb", 1),
                ("zygote", "00000010a00405fb", 1),
                ("zygote", "00000000a00405fb", 0),
                ("zygote-no-gl-preload", "00000000a02405fb", 1),
                ("zygote_secondary", "00000000a02405fb", 1),
                ("lmkd-delay", "00000000a02405fb", 1),
                ("surfaceflinger", "invalid", 1)):
            with self.subTest(mode=mode, bound=bound):
                result = subprocess.run(["bash", "-eu", "-c", 'source "$1"; check_service_bound "$2" "$3"',
                                         "test", str(script), mode, bound], text=True, capture_output=True)
                self.assertEqual(result.returncode, expected, result.stderr)

    def test_service_snapshot_restricts_logs_to_observed_process(self):
        script = Path(__file__).resolve().parent / "container17/diagnostic/service_probe.sh"
        mock = """
            source "$1"
            isolated=surfaceflinger
            log=$2
            inside() {
                case "$1" in
                    logcat)
                        [[ " $* " == *" --pid=623 "* && " $* " == *" *:V "* ]] || return 3
                        cat ;;
                    getprop) echo restarting ;;
                    *) return 4 ;;
                esac
            }
            service_snapshot "$3"
        """
        with TemporaryDirectory() as directory:
            log = Path(directory) / "service"
            sample = "12-15 14:31:16.111  623  630 F libEGL  : fatal\n"
            for pid, data, expected in (("623", sample, 0), ("0", sample, 2),
                                        ("623", sample.replace("623", "6230"), 1),
                                        ("623", sample + sample.replace("623", "624"), 1)):
                result = subprocess.run(["bash", "-eu", "-c", mock, "test", str(script), str(log), pid],
                                        input=data, text=True, capture_output=True)
                self.assertEqual(result.returncode, expected, result.stderr)
                if not expected:
                    self.assertEqual(log.with_suffix(".target").read_text(), sample)
                    self.assertEqual(log.with_suffix(".target-state").read_text(), "restarting\n")

    def test_isolated_daemons_only_reduce_capabilities(self):
        for name, uid, before, after, tail in (
                ("lmkd", "lmkd", " DAC_OVERRIDE KILL IPC_LOCK SYS_NICE SYS_RESOURCE",
                 " DAC_OVERRIDE KILL", "critical"),
                ("surfaceflinger", "system", " SYS_NICE", "", "onrestart restart --only-if-running zygote")):
            rc = (f"service {name} /system/bin/{name}\n    user {uid}\n"
                  f"    capabilities{before}\n    {tail}\n")
            self.assertEqual(service_caps(rc, name), rc.replace(before, after))
            for bad in (rc + rc, rc + "    capabilities\n", rc.replace(before, " SYS_ADMIN"),
                        rc.replace(f"user {uid}", "user root"), rc.replace(tail, "oneshot")):
                with self.assertRaises(ValueError):
                    service_caps(bad, name)

    def test_offline_preserves_zygote_trigger_and_wait(self):
        entry = ("on late-init\n    trigger post-fs-data\n    trigger load-bpf-programs\n"
                 "    trigger zygote-start\non zygote-start\n    wait_for_prop odsign.verification.done 1\n"
                 "    start zygote\non zygote-start && property:ro.zygote=zygote64_32\n"
                 "    start zygote_secondary\n")
        rule = "    trigger load-bpf-programs\n"
        self.assertEqual(offline_triggers(entry), entry.replace(rule, ""))
        for bad in (entry.replace(rule, ""), entry + rule, entry.replace("zygote-start", "boot"),
                    entry.replace("post-fs-data", "late-fs"), entry + "    setprop bpf.progs_loaded 1\n",
                    entry + "    start netd\n"):
            with self.assertRaises(ValueError):
                offline_triggers(bad)

    def test_zygote_priority_and_offline_restart(self):
        primary = ("service zygote /system/bin/app_process64 -Xzygote /system/bin --zygote "
                   "--start-system-server --socket-name=zygote\n    priority -20\n"
                   "    onrestart restart netd\n    onrestart restart media\n")
        secondary = ("service zygote_secondary /system/bin/app_process32 -Xzygote /system/bin --zygote "
                     "--socket-name=zygote_secondary --enable-lazy-preload\n    priority -20\n"
                     "    onrestart restart zygote\n")
        self.assertEqual(zygote_rc(primary, False), primary.replace("    priority -20\n", "").replace(
            "restart netd", "restart --only-if-running netd"))
        self.assertEqual(zygote_rc(secondary, True), secondary.replace("    priority -20\n", ""))
        for bad in (primary.replace("-20", "-19"), primary + "    priority -20\n", secondary,
                    primary + "    priority 0\n", primary.replace("netd", "netd2"),
                    primary.replace("app_process64", "other"), primary.replace("zygote ", "other ")):
            with self.assertRaises(ValueError):
                zygote_rc(bad, False)

    def test_odsign_only_drops_the_declared_capability(self):
        rc = ("service odsign /system/bin/odsign\n    class core\n    user root\n"
              "    group system\n    disabled # conditional\n    capabilities SYS_NICE\n")
        self.assertEqual(odsign_rc(rc), rc.replace(" SYS_NICE", ""))
        for changed in (rc.replace("SYS_NICE", "SYS_ADMIN"), rc + rc, rc.replace("root", "shell"),
                        rc + "    capabilities SYS_ADMIN\n", rc + "    onrestart start other\n"):
            with self.assertRaises(ValueError):
                odsign_rc(changed)

    def test_logging_flags_precede_daemon_without_setting_ready(self):
        rc = init_rc(INIT)
        self.assertEqual(rc.count("    start logd\n"), 1)
        for name in ("ro.logd.kernel", "ro.logd.auditd"):
            rule = f"    setprop {name} false\n"
            self.assertEqual(rc.count(rule), 1)
            self.assertLess(rc.index(rule), rc.index("    start logd\n"))
        self.assertIn("    start logd-reinit\n", rc)
        self.assertNotIn("setprop logd.ready", rc)

    def test_userspace_sockets_restart_and_file_rules_survive(self):
        rc = logd_rc(LOGD)
        for line in LOGD.splitlines():
            if line.strip().startswith(("socket ", "file /dev/", "user ", "onrestart ",
                                        "service logd ", "service logd-reinit ", "chmod ")):
                self.assertIn(line, rc.splitlines())
        for forbidden in ("auditctl", "/proc/kmsg", "capabilities ", "setprop logd.ready true"):
            self.assertNotIn(forbidden, rc)

    def test_unexpected_kernel_logging_rules_fail_closed(self):
        for changed in (LOGD.replace("SYSLOG AUDIT_CONTROL", "SYSLOG"),
                        LOGD + "    start logd-auditctl\n", LOGD + "    file /proc/kmsg r\n"):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                logd_rc(changed)
