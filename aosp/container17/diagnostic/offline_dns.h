#pragma once

// Include after the pinned r2 netd_resolv/resolv.h. No network controller or BPF calls.
#include <cerrno>
#include <cstdint>
#include <cstring>
#include <initializer_list>
#include <string_view>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>

namespace cm17 {

inline constexpr ResolverNetdCallbacks kOfflineCallbacks = {
    .check_calling_permission = [](const char*) { return false; },
    .get_network_context = [](unsigned, uid_t uid, android_net_context* context) {
        *context = {};
        context->uid = uid;
    },
    .log = [](const char*) {}, // Never forward query names or Binder arguments.
    .tagSocket = [](int, uint32_t, uid_t, pid_t) { return -EACCES; },
    .evaluate_domain_name = [](const android_net_context&, const char*) { return false; },
};

inline bool OnlyLoopback(std::string_view devices) {
    for (auto header : {"Inter-|", " face |"}) {
        const auto end = devices.find('\n');
        if (end == devices.npos || devices.substr(0, std::strlen(header)) != header) return false;
        devices.remove_prefix(end + 1);
    }
    const auto first = devices.find_first_not_of(" \t");
    return first != devices.npos && devices.substr(first, 3) == "lo:" &&
           devices.find('\n') == devices.size() - 1;
}

inline bool NoPrivileges(std::string_view status) {
    for (auto line : {"\nNoNewPrivs:\t1\n", "\nCapInh:\t0000000000000000\n",
                      "\nCapPrm:\t0000000000000000\n", "\nCapEff:\t0000000000000000\n",
                      "\nCapBnd:\t0000000000000000\n", "\nCapAmb:\t0000000000000000\n"}) {
        if (status.find(line) == status.npos) return false;
    }
    return true;
}

// Check init's inherited descriptor before starting r2, and the same listener afterwards.
inline bool SocketOption(int fd, int key, int expected) {
    int value = -1;
    socklen_t size = sizeof(value);
    return !getsockopt(fd, SOL_SOCKET, key, &value, &size) && size == sizeof(value) &&
           value == expected;
}

inline bool PrivateProxy(int fd, const char* path, uid_t uid, gid_t gid) {
    sockaddr_un addr{};
    socklen_t len = sizeof(addr);
    struct stat st {};
    if (fd < 0 || getsockname(fd, reinterpret_cast<sockaddr*>(&addr), &len) ||
        addr.sun_family != AF_UNIX || std::strncmp(addr.sun_path, path, sizeof(addr.sun_path)) ||
        lstat(path, &st) || !S_ISSOCK(st.st_mode) || (st.st_mode & 07777) != 0600 ||
        st.st_uid != uid || st.st_gid != gid)
        return false;
    return SocketOption(fd, SO_TYPE, SOCK_STREAM);
}

} // namespace cm17
