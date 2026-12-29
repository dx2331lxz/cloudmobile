"""Run the real foreground wait and cleanup paths against a temporary Docker stub."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from .test_nas_evidence import EVENTS, KMSG, LOG
else:
    from test_nas_evidence import EVENTS, KMSG, LOG


RUN = Path(__file__).resolve().parent / "container17/desktop/run.sh"
STUB = r"""
set -Eeuo pipefail
tag=localtest
label=cloudmobile.run=$tag
ct=$(printf 'a%.0s' {1..64})
hold=$(printf 'b%.0s' {1..64})
work=work
mode=--run
ready=yes
root= holder_root= sink=
hostq=2400
mkdir "$work"
touch "$work/kmsg" "$work/stream" "$work/audit" volume
echo 2400 > hostq
stat() { echo 2:3; }
charge() { :; }
timeout() {
    if [[ $FAIL == diagnostic ]]; then echo 'max 1' > android/pids.events; fi
    return 124
}
docker() {
    case "$1" in
        wait) echo "$RESULT"; return 0 ;;
        ps)
            case "$*" in
                *name=*holder*) echo "$hold" ;;
                *name=*) echo "$ct" ;;
                *id=*) if [[ $FAIL == still-present ]]; then echo "$ct"; fi ;;
            esac ;;
        inspect)
            if [[ $* == *Config.Labels* ]]; then
                if [[ $4 == "$ct" ]]; then charge android label; else charge holder label; fi
            elif [[ $* == *State.Health* ]]; then
                charge android health
            fi
            if [[ $* == *State.Running* ]]; then
                if [[ $* == *State.Health* ]]; then
                    if [[ $FAIL == stopped ]]; then echo 'false 0 false healthy'
                    else echo 'true 77 false healthy'; fi
                    # A bare return inside the EXIT trap can restore the
                    # status from before the trap instead of the query's.
                    if [[ $FAIL == query ]]; then return 1; fi
                    return 0
                fi
                echo true
                return 0
            fi
            echo "$tag"
            if [[ $FAIL == inspect ]]; then return 1; fi ;;
        rm)
            if [[ $3 == "$ct" ]]; then name=android
            elif [[ $3 == "$hold" ]]; then name=holder
            else return 63; fi
            echo "$name" >> actions
            if [[ $FAIL == "$name" ]]; then return 1; fi
            if [[ -d $name ]]; then mv "$name" "$name.removed"; fi ;;
        volume)
            case "$2" in
                ls) if [[ -f volume ]]; then echo "$tag-binder"; fi ;;
                rm) echo volume >> actions; rm volume ;;
                *) return 64 ;;
            esac ;;
        *) return 65 ;;
    esac
}
"""


class SupervisorTests(unittest.TestCase):
    def test_namespace_and_cgroup_queries_must_succeed(self):
        source = RUN.read_text()
        helpers = source[source.index("expect() {"):source.index("here=$(")]
        probes = r"""
readlink() {
    if [[ $FAIL == shared ]]; then echo 'mnt:[12]'; else echo 'mnt:[11]'; fi
    [[ $FAIL != host-link ]]
}
inside() {
    if [[ $1 == readlink ]]; then echo 'mnt:[12]'; [[ $FAIL != inner-link ]]; return; fi
    if [[ $FAIL != both-missing ]]; then echo 30:24; fi
    [[ $FAIL != inner-stat && $FAIL != both-missing ]]
}
stat() {
    case "$FAIL" in
        empty) return 0 ;;
        both-missing) return 1 ;;
        malformed) echo bad ;;
        wrong) echo 30:25 ;;
        *) echo 30:24 ;;
    esac
    [[ $FAIL != host-stat ]]
}
private_namespace mnt
group_id=$(file_id fixture)
expect "$group_id" inside stat -Lc %d:%i fixture
"""
        for fail in ("", "shared", "host-link", "inner-link", "empty", "malformed", "host-stat",
                     "inner-stat", "both-missing", "wrong"):
            with self.subTest(fail=fail):
                result = subprocess.run(["/bin/bash", "-eu", "-c", helpers + probes],
                                        env={"PATH": "/usr/bin:/bin", "FAIL": fail},
                                        capture_output=True, text=True, timeout=5)
                self.assertEqual(result.returncode, int(bool(fail)), result.stderr)

    def simulate(self, fail="", status="0", *, check=False, boot="", counters=""):
        source = RUN.read_text()
        cleanup = source[source.index("expect() {"):source.index("here=$(")]
        cleanup += source[source.index("check_limits() {"):source.index("trap cleanup EXIT")]
        cleanup = cleanup.replace("/proc/sys/net/unix/max_dgram_qlen", "hostq")
        foreground = source[source.index('    docker wait "$ct"'):].rsplit("\nfi", 1)[0]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            calls = root / "actions"
            calls.touch()
            if check:
                foreground = """
