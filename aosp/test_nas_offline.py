"""Host checks for the isolated NAS copies. No devices, mounts or system services."""

import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from container17.diagnostic import build_binder_aidl, build_offline_maps as maps, nas_inputs, offline_dns, rebuild


DIAG = Path(__file__).resolve().parent / "container17/diagnostic"
FEATURES = ("PLATFORM_SERVICES", "POWER_INSTALL", "COMPOSER", "MINIGBM", "HEALTH", "POWER_HAL",
            "SUPERVISION", "ARTD", "JOINT_DISPLAY", "NETD_LISTENER", "OFFLINE_DNS", "NAS_OFFLINE")


class NasOfflineTests(unittest.TestCase):
    def test_installer_view_requires_empty_private_tmpfs(self):
        script = (DIAG / "nas/app_mirrors.sh").read_text()
        self.assertIn("mkdir /mnt/installer", script)
        for key in ("init.svc.zygote", "init.svc.zygote_secondary", "sys.boot_completed"):
            self.assertLess(script.index(f"expect '' getprop {key}\n"), script.index("mkdir /mnt/installer"))
        self.assertLess(script.index("test ! -L /mnt/installer"), script.index("mkdir /mnt/installer"))
        self.assertLess(script.index("test ! -e /mnt/installer"), script.index("mkdir /mnt/installer"))
        self.assertLess(script.index("mkdir /mnt/installer/0"), script.index("setprop ro.cm17.offline_app_labels"))
        self.assertNotIn("mkdir -p /mnt/installer", script)
        checks = [part.split("' /proc/1/mountinfo", 1)[0] for part in script.split("awk '")[1:]]
        check, = (part for part in checks if '"/mnt"' in part)
        data_check, = (part for part in checks if '"/data"' in part)
        valid = "31 24 0:19 / /mnt rw,nosuid,nodev - tmpfs tmpfs rw\n"
        def accepts(mounts, program=check):
            return subprocess.run(["awk", program], input=mounts, text=True, check=False).returncode == 0
        self.assertTrue(accepts(valid))
        data = valid.replace("/mnt ", "/data ")
        self.assertTrue(accepts(data, data_check))
        for bad in ("", data * 2, data.replace("tmpfs", "ext4"), data.replace("rw,", "ro,"),
                    data.replace("nosuid,", ""), data.replace(",nodev", ""), valid):
            self.assertFalse(accepts(bad, data_check))
        for bad in ("", valid * 2, valid.replace("tmpfs", "ext4"), valid.replace(" / ", " /other "),
                    valid.replace("nosuid,", ""), valid.replace(",nodev", ""), valid.replace("rw,", "ro,"),
                    valid + valid.replace("/mnt ", "/mnt/installer ")):
            self.assertFalse(accepts(bad))

    def test_heap_profile_requires_the_pinned_phone_makefile(self):
        raw = ("PRODUCT_VENDOR_PROPERTIES += \\\n"
               "    dalvik.vm.heapstartsize?=8m \\\n"
               "    dalvik.vm.heapgrowthlimit?=96m \\\n"
               "    dalvik.vm.heapsize?=256m \\\n"
               "    dalvik.vm.heaptargetutilization?=0.75 \\\n"
               "    dalvik.vm.heapminfree?=512k \\\n"
               "    dalvik.vm.heapmaxfree?=8m\n")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / nas_inputs.HEAP
            file.parent.mkdir(parents=True)
            file.write_text(raw)
            with self.assertRaises(ValueError):
                nas_inputs.heap_profile(root)
            with patch.object(nas_inputs, "HEAP_SOURCE", hashlib.sha256(raw.encode()).hexdigest()):
                props = nas_inputs.heap_profile(root)
                self.assertEqual(props.splitlines(), [
                    "dalvik.vm.heapstartsize=8m", "dalvik.vm.heapgrowthlimit=96m",
                    "dalvik.vm.heapsize=256m", "dalvik.vm.heaptargetutilization=0.75",
                    "dalvik.vm.heapminfree=512k", "dalvik.vm.heapmaxfree=8m"])
                file.write_text(raw.replace("256m", "512m"))
                with self.assertRaises(ValueError):
                    nas_inputs.heap_profile(root)
                file.write_text(raw)
                file.symlink_to(file.rename(file.with_suffix(".copy")))
                with self.assertRaises(ValueError):
                    nas_inputs.heap_profile(root)

    def test_first_user_rejects_changed_sources_and_symlinks(self):
        from container17.diagnostic import nas_first_user
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / nas_first_user.KEYSTORE / "src"
            src.mkdir(parents=True)
            copy = src / "security_level.rs"
            copy.write_text("changed")
            with self.assertRaisesRegex(ValueError, "security_level.rs"):
                nas_first_user.stage(root, root)
            self.assertFalse((root / "src").exists())
            link = root / "linked.rs"
            link.symlink_to(copy)
            digest = hashlib.sha256(copy.read_bytes()).hexdigest()
            nas_first_user.checked(copy, digest)
            with self.assertRaises(ValueError):
                nas_first_user.checked(link, digest)

    def test_first_user_rejects_unpinned_build_and_opt_in_conflicts(self):
        from container17.diagnostic import build_binder_metadata, nas_first_user
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(ValueError):
                build_binder_metadata.build(root, client=True, nas_first_user=True)
            with self.assertRaises(ValueError):
                build_binder_metadata.build(root, nas_first_user=True)
            with self.assertRaises(ValueError):
                nas_first_user.stage(root, root)
            with self.assertRaises(ValueError):
                build_binder_metadata.check_first_user_aidl(root)
            self.assertFalse(list(root.iterdir()))
        with self.assertRaises(ValueError):
            nas_first_user.replace_once("source source", "source", "change")

    def test_device_notice_rejects_client_and_changed_interface(self):
        from container17.diagnostic import build_binder_metadata as metadata
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(ValueError):
                metadata.build(root, client=True, nas_device_refusal=True)
            self.assertFalse(list(root.iterdir()))
            aidl = root / "system/security/keystore2/aidl/android/security/authorization"
            aidl.mkdir(parents=True)
            (aidl / "IKeystoreAuthorization.aidl").write_text("interface IKeystoreAuthorization {}")
            with self.assertRaisesRegex(ValueError, "Unexpected r2 authorization"):
                metadata.stage_refusal(root, root)
            self.assertFalse((root / "device_notice.h").exists())

    def test_device_notice_is_a_scoped_refusal(self):
        with tempfile.TemporaryDirectory() as temp:
            binary = Path(temp) / "refusal"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                            "-I", DIAG, "-x", "c++", "-", "-o", binary], check=True, text=True, input=r'''
#include "nas/device_notice.h"
#include <cassert>
int main() {
    using namespace android::cm17;
    const std::string stat = "21 (system_server) S 15 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 564 0\n";
    assert(originalServer(21, "21:15:564", stat));
    for (auto pin : {"", "21:15:56", "21:15:5640", "22:15:564", "21:1:564", "21:14:564",
                     "21:15:564:1", "021:15:564", "21:15:0"}) {
        assert(!originalServer(21, pin, stat));
    }
    assert(!originalServer(22, "21:15:564", stat));
    assert(!originalServer(21, "21:15:564", stat.substr(0, stat.find("564"))));
    assert(!originalServer(21, "21:15:564", std::string(stat).replace(4, 6, "xxxxxx")));
    assert(!originalServer(21, "21:15:564", std::string(stat).replace(stat.find("564"), 3, "565")));
    constexpr auto auth = u"android.security.authorization.IKeystoreAuthorization";
    assert(deviceNotice(auth, 2, 1000, 21, true, false, 0));
    assert(!deviceNotice(u"android.security.authorization.IKeystoreAuthorization2", 2, 1000, 21, true, false, 0));
    for (auto n : {0, 1, 3, 4, 5, 6, 7, 8}) assert(!deviceNotice(auth, n, 1000, 21, true, false, 0));
    for (auto uid : {0, 1017, 2000, 10042}) assert(!deviceNotice(auth, 2, uid, 21, true, false, 0));
    assert(!deviceNotice(auth, 2, 1000, 1, true, false, 0));
    assert(!deviceNotice(auth, 2, 1000, 21, false, false, 0));
    assert(!deviceNotice(auth, 2, 1000, 21, true, true, 0));
    assert(!deviceNotice(auth, 2, 1000, 21, true, false, 1));
    constexpr auto main = u"android.system.keystore2.IKeystoreService";
    constexpr auto level = u"android.system.keystore2.IKeystoreSecurityLevel";
    constexpr auto op = u"android.system.keystore2.IKeystoreOperation";
    for (int n = 0; n < 14; ++n) {
        assert(firstUserMethod(main, n) == (n == 1 || n == 2));
        assert(firstUserMethod(level, n) == (n == 1 || n == 3));
        assert(firstUserMethod(op, n) == (n == 2 || n == 3 || n == 4));
        assert(!firstUserMethod(auth, n));
        assert(!firstUserMethod(u"android.security.maintenance.IKeystoreMaintenance", n));
    }
    const int32_t expected[] = {INT32_MIN, -1, 1, 2, 0, -1};
    int32_t wire[] = {INT32_MIN + 8, 1000, 1, 2, 0, -1, 0};
    auto match = [&] (size_t n) {return noticePrefix(wire, n, expected, sizeof(expected));};
    assert(match(sizeof(expected)));
    assert(!match(sizeof(expected) - 1) && !match(sizeof(wire)) && !match(0));
    for (int i = 0; i < 6; ++i) {
        int saved = wire[i];
        wire[i] = i == 5 ? 0 : 7;
        assert(!match(sizeof(expected)));
        wire[i] = saved;
    }
    wire[5] = 1;
    assert(!match(sizeof(expected)));
    int32_t prefix[] = {INT32_MIN, -1, 1, 2, 0, 32};
    int32_t longer[22] = {INT32_MIN + 8, 1000, 1, 2, 0, 32};
    for (size_t n = 0; n <= sizeof(longer); ++n) {
        assert(derivedNotice(longer, n, prefix, sizeof(prefix), 32) == (n == sizeof(prefix) + 32));
    }
    assert(!derivedNotice(longer, sizeof(prefix), prefix, sizeof(prefix), 0));
    for (int i : {4, 5}) {
        ++longer[i];
        assert(!derivedNotice(longer, sizeof(prefix) + 32, prefix, sizeof(prefix), 32));
        --longer[i];
    }
}
''')
            subprocess.run([binary], check=True)

    def test_empty_transport_never_bypasses_permission_or_real_interface(self):
        enforce = "        PermissionUtils.enforceNetworkStackPermission(mContext);\n        try {\n"
        interfaces = "            final String[] ifaceArray = getAllIfacesSinceBoot(transport);\n"
        collect = "            final NetworkStats stats = getNetworkStatsUidDetail(ifaceArray);"
        source = enforce + interfaces + collect
        result = maps.edit_empty_transport(source)
        self.assertTrue(result.startswith(enforce + interfaces))
        self.assertTrue(result.endswith(collect))
        self.assertIn("if (ifaceArray.length == 0)", result)
        self.assertIn(maps.offline_guard().strip().splitlines()[0], result)
        self.assertIn(maps.TRANSPORT_MARKER, result)
        for bad in (source * 2, result, interfaces + collect, source.replace("transport", "other")):
            with self.assertRaises(ValueError):
                maps.edit_empty_transport(bad)
        with self.assertRaises(ValueError):
            maps.prepare(DIAG, empty_transport=True)

    def test_uid_stats_preserve_caller_check_and_native_path(self):
        access = """    public StatsResult getUidStats(int uid) {
        final int callingUid = Binder.getCallingUid();
        if (callingUid != android.os.Process.SYSTEM_UID && callingUid != uid) {
            return null;
        }
"""
        native = "        return getStatsResultFromEntryOrNull(mDeps.nativeGetUidStat(uid));\n    }"
        source = access + native
        changed = maps.edit_uid_stats(source)
        self.assertTrue(changed.startswith(access))
        self.assertTrue(changed.endswith(native))
        cond = 'if (!new java.io.File("/sys/fs/bpf/netd_shared").exists()) {'
        self.assertIn(cond, changed)
        guarded = changed.split(cond, 1)[1].split(native, 1)[0]
        for item in ("myUid()", "userdebug", "/.dockerenv", "/proc/self/net/dev", "lo:",
                     "cm17-offline-dns.rc", "dnsproxyd", maps.UID_STATS_MARKER):
            self.assertIn(item, guarded)
        self.assertTrue(guarded.rstrip().endswith("return null;\n        }"))
        for bad in (source * 2, changed, native, source.replace("&&", "||"),
                    source.replace("nativeGetUidStat", "nativeGetIfaceStat")):
            with self.assertRaises(ValueError):
                maps.edit_uid_stats(bad)
        with self.assertRaises(ValueError):
            maps.prepare(DIAG, offline_uid_stats=True)

    def test_boot_apps_are_opt_in_find_only(self):
        with self.assertRaises(ValueError):
            rebuild.check_modes(*([True] * 8), joint_netd=True, nas_offline=True, boot_apps=True)
        code = ('#include "service_policy.h"\nnamespace android {\nstatic int cm17_audit = -1;\n'
                '        const bool allowed = cm17::CanFind(ctx.uid, name);')
        generated = offline_dns.app_access(code)
        for value in ("CurrentBootPackage(uid)", "pid > 1", "cm17_audit < 0", "app find", "published &&"):
            self.assertIn(value, generated)
        for value in ("canAdd", "canList", "CanAdd", "CanList"):
            self.assertNotIn(value, generated)
        for bad in (code * 2, generated, code.replace("CanFind", "CanAdd")):
            with self.assertRaises(ValueError):
                offline_dns.app_access(bad)
        lookup = ("    if (!mAccess->canFind(ctx, name)) {\n"
                  "        return os::ServiceWithMetadata();\n    }\n\n"
                  "    if (!out && startIfNotFound) {")
        shared = "    if (!mAccess->canFind(ctx, name)) {\n        return denied;\n    }"
        manager = offline_dns.app_lookup(lookup + shared)
        self.assertTrue(manager.endswith(shared))
        self.assertIn("android::FindBootService(ctx.uid, ctx.debugPid, name, out != nullptr)", manager)
        for bad in (manager, shared, lookup * 2):
            with self.assertRaises(ValueError):
                offline_dns.app_lookup(bad)

    def test_graphics_metadata_is_scoped_to_two_vintf_queries(self):
        def section(name, field, result):
            return (f"Status ServiceManager::{name}(...) {{\n"
                    f"    if (auto status = canFindService(ctx, name, &{field}); !status.isOk()) {{\n"
                    "        return status;\n    }\n"
                    f"    *outReturn = {result};\n}}\n")

        declared = section("isDeclared", "accessorName", "isVintfDeclared(ctx, name)")
        apex = section("updatableViaApex", "_accessorName", "getVintfUpdatableApex(name)")
        other = section("registerForNotifications", "accessorName", "false")
        original = declared + apex + other
        changed = offline_dns.app_graphics_metadata(original)
        self.assertTrue(changed.endswith(other))
        for token in ("isVintfDeclared(ctx, name)", "getVintfUpdatableApex(name)",
                      "ctx.debugPid, name, false", "ctx.debugPid, name, true"):
            self.assertEqual(changed.count(token), 1)
        self.assertEqual(changed.count("getVintfAccessorName(name).has_value()"), 2)
        for bad in (changed, original * 2, declared, other, original.replace("getVintfUpdatableApex", "other")):
            with self.assertRaises(ValueError):
                offline_dns.app_graphics_metadata(bad)

    def test_app_queries_check_live_package_and_exact_service(self):
        with tempfile.TemporaryDirectory() as temp:
            binary = Path(temp) / "apps"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                            "-I", DIAG, "-x", "c++", "-", "-o", binary], check=True, text=True, input=r'''
#include "nas/app_queries.h"
#include <cassert>
int main() {
    const std::string ui = "com.android.systemui 10042 0 /data/user_de/0/com.android.systemui "
                           "platform:privapp 3003 0 37 0 @system\n";
    const std::string other = "com.example.ui 10042 0 /data/user/0/com.example.ui default none 0 1 0 @system\n";
    const std::string pc = "com.android.permissioncontroller 10093 0 /data/user/0/com.android.permissioncontroller "
                           "platform:privapp none 0 37 0 @system\n";
    const std::string provision = "com.android.provision 10073 0 /data/user/0/com.android.provision "
                                  "platform:privapp none 0 37 0 @system\n";
    using namespace cm17;
    assert(BootPackage(ui + pc, 10042) == "com.android.systemui");
    assert(BootPackage(ui + pc, 10093) == "com.android.permissioncontroller");
    assert(BootPackage(ui + pc, 10078).empty());
    assert(BootPackage(ui + pc + provision, 10073) == "com.android.provision");
    assert(BootPackage(provision + provision, 10073).empty());
    assert(BootPackage(provision, 1073).empty());
    assert(AppQuery("com.android.provision", "activity"));
    assert(AppQuery("com.android.provision", "content"));
    assert(!AppQuery("com.android.provision", "role"));
    assert(!AppQuery("com.android.provision", "trust"));
    assert(!AppQuery("com.android.provision", "statusbar"));
    assert(!AppQuery("com.android.provision", "launcherapps"));
    for (const auto& s : {other, ui + other, ui + ui, ui + "malformed\n", ui.substr(0, ui.size()-1),
                          std::string(ui).replace(ui.find("@system"), 7, "@null"),
                          std::string(ui).replace(0, 3, "com2"),
                          std::string(ui).replace(ui.find("/data"), 5, "/else"),
                          std::string(ui).replace(ui.find("10042"), 5, "10042x")}) {
        assert(BootPackage(s, 10042).empty());
    }
    assert(AppQuery("com.android.systemui", "activity"));
    assert(AppQuery("com.android.systemui", "trust"));
    assert(AppQuery("com.android.systemui", "thermalservice"));
    assert(AppQuery("com.android.systemui", "slice"));
    assert(AppQuery(BootPackage(ui + pc, 10042), "lock_settings"));
    assert(AppQuery(BootPackage(ui + pc, 10042), "sensorservice"));
    assert(AppQuery("com.android.launcher3", "sensorservice"));
    assert(AppQuery(BootPackage(ui, 10042), "clipboard"));
    assert(AppQuery(BootPackage(ui, 10042), "nearby"));
    assert(AppQuery("com.android.launcher3", "device_policy"));
    assert(!AppQuery("com.android.launcher3", "device_policy.extra"));
    assert(!AppQuery("com.android.provision", "device_policy"));
    assert(AppQuery(BootPackage(ui, 10042), "statsmanager"));
    assert(AppQuery("com.android.launcher3", "role"));
    assert(!AppQuery("com.android.launcher3", "role.extra"));
    for (auto pkg : {"com.android.launcher3", "com.android.provision", "com.android.permissioncontroller"}) {
        assert(!AppQuery(pkg, "statsmanager"));
    }
    for (auto name : {"stats", "statscompanion", "statsmanager2"}) {
        assert(!AppQuery("com.android.systemui", name));
    }
    for (auto pkg : {"com.android.systemui", "com.android.launcher3"}) {
        assert(AppQuery(pkg, "appwidget"));
        assert(!AppQuery(pkg, "appwidget2"));
    }
    assert(!AppQuery("com.android.provision", "appwidget"));
    assert(!AppQuery("com.android.permissioncontroller", "appwidget"));
    assert(!AppQuery("com.android.systemui", "nearby2"));
    assert(!AppQuery("com.android.launcher3", "nearby"));
    assert(!AppQuery("com.android.permissioncontroller", "nearby"));
    assert(!AppQuery("com.android.provision", "nearby"));
    assert(!AppQuery("com.android.systemui", "clipboard2"));
    assert(!AppQuery("com.android.launcher3", "clipboard"));
    assert(!AppQuery("com.android.permissioncontroller", "clipboard"));
    assert(!AppQuery("com.android.provision", "clipboard"));
    const char* allocator = "android.hardware.graphics.allocator.IAllocator/default";
    for (auto pkg : {"com.android.systemui","com.android.launcher3"}) {
        assert(GraphicsMetadata(pkg, allocator, false));
        assert(GraphicsMetadata(pkg, "mapper/minigbm", false));
        assert(GraphicsMetadata(pkg, "mapper/minigbm", true));
        assert(!GraphicsMetadata(pkg, allocator, true));
        assert(!GraphicsMetadata(pkg, "mapper/minigbm2", false));
        assert(!GraphicsMetadata(pkg, "mapper/other", true));
        assert(!GraphicsMetadata(pkg, "activity", false));
        assert(!GraphicsMetadata(pkg, "android.hardware.graphics.allocator.IAllocator/other", false));
    }
    for (auto pkg : {"com.android.permissioncontroller","com.android.provision","com.android.systemui.other",""}) {
        assert(!GraphicsMetadata(pkg, allocator, false));
        assert(!GraphicsMetadata(pkg, "mapper/minigbm", true));
    }
    assert(!GraphicsMetadata(BootPackage(ui + other,10042), allocator, false));
    assert(!AppQuery(BootPackage(ui + other, 10042), "sensorservice"));
    assert(!AppQuery("com.android.systemui", "sensorservice.extra"));
    assert(!AppQuery("com.android.systemui", "SensorService"));
    assert(AppQuery(BootPackage(ui, 10042), "media_router"));
    assert(!AppQuery(BootPackage(ui + other, 10042), "media_router"));
    assert(!AppQuery("com.android.systemui", "media_router2"));
    const auto moved = std::string(ui).replace(ui.find("10042"), 5, "10078");
    assert(AppQuery(BootPackage(moved, 10078), "lock_settings"));
    assert(!AppQuery(BootPackage(moved, 10042), "lock_settings"));
    assert(!AppQuery(BootPackage(ui + other, 10042), "lock_settings"));
    for (auto pkg : {"com.android.provision", "com.android.permissioncontroller",
                     "com.android.launcher3", "com.android.networkstack", "com.android.systemui.extra"}) {
        assert(!AppQuery(pkg, "lock_settings"));
        if (std::string_view(pkg) != "com.android.launcher3") assert(!AppQuery(pkg, "sensorservice"));
        assert(!AppQuery(pkg, "media_router"));
    }
    for (auto name : {"lock_settings.extra", "Lock_settings", "lock_setting", "xlock_settings"}) {
        assert(!AppQuery("com.android.systemui", name));
    }
    assert(AppQuery("com.android.permissioncontroller", "legacy_permission"));
    assert(!AppQuery("com.android.systemui", "legacy_permission"));
    assert(!AppQuery("com.android.permissioncontroller", "slice"));
    assert(!AppQuery("com.android.provision", "slice"));
    assert(!AppQuery("com.android.launcher3", "thermalservice.extra"));
    assert(AppQuery("com.android.permissioncontroller", "search"));
    assert(AppQuery(BootPackage(pc, 10093), "safety_center"));
    assert(AppQuery(BootPackage(ui, 10042), "safety_center"));
    assert(!AppQuery("com.android.systemui", "safety_center.extra"));
    assert(!AppQuery("com.android.launcher3", "safety_center"));
    assert(!AppQuery("com.android.provision", "safety_center"));
    assert(!AppQuery("com.android.permissioncontroller", "safety_center.extra"));
    assert(!AppQuery("com.android.permissioncontroller", "trust"));
    assert(AppQuery("com.android.launcher3", "search"));
    assert(!AppQuery("com.android.launcher3", "search.extra"));
    assert(!AppQuery("com.android.provision", "search"));
    assert(!AppQuery("com.android.systemui", "search"));
    assert(AppQuery("com.android.launcher3", "trust"));
    assert(!AppQuery("com.android.launcher3", "deviceidle"));
    assert(!AppQuery("com.android.systemui", "trust2"));
    assert(!AppQuery("com.android.permissioncontroller", "search.extra"));
    assert(AppQuery("com.android.launcher3", "SurfaceFlinger"));
    assert(!AppQuery("com.example.ui", "activity"));
    for (auto name : {"network_score", "contextual_mode", "netpolicy", "vpn_management"}) {
        assert(AppQuery(BootPackage(ui, 10042), name));
        assert(!AppQuery(BootPackage(ui + other, 10042), name));
        assert(!AppQuery("com.android.systemui", std::string(name) + ".extra"));
        for (auto pkg : {"com.android.launcher3", "com.android.provision",
                         "com.android.permissioncontroller", "com.android.networkstack"}) {
            assert(!AppQuery(pkg, name));
        }
    }
    for (auto name : {"netd", "netstats", "connectivity", "dnsresolver", "network_management",
                      "activity2", "manager", "android.service.gatekeeper.IGateKeeperService",
                      "android.system.keystore2.IKeystoreService/default", "vold", "apexservice"}) {
        for (auto pkg : {"com.android.systemui", "com.android.launcher3", "com.android.provision",
                         "com.android.permissioncontroller", "com.android.networkstack"}) {
            assert(!AppQuery(pkg, name));
        }
    }
}
''')
            subprocess.run([binary], check=True)

    def test_shell_vm_capability_only_skips_a_confirmed_absent_bit(self):
        from container17.diagnostic import build_zygote_runtime as runtime
        original = """    if (MatchGid(env, gids, gid, AID_VIRTUALMACHINE)) {
        capabilities |= (1LL << CAP_SYS_NICE);
    }
"""
        changed = runtime.shell_vm_capability(original)
        for invalid in (original * 2, changed, original.replace("SYS_NICE", "NET_ADMIN"),
                        original.replace("VIRTUALMACHINE", "SHELL")):
            with self.assertRaises(ValueError):
                runtime.shell_vm_capability(invalid)
        source = r'''
#include <cassert>
#include <map>
#include <string>
constexpr int AID_SHELL = 2000, AID_VIRTUALMACHINE = 3013, CAP_SYS_NICE = 23;
constexpr int PR_CAPBSET_READ = 23, F_OK = 0;
static int bit, selinux, container;
static bool vm = true;
static bool MatchGid(int, int, int, int group) { return vm && group == AID_VIRTUALMACHINE; }
static int prctl(int op, int cap, int, int, int) {
    assert(op == PR_CAPBSET_READ && cap == CAP_SYS_NICE);
    return bit;
}
static int is_selinux_enabled() { return selinux; }
static int access(std::string path, int mode) {
    assert(path == "/.dockerenv" && mode == F_OK);
    return container;
}
static std::map<std::string, std::string> props;
namespace android::base {
std::string GetProperty(std::string name, std::string fallback) {
    return props.count(name) ? props.at(name) : fallback;
}
}
static long long calculate(int uid, int gid) {
    int env = 0, gids = 0;
    long long capabilities = 1LL << 36;
''' + changed + r'''
    return capabilities;
}
int main() {
    constexpr auto original = (1LL << 36) | (1LL << 23);
    props = {{"ro.product.name", "cloudmobile_x86_64"}, {"ro.build.type", "userdebug"},
             {"ro.debuggable", "1"}, {"ro.cm17.blank_ce", "1"},
             {"ro.cm17.offline_system_server", "1"}};
    assert(calculate(2000, 2000) == (1LL << 36));
    for (int other : {0, 1000, 10098, 102000}) {
        assert(calculate(other, 2000) == original);
        assert(calculate(2000, other) == original);
    }
    for (auto& [key, value] : props) {
        auto saved = value;
        value.clear();
        assert(calculate(2000, 2000) == original);
        value = saved;
    }
    container = -1;
    assert(calculate(2000, 2000) == original);
    container = 0;
    selinux = 1;
    assert(calculate(2000, 2000) == original);
    selinux = 0;
    for (int result : {-1, 1}) {
        bit = result;
        assert(calculate(2000, 2000) == original);
    }
    vm = false;
    assert(calculate(2000, 2000) == (1LL << 36));
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "shell-vm"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-Wall", "-Werror",
                            "-x", "c++", "-", "-o", binary], input=source, text=True, check=True)
            subprocess.run([binary], check=True)

    def test_app_label_change_keeps_mounts_and_fails_closed(self):
        from container17.diagnostic.build_zygote_runtime import app_labels
        source = """  if (getfilecon(internalCePath, &dataUserdirContext) < 0) {
    fail_fn(ce_error);
  }
  if (getfilecon("/data/misc", &dataFileContext) < 0) {
    fail_fn(misc_error);
  }
  MountAppDataTmpFs(internalCePath, fail_fn);
  isolateAppDataPerPackage(userId, packageName, volUuid, ceDataInode, actualCePath,
                           actualDePath, fail_fn);
  // We set the label AFTER everything is done, as we are applying
  relabelSubdirs(internalCePath, dataFileContext, fail_fn);
  freecon(dataFileContext);
    // We set the label AFTER everything is done, as we are applying
"""
        result = app_labels(source)
        self.assertIn("is_selinux_enabled() == 0", result)
        self.assertIn('GetBoolProperty("ro.cm17.offline_app_labels", false)', result)
        self.assertEqual(result.count("errno == ENODATA"), 2)
        self.assertEqual(result.count("if (missingLabels)"), 1)
        self.assertIn(source[source.index("  MountApp"):source.index("  // We set")], result)
        self.assertLess(result.index("isolateAppDataPerPackage"), result.index("if (missingLabels)"))
        for bad in (source * 2, result, source.replace("/data/misc", "/data/local")):
            with self.assertRaises(ValueError):
                app_labels(bad)

    def test_lmkd_copy_keeps_boot_triggers_and_drops_restart_and_extra_capabilities(self):
        header = ("service lmkd /system/bin/lmkd\n    class core\n    user lmkd\n"
                  "    group lmkd system readproc\n")
        caps = "    capabilities DAC_OVERRIDE KILL IPC_LOCK SYS_NICE SYS_RESOURCE\n"
        tail = ("    socket lmkd seqpacket+passcred 0660 system system\n"
                "    task_profiles ServiceCapacityLow\n\non property:sys.boot_completed=1\n"
                "    exec_background /system/bin/lmkd --boot_completed\n")
        source = header + caps + "    critical\n" + tail
        expected = header + "    capabilities DAC_OVERRIDE KILL\n    disabled\n    oneshot\n" + tail
        self.assertEqual(nas_inputs.lmkd_copy(source), expected)
        again = "\non property:lmkd.reinit=1\n    exec_background /system/bin/lmkd --reinit\n"
        only = nas_inputs.lmkd_copy(source + again, psi_only=True)
        self.assertEqual(only, expected[:expected.index("on property:sys.boot_completed")] + again)
        for changed in (source.replace("--boot_completed", "--reinit"), source + tail,
                        source.replace("=1\n", "=0\n"), source.replace("lmkd --", "other --")):
            with self.assertRaises(ValueError):
                nas_inputs.lmkd_copy(changed, psi_only=True)
        with self.assertRaises(ValueError):
            nas_inputs.prepare(DIAG, DIAG, psi_only=True)
        for bad in (source * 2, source.replace("SYS_NICE", "SYS_ADMIN"), expected,
                    source.replace("user lmkd", "user system"), source.replace("    critical\n", "")):
            with self.assertRaises(ValueError):
                nas_inputs.lmkd_copy(bad)

    def test_apex_session_build_requires_explicit_reader(self):
        for options in ({}, {"apex_config": DIAG, "keystore": True}, {"apex_config": DIAG, "offline_dns": DIAG}):
            with self.assertRaisesRegex(ValueError, "standalone APEX reader"):
                build_binder_aidl.build(DIAG, **options, nas_apex_sessions=True)

    def test_apex_sessions_require_empty_real_directory_and_framework_owner(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            binary = work / "sessions"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                            "-I", DIAG, "-x", "c++", "-", "-o", binary], check=True, text=True, input=r'''
