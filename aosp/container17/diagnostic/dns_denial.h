#pragma once

// Only staged in the standalone diagnostic copy of DnsProxyListener.cpp.
#include <cerrno>
#include <cstdlib>
#include <string_view>
#include <unistd.h>

namespace cm17 {
inline bool AllowDenial(int status, const char* marker, std::string_view exe, uid_t uid,
                        pid_t parent) {
    return (status == -ENOENT || status == -EACCES || status == -EPERM) && uid == 0 &&
           parent == 1 && marker && std::string_view(marker) == "deny-v1" &&
           exe == "/system/bin/cm17-offline-dns";
}

inline bool StandaloneDenial(int status) {
    char path[128];
    const auto size = readlink("/proc/self/exe", path, sizeof(path));
    return size > 0 && static_cast<size_t>(size) < sizeof(path) &&
           AllowDenial(status, getenv("CM17_DNS_PROXY"), {path, static_cast<size_t>(size)},
                       getuid(), getppid());
}
} // namespace cm17
