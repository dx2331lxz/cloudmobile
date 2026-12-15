"""Acceptance criteria for the offline P11 + B2 experiment."""

import itertools
import unittest

from container17.diagnostic import rebuild


class JointDisplayTests(unittest.TestCase):
    def test_one_offline_property_only(self):
        from container17.diagnostic.joint_display import no_system_other
        prefix = b"ro.build.version.sdk_full=37.2\nro.postinstall.fstab.prefix=/system\n"
        key = b"ro.cp_system_other_odex=1\n"
        suffix = b"dalvik.vm.useartservice=true\n"
        self.assertEqual(no_system_other(prefix + key + suffix),
                         prefix + b"ro.cp_system_other_odex=0\n" + suffix)
        for invalid in (prefix, key, prefix + key * 2, prefix + key.rstrip(),
                        prefix + key + b" ro.cp_system_other_odex=0\n",
                        prefix + key.replace(b"=1", b"=0")):
            with self.assertRaises(ValueError):
                no_system_other(invalid)

    def test_only_complete_pair_may_share_a_manager(self):
        standalone = {(False, False, False, False), (True, False, False, False),
                      (True, True, False, False), (False, False, True, False),
                      (False, False, True, True)}
        for flags in itertools.product((False, True), repeat=4):
            with self.subTest(flags=flags):
                if flags in standalone:
                    self.assertFalse(rebuild.check_modes(*flags))
                elif all(flags):
                    self.assertTrue(rebuild.check_modes(*flags))
                else:
                    with self.assertRaises(ValueError):
                        rebuild.check_modes(*flags)

    def test_positive_pid_scoped_progress_required(self):
        from container17.diagnostic.joint_display import verify_progress
        rows = [f"12-15 08:00:00.042  321  321 V SystemServerTiming: {name}" for name in (
            "StartDisplayManager", "StartDisplayManager took to complete: 12ms",
            "WaitForDisplay", "WaitForDisplay took to complete: 3ms", "StartDomainVerificationService")]
        verify_progress(321, "\n".join(rows))
        for bad in [rows[:-1], rows[1:], rows[::-1], rows + rows,
                    [*rows[:2], *rows[3:]], [*rows[:3], *rows[4:]],
                    [*rows[:-1], rows[-1].replace("321", "320", 1)],
                    [*rows[:-1], rows[-1].replace("321 V", "322 V")],
                    [*rows[:-1], rows[-1] + "Extra"],
                    rows + ["12-15 08:00:00.045  321  322 E AndroidRuntime: FATAL EXCEPTION IN SYSTEM PROCESS"]]:
            with self.subTest(rows=bad), self.assertRaises(ValueError):
                verify_progress(321, "\n".join(bad))

    def test_health_requires_full_joint_mode(self):
        for flags in itertools.product((False, True), repeat=4):
            with self.assertRaises(ValueError):
                rebuild.check_modes(*flags, health=True, supervision=True)
            with self.assertRaises(ValueError):
                rebuild.check_modes(*flags, power_hal=True)
            if all(flags):
                self.assertTrue(rebuild.check_modes(*flags, health=True))
                self.assertTrue(rebuild.check_modes(*flags, health=True, power_hal=True))
                self.assertTrue(rebuild.check_modes(*flags, health=True, power_hal=True, supervision=True))
            else:
                with self.subTest(flags=flags), self.assertRaises(ValueError):
                    rebuild.check_modes(*flags, health=True)

    def test_health_isolated_service_only(self):
        from container17.diagnostic.health_inputs import isolated_rc
        stock = ("service vendor.health-default /vendor/bin/hw/android.hardware.health-service.example\n"
                 "    class hal\n    user system\n    group system\n"
                 "    capabilities WAKE_ALARM BLOCK_SUSPEND\n    file /dev/kmsg w\n\n"
                 "service vendor.charger /vendor/bin/hw/android.hardware.health-service.example --charger\n"
                 "    capabilities SYS_BOOT\n")
        self.assertEqual(isolated_rc(stock), stock.splitlines()[0] + "\n    disabled\n    oneshot\n"
                         "    user system\n    group system\n    capabilities\n    file /dev/kmsg w\n")
        for key in ("WAKE_ALARM", "system", "/dev/kmsg", "vendor.charger", "class hal"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                isolated_rc(stock.replace(key, "other"))

    def test_battery_requires_progress_by_same_child(self):
        from container17.diagnostic.joint_display import verify_progress
        rows = [f"12-15 08:00:00.042  321  321 V SystemServerTiming: {name}" for name in (
            "StartDisplayManager", "StartDisplayManager took to complete: 12ms",
            "WaitForDisplay", "WaitForDisplay took to complete: 3ms", "StartDomainVerificationService",
            "StartPackageManagerService", "StartPackageManagerService took to complete: 888ms",
            "StartBatteryService", "StartBatteryService took to complete: 2ms", "StartUsageService")]
        verify_progress(321, "\n".join(rows), health=True)
        later = [f"12-15 08:00:00.056  321  321 D SystemServerTiming: {name}" for name in (
            "InstallSystemProviders", "InstallSystemProviders took to complete: 160ms", "StartDropBoxManager",
            "StartHintManager", "StartHintManager took to complete: 1ms", "StartRoleManagerService")]
        verify_progress(321, "\n".join(rows + later[:3]), user_zero=True)
        verify_progress(321, "\n".join(rows + later), power_hal=True)
        supervision = [f"12-15 08:00:00.057  321  321 V SystemServerTiming: {name}" for name in (
            "StartSupervisionService", "StartSupervisionService took to complete: 2ms", "StartDynamicSystemService")]
        verify_progress(321, "\n".join(rows + later + supervision), supervision=True)
        before = rows + later + supervision
        inputs = [f"12-15 08:00:00.059  321  321 V SystemServerTiming: {name}" for name in (
            "StartInputManagerService", "StartInputManagerService took to complete: 7ms", "DeviceStateManagerService")]
        verify_progress(321, "\n".join(before + inputs), input_service=True)
        window = [f"12-15 08:00:00.061  321  321 D SystemServerTiming: {name}" for name in (
            "StartWindowManagerService", "StartWindowManagerService took to complete: 10ms",
            "SetWindowManagerService", "SetWindowManagerService took to complete: 9ms",
            "WindowManagerServiceOnInitReady", "StartInputManager",
            "StartInputManager took to complete: 3ms", "DisplayManagerWindowManagerAndInputReady")]
        registered = ("12-15 08:00:00.061  321  321 I ProtoLogConfigListener: Connected and registered client "
                      "with 50 groups to ProtoLogConfigurationService (viewerConfig=/etc/core.protolog.pb)")
        sample = before + inputs + window[:3] + [registered] + window[3:]
        verify_progress(321, "\n".join(sample), protolog=True)
        flags = [f"12-15 08:00:00.067  321  321 D SystemServerTiming: {name}" for name in (
            "StartAdvancedProtectionService", "StartAdvancedProtectionService took to complete: 1ms",
            "StartTradeInModeService")]
        verify_progress(321, "\n".join(sample + flags), platform_flags=True)
        for bad in (flags[:-1], flags[::-1], flags + ["Invalid feature flag: android.security.test"],
                    flags + ["AconfigFlags: Failed to load aconfig package android.security"]):
            with self.assertRaises(ValueError):
                verify_progress(321, "\n".join(sample + bad), platform_flags=True)
        for bad in (sample[:-1], sample + [registered], sample + ["FATAL EXCEPTION IN SYSTEM PROCESS"],
                    before + inputs + window, before + inputs + [registered] + window,
                    [line.replace("321  321 I", "333  321 I") for line in sample],
                    [line.replace("/etc/core.", "/data/core.") for line in sample]):
            with self.assertRaises(ValueError):
                verify_progress(321, "\n".join(bad), protolog=True)
        for bad in (inputs[:-1], inputs[1:], inputs[::-1], inputs + inputs, inputs[::2],
                    inputs[:2] + [inputs[-1].replace("321 V", "322 V")],
                    inputs + ["F EventHub: Input must be able to block suspend to properly process events"]):
            with self.subTest(events=bad), self.assertRaises(ValueError):
                verify_progress(321, "\n".join(before + bad), input_service=True)
        with self.assertRaises(ValueError):
            verify_progress(321, "\n".join(rows + later + supervision[:-1]), supervision=True)
        for index in range(len(later)):
            with self.subTest(missing=index), self.assertRaises(ValueError):
                verify_progress(321, "\n".join(rows + later[:index] + later[index + 1:]), power_hal=True)
        for bad in (rows[:-1], rows[:-2] + rows[-1:], rows + rows[-2:],
                    rows[:-1] + [rows[-1].replace("321", "450")], rows + ["FATAL EXCEPTION IN SYSTEM PROCESS"]):
            with self.subTest(rows=bad), self.assertRaises(ValueError):
                verify_progress(321, "\n".join(bad), health=True)

    def test_input_effective_capability_and_identity(self):
        from container17.diagnostic.joint_display import verify_input_status
        status = ("Pid: 321\nPPid: 310\nUid: 1000 1000 1000 1000\nNoNewPrivs: 1\n"
                  "CapEff: 0000001000000420\nCapPrm: 0000001000000420\nCapBnd: 0000000000000000\n")
        verify_input_status(321, 310, status)
        for old, new in (("321", "322"), ("310", "309"), ("1000", "0"), ("Privs: 1", "Privs: 0"),
                         ("CapEff: 00000010", "CapEff: 00000000"), ("CapPrm: 00000010", "CapPrm: 00000018"),
                         ("CapBnd: 00000000", "CapBnd: 00000008"), ("CapEff:", "Ignored:")):
            with self.subTest(field=old), self.assertRaises(ValueError):
                verify_input_status(321, 310, status.replace(old, new))

    def test_user_zero_layout_only_on_empty_fixture(self):
        from container17.diagnostic.user_zero import layout
        names = [f"com.example.mod{i} " + "a" * 64 for i in range(40)]
        actions = layout("\n".join(names))
        self.assertEqual(actions.count("mount none "), 1)
        self.assertIn("    mount none /data/data /data/user/0 bind\n", actions)
        self.assertEqual(actions.count("/apexdata/com.example."), 120)
        self.assertNotIn("settings.db", actions)
        self.assertNotIn("com.android.providers.settings", actions)
        self.assertNotIn("init_user0", actions)
        for bad in [names[:-1], names + [names[0]], [names[1], *names[1:]],
                    [names[0].replace("mod0", "../app"), *names[1:]],
                    [names[0] + " extra", *names[1:]]]:
            with self.subTest(first=bad[0]), self.assertRaises(ValueError):
                layout("\n".join(bad))

    def test_mount_must_alias_the_same_tmpfs(self):
        from container17.diagnostic.user_zero import verify_mounts
        root = "10 3 0:57 / /data rw,nosuid,nodev - tmpfs tmpfs rw\n"
        bind = "11 10 0:57 /data /data/user/0 rw,nosuid,nodev - tmpfs tmpfs rw\n"
        verify_mounts(root + bind)
        for bad in (root, bind, root + bind * 2, root + bind.replace("0:57", "0:58"),
                    root + bind.replace("/data ", "/system "), root + bind.replace("nodev", "dev"),
                    root + bind + bind.replace("user/0", "other"), root + bind.replace("tmpfs", "ext4")):
            with self.subTest(mounts=bad), self.assertRaises(ValueError):
                verify_mounts(bad)
