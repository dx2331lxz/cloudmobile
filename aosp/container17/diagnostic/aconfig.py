"""Read only the stock r2 platform-init action and verify its temporary results."""

import hashlib
from pathlib import Path
import sys


def select_init(stock):
    blocks = stock.rstrip().split("\n\n")
    service = """service system_aconfigd_platform_init /system/bin/aconfigd-system platform-init
    class core
    user system
    group system
    oneshot
    disabled # does not start with the core class
    file /dev/kmsg w"""
    action = """on post-fs
    mkdir /metadata/aconfig 0775 root system
    mkdir /metadata/aconfig/flags 0770 root system
    mkdir /metadata/aconfig/maps 0775 root system
    mkdir /metadata/aconfig/boot 0775 root system
    exec_start system_aconfigd_platform_init"""
    if (blocks.count(service) != 1 or blocks.count(action) != 1
            or stock.count("service system_aconfigd_platform_init ") != 1):
        raise ValueError("Unexpected aconfigd service or platform initialization")
    return service + "\n", action.removeprefix("on post-fs\n") + "\n"


def verify_storage(root, product):
    rows = []
    for part in ("system", "system_ext", "product", "vendor"):
        for directory, extension, original in (
                ("maps", "package.map", "package.map"), ("maps", "flag.map", "flag.map"),
                ("flags", "val", "flag.val"), ("flags", "info", "flag.info"),
                ("boot", "val", "flag.val"), ("boot", "info", "flag.info")):
            src = Path(part) / "etc/aconfig" / original
            dest = Path("metadata/aconfig") / directory / f"{part}.{extension}"
            ref = (product / src).read_bytes()
            if not ref or not (root / dest).is_file() or (root / dest).is_symlink():
                raise ValueError(f"Missing or invalid platform storage {dest}")
            if (root / src).read_bytes() != ref or (root / dest).read_bytes() != ref:
                raise ValueError(f"Changed platform storage {dest}")
            info = (root / dest).stat()
            rows.append(f"{dest} {info.st_uid} {info.st_gid} {info.st_mode & 0o777:o} {hashlib.sha256(ref).hexdigest()}")
    return rows


if __name__ == "__main__":
    mode = sys.argv[1]
    product, directory = map(Path, sys.argv[2:])
    if mode == "--prepare":
        service, action = select_init((product / "system/etc/init/aconfigd.rc").read_text())
        with (directory / "cm17-aconfig.rc").open("x") as output:
            output.write(service)
        # Append to the fixture's existing init action, without triggering post-fs.
        print(action, end="")
    elif mode == "--check":
        for row in verify_storage(directory, product):
            print(row)
    else:
        raise ValueError("Expected --prepare or --check")
