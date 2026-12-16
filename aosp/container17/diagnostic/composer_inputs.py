"""Stage the r2 Ranchu HAL and missing vendor ELFs from the pinned Siso link responses."""

import argparse
import hashlib
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

OUT = Path("out/container17")
SOONG = OUT / "soong/.intermediates"
GOLD = Path("device/generic/goldfish/hals/hwc3")
NAME = "android.hardware.graphics.composer3-service.ranchu"
TARGET = SOONG / GOLD / NAME / "android_vendor_x86_64" / NAME
PRODUCT = OUT / "target/product/cloudmobile_x86_64"
ELF = "e8f4f88f16c0c7d0b5833ba849cb1598e1a972fe2497edbef7ceab7b136dcd64"
XML = "6bc3f89d9f3a891b540a2a021c956f781737add43fe97aebd8bdd75c7f81387b"
RC = "4ebfc0c9606ebaa5191c487d28c51226b1bd5b1ade0e711d8d8643a5b1e1821c"


def verify(path, expected):
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Unexpected r2 input {path}")


def vendor_inputs(names, response):
    libs = [Path(word) for word in shlex.split(response) if word.endswith(".so")]
    for name in sorted(names):
        if not re.fullmatch(r"[a-zA-Z0-9_@.+-]+\.so", name):
            raise ValueError(f"Invalid library {name}")
        path, = [file for file in libs if file.name == name]
        if (not path.is_relative_to(SOONG) or ".." in path.parts
                or path.parent.name != "android_vendor_x86_64_shared"):
            raise ValueError(f"Expected x86_64 vendor variant for {name}")
        yield path


def collect(render, binaries=(TARGET,), overlay=None):
    llndk = PRODUCT / "system/etc/llndk.libraries.txt"
    verify(llndk, "d397c88a26f386d6b96421f1b3c5bbbfe68f3e1def151d2279628fa5967fe37f")
    public = set(llndk.read_text().split())
    todo = list(binaries)
    seen = {}
    missing = []
    while todo:
        path = todo.pop()
        response = path.parent / "unstripped" / (path.name + ".rsp")
        elf = subprocess.check_output(["readelf", "-d", path], text=True)
        names = set(re.findall(r"\(NEEDED\).*?\[(.*?)\]", elf))
        for lib in vendor_inputs(names - public, response.read_text()):
            if lib.name in seen:
                if seen[lib.name] != lib:
                    raise ValueError(f"Inconsistent dependency {lib}")
                continue
            seen[lib.name] = lib
            dest = (render if lib.name == "libhardware.so" else PRODUCT / "vendor/lib64") / lib.name
            if overlay and (overlay / lib.name).exists():
                dest = overlay / lib.name
            if dest.exists():
                if dest.is_symlink() or dest.read_bytes() != lib.read_bytes():
                    raise ValueError(f"Refusing to replace {dest}")
            else:
                missing.append(lib)
                todo.append(lib)
    return missing


def stage(fixture):
    dest = fixture / "composer"
    verify(TARGET, ELF)
    verify(GOLD / "hwc3.xml", "66b499162392bc65b9d13ef2bf8cc013b3fb311d67a01b03ef45a3ccce7a6dcc")
    verify(GOLD / "hwc3.rc", RC)
    libs = collect(fixture / "render")
    tree = dest / "vendor"
    (tree / "bin/hw").mkdir(parents=True)
    (tree / "lib64").mkdir()
    (tree / "etc/vintf/manifest").mkdir(parents=True)
    xml = tree / "etc/vintf/manifest/hwc3.xml"
    subprocess.run([OUT / "host/linux-x86/bin/assemble_vintf", "-i", GOLD / "hwc3.xml",
                    "-o", xml], check=True)
    verify(xml, XML)
    xml.chmod(0o444)
    for src in [TARGET, *libs]:
        target = tree / ("bin/hw" if src == TARGET else "lib64") / src.name
        shutil.copyfile(src, target)
        target.chmod(0o555 if src == TARGET else 0o444)
        print(hashlib.sha256(target.read_bytes()).hexdigest(), str(src), sep="  ")
    print(f"Staged {len(libs)} vendor dependencies", file=sys.stderr)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    stage(parser.parse_args().fixture)
