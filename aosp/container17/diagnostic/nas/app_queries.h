#pragma once

#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

#include <array>
#include <charconv>
#include <string>
#include <string_view>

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

inline std::string CurrentBootPackage(uid_t uid) {
    const int dir = open("/data/system", O_DIRECTORY | O_NOFOLLOW | O_RDONLY | O_CLOEXEC);
    if (dir < 0) return {};
    struct stat st {};
    const bool trusted = fstat(dir, &st) == 0 && st.st_uid == 1000 && !(st.st_mode & 0002);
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
    }
    close(fd);
    const auto pkg = BootPackage(data, uid);
    if (pkg.empty() || lstat(("/data/user_de/0/" + pkg).c_str(), &st) ||
        !S_ISDIR(st.st_mode) || st.st_uid != uid || (st.st_mode & 0022)) return {};
    return pkg;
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
