// Static Linux client for the two read-only queries in r2 ZygoteProcess.java.
#include <arpa/inet.h>
#include <errno.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

static int matches(int fd, const char* expected) {
    uint32_t size;
    char bytes[32];
    if (recv(fd, &size, sizeof(size), MSG_WAITALL) != sizeof(size))
        return 0;
    size = ntohl(size);
    return size > 0 && size <= sizeof(bytes) && size == strlen(expected) &&
           recv(fd, bytes, size, MSG_WAITALL) == (ssize_t)size && !memcmp(bytes, expected, size);
}

static int example(const char* bytes, size_t size) {
    int pair[2];
    if (socketpair(AF_UNIX, SOCK_STREAM, 0, pair))
        return -1;
    ssize_t n = write(pair[0], bytes, size);
    close(pair[0]);
    int ok = matches(pair[1], "x86");
    close(pair[1]);
    return n == (ssize_t)size ? ok : -1;
}

// init binds the socket before exec. LocalServerSocket.listen happens only after
// initNativeState. Never send a request during this interval or to a replacement.
static int wait_for_listener(const struct sockaddr_un* addr, const char* pid) {
    char path[32];
    snprintf(path, sizeof(path), "/proc/%s", pid);
    for (int i = 0; i < 500; i++) {
        if (access(path, F_OK))
            return -1;
        int fd = socket(AF_UNIX, SOCK_STREAM, 0);
        if (fd < 0 || !connect(fd, (const struct sockaddr*)addr, sizeof(*addr)))
            return fd;
        int error = errno;
        close(fd);
        if (error != ECONNREFUSED) {
            errno = error;
            return -1;
        }
        poll(NULL, 0, 20);
    }
    errno = ETIMEDOUT;
    return -1;
}

int main(int argc, char** argv) {
    alarm(12);
    if (argc == 2 && !strcmp(argv[1], "--self-test")) {
        const char frame[] = "\0\0\0\3x86";
        return example(frame, 7) != 1 || example(frame, 6) || example(frame, 3) ||
               example("\0\0\0\3x85", 7) || example("\xff\xff\xff\xff", 4) ||
               example("\3\0\0\0x86", 7) || example("\0\0\0\0", 4);
    }
    if (getuid() != 1000 || getgid() != 1000 || argc != 3 || !argv[2][0] || argv[2][0] == '0' ||
        strlen(argv[2]) > 10 || strspn(argv[2], "0123456789") != strlen(argv[2]))
        return 2;
    const char* abi;
    if (!strcmp(argv[1], "zygote"))
        abi = "x86_64";
    else if (!strcmp(argv[1], "zygote_secondary"))
        abi = "x86";
    else
        return 2;
    struct sockaddr_un addr = {.sun_family = AF_UNIX};
    snprintf(addr.sun_path, sizeof(addr.sun_path), "/dev/socket/%s", argv[1]);
    int fd = wait_for_listener(&addr, argv[2]);
    if (fd < 0) {
        perror("connect to Zygote");
        return 3;
    }
    const char* queries[] = {"1\n--query-abi-list\n", "1\n--get-pid\n"};
    const char* expected[] = {abi, argv[2]};
    for (int i = 0; i < 2; i++) {
        size_t length = strlen(queries[i]);
        if (send(fd, queries[i], length, MSG_NOSIGNAL) != (ssize_t)length ||
            !matches(fd, expected[i])) {
            fprintf(stderr, "%s query %d failed or mismatched\n", argv[1], i);
            return 4;
        }
    }
    close(fd);
    printf("%s abi=%s pid=%s\n", argv[1], abi, argv[2]);
    return 0;
}
