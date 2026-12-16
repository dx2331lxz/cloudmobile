// Public host doubles. The separate r2 comparison uses the actual resolver header.
#include <cassert>
#include <cstdint>
#include <map>
#include <string>
#include <sys/types.h>
#include <unistd.h>

#define CM17_NETD_LISTENER 1
#define CM17_OFFLINE_DNS 1
#include "service_policy.h"

#ifndef CM17_TEST_R2
struct android_net_context {
    unsigned app_netid, app_mark, dns_netid, dns_mark;
    uid_t uid = static_cast<uid_t>(-1);
    unsigned flags;
    pid_t pid = -1;
};
struct ResolverNetdCallbacks {
    bool (*check_calling_permission)(const char*);
    void (*get_network_context)(unsigned, uid_t, android_net_context*);
    void (*log)(const char*);
    int (*tagSocket)(int, uint32_t, uid_t, pid_t);
    bool (*evaluate_domain_name)(const android_net_context&, const char*);
};
#else
#include <netd_resolv/resolv.h>
#endif

#include "dns_denial.h"
#include "offline_dns.h"

static void denialIdentity() {
    constexpr auto program = "/system/bin/cm17-offline-dns";
    for (int error : {ENOENT, EACCES, EPERM}) {
        assert(cm17::AllowDenial(-error, "deny-v1", program, 0, 1));
        assert(!cm17::AllowDenial(-error, nullptr, program, 0, 1));
        assert(!cm17::AllowDenial(-error, "deny-v2", program, 0, 1));
        assert(!cm17::AllowDenial(-error, "deny-v1", "/system/bin/netd", 0, 1));
        assert(!cm17::AllowDenial(-error, "deny-v1", program, 1000, 1));
        assert(!cm17::AllowDenial(-error, "deny-v1", program, 0, 2));
        assert(!cm17::StandaloneDenial(-error));
    }
    for (int status : {0, ENOENT, EACCES, EPERM, -EINVAL, -EIO, -ENOMEM, -EBADF, -ENOEXEC, -9999})
        assert(!cm17::AllowDenial(status, "deny-v1", program, 0, 1));
}

static void policy() {
    using namespace cm17;
    assert(AuditCaller("dnsresolver") && ShouldAudit("dnsresolver"));
    for (uid_t uid : {0, 1, 999, 1000, 1017, 1051, 1082, 2000, 2900, 9999, 10000, 100000}) {
        for (bool self : {false, true}) {
            assert(CanAdd(uid, "dnsresolver", self) == (uid == 0 && !self));
            assert(CanFind(uid, "dnsresolver") == (uid == 1000));
            assert(CanFind(uid, "netd") == (uid == 0 || uid == 1000 || uid == 1017));
            for (const char* name :
                 {"DnsResolver", "dnsResolver", "dnsresolver2", "dnsresolver ", " dnsresolver",
                  "dnsresolver/default", "dnsproxyd", "mdns", "android.net.IDnsResolver",
                  "android.net.IDnsResolver/default", ""})
                assert(!CanAdd(uid, name, self));
            assert(!CanAdd(uid, std::string("dnsresolver\0", 12), self));
        }
    }

    struct Entry {
        struct {
            uid_t uid;
            pid_t debugPid;
        } ctx;
    };
    std::map<std::string, Entry> services;
    auto allowed = [&](std::string_view name, pid_t pid, bool isolated = false) {
        return NetworkOwnerAllowed(services, name, pid, isolated);
    };
    assert(!allowed("dnsresolver", 42) && allowed("netd", 42));
    assert(!allowed("netd", 1) && !allowed("netd", 42, true));
    services["netd"] = {{0, 42}};
    assert(!allowed("netd", 42) && allowed("dnsresolver", 42));
    assert(!allowed("dnsresolver", 43) && !allowed("dnsresolver", 42, true));
    services["netd"].ctx.uid = 1000;
    assert(!allowed("dnsresolver", 42));
    services["netd"].ctx.uid = 0;
    services["dnsresolver"] = {{0, 42}};
    assert(!allowed("dnsresolver", 42) && !allowed("netd", 43));
    services.erase("netd");
    assert(!allowed("netd", 43));
}

