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
    "sleeping": {"dumpsys window": SHADE.replace("_ON", "_OFF"),
                 "dumpsys power": "  mWakefulness=Asleep\nmWakefulness=0"},
    "dozing": {"dumpsys window": SHADE.replace("_ON", "_OFF"),
               "dumpsys power": "  mWakefulness=Dozing\nmWakefulness=3"},
    "off": {"dumpsys window": SHADE.replace("_ON", "_OFF")},
    "pending": {"dumpsys window": SHADE.replace("_ON", "_ON_PENDING")},
    "locked": {"dumpsys window": SHADE, "dumpsys trust": desktop.TRUST.replace("deviceLocked=0", "deviceLocked=1")},
    "settings": {"dumpsys window": SHADE.replace(desktop.APP, desktop.SETTINGS)},
    "conflict": {"dumpsys window": SHADE + "\n" + desktop.FOCUS},
}
for name, change in {
    "sleep_locked": {"dumpsys trust": FRAMES["locked"]["dumpsys trust"]},
    "sleep_settings": {"dumpsys window": FRAMES["settings"]["dumpsys window"].replace("_ON", "_OFF")},
    "sleep_power": {"dumpsys power": "  mWakefulness=Asleep\nmWakefulness=3"},
    "sleep_error": {},
    "sleep_null": {"dumpsys window": FRAMES["sleeping"]["dumpsys window"].replace(
        desktop.SHADE_FOCUS, "  mCurrentFocus=null")},
    "sleep_other": {"dumpsys window": FRAMES["sleeping"]["dumpsys window"].replace(
        "NotificationShade", "com.android.settings/.Settings")},
    "sleep_conflict": {"dumpsys window": FRAMES["sleeping"]["dumpsys window"] + "\n" + desktop.FOCUS},
}.items():
    FRAMES[name] = FRAMES["sleeping"] | change

COMMON = r"""
unset SECONDS
SECONDS=0
# One uptime for both processes. Only the peer holding the next turn
# advances it. SECONDS stays local to each shell.
advance_time() {
    local seconds fraction idle
    read -r seconds idle <uptime
    fraction=${seconds#*.}
    echo "$((${seconds%.*} + $1)).$fraction 0.00" >uptime
}
next_tick() {
    local row
    if read -r row <&5; then echo "$row" >uptime; fi
}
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
            'cm17.desktop.focus shade'*|'cm17.desktop.focus asleep')
                read -r in_flight <&3
                echo "display $in_flight" >>trace ;;
        esac
        echo "$2" >&4
    fi
}
receive() {
    if [ "$LINKED" = yes ]; then
        if ! read -r -t 4 value; then
            # In deadline tests the peer can exit before sending its reply.
            [ -n "$DRAIN" ] || { echo "missing peer reply: $0" >&2; exit 65; }
            value=
        fi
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
sleep() {
    echo "sleep $*" >>trace
    if [ -n "$DRAIN" ] && [ "$1" = 2 ]; then advance_time 2
    elif [ "$LINKED" = no ] || [ -n "$DRAIN" ]; then advance_time "$step"; fi
}
setprop() {
    if [ "$1" = cm17.desktop.deadline ]; then echo "$2" >deadline; else publish "$@"; fi
}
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
    if [ -n "$DRAIN" ]; then
        if [ "${2:-}" = --launcher ]; then advance_time 44; else advance_time "$COST"; fi
    fi
    status=0
    FRAME=$frame /bin/sh "$@" || status=$?
    echo "${2:---home} $frame $status" >>trace
    if [ "$status" = 0 ]; then
        case "${2:-}" in --shade|--sleeping-launcher) next_tick ;; esac
    fi
    return "$status"
}
"""

