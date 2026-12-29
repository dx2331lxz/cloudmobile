// Only the two offline Zygote trees inherit this policy. Keep the service PID,
// arguments, environment, sockets and credentials across exec.
#include <stdio.h>
#include <string.h>
#include <sys/prctl.h>
#include <unistd.h>

int main(int argc, char** argv) {
    if (argc != 7 || strcmp(argv[2], "-Xzygote") || strcmp(argv[3], "/system/bin") ||
        strcmp(argv[4], "--zygote"))
        return 2;
    int primary = !strcmp(argv[1], "/system/bin/app_process64") &&
                  !strcmp(argv[5], "--start-system-server") &&
                  !strcmp(argv[6], "--socket-name=zygote");
    int secondary = !strcmp(argv[1], "/system/bin/app_process32") &&
                    !strcmp(argv[5], "--socket-name=zygote_secondary") &&
                    !strcmp(argv[6], "--enable-lazy-preload");
    if (!primary && !secondary)
        return 2;
    if (prctl(PR_SET_THP_DISABLE, 1UL, 0UL, 0UL, 0UL) != 0 ||
        prctl(PR_GET_THP_DISABLE, 0UL, 0UL, 0UL, 0UL) != 1) {
        fputs("Cannot disable transparent huge pages for Zygote\n", stderr);
        return 3;
    }
    execv(argv[1], argv + 1);
    perror("execv app_process");
    return 4;
}
