"""Relink the standalone Binder test against the existing Android 17 product."""

import argparse
from pathlib import Path
import shlex
import subprocess
import tempfile

if __package__:
    from . import rebuild
else:
    import rebuild


LISTENER_LIBS = frozenset({
    "netd_aidl_interface-V18-cpp.so", "netd_event_listener_interface-V1-cpp.so",
    "libbase.so", "libbinder.so", "liblog.so", "libselinux.so", "libutils.so",
    "libc++.so", "libc.so", "libm.so", "libdl.so",
})


def listener_inputs(words, main, reporter, offline_dns=False):
    """Retain r2 link order, but no controller objects, network archives or backends."""
    libs = LISTENER_LIBS
    if offline_dns:
        resolver = rebuild.SOONG / "packages/modules/DnsResolver/libnetd_resolv/android_x86_64_shared_current"
        if [w for w in words if Path(w).name == "libnetd_resolv.so"] != [str(resolver / "libnetd_resolv.so")]:
            raise ValueError("Expected exactly the original x86_64 resolver API")
        libs = libs.union({"libnetd_resolv.so", "libcutils.so"})
    group = ["-Wl,--start-group", "libclang_rt.builtins-x86_64-android.a", "-Wl,--end-group"]
    selected = []
    for word in words:
        if word.startswith(("-", "@")) and word not in group:
            raise ValueError(f"Unexpected netd linker argument {word}")
        if word in (str(main), str(reporter)) or Path(word).name in libs.union(group):
            selected.append(word)
    names = [Path(word).name for word in selected]
    if (selected[:2] != [str(reporter), str(main)] or names[2:5] != group or
            len(names) != 5 + len(libs) or set(names[5:]) != libs):
        raise ValueError("Unexpected r2 listener inputs")
    return selected


