"""Host regressions for r2 ActivityThread.attach and exact system package groups."""

import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

from container17.diagnostic import offline_dns


DIAG = Path(__file__).resolve().parent / "container17/diagnostic"
FEATURES = ("PLATFORM_SERVICES", "POWER_INSTALL", "COMPOSER", "MINIGBM", "HEALTH",
            "POWER_HAL", "SUPERVISION", "ARTD", "JOINT_DISPLAY", "NETD_LISTENER",
            "OFFLINE_DNS", "NAS_OFFLINE", "GATEKEEPER")


LOOKUP = r'''
#include <cassert>
#include <cerrno>
#include <cstdio>
#include <cstdarg>
#include <fcntl.h>
#include <fstream>
#include <algorithm>
#include <iterator>
#include <map>
#include <string>
#include <string_view>
#include <vector>
#include <sys/stat.h>
#include <unistd.h>

namespace cm17 {
struct Directory { uid_t owner; mode_t mode = S_IFDIR | 0700; };
std::map<std::string, Directory> directories;
uid_t sourceOwner = 1000, fileOwner = 1000;
gid_t sourceGroup = 1000;
mode_t sourceMode = S_IFDIR | 0775;
bool statFails = false, shortRead = false, extraByte = false;
bool readError = false, auditFails = false;
int reads = 0;
auto read = [](int fd, void* data, size_t size) -> ssize_t {
    ++reads;
    if (readError) return -1;
    if (extraByte && size == 1) return 1;
    return ::read(fd, data, shortRead && size > 1 ? size - 1 : size);
};
auto open = [](std::string_view path, int flags) {
    assert(path == "/data/system");
    reads = 0;
    return ::open(".", flags);
};
auto fstat = [](int fd, struct stat* st) {
    const int result = ::fstat(fd, st);
    if (statFails) return -1;
    if (S_ISDIR(st->st_mode)) {
        st->st_uid = sourceOwner;
        st->st_gid = sourceGroup;
        st->st_mode = sourceMode;
    } else {
        st->st_uid = fileOwner;
    }
    return result;
};
auto lstat = [](const char* path, struct stat* st) {
    const auto it = directories.find(path);
    if (it == directories.end()) return -1;
    st->st_mode = it->second.mode;
    st->st_uid = it->second.owner;
    return 0;
};
}

#include "service_policy.h"
namespace android {
int dprintf(int fd, const char* format, ...);
static int cm17_audit = -1;
int dprintf(int fd, const char* format, ...) {
    if (cm17::auditFails) { errno = EIO; return -1; }
    va_list args;
    va_start(args, format);
    const int result = ::vdprintf(fd, format, args);
    va_end(args);
    return result;
}
bool enabled = true;
bool UsingContainerUidPolicy() { return enabled; }
namespace os { using ServiceWithMetadata = bool; }
struct Context { uid_t uid; pid_t debugPid; };
struct Access {
    bool canFind(Context ctx, const std::string& name) {
        const bool allowed = cm17::CanFind(ctx.uid, name);
        return allowed;
    }
};
bool canFindService(uid_t uid, const std::string& name) {
    Access access;
    return access.canFind({uid, 42}, name);
}
bool registration(uid_t uid, const std::string& name, bool self = false) {
    return cm17::CanAdd(uid, name, self);
}
bool list(uid_t uid) { return cm17::CanList(uid); }
bool notification(uid_t uid, const std::string& name) { return canFindService(uid, name); }
bool lookup(uid_t uid, const std::string& name, bool published = true, pid_t pid = 42,
            bool startIfNotFound = true, int* starts = nullptr) {
    Context ctx{uid, pid};
    auto* out = published ? &ctx : nullptr;
    Access access;
    auto* mAccess = &access;
    if (!mAccess->canFind(ctx, name)) {
        return os::ServiceWithMetadata();
    }

    if (!out && startIfNotFound) {
        assert(starts && "an app must not start an unpublished service");
        ++*starts;
    }
    return out != nullptr;
}
}

std::string row(uid_t uid, const std::string& pkg) {
    return pkg + " " + std::to_string(uid) + " 0 /data/user/0/" + pkg +
           " platform:privapp none 0 37 0 @system\n";
}
std::string field(std::string record, size_t index, const std::string& value) {
    size_t start = 0;
    for (size_t i = 0; i < index; ++i) {
        start = record.find(' ', start);
        assert(start != record.npos);
        ++start;
    }
    const auto end = record.find(index == 9 ? '\n' : ' ', start);
    assert(end != record.npos);
    return record.replace(start, end - start, value);
}
// r2 Settings.buildPackageListLPr serializes PackageInfoUtils.getDataDir.
// The framework uses /data/system. No installed user-0 package and no data
// produces the literal null. Neither exception identifies an allowed caller.
std::string frameworkRow() {
    return field(row(1000, "android"), 3, "/data/system");
}
std::string noDataRow() {
    return field(row(10028, "com.android.privatespace"), 3, "null");
}
void publish(const std::string& data) {
    std::ofstream file("packages.tmp");
    file << data;
    file.close();
    assert(file);
    assert(chmod("packages.tmp", 0640) == 0);
    assert(std::rename("packages.tmp", "packages.list") == 0);
}
void directory(uid_t uid, const std::string& pkg) {
    cm17::directories["/data/user_de/0/" + pkg] = {uid};
}
void startAudit() {
    android::cm17_audit = ::open("audit", O_WRONLY | O_CREAT | O_EXCL, 0600);
    assert(android::cm17_audit >= 0);
}
std::string auditText() {
    std::ifstream file("audit");
    return {std::istreambuf_iterator<char>(file), std::istreambuf_iterator<char>()};
}
std::string snapshot(uid_t uid, const std::vector<std::string>& packages) {
    cm17::directories.clear();
    std::string data;
    for (const auto& pkg : packages) {
        data += row(uid, pkg);
        directory(uid, pkg);
    }
    return data;
}
struct Group { uid_t uid; std::vector<std::string> packages; };
const std::vector<Group> groups = {
    {1001, {"com.android.phone", "com.android.providers.telephony", "com.android.mms.service",
            "com.android.ons", "com.android.stk"}},
    {1073, {"com.android.networkstack", "com.android.cellbroadcastservice",
            "com.android.networkstack.tethering"}},
    {10118, {"com.android.providers.contacts", "com.android.providers.contactkeys",
             "com.android.providers.blockednumber", "com.android.providers.userdictionary",
             "com.android.calllogbackup"}},
    {10122, {"com.android.providers.downloads", "com.android.providers.downloads.ui",
             "com.android.mtp", "com.android.soundpicker"}},
};
std::vector<Group> bindings() {
    auto result = groups;
    result.push_back({1068, {"com.android.se"}});
    for (const auto* pkg : {"com.android.quicksearchbox", "com.android.externalstorage",
             "android.ext.services", "com.android.devicelockcontroller",
             "com.android.providers.calendar", "com.android.traceur",
             "com.android.documentsui", "com.android.managedprovisioning",
             "com.android.statementservice", "com.android.calendar",
             "com.android.providers.media.module", "com.android.contacts"}) {
        result.push_back({static_cast<uid_t>(10200 + result.size()), {pkg}});
    }
    return result;
}
void expectActivityBinding(uid_t uid) {
    assert(android::lookup(uid, "activity"));
    assert(!android::lookup(uid, "activity", false));
    for (pid_t pid : {-1, 0, 1}) assert(!android::lookup(uid, "activity", true, pid));
    for (const auto& name : {std::string(), std::string("activity_task"), std::string("Activity"),
                            std::string("activity.extra"), std::string("activity/"),
                            std::string("activity "), std::string(" activity"),
                            std::string("activity\0suffix", 15), std::string("package"),
                            std::string("connectivity"), std::string("SurfaceFlinger"),
                            std::string("mapper/minigbm"), std::string("permission"),
                            std::string("content"), std::string("input_method")}) {
        assert(!android::lookup(uid, name));
        assert(!android::QueryBootGraphics(uid, 42, name, false));
        assert(!android::QueryBootGraphics(uid, 42, name, true));
        assert(!android::registration(uid, name));
        assert(!android::notification(uid, name));
    }
    assert(android::lookup(uid, "netd") == (uid == 1073));
    assert(android::lookup(uid, "dnsresolver") == (uid == 1073));
    assert(android::lookup(uid, "netstats") == (uid == 1073));
    assert(!android::lookup(uid, "netstats/default"));
    assert(!android::lookup(uid, "network_management"));
    assert(!android::list(uid));
    assert(!android::registration(uid, "activity", true));
    assert(!android::notification(uid, "activity"));
    assert(!android::canFindService(uid, "activity"));
}
'''


