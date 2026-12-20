"""Regression checks for the r2 offline network readiness adaptation."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from container17.diagnostic import nas_network_ready


class NetworkReadyTests(unittest.TestCase):
    def test_only_initial_firewall_call_is_guarded(self):
        before = "            mStrictEnabled = true;\nquota();\n            setFirewallEnabled(mFirewallEnabled);\n"
        after = '\n            syncFirewallChainLocked(FIREWALL_CHAIN_NONE, "");\nfinish();'
        source = before + after
        result = nas_network_ready.edit(source)
        self.assertIn("quota();\n            try {\n", result)
        self.assertLess(result.index("final boolean cmEmptyStartup"), result.index("mStrictEnabled = true;"))
        self.assertTrue(result.endswith(after))
        self.assertEqual(result.count("setFirewallEnabled(mFirewallEnabled);"), 1)
        self.assertEqual(result.count("catch (UnsupportedOperationException cmRefusal)"), 1)
        self.assertNotIn("catch (Exception", result)
        self.assertIn("throw cmRefusal;", result)
        self.assertIn("mFirewallEnabled", result)
        self.assertIn("mUidFirewallRules.size()", result)
        self.assertIn("mFirewallChainStates.size()", result)
        self.assertIn("ro.cm17.boot_server", result)
        self.assertIn("/proc/self/net/dev", result)
        self.assertIn("netd_shared", result)
        for bad in (source * 2, result, "unknown", source.replace("FIREWALL_CHAIN_NONE", "OTHER")):
            with self.assertRaises(ValueError):
                nas_network_ready.edit(bad)

    def test_pinned_source_and_new_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "NetworkManagementService.java"
            source.write_text("unknown")
            with self.assertRaises(ValueError):
                nas_network_ready.stage(source, root / "new")
            self.assertFalse((root / "new").exists())
            with patch.object(nas_network_ready, "checked_source", return_value="original"), \
                    patch.object(nas_network_ready, "edit", return_value="adapted"):
                output = nas_network_ready.stage(source, root / "new")
                self.assertEqual(output.read_text(), "adapted")
                with self.assertRaises(FileExistsError):
                    nas_network_ready.stage(source, root / "new")
            self.assertEqual(source.read_text(), "unknown")