static void proxy() {
    using namespace cm17;
    const char* path = "dnsproxyd";
    assert(!PrivateProxy(-1, path, getuid(), getgid()));
    for (int type : {SOCK_STREAM, SOCK_DGRAM}) {
        const int fd = socket(AF_UNIX, type, 0);
        assert(fd >= 0);
        sockaddr_un addr{};
        addr.sun_family = AF_UNIX;
        strcpy(addr.sun_path, path);
        assert(bind(fd, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == 0);
        assert(chmod(path, 0600) == 0);
        assert(PrivateProxy(fd, path, getuid(), getgid()) == (type == SOCK_STREAM));
        assert(!PrivateProxy(fd, path, getuid() + 1, getgid()));
        assert(!PrivateProxy(fd, "wrong", getuid(), getgid()));
        assert(!SocketOption(fd, SO_ACCEPTCONN, 1));
        if (type == SOCK_STREAM) {
#if defined(__APPLE__)
            const bool unsupported = !SocketOption(fd, SO_ACCEPTCONN, 0) && errno == ENOPROTOOPT;
#else
            const bool unsupported = false;
#endif
            assert(SocketOption(fd, SO_ACCEPTCONN, 0) == !unsupported);
            assert(listen(fd, 1) == 0);
            assert(PrivateProxy(fd, path, getuid(), getgid()));
            assert(SocketOption(fd, SO_ACCEPTCONN, 1) == !unsupported);
            assert(!SocketOption(fd, SO_ACCEPTCONN, 0));
            assert(chmod(path, 0660) == 0);
            assert(!PrivateProxy(fd, path, getuid(), getgid()));
        }
        assert(close(fd) == 0 && unlink(path) == 0);
        assert(!PrivateProxy(fd, path, getuid(), getgid()));
    }
}

int main() {
    denialIdentity();
    policy();
    proxy();
    using namespace cm17;
    constexpr auto cb = kOfflineCallbacks;
    assert(!cb.check_calling_permission("anything") && !cb.check_calling_permission(nullptr));
    cb.log("must not be printed");
    cb.log(nullptr);
    for (uid_t uid : {0u, 1000u, 10001u, UINT32_MAX}) {
        android_net_context context{42, 43, 44, 45, 1, 77, 123};
        cb.get_network_context(555, uid, &context);
        assert(!context.app_netid && !context.app_mark && !context.dns_netid && !context.dns_mark);
        assert(context.uid == uid && !context.flags && context.pid == -1);
        assert(!cb.evaluate_domain_name(context, nullptr));
        assert(!cb.evaluate_domain_name(context, "test.invalid"));
        assert(cb.tagSocket(-1, 0, uid, 0) == -EACCES);
        assert(cb.tagSocket(1, UINT32_MAX, uid, 2) == -EACCES);
    }
    constexpr auto lo = "Inter-|   Receive | Transmit\n face |bytes\n  lo: 0 0\n";
    assert(OnlyLoopback(lo));
    for (const auto& data : {std::string(), std::string("lo: 0\n"), std::string(lo) + "eth0: 0\n",
                             std::string(lo) + "lo: 0\n", std::string("a\nb\nlo0: 0\n")})
        assert(!OnlyLoopback(data));
    const std::string status =
        "Name:\tfixture\nCapInh:\t0000000000000000\nCapPrm:\t0000000000000000\n"
        "CapEff:\t0000000000000000\nCapBnd:\t0000000000000000\n"
        "CapAmb:\t0000000000000000\nNoNewPrivs:\t1\n";
    assert(NoPrivileges(status) && !NoPrivileges(""));
    for (auto field : {"CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb", "NoNewPrivs"}) {
        auto changed = status;
        auto end = changed.find('\n', changed.find(field));
        changed[end - 1] ^= 1;
        assert(!NoPrivileges(changed));
        assert(!NoPrivileges(status.substr(0, end)));
    }
}
