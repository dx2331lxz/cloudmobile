// Test-only entry point and Access fixture for the product's unchanged ServiceManager.o.
// No Android init, property service, boot flags or application data.
#include "ServiceManager.h"
#include "binder_objects.h"
#include "service_policy.h"

#include <binder/IPCThreadState.h>
#include <binder/ProcessState.h>
#include <linux/android/binder.h>
#include <poll.h>
#include <selinux/selinux.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include <cstdio>

namespace android {
Access::Access() = default;
Access::~Access() = default;
std::string Access::CallingContext::toDebugString() const {
    return "test uid=" + std::to_string(uid);
}
Access::CallingContext Access::getCallingContext() {
    auto* ipc = IPCThreadState::self();
    return {ipc->getCallingPid(), ipc->getCallingUid(), {}};
}
bool Access::canFind(const CallingContext& ctx, const std::string& name) {
    bool ok = cm17::CanFind(ctx.uid);
    printf("find %s uid=%u pid=%d allowed=%d\n", name.c_str(), ctx.uid, ctx.debugPid, ok);
    return ok;
}
bool Access::canAdd(const CallingContext& ctx, const std::string& name) {
    bool ok = cm17::CanAdd(ctx.uid, name, ctx.debugPid == getpid());
    printf("add %s uid=%u pid=%d allowed=%d\n", name.c_str(), ctx.uid, ctx.debugPid, ok);
    return ok;
}
bool Access::canList(const CallingContext& ctx) {
    return cm17::CanList(ctx.uid);
}

static int server(std::string_view mode) {
    if (getuid() != 1000 || getpid() != 1) return 2;
    alarm(30);
    auto ps = ProcessState::initWithDriver("/dev/binder");
    ps->setThreadPoolMaxThreadCount(0);
    ps->setCallRestriction(ProcessState::CallRestriction::FATAL_IF_NOT_ONEWAY);
    auto* ipc = IPCThreadState::self();
    ipc->disableBackgroundScheduling(true);
    auto sm = sp<ServiceManager>::make(std::make_unique<Access>());
    sm->setRequestingSid(true);  // Identical in all arms.
    auto status = sm->addService("manager", sm, false, os::IServiceManager::DUMP_FLAG_PRIORITY_DEFAULT);
    printf("self_registration=%d\n", status.isOk());
    if (!status.isOk()) return 3;
    ipc->setTheContextObject(sm);
    int fd = -1;
    if (ipc->setupPolling(&fd) != OK || fd < 0) return 4;
    if (mode == "stock") {
        if (!ps->becomeContextManager()) return 5;
    } else if (mode == "plain") {
        flat_binder_object obj{};
        if (ioctl(fd, BINDER_SET_CONTEXT_MGR_EXT, &obj)) return 5;
    } else if (mode == "legacy") {
        int unused = 0;
        if (ioctl(fd, BINDER_SET_CONTEXT_MGR, &unused)) return 5;
    } else {
        return 2;
    }
    puts("listening");
    pollfd pfd{fd, POLLIN, 0};
    for (;;) {
        int n = poll(&pfd, 1, 10000);
        if (n < 0 && errno == EINTR) continue;
        if (n != 1 || !(pfd.revents & POLLIN) || ipc->handlePolledCommands() != OK) return 6;
    }
}

static int client() {
    if (getuid() != 0 && getuid() != 2000) return 2;
    alarm(5);
    // Direct AIDL avoids waiting for the absent Android property service.
    auto handle = ProcessState::self()->getContextObject(nullptr);
    if (handle == nullptr) return 7;
    auto sm = interface_cast<os::IServiceManager>(handle);
    if (sm == nullptr) return 8;
    os::Service result;
    auto check = sm->checkService2("manager", &result);
    bool found = check.isOk() && result.getTag() == os::Service::Tag::serviceWithMetadata &&
                 result.get<os::Service::Tag::serviceWithMetadata>().service != nullptr;
    // A disposable Binder object tests only the name/UID used by VoldNativeService::publish.
    // It is never connected to a real Android instance and implements no storage operations.
    auto add = sm->addService("vold", sp<BBinder>::make(), false,
                              os::IServiceManager::DUMP_FLAG_PRIORITY_DEFAULT);
    printf("uid=%u pid=%d check_tx=%d check_ex=%d found=%d mock_vold_tx=%d mock_vold_ex=%d\n",
           getuid(), getpid(), check.transactionError(), check.exceptionCode(), found,
           add.transactionError(), add.exceptionCode());
    if (!check.isOk() || add.transactionError() != OK) return 9;
    if (getuid() == 0) return found && add.isOk() ? 0 : 10;
    return !found && add.exceptionCode() == binder::Status::EX_SECURITY ? 0 : 11;
}
}  // namespace android

int main(int argc, char** argv) {
    setbuf(stdout, nullptr);
    if (argc != 2 || access("/.dockerenv", F_OK) || is_selinux_enabled() != 0 ||
        !access("/dev/kvm", F_OK) || !access("/dev/__properties__", F_OK)) return 2;
    const std::string_view mode(argv[1]);
    if (mode == "publish" || mode == "reverse") return android::objects::publish(mode == "reverse");
    if (mode == "direct" || mode == "manager") return android::objects::query(mode);
    return mode == "client" ? android::client() : android::server(mode);
}
