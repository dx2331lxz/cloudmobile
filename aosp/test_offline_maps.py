"""Public r2 Connectivity excerpts. No source checkout, Ninja graph or JAR required."""

from contextlib import ExitStack
import hashlib
from pathlib import Path
import unittest
from unittest.mock import call, patch

from container17.diagnostic import build_offline_maps as maps


MOD = Path("packages/modules/Connectivity")
SERVER = MOD / "service/src/com/android/server"
NET = MOD / "service-t/src/com/android/server/net"
BPF = SERVER / "BpfNetMaps.java"
CLAT = SERVER / "connectivity/ClatCoordinator.java"
STATS = NET / "NetworkStatsService.java"
IFACE = NET / "BpfInterfaceMapHelper.java"

# One placeholder-bearing statement per r2 call site. Preserve the other calls verbatim.
SITES = {
    BPF: """System.loadLibrary("service-connectivity");
return {writer}(
        CONFIGURATION_MAP_PATH, S32.class, U32.class);
return {writer}(
        UID_OWNER_MAP_PATH, S32.class, UidOwnerValue.class);
return {writer}(
        UID_PERMISSION_CHUNK_MAP_PATH, S32.class, UidPermissionChunk.class);
return {shared}(COOKIE_TAG_MAP_PATH,
        S64.class, CookieTagMapValue.class);
return {writer}(
        DATA_SAVER_ENABLED_MAP_PATH, S32.class, U8.class);
return {writer}(INGRESS_DISCARD_MAP_PATH,
        IngressDiscardKey.class, S32.class);
return {writer}(LOCAL_NET_UID_HOST_ALLOWLIST_MAP_PATH,
        LocalNetUidHostAllowlistKey.class, Bool.class);
return {writer}(LOCAL_NET_CACHE_GENERATION_ID_MAP_PATH,
        U32.class, S64.class);
return new BpfBoolean({loopback});
return {writer}(LOCAL_NET_ACCESS_MAP_PATH,
        LocalNetAccessKey.class, Bool.class);
return {writer}(
        L4S_ENABLED_MAP_PATH, S32.class, U8.class);
sLoopbackPermissionEnabledBpfBoolean.set(sLoopbackPermissionEnabled);
return new File(L4S_SOCKOPS_PROGRAM_PATH).exists();
BpfMap.synchronizeKernelRCU();
""",
    CLAT: """return native_startClatd(tunfd, readsock6, writesock6, iface, pfx96, v4, v6);
native_stopClatd(pid);
return native_getSocketCookie(sock);
return new BpfMap<>(CLAT_INGRESS6_MAP_PATH,
       ClatIngress6Key.class, ClatIngress6Value.class);
return new BpfMap<>(CLAT_EGRESS4_MAP_PATH,
       ClatEgress4Key.class, ClatEgress4Value.class);
return {shared}(COOKIE_TAG_MAP_PATH,
       S64.class, CookieTagMapValue.class);
TcUtils.tcFilterAddDevBpf(ifIndex, ingress, prio, proto, bpfProgPath);
""",
    STATS: """return {shared}(UID_COUNTERSET_MAP_PATH, S32.class, U8.class);
return {shared}(COOKIE_TAG_MAP_PATH,
        S64.class, CookieTagMapValue.class);
return {shared}(STATS_MAP_A_PATH, StatsMapKey.class, StatsMapValue.class);
return {shared}(STATS_MAP_B_PATH, StatsMapKey.class, StatsMapValue.class);
return {shared}(APP_UID_STATS_MAP_PATH,
        S32.class, StatsMapValue.class);
return {shared}(IFACE_STATS_MAP_PATH, S32.class, StatsMapValue.class);
nativeRegisterIface(iface);
return NetworkStatsService.nativeGetTotalStat();
return NetworkStatsService.nativeGetIfaceStat(iface);
return NetworkStatsService.nativeGetUidStat(uid);
public static native void nativeInitNetworkTracing();
""",
    IFACE: """return {shared}(IFACE_INDEX_NAME_MAP_PATH,
    {flags}S32.class, InterfaceMapValue.class);
final InterfaceMapValue value = mIndexToIfaceBpfMap.getValue(new S32(index));
""",
}
R2 = dict(writer="SingleWriterBpfMap.getSingleton", shared="new BpfMap<>",
          loopback="LOOPBACK_PERMISSION_ENABLED_MAP_PATH, true", flags="BpfMap.BPF_F_RDONLY, ")
