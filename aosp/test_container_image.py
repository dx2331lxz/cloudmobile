from io import BytesIO
import tarfile
import unittest

from container17 import verify_image


class ImageTests(unittest.TestCase):
    @staticmethod
    def fixture(arch=62, mode=0o755, omit="", capability="test", prefix=""):
        data = BytesIO()
        with tarfile.open(fileobj=data, mode="w") as archive:
            for path in ["init", "system/bin/init", "system/build.prop", "vendor/build.prop", "product/etc/build.prop",
                         "system_ext/etc/build.prop", "system/bin/helper"]:
                if path == omit:
                    continue
                member = tarfile.TarInfo(prefix + path)
                payload = b"example"
                if path == "init":
                    member.type, member.linkname = tarfile.SYMTYPE, "/system/bin/init"
                    payload = b""
                if path == "system/bin/init":
                    payload = bytes.fromhex("7f454c460201") + bytes(12) + arch.to_bytes(2, "little") + bytes(44)
                    member.mode = mode
                if path.endswith("helper"):
                    member.uid = 1000
                    if capability:
                        member.pax_headers["SCHILY.xattr.security.capability"] = capability
                member.size = len(payload)
                archive.addfile(member, BytesIO(payload))
        data.seek(0)
        return data

    def test_export(self):
        verify_image.compare(self.fixture(prefix="./"), self.fixture())

    def test_reject_changes(self):
        for args in [{"mode": 0o644}, {"omit": "vendor/build.prop"}, {"capability": ""},
                     {"capability": "other"}, {"omit": "init"}, {"arch": 183}]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                verify_image.compare(self.fixture(), self.fixture(**args))

    def test_reject_bad_input_even_if_export_matches(self):
        for args in [{"arch": 183}, {"mode": 0o644}, {"omit": "system_ext/etc/build.prop"},
                     {"prefix": "../"}]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                verify_image.compare(self.fixture(**args), self.fixture(**args))
