"""Prepare RC overlays for the offline, read-only userdebug container."""

import argparse
from pathlib import Path


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected Android 17 startup rule: {old!r}")
    return text.replace(old, new)


def init_rc(stock):
    # Keep Android's original class, storage, framework and boot-completion triggers.
    # Docker owns device discovery, kernel settings, resource limits and the mount namespace.
    start = stock.index("# Cgroups are mounted right before early-init")
    end = stock.index("# Healthd can trigger a full boot", start)
    early = stock[start:end]
    for marker in ("start ueventd", "exec_start apexd-bootstrap", "perform_apex_config",
                   "mount binder binder /dev/binderfs stats=global", "start servicemanager"):
        if early.count("    " + marker + "\n") != 1:
            raise ValueError(f"Unexpected early-init layout: {marker}")
    dirs = early[early.index("    mkdir /mnt/secure "):early.index("    write /proc/sys/kernel/panic_on_oops")]
    if any(line.strip() and not line.strip().startswith(("#", "mkdir ", "symlink ")) for line in dirs.splitlines()):
        raise ValueError("Unexpected command among Android storage directories")
    profile = """# Docker supplies /dev, /tmp and the verified, pre-expanded /apex.
on early-init
    setrlimit nofile 32768 524288
    perform_apex_config
    mkdir /dev/sys 0755 system system
    mkdir /dev/sys/fs 0755 system system
    mkdir /dev/sys/block 0755 system system
    mkdir /dev/block 0755 root root
    mkdir /dev/fscklogs 0770 root system
    mkdir /dev/socket/ot-daemon 0770 thread_network thread_network

on init
    export DOWNLOAD_CACHE /data/cache
    mkdir /data/cache 0770 system cache
    # The stock daemon otherwise tries to retain SYSLOG and AUDIT_CONTROL.
    setprop ro.logd.kernel false
    setprop ro.logd.auditd false
    start logd
    exec - root root -- /system/bin/sh /dev/cm17-probe properties
    start servicemanager
    wait_for_prop servicemanager.ready true
    exec - shell shell -- /system/bin/sh /dev/cm17-probe unprivileged
    exec - root root -- /system/bin/sh /dev/cm17-probe manager
"""
    rc = stock[:start] + profile + dirs + stock[end:]
    # The fixed APEX set is already visible to perform_apex_config in this namespace.
    # No loop devices, staged sessions or rollback snapshots in this diagnostic.
    for line in ('setprop apexd.status ""', "restart apexd", "wait_for_prop apexd.status activated",
                 "exec_start apexd-snapshotde"):
        rc = replace_once(rc, "    " + line + "\n", "")
    # Leave the host's kernel knobs and procfs ownership alone.
    retained = []
    for line in rc.splitlines(keepends=True):
        words = line.split()
        if words and words[0] in {"chmod", "chown", "write", "mkdir", "restorecon", "mount"}:
            if any(word.startswith(("/proc/", "/sys/")) for word in words[1:]):
                continue
        retained.append(line)
    return "".join(retained)


def logd_rc(stock):
    # Keep the user-space sockets and restart handling. The private /dev/kmsg
    # sink is a regular file. Never ask the host to change its audit rate.
    for line in ("file /proc/kmsg r", "capabilities SYSLOG AUDIT_CONTROL"):
        stock = replace_once(stock, "    " + line + "\n", "")
    stock = replace_once(stock, """# Limit SELinux denial generation, defaulting to 5/second
service logd-auditctl /system/bin/auditctl -r ${persist.logd.audit.rate:-5}
    oneshot
    disabled
    user logd
    group logd
    capabilities AUDIT_CONTROL

""", "")
    for trigger in ("sys.boot_completed=1", "persist.logd.audit.rate=*"):
        stock = replace_once(stock, f"\non property:{trigger}\n    start logd-auditctl\n", "")
    if any(word in stock for word in ("auditctl", "AUDIT_CONTROL", "SYSLOG", "/proc/kmsg")):
        raise ValueError("Unexpected kernel logging or audit rule in logd.rc")
    return stock


def odsign_rc(stock):
    commands = [line.partition("#")[0].strip() for line in stock.splitlines()]
    if list(filter(None, commands)) != ["service odsign /system/bin/odsign", "class core", "user root",
                                       "group system", "disabled", "capabilities SYS_NICE"]:
        raise ValueError("Unexpected odsign service or capability declaration")
    # An explicit empty list drops all capabilities. Omitting the directive would inherit root's.
    return replace_once(stock, "    capabilities SYS_NICE\n", "    capabilities\n")


def commands(text):
    return [line for raw in text.splitlines() if (line := raw.partition("#")[0].strip())]


def service_caps(stock, name):
    if name == "lmkd":
        uid, hook = "lmkd", "critical"
        original, reduced = " DAC_OVERRIDE KILL IPC_LOCK SYS_NICE SYS_RESOURCE", " DAC_OVERRIDE KILL"
    elif name == "surfaceflinger":
        uid, hook = "system", "onrestart restart --only-if-running zygote"
        original, reduced = " SYS_NICE", ""
    else:
        raise ValueError("Unknown isolated service")
    rules = commands(stock)
    if ([r for r in rules if r.startswith("service ")] != [f"service {name} /system/bin/{name}"]
            or [r for r in rules if r.startswith("user ")] != [f"user {uid}"]
            or [r for r in rules if r.split()[0] == "capabilities"] != ["capabilities" + original]
            or rules.count(hook) != 1):
        raise ValueError(f"Unexpected {name} service declaration")
    return replace_once(stock, f"    capabilities{original}\n", f"    capabilities{reduced}\n")


