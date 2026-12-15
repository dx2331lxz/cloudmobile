"""Independent host controls for the isolated resolver build. No Binder or IP traffic."""

import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from container17.diagnostic import build_binder_aidl as aidl, offline_dns, rebuild

HERE = Path(__file__).parent / "container17/diagnostic"
STUB = (rebuild.SOONG / "packages/modules/DnsResolver/libnetd_resolv"
        / "android_x86_64_shared_current/libnetd_resolv.so")


class OfflineDnsTests(unittest.TestCase):
    def test_build_is_never_an_implicit_upgrade(self):
        flags = [False] * 10
        self.assertFalse(rebuild.check_modes(*flags, offline_dns=True))
        for index in range(len(flags)):
            with self.subTest(index=index), self.assertRaises(ValueError):
                rebuild.check_modes(*(i == index for i in range(len(flags))), offline_dns=True)
        for flag in ("keystore", "apex_config", "render", "composer", "buffer", "health", "power_hal",
                     "artd", "netd_listener"):
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                aidl.build(None, offline_dns=Path("test"), **{flag: True})

    def test_stock_resolver_is_exclusive_to_the_new_link(self):
        main, reporter = Path("test/main.o"), Path("original/EventReporter.o")
        base = [str(reporter), str(main), "-Wl,--start-group",
                "libclang_rt.builtins-x86_64-android.a", "-Wl,--end-group", *sorted(aidl.LISTENER_LIBS)]
        dns = [str(STUB), "libcutils.so"]
        original = ["libnetd_updatable.so", "Controllers.o", "libnetd_server.a", *base, *dns]
        self.assertEqual(aidl.listener_inputs(original, main, reporter), base)
        self.assertEqual(aidl.listener_inputs(original, main, reporter, offline_dns=True), base + dns)
        for bad in (original[:-1], original[:-2], original + [str(STUB)], original + ["@nested"],
                    original + ["-Wl,--whole-archive"], original + ["libcutils.so"],
                    base + ["libnetd_resolv.so", "libcutils.so"],
                    base + [str(STUB).replace("x86_64", "arm64"), "libcutils.so"],
                    base + [str(STUB.parent / "../other" / STUB.name), "libcutils.so"]):
            with self.subTest(inputs=bad), self.assertRaises(ValueError):
                aidl.listener_inputs(bad, main, reporter, offline_dns=True)

    def test_private_proxy_only(self):
        rules = (HERE / "offline_dns.rc").read_text().splitlines()
        self.assertEqual([s.strip() for s in rules if s.strip()], [
            "service cm17-offline-dns /system/bin/cm17-offline-dns serve",
            "user root", "group root", "capabilities", "socket dnsproxyd stream 0600 root root",
            "disabled", "oneshot"])

    def test_pinned_input_rejects_drift_and_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            proxy = Path(temp) / "DnsProxyListener.cpp"
            proxy.write_text("if (ADnsHelper_init()) abort();")
            with self.assertRaisesRegex(ValueError, "Unexpected r2 input"):
                offline_dns.denial_source(Path(temp))
            self.assertEqual(proxy.read_text(), "if (ADnsHelper_init()) abort();")
            path = Path(temp) / "include/netd_resolv/resolv.h"
            path.parent.mkdir(parents=True)
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                offline_dns.verify_sources(Path(temp))
            moved = path.rename(path.with_suffix(".other"))
            path.symlink_to(moved)
            digest = hashlib.sha256(moved.read_bytes()).hexdigest()
            offline_dns.verify(moved, digest)
            with self.assertRaises(ValueError):
                offline_dns.verify(path, digest)

    def test_native_callbacks_socket_and_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            binary = Path(temp) / "offline-dns"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                            str(HERE / "offline_dns_test.cpp"), "-o", binary], check=True)
            result = subprocess.run([binary], check=True, cwd=temp, capture_output=True)
            self.assertEqual((result.stdout, result.stderr), (b"", b""))

    def test_old_policy_modes_still_reject_dns(self):
        with tempfile.TemporaryDirectory() as temp:
            # Exercise the unchanged joint policy test with only the platform names it probes.
            fixture = ("system_server_dumper", "network_management", "netd_listener", "display",
                       "battery", "performance_hint")
            (Path(temp) / "platform_services.inc").write_text("".join(f'"{name}",\n' for name in fixture))
            binary = Path(temp) / "policy"
            for mode, flags in (("baseline", ()), ("netd-listener", ("NETD_LISTENER",)),
                                ("joint-netd", ("NETD_LISTENER", "ARTD", "SUPERVISION", "POWER_HAL",
                                                "HEALTH", "JOINT_DISPLAY", "PLATFORM_SERVICES",
                                                "POWER_INSTALL", "COMPOSER", "MINIGBM"))):
                with self.subTest(mode=mode):
                    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-I", temp, "-I", HERE,
                                    *("-DCM17_" + flag for flag in flags),
                                    HERE / "composer_policy_test.cpp", "-o", binary], check=True)
                    subprocess.run([binary, mode], check=True)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.audit = ["caller add netd uid=0 pid=77 allowed=1",
                      "caller add dnsresolver uid=0 pid=77 allowed=1"]
        self.results = {}
        for pid, uid in enumerate((0, 1017, 2000, 10000, 1000), start=101):
            self.audit.append(f"caller find dnsresolver uid={uid} pid={pid} allowed={int(uid == 1000)}")
            detail = "version=18 hash=be797c0b35262b405033f33534a9bc944c02017a" if uid == 1000 else "no handle"
            self.results[uid] = f"dnsresolver uid={uid} pid={pid} {detail}"

    def test_publisher_matches_live_owner_and_precedes_lookup(self):
        offline_dns.verify_probes(77, (77, 77), self.audit, self.results)
        for bad in (self.audit[1:], self.audit[::-1], self.audit + self.audit[1:2],
                    self.audit[:1] + [self.audit[1].replace("pid=77", "pid=78")] + self.audit[2:],
                    self.audit[:1] + [self.audit[1].replace("uid=0", "uid=1000")] + self.audit[2:],
                    self.audit[:-1], self.audit + ["caller find dnsresolver uid=1017 pid=80 allowed=1"]):
            with self.subTest(audit=bad), self.assertRaises(ValueError):
                offline_dns.verify_probes(77, (77, 77), bad, self.results)
        for owners in ((77, 78), (78, 77), (77,), (0, 0)):
            with self.assertRaises(ValueError):
                offline_dns.verify_probes(77, owners, self.audit, self.results)

    def test_stable_metadata_and_independent_negative_clients(self):
        for uid, old, new in ((1000, "version=18", "version=17"), (1000, "be79", "be78"),
                              (1000, "pid=105", "pid=77"), (0, "no handle", "handle"),
                              (1017, "pid=102", "pid=101"), (2000, "uid=2000", "uid=1000")):
            bad = {**self.results, uid: self.results[uid].replace(old, new)}
            with self.assertRaises(ValueError):
                offline_dns.verify_probes(77, (77, 77), self.audit, bad)
        del self.results[10000]
        with self.assertRaises(ValueError):
            offline_dns.verify_probes(77, (77, 77), self.audit, self.results)
