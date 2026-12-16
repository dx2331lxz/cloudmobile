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

#if defined(CM17_NAS_APP_GROUPS) && !defined(CM17_NAS_PRIVATE_PSI)
#error "Private app groups require the NAS PSI fixture"
#endif

static int at_root(const char* path) {
    char text[32];
    FILE* f = fopen(path, "r");
    if (!f)
        return 0;
    int ok = fgets(text, sizeof(text), f) && !strcmp(text, "0::/\n") && fgetc(f) == EOF;
    fclose(f);
    return ok;
}

static int same_object(const char* path, const char* expected) {
    struct stat st;
    struct statfs fs;
    char identity[64];
    if (statfs(path, &fs) || fs.f_type != CGROUP2_SUPER_MAGIC || stat(path, &st))
        return 0;
    snprintf(identity, sizeof(identity), "%ju:%ju", (uintmax_t)st.st_dev, (uintmax_t)st.st_ino);
    return !strcmp(identity, expected);
}

static int same_scope(const char* path, const char* expected) {
    return same_object(path, expected) && at_root("/proc/1/cgroup") && at_root("/proc/self/cgroup");
}

#ifdef CM17_NAS_PRIVATE_PSI
#define PRESSURE "/proc/pressure/memory"

// Run only after the host verifies the new Docker scope and private mount namespace.
// Never open the global PSI file for writing. lmkd starts after a second host check.
static int bind_pressure(void) {
    struct statfs fs;
    struct stat st, source, target;
    // nsdelegate reserves the namespace root. Monitor only the fresh Android system subtree.
    const char* pressure = ROOT "/system/memory.pressure";
    if (access("/.dockerenv", F_OK) || statfs(PRESSURE, &fs) || fs.f_type != PROC_SUPER_MAGIC ||
        lstat(PRESSURE, &st) || !S_ISREG(st.st_mode) ||
        statfs(pressure, &fs) || fs.f_type != CGROUP2_SUPER_MAGIC ||
        lstat(pressure, &source) || !S_ISREG(source.st_mode) ||
        stat(ROOT "/memory.pressure", &st) || source.st_dev != st.st_dev || source.st_ino == st.st_ino) {
        fprintf(stderr, "Unexpected memory pressure source or target\n");
        return 0;
    }
    if (mount(pressure, PRESSURE, NULL, MS_BIND, NULL)) {
        perror("bind private memory.pressure");
        return 0;
    }
    return !stat(PRESSURE, &target) && source.st_dev == target.st_dev && source.st_ino == target.st_ino;
}
#endif

int main(int argc, char** argv) {
    if (argc != 2 || getuid() != 0 || getpid() == 1 || !same_scope(ROOT, argv[1])) {
        fprintf(stderr, "Expected the verified private Docker scope\n");
        return 2;
    }
    // Keep Docker's original root read-only.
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
        mount(STAGE "/system", ROOT "/system", NULL, MS_BIND, NULL)) {
        perror("prepare system cgroup");
        return 5;
    }
#ifdef CM17_NAS_APP_GROUPS
    if (access("/.dockerenv", F_OK) || !same_scope(STAGE, argv[1]) ||
        mkdir(STAGE "/apps", 0755) ||
        mount(STAGE "/apps", ROOT "/apps", NULL, MS_BIND, NULL)) {
        perror("prepare private app cgroup");
        return 5;
    }
#endif
    if (umount(STAGE) || rmdir(STAGE)) {
        perror("remove temporary cgroup mount");
        return 5;
    }
#ifdef CM17_NAS_PRIVATE_PSI
    if (!bind_pressure())
        return 6;
#endif
    printf("Verified container scope %s and created /system\n", argv[1]);
    return 0;
}
