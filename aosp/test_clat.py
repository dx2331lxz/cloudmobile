"""The CLAT registration milestone cannot replace network, ART or liveness checks."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from container17.diagnostic import clat
from container17.diagnostic.clat import verify_registration


class ClatTests(unittest.TestCase):
    def test_preloaded_observer_requires_original_binder_caller(self):
        event = "caller add network_management uid=1000 pid=1801 allowed=1"
        with (tempfile.TemporaryDirectory() as tmp, patch.object(clat, "check_mapping") as mapped,
              patch.object(clat.time, "sleep") as sleep):
            audit = Path(tmp) / "binder"
            proc = Path(tmp) / "proc/123"
            proc.mkdir(parents=True)
            audit.write_text(event.replace("1801", "2479") + "\n" + event[:10])

            def finish(_):
                mapped.assert_not_called()
                with audit.open("a") as output:
                    output.write(event[10:] + "\n")

            sleep.side_effect = finish
            clat.check_libraries(123, Path(tmp), 1801, audit, proc_root=proc.parent)
            self.assertEqual([c.args[1].name for c in mapped.call_args_list],
                             ["libservice-connectivity.so", "libnetworkstats.so"])
            self.assertTrue(all(c.args[0] == 123 and c.kwargs["wait"] for c in mapped.call_args_list))
            mapped.reset_mock()
            proc.rmdir()
            with self.assertRaises(ProcessLookupError):
                clat.check_libraries(123, Path(tmp), 1801, audit, proc_root=proc.parent)
            mapped.assert_not_called()

    def test_require_failed_checks_and_offline_registration_in_original_thread(self):
        start = "D SystemServerTiming: StartNetworkStatsService"
        error = "E jniClatCoordinator: "
        marker = "W jniClatCoordinator: CM17 offline CLAT unavailable: validation failed, 11 methods disabled"
        entries = [start, error + "'/apex/com.android.tethering/bin/for-system/clatd' mode is 0100755 != 0106755",
                   error + "context of '/apex/com.android.tethering/bin/for-system/clatd' is '' != 'clatd_exec'",
                   error + "bpf_obj_get '/sys/fs/bpf/net_shared/prog_clatd_schedcls_egress4_clat_rawip' failed, errno=2",
                   error + "bpf_obj_get '/sys/fs/bpf/net_shared/map_clatd_clat_ingress6_map' failed, errno=2", marker]
        rows = ["12-15 11:09:40.683  1801  1801 " + msg for msg in entries]
        verify_registration(1801, rows)
        for case in [rows[:i] + rows[i + 1:] for i in range(len(rows))] + [
                rows + rows[-1:], rows[::-1], rows[:-1] + [rows[-1].replace("1801 W", "1802 W")],
                rows[:-1] + [rows[-1].replace("11 methods", "10 methods")],
                rows[:-1] + [rows[-1].replace("failed", "passed")]]:
            with self.subTest(case=case), self.assertRaises(ValueError):
                verify_registration(1801, case)
        with self.assertRaises(ValueError):
            verify_registration(1802, rows)
