"""Exercise blank r2 storage preparation locally, without mounts or Android.

Directory operations and modes use a temporary filesystem. Numeric Android
owners and Linux stat output are modeled, so these tests require no privileges.
"""

import json
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parent / "container17/diagnostic/nas/app_mirrors.sh"
PRIVATE_MNT = "31 24 0:19 / /mnt rw,nosuid,nodev - tmpfs tmpfs rw\n"
# android-17.0.0_r2 system/core/rootdir/init.rc, pass-through declarations.
# Keep expectations independent of the shell implementation.
R2_LAYOUT = {
    "pass_through": (0, 0, 0o700),
    "pass_through/0": (0, 1023, 0o710),
    "pass_through/0/self": (0, 1023, 0o710),
    "pass_through/0/emulated": (0, 1023, 0o710),
    "pass_through/0/emulated/0": (0, 1023, 0o710),
}

# Only these commands are substituted. No root ownership or mount operation is
# performed on the host. Successful mkdir/chmod/ls/stat use real temporary files.
FILE_COMMAND = r'''
import json
import os
from pathlib import Path
import stat
import sys

command = Path(sys.argv[0]).name
args = sys.argv[1:]
path = args[-1]
root = Path.cwd().resolve()
target = Path(path).resolve()
if not target.is_relative_to(root / "mnt"):
    raise SystemExit(90)
with open("calls", "a") as record:
    record.write(json.dumps([command, *args]) + "\n")
fault = json.loads(os.environ["FAULT"])
if (fault.get("command") == command and fault.get("path") == path
        and fault.get("format", args[1] if command == "stat" else "")
        == (args[1] if command == "stat" else "")):
    print(fault.get("output", ""), end="")
    raise SystemExit(fault.get("status", 0))
owners = json.loads(Path("owners").read_text())
if command == "mkdir":
    if len(args) != 1:
        raise SystemExit(91)
    os.mkdir(path)
elif command == "chmod":
    os.chmod(path, int(args[0], 8))
elif command == "chown":
    os.stat(path)
    owners[path] = [int(value) for value in args[0].split(":")]
    Path("owners").write_text(json.dumps(owners))
elif command == "stat":
    info = os.stat(path)
    if args[:2] == ["-c", "%d"]:
        print(info.st_dev)
    elif args[:2] == ["-c", "%u:%g:%a"]:
        uid, gid = owners.get(path, [0, 0])
        print(f"{uid}:{gid}:{stat.S_IMODE(info.st_mode):o}")
    else:
        raise SystemExit(92)
elif command == "ls" and args[0] == "-A":
    print("\n".join(sorted(os.listdir(path))), end="")
else:
    raise SystemExit(93)
'''


class NasAppStorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = SCRIPT.read_text()
        start = source.index("expect() {")
        cls.expect = source[start:source.index("\n}", start) + 2]
        start = source.index('awk \'\n    $5 == "/mnt"')
        block = source[start:source.index("mount -t tmpfs ", start)]
        guard, setup = block.split("' /proc/1/mountinfo\n", 1)
        cls.guard = guard.removeprefix("awk '\n")
        # Rewrite only command paths, leaving the actual mountinfo parser intact.
        cls.setup = setup.replace("/mnt", "./mnt")
        if re.search(r"\bmount\s|/(?:proc|sys|dev)\b", cls.setup):
            raise AssertionError("The local fixture must never run mounts or access devices")

    def prepare(self, root, *, mounts=PRIVATE_MNT, fault=None):
        (root / "mnt").mkdir(exist_ok=True)
        (root / "bin").mkdir(exist_ok=True)
        (root / "mountinfo").write_text(mounts)
        (root / "owners").write_text("{}")
        (root / "calls").write_text("")
        tool = root / "bin/file-command"
        tool.write_text(f"#!{sys.executable}\n" + FILE_COMMAND)
        tool.chmod(0o755)
        for name in ("mkdir", "chmod", "chown", "stat", "ls"):
            (root / "bin" / name).symlink_to(tool)
        script = self.expect + "\nawk '\n" + self.guard + "' mountinfo\n" + self.setup
        return subprocess.run(["/bin/sh", "-eu", "-c", script], cwd=root,
                              env={"PATH": f"{root / 'bin'}:/usr/bin:/bin", "LC_ALL": "C",
                                   "FAULT": json.dumps(fault or {})},
                              capture_output=True, text=True, timeout=10)

    def test_media_provider_user_directory_has_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = self.prepare(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            # fs_prepare_dir uses mkdir, without creating missing ancestors.
            # This models its ENOENT before any subsequent Zygote bind mounts.
            user = root / "mnt/pass_through/0"
            try:
                user.mkdir(exist_ok=True)
            except FileNotFoundError as error:
                self.fail(f"r2 fs_prepare_dir(/mnt/pass_through/0): missing parent ({error.strerror})")

    def test_r2_layout_owners_modes_and_no_storage_contents(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = self.prepare(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            expected = {"installer": (0, 0, 0o700),
                        "installer/0": (2000, 9997, 0o710), **R2_LAYOUT}
            actual = {str(path.relative_to(root / "mnt"))
                      for path in (root / "mnt").rglob("*")}
            self.assertEqual(actual, set(expected))
            owners = json.loads((root / "owners").read_text())
            calls = [json.loads(line) for line in (root / "calls").read_text().splitlines()]
            for name, (uid, gid, mode) in expected.items():
                with self.subTest(path=name):
                    path = root / "mnt" / name
                    self.assertTrue(path.is_dir())
                    self.assertFalse(path.is_symlink())
                    self.assertEqual(stat.S_IMODE(path.stat().st_mode), mode)
                    self.assertEqual(owners.get(f"./mnt/{name}", [0, 0]), [uid, gid])
                    if name in R2_LAYOUT:
                        for command in (["stat", "-c", "%u:%g:%a", f"./mnt/{name}"],
                                        ["stat", "-c", "%d", f"./mnt/{name}"],
                                        ["ls", "-A", f"./mnt/{name}"]):
                            self.assertIn(command, calls)
            self.assertEqual(list((root / "mnt/pass_through/0/self").iterdir()), [])
            self.assertEqual(list((root / "mnt/pass_through/0/emulated/0").iterdir()), [])

    def test_mount_guard_requires_private_tmpfs_and_no_target_submounts(self):
        bad = ["", PRIVATE_MNT * 2, PRIVATE_MNT.replace("tmpfs", "ext4"),
               PRIVATE_MNT.replace(" / /mnt ", " /host /mnt "),
               PRIVATE_MNT.replace("rw,", "ro,"),
               PRIVATE_MNT.replace("nosuid,", ""),
               PRIVATE_MNT.replace(",nodev", "")]
        for optional in ("shared:3", "master:4", "propagate_from:5", "unbindable"):
            bad.append(PRIVATE_MNT.replace(" - tmpfs", f" {optional} - tmpfs"))
        for target in ("installer", "installer/0", "pass_through", "pass_through/0",
                       "pass_through/0/emulated/0"):
            bad.append(PRIVATE_MNT + PRIVATE_MNT.replace("/mnt ", f"/mnt/{target} "))
        for mounts in [PRIVATE_MNT, *bad]:
            with self.subTest(mounts=mounts):
                result = subprocess.run(["awk", self.guard], input=mounts, text=True,
                                        capture_output=True, timeout=3)
                self.assertEqual(result.returncode, 0 if mounts == PRIVATE_MNT else 1, result.stderr)

    def test_existing_paths_and_symlinks_are_rejected_before_writes(self):
        for name in ("installer", "pass_through"):
            for kind in ("directory", "file", "link", "dangling"):
                with self.subTest(path=name, kind=kind), tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    (root / "mnt").mkdir()
                    target = root / "mnt" / name
                    outside = root / "outside"
                    outside.mkdir()
                    (outside / "sentinel").write_text("unchanged")
                    if kind == "directory":
                        target.mkdir()
                        (target / "sentinel").write_text("unchanged")
                    elif kind == "file":
                        target.write_text("unchanged")
                    else:
                        target.symlink_to(outside if kind == "link" else root / "missing")
                    result = self.prepare(root)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertEqual((root / "calls").read_text(), "")
                    self.assertEqual((outside / "sentinel").read_text(), "unchanged")
                    if kind == "directory":
                        self.assertEqual((target / "sentinel").read_text(), "unchanged")
                    elif kind == "file":
                        self.assertEqual(target.read_text(), "unchanged")
                    else:
                        self.assertTrue(target.is_symlink())

    def test_failed_or_incorrect_storage_checks_stop_preparation(self):
        faults = [
            {"command": "stat", "path": "./mnt", "output": "", "status": 1},
            {"command": "stat", "path": "./mnt", "output": ""},
        ]
        for path in ("./mnt/pass_through", "./mnt/pass_through/0"):
            faults.extend([
                {"command": command, "path": path, "status": 1}
                for command in ("mkdir", "chown", "chmod")
            ])
            good = "0:0:700\n" if path.endswith("pass_through") else "0:1023:710\n"
            faults.extend([
                {"command": "stat", "path": path, "format": "%u:%g:%a", "output": output,
                 "status": status}
                for output, status in (("0:0:777\n", 0), ("1000:1023:710\n", 0),
                                       ("0:1000:710\n", 0), (good, 1), ("", 1))
            ])
            faults.extend([
                {"command": "stat", "path": path, "format": "%d", "output": "-1\n"},
                {"command": "ls", "path": path, "output": "host-file\n"},
                {"command": "ls", "path": path, "output": "", "status": 1},
            ])
        for fault in faults:
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                result = self.prepare(root, fault=fault)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertFalse((root / "mnt/pass_through/0/self").exists())

    def test_storage_preparation_stays_before_zygote_and_app_labels(self):
        source = SCRIPT.read_text()
        create = source.index("mkdir /mnt/pass_through\n")
        for key in ("init.svc.zygote", "init.svc.zygote_secondary", "sys.boot_completed"):
            self.assertLess(source.index(f"expect '' getprop {key}\n"), create)
        self.assertLess(source.index("done\n", create),
                        source.index("setprop ro.cm17.offline_app_labels 1"))


if __name__ == "__main__":
    unittest.main()