def offline_triggers(stock):
    rules = commands(stock)
    expected = ["trigger post-fs-data", "trigger load-bpf-programs", "trigger zygote-start"]
    start = rules.index(expected[0])
    if (rules[start:start+3] != expected or any(rules.count(rule) != 1 for rule in expected)
            or any("bpf.progs_loaded" in rule or rule.endswith((" netd", " netd1shot", " bpfloader"))
                   for rule in rules)):
        raise ValueError("Unexpected network or Zygote sequence")
    for rule in ("on zygote-start", "wait_for_prop odsign.verification.done 1", "start zygote",
                 "on zygote-start && property:ro.zygote=zygote64_32", "start zygote_secondary"):
        if rules.count(rule) != 1 or rules.index(rule) <= start:
            raise ValueError("Unexpected Zygote actions")
        start = rules.index(rule)
    return replace_once(stock, "    trigger load-bpf-programs\n", "")


def zygote_rc(stock, secondary):
    rules = commands(stock)
    primary = ("service zygote /system/bin/app_process64 -Xzygote /system/bin --zygote "
               "--start-system-server --socket-name=zygote")
    other = ("service zygote_secondary /system/bin/app_process32 -Xzygote /system/bin --zygote "
             "--socket-name=zygote_secondary --enable-lazy-preload")
    if ([r for r in rules if r.startswith("service ")] != [other if secondary else primary]
            or [r for r in rules if r.startswith("priority ")] != ["priority -20"]
            or [r for r in rules if "netd" in r.split()] != ([] if secondary else ["onrestart restart netd"])):
        raise ValueError("Unexpected Zygote service, priority or restart action")
    if not secondary:
        # r2 Service::Restart also starts a stopped service. Keep offline netd stopped.
        stock = replace_once(stock, "    onrestart restart netd\n",
                             "    onrestart restart --only-if-running netd\n")
    return replace_once(stock, "    priority -20\n", "")


def user_storage(stock):
    # Match only the stock user-0 directories and default view, never an entire init trigger.
    dirs = ("", "/0", "/0/self", "/0/emulated", "/0/emulated/0")
    expected = [f"mkdir /mnt/user{d} 0755 root root" for d in dirs]
    expected += ["mount none /mnt/user/0 /storage bind rec", "mount none none /storage slave rec"]
    selected = [rule for rule in commands(stock) if rule in expected]
    if selected != expected:
        raise ValueError("Unexpected default user storage layout")
    return "".join(f"    {rule}\n" for rule in selected)


def isolated_service(system, work, name):
    source = system / "etc/init"
    if name == "zygote-pair":
        layout = user_storage((source / "hw/init.rc").read_text())
        for role in ("zygote", "zygote_secondary"):
            isolated_service(system, work, role)
        with (work / "hw/init.rc").open("a") as stream:
            stream.write("\non init\n" + layout)
        return
    if name in ("zygote", "zygote_secondary"):
        secondary = name == "zygote_secondary"
        rc = "init.zygote64_32.rc" if secondary else "init.zygote64.rc"
        text = zygote_rc((source / "hw" / rc).read_text(), secondary)
        # Each selected service gets its own RC. Never pull in a second definition by import.
        if secondary:
            text = replace_once(text, "import /system/etc/init/hw/init.zygote64.rc\n", "")
    else:
        text = service_caps((source / f"{name}.rc").read_text(), name)
    target = work / f"{name}.rc"
    with target.open("x") as stream:
        stream.write(text)
    target.chmod(0o644)


def prepare(system, work, odsign_only=False, offline_zygote=False):
    source = system / "etc/init"
    if odsign_only:
        target = work / "odsign.rc"
        with target.open("x") as stream:
            stream.write(odsign_rc((source / target.name).read_text()))
        target.chmod(0o644)
        return
    overlays = {
        "init.rc": init_rc((source / "hw/init.rc").read_text()),
        "logd.rc": logd_rc((source / "logd.rc").read_text()),
        "keystore2.rc": (source / "keystore2.rc").read_text(),
    }
    # Inherit Docker's bounded memlock limit.
    overlays["keystore2.rc"] = replace_once(overlays["keystore2.rc"], "    rlimit memlock unlimited unlimited\n", "")
    if offline_zygote:
        overlays["init.rc"] = offline_triggers(overlays["init.rc"])
        for name, secondary in (("init.zygote64.rc", False), ("init.zygote64_32.rc", True)):
            overlays[name] = zygote_rc((source / "hw" / name).read_text(), secondary)
    for filename, text in overlays.items():
        with (work / filename).open("x") as stream:
            stream.write(text)
        (work / filename).chmod(0o644)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system", type=Path)
    parser.add_argument("directory", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--odsign-only", action="store_true")
    mode.add_argument("--offline-zygote", action="store_true")
    mode.add_argument("--isolated-service",
                      choices=["lmkd", "surfaceflinger", "zygote", "zygote_secondary", "zygote-pair"])
    options = parser.parse_args()
    if options.isolated_service:
        isolated_service(options.system, options.directory, options.isolated_service)
    else:
        prepare(options.system, options.directory, options.odsign_only, options.offline_zygote)
