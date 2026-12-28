"""Relink one temporary 64-bit libandroid_runtime from a trusted r2 build."""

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


SOURCE = Path("frameworks/base/core/jni/com_android_internal_os_Zygote.cpp")
SOURCE_SHA256 = "e2ea0007378fb60dedffe8bf0c7814bf7f28c6861e79e97779df3f111a1a8f91"
MODULE = rebuild.SOONG / SOURCE.parent / "libandroid_runtime/android_x86_64_shared"
OBJECT = MODULE / "obj" / SOURCE.with_suffix(".o")
DEBUG = SOURCE.with_name("android_os_Debug.cpp")
DEBUG_SHA256 = "0b94a870a1b8dea99d64b31a8501dc9c1bf0c88592691c63db291232fd5c81f0"
DEBUG_OBJECT = MODULE / "obj" / DEBUG.with_suffix(".o")
TARGET = MODULE / "unstripped/libandroid_runtime.so"


def app_labels(source):
    """Only tolerate two absent labels in the isolated, user-0 NAS fixture."""
    ce = '  if (getfilecon(internalCePath, &dataUserdirContext) < 0) {'
    misc = '  if (getfilecon("/data/misc", &dataFileContext) < 0) {'
    after = '\n  // We set the label AFTER everything is done, as we are applying'
    if any(source.count(marker) != 1 for marker in (ce, misc, after)):
        raise ValueError("Unexpected isolateAppData label handling")
    source = source.replace(ce, '''  const int ceLabel = getfilecon(internalCePath, &dataUserdirContext);
  const bool missingLabels = ceLabel < 0 && errno == ENODATA &&
          uid >= AID_APP_START && uid <= AID_APP_END &&
          GetBoolProperty("ro.cm17.offline_app_labels", false) &&
          GetBoolProperty("ro.cm17.offline_system_server", false) &&
          GetBoolProperty("ro.debuggable", false) &&
          android::base::GetProperty("ro.build.type", "") == "userdebug" &&
          android::base::GetProperty("ro.product.name", "") == "cloudmobile_x86_64" &&
          access("/.dockerenv", F_OK) == 0 && is_selinux_enabled() == 0;
  if (ceLabel < 0 && !missingLabels) {''')
    source = source.replace(misc, '''  const int miscLabel = getfilecon("/data/misc", &dataFileContext);
  if (missingLabels ? !(miscLabel < 0 && errno == ENODATA) : miscLabel < 0) {''')
    return source.replace(after, '''
  if (missingLabels) {
    ALOGI("CM17 private app mounts complete without SELinux labels uid=%u", uid);
    return;
  }
''' + after)


NAS_SYSTEM = """getuid() == 1000 &&
            access("/.dockerenv", F_OK) == 0 &&
            android::base::GetProperty("ro.build.type", "") == "userdebug" &&
            android::base::GetProperty("ro.product.name", "") == "cloudmobile_x86_64" &&
            android::base::GetProperty("ro.debuggable", "") == "1" &&
            android::base::GetProperty("ro.cm17.offline_system_server", "") == "1" """


def shell_vm_capability(source):
    """Skip only an absent SYS_NICE bit for the disposable shell VM path."""
    block = """    if (MatchGid(env, gids, gid, AID_VIRTUALMACHINE)) {
        capabilities |= (1LL << CAP_SYS_NICE);
    }
"""
    if source.count(block) != 1:
        raise ValueError("Unexpected virtual machine capability handling")
    replacement = """    if (MatchGid(env, gids, gid, AID_VIRTUALMACHINE) &&
            !(uid == AID_SHELL && gid == AID_SHELL &&
              android::base::GetProperty("ro.product.name", "") == "cloudmobile_x86_64" &&
              android::base::GetProperty("ro.build.type", "") == "userdebug" &&
              android::base::GetProperty("ro.debuggable", "") == "1" &&
              android::base::GetProperty("ro.cm17.blank_ce", "") == "1" &&
              android::base::GetProperty("ro.cm17.offline_system_server", "") == "1" &&
              access("/.dockerenv", F_OK) == 0 && is_selinux_enabled() == 0 &&
              prctl(PR_CAPBSET_READ, CAP_SYS_NICE, 0, 0, 0) == 0)) {
        capabilities |= (1LL << CAP_SYS_NICE);
    }
"""
    return source.replace(block, replacement)


