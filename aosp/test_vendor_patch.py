"""The legacy container image may only receive the verified vendor date."""

import unittest

from container17.diagnostic.vendor_patch import overlay


def dump(date="", product="cloudmobile_x86_64", extra=""):
    return (
        f"TARGET_PRODUCT='{product}'\n"
        "PLATFORM_SECURITY_PATCH='2026-12-05'\n"
        f"VENDOR_SECURITY_PATCH='{date}'\n"
        "BOOT_SECURITY_PATCH=''\n"
        f"ADDITIONAL_VENDOR_PROPERTIES='foo=bar ro.vendor.build.security_patch={date} x=y{extra}'\n"
    )


class VendorPatchTests(unittest.TestCase):
    system = b"ro.build.version.security_patch=2026-12-05\n"
    vendor = b"# original\nro.vendor.build.security_patch=\nlast=value\n"
    after = dump("2026-12-05")

    def test_one_change(self):
        self.assertEqual(overlay(self.system, self.vendor, dump(), self.after),
                         b"# original\nro.vendor.build.security_patch=2026-12-05\nlast=value\n")

    def test_reject_other_product_date_or_property(self):
        for changed in (dump("2026-12-05", "other"), dump("2026-11-05"), dump(),
                        dump("2026-12-05", extra=" extra=1"), self.after.replace("BOOT_SECURITY_PATCH=''",
                        "BOOT_SECURITY_PATCH='2026-12-05'"), self.after + self.after):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                overlay(self.system, self.vendor, dump(), changed)

    def test_reject_missing_duplicate_and_populated_dates(self):
        for system, vendor in ((b"", self.vendor), (self.system * 2, self.vendor), (self.system, b""),
                               (self.system, self.vendor * 2),
                               (self.system, self.vendor.replace(b"patch=", b"patch=2026-12-05"))):
            with self.subTest(system=system, vendor=vendor), self.assertRaises(ValueError):
                overlay(system, vendor, dump(), self.after)
