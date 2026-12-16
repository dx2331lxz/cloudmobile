"""Offline checks for one desktop snapshot. Process continuity is checked separately."""

from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest


HEALTH = Path(__file__).resolve().parent / "container17/desktop/health.sh"
PROCESSES = ("zygote", "zygote64", "system_server", "com.android.systemui", "com.android.launcher3")

# The Window uses the full launcher class. ActivityRecord uses the short form.
USERS = "  Started users state: [0=RUNNING_UNLOCKED]"
POWER = "  mWakefulness=Awake"
TRUST = (' User "Owner" (id=0, flags=0x4c13) (current): trustState=UNTRUSTED, trustManaged=0, '
         'deviceLocked=0, isActiveUnlockRunning=0, strongAuthRequired=0x1')
HOME = "com.android.launcher3/com.android.launcher3.uioverrides.QuickstepLauncher"
FOCUS = f"  mCurrentFocus=Window{{1c2c797 u0 {HOME}}}"
SHADE_FOCUS = "  mCurrentFocus=Window{42ab u0 NotificationShade}"
APP = "  mFocusedApp=ActivityRecord{75076712 u0 com.android.launcher3/.uioverrides.QuickstepLauncher t8}"
SETTINGS = "  mFocusedApp=ActivityRecord{49a21 u0 com.android.settings/.Settings t9}"
SCREEN = "      screenState=SCREEN_STATE_ON"
WINDOWS = f"{FOCUS}\n{APP}\n{SCREEN}"
SHADE_WINDOWS = WINDOWS.replace(FOCUS, SHADE_FOCUS)
READY = {
    "getprop sys.boot_completed": "1",
    "getprop init.svc.bootanim": "stopped",
    "getprop service.bootanim.exit": "1",
    **{f"pidof {name}": str(pid) for pid, name in enumerate(PROCESSES, 201)},
    "dumpsys user": USERS,
    "dumpsys power": POWER,
    "dumpsys trust": TRUST,
    "dumpsys window": WINDOWS,
}


class NasDesktopTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(HEALTH.is_file(), f"Missing desktop health script: {HEALTH}")
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        # Record attempts to change state even if the script ignores the exit code.
        for name in ("getprop", "pidof", "dumpsys", "id", "setprop", "cmd", "input", "am", "wm", "settings"):
            (self.work / name).symlink_to("android")

    def check_health(self, query=None, output=None, *, mode=None, failed=False, ready=False):
        replies = READY.copy()
        if mode == "--shade":
            replies["dumpsys window"] = SHADE_WINDOWS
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
        argv = ["/bin/sh", HEALTH]
        if mode:
            argv.append(mode)
        result = subprocess.run(argv, cwd=self.work, env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=5)
        calls = set(trace.read_text().splitlines()) - {"id -u"}
        self.assertSetEqual(calls - READY.keys(), set(), "Unexpected Android command")
        if ready:
            self.assertEqual(result.returncode, 0, result.stderr)
            if mode == "--launcher":
                self.assertLessEqual(set(READY) - {"dumpsys power", "dumpsys trust"}, calls)
            else:
                self.assertSetEqual(calls, set(READY))
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn(query, calls, result.stderr)

    def test_j52a_desktop(self):
        with self.subTest(snapshot="observed"):
            self.check_health(ready=True)
        with self.subTest(snapshot="multiline user"):
            self.check_health("dumpsys user", f"Users:\n{USERS}\n  Current user: 0", ready=True)
        with self.subTest(snapshot="different window, activity and task IDs"):
            windows = WINDOWS.replace("1c2c797", "af20").replace("75076712", "b93d").replace("t8}", "t23}")
            self.check_health("dumpsys window", windows, ready=True)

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
        for focus in ("", "  mCurrentFocus=null", SHADE_FOCUS,
                      FOCUS.replace("mCurrentFocus", "mLastFocus"), FOCUS.replace("u0 ", "u10 "),
                      FOCUS.replace("QuickstepLauncher", "QuickstepLauncherOther"),
                      FOCUS.replace("com.android.launcher3/", "comXandroid.launcher3/")):
            with self.subTest(focus=focus):
                self.check_health("dumpsys window", WINDOWS.replace(FOCUS, focus))

    def test_launcher_window_also_requires_launcher_activity(self):
        for app in ("", "  mFocusedApp=null", SETTINGS, APP.replace("u0 ", "u10 "),
                    APP.replace("mFocusedApp", "mLastFocusedApp"),
                    APP.replace("QuickstepLauncher", "QuickstepLauncherOther"),
                    APP.replace("com.android.launcher3/", "comXandroid.launcher3/")):
            with self.subTest(app=app):
                self.check_health("dumpsys window", WINDOWS.replace(APP, app))

    def test_awake_and_screen_on_are_independent(self):
        self.check_health("dumpsys power", f"{POWER}\nmWakefulness=1", ready=True)
        for power in ("", "  mWakefulness=Asleep", "  mWakefulness=Dozing", "  mWakefulness=AwakePending",
                      "mWakefulness=1", f"{POWER}\nmWakefulness=0", f"{POWER}\n  mWakefulness=Dozing"):
            with self.subTest(power=power):
                self.check_health("dumpsys power", power)
        for screen in ("", "      screenState=SCREEN_STATE_OFF", "      screenState=SCREEN_STATE_ON_PENDING"):
            with self.subTest(screen=screen):
                self.check_health("dumpsys window", WINDOWS.replace(SCREEN, screen))

    def test_current_user_zero_must_not_be_device_locked(self):
        locked = TRUST.replace("deviceLocked=0", "deviceLocked=1")
        guest = TRUST.replace("Owner", "Guest").replace("id=0,", "id=10,")
        for trust in ("", locked, guest, TRUST.replace(" (current)", ""),
                      locked + "\n" + guest.replace(" (current)", "")):
            with self.subTest(trust=trust):
                self.check_health("dumpsys trust", trust)

    def test_failed_query_even_with_healthy_stdout(self):
        for query in ("getprop sys.boot_completed", "pidof system_server", "dumpsys user",
                      "dumpsys power", "dumpsys trust", "dumpsys window"):
            with self.subTest(query=query):
                self.check_health(query, failed=True)

    def test_shade_requires_one_notification_window_over_launcher(self):
        with self.subTest(snapshot="notification shade"):
            self.check_health(mode="--shade", ready=True)
        with self.subTest(snapshot="awake display group"):
            self.check_health("dumpsys power", f"{POWER}\nmWakefulness=1", mode="--shade", ready=True)
        for windows in (WINDOWS, SHADE_WINDOWS.replace(SHADE_FOCUS, ""),
                        SHADE_WINDOWS.replace("u0 NotificationShade", "u10 NotificationShade"),
                        SHADE_WINDOWS.replace("NotificationShade", "NotificationShadeOther"),
                        f"{FOCUS}\n{SHADE_WINDOWS}", f"{SHADE_WINDOWS}\n{FOCUS}",
                        SHADE_WINDOWS.replace(APP, ""), SHADE_WINDOWS.replace(APP, SETTINGS),
                        f"{SETTINGS}\n{SHADE_WINDOWS}", f"{SHADE_WINDOWS}\n{SETTINGS}"):
            with self.subTest(windows=windows):
                self.check_health("dumpsys window", windows, mode="--shade")

    def test_shade_requires_awake_unlocked_and_fully_on(self):
        for screen in ("", SCREEN + "_PENDING", SCREEN.replace("_ON", "_OFF"),
                       f"{SCREEN}\n      screenState=SCREEN_STATE_OFF"):
            with self.subTest(screen=screen):
                self.check_health("dumpsys window", SHADE_WINDOWS.replace(SCREEN, screen), mode="--shade")
        for query, value in (("dumpsys power", "  mWakefulness=Asleep"),
                             ("dumpsys trust", TRUST.replace("deviceLocked=0", "deviceLocked=1"))):
            with self.subTest(query=query):
                self.check_health(query, value, mode="--shade")
            with self.subTest(failed=query):
                self.check_health(query, mode="--shade", failed=True)

    def test_launcher_accepts_before_wake_without_desktop_focus(self):
        for query, output in (("dumpsys window", APP),
                              ("dumpsys window", SHADE_WINDOWS.replace("SCREEN_STATE_ON", "SCREEN_STATE_OFF")),
                              ("dumpsys power", "  mWakefulness=Asleep"),
                              ("dumpsys trust", TRUST.replace("deviceLocked=0", "deviceLocked=1"))):
            with self.subTest(query=query, output=output):
                self.check_health(query, output, mode="--launcher", ready=True)
        for query in ("dumpsys power", "dumpsys trust"):
            with self.subTest(unavailable=query):
                self.check_health(query, mode="--launcher", failed=True, ready=True)

    def test_launcher_rejects_missing_wrong_or_multiple_foreground_apps(self):
        other_launcher = APP.replace("75076712", "bed2")
        for apps in ("", SETTINGS, APP.replace("u0 ", "u10 "), f"{APP}\n{SETTINGS}",
                     f"{SETTINGS}\n{APP}", f"{APP}\n{other_launcher}"):
            with self.subTest(apps=apps):
                self.check_health("dumpsys window", WINDOWS.replace(APP, apps), mode="--launcher")

    def test_welcome_modes_keep_boot_process_and_user_checks(self):
        invalid = {
            "getprop sys.boot_completed": "0",
            "getprop init.svc.bootanim": "running",
            "getprop service.bootanim.exit": "0",
            **{f"pidof {name}": "311 312" for name in PROCESSES},
            "dumpsys user": "  Started users state: [0=RUNNING_LOCKED, 10=RUNNING_UNLOCKED]",
        }
        for mode in ("--shade", "--launcher"):
            for query, value in invalid.items():
                with self.subTest(mode=mode, query=query):
                    self.check_health(query, value, mode=mode)
            with self.subTest(mode=mode, failed="dumpsys window"):
                self.check_health("dumpsys window", mode=mode, failed=True)


if __name__ == "__main__":
    unittest.main()
