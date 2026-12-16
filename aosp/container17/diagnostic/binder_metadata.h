// Included only by the private libbinder of the offline keystore2 fixture.
#pragma once

#include <android-base/file.h>
#include <android-base/properties.h>
#include <android/log.h>
#include <android/hardware/security/keymint/SecurityLevel.h>
#include <cstdlib>
#include <string_view>
#include <unistd.h>
#include "binder_module.h"
#ifdef CM17_NAS_DEVICE_REFUSAL
#include <binder/Status.h>
#include "device_notice.h"
#endif

namespace android::cm17 {
constexpr std::u16string_view kMain = u"android.system.keystore2.IKeystoreService";
constexpr std::u16string_view kLevel = u"android.system.keystore2.IKeystoreSecurityLevel";

constexpr bool selected(std::u16string_view name) {
    return name == kMain ||
           name == u"android.security.apc.IProtectedConfirmation" ||
           name == u"android.security.authorization.IKeystoreAuthorization" ||
           name == u"android.security.metrics.IKeystoreMetrics";
}

constexpr bool deployment(uid_t uid, uid_t effective, std::string_view product, std::string_view type) {
    return uid == 1017 && effective == 1017 && product == "cloudmobile_x86_64" && type == "userdebug";
}
static_assert(!deployment(0, 1017, "cloudmobile_x86_64", "userdebug"));
static_assert(!deployment(1017, 0, "cloudmobile_x86_64", "userdebug"));
static_assert(!deployment(1017, 1017, "cloudmobile_x86_64", "user"));
static_assert(!deployment(1017, 1017, "cloudmobile_x86_64_other", "userdebug"));
static_assert(!selected(u"android.security.maintenance.IKeystoreMaintenance"));
static_assert(!selected(u"android.system.keystore2.IKeystoreSecurityLevel"));

inline bool offlineKeystore() {
    const char* marker = getenv("CM17_BINDER_METADATA");
    if (!marker || std::string_view(marker) != "1" ||
        access("/.dockerenv", F_OK) || !access("/dev/kvm", F_OK)) return false;
    constexpr char argv[] = "/system/bin/keystore2\0/data/misc/keystore\0--cm17-offline";
    std::string cmd, fs;
    return base::ReadFileToString("/proc/self/cmdline", &cmd) &&
           cmd == std::string_view(argv, sizeof(argv)) &&
           base::ReadFileToString("/proc/filesystems", &fs) && fs.find("selinuxfs") == fs.npos &&
           deployment(getuid(), geteuid(), base::GetProperty("ro.product.name", ""),
                      base::GetProperty("ro.build.type", ""));
}

inline bool levelEnabled() {
    static const bool enabled = [] {
        const char* value = getenv("CM17_BINDER_LEVEL");
        return value && std::string_view(value) == "1" && offlineKeystore();
    }();
    return enabled;
}

inline bool restricted(BBinder& object) {
    static const bool active = offlineKeystore();
    if (!active) return false;
    const auto& descriptor = object.getInterfaceDescriptor();
    const std::u16string_view name(descriptor.c_str(), descriptor.size());
#ifdef CM17_NAS_FIRST_USER
    if (name == u"android.system.keystore2.IKeystoreOperation") return true;
#endif
    return selected(name) || (name == kLevel && levelEnabled());
}

// Exercise the same serialization path in the same process without publishing a service.
inline bool checkUnrelatedObject() {
    class Control final : public BBinder {
        const String16 name{u"android.security.metrics.IKeystoreMetrics.extra"};
        const String16& getInterfaceDescriptor() const override { return name; }
    };
    auto control = sp<Control>::make();
    control->setRequestingSid(true);
    Parcel parcel;
    const sp<IBinder> object = control;
    if (!control->isRequestingSid() || parcel.writeStrongBinder(object) != OK) return false;
    parcel.setDataPosition(0);
    const auto* flat = parcel.readObject(false);
    if (!flat || flat->hdr.type != BINDER_TYPE_BINDER ||
        !(flat->flags & FLAT_BINDER_FLAG_TXN_SECURITY_CTX)) return false;
    __android_log_print(ANDROID_LOG_INFO, "CM17Scope", "unrelated object kept SID flag");
    return true;
}

// Only the canonical V1 C++ request sent by the offline fixture. Do not consume the
// caller's Parcel. The NDK and Rust stubs still validate and dispatch the real request.
inline bool levelQuery(const String16& descriptor, uint32_t code, const Parcel& data) {
    using hardware::security::keymint::SecurityLevel;
    auto* state = IPCThreadState::self();
    if (code != IBinder::FIRST_CALL_TRANSACTION || !levelEnabled() ||
        std::u16string_view(descriptor.c_str(), descriptor.size()) != kMain ||
        state->getCallingUid() != 0 || state->getCallingPid() <= 1 ||
        state->getCallingPid() == getpid() || data.objectsCount() || !data.dataSize()) return false;
    Parcel expected;
    return expected.writeInterfaceToken(descriptor) == OK &&
           expected.writeInt32(static_cast<int32_t>(SecurityLevel::TRUSTED_ENVIRONMENT)) == OK &&
           data.compareData(expected) == 0;
}

#ifdef CM17_NAS_DEVICE_REFUSAL
// This branch never dispatches to the authorization service. Only the encoding of
// the error changes for r2 TrustManagerService's passwordless notification.
inline status_t refuseNotice(const String16& descriptor, uint32_t code, const Parcel& data,
                             Parcel* reply, uint32_t flags) {
    static_assert(IBinder::FIRST_CALL_TRANSACTION + 1 == 2);
    const auto* state = IPCThreadState::self();
    const pid_t pid = state->getCallingPid();
    const char* marker = getenv("CM17_NAS_DEVICE_REFUSAL");
    if (!marker || std::string_view(marker) != "1" || !levelEnabled() ||
        !deviceNotice({descriptor.c_str(), descriptor.size()}, code, state->getCallingUid(), pid,
                      reply != nullptr, flags & IBinder::FLAG_ONEWAY, data.objectsCount()) ||
        reply->dataSize() || reply->objectsCount() || data.isForRpc() ||
        base::GetProperty("ro.cm17.offline_system_server", "") != "1") return PERMISSION_DENIED;
    std::string stat;
    if (!base::ReadFileToString("/proc/" + std::to_string(pid) + "/stat", &stat) ||
        !originalServer(pid, base::GetProperty("ro.cm17.boot_server", ""), stat))
        return PERMISSION_DENIED;
    Parcel expected;
    if (expected.writeInterfaceToken(descriptor) != OK || expected.writeInt32(0) != OK ||
        expected.writeInt32(-1) != OK ||
        !noticePrefix(data.data(), data.dataSize(), expected.data(), expected.dataSize()))
        return PERMISSION_DENIED;
    constexpr int32_t denied = 6;  // android.security.authorization.ResponseCode.PERMISSION_DENIED
    const status_t result = binder::Status::fromServiceSpecificError(denied).writeToParcel(reply);
    if (result != OK) return PERMISSION_DENIED;
    reply->setDataPosition(0);
    __android_log_print(ANDROID_LOG_INFO, "CM17Refusal", "pid=%d notice denied code=%d", pid, denied);
    return result;
}
#endif

#ifdef CM17_NAS_FIRST_USER
inline bool firstUser(const String16& descriptor, uint32_t code, const Parcel& data,
                      const Parcel& reply) {
    const auto* state = IPCThreadState::self();
    const pid_t pid = state->getCallingPid();
    const char* marker = getenv("CM17_NAS_FIRST_USER");
    if (!marker || std::string_view(marker) != "1" || !levelEnabled() ||
        state->getCallingUid() != 1000 || pid <= 1 || data.isForRpc() || !data.dataSize() ||
        data.objectsCount() || reply.dataSize() || reply.objectsCount() ||
        base::GetProperty("ro.cm17.offline_system_server", "") != "1") return false;
    std::string stat;
    if (!base::ReadFileToString("/proc/" + std::to_string(pid) + "/stat", &stat) ||
        !originalServer(pid, base::GetProperty("ro.cm17.boot_server", ""), stat)) return false;
    const std::u16string_view name(descriptor.c_str(), descriptor.size());
    if (firstUserMethod(name, code)) return true;
    if (!deviceNotice(name, code, state->getCallingUid(), pid, true, false, 0)) return false;
    // Only the non-null synthetic-password notification. Never copy its payload.
    for (const int32_t bytes : {32, 64}) {
        Parcel prefix;
        if (prefix.writeInterfaceToken(descriptor) == OK && prefix.writeInt32(0) == OK &&
            prefix.writeInt32(bytes) == OK &&
            derivedNotice(data.data(), data.dataSize(), prefix.data(), prefix.dataSize(), bytes))
            return true;
    }
    return false;
}
#endif

inline bool check(const String16& descriptor, uint32_t code, const Parcel& data, Parcel* reply,
                  uint32_t flags) {
    static const bool control = checkUnrelatedObject();
    if (!control) return false;
    const bool metadata = code == IBinder::PING_TRANSACTION || code == IBinder::INTERFACE_TRANSACTION;
    const bool oneway = flags & IBinder::FLAG_ONEWAY;
    bool allowed = reply && !oneway && (metadata ? !data.dataSize() :
                                         levelQuery(descriptor, code, data));
#ifdef CM17_NAS_FIRST_USER
    if (!allowed && !metadata && reply && !oneway)
        allowed = firstUser(descriptor, code, data, *reply);
#endif
    const auto* state = IPCThreadState::self();
    __android_log_print(ANDROID_LOG_INFO, "CM17Binder",
                        "%s uid=%u pid=%d sid=%d code=%u allow=%d%s",
                        String8(descriptor).c_str(), state->getCallingUid(), state->getCallingPid(),
                        state->getCallingSid() != nullptr, code, allowed, oneway ? " oneway" : "");
    return allowed;
}
}  // namespace android::cm17
