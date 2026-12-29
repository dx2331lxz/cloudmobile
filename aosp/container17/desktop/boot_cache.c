// Proactive reclaim for this blank desktop's delegated cgroup during boot only.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <unistd.h>

#define GROUP "/sys/fs/cgroup"
#define STATE "/dev/cm17"
#define STAGE STATE "/cache.mount"

static int same_scope(const char* path, const char* scope) {
    struct stat st;
    char id[64];
    if (stat(path, &st) || !S_ISDIR(st.st_mode))
        return 0;
    snprintf(id, sizeof(id), "%ju:%ju", (uintmax_t)st.st_dev, (uintmax_t)st.st_ino);
    return !strcmp(id, scope);
}

static int counter(const char* path, unsigned long* bytes) {
    char buf[32];
    int fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0)
        return -1;
    ssize_t n = read(fd, buf, sizeof(buf));
    if (close(fd) || n < 2 || n == sizeof(buf) || buf[n - 1] != '\n')
        return -1;
    buf[n - 1] = 0;
    if (strspn(buf, "0123456789") != (size_t)n - 1)
        return -1;
    errno = 0;
    *bytes = strtoul(buf, NULL, 10);
    return errno ? -1 : 0;
}

// As in cm17-scope, the namespace root must match the host-verified device and
// inode. Keep the extra view private to this process. Retain just one fd.
static int open_reclaim(const char* scope) {
    unsigned long limit;
    if (!same_scope(GROUP, scope) || counter(GROUP "/memory.max", &limit) ||
        limit != 1008UL * 1024 * 1024 || unshare(CLONE_NEWNS) ||
        mount(NULL, "/", NULL, MS_PRIVATE | MS_REC, NULL) || mkdir(STAGE, 0700))
        return -1;
    if (mount("none", STAGE, "cgroup2", MS_NODEV | MS_NOSUID | MS_NOEXEC, NULL)) {
        rmdir(STAGE);
        return -1;
    }
    int fd = -1;
    if (same_scope(STAGE, scope))
        fd = open(STAGE "/memory.reclaim", O_WRONLY | O_CLOEXEC | O_NOFOLLOW);
    if (umount2(STAGE, MNT_DETACH) || rmdir(STAGE)) {
        if (fd >= 0)
            close(fd);
        return -1;
    }
    return fd;
}

static int monitor(int fd, pid_t parent) {
    int flag = open(STATE "/cache.running", O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (flag < 0 || close(flag))
        return 1;
    // Leave 144 MiB for bursts. Bound both the total work and the lifetime.
    const char request[] = "48M swappiness=0";
    unsigned attempts = 0;
    for (unsigned tick = 0; tick < 3000 && getppid() == parent; ++tick) {
        if (!access(STATE "/cache.stop", F_OK)) {
            printf("cm17-desktop reclaim stopped attempts=%u\n", attempts);
            return 0;
        }
        unsigned long used;
        if (errno != ENOENT || counter(GROUP "/memory.current", &used))
            return 1;
        if (used >= 864UL * 1024 * 1024 && attempts < 24) {
            ssize_t n = pwrite(fd, request, sizeof(request) - 1, 0);
            int partial = n < 0 && errno == EAGAIN;
            if (!partial && n != sizeof(request) - 1) {
                perror("memory.reclaim");
                return 1;
            }
            unsigned long after;
            if (counter(GROUP "/memory.current", &after))
                return 1;
            printf("cm17-desktop reclaim %u %lu %lu partial=%d\n", ++attempts, used, after,
                   partial);
        }
        if (usleep(100000))
            return 1;
    }
    return 1;
}

int main(int argc, char** argv) {
    pid_t parent = getppid();
    if (argc != 2 || getuid() != 0 || parent <= 1 || access("/.dockerenv", F_OK))
        return 2;
    setbuf(stdout, NULL);
    int fd = open_reclaim(argv[1]);
    if (fd < 0) {
        fputs("Cannot open private desktop memory.reclaim\n", stderr);
        return 1;
    }
    int failed = monitor(fd, parent);
    return close(fd) || failed;
}
