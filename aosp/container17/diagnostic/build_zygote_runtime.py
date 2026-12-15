"""Relink one temporary 64-bit libandroid_runtime from a trusted r2 build."""

import argparse
import hashlib
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

import rebuild


SOURCE = Path("frameworks/base/core/jni/com_android_internal_os_Zygote.cpp")
SOURCE_SHA256 = "e2ea0007378fb60dedffe8bf0c7814bf7f28c6861e79e97779df3f111a1a8f91"
MODULE = rebuild.SOONG / SOURCE.parent / "libandroid_runtime/android_x86_64_shared"
OBJECT = MODULE / "obj" / SOURCE.with_suffix(".o")
TARGET = MODULE / "unstripped/libandroid_runtime.so"


def build(parent):
    work = Path(tempfile.mkdtemp(prefix="runtime-", dir=parent.resolve()))
    if any(c.isspace() for c in str(work)):
        raise ValueError("Use an output directory without spaces")
    src = work / SOURCE.name
    shutil.copyfile(SOURCE, src)
    if hashlib.sha256(src.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("Unexpected r2 Zygote source")
    patch = Path(__file__).resolve().with_name("zygote_runtime.patch")
    subprocess.run(["patch", "--batch", "--fuzz=0", "-p1", "-i", patch],
                   cwd=work, check=True)
    graph = rebuild.OUT / "combined-cloudmobile_x86_64.ninja"
    raw = subprocess.check_output([rebuild.NINJA, "-f", graph, "-t", "commands", "-s",
                                   OBJECT, TARGET], text=True)
    (work / "actions").write_text(raw)
    compile_cmd, link_cmd = [shlex.split(line.removeprefix("PWD=/proc/self/cwd "))
                             for line in raw.splitlines()]
    for cmd, target in ((compile_cmd, OBJECT), (link_cmd, TARGET)):
        if (Path(cmd[0]).name != "clang++" or cmd.count("-o") != 1
                or cmd[cmd.index("-o")+1] != str(target) or "&&" in cmd):
            raise ValueError(f"Unexpected action for {target}")
        cmd[cmd.index("-o")+1] = str(work / target.name)
    if compile_cmd[-1] != str(SOURCE) or compile_cmd.count("-MF") != 1:
        raise ValueError("Unexpected Zygote compile action")
    compile_cmd[-1] = str(src)
    compile_cmd[compile_cmd.index("-MF")+1] = str(work / "zygote.d")
    compile_cmd.extend(["-iquote", str(SOURCE.parent)])
    rebuild.relocate_response(link_cmd, work / "link.rsp", {OBJECT: work / OBJECT.name})
    subprocess.run(compile_cmd, check=True)
    subprocess.run(link_cmd, check=True)
    print(work / TARGET.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_parent", type=Path)
    build(parser.parse_args().output_parent)