mode=--check
checked=yes
root=android
holder_root=holder
pid=77
scope=2:3
for dir in android holder; do
    mkdir "$dir"
    echo 4 > "$dir/pids.peak"
    echo 8 > "$dir/pids.max"
    echo 8192 > "$dir/memory.peak"
    echo 'max 0' > "$dir/pids.events"
    printf 'low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\noom_group_kill 0\n' > "$dir/memory.events"
done
""" + boot + counters + """
if [[ $FAIL == vanished ]]; then mv android gone; fi
exit "$RESULT"
"""
            script = STUB + cleanup + "\ntrap cleanup EXIT\n" + foreground
            result = subprocess.run(["/bin/bash", "-c", script], cwd=root, capture_output=True,
                                    env={"PATH": "/usr/bin:/bin", "FAIL": fail, "RESULT": status},
                                    text=True, timeout=5)
            if check:
                self.assertEqual("PASS automatic desktop" in result.stdout,
                                 not fail and status == "0", result.stderr)
                if fail == "diagnostic":
                    snapshot = (root / "work/before-diagnostics.events").read_text()
                    self.assertIn("max 0", snapshot)
                    self.assertNotIn("max 1", snapshot)
                    self.assertIn("max 1", result.stdout)
                if fail in ("query", "stopped"):
                    self.assertIn("Missing final Android liveness or cgroup evidence", result.stderr)
                if boot:
                    self.assertIn("Android cgroup disappeared before cleanup", result.stderr)
                    self.assertEqual([line for line in result.stderr.splitlines()
                                      if line.startswith("Last boot sample ")], [
                        "Last boot sample (not final) tasks=506 task_max=2 memory=8192 "
                        "memory_max=7 oom=0 oom_kill=0"
                    ], result.stderr)
                self.assertFalse((root / "work/stream").exists())
            elif fail:
                self.assertIn("Cleanup incomplete", result.stderr)
                for file in ("volume", "work/stream", "work/kmsg", "work/audit"):
                    self.assertTrue((root / file).exists(), file)
            else:
                self.assertFalse((root / "work").exists(), result.stderr)
                self.assertFalse((root / "volume").exists())
            return result.returncode, calls.read_text().splitlines()

    def test_uncertain_removal_preserves_dependencies(self):
        for fault, expected in (("inspect", []), ("android", ["android"]), ("still-present", ["android"]),
                                ("holder", ["android", "holder"])):
            with self.subTest(fault=fault):
                self.assertEqual(self.simulate(fault), (1, expected))

    def test_foreground_propagates_exit_after_ordered_cleanup(self):
        for status in ("0", "37", "137", "255", "", "256", "bad"):
            with self.subTest(status=status):
                expected = int(status) if status.isdecimal() and int(status) < 256 else 1
                self.assertEqual(self.simulate(status=status), (expected, ["android", "holder", "volume"]))

    def test_health_must_still_hold_at_removal(self):
        for failure in ("vanished", "stopped", "query", ""):
            with self.subTest(failure=failure):
                self.assertEqual(self.simulate(fail=failure, check=True),
                                 (int(bool(failure)), ["android", "holder", "volume"]))

    def test_final_counters_required_for_both_groups(self):
        for group in ("android", "holder"):
            for field, values in (
                    ("pids", ("max 1", "", "max 0\nmax 1")),
                    ("memory", ("max 291\noom 0\noom_kill 0", "oom 0\noom_kill 0",
                                "max 0\noom 1\noom_kill 0", "max 0\noom 0",
                                "max 0\noom 0\noom_kill 1", "max 0\noom 0\noom_kill 0\nmax 1"))):
                for value in values:
                    with self.subTest(group=group, field=field, value=value):
                        counters = f"echo '{value}' > {group}/{field}.events\n"
                        self.assertEqual(self.simulate("events", check=True, counters=counters),
                                         (1, ["android", "holder", "volume"]))

    def test_counter_changes_during_final_queries(self):
        for group, query in (("android", "health"), ("android", "label"), ("holder", "label")):
            for file, field in (("pids", "max"), ("memory", "max"), ("memory", "oom"), ("memory", "oom_kill")):
                with self.subTest(group=group, query=query, file=file, field=field):
                    path = f"{group}/{file}.events"
                    counters = f"""
