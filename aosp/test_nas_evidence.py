"""Host-only tests of the sources used to verify the offline desktop."""

import struct
import unittest
import zlib

if __package__:
    from .container17.desktop import evidence
else:
    from container17.desktop import evidence


KMSG = """<6>init: ... started service 'zygote_secondary' has pid 204
<6>init: ... started service 'zygote' has pid 226
cm17-desktop identity zygote 204:125
cm17-desktop identity zygote64 226:231
cm17-desktop identity system_server 281:318
cm17-desktop identity com.android.systemui 329:412
cm17-desktop identity com.android.launcher3 356:487
"""
LOG = """12-16 03:00:00.001   226   226 I Zygote  : System server process 281 has been created
12-16 03:00:10.012   281   312 I ActivityManager: Start proc 329:com.android.systemui/u0a69 for service
12-16 03:00:11.123   281   312 I ActivityManager: Start proc 356:com.android.launcher3/u0a70 for service
"""


EVENTS = """12-16 03:00:10.012   281   312 I am_proc_start: [0,329,10069,com.android.systemui,service,foo]
12-16 03:00:10.987   281   314 I am_proc_bound: [0,329,com.android.systemui]
12-16 03:00:11.123   281   312 I am_proc_start: [0,356,10070,com.android.launcher3,service,bar]
12-16 03:00:11.999   281   314 I am_proc_bound: [0,356,com.android.launcher3]
"""


class NasEvidenceTests(unittest.TestCase):
    def test_original_five_processes_only(self):
        evidence.check_starts(KMSG, LOG)
        for source in (KMSG, LOG):
            for line in source.splitlines(keepends=True):
                for changed in (source.replace(line, ""), source + line):
                    with self.subTest(line=line, changed=changed), self.assertRaises(ValueError):
                        evidence.check_starts(changed if source == KMSG else KMSG, changed if source == LOG else LOG)
        for original in ("204", "226", "281", "329", "356"):
            with self.assertRaises(ValueError):
                evidence.check_starts(KMSG.replace(original, "501", 1), LOG)
        for changed in (LOG.replace("281   312", "282   312"), LOG.replace("226   226", "301   301"),
                        LOG.replace("u0a70", "u10a70"), LOG.replace("329:", "481:")):
            with self.assertRaises(ValueError):
                evidence.check_starts(KMSG, changed)

    def test_bindings_require_matching_server_user_pid_and_name(self):
        self.assertEqual(evidence.check_bindings(KMSG, LOG, EVENTS), 2)
        lines = EVENTS.splitlines(keepends=True)
        for events in ("", EVENTS + lines[0], EVENTS + lines[1], "".join(lines[2:]),
                       lines[1] + lines[0] + "".join(lines[2:]), EVENTS.replace("281   314", "280   314"),
                       EVENTS.replace("[0,", "[1,"), EVENTS.replace("329,", "334,"),
                       EVENTS.replace("systemui", "system"), EVENTS.replace("bound", "start_timeout"),
                       EVENTS + lines[1].replace("am_proc_bound", "am_crash")):
            with self.subTest(events=events), self.assertRaises(ValueError):
                evidence.check_bindings(KMSG, LOG, events)
        for line in lines:
            with self.assertRaises(ValueError):
                evidence.check_bindings(KMSG, LOG, EVENTS.replace(line, ""))

    def test_bindings_check_each_restart_and_reject_missing_logs(self):
        log = LOG + LOG.splitlines(keepends=True)[1].replace("329:", "485:")
        events = EVENTS + EVENTS.split("12-16 03:00:11", 1)[0].replace("329,", "485,")
        self.assertEqual(evidence.check_bindings(KMSG, log, events), 3)
        for missing in (LOG, "", log + log):
            with self.assertRaises(ValueError):
                evidence.check_bindings(KMSG, missing, events)

    def test_capture_rejects_blank_and_truncated_frames(self):
        black = b"\0\0\0\xff" * (720 * 1280)
        bars_only = b"\xff\xff\xff\xff" * (720 * 60) + black[720 * 60 * 4:]
        specks = b"".join(bytes((i, 0, 0, 255)) for i in range(16))
        dark = black[:500000] + specks + black[500000 + len(specks):]
        for pixels in (b"", black, black[:-1], black + b"!", bytes(len(black)), bars_only, dark):
            with self.assertRaises(ValueError):
                evidence.capture(evidence.HEADER + pixels)

    def test_capture_is_lossless(self):
        row = b"".join(bytes([i % 256, 0, 0, 255]) for i in range(720))
        raw = struct.pack("<4I", 720, 1280, 1, 1) + row * 1280
        with self.assertRaises(ValueError):
            evidence.capture(b"\0" * 16 + raw[16:])
        png = evidence.capture(raw)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        start = png.index(b"IDAT") + 4
        self.assertEqual(zlib.decompress(png[start:]), (b"\0" + row) * 1280)
