// Linux helper for a fresh Docker cgroup v2 namespace. Compare the scope
// identity supplied by the host before creating the system child cgroup.
#define _GNU_SOURCE
#include <inttypes.h>
#include <linux/magic.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/vfs.h>
#include <unistd.h>

#define ROOT "/sys/fs/cgroup"
#define STAGE "/dev/cm17-scope"

static int at_root(const char* path) {
    char text[32];
    FILE* f = fopen(path, "r");
    if (!f)
        return 0;
    int ok = fgets(text, sizeof(text), f) && !strcmp(text, "0::/\n") && fgetc(f) == EOF;
    fclose(f);
    return ok;
}

static int same_scope(const char* path, const char* expected) {
    struct stat st;
    struct statfs fs;
    char identity[64];
    if (statfs(path, &fs) || fs.f_type != CGROUP2_SUPER_MAGIC || stat(path, &st))
        return 0;
    snprintf(identity, sizeof(identity), "%ju:%ju", (uintmax_t)st.st_dev, (uintmax_t)st.st_ino);
    return !strcmp(identity, expected) && at_root("/proc/1/cgroup") && at_root("/proc/self/cgroup");
}

int main(int argc, char** argv) {
    if (argc != 2 || getuid() != 0 || getpid() == 1 || !same_scope(ROOT, argv[1])) {
        fprintf(stderr, "Expected the verified private Docker scope\n");
        return 2;
    }
    // Keep Docker's original root read-only. Only publish the empty system child.
    if (mkdir(STAGE, 0700) ||
        mount("none", STAGE, "cgroup2", MS_NODEV | MS_NOSUID | MS_NOEXEC, NULL)) {
        perror("mount private cgroup2");
        return 3;
    }
    if (!same_scope(STAGE, argv[1])) {
        fprintf(stderr, "Cgroup mount identity changed\n");
        return 4;
    }
    if (mkdir(STAGE "/system", 0755) ||
        mount(STAGE "/system", ROOT "/system", NULL, MS_BIND, NULL) || umount(STAGE) ||
        rmdir(STAGE)) {
        perror("prepare system cgroup");
        return 5;
    }
    printf("Verified container scope %s and created /system\n", argv[1]);
    return 0;
}
