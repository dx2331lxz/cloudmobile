// Standalone, offline r2 listener fixture. No network controllers or traffic generation.
#include "EventReporter.h"
#include "netd_listener_policy.h"
#include <android/net/BnNetd.h>
#include <android/net/BnNetdUnsolicitedEventListener.h>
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

#ifdef CM17_OFFLINE_DNS
#include <android-base/file.h>
#include <cutils/sockets.h>
#include <cstdlib>
#include <optional>
#include <netd_resolv/resolv.h>
#include "offline_dns.h"
#endif

namespace android {
using net::BnNetd;
using net::INetd;
using net::INetdUnsolicitedEventListener;
using binder::Status;

constexpr uint32_t kIsAlive = BnNetd::TRANSACTION_isAlive;
constexpr uint32_t kRegister = BnNetd::TRANSACTION_registerUnsolicitedEventListener;
constexpr uint32_t kLast = BnNetd::TRANSACTION_networkAllowBypassVpnOnNetwork;
static_assert(INetd::VERSION == 18 && kIsAlive == 1 && kRegister == 90 && kLast == 110);
static_assert(INetd::HASH == "c1bb4eac63bf70e3b1fc43f626693deafb43c5b0");

class OfflineListener final : public net::INetdDelegator {
    EventReporter reporter;
  public:
    OfflineListener() : INetdDelegator(sp<net::INetdDefault>::make()) {}
    int32_t getInterfaceVersion() override { return BnNetd::getInterfaceVersion(); }
    std::string getInterfaceHash() override { return BnNetd::getInterfaceHash(); }
    size_t count() const { return reporter.getNetdUnsolicitedEventListenerMap().size(); }

    status_t onTransact(uint32_t code, const Parcel& data, Parcel* reply, uint32_t flags) override {
        if (!reply || (flags & IBinder::FLAG_ONEWAY)) return PERMISSION_DENIED;
        if (code == IBinder::INTERFACE_TRANSACTION || code == IBinder::PING_TRANSACTION ||
            code == TRANSACTION_getInterfaceVersion || code == TRANSACTION_getInterfaceHash)
            return BnNetd::onTransact(code, data, reply, flags);
#ifdef CM17_OFFLINE_DNS
        if (code == kIsAlive) return BnNetd::onTransact(code, data, reply, flags);
#endif
        if (code == kRegister) {
            auto* ipc = IPCThreadState::self();
            if (!cm17::CanRegisterNetdListener(ipc->getCallingUid(), ipc->getCallingPid())) {
                __android_log_print(ANDROID_LOG_INFO, "CM17Net", "denied uid=%u pid=%d",
                                    ipc->getCallingUid(), ipc->getCallingPid());
                return Status::fromExceptionCode(Status::EX_SECURITY).writeToParcel(reply);
            }
            return BnNetd::onTransact(code, data, reply, flags);
        }
        if (code < IBinder::FIRST_CALL_TRANSACTION || code > kLast || !data.checkInterface(this))
            return PERMISSION_DENIED;
        return Status::fromExceptionCode(Status::EX_UNSUPPORTED_OPERATION).writeToParcel(reply);
    }

#ifdef CM17_OFFLINE_DNS
    Status isAlive(bool* alive) override {
        const auto* ipc = IPCThreadState::self();
        if (!cm17::CanReadOfflineNetdStatus(ipc->getCallingUid(), ipc->getCallingPid()))
            return Status::fromExceptionCode(Status::EX_SECURITY);
        // Report only this offline Binder service's liveness.
        *alive = true;
        return Status::ok();
    }
#endif

