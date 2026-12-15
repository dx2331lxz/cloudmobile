// Private offline Android 17 test. No map FDs and no forwarding.
#include "DnsHelperPublic.h"
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <unistd.h>
int ADnsHelper_init() {
    char name[128] = {};
    const char* mode = getenv("ANDROID_DNS_MODE");
    if (getuid() != 0 || getppid() != 1 || !mode || strcmp(mode, "local") ||
        prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) != 1 || access("/.dockerenv", F_OK) ||
        readlink("/proc/self/exe", name, sizeof(name) - 1) <= 0 ||
        strcmp(name, "/system/bin/cm17-offline-dns"))
        return -EACCES;
    FILE* f = fopen("/proc/self/net/dev", "re");
    if (!f)
        return -EACCES;
    char line[512];
    bool onlyLo = fgets(line, sizeof(line), f) && fgets(line, sizeof(line), f) &&
                  fgets(line, sizeof(line), f) && !strncmp(line + strspn(line, " \t"), "lo:", 3) &&
                  !fgets(line, sizeof(line), f) && feof(f) && !ferror(f);
    fclose(f);
    return onlyLo ? 0 : -EACCES;
}
int ADnsHelper_isUidNetworkingBlocked(uid_t, bool) { return 1; }
