"""Offline checks for the non-production KeyMint overlay."""

from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from container17.diagnostic.keymint import check_identity, check_manifest


def manifest():
    root = ET.Element("manifest", type="device")
    for module, interface, version in (
            ("keymint", "IKeyMintDevice", 5), ("keymint", "IRemotelyProvisionedComponent", 3),
            ("secureclock", "ISecureClock", 1), ("sharedsecret", "ISharedSecret", 1)):
        hal = ET.SubElement(root, "hal", format="aidl")
        ET.SubElement(hal, "name").text = "android.hardware.security." + module
        if version != 1:
            ET.SubElement(hal, "version").text = str(version)
        ET.SubElement(hal, "fqname").text = interface + "/default"
    return root


class KeyMintTests(unittest.TestCase):
    def test_frozen_device_manifest(self):
        check_manifest(manifest())
        for kind in ("framework", "version", "instance", "missing", "duplicate", "extra"):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                root = manifest()
                if kind == "framework":
                    root.set("type", "framework")
                elif kind == "version":
                    root[0].find("version").text = "6"
                elif kind == "instance":
                    root[0].find("fqname").text = "IKeyMintDevice/strongbox"
                elif kind == "missing":
                    root.remove(root[-1])
                elif kind == "duplicate":
                    root.append(root[0])
                else:
                    ET.SubElement(root[0], "fqname").text = "IKeyMintDevice/other"
                check_manifest(root)

    def test_dedicated_identity_checks_partitions_and_apex(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            apex = root / "apex"
            for tree in ("system", "vendor", "product", "system_ext", "apex/test"):
                etc = root / tree / "etc"
                (etc / "init").mkdir(parents=True)
                for db in ("passwd", "group"):
                    (etc / db).write_text("other:x:12900:12900:\n")
            check_identity(root, apex)
            for rel, rule in (("product/etc/passwd", "service:x:2900:1000:"),
                              ("system_ext/etc/group", "service:x:2900:"),
                              ("vendor/etc/init/a.rc", "    user oem_2900"),
                              ("apex/test/etc/init/b.rc", "    group shell 2900")):
                path = root / rel
                path.write_text(rule + "\n")
                with self.subTest(rule=rule), self.assertRaises(ValueError):
                    check_identity(root, apex)
                path.write_text("")
            (root / "vendor/etc/passwd").unlink()
            with self.assertRaises(ValueError):
                check_identity(root, apex)
