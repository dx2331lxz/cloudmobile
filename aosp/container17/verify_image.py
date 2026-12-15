"""Compare a trusted Android system-as-root tar with a Docker export, without extracting it."""

import hashlib
from pathlib import PurePosixPath
import sys
import tarfile

CAP = "SCHILY.xattr.security.capability"
PROPERTIES = ("system/build.prop", "vendor/build.prop", "product/etc/build.prop", "system_ext/etc/build.prop")


def canonical(name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or ".." in path.parts:
        raise ValueError(f"Unsafe archive path: {name!r}")
    return str(path)


def inventory(stream):
    entries = {}
    hardlinks = {}
    groups = {}
    with tarfile.open(fileobj=stream, mode="r|", bufsize=1024 * 1024) as archive:
        for member in archive:
            name = canonical(member.name)
            if name in entries or name in hardlinks:
                raise ValueError(f"Duplicate archive path: {name}")
            if member.islnk():
                hardlinks[name] = canonical(member.linkname)
                continue
            if member.issym():
                content = ("link", member.linkname)
            elif member.isdir():
                content = ("directory",)
            elif member.isfile():
                data = archive.extractfile(member)
                header = data.read(64)
                digest = hashlib.sha256(header)
                while chunk := data.read(1024 * 1024):
                    digest.update(chunk)
                content = ("file", header, digest.digest())
            else:
                raise ValueError(f"Unexpected special file: {name}")
            entries[name] = (member.uid, member.gid, member.mode, member.pax_headers.get(CAP), content)
    for name, target in hardlinks.items():
        if target not in entries or entries[target][-1][0] != "file":
            raise ValueError(f"Invalid hardlink: {name}")
        groups.setdefault(target, [target]).append(name)
    for target, names in groups.items():
        inode = entries[target] + (tuple(sorted(names)),)
        for name in names:
            entries[name] = inode
    if "init" not in entries or entries["init"][4] not in (
            ("link", "/system/bin/init"), ("link", "system/bin/init")):
        raise ValueError("Missing /init link")
    for name in (*PROPERTIES, "system/bin/init"):
        if name not in entries or entries[name][4][0] != "file" or not entries[name][4][1]:
            raise ValueError(f"Missing {name}")
    init = entries["system/bin/init"]
    header = init[4][1]
    if not (init[2] & 0o111 and len(header) == 64 and header.startswith(b"\x7fELF\x02\x01")
            and header[18:20] == b"\x3e\x00"):
        raise ValueError("Expected executable x86_64 init")
    return entries


def compare(source, exported):
    expected = inventory(source)
    actual = inventory(exported)
    changed = sorted(name for name, entry in expected.items() if name != "." and actual.get(name) != entry)
    if changed:
        raise ValueError(f"{len(changed)} missing or changed paths: {changed[:6]}")
    return len(expected) - int("." in expected)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: docker export CONTAINER | python3 verify_image.py rootfs.tar")
    try:
        with open(sys.argv[1], "rb") as source:
            count = compare(source, sys.stdin.buffer)
        print(f"Verified {count} source paths against Docker export.")
    except (OSError, ValueError, tarfile.TarError) as exc:
        sys.exit(str(exc))
