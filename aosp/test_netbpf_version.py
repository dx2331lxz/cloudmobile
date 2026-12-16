"""Host checks for the offline Connectivity version input and progress evidence."""

from pathlib import Path
import tempfile
import unittest

from container17.diagnostic.netbpf_version import check_offline_maps, check_version, stats_progress


class NetbpfVersionTests(unittest.TestCase):
    def test_original_process_must_reuse_the_cookie_map(self):
        prefix = "12-15 10:00:00.200  1756  1756 I CM17Maps: TestBpfMap "
        tables = ("configuration_map", "cookie_tag_map", "iface_index_name_map", "uid_counterset_map",
                  "stats_map_A", "stats_map_B", "app_uid_stats_map", "iface_stats_map")
        rows = [prefix + name + " new" for name in tables]
        shared = prefix + "cookie_tag_map shared"
        self.assertEqual(check_offline_maps(1756, rows + [shared, shared]), 8)
        for bad in (rows, [shared] + rows, rows + rows + [shared], rows[1:] + [shared],
                    rows + [shared.replace("1756", "1900")]):
            with self.assertRaises(ValueError):
                check_offline_maps(1756, bad)

    def test_only_the_exact_r2_comment_is_readable(self):
        line = b"# 2026 4 37 2 0 # 26q4 sdk/api level 37.2 - Android 17 QPR2\n"
        with tempfile.TemporaryDirectory() as work:
            target = Path(work) / "netbpfload.rc"
            with self.assertRaises(ValueError):
                check_version(target)
            for data in (b"", line[:-1], line.replace(b"37 2", b"37 1"), line + b"\n",
                         line + b"on load-bpf-programs\n    start bpfloader\n",
                         line + b"service bpfloader /system/bin/false\n"):
                target.write_bytes(data)
                with self.subTest(data=data), self.assertRaises(ValueError):
                    check_version(target)
            target.write_bytes(line)
            check_version(target)
            link = target.with_name("link")
            link.symlink_to(target)
            with self.assertRaises(ValueError):
                check_version(link)

    def test_network_stats_requires_publication_and_following_stage(self):
        log = ["12-15 10:00:00.200  1756  1756 D SystemServerTiming: " + event for event in
               ("StartNetworkStatsService", "StartNetworkStatsService took to complete: 17ms",
                "StartNetworkPolicyManagerService")]
        audit = ["add netstats uid=1000 allowed=1"]
        stats_progress(1756, log, audit)
        for rows, decisions in ((log[:1], audit), (log[:2], audit), (log[::-1], audit),
                                (log, []), (log, audit * 2), (log, ["add netstats uid=1000 allowed=0"]),
                                ([s.replace("1756", "1900") for s in log], audit),
                                ([s.replace("1756 D", "1800 D") for s in log], audit)):
            with self.assertRaises(ValueError):
                stats_progress(1756, rows, decisions)
