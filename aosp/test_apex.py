"""Offline tests for the diagnostic APEX inventory."""

from io import BytesIO
from pathlib import Path
import tarfile
import tempfile
import unittest

from container17.diagnostic.apex import describe, stage


class ApexTests(unittest.TestCase):
    def test_active_module_preserves_partition_and_version(self):
        path = "system_ext/apex/com.example.apackage.capex"
        attrs = describe({"name": "com.example.apackage", "version": "42"}, path, set())
        self.assertEqual(attrs["partition"], "SYSTEM_EXT")
        self.assertEqual(attrs["modulePath"], "/" + path)
        self.assertEqual(attrs["preinstalledModulePath"], "/" + path)
        self.assertEqual(attrs["versionCode"], "42")

    def test_invalid_and_duplicate_packages(self):
        manifest = {"name": "com.example", "version": 1}
        path = "vendor/apex/com.example.apex"
        modules = set()
        describe(manifest, path, modules)
        for other in ("data/apex/com.example.apex", "system/apex/com.example.apex",
                      "system/apex/com.example.testing.apex", "vendor/apex/../com.example.apex"):
            with self.subTest(path=other), self.assertRaises(ValueError):
                describe(manifest, other, modules)
        for change in ({"version": 0}, {"provideSharedApexLibs": True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                describe({**manifest, **change}, path, set())

    def test_no_partial_inventory_on_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            data = BytesIO()
            with tarfile.open(fileobj=data, mode="w"):
                pass
            data.seek(0)
            with self.assertRaisesRegex(ValueError, "Missing APEX"):
                stage(data, Path(temp))
            self.assertFalse(list(Path(temp).iterdir()))
