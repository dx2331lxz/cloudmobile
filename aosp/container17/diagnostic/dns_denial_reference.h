// Host-only double for the Android process identity and the SocketClient write boundary.
#pragma once

#include <arpa/inet.h>
#include <cassert>
#include <netdb.h>
#include <string>
#include <string_view>
#include <unistd.h>
#include <vector>

// Only this host translation unit supplies the four OS calls. Include the real
// StandaloneDenial below so that its argument collection also runs in the test.
namespace cm17 {
struct TestIdentity {
    const char* marker = "deny-v1";
    std::string_view executable = "/system/bin/cm17-offline-dns";
    uid_t uid = 0;
    pid_t parent = 1;
};
inline TestIdentity identity;
inline const char* getenv(std::string_view name) {
    return name == "CM17_DNS_PROXY" ? identity.marker : nullptr;
}
inline ssize_t readlink(std::string_view path, char* dest, size_t capacity) {
    if (path != "/proc/self/exe" || identity.executable.empty())
        return -1;
    return identity.executable.copy(dest, capacity);
}
inline uid_t getuid() { return identity.uid; }
inline pid_t getppid() { return identity.parent; }
} // namespace cm17

#include "dns_denial.h"

namespace android::net {
inline void selectIdentity(std::string_view name) {
    auto& id = cm17::identity;
    if (name == "missing-marker")
        id.marker = nullptr;
    else if (name == "wrong-marker")
        id.marker = "deny-v2";
    else if (name == "wrong-exe")
        id.executable = "/system/bin/netd";
    else if (name == "unreadable-exe")
        id.executable = "";
    else if (name == "wrong-uid")
        id.uid = 1000;
    else if (name == "wrong-parent")
        id.parent = 2;
    else
        assert(name == "standalone");
}

// Symbolic codes only. The platform implementation supplies their actual wire values.
enum ResponseCode { DnsProxyOperationFailed = 1, DnsProxyQueryResult = 2 };

struct SocketClient {
    int failAt = 0;
    std::vector<int> codes;
    std::vector<std::string> writes;
    int sendCode(int code) {
        codes.push_back(code);
        return failAt == 1 ? -1 : 0;
    }
    int sendData(const void* data, size_t size) {
        writes.emplace_back(static_cast<const char*>(data), size);
        return failAt == 2 ? -1 : 0;
    }
    int sendBinaryMsg(int code, const void* data, size_t size) {
        if (sendCode(code))
            return -1;
        if (!size) {
            assert(!data);
            return 0;
        }
        return sendData(data, size);
    }
};

// The five functions contain the staged prefix through the first guard. A fallthrough
// sentinel stands in for logArguments, argument parsing, localhost and worker creation.
using Command = int (*)(SocketClient*);
inline int GetAddrInfoCmd(SocketClient*);
inline int GetHostByNameCmd(SocketClient*);
inline int GetHostByAddrCmd(SocketClient*);
inline int ResNSendCommand(SocketClient*);
inline int GetDnsNetIdCommand(SocketClient*);

inline void checkDenials(bool denied) {
    for (Command command : {GetAddrInfoCmd, GetHostByNameCmd, GetHostByAddrCmd, ResNSendCommand,
                            GetDnsNetIdCommand}) {
        for (int failAt : {0, 1, 2, 0}) {
            SocketClient client;
            client.failAt = failAt;
            const int result = command(&client);
            if (!denied) {
                assert(result == 77 && client.codes.empty() && client.writes.empty());
                continue;
            }
            const bool raw = command == ResNSendCommand;
            const bool netId = command == GetDnsNetIdCommand;
            const bool word = raw || netId || command == GetAddrInfoCmd;
            const bool codeFailed = !raw && failAt == 1;
            assert(result == (codeFailed || (word && failAt == 2) ? -1 : 0));
            if (raw) {
                assert(client.codes.empty());
            } else {
                assert(client.codes.size() == 1);
                assert(client.codes.front() ==
                       (netId ? DnsProxyQueryResult : DnsProxyOperationFailed));
            }
            if (!word || codeFailed) {
                assert(client.writes.empty());
            } else {
                const uint32_t value = raw     ? htonl(-ECONNREFUSED)
                                       : netId ? htonl(-EACCES)
                                               : EAI_FAIL;
                assert(client.writes.size() == 1);
                assert(client.writes.front() ==
                       std::string(reinterpret_cast<const char*>(&value), 4));
            }
        }
    }
}
} // namespace android::net
