#pragma once

#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

#include <algorithm>
#include <array>
#include <charconv>
#include <cstdint>
#include <initializer_list>
#include <set>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace android {
bool FindBootService(uid_t uid, pid_t pid, const std::string& name, bool published);
bool QueryBootGraphics(uid_t uid, pid_t pid, const std::string& name, bool apex);
}

namespace cm17 {
inline constexpr std::string_view kLatinIme = "com.android.inputmethod.latin";
inline constexpr char kBootAllocator[] =
        "android.hardware.graphics.allocator.IAllocator/default";

inline bool BootApp(std::string_view pkg) {
    return pkg == "com.android.systemui" || pkg == "com.android.permissioncontroller" ||
           pkg == "com.android.launcher3" || pkg == "com.android.provision" || pkg == kLatinIme;
}

// r2 Settings.writePackageListToFile publishes a complete snapshot by rename.
// No UID cache. A shared UID, partial file or uncertain provenance denies the request.
inline std::string BootPackage(std::string_view data, uid_t uid) {
    if (uid < 10000 || uid > 19999 || data.find('\0') != data.npos) return {};
    std::string pkg;
    while (!data.empty()) {
        const auto eol = data.find('\n');
        if (eol == data.npos) return {};
        auto line = data.substr(0, eol);
        data.remove_prefix(eol + 1);
        std::array<std::string_view, 10> fields;
        for (auto& value : fields) {
            auto sep = line.find(' ');
            if (sep == 0 || (sep == line.npos) != (&value == &fields.back())) return {};
            value = line.substr(0, sep);
            if (value.empty()) return {};
            if (sep != line.npos) line.remove_prefix(sep + 1);
        }
        uid_t id = 0;
        const auto end = fields[1].data() + fields[1].size();
        auto parsed = std::from_chars(fields[1].data(), end, id);
        if (parsed.ec != std::errc{} || parsed.ptr != end) return {};
        if (id != uid) continue;
        if (!pkg.empty() || !BootApp(fields[0]) || fields[9] != "@system") return {};
        pkg = fields[0];
        if (fields[3] != "/data/user/0/" + pkg && fields[3] != "/data/user_de/0/" + pkg &&
            fields[3] != "/data/data/" + pkg) return {};
    }
    return pkg;
}

inline std::string ReadBootPackageList() {
    const int dir = open("/data/system", O_DIRECTORY | O_NOFOLLOW | O_RDONLY | O_CLOEXEC);
    if (dir < 0) return {};
    struct stat st {};
    const bool trusted = fstat(dir, &st) == 0 && S_ISDIR(st.st_mode) && st.st_uid == 1000 &&
                         !(st.st_mode & 0002) && (!(st.st_mode & 0020) || st.st_gid == 1000);
    const int fd = trusted ? openat(dir, "packages.list", O_RDONLY | O_NOFOLLOW | O_CLOEXEC |
                                                         O_NONBLOCK) : -1;
    close(dir);
    if (fd < 0) return {};
    std::string data;
    if (fstat(fd, &st) == 0 && S_ISREG(st.st_mode) && st.st_uid == 1000 &&
        (st.st_mode & 07777) == 0640 && st.st_nlink == 1 && st.st_size > 0 &&
        st.st_size <= 128 * 1024) {
        data.resize(st.st_size);
        if (read(fd, data.data(), data.size()) != st.st_size) data.clear();
        char extra;
        if (read(fd, &extra, 1) != 0) data.clear();
    }
    close(fd);
    return data;
}

inline std::string CurrentBootPackage(uid_t uid) {
    if (uid < 10000 || uid > 19999) return {};
    const auto pkg = BootPackage(ReadBootPackageList(), uid);
    struct stat st {};
    if (pkg.empty() || lstat(("/data/user_de/0/" + pkg).c_str(), &st) ||
        !S_ISDIR(st.st_mode) || st.st_uid != uid || (st.st_mode & 0022)) return {};
    return pkg;
}

inline bool NetworkBootService(std::string_view service) {
    // Tethering registers offload statistics providers through NetworkStatsManager.
    return service == "netd" || service == "dnsresolver" || service == "netstats";
}

// This identity represents every package sharing the Binder caller's UID. It
// never identifies a process by cmdline and is separate from BootPackage.
struct BootBinding {
    enum class Kind {
        App,
        ActivityOnly,
        PermissionChecker,
        MediaProvider,
        Search,
        Network,
        Documents,
    };
    std::vector<std::string> packages;
    std::string audit;
    Kind kind = Kind::App;

