"""Stage the r2 directory preparation code for the private, non-FBE NAS tmpfs."""

import argparse
import hashlib
from pathlib import Path
import re

if __package__:
    from .user_zero import MANIFESTS
else:
    from user_zero import MANIFESTS


FILES = {
    "Utils.cpp": "defcf378300221c44cb6f7f5d67b790dc6ff648b078c60115f1977a89f37b55e",
    "vold_prepare_subdirs.cpp": "1a3a6c46cfafdc36d7a68596c016c3f6237ed10f90b9a6387174d6a3302512a3",
}


def checked(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected regular input {path.name}")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected r2 input {path.name}")
    return data.decode()


def policy(modules):
    if not modules or any(not re.fullmatch(r"com(?:\.[A-Za-z0-9_-]+)+", name) for name in modules):
        raise ValueError("Invalid APEX names")
    # Exact paths from FsCrypt.cpp and vold_prepare_subdirs.cpp. Never match
    # arbitrary package data, adopted storage, DE roots, devices or other users.
    # FsCrypt.cpp creates the two missing roots under exact temporary names
    # before rename. The other roots already exist in the user_zero layout.
    paths = {"/data/media/0", "/data/user/0", "/data/media/0.new", "/data/vendor_ce/0.new"}
    for root, subdirs in {
        "system_ce": ("backup", "backup_stage", "appsearch", "hid"),
        "vendor_ce": ("facedata", "wifi", "wifi/wpa"),
        "misc_ce": ("sdksandbox", "vold", "storaged", "rollback", "apexrollback", "apexdata",
                    "auditlogs", "checkin", "profcollectd"),
    }.items():
        paths.add(f"/data/{root}/0")
        paths.update(f"/data/{root}/0/{part}" for part in subdirs)
    paths.update(f"/data/misc_ce/0/apexdata/{name}" for name in modules)
    if "com.android.wifi" in modules:
        supplicant = "/data/misc_ce/0/apexdata/com.android.wifi/mainline_supplicant"
        paths.update((supplicant, supplicant + "/wpa"))
    names = "".join(f'        "{name}",\n' for name in sorted(paths))
    return """#include <string_view>
namespace cm17 {
inline bool CePath(std::string_view path) {
    static constexpr std::string_view paths[] = {
""" + names + """    };
    for (auto p : paths) if (p == path) return true;
    return false;
}
inline bool CeScope(bool root, bool product, bool offline, bool booted, bool unencrypted,
                    bool privateData, bool noSelinux) {
    return root && product && offline && booted && unencrypted && privateData && noSelinux;
}
}  // namespace cm17
"""


RUNTIME = r'''
#include <android-base/file.h>
#include <android-base/properties.h>
#include <linux/magic.h>
#include <selinux/selinux.h>
#include <sys/vfs.h>
#include <unistd.h>
namespace cm17 {
inline bool EmptyUserCe(const std::string& path) {
    using android::base::GetProperty;
    if (!CePath(path)) return false;
    struct statfs fs {};
    std::string types;
    return CeScope(
        getuid() == 0 && geteuid() == 0,
        GetProperty("ro.product.name", "") == "cloudmobile_x86_64" &&
            GetProperty("ro.build.type", "") == "userdebug",
        GetProperty("ro.cm17.offline_system_server", "") == "1" &&
            GetProperty("ro.cm17.offline_app_labels", "") == "1" &&
            GetProperty("ro.cm17.blank_ce", "") == "1" && access("/.dockerenv", F_OK) == 0,
        GetProperty("sys.boot_completed", "") == "1" && GetProperty("dev.bootcomplete", "") == "1",
        GetProperty("ro.crypto.type", "").empty() && GetProperty("ro.crypto.state", "").empty(),
        statfs("/data", &fs) == 0 && fs.f_type == TMPFS_MAGIC,
        is_selinux_enabled() == 0 && android::base::ReadFileToString("/proc/filesystems", &types) &&
            types.find("tmpfs") != types.npos && types.find("selinuxfs") == types.npos);
}
}  // namespace cm17
'''


def edit(text, filename):
    arg = {"Utils.cpp": "cpath", "vold_prepare_subdirs.cpp": "path.c_str()"}[filename]
    lookup = f"    if (selabel_lookup(sehandle, &tmp_secontext, {arg}, S_IFDIR) == 0) {{"
    prepare = f"    if (fs_prepare_dir({arg}, mode, uid, gid) != 0)"
    include = '#include "Utils.h"'
    if ("EmptyUserCe" in text or text.count(include) != 1 or text.count(lookup) != 1 or
            text.count(prepare) != 1 or text.index(prepare) < text.index(lookup)):
        raise ValueError("Unexpected r2 directory preparation")
    # No fabricated label or success. Keep the original mkdir, mode/owner, ACL
    # and error paths; only omit SELinux-specific work where the kernel lacks it.
    gate = """    if (cm17::EmptyUserCe(path)) {
        LOG(INFO) << "CM17 private CE directory without SELinux: " << path;
    } else """
    return text.replace(include, include + '\n#include "nas_ce.h"').replace(lookup, gate + lookup.lstrip())


def stage(root, manifest, work):
    rows = checked(manifest, MANIFESTS).splitlines()
    modules = {row.split()[0] for row in rows}
    if len(modules) != 40 or len(rows) != 40:
        raise ValueError("Expected the r2 APEX set")
    files = {name: edit(checked(root / "system/vold" / name, digest), name)
             for name, digest in FILES.items()}
    files["nas_ce.h"] = policy(modules) + RUNTIME
    work.mkdir(mode=0o700)
    for name, text in files.items():
        with (work / name).open("x") as stream:
            stream.write(text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source_root", "manifest", "work"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    stage(args.source_root, args.manifest, args.work)
