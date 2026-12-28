"""Run the actual boot cache helper with private fixture files and no system mounts."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parent / "container17/desktop/boot_cache.c"
# Simulate a second view of the same inode. A different directory, missing
# controller or wrong memory limit must never receive a reclaim request.
MOUNTS = r"""
#include <errno.h>
#include <stdlib.h>
#include <unistd.h>
#define MS_PRIVATE 1
#define MS_REC 2
#define MS_NODEV 4
#define MS_NOSUID 8
#define MS_NOEXEC 16
#define MNT_DETACH 2
#ifndef CLONE_NEWNS
#define CLONE_NEWNS 1
#endif
#define getuid() 0
#define unshare(flag) ((flag) != CLONE_NEWNS || getenv("DENY"))
#define mount(src, dst, type, flags, data) ((flags) == (MS_PRIVATE | MS_REC) ? 0 : mock_mount(dst))
#define umount2(path, flags) (unlink(path) || mkdir(path, 0700))
static int mock_mount(const char* path) {
    return rmdir(path) || symlink(getenv("TARGET"), path);
}
static int mock_sleep(unsigned delay) {
    static unsigned ticks;
    if (delay != 100000) abort();
    if (++ticks == 25) {
        int fd = creat("state/cache.stop", 0600);
        if (fd < 0 || close(fd)) abort();
    }
    return 0;
}
static ssize_t mock_write(int fd, const void* buf, size_t count, off_t off) {
    if (getenv("PARTIAL")) { errno = EAGAIN; return -1; }
    if (getenv("SHORT")) return 1;
    return pwrite(fd, buf, count, off);
}
#define usleep mock_sleep
#define pwrite mock_write
"""


class BootCacheTests(unittest.TestCase):
    def test_scoped_reclaim_and_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for subdir in ("sys", "group", "other", "state"):
                (root / subdir).mkdir()
            (root / "sys/mount.h").write_text(MOUNTS)
            code = SOURCE.read_text().replace('"/sys/fs/cgroup"', '"group"').replace(
                '"/dev/cm17"', '"state"').replace('"/.dockerenv"', '"docker"')
            self.assertNotRegex(code, r'"/(sys|dev|proc|\.docker)')
            (root / "docker").touch()
            (root / "test.c").write_text(code)
            subprocess.run([shutil.which("cc") or "clang", "-I.", "-D_DARWIN_C_SOURCE", "-std=c11", "-Wall", "-Wextra",
                            "-Werror", "test.c", "-o", "check"], cwd=root, check=True)
            group = root / "group"
            scope = f"{group.stat().st_dev}:{group.stat().st_ino}"
            control = group / "memory.reclaim"
            for item in (group, root / "other"):
                (item / "memory.reclaim").touch()
            for case in ("wrong-scope", "other", "deny", "bad-limit", "bad-counter",
                         "low", "high", "partial", "short"):
                with self.subTest(case=case):
                    for flag in (root / "state").glob("cache.*"):
                        flag.unlink()
                    control.write_bytes(b"")
                    (group / "memory.max").write_text("max\n" if case == "bad-limit" else "1056964608\n")
                    used = 864 * 2**20 - int(case == "low")
                    (group / "memory.current").write_text("1x\n" if case == "bad-counter" else f"{used}\n")
                    env = {"TARGET": "../other" if case == "other" else "../group"}
                    env[case.upper()] = "1"
                    result = subprocess.run(["./check", "0:1" if case == "wrong-scope" else scope],
                                            cwd=root, env=env, capture_output=True, text=True, timeout=3)
                    ok = case in ("low", "high", "partial")
                    self.assertEqual(result.returncode == 0, ok, result.stderr)
                    if ok:
                        self.assertTrue((root / "state/cache.running").exists())
                        expected = 0 if case == "low" else 24
                        self.assertIn(f"stopped attempts={expected}", result.stdout)
                        self.assertEqual(result.stdout.count("partial=1"), 24 if case == "partial" else 0)
                    self.assertEqual((root / "other/memory.reclaim").read_bytes(), b"")
                    if case == "high":
                        self.assertEqual(control.read_bytes(), b"48M swappiness=0")
                    else:
                        self.assertEqual(control.read_bytes(), b"")