def build(parent, keystore=False, apex_config=None, render=False, composer=False, buffer=False, health=False,
          power_hal=False, artd=False, netd_listener=False, offline_dns=None, nas_apex_sessions=False):
    here = Path(__file__).resolve().parent
    if nas_apex_sessions and (not apex_config or any((keystore, render, composer, buffer, health, power_hal,
                                                     artd, netd_listener, offline_dns))):
        raise ValueError("NAS session checks require the standalone APEX reader")
    if offline_dns is not None:
        if any((keystore, apex_config, render, composer, buffer, health, power_hal, artd, netd_listener)):
            raise ValueError("Offline DNS is a separate probe")
        if __package__:
            from .offline_dns import stage_rc, verify_resolver
        else:
            from offline_dns import stage_rc, verify_resolver
        verify_resolver(offline_dns)
        netd_listener = True
    work = Path(tempfile.mkdtemp(prefix="aidl-", dir=parent.resolve()))
    src = rebuild.MANAGER_SRC.with_name("main.cpp")
    obj = rebuild.MANAGER_DIR / "obj" / src.with_suffix(".o")
    target = rebuild.MANAGER
    if netd_listener:
        src = Path("system/netd/server/main.cpp")
        directory = rebuild.SOONG / src.parent / "netd/android_x86_64_cfi"
        obj = directory / "obj" / src.with_suffix(".o")
        target = directory / "unstripped/netd"
    graph = rebuild.OUT / "combined-cloudmobile_x86_64.ninja"
    raw = subprocess.check_output([rebuild.NINJA, "-f", graph, "-t", "commands", "-s",
                                   obj, target], text=True)
    commands = {}
    for line in raw.splitlines():
        args = shlex.split(line)
        if args[0] == "PWD=/proc/self/cwd":
            args.pop(0)
        if Path(args[0]).name != "clang++":
            raise ValueError("Unexpected compiler")
        commands[Path(args[args.index("-o") + 1])] = args
    compile_cmd, link_cmd = commands[obj], commands[target]
    if compile_cmd[-1] != str(src) or len(commands) != 2:
        raise ValueError("Unexpected product commands")
    compile_cmd[-1] = str(here / ("keystore_probe.cpp" if keystore else "binder_aidl.cpp"))
    if artd:
        compile_cmd[-1] = str(here / "artd_probe.cpp")
    if netd_listener:
        netd = Path("packages/modules/Connectivity/staticlibs/netd")
        if (netd / "aidl_api/netd_aidl_interface/18/.hash").read_text().strip() != \
                "c1bb4eac63bf70e3b1fc43f626693deafb43c5b0":
            raise ValueError("Unverified r2 INetd version")
        if any(not {"-flto", "-fsanitize=cfi", "-fsanitize-cfi-cross-dso"}.issubset(cmd)
               for cmd in (compile_cmd, link_cmd)):
            raise ValueError("Expected r2 netd CFI and LTO")
        compile_cmd[-1] = str(here / "netd_listener.cpp")
        if offline_dns is not None:
            compile_cmd.append("-DCM17_OFFLINE_DNS=1")
    if render:
        compile_cmd[-1] = str(here / "render_probe.cpp")
        compile_cmd.extend(["-Iframeworks/native/opengl/include", "-Iexternal/vulkan-headers/include"])
    if buffer:
        compile_cmd[-1] = str(here / "buffer_probe.cpp")
        compile_cmd.extend(["-Iframeworks/native/libs/nativewindow/include", "-Iframeworks/native/libs/arect/include"])
    if composer or health or power_hal:
        probe = "power_hal" if power_hal else "health" if health else "composer"
        compile_cmd[-1] = str(here / f"{probe}_probe.cpp")
        compile_cmd.append("-DBINDER_STABILITY_SUPPORT")
        for kind in ("cpp", "ndk", "platform"):
            compile_cmd.extend(["-isystem", f"frameworks/native/libs/binder/ndk/include_{kind}"])
        graphics = (("graphics/composer", "graphics.composer3-V6"), ("graphics/common", "graphics.common-V7"),
                    ("drm/common", "drm.common-V1"), ("common", "common-V2"))
        modules = (("health", "health-V5"),) if health else graphics
        if power_hal:
            modules = (("power", "power-V7"), ("common/fmq", "common.fmq-V1"), ("common", "common-V2"))
        for path, module in modules:
            directory = rebuild.SOONG / "hardware/interfaces" / path / "aidl"
            headers = directory / f"android.hardware.{module}-ndk-source/gen/include"
            compile_cmd.extend(["-isystem", str(headers)])
    if apex_config:
        import sys
        sys.path.insert(0, str(here.parent.parent))
        from container17.diagnostic.apex_reader import generate
        generate(rebuild.OUT / "target/product/cloudmobile_x86_64", apex_config, work)
        include = rebuild.SOONG / "system/apex/apexd/apex_aidl_interface-cpp-source/gen/include"
        compile_cmd[-1] = str(here / "apex_reader.cpp")
        compile_cmd.extend(["-I", str(include), "-iquote", str(work)])
        if nas_apex_sessions:
            compile_cmd.append("-DCM17_NAS_APEX_SESSIONS=1")
    compile_cmd.extend(["-iquote", str(src.parent)])
    compile_cmd[compile_cmd.index("-o") + 1] = str(work / "main.o")
    compile_cmd[compile_cmd.index("-MF") + 1] = str(work / "main.d")
    subprocess.run(compile_cmd, check=True)
    # The standalone fixture supplies Access and main. The read-only client needs neither object.
    rsp = work / "test.rsp"
    rebuild.relocate_response(link_cmd, rsp, {obj: work / "main.o"})
    words = shlex.split(rsp.read_text())
    if netd_listener:
        words = listener_inputs(words, work / "main.o", obj.with_name("EventReporter.o"),
                                offline_dns=offline_dns is not None)
    else:
        access = str(rebuild.SOURCES[rebuild.MANAGER_SRC])
        if words.count(access) != 1 or words.count(str(obj.with_name("ServiceManager.o"))) != 1:
            raise ValueError("Unexpected servicemanager link inputs")
        words.remove(access)
        if keystore or apex_config or render or composer or buffer or health or power_hal or artd:
            words.remove(str(obj.with_name("ServiceManager.o")))
    if buffer:
        words.append(str(rebuild.OUT / "target/product/cloudmobile_x86_64/system/lib64/libnativewindow.so"))
    if composer or health or power_hal:
        interface = modules[0][1]
        for name in ("libbinder_ndk.so", f"android.hardware.{interface}-ndk.so"):
            words.append(str(rebuild.OUT / "target/product/cloudmobile_x86_64/system/lib64" / name))
    if render:
        # Go through the Android loaders even if the vendor overlay is absent.
        for name in ("libEGL.so", "libGLESv2.so", "libvulkan.so"):
            words.append(str(rebuild.OUT / "target/product/cloudmobile_x86_64/system/lib64" / name))
    if apex_config:
        words.append(str(rebuild.SOONG / "system/apex/apexd/apex_aidl_interface-cpp" /
                         "android_x86_64_shared/apex_aidl_interface-cpp.so"))
    rsp.write_text(shlex.join(words))
    binary = work / ("keystore-probe" if keystore else "binder-aidl")
    if apex_config:
        binary = work / "apex-reader"
    if render:
        binary = work / "cm17-render"
    if composer:
        binary = work / "cm17-composer"
    if buffer:
        binary = work / "cm17-buffer"
    if health:
        binary = work / "cm17-health"
    if power_hal:
        binary = work / "cm17-power"
    if artd:
        binary = work / "cm17-artd"
    if netd_listener:
        binary = work / "cm17-netd-listener"
    if offline_dns is not None:
        binary = work / "cm17-offline-dns"
        stage_rc(work)
    link_cmd[link_cmd.index("-o") + 1] = str(binary)
    subprocess.run(link_cmd, check=True)
    binary.chmod(0o755)
    print(binary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--keystore", action="store_true")
    mode.add_argument("--apex-config", type=Path)
    parser.add_argument("--nas-apex-sessions", action="store_true",
                        help="Allow the offline framework to inspect empty sessions and notify the reader")
    mode.add_argument("--render", action="store_true")
    mode.add_argument("--composer", action="store_true")
    mode.add_argument("--buffer", action="store_true")
    mode.add_argument("--health", action="store_true")
    mode.add_argument("--power-hal", action="store_true")
    mode.add_argument("--artd", action="store_true")
    mode.add_argument("--netd-listener", action="store_true")
    mode.add_argument("--offline-dns", type=Path, metavar="TETHERING_APEX",
                      help="Build only the offline listener plus the stock r2 resolver")
    args = parser.parse_args()
    build(args.parent, args.keystore, args.apex_config, args.render, args.composer, args.buffer, args.health,
          args.power_hal, args.artd, args.netd_listener, args.offline_dns, args.nas_apex_sessions)
