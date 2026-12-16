"""Exercise the pinned r2 Handler and its dispatch branches in an isolated host JVM."""

import argparse
from pathlib import Path
import subprocess
import tempfile

import nas_alarm


def fragment(text, start, stop):
    pos = text.index(start)
    return text[pos:text.index(stop, pos)]


def comparison(source):
    original = nas_alarm.checked_source(source, nas_alarm.SOURCE)
    guarded = nas_alarm.guard_dump(original)
    delivery = original[original.index("public void deliverLocked(Alarm alarm,"):]
    # Use the real callback and cancellation branches. The fixture supplies the Android
    # endpoints, elapsed time and tracking counters, without a Binder service or kernel timer.
    sections = {
        "DUMP_STOCK": fragment(original, '            pw.print("Next kernel non-wakeup alarm: ");',
                               '            pw.print("Last wakeup: ");'),
        "DUMP_FIXED": fragment(guarded[guarded.index('pw.print("Next wakeup alarm: ");'):],
                               "            if (mInjector.isAlarmDriverPresent()) {",
                               '            pw.print("Last wakeup: ");'),
        "BUNDLE": fragment(original, "private Bundle getAlarmOperationBundle(Alarm alarm)",
                           "    @VisibleForTesting"),
        "DISPATCH": fragment(original, "void deliverAlarmsLocked(ArrayList<Alarm> triggerList,",
                             "    @VisibleForTesting"),
        "TRACKER": fragment(delivery, "                if (alarm.operation != null) {",
                            "            } finally {"),
        "ORIGINAL": fragment(original, "case ALARM_EVENT: {", "case SEND_NEXT_ALARM_CLOCK_CHANGED:"),
        "CANDIDATE": fragment(nas_alarm.edit(original), "case ALARM_EVENT: {",
                              "case SEND_NEXT_ALARM_CLOCK_CHANGED:"),
    }
    template = Path(__file__).with_name("nas") / "AlarmComparison.java.in"
    result = template.read_text()
    for name, code in sections.items():
        anchor = "// " + name
        if result.count(anchor) != 1:
            raise ValueError(f"Missing or duplicate fixture section {name}")
        result = result.replace(anchor, code)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as scratch:
        program = Path(scratch) / "AlarmComparison.java"
        program.write_text(comparison(args.source))
        subprocess.run(["java", program], check=True)
