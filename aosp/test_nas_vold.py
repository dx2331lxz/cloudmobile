"""Offline user-0 materialization without a device."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from container17.diagnostic import nas_vold


class NasVoldTests(unittest.TestCase):
    def test_only_directory_label_block_changes(self):
        for path, argument in (("Utils.cpp", "cpath"), ("vold_prepare_subdirs.cpp", "path.c_str()")):
            original = ('#include "Utils.h"\n'
                        f'    if (selabel_lookup(sehandle, &tmp_secontext, {argument}, S_IFDIR) == 0) {{\n'
                        '        setfscreatecon(secontext.get());\n    }\n'
                        f'    if (fs_prepare_dir({argument}, mode, uid, gid) != 0) return false;\n')
            candidate = nas_vold.edit(original, path)
            self.assertTrue(candidate.endswith("else " + original.split("\n", 1)[1].lstrip()))
            self.assertEqual(candidate.count("cm17::EmptyUserCe(path)"), 1)
            for bad in (original * 2, candidate, original.replace("S_IFDIR", "S_IFCHR"),
                        original.replace("fs_prepare_dir", "missing")):
                with self.assertRaises(ValueError):
                    nas_vold.edit(bad, path)

    def test_fixture_requires_all_conditions_and_exact_ce_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "scope"
            program = nas_vold.policy(["com.android.foo"]) + r'''
#include <cassert>
int main() {
    using namespace cm17;
    for (auto path : {"/data/system_ce/0", "/data/media/0", "/data/user/0",
                      "/data/vendor_ce/0.new", "/data/media/0.new",
                      "/data/vendor_ce/0/wifi/wpa", "/data/misc_ce/0/apexdata/com.android.foo"}) {
        assert(CePath(path));
    }
    for (auto path : {"/data", "/data/user/1", "/data/user/0/", "/data/user/0/private",
                      "/data/misc_de/0", "/data/misc_ce/0/apexdata/com.android.bar",
                      "/data/user/00", "/data/media/0/..", "/data/system_ce/0x",
                      "/data/user/0.new", "/data/media/0.new/subdir", "/data/media/0.newer",
                      "/data/vendor_ce/1.new", "/data/misc_ce/0/checkin.new"}) {
        assert(!CePath(path));
    }
    for (int mask = 0; mask < 128; ++mask) {
        assert(CeScope(mask & 1, mask & 2, mask & 4, mask & 8, mask & 16, mask & 32,
                       mask & 64) == (mask == 127));
    }
}
'''
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Werror", "-Wall",
                            "-Wextra", "-x", "c++", "-", "-o", binary], input=program,
                           check=True, text=True)
            subprocess.run([binary], check=True)

    def test_requires_pinned_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifests.txt"
            manifest.write_text("com.android.foo not-a-digest\n")
            with self.assertRaises(ValueError):
                nas_vold.stage(root, manifest, root / "missing")
            self.assertFalse((root / "missing").exists())