charge() {{
    if [[ $1 == {group} && $2 == {query} ]]; then
        sed 's/^{field} 0$/{field} 1/' {path} > changed && mv changed {path}
    fi
}}
"""
                    self.assertEqual(self.simulate("events", check=True, counters=counters),
                                     (1, ["android", "holder", "volume"]))

    def test_last_desktop_starts_must_match_the_binding_evidence(self):
        source = RUN.read_text()
        helpers = source[source.index("expect() {"):source.index("file_id() {")]
        helpers += source[source.index("desktop() {"):source.index("check_services() {")]
        finish = source[source.index('    inside logcat -b main'):source.index('\nelse\n    docker wait')]
        stub = r"""
here=$DESKTOP
root=.
start=$SECONDS
echo 4 > pids.current
system_user() { [[ $1 == sh ]]; }
python3() { "$PYTHON" "$@"; }
inside() {
    if [[ $1 == sh ]]; then return 0; fi
    [[ $1 == logcat ]] || return 65
    if [[ $3 == events ]]; then cat events; elif [[ $2 == -d ]]; then cat desktop; else cat boot; fi
}
"""
        app = "12-16 03:00:13.000   281   312 I ActivityManager: Start proc 440:com.android.shell/2000 for broadcast\n"
        start = "12-16 03:00:13.000   281   312 I am_proc_start: [0,440,2000,com.android.shell,broadcast,other]\n"
        bound = "12-16 03:00:13.001   281   315 I am_proc_bound: [0,440,com.android.shell]\n"
        for boot, desktop, events, count in (
                ("", "", "", 2), (app, app, start + bound, 3), (app, app, start, 0),
                ("", app, "", 0), ("", app, start, 0), (app, "", start + bound, 0),
                ("", app, start + bound, 0), (app, app + app, start + bound, 0)):
            with self.subTest(boot=boot, desktop=desktop, events=events), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "boot").write_text(LOG + boot)
                (root / "desktop").write_text(LOG + desktop)
                (root / "events").write_text(EVENTS + events)
                script = STUB + helpers + stub + 'printf "%s" "$KMSG" > "$work/kmsg"\n' + finish
                result = subprocess.run(["/bin/bash", "-c", script], cwd=tmp, capture_output=True,
                                        env={"PATH": "/usr/bin:/bin", "FAIL": "", "KMSG": KMSG,
                                             "PYTHON": sys.executable, "DESKTOP": str(RUN.parent)},
                                        text=True, timeout=5)
                self.assertEqual(result.returncode, int(not count), result.stderr)
                self.assertEqual((root / "work/boot.log").read_text(), LOG + boot)
                self.assertEqual((root / "work/desktop.log").read_text(), LOG + desktop)
                if count:
                    self.assertIn(f"Verified process bindings {count}/{count}", result.stdout)
                else:
                    self.assertNotIn("Verified process bindings", result.stdout)
                    self.assertIn("ValueError", result.stderr)

    def test_resource_failure_preserves_existing_error(self):
        counters = "printf 'max 1\\noom 0\\noom_kill 0\\n' > holder/memory.events\n"
        self.assertEqual(self.simulate("events", status="37", check=True, counters=counters),
                         (37, ["android", "holder", "volume"]))

    def test_failure_diagnostics_preserve_original_counts_and_status(self):
        self.assertEqual(self.simulate("diagnostic", status="37", check=True),
                         (37, ["android", "holder", "volume"]))

    def test_disappearing_cgroup_keeps_only_the_last_complete_boot_sample(self):
        source = RUN.read_text()
        start = source.index("while ! grep -q '^cm17-desktop ready'")
        loop = source[start:source.index("\ndone", start) + len("\ndone")]
        boot = r"""
