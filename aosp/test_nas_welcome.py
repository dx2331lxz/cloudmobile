"""Exercise the two sides of the desktop swipe handshake without Android or real input."""

import os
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
# Linked scripts exchange actual property writes over two local pipes. Keep
# their normal stdout (including health.sh's window dump) off the pipes.
if [ "$LINKED" = yes ]; then exec 4>&1 >"$0.log"; fi
publish() {
    echo "set $*" >>trace
    if [ "$LINKED" = yes ]; then
        # Change the display while the request is in transit, before root
        # can observe it. Even a receiver that never rechecks sees this race.
        case "$*" in
            'cm17.desktop.focus shade'*)
                read -r in_flight <&3
                echo "display $in_flight" >>trace ;;
        esac
        echo "$2" >&4
    fi
}
receive() {
    if [ "$LINKED" = yes ]; then
        read -r -t 4 value || { echo "missing peer reply: $0" >&2; exit 65; }
    else
        read -r value || value=
    fi
}
property() {
    receive
    echo "$1 ${value:-missing}" >>trace
    echo "${value#!}"
    [ "$value" = "${value#!}" ]
}
"""

WELCOME = r"""
exec 3<frames 5<welcome.clock
if [ "$LINKED" = yes ]; then receive; test "$value" = cm17-welcome; fi
step=1
sleep() { echo "sleep $*" >>trace; SECONDS=$((SECONDS + step)); }
setprop() { publish "$@"; }
cmd() { echo "cmd $*" >>trace; return 64; }
getprop() {
    [ "$*" = cm17.desktop.wake ] || exit 64
    property wake
}
sh() {
    [ "$1" = ./health.sh ] || exit 64
    # Repeat the final snapshot, then skip the remaining idle polls on the next sleep.
    if [ -n "${in_flight:-}" ]; then frame=$in_flight; in_flight=
    elif read -r scene <&3; then frame=$scene
    else step=60; fi
    status=0
    FRAME=$frame /bin/sh "$@" || status=$?
    echo "${2:---home} $frame $status" >>trace
    return "$status"
}
"""

BOOT = r"""
exec 5<boot.clock
state=.
server=203
focus=
pending=no
advance() { receive; if [ -n "$value" ]; then focus=$value; fi; }
sleep() {
    SECONDS=$((SECONDS + 1))
    if [ "$pending" = no ]; then advance; fi
}
setprop() {
    publish "$@"
    case "$2" in
        cm17-welcome|sent) advance ;;
        check*) pending=yes ;;
        done*|skip*) pending=no ;;
    esac
}
getprop() {
    case "$*" in
        cm17.desktop.focus) echo "$focus" ;;
        cm17.desktop.confirm) property confirm ;;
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
LINK_START = [BOOT_START[0], *START[:2], *BOOT_START[1:], "wake sent"]
TICKS = (12345,) * 6


def request(number):
    return ["--home shade 1", "--shade shade 0", f"set cm17.desktop.focus shade{number}"]


def linked_request(number, frame):
    return request(number) + [f"display {frame}", f"set cm17.desktop.wake check{number}"]


def confirmation(number, *, frame="shade", decision=None):
    decision = decision or f"yes{number}:12345"
    return [f"wake check{number}", f"--shade {frame} {int(frame != 'shade')}",
            f"set cm17.desktop.confirm {decision}"]


def confirmed_swipes(count):
    frames = ["off"] + ["shade"] * (3 * count)
    replies = ["sent"]
    expected = START.copy()
    for number in range(1, count + 1):
        replies.extend([f"check{number}", f"done{number}"])
        expected.extend([*request(number), *confirmation(number), f"wake done{number}"])
    return frames, replies, expected


def write_clock(path, ticks):
    # Give each real now_cs() a synthetic uptime row via a shared file offset.
    path.write_text("".join(f"{tick // 100}.{tick % 100:02d} 0.00\n" for tick in ticks))


