// Host doubles at the map, framework socket and system property boundaries only.
// The proxy constructor and both native initialization functions come from r2.
#pragma once

#include <array>
#include <chrono>
#include <csignal>
#include <cstdio>
#include <memory>
#include <unistd.h>

namespace input {
inline int map;
inline std::array<int, 3> errors;
inline size_t attempts;

inline void mark(const char* label) {
    std::fprintf(stderr, "%s\n", label);
    std::fflush(stderr);
}

inline void aborted(int) {
    // Keep an abort distinct from a normal exit without generating a core file.
    (void)!write(STDERR_FILENO, "ABORT\n", 6);
    _exit(86);
}
}  // namespace input

namespace android::modules::sdklevel {
inline bool IsAtLeastT() { return true; }
}

namespace android::base {
struct Error {
    explicit Error(int n) : value(n) {}
    int code() const { return value; }
    int value;
};

template <class T> struct Result {
    Result() = default;
    Result(Error e) : status(e.code()) {}
    bool has_value() const { return !status; }
    Error error() const { return Error(status); }
    int status = 0;
};
inline bool SetProperty(const char*, const char*) { _exit(88); }
}  // namespace android::base

namespace android::net {
inline bool mainlineNetBpfLoadDone() { _exit(89); }
inline void waitForNetProgsLoaded() { _exit(90); }

struct TestMap {
    int index;
    base::Result<void> init(const char* path) {
        input::mark(path);
        if (input::map == index) {
            assert(input::attempts < input::errors.size());
            return base::Error(input::errors[input::attempts++]);
        }
        return {};
    }
};
struct DnsBpfHelper {
    TestMap mConfigurationMap{1}, mUidOwnerMap{2}, mDataSaverEnabledMap{3};
    base::Result<void> init();
};
#include "dns_maps.inc"
}  // namespace android::net

#include "dns_helper.inc"

namespace android::net {
struct FrameworkListener {
    explicit FrameworkListener(std::string_view name) { assert(name == "dnsproxyd"); }
    void registerCmd(void* command) {
        assert(command);
        ++registered;
    }
    int registered = 0;
};

struct DnsProxyListener : public FrameworkListener {
    static constexpr auto SOCKET_NAME = "dnsproxyd";
    struct GetAddrInfoCmd {};
    struct GetHostByAddrCmd {};
    struct GetHostByNameCmd {};
    struct ResNSendCommand {};
    struct GetDnsNetIdCommand {};
    std::unique_ptr<GetAddrInfoCmd> mGetAddrInfoCmd;
    std::unique_ptr<GetHostByAddrCmd> mGetHostByAddrCmd;
    std::unique_ptr<GetHostByNameCmd> mGetHostByNameCmd;
    std::unique_ptr<ResNSendCommand> mResNSendCommand;
    std::unique_ptr<GetDnsNetIdCommand> mGetDnsNetIdCommand;
    DnsProxyListener();
    int startListener() {
        assert(registered == 5);
        input::mark("LISTEN");
        calls += 'L';
        return scenario == 32 ? -1 : 0;
    }
};
#include "dns_constructor.inc"
#ifdef CM17_TEST_DENIAL
#include "dns_commands.inc"
#endif
}  // namespace android::net
