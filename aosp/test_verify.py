from io import BytesIO
import unittest
import xml.etree.ElementTree as ET

import verify


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.root = ET.parse(verify.LOCK).getroot()

    def export(self):
        return BytesIO(ET.tostring(self.root))

    def test_full_linux_export(self):
        self.assertEqual(verify.verify_manifest(self.export()), 1086)
        self.assertIsNone(self.root.find("superproject"))
        self.assertEqual(self.root.find("remote").get("fetch"), "https://android.googlesource.com/")

    def test_sample_does_not_qualify_as_full(self):
        for p in self.root.findall("project"):
            if p.get("path", p.get("name")) not in verify.SAMPLE:
                self.root.remove(p)
        self.assertEqual(verify.verify_manifest(self.export(), sample=True), 4)
        with self.assertRaises(ValueError):
            verify.verify_manifest(self.export())

    def test_unpinned_or_wrong_commit(self):
        for revision in ["", "refs/tags/android-17.0.0_r2", "0" * 40]:
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                self.root.find("project").set("revision", revision)
                verify.verify_manifest(self.export())

    def test_duplicate_or_extra_path(self):
        project = self.root.find("project")
        self.root.append(project)
        with self.assertRaises(ValueError):
            verify.verify_manifest(self.export())
        self.root.remove(project)
        ET.SubElement(self.root, "project", name="unexpected", revision="1" * 40)
        with self.assertRaises(ValueError):
            verify.verify_manifest(self.export())


class ContainerBootTests(unittest.TestCase):
    fingerprint = "CloudMobile/cloudmobile_x86_64/cloudmobile_x86_64:17/CP4A.261205.010/abc:userdebug/test-keys"
    baseline = {
        "sys.boot_completed": "1",
        "init.svc.bootanim": "stopped",
        "service.bootanim.exit": "1",
        "ro.build.version.release": "17",
        "ro.build.version.codename": "REL",
        "ro.build.version.sdk": "37",
        "ro.build.version.sdk_full": "37.2",
        "ro.build.version.security_patch": "2026-12-05",
        "ro.vendor.build.security_patch": "2026-12-05",
        "ro.build.id": "CP4A.261205.010",
        "ro.build.type": "userdebug",
        "ro.product.cpu.abi": "x86_64",
        "ro.product.device": "cloudmobile_x86_64",
        "ro.product.name": "cloudmobile_x86_64",
        "ro.dalvik.vm.native.bridge": "0",
        "ro.build.fingerprint": fingerprint,
        "ro.build.version.incremental": "abc",
    }

    def properties(self, **changes):
        props = {**self.baseline, **changes}
        return "\n".join(f"[{key}]: [{value}]" for key, value in props.items() if value is not None)

    def test_container_and_reference_are_distinct(self):
        verify.verify_container_properties(self.properties(), self.fingerprint)
        with self.assertRaises(ValueError):
            verify.verify_boot(self.properties(), self.fingerprint)
        with self.assertRaises(ValueError):
            verify.verify_container_properties(self.properties(), BootTests.fingerprint)

    def test_container_requires_both_animation_properties(self):
        for key, values in [
            ("init.svc.bootanim", (None, "", "running", "stopping", "stopped ")),
            ("service.bootanim.exit", (None, "", "0", "01", "true")),
        ]:
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    verify.verify_container_properties(self.properties(**{key: value}), self.fingerprint)

    def test_j51b_animation_restarted_with_boot_completed_still_set(self):
        properties = self.properties(**{
            "sys.boot_completed": "1", "init.svc.bootanim": "running", "service.bootanim.exit": "0",
        })
        with self.assertRaises(ValueError):
            verify.verify_container_properties(properties, self.fingerprint)

    def test_container_rejects_conflicting_required_lines_in_either_order(self):
        valid = self.properties()
        for key, value in self.baseline.items():
            wrong = {"stopped": "running", "1": "0"}.get(value, "invalid")
            line = f"[{key}]: [{wrong}]"
            for position, text in [("first", f"{line}\n{valid}"), ("last", f"{valid}\n{line}")]:
                with self.subTest(key=key, wrong_line=position), self.assertRaises(ValueError):
                    verify.verify_container_properties(text, self.fingerprint)

    def test_container_mismatch(self):
        for key, value in [
            ("sys.boot_completed", "0"), ("ro.product.cpu.abi", "arm64-v8a"),
            ("ro.product.name", "aosp_cf_x86_64_phone"), ("ro.product.device", "vsoc_x86_64"),
            ("ro.dalvik.vm.native.bridge", "libndk_translation.so"),
            ("ro.build.version.sdk_full", "37.1"), ("ro.build.version.incremental", "def"),
            ("ro.build.fingerprint", BootTests.fingerprint),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify.verify_container_properties(self.properties(**{key: value}), self.fingerprint)

    def test_container_vendor_patch_tracks_platform(self):
        key = "ro.vendor.build.security_patch"
        missing = "\n".join(line for line in self.properties().splitlines() if not line.startswith(f"[{key}]"))
        for properties in (missing, self.properties(**{key: ""}), self.properties(**{key: "2026-11-05"})):
            with self.subTest(properties=properties), self.assertRaisesRegex(ValueError, key):
                verify.verify_container_properties(properties, self.fingerprint)


class BootTests(unittest.TestCase):
    fingerprint = "Android/aosp_cf_x86_64_phone/vsoc_x86_64:17/CP4A.261205.010/test1:userdebug/test-keys"

    def check(self, **overrides):
        props = {
            **verify.EXPECTED, "ro.build.fingerprint": self.fingerprint,
            "ro.build.version.incremental": "test1", "ro.dalvik.vm.native.bridge": "0",
            **overrides,
        }
        text = "\n".join(f"[{k}]: [{v}]" for k, v in props.items() if v is not None)
        verify.verify_boot(text, self.fingerprint)

    def test_native(self):
        self.check()

    def test_cuttlefish_does_not_require_container_animation_state(self):
        self.check(**{"init.svc.bootanim": None, "service.bootanim.exit": None})
        self.check(**{"init.svc.bootanim": "running", "service.bootanim.exit": "0"})

    def test_invalid_local_fingerprint(self):
        for invalid in ("test1/extra", "test1 extra", "test1\nextra", ""):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "unexpected build fingerprint"):
                verify.verify_boot("", self.fingerprint.replace("test1", invalid))

    def test_mismatch(self):
        for key, value in [
            ("sys.boot_completed", "0"), ("ro.build.version.sdk_full", "37.1"),
            ("ro.build.version.sdk_full", None), ("ro.build.version.security_patch", "2026-10-05"),
            ("ro.build.id", "CP3A"), ("ro.product.cpu.abi", "arm64-v8a"),
            ("ro.build.version.incremental", "test2"),
            ("ro.build.fingerprint", self.fingerprint.replace("test1", "test2")),
            ("ro.dalvik.vm.native.bridge", None),
            ("ro.dalvik.vm.native.bridge", "libndk_translation.so"),
        ]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.check(**{key: value})


if __name__ == "__main__":
    unittest.main()
