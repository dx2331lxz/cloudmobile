
// Private Android 17 software display fixture. One packed, shared plane only.
#include <fcntl.h>
#include <linux/memfd.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

#define CM_SEALS (F_SEAL_SHRINK | F_SEAL_GROW | F_SEAL_SEAL)
static int cm_init(struct driver *drv)
{
    const uint32_t r8 = DRM_FORMAT_R8;
    drv_add_combinations(drv, scanout_render_formats, ARRAY_SIZE(scanout_render_formats),
                         &LINEAR_METADATA, BO_USE_RENDER_MASK | BO_USE_SCANOUT);
    drv_add_combinations(drv, &r8, 1, &LINEAR_METADATA,
                         BO_USE_TEXTURE_MASK | BO_USE_GPU_DATA_BUFFER | BO_USE_SENSOR_DIRECT_DATA);
    return drv_modify_linear_combinations(drv);
}

static bool cm_layout(struct bo *bo, uint32_t *stride, uint32_t *size)
{
    uint32_t w = bo->meta.width, h = bo->meta.height, fmt = bo->meta.format;
    if (!w || !h || bo->meta.num_planes != 1 || (bo->meta.use_flags & BO_USE_PROTECTED) ||
        (bo->meta.use_flags & BO_USE_TEST_ALLOC) ||
        !drv_get_combination(bo->drv, fmt, bo->meta.use_flags))
        return false;
    bool blob = fmt == DRM_FORMAT_R8 && h == 1;
    if (h > 16384 || w > (blob ? 64U * 1024 * 1024 : 16384U))
        return false;
    uint32_t bpp = drv_bytes_per_pixel_from_format(fmt, 0);
    if (!bpp || bpp > 4)
        return false;
    uint64_t row = (uint64_t)(blob ? w : ((w + 15U) & ~15U)) * bpp;
    if (row * h > 128U * 1024 * 1024)
        return false;
    *stride = (uint32_t)row;
    *size = (uint32_t)(row * h);
    return true;
}

static int cm_create(struct bo *bo, uint32_t w, uint32_t h, uint32_t fmt, uint64_t flags)
{
    uint32_t stride, size;
    if (!cm_layout(bo, &stride, &size))
        return -EINVAL;
    int fd = memfd_create("cm17-linear", MFD_CLOEXEC | MFD_ALLOW_SEALING);
    if (fd < 0)
        return -errno;
    if (ftruncate(fd, size) || fcntl(fd, F_ADD_SEALS, CM_SEALS)) {
        int err = errno;
        close(fd);
        return -err;
    }
    bo->handle.fd = fd;
    bo->meta.strides[0] = stride;
    bo->meta.sizes[0] = bo->meta.total_size = size;
    bo->meta.format_modifier = DRM_FORMAT_MOD_LINEAR;
    return 0;
}

static int cm_import(struct bo *bo, struct drv_import_fd_data *data)
{
    uint32_t stride, size;
    struct stat st;
    if (data->fds[0] < 0 || data->tiling || data->format_modifier != DRM_FORMAT_MOD_LINEAR ||
        data->offsets[0] || !cm_layout(bo, &stride, &size) || data->strides[0] != stride)
        return -EINVAL;
    int fd = fcntl(data->fds[0], F_DUPFD_CLOEXEC, 0);
    if (fd < 0)
        return -errno;
    int seals = fcntl(fd, F_GET_SEALS);
    if (seals < 0 || (seals & CM_SEALS) != CM_SEALS || (seals & F_SEAL_WRITE) ||
        fstat(fd, &st) || !S_ISREG(st.st_mode) || st.st_size != size ||
        (fcntl(fd, F_GETFL) & O_ACCMODE) != O_RDWR) {
        close(fd);
        return -EINVAL;
    }
    // drv_bo_import fills metadata and accumulates total_size after this callback.
    bo->handle.fd = fd;
    return 0;
}

static int cm_export(struct bo *bo, size_t plane)
{
    if (plane)
        return -EINVAL;
    int fd = fcntl(bo->handle.fd, F_DUPFD_CLOEXEC, 0);
    return fd < 0 ? -errno : fd;
}

static int cm_destroy(struct bo *bo)
{
    return close(bo->handle.fd);
}

static void *cm_map(struct bo *bo, struct vma *vma, uint32_t flags)
{
    vma->length = bo->meta.total_size;
    return mmap(NULL, vma->length, drv_get_prot(flags), MAP_SHARED, bo->handle.fd, 0);
}

__attribute__((visibility("hidden"))) const struct backend backend_cm17_linear = {
    .name = "cm17-linear",
    .init = cm_init,
    .bo_create = cm_create,
    .bo_destroy = cm_destroy,
    .bo_import = cm_import,
    .bo_export = cm_export,
    .bo_map = cm_map,
    .bo_unmap = drv_bo_munmap,
    .resolve_format_and_use_flags = drv_resolve_format_and_use_flags_helper,
};
