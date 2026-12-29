"""Exercise the desktop boot helpers without running Android init or the boot sequence."""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


BOOT = Path(__file__).resolve().parent / "container17/desktop/boot.sh"
# Each pidof observation supplies exit status, stdout and /proc stat field 22.
ORIGINAL = (0, "241", 8101)
ABSENT = (1, "", 0)

STUBS = r"""
state=state
mock_seconds=0
sleep() {
    # Model a host second rolling over without a real wait.
    if [ "${CROSS_SECOND:-no}" = yes ]; then SECONDS=$((SECONDS + 1)); fi
    mock_seconds=$((mock_seconds + ${SLEEP_STEP:-1}))
}
getprop() {
    printf '%s\n' "$*" >> calls
    printf '%s' "$REPLY"
    return "$STATUS"
}
pidof() {
    local status ticks pids id
    printf '%s\n' "$*" >> calls
    # Each command substitution consumes one row from the same input pipe.
    read -r status ticks pids || return 2
    if [ "$status" -eq 0 ] && [ -n "${PIDOF_RETURN_AT:-}" ]; then
        echo "$PIDOF_RETURN_AT" >clock
    fi
    for id in $pids; do
        [ -d "proc/$id" ] || continue
        printf '%s (zygote) S 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 %s 23 24\n' \
            "$id" "$ticks" > "proc/$id/stat"
    done
    if [ -n "$pids" ]; then printf '%s\n' "$pids"; fi
    return "$status"
}
"""


class NasBootTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = BOOT.read_text()
        # Support both single-line and multiline definitions. Never source boot.sh.
        functions = re.findall(r"^(?:prop|bound_pid|remember)\(\) \{(?:[^\n]*\}|\n.*?^\})$",
                               source, re.MULTILINE | re.DOTALL)
        if len(functions) != 3:
            raise AssertionError("Expected prop, bound_pid and remember in boot.sh")
        cls.helpers = "\n".join(functions).replace("/proc/", "./proc/")
        # Bash's SECONDS advances with wall time even when sleep is stubbed.
        cls.helpers = re.sub(r"\bSECONDS\b", "mock_seconds", cls.helpers)

    def invoke(self, command, *, samples=(), target="zygote", **env):
        self.assertNotRegex(self.helpers, r"(?<!\.)/(proc|dev|sys)\b")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for directory in ("state", "proc/241", "proc/622", "bin"):
                (root / directory).mkdir(parents=True)
            (root / "bin/awk").symlink_to(shutil.which("awk", path="/usr/bin:/bin"))
            rows = "".join(f"{status} {ticks} {pids}\n" for status, pids, ticks in samples)
            result = subprocess.run(["/bin/bash", "-eu", "-c", STUBS + self.helpers + "\n" + command],
                                    cwd=root, env={"PATH": "./bin", "LC_ALL": "C", **env},
                                    input=rows, text=True, capture_output=True, timeout=3)
            self.assertNotIn(result.returncode, (126, 127), result.stderr)
            record = root / "state" / target
            calls = (root / "calls").read_text().splitlines()
            return result, calls, record.read_text() if record.exists() else None

    def test_boot_resource_limits_are_checked_before_zygote(self):
        source = BOOT.read_text().split("start_service zygote_secondary", 1)[0]
        prefix = "persist.sys.activity_manager_native_boot.bcast_"
        keys = [prefix + key for key in ("max_running_process_queues",
                                         "extra_running_urgent_process_queues")]
        keys.append("dalvik.vm.foreground-heap-growth-multiplier")
        settings = "\n".join(line for line in source.splitlines()
                             if line.startswith(("setprop ", "prop ")) and line.split()[1] in keys)
        stubs = r"""
setprop() { echo "$2" > "$1"; }
getprop() {
    read -r value < "$1"
    if [ "$1" = "$MISMATCH" ]; then echo 2; else echo "$value"; fi
}
"""
        for mismatch in ("", *keys):
            with self.subTest(mismatch=mismatch), tempfile.TemporaryDirectory() as tmp:
                result = subprocess.run(["/bin/bash", "-eu", "-c", self.helpers + stubs + settings],
                                        cwd=tmp, env={"MISMATCH": mismatch}, timeout=3)
                self.assertEqual(result.returncode, int(bool(mismatch)))
                if not mismatch:
                    self.assertEqual([(Path(tmp) / key).read_text().strip()
                                      for key in keys if (Path(tmp) / key).exists()], ["1", "0", "0.1"])

    def test_reclaim_is_scoped_to_boot_and_must_finish(self):
        source = BOOT.read_text()
        steps = ('expect "$scope" stat -c %d:%i /sys/fs/cgroup',
                 '/system/bin/cm17-boot-cache "$scope" &', 'cache_pid=$!',
                 'wait_for 10 test -f "$state/cache.running"', 'start_service zygote_secondary',
                 'echo "cm17-desktop home_cs=$now"', 'touch "$state/cache.stop"',
                 'wait "$cache_pid"', 'touch "$state/ready"')
        offsets = [source.find(step) for step in steps]
        self.assertNotIn(-1, offsets)
        self.assertEqual(offsets, sorted(offsets))
        self.assertNotIn('advise_boot_cache', source)

    def test_restore_needs_headroom_before_enabling_packages(self):
        source = BOOT.read_text()
        block = re.search(r"^restore_ready\(\) \{\n.*?^\}$", source, re.M | re.S)
        self.assertIsNotNone(block)
        helper = block.group().replace("/sys/fs/cgroup/", "./")
        self.assertNotIn("/sys/", helper)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pids.events").write_text("max 0\n")
            for current, limit, ready in (("472", "504", True), ("473", "504", False),
                                          ("504", "504", False), ("410", "430", False),
                                          ("410", "max", False), ("", "504", False),
                                          ("0", "504", False), ("42x", "504", False)):
                with self.subTest(current=current, limit=limit):
                    (root / "pids.current").write_text(current + "\n")
                    (root / "pids.max").write_text(limit + "\n")
                    result = subprocess.run(["/bin/bash", "-eu", "-c", helper +
                                             "\nif restore_ready 32; then exit 0; else exit 1; fi"],
                                            cwd=root, capture_output=True, text=True, timeout=3)
                    self.assertEqual(result.returncode, 0 if ready else 1, result.stderr)

    def restore(self, fault=""):
        source = BOOT.read_text()
        # Run both restore loops and the real wait for the launcher signal.
        start = source.index("package_listed() {")
        end = source.index("wait_for 30 prop init.svc.bootanim stopped", start)
        foreground = source.index("phase=foreground", end)
        wake = source.index("cmd settings --user 0 put", foreground)
        clock = source[source.index("read_clock() {"):source.index("check_foreground_processes() {")]
        block = (source[start:end] + clock + source[foreground:wake]).replace("/sys/fs/cgroup/", "./")
        block = block.replace("</proc/uptime", "<uptime")
        self.assertNotRegex(block, r"/(proc|sys|dev|system|data)/")
        wait = source[source.index("wait_for() {"):source.index("prop() {")]
        mocks = r"""
unset SECONDS
SECONDS=0
enabled=0
welcome=no
focused=no
setprop() {
    test "$*" = "ctl.start cm17-welcome"
    echo "welcome $enabled"
    welcome_start=$SECONDS
    echo "$SECONDS.00 0.00" >uptime
    welcome=yes
}
getprop() {
    test "$1" = cm17.desktop.deadline || return 1
    echo "$(((welcome_start + 60) * 100))"
}
prop() {
    if [ "$1" = cm17.desktop.focus ]; then
        test "$welcome:$2" = yes:launcher || exit 64
        test "$fault" != focus || return 1
        if [ "$fault" = slow ] && [ "$((SECONDS - welcome_start))" -lt 44 ]; then return 1; fi
        echo "launcher $enabled"
        focused=yes
        return 0
    fi
    test "$1" = sys.boot_completed || return 1
    if [ -z "$2" ]; then test "$fault" != completed; else test "$2" = 1; fi
}
check_foreground_processes() {
    test "$focused" = yes
    echo "identity $enabled"
    test "$fault" != "identity$enabled"
}
sleep() {
    if [ "$1" = .4 ]; then
        SECONDS=$((SECONDS + 1))
        echo "$SECONDS.00 0.00" >uptime
        return
    fi
    if [ "$SECONDS" = 0 ]; then test "$1" = 15; SECONDS=15
    else test "$1" = 1; SECONDS=$((SECONDS + 1)); fi
    echo "$SECONDS.00 0.00" >uptime
    if [ "$enabled" -gt 0 ]; then
        elapsed=$((SECONDS - previous))
        case "$fault:$enabled:$elapsed" in
            pressure:3:*|media_pressure:6:*|late:7:*) echo 501 >pids.current ;;
            contacts:4:*) echo 455 >pids.current ;;
            cumulative:*:[1-9]|cumulative:*:10) echo 501 >pids.current ;;
            drain:[2-4]:*) echo 440 >pids.current ;;
            drain:1:[1-9]|drain:1:1[01]|drain:[5-7]:[1-9]) echo 501 >pids.current ;;
            unstable:3:*[13579]) echo 472 >pids.current ;;
            unstable:3:*) echo 473 >pids.current ;;
            event:7:*) echo 'max 1' >pids.events ;;
            bad:2:*) echo 'max ?' >pids.events ;;
            *:*:1) echo 473 >pids.current ;;
            *) echo 440 >pids.current ;;
        esac
    fi
}
cmd() {
    case "$*" in
        'package disable-user --user 0 '*)
            echo "$5" >>disabled
            test "$fault" != disable ;;
        'package list packages --user 0 -d '*)
            if [ "$fault:$enabled" = early:6 ]; then return 0; fi
            if [ "$fault:$enabled" = race:5 ]; then echo 473 >pids.current; fi
            while read -r name; do echo "package:$name"; done <disabled
            test "$fault" != missing ;;
        'package enable --user 0 '*)
            enabled=$((enabled + 1))
            previous=$SECONDS
            echo "$SECONDS $5" >>calls
            case "$fault:$enabled" in
                drain:[2-4]) echo 440 >pids.current ;;
                *) echo 501 >pids.current ;;
            esac
            case "$fault:$enabled" in command:2|media:6) return 1 ;; esac ;;
        'package list packages --user 0 -e'*)
            while read -r time name; do
                if [ "$fault:$enabled" = stale:2 ]; then echo "package:$name.extra"
                else echo "package:$name"; fi
            done <calls
            case "$fault:$enabled" in readback:2|picker:7) return 1 ;; esac ;;
        *) exit 64 ;;
    esac
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "grep").symlink_to(shutil.which("grep", path="/usr/bin:/bin"))
            (root / "pids.max").write_text("504\n")
            (root / "pids.current").write_text("440\n")
            (root / "pids.events").write_text("max 0\n")
            (root / "calls").touch()
            script = mocks + wait + block + '\necho "done $SECONDS"'
            run = subprocess.run(["/bin/bash", "-eu", "-c", script],
                                 cwd=root, env={"PATH": ".", "LC_ALL": "C", "fault": fault},
                                 capture_output=True, text=True, timeout=3)
            calls = (root / "calls").read_text().splitlines()
            if run.returncode == 0:
                disabled = (root / "disabled").read_text().splitlines()
                self.assertCountEqual(disabled, [line.split()[1] for line in calls] + [
                    "com.android.inputmethod.latin", "com.android.cellbroadcastreceiver", "com.android.nfc",
                    "android.ext.services", "com.android.keychain"])
            self.assertNotIn(run.returncode, (126, 127), run.stderr)
            return run, [(int(t), name) for t, name in (line.split() for line in calls)]

    def test_staggered_restore_waits_between_packages_and_before_wake(self):
        run, calls = self.restore()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual([name for _, name in calls], [
            "com.android.documentsui", "com.android.managedprovisioning", "com.android.providers.calendar",
            "com.android.settings", "com.android.providers.contacts", "com.android.providers.media.module",
            "com.android.photopicker"])
        events = [line for line in run.stdout.splitlines() if line.startswith(("welcome", "launcher", "identity"))]
        self.assertEqual(events, ["welcome 5", "launcher 5", "identity 5", "identity 7"])
        times = [t for t, _ in calls] + [int(run.stdout.splitlines()[-1].split()[-1])]
        self.assertGreaterEqual(times[0], 16)
        self.assertTrue(all(b - a >= 3 for a, b in zip(times, times[1:])), times)

    def test_restore_allows_separate_provider_bursts_before_waking(self):
        # Independent bursts from contacts, media and the picker span both windows.
        run, calls = self.restore("drain")
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertEqual(len(calls), 7)
        self.assertEqual(calls[1][0] - calls[0][0], 13)
        self.assertEqual([t for t, _ in calls[4:]], [32, 44, 55])
        self.assertIn("done 66", run.stdout)

    def test_delayed_restore_requires_launcher_and_original_processes(self):
        slow, calls = self.restore("slow")
        self.assertEqual(slow.returncode, 0, slow.stdout + slow.stderr)
        self.assertEqual(calls[5][0], 76)  # Past the first window's deadline at 75.
        for fault, count in (("focus", 5), ("identity5", 5), ("race", 5), ("media", 6),
                             ("media_pressure", 6), ("picker", 7), ("identity7", 7)):
            with self.subTest(fault=fault):
                run, calls = self.restore(fault)
                self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
                self.assertEqual(len(calls), count)
                self.assertNotIn("done ", run.stdout)
                if fault == "focus":
                    self.assertIn("timeout prop cm17.desktop.focus launcher", run.stdout)

    def test_staggered_restore_aborts_on_pressure_or_failed_enable(self):
        for fault, count in (("disable", 0), ("missing", 0), ("pressure", 3), ("unstable", 3),
                             ("contacts", 4), ("event", 7), ("late", 7), ("bad", 2),
                             ("completed", 0), ("early", 6), ("cumulative", 5),
                             ("command", 2), ("stale", 2), ("readback", 2)):
            with self.subTest(fault=fault):
                run, calls = self.restore(fault)
                self.assertNotEqual(run.returncode, 0, run.stdout)
                self.assertEqual(len(calls), count)
                self.assertNotIn("done ", run.stdout)

    def test_prop_requires_success_and_exact_value(self):
        # In a condition (as in wait_for), errexit cannot enforce getprop's status.
        for status, reply, expected, accepted in (
            (0, "1", "1", True), (0, "", "", True), (0, "0", "1", False),
            (1, "1", "1", False), (1, "", "", False), (1, "", "1", False), (2, "1", "", False),
        ):
            with self.subTest(status=status, reply=reply, expected=expected):
                result, calls, _ = self.invoke(
                    'if prop sys.boot_completed "$EXPECTED"; then exit 0; else exit 1; fi',
                    STATUS=str(status), REPLY=reply, EXPECTED=expected)
                self.assertEqual(calls, ["sys.boot_completed"])
                self.assertEqual(result.returncode, 0 if accepted else 1, result.stderr)

    def check_remember(self, *samples, expected=None):
        result, calls, record = self.invoke("remember zygote 45", samples=samples)
        if expected is not None:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(record, expected + "\n")
        else:
            self.assertGreater(result.returncode, 0, result.stdout)
            self.assertIsNone(record, "Unconfirmed identity was published")
        self.assertEqual(calls, ["zygote"] * len(samples))

    def test_non_desktop_pidof_keeps_existing_retry_policy(self):
        # Without an app binding, only a failed lookup checks the wait budget.
        script = r"""
