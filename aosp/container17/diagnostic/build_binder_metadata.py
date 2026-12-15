"""Relink a private libbinder or its separate typed control client from the r2 build graph."""

import argparse
import hashlib
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

import rebuild


HERE = Path(__file__).resolve().parent
SOURCE = Path("frameworks/native/libs/binder/Binder.cpp")
MODULE = rebuild.SOONG / SOURCE.parent / "libbinder/android_x86_64_shared"
OBJECT = MODULE / "obj" / SOURCE.with_suffix(".o")
TARGET = MODULE / "unstripped/libbinder.so"
SOURCE_SHA256 = "205c2b770a57878b7fa5902ada671a008a85859d273ac434b65548e52e9ddc3b"


def build(parent, client=False):
    directory = Path(tempfile.mkdtemp(prefix="level-" if client else "metadata-", dir=parent.resolve()))
    if any(c.isspace() for c in str(directory)):
        raise ValueError("Use an output path without spaces")
    if client:
        original = Path("system/security/ondevice-signing/odsign_main.cpp")
        module = rebuild.SOONG / original.parent / "odsign/android_x86_64_cfi"
        input_obj = module / "obj" / original.with_suffix(".o")
        target = module / "unstripped/odsign"
        src = HERE / "level_probe.cpp"
    else:
        original, input_obj, target = SOURCE, OBJECT, TARGET
        src = directory / SOURCE.name
        shutil.copyfile(SOURCE, src)
        if hashlib.sha256(src.read_bytes()).hexdigest() != SOURCE_SHA256:
            raise ValueError("Unexpected r2 Binder.cpp")
        shutil.copyfile(HERE / "binder_metadata.h", directory / "binder_metadata.h")
        subprocess.run(["patch", "--batch", "--fuzz=0", "-p1", "-i", HERE / "binder_metadata.patch"],
                       cwd=directory, check=True, stdout=subprocess.DEVNULL)
    graph = rebuild.OUT / "combined-cloudmobile_x86_64.ninja"
    raw = subprocess.check_output([rebuild.NINJA, "-f", graph, "-t", "commands", "-s",
                                   input_obj, target], text=True)
    commands = {}
    for line in raw.splitlines():
        args = shlex.split(line)
        if args[0] == "PWD=/proc/self/cwd":
            args.pop(0)
        if Path(args[0]).name != "clang++" or args.count("-o") != 1:
            raise ValueError("Unexpected compiler action")
        commands[Path(args[args.index("-o") + 1])] = args
    compile_cmd, link_cmd = commands[input_obj], commands[target]
    if compile_cmd[-1] != str(original) or len(commands) != 2:
        raise ValueError("Unexpected Binder inputs")
    obj = directory / src.with_suffix(".o").name
    compile_cmd[-1] = str(src)
    compile_cmd[compile_cmd.index("-MF") + 1] = str(obj.with_suffix(".d"))
    compile_cmd[compile_cmd.index("-o") + 1] = str(obj)
    compile_cmd.extend(["-iquote", str(original.parent)])
    if not client:
        keymint = rebuild.SOONG / "hardware/interfaces/security/keymint/aidl"
        compile_cmd.extend(["-I", str(keymint / "android.hardware.security.keymint-V1-cpp-source/gen/include")])
    subprocess.run(compile_cmd, check=True)
    rsp = directory / "link.rsp"
    rebuild.relocate_response(link_cmd, rsp, {input_obj: obj})
    if client:
        words = shlex.split(rsp.read_text())
        # Keep the original generated V1 client library. Never link the signing code.
        for name in ("KeystoreKey.o", "KeystoreHmacKey.o", "StatsReporter.o", "CompOsAppPublicKeyManager.o"):
            words.remove(str(input_obj.with_name(name)))
        if [w for w in words if w.endswith(".o")] != [str(obj)] or not any(
                w.endswith("/android.system.keystore2-V1-cpp.so") for w in words):
            raise ValueError("Unexpected odsign client link inputs")
        rsp.write_text(shlex.join(words))
    result = directory / ("level-probe" if client else TARGET.name)
    link_cmd[link_cmd.index("-o") + 1] = str(result)
    subprocess.run(link_cmd, check=True)
    result.chmod(0o755)
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--level-client", action="store_true")
    options = parser.parse_args()
    build(options.directory, options.level_client)
