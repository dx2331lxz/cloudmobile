"""J46a through J48c host checks for LatinIME lookups and the activity caller audit."""

import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

from container17.diagnostic import offline_dns


DIAG = Path(__file__).resolve().parent / "container17/diagnostic"
JOINT = ("PLATFORM_SERVICES", "POWER_INSTALL", "COMPOSER", "MINIGBM", "HEALTH", "POWER_HAL",
         "SUPERVISION", "ARTD", "JOINT_DISPLAY", "NETD_LISTENER")
NAS = (*JOINT, "OFFLINE_DNS", "NAS_OFFLINE")


def run_host(source, features):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "platform_services.inc").write_text('"system_server_dumper", "activity", "activity_task",\n')
        binary = work / "ime"
        subprocess.run([*shlex.split(os.environ.get("CXX", "c++")), "-std=c++20", "-UNDEBUG",
                        "-Wall", "-Wextra", "-Werror", "-I", DIAG, "-I", DIAG / "nas", "-I", work,
                        *(f"-DCM17_{flag}=1" for flag in features), "-x", "c++", "-", "-o", binary],
                       input=source, text=True, check=True)
        subprocess.run([binary], cwd=work, check=True)


# Redirect Android paths and ownership only. The generated lookup still opens
# each packages.list snapshot through CurrentBootPackage in nas/app_queries.h.
LOOKUP = r'''
#include <cassert>
#include <cstdio>
#include <fcntl.h>
#include <fstream>
#include <string_view>
#include <sys/stat.h>
#include <unistd.h>

namespace cm17 {
uid_t owner = 10123;
auto open = [](std::string_view path, int flags) {
    assert(path == "/data/system");
    return ::open(".", flags);
};
auto fstat = [](int fd, struct stat* st) {
    int result = ::fstat(fd, st);
    st->st_uid = 1000;
    return result;
};
auto lstat = [](std::string_view path, struct stat* st) {
    st->st_mode = S_IFDIR | 0700;
    st->st_uid = owner;
    return path == "/data/user_de/0/com.android.inputmethod.latin" ? 0 : -1;
};
}

#include "service_policy.h"
namespace android {
static int cm17_audit = -1;
bool enabled = false;
bool UsingContainerUidPolicy() { return enabled; }
namespace os { using ServiceWithMetadata = bool; }
struct Context { uid_t uid; pid_t debugPid; };
struct Access {
    bool canFind(Context ctx, const std::string& name) {
        const bool allowed = cm17::CanFind(ctx.uid, name);
        return allowed;
    }
};
bool lookup(uid_t uid, const std::string& name, bool published = true, pid_t pid = 42) {
    Context ctx{uid, pid};
    auto* out = published ? &ctx : nullptr;
    bool startIfNotFound = true;
    Access access;
    auto* mAccess = &access;
    if (!mAccess->canFind(ctx, name)) {
        return os::ServiceWithMetadata();
    }

    if (!out && startIfNotFound) {
        assert(false && "an app must not start an unpublished service");
    }
    return true;
}
}
'''


# Run the generated r2 metadata gates with controlled VINTF results. A permitted
# query can still return a negative declaration or no updatable APEX.
METADATA = r'''
#include <optional>
namespace android {
using OptionalName = std::optional<std::string>;
struct Status {
    bool ok;
    bool isOk() const { return ok; }
    static constexpr int EX_SECURITY = -1;
    static Status fromExceptionCode(int code, const char*) {
        assert(code == EX_SECURITY);
        return {false};
    }
};
struct ServiceManager {
    bool declared = false;
    OptionalName module, accessor;
    Status canFindService(Context ctx, const std::string& name, OptionalName*) {
        return {cm17::CanFind(ctx.uid, name)};
    }
    OptionalName getVintfAccessorName(const std::string&) { return accessor; }
    bool isVintfDeclared(Context, const std::string&) { return declared; }
    OptionalName getVintfUpdatableApex(const std::string&) { return module; }
    Status isDeclared(Context, const std::string&, bool*);
    Status updatableViaApex(Context, const std::string&, OptionalName*);
};
Status ServiceManager::isDeclared(Context ctx, const std::string& name, bool* outReturn) {
    OptionalName accessorName;
    if (auto status = canFindService(ctx, name, &accessorName); !status.isOk()) {
        return status;
    }
    *outReturn = isVintfDeclared(ctx, name);
    return {true};
}
Status ServiceManager::updatableViaApex(Context ctx, const std::string& name, OptionalName* outReturn) {
    OptionalName _accessorName;
    if (auto status = canFindService(ctx, name, &_accessorName); !status.isOk()) {
        return status;
    }
    *outReturn = getVintfUpdatableApex(name);
    return {true};
}
}
'''


