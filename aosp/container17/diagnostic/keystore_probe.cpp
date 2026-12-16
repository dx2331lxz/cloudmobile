// Isolated r2 fixture. Metadata negatives send no interface token, arguments or key material.
#include <android/os/IServiceManager.h>
#include <binder/Parcel.h>
#include <binder/ProcessState.h>
#include <selinux/selinux.h>
#include <unistd.h>

#include <cstdio>
#include <string_view>

namespace android {
struct Endpoint {
    const char* name;
    const char16_t* descriptor;
    uint32_t methods;
};

bool rejected(const sp<IBinder>& target, uint32_t code, bool malformed = false) {
    Parcel request, reply;
    if (malformed && request.writeInt32(1) != OK) return false;
    const auto result = target->transact(code, request, &reply);
    if (result == PERMISSION_DENIED && !reply.dataSize()) return true;
    fprintf(stderr, "expected rejection code=%u status=%d bytes=%zu\n", code, result, reply.dataSize());
    return false;
}

int inspect(bool offline, bool metadata, bool powerInstall) {
    const Endpoint keys[] = {
            {"android.system.keystore2.IKeystoreService/default",
             u"android.system.keystore2.IKeystoreService", 10},
            {"android.security.apc", u"android.security.apc.IProtectedConfirmation", 3},
            {"android.security.authorization",
             u"android.security.authorization.IKeystoreAuthorization", 8},
            {"android.security.metrics", u"android.security.metrics.IKeystoreMetrics", 1},
            {"android.security.maintenance",
             u"android.security.maintenance.IKeystoreMaintenance", 0},
            {"android.security.legacykeystore",
             u"android.security.legacykeystore.ILegacyKeystore", 0},
    };
    // This mode only pings the original services and reads Binder descriptors.
    const Endpoint services[] = {
            {"suspend_control", u"android.system.suspend.ISuspendControlService", 0},
            {"suspend_control_internal",
             u"android.system.suspend.internal.ISuspendControlServiceInternal", 0},
            {"android.system.suspend.ISystemSuspend/default", u"android.system.suspend.ISystemSuspend", 0},
            {"installd", u"android.os.IInstalld", 0},
    };
    auto handle = ProcessState::self()->getContextObject(nullptr);
    if (!handle) return 3;
    auto sm = interface_cast<os::IServiceManager>(handle);
    if (!sm) return 4;
    bool passed = true;
    const auto* endpoints = powerInstall ? services : keys;
    const size_t count = powerInstall ? sizeof(services) / sizeof(Endpoint) : sizeof(keys) / sizeof(Endpoint);
    for (size_t index = 0; index < count; ++index) {
        const auto& endpoint = endpoints[index];
        os::Service result;
        const auto lookup = sm->checkService2(endpoint.name, &result);
        if (!lookup.isOk()) return 5;
        sp<IBinder> target;
        if (result.getTag() == os::Service::Tag::serviceWithMetadata) {
            target = result.get<os::Service::Tag::serviceWithMetadata>().service;
        }
        if (getuid() == 2000) {
            if (target) return 6;
            printf("denied %s\n", endpoint.name);
            continue;
        }
        if (!target) return 7;
        const status_t ping = target->pingBinder();
        Parcel request, reply;
        const status_t tx = target->transact(IBinder::INTERFACE_TRANSACTION, request, &reply);
        String16 descriptor;
        const bool exact = tx == OK && reply.readString16(&descriptor) == OK &&
                           descriptor == String16(endpoint.descriptor) && !reply.dataAvail();
        printf("%s uid=%u ping=%d descriptor_tx=%d exact=%d pid=%d\n",
               endpoint.name, getuid(), ping, tx, exact, getpid());
        // Record failed transactions as a reproduced fault, never as a functioning interface.
        const bool fault = endpoint.methods ? !metadata :
                (!offline && std::string_view(endpoint.name) == "android.security.maintenance");
        passed &= fault ? (ping == FAILED_TRANSACTION && tx == FAILED_TRANSACTION) : (ping == OK && exact);
        if (!passed || !metadata || !endpoint.methods) continue;
        for (uint32_t i = 0; i < endpoint.methods; ++i) {
            if (!rejected(target, IBinder::FIRST_CALL_TRANSACTION + i)) return 9;
        }
        if (!rejected(target, IBinder::LAST_CALL_TRANSACTION) ||
            !rejected(target, IBinder::LAST_CALL_TRANSACTION - 1) ||
            !rejected(target, IBinder::DUMP_TRANSACTION) ||
            !rejected(target, IBinder::PING_TRANSACTION, true) ||
            !rejected(target, IBinder::INTERFACE_TRANSACTION, true)) return 10;
    }
    return passed ? 0 : 8;
}
}  // namespace android

int main(int argc, char** argv) {
    if (argc != 2 || access("/.dockerenv", F_OK) || !access("/dev/kvm", F_OK) ||
        is_selinux_enabled() != 0 || access("/dev/__properties__", F_OK) ||
        (getuid() != 0 && getuid() != 1000 && getuid() != 1017 && getuid() != 2000)) return 2;
    const std::string_view mode(argv[1]);
    if (mode != "offline" && mode != "stock" && mode != "metadata" && mode != "power-install") return 2;
    alarm(8);
    return android::inspect(mode != "stock", mode == "metadata", mode == "power-install");
}