#include "nas/apex_sessions.h"
#include <cassert>
#include <string>
#include <vector>
struct Service { std::string name; int debugPid; };
int main() {
    std::vector<Service> list = {{"activity", 30}, {"package", 30}};
    assert(cm17::FrameworkOwner(list, 30));
    assert(!cm17::FrameworkOwner(list, 31));
    list[0].debugPid = 31;
    assert(!cm17::FrameworkOwner(list, 30));
    list.pop_back();
    assert(!cm17::FrameworkOwner(list, 31));
    return cm17::EmptySessions(".") ? 0 : 1;
}
''')

            def check(expected):
                self.assertEqual(subprocess.run([binary], cwd=work).returncode, expected)

            check(1)
            sessions = work / "apex/sessions"
            sessions.mkdir(parents=True)
            check(0)
            (sessions / ".staged").touch()
            check(1)
            (sessions / ".staged").unlink()
            sessions.rename(work / "empty")
            sessions.symlink_to(work / "empty")
            check(1)
            sessions.unlink()
            sessions.mkdir()
            sessions.parent.rename(work / "renamed")
            sessions.parent.symlink_to(work / "renamed")
            check(1)

    def test_joint_mode_is_explicit_and_requires_all_dependencies(self):
        flags = [True] * 8
        self.assertTrue(rebuild.check_modes(*flags, joint_netd=True, nas_offline=True))
        self.assertTrue(rebuild.check_modes(*flags, joint_netd=True, nas_offline=True, gatekeeper=True))
        with self.assertRaises(ValueError):
            rebuild.check_modes(*flags, joint_netd=True, gatekeeper=True)
        for index in range(len(flags)):
            incomplete = flags.copy()
            incomplete[index] = False
            with self.subTest(index=index), self.assertRaises(ValueError):
                rebuild.check_modes(*incomplete, joint_netd=True, nas_offline=True)
        for extra in ({}, {"offline_dns": True}, {"netd_listener": True, "joint_netd": True}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                rebuild.check_modes(*flags, nas_offline=True, **extra)

    def test_joint_policy_and_live_service_owners(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            (work / "platform_services.inc").write_text('"system_server_dumper", "audio",\n')
            binary = work / "policy"
            for flags in (FEATURES, (*FEATURES, "GATEKEEPER")):
                subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                                "-I", DIAG, "-I", work, *(f"-DCM17_{name}=1" for name in flags),
                                DIAG / "nas/policy_test.cpp", "-o", binary], check=True)
                subprocess.run([binary], cwd=work, check=True)

    def test_only_joint_manager_checks_audio_owners(self):
        stock = ('#include "ServiceManager.h"\nStatus ServiceManager::addService() {\n'
                 '    auto ctx = mAccess->getCallingContext();\n}\n')
        with tempfile.TemporaryDirectory() as temp, patch.object(offline_dns, "verify"):
            work = Path(temp)
            manager, access = Path("ServiceManager.cpp"), Path("Access.cpp")
            for joint, gatekeeper in ((False, False), (True, False), (True, True)):
                (work / access).write_text("return cm17::CanFind(ctx.uid);")
                with patch.object(Path, "read_text", autospec=True,
                                  side_effect=["return cm17::CanFind(ctx.uid);", stock]):
                    offline_dns.stage_manager(work, manager, access, nas_offline=joint, gatekeeper=gatekeeper)
                result = (work / manager).read_text()
                self.assertEqual(result.count("cm17::NetworkOwnerAllowed("), 1)
                self.assertEqual(result.count("cm17::AudioOwnerAllowed("), int(joint))
                self.assertEqual(result.count("cm17::GatekeeperOwnerAllowed("), int(gatekeeper))
                self.assertIn("cm17::CanFind(ctx.uid, name)", (work / access).read_text())

    def test_listener_requires_the_exact_r2_block_and_offline_checks(self):
        original = """        if (mDeps.isAtLeast26Q2()) {
            mLocalNetEventListener = mDeps.getLocalNetEventListener(
                    mContext.getPackageManager(),
                    mContext.getSystemService(AppOpsManager.class),
                    mHandler.getLooper());
        } else {
            mLocalNetEventListener = null;
        }"""
        modified = maps.edit_localnet("before\n" + original + "\nafter")
        self.assertTrue(modified.startswith("before\n") and modified.endswith("\nafter"))
        self.assertNotIn("mDeps.getLocalNetEventListener", modified)
        for marker in ("myUid() != 1000", '"userdebug"', "/.dockerenv", "/sys/fs/bpf/netd_shared",
                       "/dev/socket/dnsproxyd", "/proc/self/net/dev", 'startsWith("lo:")',
                       "cmReader.readLine() != null", maps.LOCALNET_MARKER):
            self.assertLess(modified.index(marker), modified.index("mLocalNetEventListener = null;"))
        for invalid in (original * 2, original.replace("isAtLeast26Q2", "isAtLeast27"), modified):
            with self.assertRaises(ValueError):
                maps.edit_localnet(invalid)
        self.assertNotIn(maps.CS, maps.INPUTS)

    def test_alert_only_handles_refusal_at_the_r2_call_site(self):
        call = "            mNetd.bandwidthSetGlobalAlert(mGlobalAlertBytes);"
        original = call + "\n        } catch (IllegalStateException e) {\n"
        modified = maps.edit_global_alert(original)
        self.assertEqual(modified.count(call), 1)
        self.assertIn("catch (UnsupportedOperationException", modified)
        self.assertTrue(modified.endswith("} catch (IllegalStateException e) {\n"))
        for marker in ("myUid() != 1000", '"userdebug"', "/.dockerenv", "/sys/fs/bpf/netd_shared",
                       "cm17-offline-dns.rc", "/dev/socket/dnsproxyd", 'startsWith("lo:")',
                       "cmReader.readLine() != null"):
            self.assertLess(modified.index(marker), modified.index(maps.ALERT_MARKER))
        for bad in (original * 2, original.replace("mGlobalAlertBytes", "0"), modified):
            with self.assertRaises(ValueError):
                maps.edit_global_alert(bad)

    def test_only_empty_network_profiles_can_report_an_offline_refusal(self):
        call = "            mNetd.setNetworkAllowlist(configs.toArray(new NativeUidRangeConfig[0]));"
        catch = "        } catch (ServiceSpecificException e) {"
        original = call + "\n" + catch
        modified = maps.edit_empty_profiles(original)
        self.assertEqual(modified.count(call), 1)
        self.assertTrue(modified.endswith(catch))
        for marker in ("catch (UnsupportedOperationException cmRefusal)",
                       "if (!configs.isEmpty()) throw cmRefusal;", maps.offline_guard().splitlines()[0],
                       "cmReader.readLine() != null"):
            self.assertLess(modified.index(marker), modified.index(maps.PROFILE_MARKER))
        for bad in (original * 2, original.replace("[0]", "[1]"), modified):
            with self.assertRaises(ValueError):
                maps.edit_empty_profiles(bad)
        with self.assertRaisesRegex(ValueError, "offline NAS"):
            maps.prepare(DIAG, empty_profiles=True)

    def test_offline_network_notifications_preserve_the_two_calls_and_revocation(self):
        calls = [f"mNetd.networkSetPermissionForUser(PERMISSION_{name.upper()}, toIntArray({name}));"
                 for name in ("network", "system")]
        revoke = "            } else {\n                mNetd.networkClearPermissionForUser(toIntArray(network));"
        original = "            if (add) {\n" + "".join("                " + c + "\n" for c in calls) + revoke
        modified = maps.edit_permission_notices(original)
        self.assertTrue(modified.endswith(revoke))
        self.assertEqual(modified.count("catch (UnsupportedOperationException cmRefusal)"), 2)
        self.assertEqual(modified.count("cmReader.readLine() != null"), 2)
        self.assertEqual(modified.count(maps.NOTICE_MARKER), 2)
        self.assertLess(modified.index(calls[0]), modified.index(calls[1]))
        for call in calls:
            self.assertEqual(modified.count(call), 1)
        for bad in (original * 2, original.replace("if (add)", "if (!add)"), modified,
                    original.replace("PERMISSION_NETWORK", "PERMISSION_SYSTEM")):
            with self.assertRaises(ValueError):
                maps.edit_permission_notices(bad)
        with self.assertRaisesRegex(ValueError, "offline NAS"):
            maps.prepare(DIAG, permission_notices=True)

    def test_unavailable_loopback_consumer_is_guarded_in_the_nas_copy(self):
        call = "            mDeps.initLoopbackEventConsumer();"
        original = "        if (SdkLevel.isAtLeastC()) {\n" + call + "\n        }"
        after = "\n        mLocalNetEventListener.start();\n        permissionMonitorInitializeDone.block();"
        changed = maps.edit_loopback(original + after)
        self.assertTrue(changed.endswith(after))
        self.assertNotIn(call, changed)
        for marker in ("SdkLevel.isAtLeastC()", "myUid() != 1000", "/sys/fs/bpf/netd_shared",
                       "/dev/socket/dnsproxyd", "cmReader.readLine() != null"):
            self.assertLess(changed.index(marker), changed.index(maps.LOOPBACK_MARKER))
        for bad in (original * 2, original.replace("AtLeastC", "AtLeastT"), changed):
            with self.assertRaises(ValueError):
                maps.edit_loopback(bad)
        with self.assertRaisesRegex(ValueError, "offline NAS"):
            maps.prepare(DIAG, offline_loopback=True)

    def test_volume_table_shape_and_validation(self):
        tables = ET.fromstring('<tables><reference name="curve"><point>0,-3200</point>'
                               '<point>100,0</point></reference></tables>')
        volumes = ET.Element("volumes")
        for name in ["PATCH", "REROUTING", *"ABCDEFGHIJKL"]:
            for device in ("HEADSET", "SPEAKER", "EARPIECE", "EXT_MEDIA", "HEARING_AID"):
                ET.SubElement(volumes, "volume", stream=f"AUDIO_STREAM_{name}",
                              deviceCategory="DEVICE_CATEGORY_" + device, ref="curve")
        result = nas_inputs.volume_curves(tables, volumes)
        self.assertEqual(result.count("volumeGroups.emplace_back()"), 14)
        self.assertEqual(result.count("volumeCurves.emplace_back()"), 70)
        self.assertEqual(result.count("g.maxIndex=100"), 2)
        tables[0][1].text = "100,1"
        with self.assertRaisesRegex(ValueError, "Invalid volume points"):
            nas_inputs.volume_curves(tables, volumes)
        tables[0][1].text = "100,0"
        volumes.append(volumes[0])
        with self.assertRaisesRegex(ValueError, "duplicate device"):
            nas_inputs.volume_curves(tables, volumes)
        del volumes[-2:]
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            nas_inputs.volume_curves(tables, volumes)

    def test_widgets_opt_in_requires_intact_regular_r2_declaration(self):
        name = "android.software.app_widgets.xml"
        with tempfile.TemporaryDirectory() as temp, patch.object(nas_inputs, "sources", return_value={}):
            root = Path(temp)
            xml = root / "frameworks/native/data/etc" / name
            xml.parent.mkdir(parents=True)
            self.assertFalse((nas_inputs.prepare(root, root) / name).exists())
            original = set(root.iterdir())
            for bad in (None, b'<permissions><feature name="android.software.app_widgets"/></permissions>'):
                if bad:
                    xml.write_bytes(bad)
                with self.assertRaises(ValueError):
                    nas_inputs.prepare(root, root, app_widgets=True)
                self.assertEqual(set(root.iterdir()), original)
            digest = hashlib.sha256(xml.read_bytes()).hexdigest()
            with patch.object(nas_inputs, "WIDGETS_SOURCE", digest):
                work = nas_inputs.prepare(root, root, app_widgets=True)
                self.assertEqual((work / name).read_bytes(), xml.read_bytes())
                xml.symlink_to(xml.rename(xml.with_suffix(".copy")))
                with self.assertRaises(ValueError):
                    nas_inputs.prepare(root, root, app_widgets=True)

    def test_no_outputs_on_wrong_or_linked_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            first = root / nas_inputs.DUMB
            first.parent.mkdir(parents=True)
            first.write_text("other release")
            for linked in (False, True):
                if linked:
                    first.symlink_to(first.rename(first.with_suffix(".copy")))
                with self.assertRaises(ValueError):
                    nas_inputs.prepare(root, root)
                self.assertFalse(list(root.glob("nas-offline-*")))

    def test_audio_config_declares_only_three_software_interfaces(self):
        rc = (DIAG / "nas/cm17-audio.rc").read_text().strip().split("\n\n")
        self.assertEqual(len(rc), 2)
        for block, service in zip(rc, ("cm17-audio", "audioserver")):
            self.assertEqual(block.splitlines()[0], f"service {service} /system/bin/{service}")
            for directive in ("user audioserver", "group audioserver", "disabled", "oneshot"):
                self.assertIn("    " + directive, block.splitlines())
            self.assertNotIn("capabilities", block)
        self.assertIn("setenv CM17_AUDIO_OFFLINE 1", rc[0])
        manifest = ET.parse(DIAG / "nas/cm17-audio.xml")
        services = [(hal.findtext("name"), hal.findtext("version"), item.text)
                    for hal in manifest.findall("hal") for item in hal.findall("fqname")]
        self.assertCountEqual(services, [
            ("android.hardware.audio.core", "5", "IConfig/default"),
            ("android.hardware.audio.core", "5", "IModule/default"),
            ("android.hardware.audio.effect", "5", "IFactory/default"),
        ])