class NasImeTests(unittest.TestCase):
    def test_only_live_latin_ime_can_find_published_activity(self):
        source = offline_dns.app_access(offline_dns.app_lookup(LOOKUP))
        source += offline_dns.app_graphics_metadata(METADATA)
        run_host(source + r'''
const std::string ime = "com.android.inputmethod.latin";
std::string row(uid_t uid, const std::string& pkg = ime, const std::string& path = "",
                const std::string& source = "@system") {
    return pkg + " " + std::to_string(uid) + " 0 " + (path.empty() ? "/data/user/0/" + pkg : path)
           + " default none 0 37 0 " + source + "\n";
}
void publish(const std::string& data) {
    std::ofstream file("packages.tmp");
    file << data;
    file.close();
    assert(file);
    assert(chmod("packages.tmp", 0640) == 0);
    assert(std::rename("packages.tmp", "packages.list") == 0);
}
int main() {
    using namespace android;
    constexpr uid_t uid = 10123;
    const std::string allocator = "android.hardware.graphics.allocator.IAllocator/default";
    const std::string mapper = "mapper/minigbm";
    struct Query { std::string name; bool handle, declared, apex; };
    const Query queries[] = {
        {"activity", true, false, false},
        {"SurfaceFlingerAIDL", true, false, false},
        {"SurfaceFlinger", true, false, false},
        {allocator, true, true, false},
        {mapper, false, true, true},
    };
    ServiceManager manager;
    auto metadata = [&](uid_t caller, pid_t pid, const std::string& name, bool declared = false,
                        bool apex = false) {
        bool present = !manager.declared;
        OptionalName module = "unread";
        assert(manager.isDeclared({caller, pid}, name, &present).isOk() == declared);
        assert(manager.updatableViaApex({caller, pid}, name, &module).isOk() == apex);
        if (declared) assert(present == manager.declared);
        if (apex) assert(module == manager.module);
    };
    auto checkCaller = [&](uid_t caller, bool valid, pid_t pid = 42) {
        for (const auto& [name, handle, declared, apex] : queries) {
            metadata(caller, pid, name, valid && declared, valid && apex);
            assert(lookup(caller, name, true, pid) == (valid && handle));
            assert(!lookup(caller, name, false, pid));
        }
    };
    const auto good = row(uid);
    const auto shared = row(uid, "com.android.systemui");
    const auto launcher = row(uid, "com.android.launcher3");
    publish(good + row(10124, "com.android.systemui"));
    assert(cm17::CurrentBootPackage(uid) == ime);
    enabled = true;
    for (const auto& [name, handle, declared, apex] : queries) {
        assert(cm17::AppQuery(ime, name) == handle);
        assert(cm17::GraphicsMetadata(ime, name, false) == declared);
        assert(cm17::GraphicsMetadata(ime, name, true) == apex);
    }
    checkCaller(uid, false);
    cm17_audit = ::open("audit", O_WRONLY | O_CREAT | O_EXCL, 0600);
    assert(cm17_audit >= 0);
    enabled = false;
    checkCaller(uid, false);
    enabled = true;
    // J47a observed one attach lookup and two display lookups per PID.
    for (pid_t pid : {42, 43, 44, 45, 46}) {
        assert(lookup(uid, "activity", true, pid));
        for (int i = 0; i < 2; ++i) assert(lookup(uid, "SurfaceFlingerAIDL", true, pid));
    }
    // J48c reached the legacy compositor lookup twice before Gralloc5.
    for (int i = 0; i < 2; ++i) assert(lookup(uid, "SurfaceFlinger"));
    checkCaller(uid, true);
    manager.declared = true;
    manager.module = "test.graphics";
    checkCaller(uid, true);
    manager.accessor = "alias";
    metadata(uid, 42, allocator);
    metadata(uid, 42, mapper);
    manager.accessor.reset();
    for (auto pid : {-1, 0, 1}) checkCaller(uid, false, pid);
    for (const auto& query : queries) {
        const auto& name = query.name;
        for (const auto& near : {name + "2", name + ".extra", name + "/default", name + "/", "x" + name,
                                 " " + name, name + " ", name.substr(0, name.size() - 1), name + '\0' + 'x'}) {
            assert(!lookup(uid, near));
            metadata(uid, 42, near);
        }
    }
    for (auto name : {"", "Activity", "surfaceFlinger", "SurfaceFlingerAidl", "surfaceFlingerAIDL",
                      "activity_task", "package", "permissionmgr", "permission", "permission_checker",
                      "appops", "user", "content", "platform_compat", "input", "input_method",
                      "display", "window", "accessibility", "power", "gpu", "vibrator_manager", "content_capture",
                      "graphicsstats", "mapper", "mapper/Minigbm", "mapper/other", "mapper/default",
                      "android.hardware.graphics.allocator.IAllocator",
                      "android.hardware.graphics.allocator.IAllocator/Default",
                      "android.hardware.graphics.allocator.IAllocator/other",
                      "android.hardware.graphics.mapper.IMapper/default",
                      "android.hardware.graphics.composer3.IComposer/default",
                      "role", "trust", "search", "legacy_permission", "launcherapps", "sensorservice",
                      "clipboard", "lock_settings", "vpn_management", "netpolicy", "manager", "alarm",
                      "netd", "dnsresolver", "netstats", "network_management", "connectivity",
                      "vold", "installd", "apexservice", "android.service.gatekeeper.IGateKeeperService",
                      "android.system.keystore2.IKeystoreService/default"}) {
        if (lookup(uid, name)) {
            std::fprintf(stderr, "LatinIME unexpectedly received %s\n", name);
            return 1;
        }
        metadata(uid, 42, name);
    }
    for (auto pkg : {"com.android.inputmethod.latin.extra", "com.android.inputmethod.Latin",
                     "com.android.inputmethod.lati", "xcom.android.inputmethod.latin",
                     "com.android.networkstack", "com.android.quicksearchbox"}) {
        assert(cm17::BootPackage(row(uid, pkg), uid).empty());
        for (const auto& query : queries) {
            assert(!cm17::AppQuery(pkg, query.name));
            for (bool apex : {false, true}) assert(!cm17::GraphicsMetadata(pkg, query.name, apex));
        }
    }
    for (auto id : {1001, 1068, 1073, 9999, 20000, 99000, 110123}) {
        assert(cm17::BootPackage(row(id), id).empty());
    }
    const auto other = row(uid, "com.example.other");
    for (const auto& bad : {good + good, good + shared, shared + good, good + launcher, launcher + good,
                            good + other, other + good,
                            good + "partial", good + '\0',
                            good.substr(0, good.size() - 1), row(uid, ime, "", "@null"),
                            row(uid, ime, "", "@system.extra"), row(uid, ime, "/data/user/1/" + ime),
                            row(uid, ime, "/data/user/0/com.android.systemui")}) {
        assert(cm17::BootPackage(bad, uid).empty());
        publish(bad);
        checkCaller(uid, false);
    }
    publish(row(10125));
    checkCaller(uid, false);
    checkCaller(10125, false);
    cm17::owner = 10125;
    checkCaller(uid, false);
    checkCaller(10125, true);
    close(cm17_audit);
}
''', (*NAS, "GATEKEEPER"))

    def test_activity_pid_audit_does_not_grant_access(self):
        for flags in (JOINT, ("NETD_LISTENER", "OFFLINE_DNS"), NAS, (*NAS, "GATEKEEPER")):
            with self.subTest(flags=flags):
                run_host(r'''
#include "service_policy.h"
#include <cassert>
int main() {
    using namespace cm17;
    constexpr std::string_view graphics[] = {"SurfaceFlingerAIDL", "SurfaceFlinger", "mapper/minigbm",
                                              "android.hardware.graphics.allocator.IAllocator/default"};
#ifdef CM17_NAS_OFFLINE
    assert(AuditCaller("activity") && ShouldAudit("activity"));
    assert(CanFind(1041, "activity"));
    for (auto name : graphics) assert(CanFind(1003, name) && !CanFind(1041, name));
#else
    assert(!AuditCaller("activity"));
#ifdef CM17_PLATFORM_SERVICES
    assert(ShouldAudit("activity"));
#else
    assert(!ShouldAudit("activity") && !CanFind(1041, "activity"));
    for (auto name : graphics) assert(!CanFind(1003, name));
#endif
#endif
#ifdef CM17_JOINT_DISPLAY
    assert(AuditCaller("SurfaceFlingerAIDL") && ShouldAudit("SurfaceFlingerAIDL"));
#else
    assert(!AuditCaller("SurfaceFlingerAIDL"));
#endif
    assert(CanFind(1000));
    assert(CanAdd(1000, "SurfaceFlingerAIDL", false));
    for (auto name : {"activity_task", "activity2", "Activity", "activity ", "xactivity",
                      "SurfaceFlingerAIDL2", "SurfaceFlingerAidl", "SurfaceFlingerAIDL/default"}) {
        assert(!AuditCaller(name));
    }
    for (uid_t uid : {1001, 1068, 1073, 1003, 2000, 10000, 10123, 10125, 19999, 99000, 110123}) {
        assert(!CanFind(uid) && !CanList(uid));
#ifdef CM17_OFFLINE_DNS
        assert(!CanFind(uid, "activity"));
        if (uid != 1003) {
            for (auto name : graphics) assert(!CanFind(uid, name));
        }
#endif
        for (bool self : {false, true}) {
            assert(!CanAdd(uid, "activity", self));
            for (auto name : graphics) assert(!CanAdd(uid, name, self));
        }
    }
}
''', flags)
