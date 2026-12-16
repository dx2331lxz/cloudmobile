"""Relink diagnostic init, bootstrap libc and servicemanager from a trusted Siso build."""

import argparse
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

OUT = Path("out/container17")
SOONG = OUT / "soong/.intermediates"
LIB = SOONG / "bionic/libc"
CORE = SOONG / "system/core/init"
PROPS = LIB / "system_properties/libsystemproperties/android_x86_64_static_afdo-libc"
LIBC_ARCHIVE = LIB / "libc_common_shared/android_x86_64_static_afdo-libc/libc_common_shared.a"
INIT_ARCHIVE = CORE / "libinit/android_x86_64_static/libinit.a"
LIBC = LIB / "libc/android_x86_64_shared/unstripped/libc.so"
INIT = CORE / "init_second_stage/android_x86_64/unstripped/init"
MANAGER_SRC = Path("frameworks/native/cmds/servicemanager/Access.cpp")
MANAGER_MAIN = MANAGER_SRC.with_name("main.cpp")
MANAGER_DIR = SOONG / MANAGER_SRC.parent / "servicemanager/android_x86_64"
MANAGER = MANAGER_DIR / "unstripped/servicemanager"
MANAGER_SOURCES = {src: MANAGER_DIR / "obj" / src.with_suffix(".o")
                   for src in (MANAGER_SRC, MANAGER_MAIN)}
SOURCES = {
    Path("bionic/libc/system_properties/prop_area.cpp"):
        PROPS / "obj/bionic/libc/system_properties/prop_area.o",
    **{Path(f"system/core/init/{name}.cpp"): INIT_ARCHIVE.parent / f"obj/system/core/init/{name}.o"
       for name in ("init", "mount_namespace", "subcontext", "service", "property_service", "security")},
    **MANAGER_SOURCES,
}
PATCH = Path(__file__).with_name("second-stage.patch").resolve()
NINJA = "prebuilts/build-tools/linux-x86/bin/ninja"


def commands(manager_only, extra=()):
    targets = ([*MANAGER_SOURCES.values(), MANAGER] if manager_only else
               [*SOURCES.values(), LIBC_ARCHIVE, INIT_ARCHIVE, LIBC, INIT, MANAGER])
    targets.extend(extra)
    graph = OUT / "combined-cloudmobile_x86_64.ninja"
    raw = subprocess.check_output([NINJA, "-f", graph, "-t", "commands", "-s", *targets], text=True)
    result = {}
    for line in raw.splitlines():
        args = shlex.split(line)
        if args[0] == "PWD=/proc/self/cwd":
            args.pop(0)
        if "-o" in args:
            target = Path(args[args.index("-o") + 1])
        elif args[1] == "-f" and args[3] == "&&":
            target = Path(args[2])
        else:
            raise ValueError("Unexpected Soong command")
        result[target] = args
    if set(result) != set(targets):
        raise ValueError("Unexpected Ninja target set")
    return result


def relocate_response(args, dest, replacements):
    # Siso leaves the original response files next to the built targets.
    index, = [i for i, arg in enumerate(args) if arg.startswith("@")]
    words = Path(args[index][1:]).read_text().split()
    for old, new in replacements.items():
        if words.count(str(old)) != 1:
            raise ValueError(f"Expected one {old} in {args[index]}")
        words[words.index(str(old))] = str(new)
    dest.write_text(shlex.join(words))
    args[index] = "@" + str(dest)


def check_modes(platform_services, power_install, composer, minigbm, health=False, power_hal=False, supervision=False,
                artd=False, netd_listener=False, joint_netd=False, offline_dns=False, nas_offline=False,
                gatekeeper=False, boot_apps=False):
    """Only the complete combination enables joint display tracing."""
    if boot_apps and not (gatekeeper and nas_offline):
        raise ValueError("Boot app queries require the NAS Gatekeeper fixture")
    if gatekeeper and not nas_offline:
        raise ValueError("Gatekeeper requires the offline NAS fixture")
    if nas_offline and (not joint_netd or offline_dns):
        raise ValueError("NAS offline requires joint netd and excludes standalone DNS")
    if offline_dns and any((platform_services, power_install, composer, minigbm, health, power_hal,
                            supervision, artd, netd_listener, joint_netd)):
        raise ValueError("Offline DNS requires a standalone manager")
    if joint_netd and (not artd or netd_listener):
        raise ValueError("The joint listener requires the complete ART fixture")
    if netd_listener and any((platform_services, power_install, composer, minigbm, health, power_hal,
                              supervision, artd)):
        raise ValueError("The offline network listener is a standalone test")
    if minigbm and not composer:
        raise ValueError("Minigbm requires the composer fixture")
    if power_install and not platform_services:
        raise ValueError("Power and installer fixture requires the pinned platform services")
    if composer and platform_services and not (power_install and minigbm):
        raise ValueError("Joint display requires both complete fixtures")
    if artd and not supervision:
        raise ValueError("ART service requires the joint supervision fixture")
    if supervision and not power_hal:
        raise ValueError("Supervision requires the Power HAL fixture")
    if power_hal and not health:
        raise ValueError("Power HAL requires the joint Health fixture")
    if health and not (composer and platform_services):
        raise ValueError("Health requires joint display")
    return composer and platform_services


