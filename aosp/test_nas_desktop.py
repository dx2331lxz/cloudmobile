"""Offline checks for one desktop snapshot. Process continuity is checked separately."""

from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest


HEALTH = Path(__file__).resolve().parent / "container17/desktop/health.sh"
PROCESSES = ("zygote", "zygote64", "system_server", "com.android.systemui", "com.android.launcher3")

# J52a desktop observations from dumpsys user and dumpsys window.
USERS = "  Started users state: [0=RUNNING_UNLOCKED]"
HOME = "com.android.launcher3/com.android.launcher3.uioverrides.QuickstepLauncher"
FOCUS = f"  mCurrentFocus=Window{{1c2c797 u0 {HOME}}}"
APP = f"  mFocusedApp=ActivityRecord{{7bd54 u0 {HOME} t2}}"
READY = {
    "getprop sys.boot_completed": "1",
    "getprop init.svc.bootanim": "stopped",
    "getprop service.bootanim.exit": "1",
    **{f"pidof {name}": str(pid) for pid, name in enumerate(PROCESSES, 201)},
    "dumpsys user": USERS,
    "dumpsys window": FOCUS,
}


class NasDesktopTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(HEALTH.is_file(), f"Missing desktop health script: {HEALTH}")
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        # Record attempts to change state even if the script ignores the exit code.
        for name in ("getprop", "pidof", "dumpsys", "id", "setprop", "cmd", "input", "am", "wm", "settings"):
            (self.work / name).symlink_to("android")

    def check_health(self, query=None, output=None, *, failed=False, ready=False):
        replies = READY.copy()
        if output is not None:
            replies[query] = output
        cases = "\n".join(f"  {shlex.quote(key)}) value={shlex.quote(value)} ;;"
                          for key, value in replies.items())
        stub = self.work / "android"
        stub.write_text(f"""#!/bin/sh
query="${{0##*/}} $*"
printf '%s\\n' "$query" >> "$TRACE"
case "$query" in
  'id -u') echo 1000; exit 0 ;;
{cases}
  *) exit 64 ;;
esac
printf '%s\\n' "$value"
[ "$query" != "$FAIL" ]
""")
        stub.chmod(0o700)
        trace = self.work / "calls"
        trace.write_text("")
        env = {"PATH": f"{self.work}:/bin:/usr/bin", "TRACE": str(trace), "FAIL": query if failed else ""}
        result = subprocess.run(["/bin/sh", HEALTH], cwd=self.work, env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=5)
        calls = set(trace.read_text().splitlines()) - {"id -u"}
        self.assertSetEqual(calls - READY.keys(), set(), "Unexpected Android command")
        if ready:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertSetEqual(calls, set(READY))
        else:
            self.assertIn(query, calls, result.stderr)
            self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_j52a_desktop(self):
        self.check_health(ready=True)
        self.check_health("dumpsys user", f"Users:\n{USERS}\n  Current user: 0", ready=True)
        self.check_health("dumpsys window", FOCUS.replace("1c2c797", "af20") + "\n" + APP, ready=True)

    def test_all_boot_properties_required(self):
        for prop, value in (("sys.boot_completed", "0"), ("init.svc.bootanim", "running"),
                            ("service.bootanim.exit", "0")):
            with self.subTest(prop=prop):
                self.check_health(f"getprop {prop}", value)

    def test_single_live_pid_per_process(self):
        for name in PROCESSES:
            for output in ("", "311 312", "311x", "0"):
                with self.subTest(process=name, output=output):
                    self.check_health(f"pidof {name}", output)

    def test_started_user_zero_must_be_unlocked(self):
        for output in ("  Started users state: [10=RUNNING_UNLOCKED]",
                       "  Started users state: [0=RUNNING_LOCKED, 10=RUNNING_UNLOCKED]",
                       "  Started users state: [0=RUNNING_UNLOCKING]",
                       "  Started users state: [0=RUNNING_UNLOCKED_OTHER]",
                       "  Other state: [0=RUNNING_UNLOCKED]",
                       "  UserInfo{0:Owner:13} serialNo=0\n    State: RUNNING_UNLOCKED"):
            with self.subTest(output=output):
                self.check_health("dumpsys user", output)

    def test_only_current_user_zero_quickstep_window_counts(self):
        for output in (APP, "  mCurrentFocus=null\n" + APP,
                       "  mCurrentFocus=Window{42ab u0 NotificationShade}\n" + APP,
                       FOCUS.replace("mCurrentFocus", "mLastFocus"), FOCUS.replace("u0 ", "u10 "),
                       FOCUS.replace("QuickstepLauncher", "QuickstepLauncherOther"),
                       FOCUS.replace("com.android.launcher3/", "comXandroid.launcher3/")):
            with self.subTest(output=output):
                self.check_health("dumpsys window", output)

    def test_failed_query_even_with_healthy_stdout(self):
        for query in ("getprop sys.boot_completed", "pidof system_server", "dumpsys user", "dumpsys window"):
            with self.subTest(query=query):
                self.check_health(query, failed=True)


if __name__ == "__main__":
    unittest.main()
