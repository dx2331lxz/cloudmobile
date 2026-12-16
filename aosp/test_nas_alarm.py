"""Check the isolated r2 fallback. No Android image or live service required."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from container17.diagnostic import nas_alarm


class AlarmFixtureTests(unittest.TestCase):
    def test_kernel_dump_checks_driver_before_either_native_read(self):
        lines = (
            '            pw.print("Next kernel non-wakeup alarm: ");\n'
            '            TimeUtils.formatDuration(mInjector.getNextAlarm(ELAPSED_REALTIME), pw);\n'
            '            pw.println();\n'
            '            pw.print("Next kernel wakeup alarm: ");\n'
            '            TimeUtils.formatDuration(mInjector.getNextAlarm(ELAPSED_REALTIME_WAKEUP), pw);\n'
            '            pw.println();\n'
        )
        source = "before();\n" + lines + "after();\n"
        result = nas_alarm.guard_dump(source)
        self.assertTrue(result.startswith("before();\n            if (mInjector.isAlarmDriverPresent()) {\n"))
        body, unavailable = result.split("} else {")
        self.assertEqual(body.split("{\n", 1)[1].strip().split(), lines.split())
        self.assertIn("Kernel alarms unavailable", unavailable)
        self.assertNotIn("getNextAlarm(", unavailable)
        self.assertTrue(unavailable.endswith("}\nafter();\n"))
        for bad in (source * 2, result, source.replace("REALTIME_WAKEUP", "REALTIME"),
                    source + "mInjector.getNextAlarm(OTHER);", "unrecognized"):
            with self.assertRaises(ValueError):
                nas_alarm.guard_dump(bad)

    def test_real_receipts_require_one_delivery_per_type_and_the_same_app_process(self):
        def event(message):
            return "12-16 04:58:00.100  1472  1490 I CM17Check: " + message + "\n"

        ok = "".join(event(s) for s in (
            "blank user read complete pid=4502 uid=10064",
            "scheduled both after Handler dispatch",
            "received listener ms=1712",
            "received broadcast ms=3663",
        ))
        app = "app find lock_settings uid=10064 pid=4502 pkg=com.android.systemui allowed=1\n"

        def check(trace, audit):
            return nas_alarm.receipts(trace, audit, server=1472, ui=4502, uid=10064)

        self.assertEqual(check(ok, app), (1712, 3663))
        for bad in (ok.replace("1472", "1473"), ok.replace("pid=4502", "pid=4503"),
                    ok.replace("10064", "10065"), ok.replace("1712", "1699"),
                    ok.replace("3663", "3599"), ok.replace("received listener", "skipped listener"),
                    ok.replace("received broadcast", "pending broadcast"),
                    ok + event("received listener ms=4500"), ok + event("received broadcast ms=5000")):
            with self.assertRaises(ValueError):
                check(bad, app)
        for bad in ("", app.replace("4502", "4504"), app.replace("10064", "10036"),
                    app.replace("allowed=1", "allowed=0"), app.replace("systemui", "launcher3"),
                    app + app.replace("systemui", "provision")):
            with self.assertRaises(ValueError):
                check(ok, bad)

    def test_handler_reuses_locked_dispatch_and_rearms(self):
        before = "native();\n                case ALARM_EVENT: {\n"
        after = "                case SEND_NEXT_ALARM_CLOCK_CHANGED:\nother();"
        source = before + "                    synchronized (mLock) {\n" + (
            "                        final long nowELAPSED = mInjector.getElapsedRealtimeMillis();\n"
            "                        triggerAlarmsLocked(triggerList, nowELAPSED);\n"
            "                        updateNextAlarmClockLocked();\n"
            "                    }\n\n"
            "                    // now trigger the alarms without the lock held\n"
            "                    for (int i = 0; i < triggerList.size(); i++) {\n"
            "                        final Bundle bundle = getAlarmOperationBundle(alarm);\n"
            "                        decrementAlarmCount(alarm.uid, 1);\n"
            "                    }\n"
            "                    break;\n"
            "                }\n\n"
        ) + after
        result = nas_alarm.edit(source)
        self.assertTrue(result.startswith(before))
        self.assertTrue(result.endswith(after))
        self.assertEqual(result.split("synchronized (mLock) {")[1].split("}")[0].split(), """
            final long nowELAPSED = mInjector.getElapsedRealtimeMillis();
            triggerAlarmsLocked(triggerList, nowELAPSED);
            deliverAlarmsLocked(triggerList, nowELAPSED);
            rescheduleKernelAlarmsLocked();
            updateNextAlarmClockLocked();
        """.split())
        self.assertNotIn("getAlarmOperationBundle", result)
        self.assertNotIn("decrementAlarmCount", result)
        self.assertEqual(result.count("break;"), 1)
        self.assertNotIn("NasAlarmProbe", result)
        observed = nas_alarm.edit(source, probe=True)
        probe = "                    NasAlarmProbe.afterDispatch(getContext(), this, mInjector.isAlarmDriverPresent());\n"
        self.assertEqual(observed.count(probe), 1)
        self.assertEqual(observed.replace(probe, ""), result)
        self.assertLess(observed.index("}", observed.index("synchronized (mLock)")), observed.index(probe))
        for changed in (source * 2, result, source.replace("ALARM_EVENT", "OTHER"),
                        source.replace("triggerList, nowELAPSED", "triggerList, other"),
                        source.replace("getAlarmOperationBundle(alarm)", "other(alarm)")):
            with self.assertRaises(ValueError):
                nas_alarm.edit(changed)

    def test_source_identity_and_private_output(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "AlarmManagerService.java"
            source.write_text("unverified")
            link = source.with_suffix(".link")
            link.symlink_to(source)
            for candidate in (source, link):
                with self.assertRaises(ValueError):
                    nas_alarm.stage(candidate, Path(temp) / "new")
            with patch.object(nas_alarm, "checked_source", return_value="original"), \
                    patch.object(nas_alarm, "edit", return_value="new"), \
                    patch.object(nas_alarm, "guard_dump", return_value="guarded"):
                with self.assertRaises(FileExistsError):
                    nas_alarm.stage(source, Path(temp))
            self.assertEqual(source.read_text(), "unverified")
            self.assertFalse((Path(temp) / "new").exists())
