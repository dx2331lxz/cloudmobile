"""Offline fixtures for the isolated KeyMint module submission."""

import unittest
import xml.etree.ElementTree as ET

from container17.diagnostic.apex import REQUIRED, describe
from container17.diagnostic.module_inventory import inventory, module_der


class ModuleInventoryTests(unittest.TestCase):
    def test_android_der_and_signed_integer_width(self):
        # r2 system/security/keystore2/src/maintenance/tests.rs, same_name_length
        entries = {"com.android.wifi": 2, "com.android.virt": 1}
        self.assertEqual(module_der(entries).hex(),
                         "312e30150410636f6d2e616e64726f69642e76697274020101"
                         "30150410636f6d2e616e64726f69642e77696669020102")
        self.assertEqual(module_der({"a": 128}).hex(), "3109300704016102020080")
        for version in (0, -1, 2**63):
            with self.assertRaises(ValueError):
                module_der({"a": version})

    def test_exact_inventory(self):
        trusted = {f"system/apex/{n}.capex": {"name": n, "version": 3} for n in REQUIRED}
        root = ET.Element("apex-info-list")
        for path, manifest in trusted.items():
            ET.SubElement(root, "apex-info", describe(manifest, path, set()))
        xml = ET.tostring(root)
        self.assertEqual(inventory(xml, trusted), dict.fromkeys(REQUIRED, 3))
        for key, value in (("isActive", "false"), ("versionCode", "4"), ("isFactory", "false"),
                           ("partition", "PRODUCT"), ("modulePath", "/data/a.apex")):
            changed = ET.fromstring(xml)
            changed[0].set(key, value)
            with self.subTest(key=key), self.assertRaises(ValueError):
                inventory(ET.tostring(changed), trusted)
        root.append(root[0])
        with self.assertRaises(ValueError):
            inventory(ET.tostring(root), trusted)
        del root[-2:]
        with self.assertRaises(ValueError):
            inventory(ET.tostring(root), trusted)