sink=fixture
kill() { [[ $1 == -0 ]]; }
start=$SECONDS
echo 504 > android/pids.max
echo 499 > android/pids.current
echo 506 > android/pids.peak
echo 'max 2' > android/pids.events
printf 'max 7\noom 0\noom_kill 0\n' > android/memory.events
round=0
sleep() {
    round=$((round+1))
    case "$round" in
        1) echo 'max 3' > android/pids.events
           printf 'max 8\noom 1\n' > android/memory.events ;;
        2) printf 'max 8\noom 0\noom_kill 0\n' > android/memory.events
           stat() { echo 9:9; } ;;
        *) echo 'cm17-desktop ready' > work/kmsg ;;
    esac
}
""" + loop + "\nsink=\n"
        self.assertEqual(self.simulate("vanished", check=True, boot=boot),
                         (1, ["android", "holder", "volume"]))

    def test_cleanup_error_does_not_replace_android_failure(self):
        self.assertEqual(self.simulate(fail="android", status="137"), (137, ["android"]))

    def test_build_losing_create_reply_only_removes_matching_stopped_copy(self):
        source = RUN.with_name("build.sh").read_text()
        build = source[source.index("name=cm17-assemble-"):source.index("[[ $ct =~")]
        build = build.replace("$(cat /proc/sys/kernel/random/uuid)", "sample")
        stub = r"""
set -eu
runtime=fixture
id=$(printf 'a%.0s' {1..64})
docker() {
    case "$1" in
        create) exit 27 ;;
        ps) echo "$id" ;;
        inspect) echo "/cm17-assemble-sample $runtime $STATE desktop17-offline" ;;
        rm) test "$3" = "$id" && touch removed ;;
        *) return 65 ;;
    esac
}
"""
        for state in ("created", "running"):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as tmp:
                result = subprocess.run(["/bin/bash", "-c", stub + build, "test", "fixture"], cwd=tmp,
                                        capture_output=True, text=True, timeout=4,
                                        env={"PATH": "/usr/bin:/bin", "STATE": state})
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual((Path(tmp) / "removed").exists(), state == "created", result.stderr)

    def test_failed_directory_or_property_query_never_matches(self):
        for path in (RUN.with_name("boot.sh"), RUN.parents[1] / "diagnostic/nas/app_mirrors.sh"):
            source = path.read_text()
            start = source.index("expect() {")
            helper = source[start:source.index("\n}", start) + 2]
            for output in ("", "1", "cloudmobile_x86_64"):
                with self.subTest(path=path, output=output):
                    script = helper + '\nfailed() { echo "$1"; return 1; }\nexpect "$1" failed "$1"'
                    result = subprocess.run(["/bin/sh", "-eu", "-c", script, "test", output], timeout=4)
                    self.assertEqual(result.returncode, 1)
