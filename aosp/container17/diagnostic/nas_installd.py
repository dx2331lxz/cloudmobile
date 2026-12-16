"""Keep the existing Launcher3 CE inode on a blank, non-SELinux r2 NAS boot."""

import argparse
import hashlib
from pathlib import Path
import shutil


SOURCE = Path("frameworks/native/cmds/installd/InstalldNativeService.cpp")
DIGEST = "05a989c5025fc2e95572cbb39317c6bca6192b51cd91b9d4ced514db21169336"
HERE = Path(__file__).resolve().parent / "nas"


def policy():
    return """#pragma once
#include <cerrno>
#include <string_view>

namespace cm17 {
inline bool LauncherScope(std::string_view path, std::string_view pkg, unsigned uid,
                          unsigned owner, int error, bool root, bool product, bool offline,
                          bool booted, bool unencrypted, bool privateData, bool noSelinux,
                          bool safeDirectory) {
    return error == ENODATA && root && product && offline && booted && unencrypted &&
           privateData && noSelinux && safeDirectory && uid >= 10000 && uid < 20000 &&
           uid == owner && pkg == "com.android.launcher3" &&
           path == "/data/data/com.android.launcher3";
}
}  // namespace cm17
"""


RUNTIME = r'''
#include "nas_launcher.h"
#include "app_queries.h"
#include "device_notice.h"
#include <binder/IPCThreadState.h>
#include <linux/magic.h>
#include <selinux/selinux.h>
#include <sys/vfs.h>

namespace cm17 {
inline bool MissingLauncherLabel(const std::string& path, uid_t uid, int failure) {
    using android::base::GetProperty;
    if (failure != ENODATA || path != "/data/data/com.android.launcher3") return false;
    auto* caller = android::IPCThreadState::self();
    const pid_t pid = caller->getCallingPid();
    std::string statline;
    if (caller->getCallingUid() != 1000 || pid <= 1 ||
        !android::base::ReadFileToString("/proc/" + std::to_string(pid) + "/stat", &statline) ||
        !android::cm17::originalServer(pid, GetProperty("ro.cm17.boot_server", ""), statline)) {
        return false;
    }
    struct stat parent {}, dir {};
    struct statfs fs {};
    std::string types;
    if (lstat("/data/data", &parent) || lstat(path.c_str(), &dir)) return false;
    return LauncherScope(
        path, CurrentBootPackage(uid), uid, dir.st_uid, failure,
        getuid() == 0 && geteuid() == 0,
        GetProperty("ro.product.name", "") == "cloudmobile_x86_64" &&
            GetProperty("ro.build.type", "") == "userdebug",
        GetProperty("ro.cm17.offline_system_server", "") == "1" &&
            GetProperty("ro.cm17.offline_app_labels", "") == "1" &&
            GetProperty("ro.cm17.blank_ce", "") == "1" && access("/.dockerenv", F_OK) == 0,
        GetProperty("sys.boot_completed", "") == "1" && GetProperty("dev.bootcomplete", "") == "1",
        GetProperty("ro.crypto.type", "").empty() && GetProperty("ro.crypto.state", "").empty(),
        statfs("/data", &fs) == 0 && fs.f_type == TMPFS_MAGIC && parent.st_dev == dir.st_dev,
        is_selinux_enabled() == 0 && android::base::ReadFileToString("/proc/filesystems", &types) &&
            types.find("tmpfs") != types.npos && types.find("selinuxfs") == types.npos,
        S_ISDIR(parent.st_mode) && parent.st_uid == 1000 && !(parent.st_mode & 0002) &&
            S_ISDIR(dir.st_mode) && !(dir.st_mode & 0022));
}
}  // namespace cm17
'''


def edit(text):
    """Preserve the error before logging. Only the existing-directory pre-read is eligible."""
    signature = "static std::string lgetfilecon(const std::string& path) {"
    read = "    if (::lgetfilecon(path.c_str(), &context) < 0) {\n"
    before = "        if (before = lgetfilecon(path); before.empty()) {\n"
    after = "        if (after = lgetfilecon(path); after.empty()) {\n"
    boundary = "namespace android {\n"
    anchors = [boundary, signature, read, "    if (!inProgress) {\n", before, after]
    if (any(text.count(mark) != 1 for mark in anchors) or
            [text.index(mark) for mark in anchors] != sorted(text.index(mark) for mark in anchors) or
            "MissingLauncherLabel" in text):
        raise ValueError("Unexpected r2 installd restorecon sequence")
    return (text.replace(boundary, RUNTIME + "\n" + boundary)
            .replace(signature, signature.replace("path)", "path, int* failure = nullptr)"))
            .replace(read, read + "        if (failure) *failure = errno;\n")
            .replace(before, """        int failure = 0;
        if (before = lgetfilecon(path, &failure); before.empty()) {
            if (::cm17::MissingLauncherLabel(path, uid, failure)) {
                LOG(INFO) << "CM17 existing Launcher3 CE label absent uid=" << uid;
                return 0;
            }
            if (failure) errno = failure;
"""))


def stage(root, work):
    source = root / SOURCE
    if source.is_symlink() or not source.is_file():
        raise ValueError("Expected original r2 installd source")
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected r2 installd source")
    result = edit(raw.decode())
    work.mkdir(mode=0o700)
    for name in ("device_notice.h", "app_queries.h"):
        shutil.copyfile(HERE / name, work / name)
    (work / "nas_launcher.h").write_text(policy())
    output = work / SOURCE.name
    output.write_text(result)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(stage(args.source_root, args.output))
