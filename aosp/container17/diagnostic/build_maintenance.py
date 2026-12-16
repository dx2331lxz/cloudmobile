"""Relink a disposable Android 17 keystore2 and a typed AIDL probe from trusted r2 artifacts."""

import argparse
import hashlib
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from . import keymint, module_inventory

HERE = Path(__file__).resolve().parent
OUT = Path("out/container17")
SRC = Path("system/security/keystore2")
OBJ = OUT / "soong/.intermediates" / SRC
LIB = OBJ / "libkeystore2/android_x86_64_rlib_rlib-std/libkeystore2.rlib"
LEGACY = OBJ / "legacykeystore/liblegacykeystore-rust/android_x86_64_rlib_rlib-std/liblegacykeystore-rust.rlib"
BIN = OBJ / "keystore2/android_x86_64/unstripped/keystore2"
PRODUCT = OUT / "target/product/cloudmobile_x86_64"


def commands():
    lines = subprocess.check_output(
        ["prebuilts/build-tools/linux-x86/bin/ninja", "-f", OUT / "combined-cloudmobile_x86_64.ninja",
         "-t", "commands", "-s", LIB, LEGACY, BIN], text=True)
    actions = {}
    for line in lines.splitlines():
        argv = shlex.split(line)
        argv = argv[1:argv.index("&&")]
        if (Path(argv[0]).name != "soong_env" or "TARGET_BUILD_VARIANT=userdebug" not in argv
                or not any(s.endswith("/bin/rustc_wrapper") for s in argv)):
            raise ValueError("Unexpected Android Rust action")
        actions[Path(argv[argv.index("-o") + 1])] = argv
    if set(actions) != {LIB, LEGACY, BIN}:
        raise ValueError("Unexpected Rust targets")
    return actions


def compile_one(action, target, dest, changes, extra=()):
    args = action.copy()
    for old, new in {str(target): str(dest), f"dep-info={target}.d.raw": f"dep-info={dest}.d.raw",
                     **changes}.items():
        if args.count(old) != 1:
            raise ValueError(f"Unexpected argument: {old}")
        args[args.index(old)] = new
    print(f"Compiling {dest.name}", flush=True)
    subprocess.run([*args, *extra], check=True)


def build(work, config, debug, *, nas_first_user=False):
    source = SRC / "src"
    if hashlib.sha256((source / "maintenance.rs").read_bytes()).hexdigest() != (
            "7ff51384dac68080521bcfa37e82ab3a68ea17da4897784131a274001de34e18"):
        raise ValueError("Unrecognized r2 maintenance source")
    if hashlib.sha256((source / "globals.rs").read_bytes()).hexdigest() != (
            "d98044a9563f419132690c9821b907458165ea10a6c5922a2f3a5efcdd362e4e"):
        raise ValueError("Unrecognized r2 service discovery source")
    shutil.copytree(source, work / "src")
    subprocess.run(["patch", "--batch", "--fuzz=0", "-p1", "-i", HERE / "maintenance.patch"],
                   cwd=work, check=True)
    module = work / "src/maintenance"
    shutil.copy2(HERE / "offline.rs", module)
    if nas_first_user:
        from .nas_first_user import stage
        stage(Path.cwd(), work)
    manifest = debug / "keymint/manifest.xml"
    keymint.check_manifest(ET.parse(manifest).getroot())
    if (debug / "keymint" / keymint.TARGET).read_bytes() != keymint.BINARY.read_bytes():
        raise ValueError("Unexpected software KeyMint binary")
    shutil.copy2(manifest, module / "cm17-vintf.xml")
    (module / "hal.sha256").write_text(hashlib.sha256(keymint.BINARY.read_bytes()).hexdigest())
    module_inventory.prepare(PRODUCT, config, module)
    actions = commands()
    aidl, = [s for s in actions[LIB] if s.startswith("android_security_maintenance=")]
    main = str(source / "keystore2_main.rs")
    compile_one(actions[BIN], BIN, work / "cm17-maintenance-test",
                {main: str(HERE / "maintenance_client.rs")}, ["--extern", aidl])
    compile_one(actions[LIB], LIB, work / LIB.name, {str(source / "lib.rs"): str(work / "src/lib.rs")})
    deps = {f"keystore2={LIB}": f"keystore2={work / LIB.name}"}
    compile_one(actions[LEGACY], LEGACY, work / LEGACY.name, deps)
    deps[f"legacykeystore={LEGACY}"] = f"legacykeystore={work / LEGACY.name}"
    compile_one(actions[BIN], BIN, work / BIN.name, deps)
    for name in (BIN.name, "cm17-maintenance-test"):
        (work / name).chmod(0o755)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("config", type=Path)
    parser.add_argument("debug", type=Path)
    parser.add_argument("--nas-first-user", action="store_true")
    inputs = parser.parse_args()
    stage = Path(tempfile.mkdtemp(prefix="maintenance-", dir=inputs.parent.resolve()))
    print(stage, flush=True)
    build(stage, inputs.config.resolve(), inputs.debug.resolve(), nas_first_user=inputs.nas_first_user)
