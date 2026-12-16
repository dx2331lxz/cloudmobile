"""Exercise the two sides of the desktop swipe handshake without Android or real input."""

from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest

if __package__:
    from . import test_nas_desktop as desktop
else:
    import test_nas_desktop as desktop


DESKTOP = Path(__file__).resolve().parent / "container17/desktop"
SHADE = desktop.SHADE_WINDOWS
FRAMES = {
    "home": {},
    "shade": {"dumpsys window": SHADE},
    "asleep": {"dumpsys window": SHADE, "dumpsys power": "  mWakefulness=Asleep"},
    "off": {"dumpsys window": SHADE.replace("_ON", "_OFF")},
    "pending": {"dumpsys window": SHADE.replace("_ON", "_ON_PENDING")},
    "locked": {"dumpsys window": SHADE, "dumpsys trust": desktop.TRUST.replace("deviceLocked=0", "deviceLocked=1")},
    "settings": {"dumpsys window": SHADE.replace(desktop.APP, desktop.SETTINGS)},
    "conflict": {"dumpsys window": SHADE + "\n" + desktop.FOCUS},
}

COMMON = r"""
unset SECONDS
SECONDS=0
input() { echo "input $*" >>trace; return 64; }
"""

WELCOME = r"""
exec 3<frames
step=1
sleep() { echo "sleep $*" >>trace; SECONDS=$((SECONDS + step)); }
setprop() { echo "set $*" >>trace; }
cmd() { echo "cmd $*" >>trace; return 64; }
getprop() {
    [ "$*" = cm17.desktop.wake ] || exit 64
    read -r reply || reply=
    echo "wake ${reply:-missing}" >>trace
    echo "${reply#!}"
    [ "$reply" = "${reply#!}" ]
}
sh() {
    [ "$1" = ./health.sh ] || exit 64
    # Repeat the final snapshot, then skip the remaining idle polls on the next sleep.
    if read -r scene <&3; then frame=$scene; else step=60; fi
    status=0
    FRAME=$frame /bin/sh "$@" || status=$?
    echo "${2:---home} $frame $status" >>trace
    return "$status"
}
"""

BOOT = r"""
state=.
server=203
focus=launcher
advance() { if read -r value; then focus=$value; fi; }
sleep() { SECONDS=$((SECONDS + 1)); advance; }
setprop() {
    echo "set $*" >>trace
    if [ "$*" = 'cm17.desktop.wake sent' ]; then advance; fi
}
getprop() {
    case "$*" in
        cm17.desktop.focus) echo "$focus" ;;
        ro.cm17.blank_ce) [ "$FAULT" != blank ] && echo 1 ;;
        *) return 64 ;;
    esac
}
pidof() {
    if [ "$1" = "$FAULT" ]; then echo 999; return; fi
    case "$*" in
        system_server) echo 203 ;;
        com.android.systemui) echo 204 ;;
        com.android.launcher3) echo 205 ;;
        *) return 64 ;;
    esac
}
cmd() {
    case "$*" in
        'settings --user 0 put system screen_off_timeout 1800000') ;;
        'settings --user 0 get system screen_off_timeout') echo 1800000 ;;
        'input keyevent KEYCODE_WAKEUP') echo wakeup >>trace ;;
        'input touchscreen swipe 360 1080 360 215 320')
            echo "swipe $focus" >>trace
            [ "$FAULT" != input ] ;;
        *) echo "unexpected $*" >>trace; return 64 ;;
    esac
}
sh() { [ "$*" = ./live.sh ] && [ -f "$state/ready" ] && echo live >>trace; }
"""

START = ["--launcher off 0", "set cm17.desktop.focus launcher", "wake sent"]
HOME = ["--home home 0", "set cm17.desktop.focus home"]
BOOT_START = ["set ctl.start cm17-welcome", "wakeup", "set cm17.desktop.wake sent"]


def request(number):
    return ["--home shade 1", "--shade shade 0", f"set cm17.desktop.focus shade{number}"]


def confirmed_swipes(count):
    frames = ["off"] + ["shade", "shade"] * count
    replies = ["sent"]
    expected = START.copy()
    for number in range(1, count + 1):
        replies.append(f"done{number}")
        expected.extend([*request(number), f"wake done{number}"])
    return frames, replies, expected


