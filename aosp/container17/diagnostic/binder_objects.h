#pragma once

// Disposable Android 17 Binder fixture. The names only exercise the existing UID policy.
#include <android/os/IServiceManager.h>
#include <binder/Binder.h>
#include <binder/IPCThreadState.h>
#include <binder/Parcel.h>
#include <binder/ProcessState.h>
#include <unistd.h>

#include <cstdio>
#include <cstdlib>
#include <string_view>

namespace android::objects {
constexpr const char* kNames[] = {"android.security.maintenance", "android.security.metrics",
                                  "android.security.apc"};
constexpr uint32_t kEcho = IBinder::FIRST_CALL_TRANSACTION;
constexpr uint32_t kFetch = kEcho + 1;

inline const String16& descriptor() {
    static const String16 name(u"cm17.test.IEcho");
    return name;
}

class Echo final : public BBinder {
public:
    explicit Echo(bool sid) { setRequestingSid(sid); }
    const String16& getInterfaceDescriptor() const override { return descriptor(); }
    status_t onTransact(uint32_t code, const Parcel& data, Parcel* reply, uint32_t flags) override {
        auto* ipc = IPCThreadState::self();
        const auto uid = ipc->getCallingUid();
        const auto pid = ipc->getCallingPid();
        printf("receive sid=%d uid=%u pid=%d op=%u context=%d\n", isRequestingSid(), uid, pid,
               code, ipc->getCallingSid() != nullptr);
        if (code != kEcho) return BBinder::onTransact(code, data, reply, flags);
        uint32_t nonce;
        if (data.readUint32(&nonce) != OK || data.dataAvail() || reply == nullptr) return BAD_VALUE;
        if (reply->writeUint32(nonce) != OK || reply->writeUint32(uid) != OK ||
            reply->writeInt32(pid) != OK || reply->writeInt32(getpid()) != OK) return NO_MEMORY;
        return reply->writeInt32(isRequestingSid());
    }
};

class Factory final : public BBinder {
public:
    explicit Factory(bool reverse)
        : targets{sp<Echo>::make(reverse), sp<Echo>::make(!reverse)} {}
    const sp<IBinder> targets[2];
    status_t onTransact(uint32_t code, const Parcel& data, Parcel* reply, uint32_t flags) override {
        if (code != kFetch) return BBinder::onTransact(code, data, reply, flags);
        uint32_t index;
        if (data.readUint32(&index) != OK || index >= 2 || data.dataAvail() || !reply) return BAD_VALUE;
        return reply->writeStrongBinder(targets[index]);
    }
};

inline sp<os::IServiceManager> manager() {
    auto handle = ProcessState::self()->getContextObject(nullptr);
    if (!handle) return nullptr;
    return interface_cast<os::IServiceManager>(handle);
}

inline int publish(bool reverse) {
    if (getuid() != 1017 || getpid() == 1) return 2;
    alarm(25);
    const auto sm = manager();
    if (!sm) return 3;
    const auto factory = sp<Factory>::make(reverse);
    for (unsigned i = 0; i < 3; ++i) {
        sp<IBinder> target = factory;
        if (i < 2) target = factory->targets[i];
        auto status = sm->addService(kNames[i], target, false,
                                     os::IServiceManager::DUMP_FLAG_PRIORITY_DEFAULT);
        printf("publish name=%s sid=%d tx=%d ex=%d\n", kNames[i],
               target->localBinder()->isRequestingSid(), status.transactionError(), status.exceptionCode());
        if (!status.isOk()) return 4;
    }
    printf("published pid=%d\n", getpid());
    IPCThreadState::self()->joinThreadPool();
    return 5;
}

inline bool probe(const sp<IBinder>& target, std::string_view path, unsigned index) {
    Parcel empty, description, request, reply;
    String16 name;
    const auto tx = target->transact(IBinder::INTERFACE_TRANSACTION, empty, &description);
    const bool exact = tx == OK && description.readString16(&name) == OK && name == descriptor();
    const auto& cached = target->getInterfaceDescriptor();
    const uint32_t nonce = arc4random();
    if (request.writeUint32(nonce) != OK) return false;
    const auto echo = target->transact(kEcho, request, &reply);
    uint32_t answer = 0, uid = 0;
    int32_t pid = -1, server = -1, sid = -1;
    const bool verified = echo == OK && reply.readUint32(&answer) == OK && answer == nonce &&
            reply.readUint32(&uid) == OK && uid == getuid() &&
            reply.readInt32(&pid) == OK && pid == getpid() &&
            reply.readInt32(&server) == OK && server > 1 && server != getpid() &&
            reply.readInt32(&sid) == OK && !reply.dataAvail();
    printf("probe path=%s uid=%u pid=%d index=%u desc_tx=%d exact=%d empty=%d echo_tx=%d "
           "verified=%d server=%d sid=%d\n", path.data(), getuid(), getpid(), index, tx, exact,
           cached.size() == 0, echo, verified, server, sid);
    return exact && cached == descriptor() && verified;
}

inline int query(std::string_view path) {
    const uid_t uid = getuid();
    if (uid != 0 && uid != 1000 && uid != 1017 && uid != 2000) return 2;
    alarm(5);
    const auto sm = manager();
    if (!sm) return 3;
    bool passed = true;
    for (unsigned i = 0; i < 2; ++i) {
        const char* name = kNames[path == "manager" ? i : 2];
        os::Service result;
        const auto status = sm->checkService2(name, &result);
        sp<IBinder> target;
        if (status.isOk() && result.getTag() == os::Service::Tag::serviceWithMetadata)
            target = result.get<os::Service::Tag::serviceWithMetadata>().service;
        printf("lookup name=%s uid=%u pid=%d tx=%d ex=%d found=%d\n", name, uid, getpid(),
               status.transactionError(), status.exceptionCode(), target != nullptr);
        if (!status.isOk() || (target == nullptr) != (uid == 2000)) return 6;
        if (!target) continue;
        if (!target->remoteBinder()) return 7;
        if (path == "direct") {
            Parcel request, reply;
            if (request.writeUint32(i) != OK || target->transact(kFetch, request, &reply) != OK ||
                reply.readStrongBinder(&target) != OK || !target || !target->remoteBinder()) return 8;
        }
        if (!probe(target, path, i)) passed = false;
    }
    return passed ? 0 : 9;
}
}  // namespace android::objects
