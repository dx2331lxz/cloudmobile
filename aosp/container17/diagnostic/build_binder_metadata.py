"""Relink a private libbinder or its separate typed control client from the r2 build graph."""

import argparse
import hashlib
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

if __package__:
    from . import rebuild
else:
    import rebuild


HERE = Path(__file__).resolve().parent
SOURCE = Path("frameworks/native/libs/binder/Binder.cpp")
MODULE = rebuild.SOONG / SOURCE.parent / "libbinder/android_x86_64_shared"
OBJECT = MODULE / "obj" / SOURCE.with_suffix(".o")
TARGET = MODULE / "unstripped/libbinder.so"
SOURCE_SHA256 = "205c2b770a57878b7fa5902ada671a008a85859d273ac434b65548e52e9ddc3b"


def stage_refusal(root, directory):
    aidl = root / "system/security/keystore2/aidl/android/security/authorization"
    for name, digest in (
            ("IKeystoreAuthorization", "8378a71d611eaf5b48988e7c3cc4b49e3539391d546aebf856b348dcfecedac9"),
            ("ResponseCode", "ba62d79e07df92120dce6669543a8fbbd0f3aed0701566cbd3842a675e18625b")):
        if hashlib.sha256((aidl / (name + ".aidl")).read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected r2 authorization interface")
    shutil.copyfile(HERE / "nas/device_notice.h", directory / "device_notice.h")


def check_first_user_aidl(root):
    aidl = root / "system/hardware/interfaces/keystore2/aidl/android/system/keystore2"
    for name, digest in (
            ("IKeystoreService", "501bbb72725a1dd734af2a24c9ace25b331f1b5977eaba9e52874ce602d9d5cd"),
            ("IKeystoreSecurityLevel", "69b3a490cd196bccfc0d3f340ccd8ebbfce4dd012af8d6ba56d2c7a368a243ce"),
            ("IKeystoreOperation", "49bf7f57d02926c6a9e89bc0a08dd04c64bfe79103f36bf2acb0ef16ad80decd")):
        path = aidl / (name + ".aidl")
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected r2 first-user interface")


def build(parent, client=False, *, nas_device_refusal=False, nas_first_user=False):
    if nas_first_user and not nas_device_refusal:
        raise ValueError("First user requires the scoped refusal library")
    if nas_device_refusal and client:
        raise ValueError("Device refusal is restricted to the private keystore2 library")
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
        if nas_device_refusal:
            stage_refusal(Path.cwd(), directory)
            compile_cmd.append("-DCM17_NAS_DEVICE_REFUSAL")
        if nas_first_user:
            check_first_user_aidl(Path.cwd())
            compile_cmd.append("-DCM17_NAS_FIRST_USER")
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--level-client", action="store_true")
    mode.add_argument("--nas-device-refusal", action="store_true")
    parser.add_argument("--nas-first-user", action="store_true")
    options = parser.parse_args()
    build(options.directory, options.level_client, nas_device_refusal=options.nas_device_refusal,
          nas_first_user=options.nas_first_user)