def gpu_memory(source):
    """Return r2's unknown GPU memory value only for a missing map in the software fixture."""
    start = """static jlong android_os_Debug_getGpuTotalUsageKb(JNIEnv* env, jobject clazz) {
    jlong sizeKb = -1;
    uint64_t size;

"""
    read = "    if (meminfo::ReadGpuTotalUsageKb(&size)) {"
    if source.count(start + read) != 1:
        raise ValueError("Expected the r2 total GPU memory read")
    return source.replace(start + read, start + """    if (""" + NAS_SYSTEM + """&&
            android::base::GetProperty("ro.hardware.vulkan", "") == "pastel" &&
            access("/sys/fs/bpf/map_gpuMem_gpu_mem_total_map", F_OK) == -1 && errno == ENOENT) {
        ALOGW("CM17 GPU memory statistics unavailable: missing map");
        return sizeKb;
    }
""" + read)


def vmap_stack(source):
    """Use the measured kernel setting only for ENOENT in the NAS SystemServer."""
    load = "        const status_t result = android::kernelconfigs::LoadKernelConfigs(&configs);\n"
    check = '        CHECK(result == OK) << "Kernel configs could not be fetched. b/151092221";'
    if source.count(load + check) != 1:
        raise ValueError("Expected the r2 isVmapStack config check")
    return source.replace(load + check, load + "        if (result == -ENOENT && configs.empty() && "
                          + NAS_SYSTEM.rstrip() + """) {
            const auto value = android::base::GetProperty("ro.cm17.vmap_stack", "");
            if (value == "y" || value == "n") {
                ALOGW("CM17 using measured VMAP_STACK=%s for missing kernel config", value.c_str());
                cfg_state = value == "y" ? CONFIG_SET : CONFIG_UNSET;
                return cfg_state == CONFIG_SET;
            }
        }
""" + check)


def build(parent, *, nas_app_labels=False, nas_vmap_stack=False, nas_gpu_memory=False):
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
    src.write_text(shell_vm_capability(src.read_text()))
    if nas_app_labels:
        src.write_text(app_labels(src.read_text()))
    objects = {OBJECT: SOURCE}
    if nas_vmap_stack or nas_gpu_memory:
        raw = DEBUG.read_bytes()
        if DEBUG.is_symlink() or hashlib.sha256(raw).hexdigest() != DEBUG_SHA256:
            raise ValueError("Unexpected r2 Debug source")
        text = raw.decode()
        if nas_vmap_stack:
            text = vmap_stack(text)
        (work / DEBUG.name).write_text(gpu_memory(text) if nas_gpu_memory else text)
        objects[DEBUG_OBJECT] = DEBUG
    graph = rebuild.OUT / "combined-cloudmobile_x86_64.ninja"
    raw = subprocess.check_output([rebuild.NINJA, "-f", graph, "-t", "commands", "-s",
                                   *objects, TARGET], text=True)
    (work / "actions").write_text(raw)
    commands = {}
    for line in raw.splitlines():
        cmd = shlex.split(line.removeprefix("PWD=/proc/self/cwd "))
        if (Path(cmd[0]).name != "clang++" or cmd.count("-o") != 1
                or cmd[-1] == "-o" or "&&" in cmd):
            raise ValueError("Unexpected runtime action")
        target = Path(cmd[cmd.index("-o")+1])
        if target in commands or target not in (*objects, TARGET):
            raise ValueError(f"Unexpected action for {target}")
        cmd[cmd.index("-o")+1] = str(work / target.name)
        commands[target] = cmd
    if commands.keys() != {*objects, TARGET}:
        raise ValueError("Incomplete runtime actions")
    link_cmd = commands[TARGET]
    rebuild.relocate_response(link_cmd, work / "link.rsp", {obj: work / obj.name for obj in objects})
    for obj, original in objects.items():
        cmd = commands[obj]
        if cmd[-1] != str(original) or cmd.count("-MF") != 1:
            raise ValueError(f"Unexpected compile action for {original}")
        cmd[-1] = str(work / original.name)
        cmd[cmd.index("-MF")+1] = str(work / (original.stem + ".d"))
        cmd.extend(["-iquote", str(original.parent)])
        subprocess.run(cmd, check=True)
    subprocess.run(link_cmd, check=True)
    print(work / TARGET.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_parent", type=Path)
    parser.add_argument("--nas-app-labels", action="store_true")
    parser.add_argument("--nas-vmap-stack", action="store_true")
    parser.add_argument("--nas-gpu-memory", action="store_true")
    args = parser.parse_args()
    build(args.output_parent, nas_app_labels=args.nas_app_labels, nas_vmap_stack=args.nas_vmap_stack,
          nas_gpu_memory=args.nas_gpu_memory)
