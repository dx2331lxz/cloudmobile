// Release unused file cache after startup scans of this instance's private volumes.
// Never visit /data, the shared root image or a symlink target.
#define _XOPEN_SOURCE 700
#include <fcntl.h>
#include <ftw.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>

static unsigned files;

static int advise(const char* path, const struct stat* st, int type, struct FTW* walk) {
    (void)walk;
    if (type == FTW_D || type == FTW_SL)
        return 0;
    if (type != FTW_F || !S_ISREG(st->st_mode))
        return 1;
    if (st->st_size < 65536)
        return 0;
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK);
    if (fd < 0)
        return 1;
    struct stat current;
    int failed = fstat(fd, &current) || current.st_dev != st->st_dev ||
                 current.st_ino != st->st_ino || !S_ISREG(current.st_mode) ||
                 posix_fadvise(fd, 0, 0, POSIX_FADV_DONTNEED);
    if (close(fd) || failed)
        return 1;
    ++files;
    return 0;
}

int main(void) {
    if (getuid() != 0 || access("/.dockerenv", F_OK) != 0)
        return 2;
    const char* const roots[] = {"/apex", "/system/framework"};
    for (size_t i = 0; i < sizeof(roots) / sizeof(roots[0]); ++i) {
        files = 0;
        if (nftw(roots[i], advise, 16, FTW_PHYS | FTW_MOUNT) || files == 0)
            return 1;
        printf("cm17-desktop cache advice %s files=%u\n", roots[i], files);
    }
    return 0;
}
