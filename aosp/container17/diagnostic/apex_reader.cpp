// Offline fixture only. The inventory is regenerated from the verified mounted factory set.
#include <android/apex/BnApexService.h>
#include <android/os/IServiceManager.h>
#include <android-base/properties.h>
#include <android/log.h>
#include <binder/IPCThreadState.h>
#include <binder/Parcel.h>
#include <binder/ProcessState.h>
#include <selinux/selinux.h>
#include <unistd.h>

#include <cstdio>
#include <string_view>

#ifdef CM17_NAS_APEX_SESSIONS
#include "nas/apex_sessions.h"
#endif

namespace android {
using apex::ApexInfo;
using apex::BnApexService;
using apex::IApexService;
using Packages = std::vector<ApexInfo>;

static Packages inventory() {
    Packages list;
    auto add = [&](const char* name, const char* path, const char* version, int64_t code,
                   ApexInfo::Partition part) {
        ApexInfo& item = list.emplace_back();
        item.moduleName = name;
        item.modulePath = path;
        item.preinstalledModulePath = path;
        item.versionName = version;
        item.versionCode = code;
        item.isFactory = item.isActive = true;
        item.partition = part;
        // As in r2 GetApexInfo for an unchanged factory set.
    };
#include "verified_apex.inc"
    return list;
}

class Reader final : public apex::IApexServiceDelegator {
  public:
    Reader() : IApexServiceDelegator(sp<apex::IApexServiceDefault>::make()), list(inventory()) {}

    status_t onTransact(uint32_t code, const Parcel& data, Parcel* reply, uint32_t flags) override {
        if (code == IBinder::INTERFACE_TRANSACTION || code == IBinder::PING_TRANSACTION)
            return BnApexService::onTransact(code, data, reply, flags);
        auto* ipc = IPCThreadState::self();
        if (ipc->getCallingUid() != 1000 || ipc->getCallingPid() <= 1 ||
            (flags & IBinder::FLAG_ONEWAY) || !reply)
            return PERMISSION_DENIED;
        bool allowed = code == TRANSACTION_getActivePackages || code == TRANSACTION_getAllPackages;
#ifdef CM17_NAS_APEX_SESSIONS
        if (code == TRANSACTION_getSessions || code == TRANSACTION_markBootCompleted) {
            const auto caller = ipc->getCallingPid();
            auto sm = interface_cast<os::IServiceManager>(ProcessState::self()->getContextObject(nullptr));
            std::vector<os::ServiceDebugInfo> owners;
            allowed = sm && sm->getServiceDebugInfo(&owners).isOk() &&
                      cm17::FrameworkOwner(owners, caller) && cm17::EmptySessions("/metadata");
        }
#endif
        if (!allowed) return PERMISSION_DENIED;
        // Keep the generated interface token, argument and parcelable checks.
        return BnApexService::onTransact(code, data, reply, flags);
    }

    binder::Status getActivePackages(Packages* out) override { return read("active", out); }
    binder::Status getAllPackages(Packages* out) override { return read("all", out); }
#ifdef CM17_NAS_APEX_SESSIONS
    binder::Status getSessions(std::vector<apex::ApexSessionInfo>* out) override {
        out->clear();
        __android_log_print(ANDROID_LOG_INFO, "CM17Apex", "sessions pid=%d count=0",
                            IPCThreadState::self()->getCallingPid());
        return binder::Status::ok();
    }

    binder::Status markBootCompleted() override {
        // Observe StagingManager's notification. The framework owns the boot property.
        __android_log_print(ANDROID_LOG_INFO, "CM17Apex", "boot notification pid=%d",
                            IPCThreadState::self()->getCallingPid());
        return binder::Status::ok();
    }
#endif

  private:
    const Packages list;
    binder::Status read(const char* method, Packages* out) const {
        auto* ipc = IPCThreadState::self();
        if (ipc->getCallingUid() != 1000) return binder::Status::fromStatusT(PERMISSION_DENIED);
        *out = list;
        __android_log_print(ANDROID_LOG_INFO, "CM17Apex", "%s uid=%u pid=%d count=%zu",
                            method, ipc->getCallingUid(), ipc->getCallingPid(), out->size());
        return binder::Status::ok();
    }
};

static int verify(const sp<os::IServiceManager>& manager) {
    os::Service result;
    if (!manager->checkService2("apexservice", &result).isOk()) return 3;
    sp<IBinder> target;
    if (result.getTag() == os::Service::Tag::serviceWithMetadata)
        target = result.get<os::Service::Tag::serviceWithMetadata>().service;
    if (getuid() == 2000 || getuid() == 10000) {
        if (target) return 4;
        printf("uid=%u no handle\n", getuid());
        return 0;
    }
    if (!target || target->pingBinder() != OK ||
        target->getInterfaceDescriptor() != String16(u"android.apex.IApexService")) return 5;
    auto api = interface_cast<IApexService>(target);
    if (!api) return 6;
    const bool readable = getuid() == 1000;
    for (bool active : {true, false}) {
        Packages packages;
        auto status = active ? api->getActivePackages(&packages) : api->getAllPackages(&packages);
        if (readable) {
            if (!status.isOk() || packages != inventory()) return 7;
        } else if (status.transactionError() != PERMISSION_DENIED || !packages.empty()) {
            return 8;
        }
    }
    static_assert(BnApexService::TRANSACTION_installAndActivatePackage == 23);
    unsigned denied = 0;
    for (uint32_t code = IBinder::FIRST_CALL_TRANSACTION; code <= 24; ++code) {
        if (code == BnApexService::TRANSACTION_getActivePackages ||
            code == BnApexService::TRANSACTION_getAllPackages) continue;
        Parcel data, reply;
        if (target->transact(code, data, &reply) != PERMISSION_DENIED || reply.dataSize()) return 9;
        ++denied;
    }
    printf("uid=%u pid=%d reads=%d denied=%u\n", getuid(), getpid(), readable ? 2 : 0, denied);
    return 0;
}

static int run(std::string_view mode) {
    if (is_selinux_enabled() != 0 || access("/.dockerenv", F_OK) ||
        base::GetProperty("ro.product.name", "") != "cloudmobile_x86_64" ||
        base::GetProperty("ro.build.type", "") != "userdebug" ||
        !base::GetBoolProperty("ro.cm17.offline_system_server", false) ||
        !base::GetProperty("apexd.status", "").empty()) return 2;
    auto sm = interface_cast<os::IServiceManager>(ProcessState::self()->getContextObject(nullptr));
    if (!sm) return 10;
    if (mode == "check") return verify(sm);
    if (mode != "serve" || getuid() != 0 || getppid() != 1) return 11;
    auto status = sm->addService("apexservice", sp<Reader>::make(), false,
                                 os::IServiceManager::DUMP_FLAG_PRIORITY_DEFAULT);
    if (!status.isOk()) return 12;
    ProcessState::self()->startThreadPool();
    IPCThreadState::self()->joinThreadPool();
    return 13;
}
}  // namespace android

int main(int argc, char** argv) {
    return argc == 2 ? android::run(argv[1]) : 1;
}