def build(work, reuse_bootstrap=None, platform_services=False, power_install=False, composer=False,
          minigbm=False, health=False, power_hal=False, supervision=False, artd=False, netd_listener=False,
          joint_netd=False, offline_dns=False, nas_offline=False, gatekeeper=False, boot_apps=False):
    joint = check_modes(platform_services, power_install, composer, minigbm, health, power_hal, supervision, artd,
                        netd_listener, joint_netd, offline_dns, nas_offline, gatekeeper, boot_apps)
    if any(c.isspace() for c in str(work)):
        raise ValueError("Use a build directory without spaces")
    for src in [*SOURCES, MANAGER_SRC.with_name("Access.h"), MANAGER_SRC.with_name("ServiceManager.h")]:
        (work / src.parent).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, work / src)
    subprocess.run(["patch", "--batch", "--fuzz=0", "-p1", "-i", PATCH], cwd=work, check=True)
    policy = work / MANAGER_SRC.parent / "service_policy.h"
    shutil.copyfile(PATCH.with_name("service_policy.h"), policy)
    extra = {}
    if offline_dns or nas_offline:
        if __package__:
            from .offline_dns import stage_manager
        else:
            from offline_dns import stage_manager
        manager = MANAGER_SRC.with_name("ServiceManager.cpp")
        stage_manager(work, manager, MANAGER_SRC, nas_offline=nas_offline, gatekeeper=gatekeeper,
                      boot_apps=boot_apps)
        if gatekeeper:
            policy.write_text("#define CM17_GATEKEEPER 1\n" + policy.read_text())
        if nas_offline:
            policy.write_text("#define CM17_NAS_OFFLINE 1\n" + policy.read_text())
        extra[manager] = MANAGER_DIR / "obj" / manager.with_suffix(".o")
        policy.write_text("#define CM17_OFFLINE_DNS 1\n" + policy.read_text())
    if netd_listener or joint_netd or offline_dns:
        rules = Path("system/sepolicy/private/netd.te").read_text().splitlines()
        if rules.count("add_service(netd, netd_service)") != 1:
            raise ValueError("Unexpected r2 netd policy")
        policy.write_text("#define CM17_NETD_LISTENER 1\n" + policy.read_text())
    if joint:
        policy.write_text("#define CM17_JOINT_DISPLAY 1\n" + policy.read_text())
    if artd:
        ids = Path("system/core/libcutils/include/private/android_filesystem_config.h").read_text().splitlines()
        rules = Path("system/sepolicy/private/artd.te").read_text().splitlines()
        if ([s.split()[2] for s in ids if s.startswith("#define AID_ARTD ")] != ["1082"]
                or rules.count("add_service(artd, artd_service)") != 1):
            raise ValueError("Unexpected r2 ART service policy")
        policy.write_text("#define CM17_ARTD 1\n" + policy.read_text())
    if supervision:
        policy.write_text("#define CM17_SUPERVISION 1\n" + policy.read_text())
    if power_hal:
        policy.write_text("#define CM17_POWER_HAL 1\n" + policy.read_text())
    if health:
        rules = Path("system/sepolicy/private/system_server.te").read_text().splitlines()
        if rules.count("add_service(system_server, batteryproperties_service)") != 1:
            raise ValueError("Unexpected batteryproperties policy")
        policy.write_text("#define CM17_HEALTH 1\n" + policy.read_text())
    if composer:
        policy.write_text("#define CM17_COMPOSER 1\n" + policy.read_text())
    if minigbm:
        policy.write_text("#define CM17_MINIGBM 1\n" + policy.read_text())
    if platform_services:
        from platform_services import generate
        generate(OUT, policy.with_name("platform_services.inc"))
        policy.write_text("#define CM17_PLATFORM_SERVICES 1\n" + policy.read_text())
        if power_install:
            policy.write_text("#define CM17_POWER_INSTALL 1\n" + policy.read_text())
    if reuse_bootstrap:
        # Reject a stale bootstrap if any input patched by this script changed.
        for src in SOURCES.keys() - MANAGER_SOURCES.keys():
            if (work / src).read_bytes() != (reuse_bootstrap / src).read_bytes():
                raise ValueError(f"Bootstrap source changed: {src}")
        for name in ("init", "libc.so"):
            shutil.copy2(reuse_bootstrap / name, work / name)
    actions = commands(bool(reuse_bootstrap), extra.values())
    sources = (MANAGER_SOURCES if reuse_bootstrap else SOURCES) | extra
    for src, obj in sources.items():
        cmd = actions[obj]
        if cmd[-1] != str(src) or Path(cmd[0]).name != "clang++":
            raise ValueError(f"Unexpected compiler action for {src}")
        cmd[-1] = str(work / src)
        cmd[cmd.index("-MF") + 1] = str(work / (obj.name + ".d"))
        cmd[cmd.index("-o") + 1] = str(work / obj.name)
        cmd.extend(["-iquote", str(src.parent)])
        subprocess.run(cmd, check=True)

    archives = [] if reuse_bootstrap else [(LIBC_ARCHIVE, LIBC), (INIT_ARCHIVE, INIT)]
    for archive, _ in archives:
        command = actions[archive][4:]  # Discard Ninja's removal of the original archive.
        response = work / (archive.name + ".rsp")
        relocate_response(command, response, {obj: work / obj.name for obj in SOURCES.values()
                                             if obj.is_relative_to(LIB if archive == LIBC_ARCHIVE else CORE)})
        while command:
            split = command.index("&&") if "&&" in command else len(command)
            args, command = command[:split], command[split + 1:]
            if Path(args[0]).name != "llvm-ar" or args[3] != str(archive):
                raise ValueError("Unexpected archiver action")
            args[3] = str(work / archive.name)
            subprocess.run(args, check=True)
    links = [(binary, {archive: work / archive.name}) for archive, binary in archives]
    links.append((MANAGER, {obj: work / obj.name for obj in (MANAGER_SOURCES | extra).values()}))
    for binary, replacements in links:
        cmd = actions[binary]
        if Path(cmd[0]).name != "clang++":
            raise ValueError("Unexpected linker action")
        relocate_response(cmd, work / (binary.name + ".rsp"), replacements)
        cmd[cmd.index("-o") + 1] = str(work / binary.name)
        subprocess.run(cmd, check=True)
        (work / binary.name).chmod(0o755)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_parent", type=Path)
    parser.add_argument("--platform-services", action="store_true",
                        help="Enable the pinned r2 SystemServer names in this isolated manager only")
    parser.add_argument("--power-install", action="store_true",
                        help="Add the four approved system_suspend and installd registrations")
    parser.add_argument("--composer", action="store_true",
                        help="Allow UID 1000 to register only the default Composer 3 instance in addition")
    parser.add_argument("--minigbm", action="store_true",
                        help="Allow UID 1000 to register the default allocator in the composer fixture")
    parser.add_argument("--health", action="store_true",
                        help="Add the default Health HAL and batteryproperties to the joint fixture")
    parser.add_argument("--power-hal", action="store_true",
                        help="Add only the default Power HAL registration by the stock nobody UID")
    parser.add_argument("--supervision", action="store_true",
                        help="Permit only the separately approved supervision registration by UID 1000")
    parser.add_argument("--artd", action="store_true", help="Permit UID 1082 to register only the normal artd")
    parser.add_argument("--netd-listener", action="store_true", help="Standalone offline listener fixture only")
    parser.add_argument("--joint-netd", action="store_true", help="Add the offline listener to the ART fixture")
    parser.add_argument("--offline-dns", action="store_true", help="Standalone netd listener and r2 DNS only")
    parser.add_argument("--nas-offline", action="store_true",
                        help="Add DNS, boot animation, idmap and software audio to the joint netd test")
    parser.add_argument("--gatekeeper", action="store_true",
                        help="Enable the r2 software Gatekeeper and gatekeeperd in the NAS fixture")
    parser.add_argument("--boot-apps", action="store_true",
                        help="Audit and allow limited queries by verified offline boot packages")
    parser.add_argument("--reuse-bootstrap", type=Path,
                        help="Reuse a trusted prior diagnostic from this exact build tree")
    args = parser.parse_args()
    if not (OUT / "target/product/cloudmobile_x86_64/system.img").is_file():
        parser.error("Run in the verified CloudMobile Android 17 build tree after a full build")
    directory = Path(tempfile.mkdtemp(prefix="diagnostic-", dir=args.output_parent.resolve()))
    print(directory, flush=True)
    build(directory, args.reuse_bootstrap, args.platform_services, args.power_install, args.composer,
          args.minigbm, args.health, args.power_hal, args.supervision, args.artd, args.netd_listener,
          args.joint_netd, args.offline_dns, args.nas_offline, args.gatekeeper, args.boot_apps)
    print("Reused init and bootstrap libc, rebuilt servicemanager" if args.reuse_bootstrap
          else "Built diagnostic init, bootstrap libc and servicemanager", flush=True)
