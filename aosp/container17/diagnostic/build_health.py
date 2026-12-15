"""Relink only the disposable vendor Health service, leaving the r2 static library intact."""

import argparse
from pathlib import Path
import shlex
import subprocess
import tempfile

import rebuild
from health_inputs import HAL, SOONG, verify

SOURCE = Path("hardware/interfaces/health/utils/libhealthloop/HealthLoop.cpp")
MODULE = SOONG / SOURCE.parent / "libhealthloop/android_vendor_x86_64_static"
OBJECT = MODULE / "obj" / SOURCE.with_suffix(".o")
ARCHIVE = MODULE / "libhealthloop.a"
TARGET = HAL.parent / "unstripped" / HAL.name


def build(parent):
    verify(SOURCE, "88b7e3339f3eab892ddbba623c1d31569c278889f48fca8a305ff076d538e0ac")
    verify(ARCHIVE, "e3a687578632398fabe0e1e61f20d90e2f9b3a972acc378c697447823e943b44")
    work = Path(tempfile.mkdtemp(prefix="health-", dir=parent.resolve()))
    if any(c.isspace() for c in str(work)):
        raise ValueError("Use an output directory without spaces")
    src = work / SOURCE.name
    original = SOURCE.read_text()
    wait = "    if (!charger) bpf::waitForProgsLoaded();"
    if original.count(wait) != 1:
        raise ValueError("Unexpected HealthLoop wait")
    src.write_text(original.replace(wait, """    if (!charger) {
        if (getuid() == 1000 && getgid() == 1000 && access("/.dockerenv", F_OK) == 0 &&
            base::GetBoolProperty("ro.debuggable", false) &&
            base::GetBoolProperty("ro.cm17.offline_system_server", false) &&
            base::GetProperty("bpf.progs_loaded", "").empty()) {
            ALOGW("CM17 offline Health: BPF unavailable, continuing to AttachFilter");
        } else {
            bpf::waitForProgsLoaded();
        }
    }"""))
    graph = rebuild.OUT / "combined-cloudmobile_x86_64.ninja"
    raw = subprocess.check_output([rebuild.NINJA, "-f", graph, "-t", "commands", "-s",
                                   OBJECT, ARCHIVE, TARGET], text=True)
    (work / "actions").write_text(raw)
    compile_cmd, archive_cmd, link_cmd = [shlex.split(line.removeprefix("PWD=/proc/self/cwd "))
                                          for line in raw.splitlines()]
    for cmd, target in ((compile_cmd, OBJECT), (link_cmd, TARGET)):
        if (Path(cmd[0]).name != "clang++" or cmd.count("-o") != 1
                or cmd[cmd.index("-o") + 1] != str(target) or "&&" in cmd):
            raise ValueError(f"Unexpected action for {target}")
        cmd[cmd.index("-o") + 1] = str(work / target.name)
    if compile_cmd[-1] != str(SOURCE) or compile_cmd.count("-MF") != 1:
        raise ValueError("Unexpected HealthLoop compile action")
    compile_cmd[-1] = str(src)
    compile_cmd[compile_cmd.index("-MF") + 1] = str(work / "health.d")
    compile_cmd.extend(["-iquote", str(SOURCE.parent)])
    if (len(archive_cmd) != 9 or Path(archive_cmd[0]).name != "rm" or Path(archive_cmd[4]).name != "llvm-ar"
            or archive_cmd[1:4] != ["-f", str(ARCHIVE), "&&"]
            or archive_cmd[5:8] != ["crsPD", "--format=gnu", str(ARCHIVE)]):
        raise ValueError("Unexpected libhealthloop archive action")
    archive_cmd = archive_cmd[4:]
    archive_cmd[3] = str(work / ARCHIVE.name)
    rebuild.relocate_response(archive_cmd, work / "archive.rsp", {OBJECT: work / OBJECT.name})
    rebuild.relocate_response(link_cmd, work / "link.rsp", {ARCHIVE: work / ARCHIVE.name})
    for cmd in (compile_cmd, archive_cmd, link_cmd):
        subprocess.run(cmd, check=True)
    print(work / TARGET.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_parent", type=Path)
    build(parser.parse_args().output_parent)
