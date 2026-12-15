#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/types.h>
#include <unistd.h>

// Linux 5.15's binder.h uses uid_t from sys/types.h.
#include <linux/android/binderfs.h>

int main(int argc, char** argv) {
    struct binderfs_device devices[] = {
        {.name = "binder"}, {.name = "hwbinder"}, {.name = "vndbinder"}};
    if (argc == 2 && !strcmp(argv[1], "create")) {
        int ctl = open("binder-control", O_RDWR | O_CLOEXEC);
        if (ctl < 0) {
            perror("binder-control");
            return 1;
        }
        for (int i = 0; i < 3; ++i) {
            if (ioctl(ctl, BINDER_CTL_ADD, &devices[i])) {
                perror("allocate");
                return 1;
            }
        }
        return 0;
    }
    if (chdir("/dev") || access("kvm", F_OK) == 0 || errno != ENOENT)
        return 3;
    int extended = argc == 2 && !strcmp(argv[1], "extended");
    if (extended && getuid() != 1000)
        return 7;
    for (int i = 0; i < 3; ++i) {
        int fd = open(devices[i].name, O_RDWR | O_CLOEXEC);
        if (fd < 0) {
            perror(devices[i].name);
            return 2;
        }
        struct binder_version version = {0};
        if (ioctl(fd, BINDER_VERSION, &version) ||
            version.protocol_version != BINDER_CURRENT_PROTOCOL_VERSION)
            return 4;
        int unused = 0;
        struct flat_binder_object manager = {.flags = FLAT_BINDER_FLAG_TXN_SECURITY_CTX};
        int result = extended ? ioctl(fd, BINDER_SET_CONTEXT_MGR_EXT, &manager)
                              : ioctl(fd, BINDER_SET_CONTEXT_MGR, &unused);
        if (result) {
            int busy = errno == EBUSY;
            perror(extended ? "BINDER_SET_CONTEXT_MGR_EXT" : "BINDER_SET_CONTEXT_MGR");
            return busy ? 5 : 6;
        }
        printf("%s protocol=%d, context manager registered\n", devices[i].name,
               version.protocol_version);
        // Keep all three file descriptors open until the process exits.
    }
    puts("ready");
    fflush(stdout);
    if (argc == 2 && !strcmp(argv[1], "hold"))
        sleep(90);
    return 0;
}
