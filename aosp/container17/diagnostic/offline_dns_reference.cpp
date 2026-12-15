// Compiled by compare_offline_dns.py with the external r2 sources. No Binder or IP sockets.
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <netd_resolv/resolv.h>
#include <sstream>

#include "offline_dns.h"

static int scenario;
static std::string calls;
using binder_status_t = int;
constexpr int STATUS_OK = 0;
static bool isDebuggable() { return true; }
static int resolv_set_log_severity(int level) { return level; }
struct Log {
    const char* level;
    std::ostringstream line;
    explicit Log(const char* severity) : level(severity) {}
    template <class T> Log& operator<<(const T& value) {
        line << value;
        return *this;
    }
    ~Log() {
        const auto message = line.str();
        if (message.starts_with("CM17 ")) {
            std::fprintf(stderr, "%s %s\n", level, message.c_str());
            std::fflush(stderr);
        }
    }
};
#define LOG(level) Log(#level)
#define PLOG(level) Log(#level)

namespace android::base {
enum Level { INFO, WARNING };
void InitLogging(void*) {}
void SetMinimumLogSeverity(Level) {}
} // namespace android::base

#ifdef CM17_TEST_DENIAL
#include "dns_denial_reference.h"
#endif
#include "dns_proxy_reference.h"

namespace android::net {
struct DnsTlsDispatcher {
    static DnsTlsDispatcher& getInstance() {
        static DnsTlsDispatcher instance;
        return instance;
    }
};
struct PrivateDnsConfiguration {
    static PrivateDnsConfiguration& getInstance() {
        static PrivateDnsConfiguration instance;
        return instance;
    }
    void setObserver(DnsTlsDispatcher*) {}
};
struct DnsResolver {
    DnsResolver();
    static DnsResolver* getInstance();
    bool start();
    int setLogSeverity(int32_t);
    DnsProxyListener mDnsProxyListener;
};
extern DnsResolver* gDnsResolv;
extern ResolverNetdCallbacks gResNetdCallbacks;

struct DnsResolverService {
    static int start();
    static DnsResolverService& getInstance() {
        static DnsResolverService instance;
        return instance;
    }
    DnsResolverService& asBinder() { return *this; }
    void* get() { return this; }
#include "service_name.inc"
};
int AServiceManager_addService(void* binder, std::string_view name) {
    assert(binder && name == "dnsresolver");
    input::mark("PUBLISH");
    calls += 'B';
    return scenario == 33 ? -1 : STATUS_OK;
}
void ABinderProcess_startThreadPool() {
    input::mark("POOL");
    calls += 'T';
}
#include "service_start.inc"
} // namespace android::net

#include "DnsResolver.cpp"

int main(int argc, char** argv) {
#ifdef CM17_TEST_DENIAL
    assert(argc == 5 || argc == 7);
    android::net::selectIdentity(argv[--argc]);
#endif
    assert(argc == 4 || argc == 6);
    input::map = std::atoi(argv[2]);
    input::errors.fill(std::atoi(argv[3]));
    if (argc == 6) {
        input::errors[1] = std::atoi(argv[4]);
        input::errors[2] = std::atoi(argv[5]);
    }
    std::signal(SIGABRT, input::aborted);
    scenario = std::atoi(argv[1]);
    if (scenario == 34) {
        std::printf("%d\n", ADnsHelper_init());
        return 0;
    }
    auto cb = cm17::kOfflineCallbacks;
    if (scenario < 32) {
        if (!(scenario & 1))
            cb.check_calling_permission = nullptr;
        if (!(scenario & 2))
            cb.get_network_context = nullptr;
        if (!(scenario & 4))
            cb.log = nullptr;
        if (!(scenario & 8))
            cb.tagSocket = nullptr;
        if (!(scenario & 16))
            cb.evaluate_domain_name = nullptr;
    }
    assert(resolv_init(&cb) == (scenario == 31));
    assert(calls == (scenario < 31 ? "" : scenario == 31 ? "LBT" : scenario == 32 ? "L" : "LB"));
#ifdef CM17_TEST_DENIAL
    android::net::checkDenials(input::map != 0);
#endif
}
