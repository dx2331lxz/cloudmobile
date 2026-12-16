#pragma once

#include <cerrno>
#include <cstring>
#include <dirent.h>
#include <fcntl.h>
#include <initializer_list>
#include <unistd.h>

namespace cm17 {
template <class Services>
bool FrameworkOwner(const Services& services, pid_t caller) {
    bool activity = false, package = false;
    for (const auto& service : services) {
        if (service.name == "activity") activity = service.debugPid == caller;
        if (service.name == "package") package = service.debugPid == caller;
    }
    return caller > 1 && activity && package;
}

// r2 apexd uses /metadata/apex/sessions. Check each path component on every call.
inline bool EmptySessions(const char* metadata) {
    constexpr int flags = O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC;
    int fd = open(metadata, flags);
    if (fd < 0) return false;
    for (const char* name : {"apex", "sessions"}) {
        int child = openat(fd, name, flags);
        close(fd);
        if (child < 0) return false;
        fd = child;
    }
    DIR* directory = fdopendir(fd);
    if (!directory) {
        close(fd);
        return false;
    }
    bool empty = false;
    for (;;) {
        errno = 0;
        dirent* entry = readdir(directory);
        if (!entry) {
            empty = errno == 0;
            break;
        }
        if (strcmp(entry->d_name, ".") && strcmp(entry->d_name, "..")) break;
    }
    return closedir(directory) == 0 && empty;
}
}  // namespace cm17
