"""Model r2 user 0 parents on a private tmpfs without running vold's FBE or zRAM setup."""

import hashlib
from pathlib import Path
import re
import stat
import sys

MANIFESTS = "de4b4eac681670e4f9bf77fdb002d01b0a02986e7968af43eb449576f7a0e071"
IDS = {"system": 1000, "root": 0, "misc": 9998}


def directories(manifests):
    names = []
    for row in manifests.splitlines():
        match = re.fullmatch(r"(com(?:\.[A-Za-z0-9_-]+)+) [a-f0-9]{64}", row)
        if not match or match[1] in names:
            raise ValueError("Invalid or duplicate module")
        names.append(match[1])
    if len(names) != 40:
        raise ValueError("Expected the 40 verified r2 modules")
    # Source paths and modes in FsCrypt.cpp, Utils.cpp, init.rc and vold_prepare_subdirs.cpp.
    yield "data", "0771", "system", "system"
    yield "user/0", "0700", "system", "system"
    yield "user_de/0", "0771", "system", "system"
    yield "system/users", "0775", "system", "system"
    yield "system/users/0", "0700", "system", "system"
    yield "misc/profiles/cur/0", "0771", "system", "system"
    for storage in ("de", "ce"):
        yield f"system_{storage}/0", "0770", "system", "system"
        yield f"misc_{storage}/0", "01771", "system", "misc"
        yield f"misc_{storage}/0/sdksandbox", "0771", "system", "system"
        yield f"misc_{storage}/0/apexdata", "0711", "root", "root"
    # The fixture issues perform_apex_config before /data/misc/apexdata exists.
    for base in ("misc", "misc_de/0", "misc_ce/0"):
        for name in names:
            yield f"{base}/apexdata/{name}", "0771", "root", "system"


def layout(manifests):
    rules = [f"    mkdir /data/{path} {mode} {user} {group}\n"
             for path, mode, user, group in directories(manifests)]
    return "".join(rules) + "    mount none /data/data /data/user/0 bind\n"


def verify_mounts(text):
    entries = []
    for row in text.splitlines():
        words = row.split()
        if words[4] == "/data" or words[4].startswith("/data/"):
            if (" - tmpfs " not in row or not {"rw", "nosuid", "nodev"} <= set(words[5].split(","))
                    or any(token.startswith("shared:") for token in words[6:])):
                raise ValueError("Unexpected data mount")
            entries.append(words)
    if len(entries) != 2:
        raise ValueError("Expected only the private data tmpfs and one bind")
    root, alias = sorted(entries, key=lambda row: row[4])
    if (root[3:5] != ["/", "/data"] or alias[3:5] != ["/data", "/data/user/0"]
            or alias[1] != root[0] or alias[2] != root[2]):
        raise ValueError("Not the user 0 bind of this tmpfs")


def inspect(init, manifests, before):
    proc = Path("/proc") / str(init)
    verify_mounts((proc / "mountinfo").read_text())
    data = proc / "root/data"
    if not (data / "data").samefile(data / "user/0"):
        raise ValueError("User 0 data alias changed")
    if before:
        for name, mode, user, group in directories(manifests):
            info = (data / name).lstat()
            # The 0700 mount point is hidden by /data/data (0771).
            expected = 0o771 if name == "user/0" else int(mode, 8)
            if (not stat.S_ISDIR(info.st_mode) or stat.S_IMODE(info.st_mode) != expected
                    or (info.st_uid, info.st_gid) != (IDS[user], IDS[group])):
                raise ValueError(f"Unexpected user 0 directory {name}: {info}")
        if any(any((data / part).iterdir()) for part in ("data", "user_de/0", "app")):
            raise ValueError("Expected empty application parents")
    print("Verified private user 0 mount and tmpfs" + (" with empty parents" if before else ""))


if __name__ == "__main__":
    manifest = Path(sys.argv[1]).read_bytes()
    if hashlib.sha256(manifest).hexdigest() != MANIFESTS:
        raise ValueError("Unverified module list")
    if len(sys.argv) == 2:
        print(layout(manifest.decode()), end="")
    else:
        inspect(int(sys.argv[2]), manifest.decode(), sys.argv[3] == "before")
