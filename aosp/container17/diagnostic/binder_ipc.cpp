// Disposable Linux x86_64 Binder test. Run each participant via a separate exec.
#include "service_policy.h"

#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <linux/android/binder.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/random.h>
#include <unistd.h>

namespace {
constexpr size_t kMapSize = 1024 * 1024;
constexpr uint32_t kQuery = 0x434d3137;
struct Message {
    uint64_t challenge;
    uint32_t uid, pid, allowed, context;
};

void require(bool ok, const char* what) {
    if (!ok) {
        fprintf(stderr, "Invalid %s\n", what);
        exit(2);
    }
}

void checked(int rc, const char* what) {
    if (rc < 0) {
        perror(what);
        exit(2);
    }
}

void transfer(int fd, binder_write_read& io) {
    int rc;
    do {
        rc = ioctl(fd, BINDER_WRITE_READ, &io);
    } while (rc < 0 && errno == EINTR);
    checked(rc, "BINDER_WRITE_READ");
    require(io.write_consumed == io.write_size, "write length");
}

// Binder command arguments immediately follow the 32-bit opcode, without padding.
template <typename T>
void sendCommand(int fd, uint32_t command, const T& arg) {
    unsigned char packet[sizeof(command) + sizeof(arg)];
    const size_t n = _IOC_SIZE(command);
    require(n == 0 || n == sizeof(arg), "command size");
    memcpy(packet, &command, sizeof(command));
    memcpy(packet + sizeof(command), &arg, n);
    binder_write_read io{};
    io.write_buffer = reinterpret_cast<uintptr_t>(packet);
    io.write_size = sizeof(command) + n;
    transfer(fd, io);
}

void transmit(int fd, uint32_t command, Message& message) {
    binder_transaction_data tr{};
    tr.target.handle = 0;
    tr.code = kQuery;
    tr.data_size = sizeof(message);
    tr.data.ptr.buffer = reinterpret_cast<uintptr_t>(&message);
    sendCommand(fd, command, tr);
}

int run(int fd, uintptr_t base, bool server, bool context) {
    Message request{};
    if (!server) {
        require(getrandom(&request.challenge, sizeof(request.challenge), 0) ==
                sizeof(request.challenge), "random challenge");
        transmit(fd, BC_TRANSACTION, request);
    }
    for (;;) {
        unsigned char buffer[1024];
        binder_write_read io{};
        io.read_buffer = reinterpret_cast<uintptr_t>(buffer);
        io.read_size = sizeof(buffer);
        transfer(fd, io);
        require(io.read_consumed > 0 && io.read_consumed <= sizeof(buffer), "read length");
        for (size_t pos = 0; pos < io.read_consumed;) {
            uint32_t op;
            require(io.read_consumed - pos >= sizeof(op), "opcode");
            memcpy(&op, buffer + pos, sizeof(op));
            pos += sizeof(op);
            size_t len = _IOC_SIZE(op);
            require(len <= io.read_consumed - pos, "payload length");
            const auto* payload = buffer + pos;
            pos += len;
            if (op == BR_NOOP || op == BR_OK || op == BR_TRANSACTION_COMPLETE) continue;
            if (op == BR_DEAD_REPLY || op == BR_FAILED_REPLY) {
                printf("uid=%u %s", getuid(), op == BR_DEAD_REPLY ? "BR_DEAD_REPLY" : "BR_FAILED_REPLY");
                binder_extended_error ext{};
                if (ioctl(fd, BINDER_GET_EXTENDED_ERROR, &ext) == 0)
                    printf(" param=%d", ext.param);
                puts("");
                return op == BR_DEAD_REPLY ? 3 : 4;
            }
            if (server ? (op != BR_TRANSACTION && op != BR_TRANSACTION_SEC_CTX) : op != BR_REPLY) {
                fprintf(stderr, "Unexpected reply opcode %#x\n", op);
                return 2;
            }
            binder_transaction_data_secctx record{};
            memcpy(&record, payload, len);
            const auto& tr = record.transaction_data;
            const auto addr = tr.data.ptr.buffer;
            require(!(tr.flags & TF_STATUS_CODE) && tr.offsets_size == 0 &&
                    tr.data_size == sizeof(Message) && addr >= base &&
                    addr - base <= kMapSize - sizeof(Message), "transaction body");
            Message message;
            memcpy(&message, reinterpret_cast<const void*>(addr), sizeof(message));
            sendCommand(fd, BC_FREE_BUFFER, addr);
            if (server) {
                require(tr.code == kQuery && tr.sender_pid > 0 && tr.sender_pid != getpid(),
                        "request identity");
                require((op == BR_TRANSACTION_SEC_CTX) == context &&
                        (record.secctx != 0) == context, "context delivery");
                message.uid = tr.sender_euid;
                message.pid = tr.sender_pid;
                message.allowed = cm17::CanFind(tr.sender_euid);
                message.context = context;
                printf("received uid=%u pid=%u context=%u allowed=%u\n",
                       message.uid, message.pid, message.context, message.allowed);
                transmit(fd, BC_REPLY, message);
            } else {
                require(message.challenge == request.challenge && message.uid == geteuid() &&
                        message.pid == static_cast<uint32_t>(getpid()) &&
                        message.context == context && message.allowed == (geteuid() == 0),
                        "reply identity, challenge or decision");
                printf("BR_REPLY uid=%u pid=%u context=%u allowed=%u\n",
                       message.uid, message.pid, message.context, message.allowed);
                return 0;
            }
        }
    }
}
}  // namespace

int main(int argc, char** argv) {
    static_assert(sizeof(uintptr_t) == 8 && BINDER_CURRENT_PROTOCOL_VERSION == 8);
    setbuf(stdout, nullptr);
    require(argc == 3 && access("/dev/kvm", F_OK) < 0 && errno == ENOENT, "environment");
    const bool server = !strcmp(argv[1], "server");
    const bool context = !strcmp(argv[2], "context");
    const bool legacy = !strcmp(argv[2], "legacy");
    require(context || legacy || !strcmp(argv[2], "plain"), "mode");
    require(server ? getuid() == 1000 : !strcmp(argv[1], "client") &&
            (getuid() == 0 || getuid() == 2000), "role");
    alarm(server ? 30 : 4);
    int fd = open("/dev/binder", O_RDWR | O_CLOEXEC);
    checked(fd, "open binder");
    binder_version version{};
    checked(ioctl(fd, BINDER_VERSION, &version), "BINDER_VERSION");
    require(version.protocol_version == BINDER_CURRENT_PROTOCOL_VERSION, "protocol");
    auto* mapping = mmap(nullptr, kMapSize, PROT_READ, MAP_PRIVATE, fd, 0);
    if (mapping == MAP_FAILED) checked(-1, "mmap");
    if (server) {
        int unused = 0;
        flat_binder_object manager{};
        if (context) manager.flags = FLAT_BINDER_FLAG_TXN_SECURITY_CTX;
        checked(legacy ? ioctl(fd, BINDER_SET_CONTEXT_MGR, &unused)
                       : ioctl(fd, BINDER_SET_CONTEXT_MGR_EXT, &manager), "register");
        sendCommand(fd, BC_ENTER_LOOPER, unused);
        printf("ready mode=%s uid=%u pid=%d protocol=%d\n",
               argv[2], getuid(), getpid(), version.protocol_version);
    }
    return run(fd, reinterpret_cast<uintptr_t>(mapping), server, context);
}