class NasWelcomeTests(unittest.TestCase):
    def run_script(self, script, replies, *, frames=(), fault="", success=True):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for tool in ("grep", "wc", "sed", "cut", "touch"):
                (root / tool).symlink_to(shutil.which(tool, path="/usr/bin:/bin"))
            if frames:
                # Feed actual health.sh independent Android snapshots, never canned exit codes.
                cases = []
                for frame in sorted(set(frames)):
                    for query, value in (desktop.READY | FRAMES[frame]).items():
                        cases.append(f"  {shlex.quote(frame + ' ' + query)}) echo {shlex.quote(value)} ;;")
                fixture = 'query() {\ncase "$FRAME $*" in\n' + "\n".join(cases) + "\n  *) exit 64 ;;\nesac\n}\n"
                for name in ("getprop", "pidof", "dumpsys"):
                    fixture += f'{name}() {{ query {name} "$@"; }}\n'
                (root / "health.sh").write_text(fixture + (DESKTOP / "health.sh").read_text())
                (root / "frames").write_text("\n".join(frames) + "\n")
            else:
                (root / "com.android.systemui").write_text("204:8101\n")
                (root / "com.android.launcher3").write_text("205:8102\n")
            script = script.replace("#!/system/bin/sh", "").replace("export PATH=/system/bin", "")
            script = script.replace("/system/etc/cm17/", "./")
            self.assertNotRegex(script, r"/(dev|proc|sys|system|data)/")
            result = subprocess.run(["/bin/bash", "-eu", "-c", COMMON + script], cwd=root,
                                    env={"PATH": ".", "LC_ALL": "C", "FAULT": fault},
                                    input="\n".join(replies) + "\n", text=True, capture_output=True, timeout=10)
            trace = (root / "trace").read_text().splitlines()
            self.assertEqual(result.stderr, "", trace)
            self.assertEqual(result.returncode, 0 if success else 1, trace)
            if frames and success:
                self.assertEqual(trace[-2:], HOME, trace)
            if not frames:
                self.assertEqual((root / "ready").exists(), success, trace)
            return [event for event in trace if not event.startswith("sleep ")]

    def welcome(self, frames, replies, *, success=True):
        return self.run_script(WELCOME + (DESKTOP / "welcome.sh").read_text(), replies,
                               frames=frames, success=success)

    def test_desktop_needs_no_input(self):
        events = self.welcome(["home"], ["sent"])
        self.assertEqual(events, ["--launcher home 0", *START[1:], *HOME])

    def test_stop_on_first_confirmed_desktop(self):
        for count in (1, 2, 3):
            with self.subTest(swipes=count):
                frames, replies, expected = confirmed_swipes(count)
                self.assertEqual(self.welcome(frames + ["home"], replies), expected + HOME)

    def test_three_ineffective_swipes_never_authorize_a_fourth(self):
        frames, replies, expected = confirmed_swipes(3)
        events = self.welcome(frames + ["shade", "shade"], replies, success=False)
        self.assertEqual(events[:len(expected)], expected)
        self.assertEqual(set(events[len(expected):]), {"--home shade 1"})

    def test_wait_for_exact_successful_ack_before_rechecking(self):
        # An exclamation mark makes getprop fail despite printing the requested value.
        replies = ["sent", "sent", "done2", "!done1", "done1", "done1", "done2"]
        events = self.welcome(["off", "shade", "shade", "shade", "shade", "home"], replies)
        self.assertEqual(events, START + request(1) + ["wake sent", "wake done2", "wake !done1", "wake done1"]
                         + request(2) + ["wake done1", "wake done2"] + HOME)

    def test_missing_ack_blocks_progress_at_each_request(self):
        for number in (1, 2, 3):
            with self.subTest(missing=number):
                frames, replies, expected = confirmed_swipes(number - 1)
                events = self.welcome(frames + ["shade", "shade"], replies, success=False)
                expected.extend(request(number))
                self.assertEqual(events[:len(expected)], expected)
                self.assertEqual(set(events[len(expected):]), {"wake missing"})

    def test_loss_of_eligibility_at_the_next_shade_check(self):
        for number, lost in ((1, "locked"), (2, "asleep"), (2, "off"), (2, "pending"),
                             (2, "locked"), (2, "settings"), (2, "conflict"), (3, "asleep")):
            with self.subTest(request=number, frame=lost):
                # Only the fresh shade check sees the change since the preceding home probe.
                frames, replies, expected = confirmed_swipes(number - 1)
                events = self.welcome(frames + ["shade", lost], replies, success=False)
                expected.extend(["--home shade 1", f"--shade {lost} 1"])
                self.assertEqual(events[:len(expected)], expected)
                self.assertLessEqual(set(events[len(expected):]), {f"--home {lost} 1", f"--shade {lost} 1"})

    def boot(self, focus, fault=""):
        source = (DESKTOP / "boot.sh").read_text()
        helpers = source[source.index("expect() {"):source.index("registered() {")]
        tail = source[source.index("phase=foreground\n"):]
        return self.run_script(BOOT + helpers + tail, focus, fault=fault, success=not fault)

    def test_boot_does_not_swipe_on_home(self):
        self.assertEqual(self.boot(["home"]), BOOT_START + ["live"])

    def test_boot_consumes_each_number_once_and_only_in_order(self):
        focus = ["shade2", "shade1", "shade1", "shade3", "shade2", "shade1", "shade3", "shade4", "home"]
        events = self.boot(focus)
        expected = BOOT_START.copy()
        for number in (1, 2, 3):
            expected.extend([f"swipe shade{number}", f"set cm17.desktop.wake done{number}"])
        self.assertEqual(events, expected + ["live"])

    def test_boot_never_acknowledges_failed_or_unauthorized_input(self):
        for fault in ("blank", "system_server", "com.android.systemui", "com.android.launcher3", "input"):
            with self.subTest(fault=fault):
                events = self.boot(["shade1", "home"], fault)
                self.assertEqual(events, BOOT_START + (["swipe shade1"] if fault == "input" else []))


if __name__ == "__main__":
    unittest.main()
