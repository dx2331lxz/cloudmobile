#pragma once

#include <sys/types.h>
#include <cstdint>
#include <cstring>
#include <string>
#include <string_view>

namespace android::cm17 {
// Only the r2 methods needed to import and use the first lock-settings protector.
// Payload, namespace, operation and lifetime are checked by the typed Rust service.
constexpr bool firstUserMethod(std::u16string_view name, uint32_t code) {
    if (name == u"android.system.keystore2.IKeystoreService") return code == 1 || code == 2;
    if (name == u"android.system.keystore2.IKeystoreSecurityLevel") return code == 1 || code == 3;
    return name == u"android.system.keystore2.IKeystoreOperation" && code >= 2 && code <= 4;
}

// Pinned once by the runner after checking Zygote ancestry, UID, cgroup and display owner.
// The third element is Linux /proc/<pid>/stat field 22 in the same PID namespace.
inline bool originalServer(pid_t pid, std::string_view pin, std::string_view stat) {
    const std::string prefix = std::to_string(pid) + " (system_server) ";
    if (pid <= 1 || stat.substr(0, prefix.size()) != prefix) return false;
    stat.remove_prefix(prefix.size());
    std::string_view parent;
    for (int field = 3; field <= 22; ++field) {
        const auto end = stat.find(' ');
        if (!end || end == stat.npos) return false;
        const auto value = stat.substr(0, end);
        if (field == 4 || field == 22) {
            if (value.front() == '0' || value.find_first_not_of("0123456789") != value.npos)
                return false;
            if (field == 4) {
                if (value == "1") return false;
                parent = value;
            } else {
                return pin == std::to_string(pid) + ":" + std::string(parent) + ":" +
                              std::string(value);
            }
        }
        stat.remove_prefix(end + 1);
    }
    return false;
}

inline bool deviceNotice(std::u16string_view name, uint32_t code, uid_t uid, pid_t pid,
                         bool reply, bool oneway, size_t objects) {
    return name == u"android.security.authorization.IKeystoreAuthorization" &&
           code == 2 && uid == 1000 && pid > 1 && reply && !oneway && objects == 0;
}

// The Java caller's thread policy and work source can differ from the local Binder
// thread's. Compare only the public header, user and declared array length.
inline bool noticePrefix(const void* data, size_t size, const void* expected, size_t length) {
    constexpr size_t offset = 2 * sizeof(int32_t);
    if (!data || !expected || size != length || size <= offset) return false;
    int32_t header[2];
    memcpy(header, data, offset);
    return header[0] < 0 && (header[1] == -1 || header[1] == 1000) &&
           memcmp(static_cast<const char*>(data) + offset,
                  static_cast<const char*>(expected) + offset, size - offset) == 0;
}

inline bool derivedNotice(const void* data, size_t size, const void* prefix, size_t length,
                          size_t bytes) {
    return (bytes == 32 || bytes == 64) && size > bytes &&
           noticePrefix(data, size - bytes, prefix, length);
}
}  // namespace android::cm17