class NasWelcomeTests(unittest.TestCase):
    def script(self, role):
        source = (DESKTOP / f"{role}.sh").read_text()
        if role == "boot":
            helpers = source[source.index("expect() {"):source.index("registered() {")]
            source = BOOT + helpers + source.split("\nowner activity\n", 1)[1]
        else:
            source = WELCOME + source
        source = source.replace("#!/system/bin/sh", "").replace("export PATH=/system/bin", "")
        source = source.replace("/system/etc/cm17/", "./").replace("</proc/uptime", "<&5")
        self.assertNotRegex(source, r"/(dev|proc|sys|system|data)/")
        return COMMON + source

    def run_script(self, replies, *, frames=(), fault="", success=True, linked=False,
                   welcome_ticks=TICKS, boot_ticks=TICKS):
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
                write_clock(root / "welcome.clock", welcome_ticks)
                (root / "welcome").write_text(self.script("welcome"))
            if not frames or linked:
                (root / "com.android.systemui").write_text("204:8101\n")
                (root / "com.android.launcher3").write_text("205:8102\n")
                write_clock(root / "boot.clock", boot_ticks)
                (root / "boot").write_text(self.script("boot"))
            if linked:
                os.mkfifo(root / "wake")
                argv = ["/bin/bash", "-o", "pipefail", "-c",
                        "/bin/bash -eu welcome <wake | /bin/bash -eu boot >wake"]
            else:
                argv = ["/bin/bash", "-eu", "welcome" if frames else "boot"]
            result = subprocess.run(argv, cwd=root,
                                    env={"PATH": ".", "LC_ALL": "C", "FAULT": fault,
                                         "LINKED": "yes" if linked else "no"},
                                    input="\n".join(replies) + "\n", text=True, capture_output=True, timeout=10)
            trace = (root / "trace").read_text().splitlines()
            self.assertEqual(result.stderr, "", trace)
            self.assertEqual(result.returncode, 0 if success else 1, trace)
            if frames and success:
                ending = HOME + (["live"] if linked else [])
                self.assertEqual(trace[-len(ending):], ending, trace)
            if not frames or linked:
                self.assertEqual((root / "ready").exists(), success, trace)
            return [event for event in trace if not event.startswith("sleep ")]

    def welcome(self, frames, replies, *, success=True):
        return self.run_script(replies, frames=frames, success=success)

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
        replies = ["sent", "sent", "check2", "!check1", "check1", "done2", "!done1", "done1",
                   "done1", "check2", "skip1", "!skip2", "skip2"]
        events = self.welcome(["off"] + ["shade"] * 6 + ["home"], replies)
        self.assertEqual(events, START + request(1) + ["wake sent", "wake check2", "wake !check1"]
                         + confirmation(1) + ["wake done2", "wake !done1", "wake done1"]
                         + request(2) + ["wake done1"] + confirmation(2)
                         + ["wake skip1", "wake !skip2", "wake skip2"] + HOME)

    def test_missing_ack_blocks_progress_at_each_request(self):
        for number in (1, 2, 3):
            for missing in ("check", "result"):
                with self.subTest(request=number, missing=missing):
                    frames, replies, expected = confirmed_swipes(number - 1)
                    frames.extend(["shade", "shade"])
                    expected.extend(request(number))
                    if missing == "result":
                        replies.append(f"check{number}")
                        frames.append("shade")
                        expected.extend(confirmation(number))
                    events = self.welcome(frames, replies, success=False)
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

    def test_linked_window_changes_after_request_before_root_checks(self):
        # I8 would consume shade1 even though the next real snapshot already changed.
        for changed in ("home", "settings", "asleep", "off", "locked", "conflict"):
            with self.subTest(changed=changed):
                frames = ["off", "shade", "shade", changed, "home"]
                events = self.run_script([], frames=frames, linked=True)
                self.assertEqual(events, LINK_START + linked_request(1, changed)
                                 + confirmation(1, frame=changed, decision="no1")
                                 + ["confirm no1", "set cm17.desktop.wake skip1", "wake skip1", *HOME, "live"])

    def test_linked_skip_requires_a_new_request_and_new_confirmation(self):
        frames = ["off", "shade", "shade", "pending", "shade", "shade", "shade", "home"]
        events = self.run_script([], frames=frames, linked=True, welcome_ticks=(12345, 12400, 12407),
                                 boot_ticks=(12347, 12401, 12410))
        self.assertEqual(events, LINK_START + linked_request(1, "pending")
                         + confirmation(1, frame="pending", decision="no1")
                         + ["confirm no1", "set cm17.desktop.wake skip1", "wake skip1"]
                         + linked_request(2, "shade")
                         + confirmation(2, decision="yes2:12407")
                         + ["confirm yes2:12407", "swipe shade2", "set cm17.desktop.wake done2",
                            "wake done2", *HOME, "live"])

    def test_linked_request_and_confirmation_expiry(self):
        # Times are centiseconds at shade1, check1, confirmation, and consumption.
        for sent, check, issued, now, decision, reply in (
                (12345, 12400, 12545, 12570, "yes1:12545", "done1"),
                (12345, 12400, 12546, None, "no1", "skip1"),
                (12345, 12400, 12403, 12429, "yes1:12403", "skip1")):
            with self.subTest(issued=issued, now=now):
                ticks = (check,) if now is None else (check, now)
                events = self.run_script([], frames=["off", "shade", "shade", "shade", "home"], linked=True,
                                         welcome_ticks=(sent, issued), boot_ticks=ticks)
                expected = LINK_START + linked_request(1, "shade")
                expected.extend([*confirmation(1, decision=decision), f"confirm {decision}"])
                if reply == "done1":
                    expected.append("swipe shade1")
                self.assertEqual(events, expected + [f"set cm17.desktop.wake {reply}", f"wake {reply}", *HOME, "live"])

    def boot(self, answers, fault="", *, ticks=TICKS, success=True):
        return self.run_script(["launcher", *answers], fault=fault, success=success and not fault, boot_ticks=ticks)

    def test_boot_does_not_swipe_on_home(self):
        self.assertEqual(self.boot(["home"]), BOOT_START + ["live"])

    def test_boot_consumes_each_number_once_and_only_in_order(self):
        events = self.boot(["shade2", "shade1", "yes1:12345", "shade1", "shade3", "shade2", "yes2:12345",
                            "shade1", "shade3", "yes3:12345", "shade4", "home"])
        expected = BOOT_START.copy()
        for number in (1, 2, 3):
            expected.extend([f"set cm17.desktop.wake check{number}", f"confirm yes{number}:12345",
                             f"swipe shade{number}", f"set cm17.desktop.wake done{number}"])
        self.assertEqual(events, expected + ["live"])

    def test_boot_rejects_earlier_future_or_stale_confirmation(self):
        for issued, now, reply in ((12344, 12345, "skip1"), (12346, 12345, "skip1"),
                                   (12345, 12345, "done1"), (12345, 12370, "done1"),
                                   (12345, 12371, "skip1")):
            with self.subTest(issued=issued, now=now):
                events = self.boot(["shade1", f"yes1:{issued}", "home"], ticks=(12345, now))
                expected = BOOT_START + ["set cm17.desktop.wake check1", f"confirm yes1:{issued}"]
                if reply == "done1":
                    expected.append("swipe shade1")
                self.assertEqual(events, expected + [f"set cm17.desktop.wake {reply}", "live"])

    def test_boot_waits_for_matching_decision_and_honors_veto(self):
        events = self.boot(["shade1", "yes2:12345", "no2", "no1", "home"])
        self.assertEqual(events, BOOT_START + ["set cm17.desktop.wake check1", "confirm yes2:12345",
                                               "confirm no2", "confirm no1", "set cm17.desktop.wake skip1", "live"])

    def test_boot_times_out_without_a_matching_confirmation(self):
        events = self.boot(["shade1", "yes10:12345"], success=False)
        expected = BOOT_START + ["set cm17.desktop.wake check1", "confirm yes10:12345"]
        self.assertEqual(events[:len(expected)], expected)
        self.assertEqual(set(events[len(expected):]), {"confirm missing"})

    def test_boot_never_swipes_on_failed_or_malformed_confirmation(self):
        for decision in ("!yes1:12345", "yes1:", "yes1:12345x"):
            with self.subTest(decision=decision):
                events = self.boot(["shade1", decision, "home"], success=False)
                self.assertEqual(events, BOOT_START + ["set cm17.desktop.wake check1", f"confirm {decision}"])

    def test_boot_never_acknowledges_failed_or_unauthorized_input(self):
        for fault in ("blank", "system_server", "com.android.systemui", "com.android.launcher3", "input"):
            with self.subTest(fault=fault):
                events = self.boot(["shade1", "yes1:12345", "home"], fault)
                attempted = ["set cm17.desktop.wake check1", "confirm yes1:12345", "swipe shade1"]
                self.assertEqual(events, BOOT_START + (attempted if fault == "input" else []))


if __name__ == "__main__":
    unittest.main()
