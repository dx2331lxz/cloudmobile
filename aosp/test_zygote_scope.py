"""Synthetic Zygote evidence only. No host cgroup or device operations."""

from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from container17.diagnostic.metadata_evidence import check_mapping
from container17.diagnostic.observe_service import matches_group, priority_sample


class GroupEvidenceTests(TestCase):
    def test_priority_checks_the_original_system_main_thread(self):
        status = {"Pid": "310", "Tgid": "310", "Uid": "1000 1000 1000 1000",
                  "CapEff": "0000000000000020"}
        limits = "Max nice priority         22                   22\n"
        stat = "310 (system_server) S " + "0 " * 15 + "-2 1 0 4231\n"
        self.assertEqual(priority_sample("310", status, limits, stat), "310 4231 1000 -2 22 22")
        for bad in (dict(status, Pid="311"), dict(status, Tgid="1"),
                    dict(status, Uid="1000 0 1000 1000"), dict(status, CapEff="800000")):
            self.assertIsNone(priority_sample("310", bad, limits, stat))
        for other in ("", limits.replace("22", "0"), limits.replace("22", "23", 1)):
            self.assertIsNone(priority_sample("310", status, other, stat))
        self.assertIsNone(priority_sample("310", status, limits, stat.replace("-2", "0")))
        r2 = limits.replace("22", "40")
        self.assertEqual(priority_sample("310", status, r2, stat, 40), "310 4231 1000 -2 40 40")
        self.assertIsNone(priority_sample("310", status, r2, stat))
        self.assertIsNone(priority_sample("310", status, limits, stat, 40))

    def test_match_both_pid_namespaces_and_the_exact_group(self):
        group = "/system.slice/docker-example.scope/system/uid_1000/pid_761"
        status = {"PPid": "300", "NSpid": "310 761"}
        self.assertTrue(matches_group(status, 300, "310", group, f"0::{group}\n"))
        for bad, parent, member, path in (
                (status, 301, "310", group), (status, 300, "311", group),
                (status, 300, "310", "/"), (status, 300, "310", group + "0"),
                (dict(status, NSpid="310 762"), 300, "310", group),
                (dict(status, NSpid="310"), 300, "310", group)):
            self.assertFalse(matches_group(bad, parent, member, group, f"0::{path}\n"))


class RuntimeMappingTests(TestCase):
    row = "1000-2000 r-xp 00000000 00:00 123 /system/lib64/libandroid_runtime.so\n"

    def verify(self, samples, contents=(b"runtime", b"runtime")):
        lib = Path("/system/lib64/libandroid_runtime.so")
        with (patch.object(Path, "stat", return_value=SimpleNamespace(st_dev=0, st_ino=123)),
              patch.object(Path, "read_text", side_effect=samples),
              patch.object(Path, "read_bytes", side_effect=contents), patch("builtins.print")):
            check_mapping(30, lib, Path("expected"), wait=True)

    def test_wait_for_preload_only_while_absent(self):
        self.verify(["", self.row])
        wrong = self.row.replace("123", "124")
        for bad in (wrong, self.row + wrong):
            with self.assertRaisesRegex(ValueError, "did not map"):
                self.verify([bad, self.row])
        with self.assertRaisesRegex(ValueError, "digest"):
            self.verify([self.row], (b"other", b"runtime"))

    def test_missing_mapping_times_out_and_exit_is_terminal(self):
        with patch("time.monotonic", side_effect=[0, 10]), self.assertRaisesRegex(ValueError, "did not map"):
            self.verify([""])
        with self.assertRaises(ProcessLookupError):
            self.verify([ProcessLookupError(), self.row])
