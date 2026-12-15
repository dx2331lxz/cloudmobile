extern "C" const struct backend backend_cm17_linear __attribute__((visibility("hidden")));
static struct driver *init_try_nodes()
{
    const char *vulkan = drv_get_os_option("ro.hardware.vulkan");
    if (vulkan && !strcmp(vulkan, "pastel") && access("/dev/dri", F_OK) < 0 && errno == ENOENT) {
        int fd = memfd_create_wrapper("cm17-driver", MFD_CLOEXEC);
        if (fd < 0)
            return nullptr;
        struct driver *linear = drv_create(fd, &backend_cm17_linear);
        if (!linear)
            close(fd);
        return linear;
    }
