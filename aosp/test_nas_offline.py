"""Host checks for the isolated NAS copies. No devices, mounts or system services."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from container17.diagnostic import build_offline_maps as maps, nas_inputs, offline_dns, rebuild


DIAG = Path(__file__).resolve().parent / "container17/diagnostic"
FEATURES = ("PLATFORM_SERVICES", "POWER_INSTALL", "COMPOSER", "MINIGBM", "HEALTH", "POWER_HAL",
            "SUPERVISION", "ARTD", "JOINT_DISPLAY", "NETD_LISTENER", "OFFLINE_DNS", "NAS_OFFLINE")


class NasOfflineTests(unittest.TestCase):
    def test_joint_mode_is_explicit_and_requires_all_dependencies(self):
        flags = [True] * 8
        self.assertTrue(rebuild.check_modes(*flags, joint_netd=True, nas_offline=True))
        for index in range(len(flags)):
            incomplete = flags.copy()
            incomplete[index] = False
            with self.subTest(index=index), self.assertRaises(ValueError):
                rebuild.check_modes(*incomplete, joint_netd=True, nas_offline=True)
        for extra in ({}, {"offline_dns": True}, {"netd_listener": True, "joint_netd": True}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                rebuild.check_modes(*flags, nas_offline=True, **extra)

    def test_joint_policy_and_live_service_owners(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            (work / "platform_services.inc").write_text('"system_server_dumper", "audio",\n')
            binary = work / "policy"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                            "-I", DIAG, "-I", work, *(f"-DCM17_{name}=1" for name in FEATURES),
                            DIAG / "nas/policy_test.cpp", "-o", binary], check=True)
            subprocess.run([binary], cwd=work, check=True)

    def test_only_joint_manager_checks_audio_owners(self):
        stock = ('#include "ServiceManager.h"\nStatus ServiceManager::addService() {\n'
                 '    auto ctx = mAccess->getCallingContext();\n}\n')
        with tempfile.TemporaryDirectory() as temp, patch.object(offline_dns, "verify"):
            work = Path(temp)
            manager, access = Path("ServiceManager.cpp"), Path("Access.cpp")
            for joint in (False, True):
                (work / access).write_text("return cm17::CanFind(ctx.uid);")
                with patch.object(Path, "read_text", autospec=True,
                                  side_effect=["return cm17::CanFind(ctx.uid);", stock]):
                    offline_dns.stage_manager(work, manager, access, nas_offline=joint)
                result = (work / manager).read_text()
                self.assertEqual(result.count("cm17::NetworkOwnerAllowed("), 1)
                self.assertEqual(result.count("cm17::AudioOwnerAllowed("), int(joint))
                self.assertIn("cm17::CanFind(ctx.uid, name)", (work / access).read_text())

    def test_listener_requires_the_exact_r2_block_and_offline_checks(self):
        original = """        if (mDeps.isAtLeast26Q2()) {
            mLocalNetEventListener = mDeps.getLocalNetEventListener(
                    mContext.getPackageManager(),
                    mContext.getSystemService(AppOpsManager.class),
                    mHandler.getLooper());
        } else {
            mLocalNetEventListener = null;
        }"""
        modified = maps.edit_localnet("before\n" + original + "\nafter")
        self.assertTrue(modified.startswith("before\n") and modified.endswith("\nafter"))
        self.assertNotIn("mDeps.getLocalNetEventListener", modified)
        for marker in ("myUid() != 1000", '"userdebug"', "/.dockerenv", "/sys/fs/bpf/netd_shared",
                       "/dev/socket/dnsproxyd", "/proc/self/net/dev", 'startsWith("lo:")',
                       "cmReader.readLine() != null", maps.LOCALNET_MARKER):
            self.assertLess(modified.index(marker), modified.index("mLocalNetEventListener = null;"))
        for invalid in (original * 2, original.replace("isAtLeast26Q2", "isAtLeast27"), modified):
            with self.assertRaises(ValueError):
                maps.edit_localnet(invalid)
        self.assertNotIn(maps.CS, maps.INPUTS)

    def test_volume_table_shape_and_validation(self):
        tables = ET.fromstring('<tables><reference name="curve"><point>0,-3200</point>'
                               '<point>100,0</point></reference></tables>')
        volumes = ET.Element("volumes")
        for name in ["PATCH", "REROUTING", *"ABCDEFGHIJKL"]:
            for device in ("HEADSET", "SPEAKER", "EARPIECE", "EXT_MEDIA", "HEARING_AID"):
                ET.SubElement(volumes, "volume", stream=f"AUDIO_STREAM_{name}",
                              deviceCategory="DEVICE_CATEGORY_" + device, ref="curve")
        result = nas_inputs.volume_curves(tables, volumes)
        self.assertEqual(result.count("volumeGroups.emplace_back()"), 14)
        self.assertEqual(result.count("volumeCurves.emplace_back()"), 70)
        self.assertEqual(result.count("g.maxIndex=100"), 2)
        tables[0][1].text = "100,1"
        with self.assertRaisesRegex(ValueError, "Invalid volume points"):
            nas_inputs.volume_curves(tables, volumes)
        tables[0][1].text = "100,0"
        volumes.append(volumes[0])
        with self.assertRaisesRegex(ValueError, "duplicate device"):
            nas_inputs.volume_curves(tables, volumes)
        del volumes[-2:]
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            nas_inputs.volume_curves(tables, volumes)

    def test_no_outputs_on_wrong_or_linked_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            first = root / nas_inputs.DUMB
            first.parent.mkdir(parents=True)
            first.write_text("other release")
            for linked in (False, True):
                if linked:
                    first.symlink_to(first.rename(first.with_suffix(".copy")))
                with self.assertRaises(ValueError):
                    nas_inputs.prepare(root, root)
                self.assertFalse(list(root.glob("nas-offline-*")))

    def test_audio_config_declares_only_three_software_interfaces(self):
        rc = (DIAG / "nas/cm17-audio.rc").read_text().strip().split("\n\n")
        self.assertEqual(len(rc), 2)
        for block, service in zip(rc, ("cm17-audio", "audioserver")):
            self.assertEqual(block.splitlines()[0], f"service {service} /system/bin/{service}")
            for directive in ("user audioserver", "group audioserver", "disabled", "oneshot"):
                self.assertIn("    " + directive, block.splitlines())
            self.assertNotIn("capabilities", block)
        self.assertIn("setenv CM17_AUDIO_OFFLINE 1", rc[0])
        manifest = ET.parse(DIAG / "nas/cm17-audio.xml")
        services = [(hal.findtext("name"), hal.findtext("version"), item.text)
                    for hal in manifest.findall("hal") for item in hal.findall("fqname")]
        self.assertCountEqual(services, [
            ("android.hardware.audio.core", "5", "IConfig/default"),
            ("android.hardware.audio.core", "5", "IModule/default"),
            ("android.hardware.audio.effect", "5", "IFactory/default"),
        ])
