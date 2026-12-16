"""Host-only tests of the sources used to verify the offline desktop."""

import struct
import unittest
import zlib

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