def run_lookup(body, *, sanitize=False):
    source = offline_dns.app_access(offline_dns.app_lookup(LOOKUP)) + body
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "platform_services.inc").write_text(
            '"system_server_dumper", "activity", "activity_task",\n')
        binary = work / "boot-bind"
        subprocess.run([*shlex.split(os.environ.get("CXX", "c++")), "-std=c++20",
                        "-UNDEBUG", "-Wall", "-Wextra", "-Werror", "-I", DIAG, "-I", DIAG / "nas",
                        "-I", work, *(f"-DCM17_{flag}=1" for flag in FEATURES),
                        *(["-fsanitize=address,undefined", "-fno-omit-frame-pointer"]
                          if sanitize else []), "-x", "c++", "-", "-o", binary],
                       input=source, text=True, check=True)
        subprocess.run([binary], cwd=work, check=True)


class NasBootBindingTests(unittest.TestCase):
    def test_offline_stats_is_not_a_lazy_service(self):
        run_lookup(r'''
int main() {
    startAudit();
    for (bool offline : {false, true}) {
        android::enabled = offline;
        for (const auto& name : {std::string("stats"), std::string("statsmanager"),
                                 std::string("netstats"), std::string("stats/default"),
                                 std::string("stats\0suffix", 12), std::string("Stats")}) {
            for (bool request : {false, true}) {
                int starts = 0;
                assert(android::lookup(1000, name, true, 42, request, &starts));
                assert(!android::lookup(2000, name, true, 42, request, &starts));
                assert(!android::lookup(2000, name, false, 42, request, &starts));
                assert(!android::lookup(10123, name, false, 42, request, &starts));
                assert(starts == 0);
                assert(!android::lookup(1000, name, false, 42, request, &starts));
                assert(starts == (request && !(offline && name == "stats")));
            }
        }
    }
}
''')

    def test_framework_data_system_row_is_compatible_with_every_binding(self):
        run_lookup(r'''
int main() {
    startAudit();
    for (const auto& group : bindings()) {
        const auto good = snapshot(group.uid, group.packages);
        for (const auto& data : {frameworkRow() + good, good + frameworkRow()}) {
            publish(data);
            expectActivityBinding(group.uid);
        }
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_null_data_row_is_compatible_with_every_binding(self):
        run_lookup(r'''
int main() {
    startAudit();
    for (const auto& group : bindings()) {
        const auto good = snapshot(group.uid, group.packages);
        for (const auto& data : {noDataRow() + good, good + noDataRow()}) {
            publish(data);
            expectActivityBinding(group.uid);
        }
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_complete_snapshot_accepts_generator_special_rows(self):
        run_lookup(r'''
int main() {
    startAudit();
    const auto targets = bindings();
    cm17::directories.clear();
    std::string data = frameworkRow() + noDataRow();
    for (const auto& group : targets) {
        for (const auto& pkg : group.packages) {
            data += row(group.uid, pkg);
            directory(group.uid, pkg);
        }
    }
    // Exercise a complete multi-UID file, without rewriting the special rows.
    publish(data);
    for (const auto& group : targets) expectActivityBinding(group.uid);
    directory(1000, "android");
    directory(10028, "com.android.privatespace");
    assert(cm17::BootBindingIdentity(data, 1000).empty());
    assert(cm17::BootBindingIdentity(data, 10028).empty());
    assert(!android::lookup(10028, "activity"));
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_special_data_paths_never_authorize_target_packages(self):
        run_lookup(r'''
int main() {
    startAudit();
    for (const auto& group : bindings()) {
        const auto good = snapshot(group.uid, group.packages);
        publish(good);
        expectActivityBinding(group.uid);
        for (const auto& pkg : group.packages) {
            const auto original = row(group.uid, pkg);
            for (const auto& path : {std::string("/data/system"), std::string("null"),
                                    std::string("/data/user/0/android")}) {
                auto data = good;
                const auto pos = data.find(original);
                assert(pos != data.npos);
                data.replace(pos, original.size(), field(original, 3, path));
                assert(cm17::BootBindingIdentity(data, group.uid).empty());
                publish(data);
                assert(!android::lookup(group.uid, "activity"));
            }
        }
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_long_version_code_accepts_64_bit_generator_values(self):
        run_lookup(r'''
int main() {
    startAudit();
    // Field 7 is AndroidPackageInternal.getLongVersionCode(), appended as a
    // Java long by Settings. It is independent of targetSdkVersion in seinfo.
    for (const auto* version : {"0", "4294967295", "4294967296", "9223372036854775807"}) {
        for (const auto& group : bindings()) {
            std::string data = snapshot(group.uid, group.packages);
            const auto ordinary = row(10555, "com.example.unrelated");
            publish(data + field(ordinary, 7, version));
            expectActivityBinding(group.uid);
            data.clear();
            for (const auto& pkg : group.packages) data += field(row(group.uid, pkg), 7, version);
            publish(data + ordinary);
            expectActivityBinding(group.uid);
        }
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_malformed_or_overflowing_long_version_code_denies_snapshot(self):
        run_lookup(r'''
int main() {
    startAudit();
    for (const auto& group : bindings()) {
        const auto good = snapshot(group.uid, group.packages);
        publish(good);
        expectActivityBinding(group.uid);
        for (const auto* version : {"", "37x", "1.0", "18446744073709551616"}) {
            const auto bad = good + field(row(10555, "com.example.unrelated"), 7, version);
            assert(cm17::BootBindingIdentity(bad, group.uid).empty());
            publish(bad);
            assert(!android::lookup(group.uid, "activity"));
            for (const auto& pkg : group.packages) {
                const auto original = row(group.uid, pkg);
                auto data = good;
                const auto pos = data.find(original);
                assert(pos != data.npos);
                data.replace(pos, original.size(), field(original, 7, version));
                assert(cm17::BootBindingIdentity(data, group.uid).empty());
                publish(data);
                assert(!android::lookup(group.uid, "activity"));
            }
        }
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_product_origin_is_valid_for_unrelated_rows(self):
        run_lookup(r'''
int main() {
    startAudit();
    // Settings emits @product in its isProduct branch. A syntactically valid
    // unrelated installer may change without changing the caller's identity.
    for (const auto& group : bindings()) {
        const auto good = snapshot(group.uid, group.packages);
        for (const auto* origin : {"@product", "@null", "com.example.installer", "com.example"}) {
            const auto other = field(row(10555, "com.example.unrelated"), 9, origin);
            for (const auto& data : {other + good, good + other}) {
                publish(data);
                expectActivityBinding(group.uid);
            }
        }
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_every_target_member_still_requires_system_origin(self):
        run_lookup(r'''
int main() {
    startAudit();
    for (const auto& group : bindings()) {
        const auto good = snapshot(group.uid, group.packages);
        publish(good);
        expectActivityBinding(group.uid);
        for (const auto& pkg : group.packages) {
            const auto original = row(group.uid, pkg);
            for (const auto* origin : {"@product", "@null", "com.example.installer"}) {
                auto data = good;
                const auto pos = data.find(original);
                assert(pos != data.npos);
                data.replace(pos, original.size(), field(original, 9, origin));
                assert(cm17::BootBindingIdentity(data, group.uid).empty());
                publish(data);
                assert(!android::lookup(group.uid, "activity"));
            }
        }
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    # Opt in explicitly so public host checks never depend on private captures.
    if "CM17_BOOT_BIND_I10A" in os.environ:
        def test_complete_private_i10a_snapshot_and_recorded_de_owners(self):
            root = Path(os.environ["CM17_BOOT_BIND_I10A"])
            raw = (root / "blank.list").read_bytes()
            recorded_dirs = (root / "dirs").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),
                             "c13ba667ff7b610515a9810403205b560f6f162fa092c9af70e1c2a1d5e2cb1c")
            self.assertEqual(hashlib.sha256(recorded_dirs).hexdigest(),
                             "1fe97acb3b26b4c5647fd2d6ace28ca4c0c06319793a51c795715b2bb165437a")
            rows = [line.split(" ") for line in raw.decode().splitlines()]
            self.assertEqual(len(rows), 133)
            self.assertTrue(all(len(row) == 10 for row in rows))
            self.assertTrue(raw.endswith(b"\n"))
            self.assertEqual(next(row[3] for row in rows if row[0] == "android"), "/data/system")
            self.assertEqual(next(row[3] for row in rows
                                  if row[0] == "com.android.privatespace"), "null")
            directories = []
            for line in recorded_dirs.decode().splitlines():
                path, owner, mode = line.split()
                self.assertTrue(path.startswith("/data/user_de/0/"))
                self.assertEqual(mode, "700")
                directories.append(f"cm17::directories[{json.dumps(path)}] = "
                                   f"{{{int(owner)}, S_IFDIR | 0700}};")
            run_lookup(r'''
int main() {
    startAudit();
    const std::string data = ''' + json.dumps(raw.decode()) + r''';
    ''' + "\n".join(directories) + r'''
    const std::vector<Group> actual = {
        {1001, {"com.android.phone", "com.android.providers.telephony", "com.android.mms.service",
                "com.android.ons", "com.android.stk"}},
        {1073, {"com.android.networkstack", "com.android.cellbroadcastservice",
                "com.android.networkstack.tethering"}},
        {10018, {"com.android.providers.contacts", "com.android.providers.contactkeys",
                 "com.android.providers.blockednumber", "com.android.providers.userdictionary",
                 "com.android.calllogbackup"}},
        {10022, {"com.android.providers.downloads", "com.android.providers.downloads.ui",
                 "com.android.mtp", "com.android.soundpicker"}},
        {1068, {"com.android.se"}},
        {10067, {"com.android.quicksearchbox"}}, {10027, {"com.android.externalstorage"}},
        {10098, {"android.ext.services"}}, {10077, {"com.android.devicelockcontroller"}},
        {10017, {"com.android.providers.calendar"}}, {10040, {"com.android.traceur"}},
        {10024, {"com.android.documentsui"}}, {10031, {"com.android.managedprovisioning"}},
        {10053, {"com.android.statementservice"}}, {10066, {"com.android.calendar"}},
        {10101, {"com.android.providers.media.module"}}, {10054, {"com.android.contacts"}},
    };
    publish(data);
    for (const auto& group : actual) {
        auto expected = group.packages;
        std::sort(expected.begin(), expected.end());
        const auto identity = cm17::CurrentBootBindingIdentity(group.uid);
        assert(identity.packages == expected);
        expectActivityBinding(group.uid);
        assert(android::lookup(group.uid, "overlay") ==
               (expected == std::vector<std::string>{"com.android.documentsui"}));
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_published_activity_reaches_a_verified_crashing_system_package(self):
        run_lookup(r'''
int main() {
    constexpr uid_t uid = 10123;
    const std::string pkg = "com.android.quicksearchbox";
    publish(row(uid, pkg));
    directory(uid, pkg);
    startAudit();
    assert(android::lookup(uid, "activity"));
    assert(!android::lookup(uid, "activity_task"));
    assert(!android::lookup(uid, "package"));
    close(android::cm17_audit);
}
''')

    def test_shell_receiver_requires_single_system_package_and_published_activity(self):
        run_lookup(r'''
int main() {
    const std::string pkg = "com.android.shell";
    constexpr uid_t uid = 2000;
    auto valid = snapshot(uid, {pkg});
    publish(valid);
    assert(!android::lookup(uid, "activity"));
    startAudit();
    expectActivityBinding(uid);
    assert(auditText().find("uid=2000 pid=42 pkg=unknown allowed=1 binding=single[com.android.shell]\n")
           != std::string::npos);
    for (auto name : {"uri_grants", "device_lock", "device_policy", "permission_checker"}) {
        assert(!android::lookup(uid, name));
        assert(!android::FindBootService(uid, 42, name, true));
    }
    cm17::auditFails = true;
    assert(!android::lookup(uid, "activity"));
    cm17::auditFails = false;
    directory(1000, pkg);
    assert(!android::lookup(uid, "activity"));
    directory(uid, pkg);
    for (auto data : {field(valid, 9, "@product"), valid + row(uid, "com.example.other"),
                      row(uid, "com.example.shell"), valid + "truncated"}) {
        publish(data);
        assert(!android::lookup(uid, "activity"));
    }
    publish(snapshot(10098, {pkg}));
    assert(!android::lookup(10098, "activity"));
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_photopicker_only_gets_published_activity_at_its_current_uid(self):
        run_lookup(r'''
int main() {
    // I11v: the receiver failed in attachApplication after two denied activity
    // lookups. The observed UID and version code are inputs, not credentials.
    const std::string pkg = "com.android.photopicker";
    uid_t previous = 0;
    for (uid_t uid : {10095, 10000, 10431, 19999}) {
        auto data = snapshot(uid, {pkg});
        if (uid == 10431) data = field(data, 7, "4294967296");
        if (previous) {
            data += row(previous, "com.example.other");
            directory(previous, "com.example.other");
        }
        publish(frameworkRow() + data + noDataRow());
        if (previous) {
            assert(!android::lookup(previous, "activity"));
        } else {
            assert(!android::lookup(uid, "activity"));
            startAudit();
        }
        cm17::auditFails = true;
        assert(!android::lookup(uid, "activity"));
        cm17::auditFails = false;
        android::enabled = false;
        assert(!android::lookup(uid, "activity"));
        android::enabled = true;
        assert(!android::FindBootService(uid, 2868, "activity", false));

        // A generic app binding would also grant the first three services.
        for (const auto* service : {"uri_grants", "device_lock", "device_policy",
                                    "permission_checker", "appwidget", "overlay"}) {
            assert(!android::lookup(uid, service));
            assert(!android::lookup(uid, service, false));
        }
        assert(android::lookup(uid, "activity", true, 2868, false));
        expectActivityBinding(uid);
        const auto identity = cm17::CurrentBootBindingIdentity(uid);
        assert(identity.packages == std::vector<std::string>{pkg});
        assert(identity.audit == "single[" + pkg + "]");
        assert(cm17::CurrentBootPackage(uid).empty());
        const auto allowed = "app find activity uid=" + std::to_string(uid) +
                " pid=42 pkg=unknown allowed=1 binding=" + identity.audit + "\n";
        assert(auditText().find(allowed) != std::string::npos);
        previous = uid;
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_photopicker_requires_unique_system_identity_and_trusted_de_directory(self):
        run_lookup(r'''
int main() {
    startAudit();
    const std::string pkg = "com.android.photopicker";
    const auto reject = [](uid_t uid, const std::string& data) {
        publish(data);
        assert(cm17::CurrentBootBindingIdentity(uid).empty());
        assert(!android::lookup(uid, "activity"));
    };
    for (uid_t other : {1001, 1027, 1068, 1073, 2000, 9999, 20000, 99000, 110095}) {
        reject(other, snapshot(other, {pkg}));
    }
    constexpr uid_t uid = 10095;
    for (const auto& near : {pkg + ".extra", "x" + pkg, pkg.substr(0, pkg.size() - 1)}) {
        reject(uid, snapshot(uid, {near}));
    }
    for (const auto* extra : {"com.example.other", "com.android.providers.media.module"}) {
        reject(uid, snapshot(uid, {pkg, extra}));
        reject(uid, snapshot(uid, {extra, pkg}));
    }
    const auto good = snapshot(uid, {pkg});
    reject(uid, good + good);
    reject(uid, good + row(uid + 1, pkg));
    reject(uid, good + "partial\n");
    reject(uid, good + field(row(uid + 1, "com.example.other"), 7, "37x"));
    reject(uid, field(good, 1, "010095"));
    reject(uid, field(good, 7, "9223372036854775808"));
    for (const auto* origin : {"@product", "@null", "@system.extra", "com.example.installer"}) {
        reject(uid, field(good, 9, origin));
    }
    for (const auto& path : {"/data/user/0/../0/" + pkg, "/data/user/1/" + pkg,
                             "/data/user/0/" + pkg + ".extra", std::string("null")}) {
        reject(uid, field(good, 3, path));
    }
    const auto de = "/data/user_de/0/" + pkg;
    cm17::directories.erase(de);
    reject(uid, good);
    directory(uid + 1, pkg);
    reject(uid, good);
    for (mode_t mode : {S_IFDIR | 0770, S_IFDIR | 0702, S_IFDIR | 0600,
                        S_IFDIR | 01700, S_IFREG | 0700, S_IFLNK | 0700}) {
        cm17::directories[de] = {uid, mode};
        reject(uid, good);
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_media_provider_gets_only_activity_and_permission_checker(self):
        run_lookup(r'''
int main() {
    startAudit();
    const std::string pkg = "com.android.providers.media.module";
    uid_t previous = 0;
    for (uid_t uid : {10091, 10000, 19999}) {
        const auto data = snapshot(uid, {pkg});
        publish(frameworkRow() + data + noDataRow());
        if (previous) assert(!android::lookup(previous, "permission_checker"));
        assert(android::lookup(uid, "activity"));
        assert(android::lookup(uid, "permission_checker"));
        const auto allowed = "app find permission_checker uid=" + std::to_string(uid) +
                " pid=42 pkg=unknown allowed=1 binding=single[" + pkg + "]\n";
        assert(auditText().find(allowed) != std::string::npos);
        assert(!android::lookup(uid, "permission_checker", false));
        assert(!android::lookup(uid, "permission_checker", true, 1));
        // The r2 bindApplication cache has permissionmgr, not permission_checker.
        // Do not extend the direct lookup grant to either a related or a near name.
        for (const auto* service : {"uri_grants", "device_lock", "device_policy",
                                    "appwidget", "overlay", "netstats", "permissionmgr",
                                    "permission", "permission_checker.extra"}) {
            assert(!android::lookup(uid, service));
        }
        assert(android::FindBootService(uid, 42, "permission_checker", true));
        assert(!android::FindBootService(uid, 1, "permission_checker", true));
        previous = uid;
    }
    const auto good = snapshot(10091, {pkg});
    for (const auto& bad : {good + row(10091, "com.example.extra"),
                            field(good, 9, "@product"),
                            field(good, 3, "/data/user/0/" + pkg + ".extra")}) {
        publish(bad);
        assert(!android::lookup(10091, "permission_checker"));
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_only_the_affected_package_groups_get_their_published_dependencies(self):
        run_lookup(r'''
int main() {
    startAudit();
    for (const auto& group : bindings()) {
        const auto data = snapshot(group.uid, group.packages);
        publish(data);
        for (const auto& [service, required] : {
                std::pair{"permission_checker", "com.android.providers.contacts"},
                std::pair{"appwidget", "com.android.quicksearchbox"},
                std::pair{"overlay", "com.android.documentsui"},
                std::pair{"netd", "com.android.networkstack"},
                std::pair{"netstats", "com.android.networkstack"},
                std::pair{"dnsresolver", "com.android.networkstack"}}) {
            // I11o: DownloadProvider, the phone provider and Contacts' SdnProvider
            // failed their own read/write checks after binding. Their clients do
            // not need permission_checker merely because they received an error.
            const auto has = [&](const char* pkg) {
                return std::find(group.packages.begin(), group.packages.end(), pkg)
                        != group.packages.end();
            };
            const bool expected = has(required) ||
                    (std::string_view(service) == "permission_checker" &&
                     (has("com.android.providers.downloads") || has("com.android.contacts") ||
                      has("com.android.phone") || has("com.android.providers.media.module")));
            assert(android::lookup(group.uid, service) == expected);
            assert(!android::lookup(group.uid, service, false));
            assert(!android::lookup(group.uid, service, true, 1));
            assert(!android::notification(group.uid, service));
            assert(!android::registration(group.uid, service));
            assert(!android::QueryBootGraphics(group.uid, 42, service, false));
            assert(!android::QueryBootGraphics(group.uid, 42, service, true));
            if (expected) {
                const uid_t uid = group.uid;
                cm17::auditFails = true;
                assert(!android::lookup(uid, service));
                cm17::auditFails = false;
                android::enabled = false;
                assert(!android::lookup(uid, service));
                android::enabled = true;
                directory(uid, "com.example.extra");
                publish(data + row(uid, "com.example.extra"));
                assert(!android::lookup(uid, service));
                for (const auto& pkg : group.packages) {
                    auto partial = data;
                    const auto member = row(uid, pkg);
                    partial.erase(partial.find(member), member.size());
                    publish(partial);
                    assert(!android::lookup(uid, service));
                    publish(partial + row(uid, "com.example.extra"));
                    assert(!android::lookup(uid, service));
                    publish(data + member);
                    assert(!android::lookup(uid, service));
                    publish(partial + field(member, 9, "@product"));
                    assert(!android::lookup(uid, service));
                    publish(data);
                    const auto path = "/data/user_de/0/" + pkg;
                    cm17::directories[path].owner = uid + 1;
                    assert(!android::lookup(uid, service));
                    directory(uid, pkg);
                    cm17::directories[path].mode = S_IFDIR | 0777;
                    assert(!android::lookup(uid, service));
                    directory(uid, pkg);
                }
            }
        }
    }
    publish(snapshot(10431, {"com.android.networkstack", "com.android.cellbroadcastservice",
                             "com.android.networkstack.tethering"}));
    assert(!android::lookup(10431, "netd"));
    assert(!android::lookup(10431, "dnsresolver"));
    assert(!android::lookup(10431, "netstats"));
    for (const auto& group : bindings()) {
        publish(snapshot(group.uid, group.packages));
        // Low UIDs use only the explicit routes in ServiceManager, even when
        // their complete package group qualifies for an activity lookup.
        const bool app = group.uid >= 10000 && group.uid <= 19999;
        const bool media = group.packages ==
                std::vector<std::string>{"com.android.providers.media.module"};
        for (const auto& service : {"device_lock", "device_policy", "uri_grants"}) {
            assert(android::lookup(group.uid, service) == (app && !media));
            assert(!android::lookup(group.uid, service, false));
        }
    }
    publish(snapshot(10123, {"com.android.messaging"}));
    assert(!android::lookup(10123, "permission_checker"));
    publish(snapshot(10123, groups.front().packages));  // Phone packages require the radio UID.
    assert(!android::lookup(10123, "permission_checker"));
    publish(snapshot(1001, {"com.android.contacts"}));
    assert(!android::lookup(1001, "permission_checker"));
    publish(snapshot(10123, {"com.example.other"}));
    for (const auto& service : {"device_lock", "device_policy", "uri_grants", "permission_checker"}) {
        assert(!android::lookup(10123, service));
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_permission_checker_service_name_and_provider_uid_changes(self):
        run_lookup(r'''
int main() {
    startAudit();
    for (const auto& group : bindings()) {
        const auto& packages = group.packages;
        const bool radio = group.uid == 1001;
        const auto has = [&](const char* pkg) {
            return std::find(packages.begin(), packages.end(), pkg) != packages.end();
        };
        if (!radio && !has("com.android.providers.contacts") &&
            !has("com.android.providers.downloads") && !has("com.android.contacts")) continue;
        uid_t old = 0;
        for (uid_t uid : {group.uid, 10000u, 19999u}) {
            publish(snapshot(uid, packages));
            if (old) assert(!android::lookup(old, "permission_checker"));
            assert(android::lookup(uid, "permission_checker") == (!radio || uid == 1001));
            for (const auto& name : {std::string("Permission_checker"),
                                    std::string("permission_checker "),
                                    std::string("permission_checker.extra"),
                                    std::string("permission_checker\0x", 20)}) {
                assert(!android::lookup(uid, name));
            }
            old = uid;
        }
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_exact_groups_all_members_dynamic_uids_and_shared_audit(self):
        run_lookup(r'''
int main() {
    startAudit();
    for (const auto& group : groups) {
        const auto uid = group.uid;
        auto packages = group.packages;
        const auto good = snapshot(uid, packages);
        publish(good);
        assert(cm17::BootPackage(good, uid).empty());
        assert(cm17::CurrentBootPackage(uid).empty());
        expectActivityBinding(uid);
        auto identity = cm17::CurrentBootBindingIdentity(uid);
        auto sorted = packages;
        std::sort(sorted.begin(), sorted.end());
        assert(identity.packages == sorted);
        const auto audit = auditText();
        assert(audit.find("pkg=unknown allowed=1 binding=shared[") != audit.npos);
        for (const auto& pkg : packages) assert(identity.audit.find(pkg) != identity.audit.npos);
        std::reverse(packages.begin(), packages.end());
        publish(snapshot(uid, packages));
        assert(cm17::CurrentBootBindingIdentity(uid).audit == identity.audit);
        for (size_t i = 0; i < packages.size(); ++i) {
            auto missing = packages;
            missing.erase(missing.begin() + i);
            publish(snapshot(uid, missing));
            assert(!android::lookup(uid, "activity"));
            auto unknown = packages;
            unknown[i] += ".extra";
            publish(snapshot(uid, unknown));
            assert(!android::lookup(uid, "activity"));
            publish(snapshot(uid, packages));
            const auto path = "/data/user_de/0/" + packages[i];
            cm17::directories[path].owner = uid + 1;
            assert(!android::lookup(uid, "activity"));
            cm17::directories[path].owner = uid;
            for (mode_t mode : {S_IFDIR | 0770, S_IFDIR | 0702, S_IFDIR | 0600,
                                S_IFDIR | 01700, S_IFREG | 0700, S_IFLNK | 0700}) {
                cm17::directories[path].mode = mode;
                assert(!android::lookup(uid, "activity"));
            }
            cm17::directories.erase(path);
            assert(!android::lookup(uid, "activity"));
        }
        publish(snapshot(uid, packages) + row(uid, "com.example.intruder"));
        directory(uid, "com.example.intruder");
        assert(!android::lookup(uid, "activity"));
        if (uid >= 10000) {
            for (uid_t moved : {10000, 10431, 19999}) {
                publish(snapshot(moved, packages));
                assert(!android::lookup(uid, "activity"));
                expectActivityBinding(moved);
            }
        } else {
            publish(snapshot(10431, packages));
            assert(!android::lookup(10431, "activity"));
            publish(snapshot(uid == 1001 ? 1073 : 1001, packages));
            assert(!android::lookup(uid == 1001 ? 1073 : 1001, "activity"));
        }
    }
    close(android::cm17_audit);
}
''')

    def test_only_observed_single_packages_and_secure_element(self):
        run_lookup(r'''
int main() {
    startAudit();
    for (const std::string pkg : {"com.android.quicksearchbox", "com.android.externalstorage",
             "android.ext.services", "com.android.devicelockcontroller",
             "com.android.providers.calendar", "com.android.traceur",
             "com.android.documentsui", "com.android.managedprovisioning",
             "com.android.statementservice", "com.android.calendar",
             "com.android.providers.media.module", "com.android.contacts",
             "com.android.camera2", "com.android.cellbroadcastreceiver.module",
             "com.android.devicediagnostics", "com.android.federatedcompute.services",
             "com.android.healthconnect.controller", "com.android.imsserviceentitlement",
             "com.android.messaging", "com.android.ondevicepersonalization.services",
             "com.android.packageinstaller", "com.android.rkpdapp"}) {
        for (uid_t uid : {10000, 10431, 19999}) {
            publish(snapshot(uid, {pkg}));
            expectActivityBinding(uid);
            const auto identity = cm17::CurrentBootBindingIdentity(uid);
            assert(identity.audit == "single[" + pkg + "]");
            assert(cm17::CurrentBootPackage(uid).empty());
            for (const auto& near : {pkg + ".extra", "x" + pkg, pkg.substr(0, pkg.size() - 1)}) {
                publish(snapshot(uid, {near}));
                assert(!android::lookup(uid, "activity"));
            }
            publish(snapshot(uid, {pkg, "com.example.other"}));
            assert(!android::lookup(uid, "activity"));
        }
    }
    publish(snapshot(1068, {"com.android.se"}));
    expectActivityBinding(1068);
    assert(cm17::CurrentBootBindingIdentity(1068).audit == "single[com.android.se]");
    for (uid_t uid : {1001, 1073, 9999, 10000, 10431, 20000, 99000, 110123}) {
        const auto data = snapshot(uid, {"com.android.se"});
        publish(data);
        assert(cm17::BootBindingIdentity(data, uid).empty());
        assert(!android::lookup(uid, "activity"));
    }
    for (uid_t uid : {1001, 1068, 1073, 9999, 20000, 99000, 110123}) {
        publish(snapshot(uid, {"com.android.quicksearchbox"}));
        assert(!android::lookup(uid, "activity"));
    }
    for (const std::string pkg : {"com.example.other", "com.android.settings",
            "com.android.bluetooth", "com.android.providers.media",
            "com.android.cellbroadcastreceiver", "com.android.networkstack",
            "com.android.providers.contacts", "com.android.providers.downloads"}) {
        publish(snapshot(10123, {pkg}));
        assert(!android::lookup(10123, "activity"));
    }
    close(android::cm17_audit);
}
''')

    def test_complete_snapshot_format_duplicates_origin_and_paths(self):
        run_lookup(r'''
std::string edit(std::string text, const std::string& from, const std::string& to) {
    const auto pos = text.find(from);
    assert(pos != text.npos);
    return text.replace(pos, from.size(), to);
}
int main() {
    startAudit();
    const auto good = snapshot(10123, {"com.android.quicksearchbox"});
    const auto unrelated = row(10555, "com.example.unrelated");
    publish(good + unrelated);
    assert(android::lookup(10123, "activity"));
    publish(edit(good, "platform:privapp",
                 "platform:privapp:targetSdkVersion=37:partition=system_ext") +
            row(1000, "android") + edit(unrelated, " none ", " 3003,3004 "));
    assert(android::lookup(10123, "activity"));
    const auto reject = [&](const std::string& data) {
        assert(cm17::BootBindingIdentity(data, 10123).empty());
        publish(data);
        assert(!android::lookup(10123, "activity"));
    };
    reject("");
    reject(good + good);
    reject(good + row(10555, "com.android.quicksearchbox"));
    reject(good + unrelated + unrelated);
    reject(good + unrelated + row(10556, "com.example.unrelated"));
    reject(good + '\0');
    reject(good + "\n");
    reject(good + "partial\n");
    reject(good.substr(0, good.size() - 1));
    for (size_t i = 0; i < unrelated.size() - 1; ++i) {
        reject(good + unrelated.substr(0, i) + "\n");
        reject(unrelated.substr(0, i) + "\n" + good);
    }
    for (const auto& changed : {
            edit(unrelated, "10555", "-1"), edit(unrelated, "10555", "+10555"),
            edit(unrelated, "10555", "010555"), edit(unrelated, "10555", "4294967296"),
            edit(unrelated, "10555", "10555x"), edit(unrelated, " 0 /", " 2 /"),
            edit(unrelated, " none ", " 3003, \t"), edit(unrelated, " none ", " 3003,,3004 "),
            edit(unrelated, " none ", " 3003, "), edit(unrelated, " none ", " -1 "),
            edit(unrelated, " 0 37 0 ", " 2 37 0 "),
            edit(unrelated, " 0 37 0 ", " 0 37x 0 "),
            edit(unrelated, " 0 37 0 ", " 0 37 2 "),
            edit(unrelated, "com.example.unrelated", "com..example.unrelated"),
            edit(unrelated, "platform:privapp", "platform:privapp\r"),
            edit(unrelated, "@system", "@system.extra"),
            edit(unrelated, "@system", "@unknown"),
            edit(unrelated, "@system", "@system more"),
            edit(unrelated, "/data/user/0/", "/data/user/1/"),
            edit(unrelated, "@system\n", "@system\r\n"),
            edit(unrelated, " none ", "  none ")}) reject(good + changed);
    for (const auto& origin : {"@null", "com.android.vending", "@system.extra"}) {
        reject(edit(good, "@system", origin));
    }
    for (const auto& path : {"/data/user/1/com.android.quicksearchbox",
             "/data/user/0/com.android.quicksearchbox.extra",
             "/data/user/0/../0/com.android.quicksearchbox",
             "/data/user/0/com.android.quicksearchbox/"}) {
        reject(edit(good, "/data/user/0/com.android.quicksearchbox", path));
    }
    for (const auto& prefix : {"/data/user/0/", "/data/user_de/0/", "/data/data/"}) {
        publish(edit(good, "/data/user/0/", prefix));
        assert(android::lookup(10123, "activity"));
    }
    for (const auto& group : groups) {
        const auto data = snapshot(group.uid, group.packages);
        for (const auto& pkg : group.packages) {
            const auto item = row(group.uid, pkg);
            auto bad = edit(data, item, edit(item, "@system", "@null"));
            publish(bad);
            assert(!android::lookup(group.uid, "activity"));
            bad = edit(data, item, edit(item, "/data/user/0/", "/data/user/1/"));
            publish(bad);
            assert(!android::lookup(group.uid, "activity"));
        }
    }
    close(android::cm17_audit);
}
''', sanitize=True)

    def test_trusted_snapshot_metadata_io_and_audit_fail_closed(self):
        run_lookup(r'''
int main() {
    const auto good = snapshot(10123, {"com.android.quicksearchbox"});
    publish(good);
    assert(!android::lookup(10123, "activity"));
    startAudit();
    assert(android::lookup(10123, "activity"));
    cm17::auditFails = true;
    assert(!android::lookup(10123, "activity"));
    cm17::auditFails = false;
    android::enabled = false;
    assert(!android::lookup(10123, "activity"));
    android::enabled = true;
    for (auto* value : {&cm17::sourceOwner, &cm17::fileOwner}) {
        *value = 0;
        assert(!android::lookup(10123, "activity"));
        *value = 1000;
    }
    cm17::sourceGroup = 2000;
    assert(!android::lookup(10123, "activity"));
    cm17::sourceGroup = 1000;
    for (mode_t mode : {S_IFDIR | 0777, S_IFDIR | 0702, S_IFREG | 0700}) {
        cm17::sourceMode = mode;
        assert(!android::lookup(10123, "activity"));
    }
    cm17::sourceMode = S_IFDIR | 0700;
    for (auto* flag : {&cm17::statFails, &cm17::shortRead, &cm17::extraByte, &cm17::readError}) {
        *flag = true;
        assert(!android::lookup(10123, "activity"));
        *flag = false;
    }
    const auto modes =
#ifdef __APPLE__
            {0600, 0644, 0660};
#else
            {0600, 0644, 0660, 04640};
#endif
    for (mode_t mode : modes) {
        assert(chmod("packages.list", mode) == 0);
        assert(!android::lookup(10123, "activity"));
    }
    publish(good);
    assert(link("packages.list", "packages.link") == 0);
    assert(!android::lookup(10123, "activity"));
    assert(unlink("packages.link") == 0);
    assert(rename("packages.list", "packages.original") == 0);
    assert(symlink("packages.original", "packages.list") == 0);
    assert(!android::lookup(10123, "activity"));
    assert(unlink("packages.list") == 0);
    assert(mkfifo("packages.list", 0640) == 0);
    assert(!android::lookup(10123, "activity"));
    assert(unlink("packages.list") == 0);
    assert(mkdir("packages.list", 0640) == 0);
    assert(!android::lookup(10123, "activity"));
    assert(rmdir("packages.list") == 0);
    assert(!android::lookup(10123, "activity"));
    publish(std::string());
    assert(!android::lookup(10123, "activity"));
    publish(good + std::string(128 * 1024, 'x'));
    assert(!android::lookup(10123, "activity"));
    publish(good);
    expectActivityBinding(10123);
    close(android::cm17_audit);
    assert(!android::lookup(10123, "activity"));
}
''')


if __name__ == "__main__":
    unittest.main()
