#pragma once

#include <private/android_filesystem_config.h>
#include <sys/types.h>

namespace cm17 {

inline constexpr bool CanRegisterNetdListener(uid_t uid, pid_t pid) {
    if (pid <= 1) return false;
#ifdef CM17_OFFLINE_DNS
    // This service is published only after prepareDns verifies the offline sandbox.
    if (uid == AID_NETWORK_STACK) return true;
#endif
    return uid == AID_SYSTEM;
}

inline constexpr bool CanReadOfflineNetdStatus(uid_t uid, pid_t pid) {
#ifdef CM17_OFFLINE_DNS
    constexpr bool offlineDns = true;
#else
    constexpr bool offlineDns = false;
#endif
    // Use only the two r2 fast paths in this early-boot offline service.
    return offlineDns && pid > 1 && (uid == AID_SYSTEM || uid == AID_NETWORK_STACK);
}

} // namespace cm17
