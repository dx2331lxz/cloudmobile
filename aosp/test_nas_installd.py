"""Host checks for the existing Launcher3 CE directory on a blank r2 NAS boot."""

import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from container17.diagnostic import nas_installd


SOURCE = Path("frameworks/native/cmds/installd/InstalldNativeService.cpp")
R2_SHA256 = "05a989c5025fc2e95572cbb39317c6bca6192b51cd91b9d4ced514db21169336"
NAS = Path(__file__).resolve().parent / "container17/diagnostic/nas"

# A synthetic excerpt for the edit boundary. It must never pass the r2 digest check.
EXCERPT = """namespace android {
static std::string lgetfilecon(const std::string& path) {
    char* context = nullptr;
    if (::lgetfilecon(path.c_str(), &context) < 0) {
        PLOG(ERROR) << "label read failed";
        return {};
    }
    return context;
}
static int restorecon_app_data_lazy(const std::string& path, unsigned uid, bool inProgress) {
    std::string before, after;
    if (!inProgress) {
        if (before = lgetfilecon(path); before.empty()) {
            PLOG(ERROR) << "Failed before getfilecon for " << path;
            return -1;
        }
    }
    if (restorecon(path) < 0) return -1;
    if (!inProgress && checkAfter) {
        if (after = lgetfilecon(path); after.empty()) {
            return -1;
        }
    }
    return 0;
}
auto other = lgetfilecon(path);
}
"""


