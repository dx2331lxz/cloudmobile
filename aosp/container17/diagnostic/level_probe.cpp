// Only the first read-only call of r2 KeystoreKey::initialize. Never request a key.
#include <android/system/keystore2/IKeystoreService.h>
#include <android/system/keystore2/BnKeystoreService.h>
#include <binder/IServiceManager.h>
#include <binder/Parcel.h>
#include <unistd.h>

#include <cstdio>
#include <string_view>

namespace {
using android::IBinder;
using android::Parcel;
using android::sp;
using android::hardware::security::keymint::SecurityLevel;
using android::system::keystore2::IKeystoreSecurityLevel;
using android::system::keystore2::IKeystoreService;
static_assert(android::system::keystore2::BnKeystoreService::TRANSACTION_getSecurityLevel ==
              IBinder::FIRST_CALL_TRANSACTION);

bool denied(const sp<IBinder>& target, uint32_t code, Parcel& request) {
    Parcel reply;
    return target->transact(code, request, &reply) == android::PERMISSION_DENIED && !reply.dataSize();
}

bool invalidQueries(const sp<IBinder>& handle, const sp<IKeystoreService>& service) {
    for (auto other : {SecurityLevel::SOFTWARE, SecurityLevel::KEYSTORE, SecurityLevel::STRONGBOX}) {
        sp<IKeystoreSecurityLevel> level;
        auto status = service->getSecurityLevel(other, &level);
        if (status.isOk() || status.transactionError() != android::PERMISSION_DENIED || level) return false;
    }
    for (auto test : {"token", "missing", "trailing"}) {
        const std::string_view name(test);
        Parcel request;
        if (request.writeInterfaceToken(name == "token" ? IKeystoreSecurityLevel::descriptor :
                                                        IKeystoreService::descriptor) != android::OK) return false;
        if (name != "missing" &&
            request.writeInt32(static_cast<int32_t>(SecurityLevel::TRUSTED_ENVIRONMENT)) != android::OK)
            return false;
        if (name == "trailing" && request.writeInt32(0) != android::OK) return false;
        if (!denied(handle, IBinder::FIRST_CALL_TRANSACTION, request)) return false;
    }
    return true;
}

bool inspectChild(const sp<IBinder>& child) {
    if (!child || !child->remoteBinder() || child->pingBinder() != android::OK) return false;
    Parcel empty, reply;
    android::String16 descriptor;
    if (child->transact(IBinder::INTERFACE_TRANSACTION, empty, &reply) != android::OK ||
        reply.readString16(&descriptor) != android::OK || reply.dataAvail() ||
        descriptor != IKeystoreSecurityLevel::descriptor) return false;
    // The child must reject even a correctly encoded parent request with the same code.
    Parcel parent;
    if (parent.writeInterfaceToken(IKeystoreService::descriptor) != android::OK ||
        parent.writeInt32(static_cast<int32_t>(SecurityLevel::TRUSTED_ENVIRONMENT)) != android::OK ||
        !denied(child, IBinder::FIRST_CALL_TRANSACTION, parent)) return false;
    for (uint32_t offset = 1; offset <= 6; ++offset) {
        if (!denied(child, IBinder::FIRST_CALL_TRANSACTION + offset, empty)) return false;
    }
    const uint32_t special[] = {IBinder::LAST_CALL_TRANSACTION, IBinder::LAST_CALL_TRANSACTION - 1,
                                IBinder::DUMP_TRANSACTION};
    for (uint32_t code : special) {
        if (!denied(child, code, empty)) return false;
    }
    Parcel malformed;
    if (malformed.writeInt32(1) != android::OK ||
        !denied(child, IBinder::PING_TRANSACTION, malformed) ||
        !denied(child, IBinder::INTERFACE_TRANSACTION, malformed)) return false;
    // A queued one-way request has no reply. The runner separately requires a denial in the server log.
    return child->transact(IBinder::PING_TRANSACTION, empty, nullptr, IBinder::FLAG_ONEWAY) == android::OK;
}
}  // namespace

int main(int argc, char** argv) {
    const bool child = argc == 2 && std::string_view(argv[1]) == "child";
    if ((!child && argc != 1) || (getuid() != 0 && (!child || (getuid() != 1000 && getuid() != 1017))) ||
        getgid() != 1000 || access("/.dockerenv", F_OK) ||
        !access("/dev/kvm", F_OK) || access("/system/lib64/cm17/libbinder.so", R_OK)) return 2;
    alarm(8);
    auto sm = android::defaultServiceManager();
    if (!sm) return 3;
    auto handle = sm->checkService(android::String16("android.system.keystore2.IKeystoreService/default"));
    if (!handle || !handle->remoteBinder() || handle->getInterfaceDescriptor() != IKeystoreService::descriptor)
        return 4;
    auto service = android::interface_cast<IKeystoreService>(handle);
    if (!service) return 5;
    const bool expectLevel = child && getuid() == 0;
    if (expectLevel && !invalidQueries(handle, service)) return 7;
    android::sp<IKeystoreSecurityLevel> level;
    auto status = service->getSecurityLevel(SecurityLevel::TRUSTED_ENVIRONMENT, &level);
    printf("uid=%u gid=%u pid=%d status=%d handle=%d", getuid(), getgid(), getpid(),
           status.transactionError(), level != nullptr);
    if (expectLevel) {
        if (!status.isOk() || !level) return 8;
        auto binder = android::IInterface::asBinder(level);
        if (binder == handle || !inspectChild(binder)) return 9;
        puts(" ping=0 exact=1");
        return 0;
    }
    puts("");
    return !status.isOk() && status.transactionError() == android::PERMISSION_DENIED && !level ? 0 : 6;
}