OPEN = "com.android.server.OfflineMaps.open"
OFFLINE = dict(writer=OPEN, shared=OPEN, flags="",
               loopback=f"{OPEN}(LOOPBACK_PERMISSION_ENABLED_MAP_PATH, S32.class, Bool.class)")


class OfflineMapTests(unittest.TestCase):
    def test_only_the_19_server_calls_change(self):
        for path, count in ((BPF, 11), (CLAT, 1), (STATS, 6), (IFACE, 1)):
            with self.subTest(path=path):
                result = maps.edit(path, SITES[path].format(**R2))
                self.assertEqual(result, SITES[path].format(**OFFLINE))
                self.assertEqual(result.count(OPEN + "("), count)

    def test_missing_repeated_and_already_edited_calls(self):
        for path, fragment in SITES.items():
            for statement in fragment.split(";\n"):
                if "{" not in statement:
                    continue
                site = statement + ";\n"
                for change in ("", site * 2, site.format(**OFFLINE)):
                    bad = fragment.replace(site, change).format(**R2)
                    with self.subTest(path=path, site=site, change=change), self.assertRaises(ValueError):
                        maps.edit(path, bad)

    def test_unexpected_constructor_arguments(self):
        for path, old, new in ((BPF, "true", "false"), (IFACE, "BPF_F_RDONLY", "BPF_F_WRONLY"),
                               (CLAT, "COOKIE_TAG_MAP_PATH", "CLAT_INGRESS6_MAP_PATH")):
            with self.subTest(path=path), self.assertRaises(ValueError):
                maps.edit(path, SITES[path].format(**R2).replace(old, new))

    def test_reject_non_server_source_with_a_matching_constructor(self):
        client = MOD / "framework/src/android/net/BpfNetMaps.java"
        with self.assertRaises(ValueError):
            maps.edit(client, "return new BpfMap<>(COOKIE_TAG_MAP_PATH, S64.class, CookieTagMapValue.class);")


class PrepareTests(unittest.TestCase):
    def setUp(self):
        self.files = {path: fragment.format(**R2) for path, fragment in SITES.items()}
        for name in ("staticlibs/testutils/devicetests/com/android/testutils/TestBpfMap.java",
                     "framework/src/android/net/BpfNetMapsConstants.java",
                     "staticlibs/device/com/android/net/module/util/IBpfMap.java",
                     "staticlibs/device/com/android/net/module/util/BpfBoolean.java"):
            self.files[MOD / name] = name
        self.assertEqual(set(maps.INPUTS), set(self.files))
        # Pin the in-memory fixture before introducing any changes. Exercise the real digest check.
        pins = {path: hashlib.sha256(data.encode()).hexdigest() for path, data in self.files.items()}
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(maps, "INPUTS", pins))
        self.link = None
        stack.enter_context(patch.object(Path, "is_symlink", lambda p: p == self.link))
        stack.enter_context(patch.object(Path, "read_bytes", lambda p: self.files[p].encode()))
        stack.enter_context(patch.object(Path, "read_text", lambda p: self.files[p]))
        self.write = stack.enter_context(patch.object(Path, "write_text", autospec=True))
        self.copy = stack.enter_context(patch.object(maps.shutil, "copyfile"))

    def test_stage_only_four_edits_and_two_helpers(self):
        work = Path("diagnostic")
        maps.prepare(work)
        self.assertCountEqual(self.write.call_args_list, [
            call(work / path.name, fragment.format(**OFFLINE)) for path, fragment in SITES.items()])
        self.assertCountEqual(self.copy.call_args_list, [
            call(maps.HERE / name, work / name) for name in ("OfflineMaps.java", "OfflineMapRuntime.java")])

    def assert_rejected_before_output(self):
        with self.assertRaises(ValueError):
            maps.prepare(Path("diagnostic"))
        self.write.assert_not_called()
        self.copy.assert_not_called()

    def test_reject_changed_bytes_or_identical_symlink_before_output(self):
        for path, original in self.files.copy().items():
            with self.subTest(changed=path), patch.dict(self.files, {path: original + "\n"}):
                self.assert_rejected_before_output()
            with self.subTest(linked=path), patch.object(self, "link", path):
                self.assert_rejected_before_output()

    def test_reject_drift_even_with_unchanged_call_counts(self):
        for path, old, new in ((STATS, "STATS_MAP_B_PATH", "STATS_MAP_A_PATH"),
                               (CLAT, "CLAT_EGRESS4_MAP_PATH", "CLAT_INGRESS6_MAP_PATH")):
            changed = self.files[path].replace(old, new)
            with self.subTest(path=path), patch.dict(self.files, {path: changed}):
                self.assert_rejected_before_output()
