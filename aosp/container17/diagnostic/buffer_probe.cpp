// Two processes, one native buffer. Fork before either process has touched Binder.
#include <android/hardware_buffer.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#include <cstdio>
#include <cerrno>
#include <cstring>

namespace {
constexpr uint32_t kWidth = 37, kHeight = 19;
constexpr uint64_t kRead = AHARDWAREBUFFER_USAGE_CPU_READ_OFTEN;
constexpr uint64_t kWrite = AHARDWAREBUFFER_USAGE_CPU_WRITE_OFTEN;
constexpr uint32_t kFormat = AHARDWAREBUFFER_FORMAT_R8G8B8A8_UNORM;

bool hasMapper() {
    constexpr char kPath[] = "/vendor/lib64/mapper.minigbm.so";
    struct stat st{};
    if (stat(kPath, &st)) return false;
    FILE* file = fopen("/proc/self/maps", "re");
    if (!file) return false;
    char row[1024], path[512];
    unsigned long long inode;
    bool found = false;
    while (fgets(row, sizeof(row), file)) {
        if (sscanf(row, "%*s %*s %*s %*s %llu %511s", &inode, path) == 2 &&
            !strcmp(path, kPath) && inode == st.st_ino) found = true;
    }
    fclose(file);
    if (found) printf("mapper pid=%d inode=%llu\n", getpid(), static_cast<unsigned long long>(st.st_ino));
    return found;
}

bool pattern(AHardwareBuffer* buffer, bool write, unsigned phase, uint64_t* id) {
    AHardwareBuffer_Desc info{};
    AHardwareBuffer_describe(buffer, &info);
    if (info.width != kWidth || info.height != kHeight || info.stride < kWidth ||
        info.layers != 1 || info.format != kFormat || AHardwareBuffer_getId(buffer, id) || !*id)
        return false;
    void* pixels = nullptr;
    int result = AHardwareBuffer_lock(buffer, write ? kWrite : kRead, -1, nullptr, &pixels);
    if (result || !pixels) {
        fprintf(stderr, "Lock failed %d\n", result);
        return false;
    }
    bool ok = true;
    for (unsigned y = 0; y < kHeight; ++y) {
        for (unsigned x = 0; x < kWidth; ++x) {
            auto* pixel = static_cast<uint8_t*>(pixels) + (y * info.stride + x) * 4;
            for (unsigned channel = 0; channel < 4; ++channel) {
                const uint8_t value = (19 * x + 31 * y + 53 * channel + 107 * phase) & 255;
                if (write) pixel[channel] = value;
                else if (pixel[channel] != value) ok = false;
            }
        }
    }
    result = AHardwareBuffer_unlock(buffer, nullptr);
    printf("pid=%d id=%" PRIu64 " stride=%u %s phase=%u matched=%d unlock=%d\n",
           getpid(), *id, info.stride, write ? "write" : "read", phase, ok, result);
    return ok && !result;
}

int receive(int fd) {
    AHardwareBuffer* buf = nullptr;
    int result = AHardwareBuffer_recvHandleFromUnixSocket(fd, &buf);
    close(fd);
    if (result || !buf) return 10;
    uint64_t id = 0, second = 0;
    const bool ok = hasMapper() && pattern(buf, false, 0, &id) && pattern(buf, true, 1, &second) && id == second;
    AHardwareBuffer_release(buf);
    return ok ? 0 : 11;
}
}  // namespace

int main() {
    setvbuf(stdout, nullptr, _IONBF, 0);
    if (getuid() != 1000 || getgid() != 1003) return 2;
    int sockets[2];
    if (socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, sockets)) return 3;
    pid_t child = fork();
    if (child < 0) return 4;
    if (!child) {
        close(sockets[0]);
        _exit(receive(sockets[1]));
    }
    close(sockets[1]);
    printf("buffer parent=%d child=%d\n", getpid(), child);
    AHardwareBuffer_Desc desc{};
    desc.width = kWidth;
    desc.height = kHeight;
    desc.layers = 1;
    desc.format = kFormat;
    desc.usage = kRead | kWrite;
    AHardwareBuffer* buf = nullptr;
    uint64_t first = 0, last = 0;
    int result = AHardwareBuffer_allocate(&desc, &buf);
    printf("AHardwareBuffer_allocate=%d\n", result);
    const bool sent = !result && buf && hasMapper() && pattern(buf, true, 0, &first) &&
            !AHardwareBuffer_sendHandleToUnixSocket(buf, sockets[0]);
    close(sockets[0]);
    int status = 0;
    const bool received = waitpid(child, &status, 0) == child && WIFEXITED(status) &&
            WEXITSTATUS(status) == 0;
    const bool ok = sent && received && pattern(buf, false, 1, &last) && first == last;
    if (buf) AHardwareBuffer_release(buf);
    if (!ok) {
        fprintf(stderr, "Buffer exchange failed, child status=%d\n", status);
        return 5;
    }
    desc.layers = 0;
    if (AHardwareBuffer_isSupported(&desc)) return 6;
    AHardwareBuffer* missing = nullptr;
    if (AHardwareBuffer_recvHandleFromUnixSocket(-1, &missing) != -EBADF || missing) return 7;
    puts("Round trip verified, zero layers and invalid socket rejected");
    return 0;
}
