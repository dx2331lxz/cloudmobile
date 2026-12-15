// Linux x86_64 probe for a fresh offline fixture. Only LMK_GETKILLCNT is sent.
#define _GNU_SOURCE
#include <stdbool.h>
#include <stdint.h>
#include <lmkd.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

_Static_assert(LMK_GETKILLCNT == 4 && sizeof(int) == 4, "Unexpected r2 control protocol");

static int decode(const int reply[2], ssize_t len, int flags) {
    if (len != 8 || (flags & (MSG_TRUNC | MSG_CTRUNC)) || ntohl(reply[0]) != LMK_GETKILLCNT)
        return -1;
    uint32_t count = ntohl(reply[1]);
    return count <= INT32_MAX ? (int)count : -1;
}

static int self_test(const int* request, size_t length) {
    const unsigned char wire[] = {0, 0, 0, 4, 0, 0, 3, 233, 0, 0, 3, 233};
    if (length != sizeof(wire) || memcmp(request, wire, sizeof(wire)))
        return 1;
    LMKD_CTRL_PACKET reply = {0};
    size_t n = lmkd_pack_set_getkillcnt_repl(reply, 0);
    if (decode(reply, n, 0) != 0 || decode(reply, n - 1, 0) >= 0 || decode(reply, n + 1, 0) >= 0 ||
        decode(reply, n, MSG_TRUNC) >= 0 || decode(reply, n, MSG_CTRUNC) >= 0)
        return 1;
    lmkd_pack_set_getkillcnt_repl(reply, 42);
    if (decode(reply, n, 0) != 42)
        return 1;
    reply[0] = htonl(LMK_UPDATE_PROPS);
    if (decode(reply, n, 0) >= 0)
        return 1;
    lmkd_pack_set_getkillcnt_repl(reply, -1);
    return decode(reply, n, 0) >= 0;
}

int main(int argc, char** argv) {
    // r2 get_killcnt returns the total for min > OOM_SCORE_ADJ_MAX.
    struct lmk_getkillcnt range = {.min_oomadj = 1001, .max_oomadj = 1001};
    LMKD_CTRL_PACKET request = {0};
    size_t n = lmkd_pack_set_getkillcnt(request, &range);
    if (self_test(request, n))
        return 1;
    if (argc == 2 && !strcmp(argv[1], "--self-test"))
        return 0;
    if (argc != 1 || getuid() != 1000 || getgid() != 1000)
        return 2;

    alarm(2);
    const struct sockaddr_un addr = {.sun_family = AF_UNIX, .sun_path = "/dev/socket/lmkd"};
    int fd = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
    int enable = 1;
    if (fd < 0 || setsockopt(fd, SOL_SOCKET, SO_PASSCRED, &enable, sizeof(enable)) ||
        connect(fd, (const struct sockaddr*)&addr, sizeof(addr)) ||
        send(fd, request, n, MSG_NOSIGNAL) != (ssize_t)n) {
        perror("LMK_GETKILLCNT");
        return 3;
    }
    int reply[2] = {0};
    struct iovec iov = {.iov_base = reply, .iov_len = sizeof(reply)};
    union {
        struct cmsghdr align;
        unsigned char bytes[CMSG_SPACE(sizeof(struct ucred))];
    } control = {0};
    struct msghdr msg = {.msg_iov = &iov, .msg_iovlen = 1,
                         .msg_control = control.bytes, .msg_controllen = sizeof(control.bytes)};
    ssize_t received = recvmsg(fd, &msg, 0);
    close(fd);
    int count = decode(reply, received, msg.msg_flags);
    // init creates the listening socket. Verify the responder of this packet.
    struct cmsghdr* header = CMSG_FIRSTHDR(&msg);
    if (count < 0 || !header || header->cmsg_level != SOL_SOCKET ||
        header->cmsg_type != SCM_CREDENTIALS || header->cmsg_len != CMSG_LEN(sizeof(struct ucred)))
        return 4;
    struct ucred sender;
    memcpy(&sender, CMSG_DATA(header), sizeof(sender));
    if (sender.pid <= 1 || sender.uid != 1069 || sender.gid != 1069)
        return 5;
    printf("LMK_GETKILLCNT pid=%d uid=%u count=%d\n", sender.pid, sender.uid, count);
    return 0;
}