    Status registerUnsolicitedEventListener(const sp<INetdUnsolicitedEventListener>& listener) override {
        auto* ipc = IPCThreadState::self();
        const auto uid = ipc->getCallingUid();
        const auto pid = ipc->getCallingPid();
        if (!cm17::CanRegisterNetdListener(uid, pid)) return Status::fromExceptionCode(Status::EX_SECURITY);
        if (!listener) return Status::fromExceptionCode(Status::EX_NULL_POINTER);
        const auto object = IInterface::asBinder(listener);
        if (!object || !object->remoteBinder() || object->pingBinder() != OK ||
            object->getInterfaceDescriptor() != INetdUnsolicitedEventListener::descriptor)
            return Status::fromExceptionCode(Status::EX_ILLEGAL_ARGUMENT);
        reporter.registerUnsolEventListener(listener);
        auto current = reporter.getNetdUnsolicitedEventListenerMap();
        if (!current.count(listener)) return Status::fromExceptionCode(Status::EX_ILLEGAL_STATE);
        __android_log_print(ANDROID_LOG_INFO, "CM17Net", "registered uid=%u pid=%d count=%zu",
                            uid, pid, current.size());
        return Status::ok();
    }
};

static int check(const sp<os::IServiceManager>& sm) {
    os::Service result;
    if (!sm->checkService2("netd", &result).isOk()) return 3;
    sp<IBinder> remote;
    if (result.getTag() == os::Service::Tag::serviceWithMetadata)
        remote = result.get<os::Service::Tag::serviceWithMetadata>().service;
    if (getuid() == 2000 || getuid() == 10000) {
        if (remote) return 4;
        printf("uid=%u pid=%d no handle\n", getuid(), getpid());
        return 0;
    }
    if (!remote || !remote->remoteBinder() || remote->pingBinder() != OK ||
        remote->getInterfaceDescriptor() != String16(u"android.net.INetd")) return 5;
    auto api = interface_cast<INetd>(remote);
    if (!api || api->getInterfaceVersion() != INetd::VERSION || api->getInterfaceHash() != INetd::HASH)
        return 6;
    auto callback = sp<net::INetdUnsolicitedEventListenerDelegator>::make(
            sp<net::INetdUnsolicitedEventListenerDefault>::make());
    const auto uid = getuid();
    const auto pid = getpid();
#ifdef CM17_OFFLINE_DNS
    bool alive = false;
    const auto liveness = api->isAlive(&alive);
    const bool livenessAllowed = cm17::CanReadOfflineNetdStatus(uid, pid);
    if (livenessAllowed ? (!liveness.isOk() || !alive)
                        : (liveness.exceptionCode() != Status::EX_SECURITY || alive)) return 26;
#endif
    if (!cm17::CanRegisterNetdListener(uid, pid)) {
        if (api->registerUnsolicitedEventListener(callback).exceptionCode() != Status::EX_SECURITY)
            return 7;
        printf("denied uid=%u pid=%d\n", uid, pid);
        return 0;
    }
    if (api->registerUnsolicitedEventListener(nullptr).exceptionCode() != Status::EX_NULL_POINTER)
        return 8;
    unsigned unsupported = 0;
    for (uint32_t code = IBinder::FIRST_CALL_TRANSACTION; code <= kLast; ++code) {
        if (code == kRegister) continue;
#ifdef CM17_OFFLINE_DNS
        if (code == kIsAlive) continue;
#endif
        Parcel request, reply;
        Status status;
        if (request.writeInterfaceToken(INetd::descriptor) != OK ||
            remote->transact(code, request, &reply) != OK || status.readFromParcel(reply) != OK ||
            status.exceptionCode() != Status::EX_UNSUPPORTED_OPERATION || reply.dataAvail()) return 9;
        ++unsupported;
    }
    std::vector<std::string> interfaces;
    if (api->interfaceGetList(&interfaces).exceptionCode() != Status::EX_UNSUPPORTED_OPERATION ||
        !interfaces.empty()) return 10;
    if (!api->registerUnsolicitedEventListener(callback).isOk()) return 11;
    printf("registered uid=%u pid=%d version=%d unsupported=%u\n", uid, pid, INetd::VERSION, unsupported);
    fflush(stdout);
    // Hold the callback through an independent observation of the live registration.
    if (getchar() != 'y') return 12;
    // r2 keys its listener map by proxy, not by the remote Binder identity.
    if (!api->registerUnsolicitedEventListener(callback).isOk()) return 16;
    printf("repeated uid=%u pid=%d\n", uid, pid);
    fflush(stdout);
    return getchar() == 'z' ? 0 : 17;
}

#ifdef CM17_OFFLINE_DNS
// The stable metadata calls do not consume the one-shot SystemServer unstable interface.
static int checkDns(const sp<os::IServiceManager>& sm) {
    os::Service result;
    if (!sm->checkService2("dnsresolver", &result).isOk()) return 20;
    // This local service has no VINTF accessor. An accessor can itself contain a
    // live handle and must never be reported as a successful negative lookup.
    if (result.getTag() != os::Service::Tag::serviceWithMetadata) return 20;
    const auto remote = result.get<os::Service::Tag::serviceWithMetadata>().service;
    if (getuid() != 1000) {
        if (remote) return 21;
        printf("dnsresolver uid=%u pid=%d no handle\n", getuid(), getpid());
        return 0;
    }
    const String16 descriptor(u"android.net.IDnsResolver");
    if (!remote || !remote->remoteBinder() || remote->pingBinder() != OK ||
        remote->getInterfaceDescriptor() != descriptor) return 22;
    auto metadata = [&](uint32_t code, Parcel& reply) {
        Parcel request;
        Status status;
        return request.writeInterfaceToken(descriptor) == OK &&
               remote->transact(code, request, &reply) == OK &&
               status.readFromParcel(reply) == OK && status.isOk();
    };
    Parcel version, hash;
    std::string digest;
    if (!metadata(BnNetd::TRANSACTION_getInterfaceVersion, version) ||
        version.readInt32() != 18 || version.dataAvail() ||
        !metadata(BnNetd::TRANSACTION_getInterfaceHash, hash) ||
        hash.readUtf8FromUtf16(&digest) != OK || hash.dataAvail() ||
        digest != "be797c0b35262b405033f33534a9bc944c02017a") return 23;
    printf("dnsresolver uid=1000 pid=%d version=18 hash=%s\n", getpid(), digest.c_str());
    return 0;
}

static int prepareDns() {
    std::string devices, status;
    const int fd = android_get_control_socket("dnsproxyd");
    if (getgid() != 0 || geteuid() != 0 || getegid() != 0 ||
        base::GetProperty("ro.debuggable", "") != "1" ||
        base::GetProperty("ro.init.mnt_ns.count", "") != "1" ||
        !base::ReadFileToString("/proc/self/net/dev", &devices) || !cm17::OnlyLoopback(devices) ||
        !base::ReadFileToString("/proc/self/status", &status) || !cm17::NoPrivileges(status) ||
        !cm17::PrivateProxy(fd, "/dev/socket/dnsproxyd", 0, 0) ||
        !cm17::SocketOption(fd, SO_ACCEPTCONN, 0)) return -1;
    for (auto service : {"init.svc.netd", "init.svc.netd1shot", "init.svc.bpfloader",
                         "init.svc.zygote", "init.svc.zygote_secondary"}) {
        if (!base::GetProperty(service, "").empty()) return -1;
    }
    return setenv("ANDROID_DNS_MODE", "local", 1) == 0 ? fd : -1;
}
#endif

static int run(std::string_view mode) {
    if (is_selinux_enabled() != 0 || access("/.dockerenv", F_OK) ||
        base::GetProperty("ro.product.name", "") != "cloudmobile_x86_64" ||
        base::GetProperty("ro.build.type", "") != "userdebug" ||
        !base::GetProperty("sys.boot_completed", "").empty() ||
        !base::GetProperty("bpf.progs_loaded", "").empty()) return 2;
#ifdef CM17_OFFLINE_DNS
    int proxy = -1;
    if (mode == "serve") {
        if (getuid() != 0 || getppid() != 1 || (proxy = prepareDns()) < 0) return 24;
    }
#endif
    auto sm = interface_cast<os::IServiceManager>(ProcessState::self()->getContextObject(nullptr));
    if (!sm) return 13;
    ProcessState::self()->startThreadPool();
#ifdef CM17_OFFLINE_DNS
    if (mode == "check-dns") return checkDns(sm);
#endif
    if (mode == "check") return check(sm);
    if (mode != "serve" || getuid() != 0 || getppid() != 1) return 14;
    auto service = sp<OfflineListener>::make();
    size_t previous = service->count();
    __android_log_print(ANDROID_LOG_INFO, "CM17Net", "listeners=%zu", previous);
    if (!sm->addService("netd", service, false, os::IServiceManager::DUMP_FLAG_PRIORITY_DEFAULT).isOk())
        return 15;
#ifdef CM17_OFFLINE_DNS
    // r2 starts its Unix listener before registering the service. Exit the process on
    // any partial failure so Binder death and FD teardown cover both services.
    if (setenv("CM17_DNS_PROXY", "deny-v1", 1) != 0 ||
        !resolv_init(&cm17::kOfflineCallbacks) ||
        !cm17::PrivateProxy(proxy, "/dev/socket/dnsproxyd", 0, 0) ||
        !cm17::SocketOption(proxy, SO_ACCEPTCONN, 1)) return 25;
    __android_log_print(ANDROID_LOG_INFO, "CM17Dns", "resolver started pid=%d", getpid());
#endif
    for (;;) {
        size_t current = service->count();
        if (current != previous) {
            __android_log_print(ANDROID_LOG_INFO, "CM17Net", "listeners=%zu", current);
            previous = current;
        }
        usleep(20000);
    }
}
}  // namespace android

int main(int argc, char** argv) {
    return argc == 2 ? android::run(argv[1]) : 1;
}
