"""Offline tests for the two stock services used before the paired Zygotes."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from container17.diagnostic import apex_reader, power_install


class StockServices(unittest.TestCase):
    def test_extract_only_one_service(self):
        for name, block in power_install.STOCK.items():
            original = block + "\non init\n    chown system system /sys/power/state\n"
            result = power_install.service(name, original)
            self.assertEqual(result, block.replace(" BLOCK_SUSPEND", "").replace(" DAC_READ_SEARCH", ""))
            for bad in (original.replace("user ", "user shell #"), original.replace("capabilities", "priority"),
                        original.replace("capabilities", "capabilities SYS_NICE"), original + block):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    power_install.service(name, bad)

    def test_directory_selection(self):
        raw = "on post-fs-data\n" + "".join("    mkdir " + d + "\n" for d in power_install.DIRS)
        result = power_install.layout(raw + "    start something_else\n")
        self.assertEqual(len(result.splitlines()), 10)
        self.assertNotIn("encryption=", result)
        self.assertIn("    mkdir /data/misc/installd 0700 root root\n", result)
        for bad in (raw + raw, raw.replace("0700", "0777"), raw.replace("encryption=Require", ""),
                    raw.replace("/data/user ", "/data/other ")):
            with self.assertRaises(ValueError):
                power_install.layout(bad)

    def test_reject_changed_input(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "config"
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                power_install.checked(path, "0" * 64)

    def test_apex_reader_rejects_unverified_packages_before_generation(self):
        with TemporaryDirectory() as tmp, patch.object(apex_reader.module_inventory, "prepare") as prepare:
            root = Path(tmp)
            (root / "packages.sha256").write_text("not the approved factory set\n")
            with self.assertRaisesRegex(ValueError, "Unverified"):
                apex_reader.generate(root, root, root)
            prepare.assert_not_called()
            self.assertFalse((root / "verified_apex.inc").exists())
