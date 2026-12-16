"""Prepare a fresh, opt-in r2 AlarmManagerService source for the offline NAS fixture."""

import argparse
import hashlib
from pathlib import Path
import re
import shutil
import textwrap


SOURCE = "c4db1118d5a777ecf15bdb2597fbcecac45d050562edfc152a4f7020d95e4157"
PROBE = Path(__file__).with_name("nas") / "NasAlarmProbe.java"


def checked_source(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected regular source {path.name}")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Unexpected r2 source {path.name}")
    return raw.decode("utf-8")


def edit(text, *, probe=False):
    """Reuse the driver path's tracking, cancellation, timeout and single count decrement."""
    case = "                case ALARM_EVENT: {\n"
    next_case = "                case SEND_NEXT_ALARM_CLOCK_CHANGED:\n"
    trigger = "                        triggerAlarmsLocked(triggerList, nowELAPSED);\n"
    if any(text.count(anchor) != 1 for anchor in (case, next_case, trigger)):
        raise ValueError("Missing or repeated r2 Handler boundary")
    start = text.index(trigger) + len(trigger)
    end = text.index(next_case)
    old = text[start:end]
    if (text.index(case) >= start or not old.startswith("                        updateNextAlarmClockLocked();\n")
            or old.count("getAlarmOperationBundle(alarm)") != 1
            or old.count("decrementAlarmCount(alarm.uid, 1);") != 1):
        raise ValueError("Unexpected r2 Handler delivery loop")
    dispatch = """                        deliverAlarmsLocked(triggerList, nowELAPSED);
                        rescheduleKernelAlarmsLocked();
                        updateNextAlarmClockLocked();
                    }
"""
    if probe:
        dispatch += ("                    NasAlarmProbe.afterDispatch(getContext(), this, "
                     "mInjector.isAlarmDriverPresent());\n")
    return text[:start] + dispatch + """                    break;
                }

""" + text[end:]


def guard_dump(text):
    """Without a driver r2's JNI getNextAlarm dereferences a null AlarmImpl."""
    kernel = """            pw.print("Next kernel non-wakeup alarm: ");
            TimeUtils.formatDuration(mInjector.getNextAlarm(ELAPSED_REALTIME), pw);
            pw.println();
            pw.print("Next kernel wakeup alarm: ");
            TimeUtils.formatDuration(mInjector.getNextAlarm(ELAPSED_REALTIME_WAKEUP), pw);
            pw.println();
"""
    if text.count(kernel) != 1 or text.count("mInjector.getNextAlarm(") != 2:
        raise ValueError("Unexpected r2 kernel alarm diagnostics")
    return text.replace(kernel, "            if (mInjector.isAlarmDriverPresent()) {\n" +
                        textwrap.indent(kernel, "    ") + """            } else {
                pw.println("Kernel alarms unavailable (Handler fallback)");
            }
""")


def stage(source, work, *, probe=False):
    text = guard_dump(edit(checked_source(source, SOURCE), probe=probe))
    work.mkdir(mode=0o700)
    if probe:
        shutil.copyfile(PROBE, work / PROBE.name)
    output = work / "AlarmManagerService.java"
    with output.open("x", encoding="utf-8") as stream:
        stream.write(text)
    return output


def receipts(trace, audit, *, server, ui, uid):
    """Check callback and blank-user evidence only. Process stability is a separate gate."""
    if server <= 1 or ui <= 1 or server == ui or not 10000 <= uid < 20000:
        raise ValueError("Expected distinct SystemServer and application identities")
    expected = f"app find lock_settings uid={uid} pid={ui} pkg=com.android.systemui allowed=1"
    grants = [line for line in audit.splitlines() if line.startswith("app find lock_settings ")
              and line.endswith(" allowed=1")]
    if set(grants) != {expected}:
        raise ValueError("Missing, foreign or restarted SystemUI lookup")
    prefix = rf"^\S+\s+\S+\s+{server}\s+\d+\s+I\s+CM17Check:\s+"
    messages = re.findall(prefix + r"(.+)$", trace, re.M)
    if f"blank user read complete pid={ui} uid={uid}" not in messages:
        raise ValueError("No matching successful read")
    events = [s for s in messages if s.startswith(("scheduled ", "received "))]
    if len(events) != 3 or events[0] != "scheduled both after Handler dispatch":
        raise ValueError("Expected one scheduled pair and exactly two callbacks")
    delays = []
    for kind, earliest in (("listener", 1700), ("broadcast", 3600)):
        matches = [int(m[1]) for event in events[1:]
                   if (m := re.fullmatch(rf"received {kind} ms=(\d+)", event))]
        if len(matches) != 1 or matches[0] < earliest:
            raise ValueError(f"Missing, repeated or early {kind} receipt")
        delays.append(matches[0])
    return tuple(delays)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--probe", action="store_true", help="include two alarms for the blank NAS instance")
    args = parser.parse_args()
    print(stage(args.source, args.work, probe=args.probe))
