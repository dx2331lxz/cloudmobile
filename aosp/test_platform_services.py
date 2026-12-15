"""No device, live policy or service registration is used here."""

import unittest

from container17.diagnostic.platform_services import approved_names, matching_services


class PlatformTest(unittest.TestCase):
    def test_parse_indented_and_exclude_unapproved_services(self):
        lines = ["  system_server_dumper  u:object_r:dump_service:s0  ",
                 "  supervision u:object_r:system_service:s0",
                 "ranging u:object_r:system_service:s0",
                 "android.system.vmtethering.IVmTethering u:object_r:system_service:s0",
                 "manager u:object_r:manager_service:s0", "* u:object_r:default_service:s0"]
        types = {"dump_service", "system_service"}
        self.assertEqual(matching_services(lines, types), ["system_server_dumper"])
        with self.assertRaises(ValueError):
            approved_names(lines, types)
        for bad in (lines[0], "x", "a* u:object_r:dump_service:s0",
                    "foo u:object_r:dump_service:s1", 'a"b u:object_r:dump_service:s0'):
            with self.assertRaises(ValueError):
                matching_services(lines + [bad], types)
