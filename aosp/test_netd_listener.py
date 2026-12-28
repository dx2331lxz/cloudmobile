"""The isolated listener and the complete joint configuration are distinct."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from container17.diagnostic import rebuild


class ListenerTests(unittest.TestCase):
    def test_offline_dns_register_and_liveness_identity_rules(self):
        diagnostic = Path(__file__).parent / "container17/diagnostic"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            # The Android build uses these constants from its pinned platform header.
            (root / "private").mkdir()
            (root / "private/android_filesystem_config.h").write_text(
                "#define AID_SYSTEM 1000\n#define AID_NETWORK_STACK 1073\n")
            program = root / "test.cpp"
            program.write_text('''
#include "netd_listener_policy.h"
using cm17::CanRegisterNetdListener;
using cm17::CanReadOfflineNetdStatus;
static_assert(CanRegisterNetdListener(1000, 2));
static_assert(CanRegisterNetdListener(1073, 482) == EXPECT_NETWORK_STACK);
static_assert(!CanRegisterNetdListener(1000, 1));
static_assert(!CanRegisterNetdListener(1073, 0));
static_assert(!CanRegisterNetdListener(1073, -1));
static_assert(!CanRegisterNetdListener(0, 482));
static_assert(!CanRegisterNetdListener(1017, 482));
static_assert(!CanRegisterNetdListener(1072, 482));
static_assert(!CanRegisterNetdListener(1074, 482));
static_assert(!CanRegisterNetdListener(2000, 482));
static_assert(!CanRegisterNetdListener(10000, 482));
static_assert(!CanRegisterNetdListener(101073, 482));
static_assert(CanReadOfflineNetdStatus(1000, 2) == EXPECT_NETWORK_STACK);
static_assert(CanReadOfflineNetdStatus(1073, 482) == EXPECT_NETWORK_STACK);
static_assert(!CanReadOfflineNetdStatus(1000, 1));
static_assert(!CanReadOfflineNetdStatus(1073, -1));
static_assert(!CanReadOfflineNetdStatus(0, 482));
static_assert(!CanReadOfflineNetdStatus(1017, 482));
static_assert(!CanReadOfflineNetdStatus(1072, 482));
static_assert(!CanReadOfflineNetdStatus(1074, 482));
static_assert(!CanReadOfflineNetdStatus(2000, 482));
static_assert(!CanReadOfflineNetdStatus(101073, 482));
''')
            for offline in (False, True):
                flags = [f"-DEXPECT_NETWORK_STACK={int(offline)}"]
                if offline:
                    flags.append("-DCM17_OFFLINE_DNS=1")
                with self.subTest(offline=offline):
                    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                                    "-I", root, "-I", diagnostic, *flags, "-fsyntax-only", program], check=True)

    def test_joint_needs_real_callback_owner_and_next_stage(self):
        from container17.diagnostic.netd_listener import joint_progress
        events = ["12-15 10:00:00.123  77  81 I CM17Net : registered uid=1000 pid=123 count=1",
                  "12-15 10:00:00.140  77  77 I CM17Net : listeners=1"]
        audit = ["caller add netd uid=0 pid=77 allowed=1", "caller find netd uid=1000 pid=123 allowed=1",
                 "caller add network_management uid=1000 pid=123 allowed=1"]
        timing = ["12-15 10:00:00.100  123  123 D SystemServerTiming: " + name for name in
                  ("StartNetworkManagementService", "StartNetworkManagementService took to complete: 5ms",
                   "StartFontManagerService")]
        joint_progress(77, 123, events, audit, "\n".join(timing))
        for bad in ((77, 123, [], audit, timing), (77, 123, events, audit[:-1], timing),
                    (77, 123, events, audit[::-1], timing), (77, 123, events, audit, timing[:-1]),
                    (77, 124, events, audit, timing), (78, 123, events, audit, timing),
                    (77, 123, events, audit, timing + ["Failed to set Netd unsolicited event listener"]),
                    (77, 123, events, audit, timing + ["BOOT FAILURE starting NetworkManagement Service"])):
            with self.assertRaises(ValueError):
                joint_progress(*bad[:4], "\n".join(bad[4]))

    def test_joint_listener_requires_complete_art_fixture(self):
        self.assertTrue(rebuild.check_modes(*([True] * 8), joint_netd=True))
        for index in range(8):
            flags = [i != index for i in range(8)]
            with self.subTest(index=index), self.assertRaises(ValueError):
                rebuild.check_modes(*flags, joint_netd=True)
        with self.assertRaises(ValueError):
            rebuild.check_modes(*([True] * 8), netd_listener=True, joint_netd=True)

    def test_real_listener_lifecycle(self):
        from container17.diagnostic.netd_listener import verify_events
        for count in (1, 2):
            events = ["listeners=0", "denied uid=0 pid=32", "denied uid=1017 pid=37",
                      "registered uid=1000 pid=43 count=1", "listeners=1",
                      f"registered uid=1000 pid=43 count={count}"]
            if count == 2:
                events += ["listeners=2"]
            events += ["listeners=0"]
            self.assertEqual(verify_events(events, 43, 32, 37), count)
            for bad in (events[:-1], events[1:], events[:1] + events[2:], events + ["listeners=1"],
                        events[:3] + ["registered uid=0 pid=32 count=1"] + events[3:],
                        [e.replace("pid=43", "pid=44") for e in events]):
                with self.assertRaises(ValueError):
                    verify_events(bad, 43, 32, 37)

    def test_netd_uses_only_stock_reporter_and_runtime(self):
        from container17.diagnostic.build_binder_aidl import listener_inputs, LISTENER_LIBS
        obj = Path("private/main.o")
        reporter = Path("stock/EventReporter.o")
        keep = [str(reporter), str(obj), "-Wl,--start-group", "libclang_rt.builtins-x86_64-android.a",
                "-Wl,--end-group", *sorted(LISTENER_LIBS)]
        inputs = ["stock/NetdNativeService.o", "libnetd_server.a", "libnetd_updatable.so",
                  "libnetd_resolv.so", "libtcutils.a", *keep]
        self.assertEqual(listener_inputs(inputs, obj, reporter), keep)
        for bad in (inputs + [str(reporter)], inputs[6:], inputs[:-1], inputs + ["-Wl,--whole-archive"],
                    inputs + ["@other.rsp"], inputs + ["libbinder.so"]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                listener_inputs(bad, obj, reporter)

    def test_listener_build_is_separate(self):
        self.assertFalse(rebuild.check_modes(False, False, False, False, netd_listener=True))
        for index in range(8):
            flags = [i == index for i in range(8)]
            with self.subTest(index=index), self.assertRaises(ValueError):
                rebuild.check_modes(*flags, netd_listener=True)
