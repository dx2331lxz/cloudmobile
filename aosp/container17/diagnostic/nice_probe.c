// Static Linux control for the UID 1000 main thread. Run only in a disposable container.
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <unistd.h>

static int check(int requested, int expected, int allowed) {
    errno = 0;
    int result = setpriority(PRIO_PROCESS, 0, requested);
    int error = errno;
    errno = 0;
    int actual = getpriority(PRIO_PROCESS, 0);
    if (errno) return 1;
    printf("request=%d ret=%d errno=%d actual=%d\n", requested, result, error, actual);
    if (actual != expected) return 1;
    return allowed ? result != 0 || error != 0 : result != -1 || error != EACCES;
}

int main(int argc, char** argv) {
    struct rlimit limit;
    if (argc != 2 || (strcmp(argv[1], "default") && strcmp(argv[1], "22") && strcmp(argv[1], "40"))) return 2;
    if (getpid() != 1 || getuid() != 1000 || geteuid() != 1000 || getgid() != 1000 ||
        prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) != 1 || getrlimit(RLIMIT_NICE, &limit)) return 2;
    int raised = !strcmp(argv[1], "22");
    rlim_t expected = !strcmp(argv[1], "40") ? 40 : (raised ? 22 : 0);
    errno = 0;
    int original = getpriority(PRIO_PROCESS, 0);
    if (errno) return 2;
    printf("uid=%d gid=%d soft=%lu hard=%lu initial=%d\n", getuid(), getgid(),
           (unsigned long)limit.rlim_cur, (unsigned long)limit.rlim_max, original);
    if (original != 0 || limit.rlim_cur != expected || limit.rlim_max != expected) return 1;
    if (expected == 40) {
        return check(-2, -2, 1) || check(-3, -3, 1) || check(-4, -4, 1) ||
               check(-20, -20, 1) || check(0, 0, 1);
    }
    int target = raised ? -2 : 0;
    return check(-2, target, raised) || check(-3, target, 0) || check(0, 0, 1);
}