remember "$PROCESS" "$LIMIT"
test "$mock_seconds" -eq "$SLEEP_STEP"
"""
        for name, limit in (("zygote", 45), ("zygote64", 45), ("system_server", 60)):
            for wake in (limit - 1, limit, limit + 1):
                with self.subTest(process=name, wake=wake):
                    result, calls, record = self.invoke(
                        script, samples=(ABSENT, ORIGINAL, ORIGINAL), target=name,
                        PROCESS=name, LIMIT=str(limit), SLEEP_STEP=str(wake))
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(calls, [name] * 3)
                    self.assertEqual(record, "241:8101\n")
                    self.assertEqual(result.stdout, f"cm17-desktop identity {name} 241:8101\n")

    def test_desktop_pidof_shares_binding_deadline(self):
        # pidof runs in a subshell. A file lets it advance the parent's clock
        # before the lookup returns, without waiting for a host second to tick.
        self.helpers = re.sub(r"\$?\bmock_seconds\b", "$(<clock)", self.helpers)
        script = r"""
server=601
echo 0 >clock
logcat() {
    echo "events@$(<clock)" >>calls
    echo "$START"
    if [ "$(<clock)" -ge "$BIND" ]; then echo "$BOUND"; fi
}
sleep() {
    case "$1" in
        .1) echo "$BIND" >clock ;;
        .4) echo "$RETRY" >clock ;;
        *) exit 64 ;;
    esac
}
remember "$APP" 90
"""
        for app in ("com.android.systemui", "com.android.launcher3"):
            prefix = "12-28 18:05:22.051   601   660 I am_proc_"
            start = prefix + f"start: [0,241,10070,{app},bound-service,other]"
            bound = prefix + f"bound: [0,241,{app}]"
            # Binding, retry wakeup, first successful response, expected pidof calls, success.
            for bind, retry, returned, count, ok in (
                    (0, None, 0, 2, True),
                    (89, None, 89, 2, True),
                    (89, None, 90, 1, False),
                    (89, None, 91, 1, False),
                    (88, 89, 89, 3, True),
                    (89, 90, 90, 1, False),
                    (89, 91, 91, 1, False),
                    (88, 89, 90, 2, False),
                    (88, 89, 91, 2, False),
                    (90, None, 90, 0, False),
                    (91, None, 91, 0, False)):
                with self.subTest(app=app, bind=bind, retry=retry, returned=returned):
                    samples = (ORIGINAL, ORIGINAL) if retry is None else (ABSENT, ORIGINAL, ORIGINAL)
                    result, calls, record = self.invoke(
                        script, samples=samples, target=app, APP=app, START=start, BOUND=bound,
                        BIND=str(bind), RETRY=str(retry), PIDOF_RETURN_AT=str(returned))
                    events = ["events@0"] + ([f"events@{bind}"] if bind else [])
                    self.assertEqual(result.returncode, 0 if ok else 1, result.stdout + result.stderr)
                    self.assertEqual(calls, events + [app] * count)
                    self.assertEqual(record, "241:8101\n" if ok else None)
                    self.assertEqual(result.stdout, f"cm17-desktop identity {app} 241:8101\n" if ok else "")

    def test_remember_confirms_first_success_with_or_without_initial_miss(self):
        with self.subTest(initial="present"):
            self.check_remember(ORIGINAL, ORIGINAL, expected="241:8101")
        with self.subTest(initial="absent"):
            found = (0, "622", 9275)
            self.check_remember(ABSENT, found, found, expected="622:9275")

    def test_remember_rejects_invalid_first_lookup_without_retry(self):
        for first in ((0, "241 622", 8101), (1, "241", 8101), (2, "", 0), (0, "", 0), (0, "0", 0)):
            with self.subTest(first=first):
                self.check_remember(first)

    def test_first_app_identity_requires_original_server_binding(self):
        for name in ("com.android.systemui", "com.android.launcher3"):
            prefix = "12-28 18:05:22.051   601   660 I am_proc_"
            start = prefix + f"start: [0,241,10070,{name},bound-service,other]"
            bound = prefix + f"bound: [0,241,{name}]"
            events = start + "\n" + bound
            script = r"""