    bool empty() const { return packages.empty(); }
    bool allows(std::string_view service) const {
        if (kind == Kind::ActivityOnly) return !empty() && service == "activity";
        if (kind == Kind::MediaProvider) {
            return !empty() && (service == "activity" || service == "permission_checker");
        }
        return !empty() && (service == "activity" || service == "uri_grants" ||
                            service == "device_lock" || service == "device_policy" ||
                            (kind == Kind::PermissionChecker && service == "permission_checker") ||
                            (kind == Kind::Search && service == "appwidget") ||
                            (kind == Kind::Documents && service == "overlay") ||
                            (kind == Kind::Network && NetworkBootService(service)));
    }
};

template <typename T>
inline bool BindingNumber(std::string_view value, T* out) {
    if (value.empty() || (value.size() > 1 && value.front() == '0')) return false;
    const auto end = value.data() + value.size();
    const auto parsed = std::from_chars(value.data(), end, *out);
    return parsed.ec == std::errc{} && parsed.ptr == end;
}

inline bool BindingPackageName(std::string_view pkg) {
    if (pkg == "android") return true;
    bool first = true;
    bool dotted = false;
    if (pkg.empty() || pkg.size() > 255) return false;
    for (const char c : pkg) {
        if (c == '.') {
            if (first) return false;
            first = true;
            dotted = true;
        } else {
            const bool letter = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
            if (!letter && (first || (c != '_' && (c < '0' || c > '9')))) return false;
            first = false;
        }
    }
    return dotted && !first;
}

inline bool BindingToken(std::string_view value, std::string_view alphabet) {
    return !value.empty() && value.find_first_not_of(alphabet) == value.npos;
}

// r2 packages.list has ten fields. Validate every row, including unrelated
// UIDs, before trusting a set. A final newline cannot conceal an earlier short
// row, duplicate package, invalid number or malformed supplementary GID list.
inline BootBinding BootBindingIdentity(std::string_view data, uid_t uid) {
    const bool app = uid >= 10000 && uid <= 19999;
    if ((!app && uid != 1001 && uid != 1068 && uid != 1073 && uid != 1027 && uid != 2000) ||
        data.empty() || data.size() > 128 * 1024 || data.find('\0') != data.npos) return {};
    std::set<std::string_view> seen;
    std::vector<std::string> members;
    constexpr std::string_view token =
            "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._:=-";
    while (!data.empty()) {
        const auto eol = data.find('\n');
        if (eol == data.npos) return {};
        auto line = data.substr(0, eol);
        data.remove_prefix(eol + 1);
        std::array<std::string_view, 10> fields;
        for (auto& value : fields) {
            const auto sep = line.find(' ');
            if (sep == 0 || (sep == line.npos) != (&value == &fields.back())) return {};
            value = line.substr(0, sep);
            if (value.empty()) return {};
            if (sep != line.npos) line.remove_prefix(sep + 1);
        }
        uint32_t id = 0, profileable = 0;
        uint64_t version = 0;
        if (!BindingPackageName(fields[0]) || !seen.insert(fields[0]).second ||
            !BindingNumber(fields[1], &id) || (fields[2] != "0" && fields[2] != "1") ||
            !BindingToken(fields[4], token) || !BindingNumber(fields[6], &profileable) ||
            profileable > 1 || !BindingNumber(fields[7], &version) || version > INT64_MAX ||
            (fields[8] != "0" && fields[8] != "1")) return {};
        const std::string pkg(fields[0]);
        const bool app_data = fields[3] == "/data/user/0/" + pkg ||
                              fields[3] == "/data/user_de/0/" + pkg ||
                              fields[3] == "/data/data/" + pkg;
        // r2 PackageInfoUtils.getDataDir gives android /data/system and returns
        // null for an uninstalled package whose user data no longer exists.
        // These rows are valid snapshot metadata, never a binding identity.
        if (!app_data && !(pkg == "android" && id == 1000 && fields[3] == "/data/system") &&
            !(pkg != "android" && fields[3] == "null")) return {};
        auto gids = fields[5];
        if (gids != "none") {
            for (;;) {
                const auto comma = gids.find(',');
                uint32_t gid = 0;
                if (!BindingNumber(gids.substr(0, comma), &gid)) return {};
                if (comma == gids.npos) break;
                gids.remove_prefix(comma + 1);
            }
        }
        const auto installer = fields[9];
        if (installer != "@system" && installer != "@product" && installer != "@null" &&
            !BindingPackageName(installer)) return {};
        if (id != uid) continue;
        if (installer != "@system" || !app_data) return {};
        members.push_back(pkg);
    }
    std::sort(members.begin(), members.end());
    const auto matches = [&](std::initializer_list<std::string_view> expected) {
        if (members.size() != expected.size()) return false;
        for (auto pkg : expected) {
            if (!std::binary_search(members.begin(), members.end(), pkg)) return false;
        }
        return true;
    };
    const bool contacts = app && matches(
            {"com.android.providers.contacts", "com.android.providers.contactkeys",
             "com.android.providers.blockednumber", "com.android.providers.userdictionary",
             "com.android.calllogbackup"});
    const bool network = uid == 1073 &&
            matches({"com.android.networkstack", "com.android.cellbroadcastservice",
                     "com.android.networkstack.tethering"});
    const bool phone = uid == 1001 &&
            matches({"com.android.phone", "com.android.providers.telephony",
                     "com.android.mms.service", "com.android.ons", "com.android.stk"});
    const bool downloads = app &&
            matches({"com.android.providers.downloads", "com.android.providers.downloads.ui",
                     "com.android.mtp", "com.android.soundpicker"});
    const bool shared = contacts || network || phone || downloads;
    // PhotopickerDeviceConfigReceiver only needs ActivityThread.attach here.
    const bool picker = app && matches({"com.android.photopicker"});
    // r2 checks GET_ANY_PROVIDER_TYPE in the provider process even for SYSTEM_UID.
    const bool media = app && matches({"com.android.providers.media.module"});
    bool single = picker || media || (uid == 1068 && matches({"com.android.se"})) ||
                  (uid == 1027 && matches({"com.android.nfc"})) ||
                  (uid == 2000 && matches({"com.android.shell"}));
    // Java attach failures observed in the blank offline boot have a separate
    // policy from the desktop's BootApp grants.
    if (app && members.size() == 1) {
        for (auto pkg : {"com.android.quicksearchbox", "com.android.externalstorage",
                         "android.ext.services", "com.android.devicelockcontroller",
                         "com.android.providers.calendar", "com.android.traceur",
                         "com.android.documentsui", "com.android.managedprovisioning",
                         "com.android.statementservice", "com.android.calendar",
                         "com.android.contacts",
                         "com.android.camera2", "com.android.cellbroadcastreceiver.module",
                         "com.android.devicediagnostics", "com.android.federatedcompute.services",
                         "com.android.healthconnect.controller",
                         "com.android.imsserviceentitlement", "com.android.messaging",
                         "com.android.ondevicepersonalization.services",
                         "com.android.packageinstaller", "com.android.rkpdapp"}) {
            if (members.front() == pkg) single = true;
        }
    }
    if (!single && !shared) return {};
    std::string audit = shared ? "shared[" : "single[";
    for (const auto& pkg : members) {
        if (audit.back() != '[') audit += ',';
        audit += pkg;
    }
    audit += ']';
    // The services still perform their own caller and operation checks.
    auto kind = BootBinding::Kind::App;
    if (picker || (uid == 2000 && matches({"com.android.shell"}))) {
        kind = BootBinding::Kind::ActivityOnly;
    }
    // ContentProvider enforces the client's read/write permissions in the provider UID.
    if (contacts || phone || downloads || (app && matches({"com.android.contacts"}))) {
        kind = BootBinding::Kind::PermissionChecker;
    }
    if (media) kind = BootBinding::Kind::MediaProvider;
    if (app && matches({"com.android.documentsui"})) kind = BootBinding::Kind::Documents;
    if (app && matches({"com.android.quicksearchbox"})) kind = BootBinding::Kind::Search;
    if (network) kind = BootBinding::Kind::Network;
    return {std::move(members), std::move(audit), kind};
}

inline BootBinding CurrentBootBindingIdentity(uid_t uid) {
    auto identity = BootBindingIdentity(ReadBootPackageList(), uid);
    struct stat st {};
    for (const auto& pkg : identity.packages) {
        if (lstat(("/data/user_de/0/" + pkg).c_str(), &st) || !S_ISDIR(st.st_mode) ||
            st.st_uid != uid || (st.st_mode & 07000) || (st.st_mode & 0700) != 0700 ||
            (st.st_mode & 0022)) return {};
    }
    return identity;
}

// Gralloc5 checks the allocator declaration, then libbinder loads the mapper
// using its own declaration and APEX information. Neither query returns a handle.
inline bool GraphicsMetadata(std::string_view pkg, std::string_view service, bool apex) {
    if (pkg != "com.android.systemui" && pkg != "com.android.launcher3" && pkg != kLatinIme) {
        return false;
    }
    return service == "mapper/minigbm" || (!apex && service == kBootAllocator);
}

inline bool AppQuery(std::string_view pkg, std::string_view service) {
    if (!BootApp(pkg)) return false;
    // r2 ActivityThread.attach, DisplayEventReceiver and the IME window's Gralloc5 path.
    if (pkg == kLatinIme) {
        return service == "activity" || service == "SurfaceFlingerAIDL" ||
               service == "SurfaceFlinger" || service == kBootAllocator;
    }
    if (service == "sensorservice") {
        return pkg == "com.android.systemui" || pkg == "com.android.launcher3";
    }
    if (service == "safety_center") {
        return pkg == "com.android.systemui" || pkg == "com.android.permissioncontroller";
    }
    // ActivityManager already supplies connectivity when binding the app.
    if (service == "lock_settings" || service == "media_router" ||
        service == "network_score" || service == "contextual_mode" || service == "clipboard" ||
        service == "nearby" || service == "statsmanager" || service == "netpolicy" ||
        service == "vpn_management") {
        return pkg == "com.android.systemui";
    }
    for (auto name : {"activity", "activity_task", "package", "permissionmgr", "permission",
                      "permission_checker", "appops", "user", "content", "platform_compat",
                      "display", "window", "input", "input_method", "accessibility", "power",
                      "SurfaceFlinger", "SurfaceFlingerAIDL", "graphicsstats", "mapper/minigbm",
                      kBootAllocator}) {
        if (service == name) return true;
    }
    // r2's first HOME handles setup in Provision before resolving Launcher3QuickStep.
    if (pkg == "com.android.provision") return false;
    if (pkg == "com.android.permissioncontroller") {
        return service == "role" || service == "device_policy" || service == "search" ||
               service == "legacy_permission";
    }
    if (service == "wallpaper" || service == "launcherapps" || service == "shortcut" ||
        service == "appwidget" || service == "notification") return true;
    // LauncherRecentsModule requires KeyguardManager. SearchRoleApi uses both managers.
    if (pkg == "com.android.launcher3") {
        return service == "trust" || service == "role" || service == "search" ||
               service == "device_policy";
    }
    // Non-null r2 FrameworkServicesModule providers and KeyguardManager dependencies.
    // PowerManager construction also requires thermalservice. Keyguard uses SliceManager.
    for (auto name : {"thermalservice", "slice", "statusbar", "overlay", "device_state", "audio",
                      "alarm", "battery",
                      "device_policy", "vibrator_manager", "trust", "uimode", "batterystats",
                      "dreams", "media_projection", "media_session", "deviceidle", "uri_grants",
                      "color_display", "sensor_privacy", "role", "usagestats", "location"}) {
        if (service == name) return true;
    }
    return false;
}
}  // namespace cm17