BOOT = r"""
exec 5<boot.clock
# This excerpt begins after the boot cache helper started. Use a real child
# so the original wait must reject its failure even after a valid home.
(test "$FAULT" != cache) &
cache_pid=$!
state=.
server=203
focus=
pending=no
elapsed() {
    local time idle
    read -r time idle <uptime
    echo "$((${time%.*} - ${start%.*}))"
}
read -r start idle <uptime
advance() { receive; if [ -n "$value" ]; then focus=$value; fi; }
sleep() {
    SECONDS=$((SECONDS + 1))
    if [ "$phase" = late_restore ]; then
        if [ -n "$DRAIN" ]; then advance_time 1; fi
        if [ -n "$DRAIN" ] && [ "$(elapsed)" -ge "$DRAIN" ]; then echo 472 >pids.current; fi
    elif [ "$pending" = no ]; then advance; fi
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
        cm17.desktop.deadline) read -r limit <deadline; echo "$limit" ;;
        cm17.desktop.focus)
            case "$focus" in shade*|asleep) next_tick ;; esac
            echo "$focus" ;;
        cm17.desktop.confirm)
            property confirm || return 1
            case "$value" in yes*) next_tick ;; esac ;;
        ro.cm17.blank_ce) [ "$FAULT" != blank ] && echo 1 ;;
        *) return 64 ;;
    esac
}
recycle() {
    read -r replacement <recycled
    echo "$replacement" >ticks/204/stat
}
pidof() {
    if [ "$pending:$FAULT:$1" = yes:changed:com.android.systemui ]; then echo 999; return; fi
    if [ "$1" = "$FAULT" ]; then echo 999; return; fi
    if [ "$pending:$FAULT:$1" = yes:recycled:com.android.systemui ]; then recycle; fi
    case "$*" in
        zygote) echo 201 ;;
        zygote64) echo 202 ;;
        system_server) echo 203 ;;
        com.android.systemui) echo 204 ;;
        com.android.launcher3) echo 205 ;;
        *) return 64 ;;
    esac
}
cmd() {
    case "$*" in
        'package list packages --user 0 -d '*)
            if [ "$FAULT" = slow_list ]; then advance_time 60; fi
            if [ ! -f "$7.enabled" ]; then echo "package:$7"; fi ;;
        'package list packages --user 0 -e '*)
            if [ "$FAULT:$7" = missing:com.android.providers.media.module ]; then return 0; fi
            if [ -f "$7.enabled" ]; then echo "package:$7"; fi ;;
        'package enable --user 0 '*)
            test "$focus" = launcher
            echo "$(elapsed) $5" >>enabled
            echo yes >"$5.enabled" ;;
        'settings --user 0 put system screen_off_timeout 1800000') ;;
        'settings --user 0 get system screen_off_timeout')
            if [ "$FAULT" = after_settings ]; then recycle; fi
            if [ "$FAULT" = slow_settings ]; then advance_time 60; fi
            echo 1800000 ;;
        'input keyevent KEYCODE_WAKEUP')
            echo wakeup >>trace
            [ "$FAULT:$focus" != "wake:asleep" ] ;;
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
    # Advance to these timestamps at the request and confirmation events.
    path.write_text("".join(f"{tick // 100}.{tick % 100:02d} 0.00\n" for tick in ticks))


def process_stat(pid, ticks):
    # Field 22 follows a parenthesized name and fields 3-21.
    return f"{pid} (android worker) S " + " ".join(map(str, range(4, 22))) + f" {ticks} 23\n"


class NasWelcomeTests(unittest.TestCase):
    def script(self, role):
        source = (DESKTOP / f"{role}.sh").read_text()
        if role == "boot":
            helpers = source[source.index("expect() {"):source.index("registered() {")]
            packages = source[source.index("package_listed() {"):source.index("# A blank")]
            restore = source[source.index("restore_ready() {"):source.index("phase=restore\n")]
            source = BOOT + helpers + packages + restore + source.split("\nowner activity\n", 1)[1]
        else:
            source = WELCOME + source
        source = source.replace("#!/system/bin/sh", "").replace("export PATH=/system/bin", "")
        source = source.replace("/system/etc/cm17/", "./").replace("</proc/uptime", "<uptime")
        source = source.replace("/sys/fs/cgroup/", "./")
        source = source.replace('"/proc/$pid/stat"', '"./ticks/$pid/stat"')
        self.assertNotRegex(source, r"/(dev|proc|sys|system|data)/")
        return COMMON + source

    def run_script(self, replies, *, frames=(), fault="", success=True, linked=False,
                   welcome_ticks=TICKS, boot_ticks=TICKS, drain="", cost=0, enabled=None, deadline="18345"):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_clock(root / "uptime", [12345])
            if not frames:
                (root / "deadline").write_text(deadline + "\n")
            for tool in ("awk", "grep", "wc", "sed", "cut", "touch"):
                (root / tool).symlink_to(shutil.which(tool, path="/usr/bin:/bin"))
            if frames:
                # Feed actual health.sh independent Android snapshots, never canned exit codes.
                cases = []
                for frame in sorted(set(frames)):
                    for query, value in (desktop.READY | FRAMES[frame]).items():
                        failure = "; return 1" if (frame, query) == ("sleep_error", "dumpsys power") else ""
                        cases.append(f"  {shlex.quote(frame + ' ' + query)}) echo {shlex.quote(value)}{failure} ;;")
                fixture = 'query() {\ncase "$FRAME $*" in\n' + "\n".join(cases) + "\n  *) exit 64 ;;\nesac\n}\n"
                for name in ("getprop", "pidof", "dumpsys"):
                    fixture += f'{name}() {{ query {name} "$@"; }}\n'
                (root / "health.sh").write_text(fixture + (DESKTOP / "health.sh").read_text())
                (root / "frames").write_text("\n".join(frames) + "\n")
                write_clock(root / "welcome.clock", welcome_ticks)
                (root / "welcome").write_text(self.script("welcome"))
            if not frames or linked:
                (root / "pids.events").write_text("max 0\n")
                (root / "pids.max").write_text("504\n")
                (root / "pids.current").write_text("473\n" if drain else "472\n")
                (root / "enabled").touch()
                (root / "recycled").write_text(process_stat(204, 9999))
                for pid, name in [*enumerate(desktop.PROCESSES, 201), (999, "replacement")]:
                    ticks = 8000 + pid
                    (root / name).write_text(f"{pid}:{ticks}\n")
                    stat = root / f"ticks/{pid}/stat"
                    stat.parent.mkdir(parents=True)
                    if fault == "reused" and pid == 204:
                        ticks += 1
                    stat.write_text(process_stat(pid, ticks))
                write_clock(root / "boot.clock", boot_ticks)
                (root / "boot").write_text(self.script("boot"))
            if linked:
                os.mkfifo(root / "wake")
                argv = ["/bin/bash", "-o", "pipefail", "-c",
                        '/bin/bash -eu welcome <wake | /bin/bash -eu boot >wake\n'
                        'rc=$? peers="${PIPESTATUS[*]}"\necho "$peers" >peers\nexit "$rc"']
            else:
                argv = ["/bin/bash", "-eu", "welcome" if frames else "boot"]
            result = subprocess.run(argv, cwd=root,
                                    env={"PATH": ".", "LC_ALL": "C", "FAULT": fault,
                                         "DRAIN": str(drain), "COST": str(cost),
                                         "LINKED": "yes" if linked else "no"},
                                    input="\n".join(replies) + "\n", text=True, capture_output=True, timeout=10)
            trace = (root / "trace").read_text().splitlines()
            self.assertEqual(result.stderr, "", trace)
            if drain:
                self.assertEqual((root / "deadline").read_text(), "18345\n")
                self.assertEqual((root / "peers").read_text(), "0 0\n" if success else "1 1\n", trace)
            if enabled is not None:
                self.assertEqual((root / "enabled").read_text().splitlines(), enabled, trace)
            self.assertEqual(result.returncode, 0 if success else 1, trace)
            if frames and success:
                ending = HOME + (["live"] if linked else [])
                self.assertEqual(trace[-len(ending):], ending, trace)
            if not frames or linked:
                self.assertEqual((root / "ready").exists(), success, trace)
            return [event for event in trace if not event.startswith("sleep ")]

    def welcome(self, frames, replies, *, success=True):
        return self.run_script(replies, frames=frames, success=success)

    def test_late_restore_cannot_restart_the_welcome_window(self):
        # Launcher at 44 s. The original 60 s expire before 32 tasks are free.
        events = self.run_script([], frames=["off", "home"], linked=True, drain=62, success=False, enabled=[])
        self.assertNotIn("wakeup", events)
        self.assertNotIn("set cm17.desktop.focus home", events)

    def test_home_must_finish_before_the_deadline(self):
        # Headroom at 54, first wake at 57, home probe starts at 59.
        for cost in (0, 1, 2):
            with self.subTest(cost=cost):
                events = self.run_script([], frames=["off", "home"], linked=True, drain=54, cost=cost,
                                         success=cost == 0, enabled=["55 com.android.providers.media.module",
                                                                     "56 com.android.photopicker"])
                self.assertEqual(events, LINK_START + HOME[:1] + (HOME[1:] + ["live"] if cost == 0 else []))

    def test_media_requires_its_own_enabled_readback(self):
        events = self.run_script(["launcher", "home"], fault="missing", success=False,
                                 enabled=["0 com.android.providers.media.module"])
        self.assertEqual(events, BOOT_START[:1])

    def test_recheck_start_time_after_settings_before_first_wake(self):
        self.assertEqual(self.boot(["home"], "after_settings"), BOOT_START[:1])

    def test_deadline_expiring_in_settings_prevents_first_wake(self):
        self.assertEqual(self.boot(["home"], "slow_settings"), BOOT_START[:1])

    def test_delayed_enable_rechecks_time_after_package_query(self):
        events = self.run_script(["launcher", "home"], fault="slow_list", success=False, enabled=[])
        self.assertEqual(events, BOOT_START[:1])

    def test_boot_rejects_invalid_expired_or_extended_deadline(self):
        for deadline in ("", "12x", "12345", "18346"):
            with self.subTest(deadline=deadline):
                events = self.run_script(["launcher", "home"], deadline=deadline, success=False, enabled=[])
                self.assertEqual(events, BOOT_START[:1])

    def test_fresh_confirmation_cannot_extend_the_deadline(self):
        for request, turn in (("asleep", "wake"), ("shade1", "1")):
            with self.subTest(request=request):
                events = self.boot([request, f"yes{turn}:18344", "home"], ticks=(18344, 18345), success=False)
                self.assertEqual(events, BOOT_START + [f"set cm17.desktop.wake check{turn}",
                                                       f"confirm yes{turn}:18344"])

    def test_desktop_needs_no_input(self):
        events = self.welcome(["home"], ["sent"])
        self.assertEqual(events, ["--launcher home 0", *START[1:], *HOME])

    def test_sleep_after_first_wake_requires_new_checks_before_swiping(self):
        for state in ("sleeping", "dozing", "sleep_null"):
            with self.subTest(state=state):
                frames = ["off", state, state, state, state, "shade", "shade", "shade", "home"]
                events = self.run_script([], frames=frames, linked=True)
                self.assertEqual(events, LINK_START + [
                    f"--home {state} 1", f"--shade {state} 1", f"--sleeping-launcher {state} 0",
                    "set cm17.desktop.focus asleep", f"display {state}", "set cm17.desktop.wake checkwake",
                    "wake checkwake", f"--sleeping-launcher {state} 0", "set cm17.desktop.confirm yeswake:12345",
                    "confirm yeswake:12345", "wakeup", "set cm17.desktop.wake donewake", "wake donewake"] + linked_request(1, "shade") + confirmation(1) + [
                    "confirm yes1:12345", "swipe shade1", "set cm17.desktop.wake done1",
                    "wake done1", *HOME, "live"])

    def test_wake_retry_rejects_a_changed_window_or_power_state(self):
        for changed in ("home", "shade", "pending", "locked", "conflict", "settings", "asleep", "off",
                        "sleep_locked", "sleep_settings", "sleep_power", "sleep_error", "sleep_conflict", "sleep_other"):
            with self.subTest(changed=changed):
                frames = ["off", "sleeping", "sleeping", "sleeping", changed, "home"]
                events = self.run_script([], frames=frames, linked=True)
                self.assertEqual(events, LINK_START + [
                    "--home sleeping 1", "--shade sleeping 1", "--sleeping-launcher sleeping 0",
                    "set cm17.desktop.focus asleep", f"display {changed}", "set cm17.desktop.wake checkwake",
                    "wake checkwake", f"--sleeping-launcher {changed} 1", "set cm17.desktop.confirm nowake",
                    "confirm nowake", "set cm17.desktop.wake skipwake", "wake skipwake", *HOME, "live"])

    def test_retry_is_single_use_fresh_and_only_before_the_first_shade_request(self):
        check = ["set cm17.desktop.wake checkwake", "confirm yeswake:12345"]
        retry = ["asleep", "yeswake:12345", "asleep", "home"]
        for tick in (12344, 12370, 12371):
            expected = ["wakeup", "set cm17.desktop.wake donewake"] if tick == 12370 else [
                "set cm17.desktop.wake skipwake"]
            self.assertEqual(self.boot(retry, ticks=(12345, tick)), BOOT_START + check + expected + ["live"])
        self.assertEqual(self.boot(["shade1", "no1", "asleep", "home"]),
                         BOOT_START + ["set cm17.desktop.wake check1", "confirm no1",
                                       "set cm17.desktop.wake skip1", "live"])
        for fault in ("blank", *desktop.PROCESSES, "reused", "wake"):
            expected = BOOT_START + check + ["wakeup"] if fault == "wake" else BOOT_START[:1]
            self.assertEqual(self.boot(retry, fault), expected)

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
                if number == 1:
                    expected.append(f"--sleeping-launcher {lost} 1")
                self.assertEqual(events[:len(expected)], expected)
                polling = {f"--home {lost} 1", f"--shade {lost} 1"}
                if number == 1:
                    polling.add(f"--sleeping-launcher {lost} 1")
                self.assertLessEqual(set(events[len(expected):]), polling)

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
        self.assertEqual(self.boot(["home"], "cache"), BOOT_START)

    def test_boot_rechecks_identity_after_confirmation_before_input(self):
        for request, turn in (("asleep", "wake"), ("shade1", "1")):
            for fault in ("changed", "recycled"):
                with self.subTest(request=request, fault=fault):
                    decision = f"yes{turn}:12345"
                    events = self.boot([request, decision, "home"], fault)
                    self.assertEqual(events, BOOT_START + [f"set cm17.desktop.wake check{turn}",
                                                           f"confirm {decision}"])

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
                self.assertEqual(events, BOOT_START + attempted if fault == "input" else BOOT_START[:1])


if __name__ == "__main__":
    unittest.main()