server=601
logcat() {
    test "$*" = "-b events -d -v threadtime --pid=601 -s am_proc_start:I am_proc_bound:I *:S" || return 2
    echo events >> calls
    if [ "$DELAY" = yes ] && [ ! -e delayed ]; then
        echo yes >delayed
        printf '%s\n' "$START"
    else
        printf '%s\n' "$EVENTS"
    fi
    return "$RC"
}
remember "$APP" 2
"""
            # Only the simulated delay counts, even when the host clock ticks during a retry.
            with self.subTest(app=name, retry_across_host_second=True):
                result, calls, record = self.invoke(
                    script, samples=(ABSENT, ORIGINAL, ORIGINAL), target=name, EVENTS=events, APP=name,
                    START=start, DELAY="no", RC="0", CROSS_SECOND="yes")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(calls, ["events", name, name, name])
                self.assertEqual(record, "241:8101\n")

            # The second poll has a valid binding. Only simulated time counts against the budget.
            for step, cross_second, ok in ((1, "no", True), (1, "yes", True),
                                           (2, "no", False), (3, "no", False)):
                with self.subTest(app=name, step=step, cross_second=cross_second):
                    result, calls, record = self.invoke(
                        script, samples=(ORIGINAL, ORIGINAL), target=name, EVENTS=events, APP=name,
                        START=start, DELAY="yes", RC="0", SLEEP_STEP=str(step), CROSS_SECOND=cross_second)
                    self.assertEqual(result.returncode, 0 if ok else 1, result.stderr)
                    self.assertEqual(calls, ["events", "events"] + ([name, name] if ok else []))
                    self.assertEqual(record, "241:8101\n" if ok else None)

            # A replacement must be rejected on the first lookup even if it stays alive.
            replaced = (0, "622", 9275)
            for samples, lookups, ok in (
                    ((ORIGINAL, ORIGINAL), 2, True),
                    ((ABSENT, ORIGINAL, ORIGINAL), 3, True),
                    ((replaced, replaced), 1, False),
                    ((ORIGINAL, ABSENT), 2, False)):
                with self.subTest(app=name, samples=samples):
                    result, calls, record = self.invoke(
                        script, samples=samples, target=name, EVENTS=events, APP=name,
                        START=start, DELAY="no", RC="0")
                    self.assertEqual(result.returncode, 0 if ok else 1, result.stderr)
                    self.assertEqual(calls, ["events"] + [name] * lookups)
                    self.assertEqual(record, "241:8101\n" if ok else None)

            # Invalid events fail immediately. Missing events are polled at seconds 0, 1 and 2.
            wrong_start = start.replace("[0,", "[1,")
            wrong_bound = bound.replace("[0,", "[1,")
            for lines, rc, polls in (
                    (events, "1", 1),
                    (start, "0", 3),
                    (events.replace("601 ", "602 "), "0", 3),
                    (events.replace(name, name + ".other"), "0", 3),
                    (bound, "0", 1),
                    (bound + "\n" + start, "0", 1),
                    (wrong_start + "\n" + bound, "0", 1),
                    (start + "\n" + wrong_bound, "0", 1),
                    (wrong_start + "\n" + wrong_bound, "0", 1),
                    (events + "\n" + start, "0", 1),
                    (events + "\n" + bound, "0", 1),
                    (start + "\n" + bound.replace("241", "242"), "0", 1)):
                with self.subTest(app=name, lines=lines, rc=rc):
                    result, calls, record = self.invoke(
                        script, samples=(ORIGINAL, ORIGINAL), target=name, EVENTS=lines, APP=name,
                        START=start, DELAY="no", RC=rc)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertEqual(calls, ["events"] * polls)
                    self.assertIsNone(record)

    def test_remember_never_adopts_a_replacement(self):
        for second in ((0, "622", 8101), (0, "241", 8102), (0, "241 622", 8101),
                       (1, "241", 8101), ABSENT):
            with self.subTest(second=second):
                self.check_remember(ORIGINAL, second)


if __name__ == "__main__":
    unittest.main()
