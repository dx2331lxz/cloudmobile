"""Generate harmless init actions from the r2 triggers and the Zygote scheduling rules."""

from pathlib import Path
import sys

from prepare_rc import commands, init_rc, prepare


def emit(source, output):
    output.mkdir(mode=0o700)
    prepare(source, output, offline_zygote=True)
    hw = source / "etc/init/hw"
    for mode, rc in (("original", init_rc((hw / "init.rc").read_text())),
                     ("offline", (output / "init.rc").read_text())):
        rules = commands(rc)
        start = rules.index("trigger post-fs-data")
        events = rules[start:rules.index("trigger zygote-start") + 1]
        print(f"\non property:cm17.test.schedule={mode}")
        for rule in events:
            action, event = rule.split()
            if action != "trigger" or event not in ("post-fs-data", "load-bpf-programs", "zygote-start"):
                raise ValueError("Unexpected init trigger")
            print(f"    trigger cm17-{mode}-{event}")
        for event in ("post-fs-data", "load-bpf-programs", "zygote-start"):
            print(f"\non cm17-{mode}-{event}\n    mkdir /dev/cm17-{mode}-{event} 0700 root root")
        if mode == "offline":
            print("    start cm17-primary\n    start cm17-secondary")
        else:
            print("    start cm17-original")
    for name, service in (("original", hw / "init.zygote64.rc"),
                          ("primary", output / "init.zygote64.rc"),
                          ("secondary", output / "init.zygote64_32.rc")):
        # No real Zygote, sockets, restart hooks or class start.
        print(f"\nservice cm17-{name} /system/bin/sleep 30\n    disabled\n    oneshot")
        for rule in commands(service.read_text()):
            if rule.split()[0] in ("user", "group", "task_profiles", "priority", "rlimit"):
                print("    " + rule)


if __name__ == "__main__":
    emit(Path(sys.argv[1]), Path(sys.argv[2]))
