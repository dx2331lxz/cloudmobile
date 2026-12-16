"""Host controls for offline composer inputs and cross-process evidence."""

from pathlib import Path
import tempfile
import unittest

from container17.diagnostic.buffer_check import verify
from container17.diagnostic.composer_inputs import SOONG, vendor_inputs, verify as verify_file

ROUNDTRIP = """buffer parent=10 child=11
AHardwareBuffer_allocate=0
mapper pid=10 inode=67
pid=10 id=12 stride=64 write phase=0 matched=1 unlock=0
mapper pid=11 inode=67
pid=11 id=12 stride=64 read phase=0 matched=1 unlock=0
pid=11 id=12 stride=64 write phase=1 matched=1 unlock=0
pid=10 id=12 stride=64 read phase=1 matched=1 unlock=0
Round trip verified, zero layers and invalid socket rejected
"""


class ComposerTests(unittest.TestCase):
    def test_vendor_variant_and_uniqueness(self):
        name = "android.hardware.graphics.composer@2.1-resources.so"
        lib = SOONG / "example/android_vendor_x86_64_shared" / name
        self.assertEqual(list(vendor_inputs({name}, f"main.o {lib} libc.so")), [lib])
        for arg in ("", f"{lib} {lib}", str(lib).replace("_vendor_", "_"),
                    str(lib).replace("x86_64", "arm64"), str(lib).replace("example", "../escape"),
                    "untrusted/android_vendor_x86_64_shared/" + name):
            with self.subTest(response=arg), self.assertRaises(ValueError):
                list(vendor_inputs({name}, arg))

    def test_pin_rejects_changed_input_and_symlink(self):
        digest = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "source"
            path.write_bytes(b"abc")
            verify_file(path, digest)
            link = Path(temp) / "link"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                verify_file(link, digest)
            path.write_bytes(b"abc\n")
            with self.assertRaises(ValueError):
                verify_file(path, digest)

    def test_exchange_identity(self):
        verify(ROUNDTRIP, 67)
        for old, new in [("child=11", "child=10"), ("pid=11 inode", "pid=10 inode"),
                         ("inode=67", "inode=66"), ("id=12 ", "id=15 "), ("stride=64", "stride=36")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                verify(ROUNDTRIP.replace(old, new, 1), 67)

    def test_order_unlock_and_negative_controls(self):
        for report in ("", ROUNDTRIP * 2, ROUNDTRIP.replace("unlock=0", "unlock=1", 1),
                       ROUNDTRIP.replace("read phase=1", "read phase=0"),
                       ROUNDTRIP.replace("matched=1", "matched=0", 1),
                       ROUNDTRIP.replace("allocate=0", "allocate=1"),
                       ROUNDTRIP.replace("invalid socket rejected", "invalid socket accepted"),
                       ROUNDTRIP.replace("read phase=0", "write phase=0")):
            with self.assertRaises(ValueError):
                verify(report, 67)