class NasInstalldTests(unittest.TestCase):
    def test_stage_rejects_missing_changed_and_linked_input_before_output(self):
        self.assertEqual(nas_installd.DIGEST, R2_SHA256)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / SOURCE
            source.parent.mkdir(parents=True)
            work = root / "out"
            with self.assertRaises(ValueError):
                nas_installd.stage(root, work)
            self.assertFalse(work.exists())

            source.write_text(EXCERPT)
            with self.assertRaises(ValueError):
                nas_installd.stage(root, work)
            self.assertFalse(work.exists())
            self.assertEqual(source.read_text(), EXCERPT)

            target = source.rename(source.with_suffix(".orig"))
            source.symlink_to(target)
            # A digest mismatch alone must not make the symlink test pass.
            with patch.object(Path, "read_bytes", side_effect=AssertionError("followed source link")):
                with self.assertRaises(ValueError):
                    nas_installd.stage(root, work)
            self.assertTrue(source.is_symlink())
            self.assertEqual(target.read_text(), EXCERPT)
            self.assertFalse(work.exists())

    def assert_pre_read_only(self, original, changed):
        # Apart from the helper's optional errno capture, preserve the code leading
        # up to the pre-read and everything from its original failure log onward.
        prologue, body = original.split("namespace android {\n")
        injected, edited = changed.split("namespace android {\n")
        self.assertTrue(injected.startswith(prologue))
        prefix, suffix = body.split("        if (before = lgetfilecon(path); before.empty()) {\n")
        self.assertIn("    if (!inProgress) {\n", prefix)
        signature = "static std::string lgetfilecon(const std::string& path"
        read = "    if (::lgetfilecon(path.c_str(), &context) < 0) {\n"
        prefix = prefix.replace(signature + ")", signature + ", int* failure = nullptr)")
        prefix = prefix.replace(read, read + "        if (failure) *failure = errno;\n")
        self.assertTrue(edited.startswith(prefix))
        self.assertTrue(edited.endswith(suffix))
        self.assertEqual(changed.count("::cm17::MissingLauncherLabel("), 1)
        gate = " ".join(edited[len(prefix):-len(suffix)].split())
        self.assertTrue(gate.startswith("int failure = 0; if (before = lgetfilecon(path, &failure); "
                                        "before.empty()) { if (::cm17::MissingLauncherLabel(path, uid, failure)) {"))
        self.assertTrue(gate.endswith("return 0; } if (failure) errno = failure;"))

    def test_only_existing_directory_pre_read_can_accept_a_missing_label(self):
        changed = nas_installd.edit(EXCERPT)
        self.assert_pre_read_only(EXCERPT, changed)
        for bad in (EXCERPT * 2, changed, EXCERPT.replace("!inProgress", "inProgress"),
                    EXCERPT.replace("before.empty()", "after.empty()"),
                    EXCERPT.replace("after = lgetfilecon", "after = getfilecon")):
            with self.assertRaises(ValueError):
                nas_installd.edit(bad)

    # Keep the public suite independent of a full checkout. Never substitute a test digest.
    if "CM17_INSTALLD_R2_ROOT" in os.environ:
        def test_stage_pinned_r2_source(self):
            root = Path(os.environ["CM17_INSTALLD_R2_ROOT"])
            source = root / SOURCE
            self.assertFalse(source.is_symlink())
            raw = source.read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), R2_SHA256)
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp) / "out"
                nas_installd.stage(root, work)
                self.assert_pre_read_only(raw.decode(), (work / SOURCE.name).read_text())
                self.assertEqual((work / "nas_launcher.h").read_text(), nas_installd.policy())
                self.assertEqual(source.read_bytes(), raw)

    def test_launcher_scope_requires_exact_identity_error_and_all_conditions(self):
        program = r'''
#include "nas_launcher.h"
#include "app_queries.h"
#include <cassert>
#include <cerrno>
#include <climits>
#include <string_view>
using namespace std::string_view_literals;

static bool allowed(std::string_view path, std::string_view pkg, unsigned uid, unsigned owner,
                    int error = ENODATA, unsigned mask = 255) {
    return cm17::LauncherScope(path, pkg, uid, owner, error, mask & 1, mask & 2, mask & 4,
                               mask & 8, mask & 16, mask & 32, mask & 64, mask & 128);
}

int main() {
    constexpr auto path = "/data/data/com.android.launcher3"sv;
    constexpr auto pkg = "com.android.launcher3"sv;
    constexpr unsigned uid = 10123;
    for (unsigned mask = 0; mask < 256; ++mask) {
        assert(allowed(path, pkg, uid, uid, ENODATA, mask) == (mask == 255));
    }
    for (unsigned id = 0; id <= 20000; ++id) {
        assert(allowed(path, pkg, id, id) == (id >= 10000 && id <= 19999));
    }
    for (auto id : {99000u, 110000u, 110123u, 119999u, UINT_MAX}) {
        assert(!allowed(path, pkg, id, id));
    }
    for (auto owner : {0u, 1000u, uid - 1, uid + 1, uid + 100000, UINT_MAX}) {
        assert(!allowed(path, pkg, uid, owner));
    }
    for (auto error : {0, -1, -ENODATA, ENOENT, EACCES, EPERM, EIO, EINVAL, ELOOP, ENOTSUP,
                       ENOTDIR, ENOSPC, EROFS}) {
        errno = ENODATA;
        assert(!allowed(path, pkg, uid, uid, error));
    }
    errno = EACCES;
    assert(allowed(path, pkg, uid, uid));
    for (auto other : {""sv, "/data/data"sv, "/data/data/com.android.launcher3/"sv,
                       "/data/data/com.android.launcher3/cache"sv, "/data/data/com.android.launcher3/databases"sv,
                       "/data/data/com.android.launcher3.extra"sv, "/data/data/com.android.launcher3\0x"sv,
                       "/data/user/0/com.android.launcher3"sv, "/data/user/1/com.android.launcher3"sv,
                       "/data/user_de/0/com.android.launcher3"sv, "/data/data/./com.android.launcher3"sv,
                       "/data/data//com.android.launcher3"sv, "/data/data/com.android.systemui"sv,
                       "/data/data/../data/com.android.launcher3"sv,
                       "/mnt/expand/vol/user/0/com.android.launcher3"sv}) {
        assert(!allowed(other, pkg, uid, uid));
    }
    for (auto other : {""sv, "com.android.systemui"sv, "com.android.launcher"sv,
                       "com.android.launcher3.extra"sv, "com.android.launcher3\0x"sv}) {
        assert(!allowed(path, other, uid, uid));
    }
    assert(!allowed("/data/data/com.android.systemui", "com.android.systemui", uid, uid));

    const std::string row = "com.android.launcher3 10123 0 /data/user/0/com.android.launcher3 "
                            "platform:privapp none 0 37 0 @system\n";
    const std::string shared = "com.example.other 10123 0 /data/user/0/com.example.other "
                               "default none 0 37 0 @system\n";
    assert(allowed(path, cm17::BootPackage(row, uid), uid, uid));
    for (const auto& table : {row + row, row + shared, shared + row, row.substr(0, row.size() - 1),
                              row.substr(0, row.find('@')) + "@null\n"}) {
        assert(!allowed(path, cm17::BootPackage(table, uid), uid, uid));
    }
    assert(!allowed(path, cm17::BootPackage(row, uid + 1), uid + 1, uid + 1));
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "scope"
            (Path(tmp) / "nas_launcher.h").write_text(nas_installd.policy())
            subprocess.run([*shlex.split(os.environ.get("CXX", "c++")), "-std=c++20", "-UNDEBUG", "-Wall",
                            "-Wextra", "-Werror", "-I", tmp, "-I", NAS, "-x", "c++", "-", "-o", binary],
                           check=True, input=program, text=True)
            subprocess.run([binary], cwd=tmp, check=True)
