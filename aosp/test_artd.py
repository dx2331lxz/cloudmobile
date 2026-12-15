"""Offline r2 ART controls. No services or dexopt jobs are launched here."""

import unittest

from container17.diagnostic import rebuild


class ArtdTests(unittest.TestCase):
    def test_only_the_normal_lazy_service_changes(self):
        from container17.diagnostic.artd import reduce_caps
        first = (b"service artd /apex/com.android.art/bin/artd\n    interface aidl artd\n"
                 b"    disabled  # lazy\n    oneshot  # no restart\n    class core\n"
                 b"    user artd\n    group artd\n    capabilities DAC_OVERRIDE DAC_READ_SEARCH FOWNER CHOWN\n")
        other = (b"\nservice artd_pre_reboot /other\n"
                 b"    capabilities DAC_OVERRIDE DAC_READ_SEARCH FOWNER CHOWN SYS_CHROOT SYS_ADMIN\n"
                 b"service dexopt_chroot_setup /setup\n    capabilities DAC_READ_SEARCH\n")
        self.assertEqual(reduce_caps(first + other), first.replace(b" DAC_READ_SEARCH", b"") + other)
        for bad in (other, first + first, first.replace(b"user artd", b"user root"),
                    first.replace(b"aidl artd", b"aidl artd2"), first.replace(b"disabled", b"critical"),
                    first.replace(b"CHOWN", b"CHOWN SYS_ADMIN"), first.replace(b" DAC_READ_SEARCH", b""),
                    first + b"    capabilities SYS_ADMIN\n"):
            with self.assertRaises(ValueError):
                reduce_caps(bad)

    def test_manager_requires_the_approved_baseline(self):
        with self.assertRaises(ValueError):
            rebuild.check_modes(True, True, True, True, True, True, artd=True)
        self.assertTrue(rebuild.check_modes(True, True, True, True, True, True, True, artd=True))

    def test_dexopt_progress_is_not_a_package_count(self):
        from container17.diagnostic.artd import progress
        prefix = "12-15 10:00:00.100  123  123 "
        rows = [prefix + text for text in (
            "D SystemServerTiming: UpdatePackagesIfNeeded",
            "I PackageManager: Starting boot dexopt for reason first-boot",
            "I ArtService: Dexopting 1 packages with reason=first-boot",
            "I ArtService: Dexopt result: [packageName = com.example.a] DexContainerFileDexoptResult{status=SKIPPED, x}",
            "D SystemServerTiming: UpdatePackagesIfNeeded took to complete: 32ms",
            "D SystemServerTiming: UpdateMetricsIfNeeded",
            "D SystemServerTiming: UpdateMetricsIfNeeded took to complete: 1ms",
            "D SystemServerTiming: PerformFstrimIfNeeded")]
        mixed = rows[:4] + [rows[3].replace("SKIPPED", "PERFORMED").replace("123  123", "123  130")] + rows[4:]
        self.assertEqual(progress(123, "\n".join(mixed)), (1, 1, {"SKIPPED": 1, "PERFORMED": 1}))
        with self.assertRaisesRegex(ValueError, "ART errors.*location failures=1"):
            progress(123, "\n".join(rows[:4] + [
                prefix + "E ArtService: Failed to determine the location of the artifacts"] + rows[4:]))
        for bad in (rows[:-1], rows[:4], rows[:3] + rows[4:], rows[::-1], rows + rows,
                    [r.replace("1 packages", "2 packages") for r in rows],
                    [r.replace("123  123 I ArtService: Dexopt result", "124  124 I ArtService: Dexopt result")
                     for r in rows],
                    rows + [prefix + "F SystemServer: BOOT FAILURE update packages"],
                    [r.replace("SKIPPED", "FAILED") for r in rows],
                    [r.replace("SKIPPED", "CANCELLED") for r in rows],
                    [r.replace("123  123", "444  444") for r in rows],
                    [rows[0].replace("123 D", "124 D"), *rows[1:]]):
            with self.assertRaises(ValueError):
                progress(123, "\n".join(bad))
