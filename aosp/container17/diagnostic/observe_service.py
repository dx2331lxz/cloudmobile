"""Observe exec of one selected child of the isolated Android init."""

from pathlib import Path
import re
import sys
import time


def observe(init, executable):
    composer = "hw/android.hardware.graphics.composer3-service.ranchu"
    allocator = "hw/android.hardware.graphics.allocator-service.minigbm"
    vendor = (composer, allocator, "hw/android.hardware.health-service.example", "hw/android.hardware.power-service.example")
    if executable not in ("odsign", "lmkd", "surfaceflinger", "app_process64", "app_process32",
                          "hw/android.system.suspend-service", "installd", "artd", "cm17-netd-listener", *vendor):
        raise ValueError("Unknown executable")
    proc = Path("/proc") / str(init)
    if init <= 1 or not (proc / "exe").samefile(proc / "root/system/bin/init"):
        raise ValueError("Not the container init")
    children = proc / "task" / str(init) / "children"
    stock = proc / ("root/vendor/bin" if executable in vendor else "root/system/bin") / executable
    if executable == "artd":
        stock = proc / "root/apex/com.android.art/bin/artd"
    previous = set(children.read_text().split())
    deadline = time.monotonic() + (20 if executable == "artd" else 4)
    print("ready", flush=True)
    while time.monotonic() < deadline:
        for child in set(children.read_text().split()) - previous:
            path = Path("/proc") / child
            try:
                if not (path / "exe").samefile(stock):
                    continue
                status = dict(line.split(":", 1) for line in (path / "status").read_text().splitlines())
                stats = (path / "stat").read_text().rsplit(")", 1)[1].split()
            except (FileNotFoundError, ProcessLookupError):
                continue
            if int(status["PPid"]) != init or status["Name"].strip() != stock.name[:15]:
                continue
            print("Pid:", status["NSpid"].split()[-1])
            print("HostPid:", child)
            print("Nice:", stats[16])
            print("StartTicks:", stats[19])
            for field in ("Uid", "Gid", "CapEff", "CapPrm", "CapInh", "CapBnd", "CapAmb", "NoNewPrivs"):
                print(field + ":", status[field].strip())
            return
        time.sleep(0.0005)
    raise TimeoutError(f"No live {executable} executable observed")


def matches_group(status, parent, member, group, observed):
    return (status["PPid"].strip() == str(parent)
            and status["NSpid"].split() == [member, group.rsplit("/pid_", 1)[-1]]
            and observed == f"0::{group}\n")


def priority_sample(member, status, limits, stat, limit=22):
    """Require the group leader after credential and priority changes."""
    stats = stat.rsplit(")", 1)[1].split()
    if (status["Pid"].strip() != member or status["Tgid"].strip() != member
            or not stat.startswith(member + " (") or stats[0] in ("X", "Z")
            or status["Uid"].split() != ["1000"] * 4
            or int(status["CapEff"], 16) & (1 << 23)
            or limit not in (22, 40)
            or not re.search(rf"^Max nice priority[ \t]+{limit}[ \t]+{limit}[ \t]*$", limits, re.MULTILINE)
            or stats[16] != "-2"):
        return None
    return f"{member} {stats[19]} 1000 {stats[16]} {limit} {limit}"


def observe_group(container, parent, evidence=None, limit="22"):
    if not re.fullmatch("[0-9a-f]{64}", container) or parent <= 1:
        raise ValueError("Invalid Docker scope or Zygote")
    scope = f"/system.slice/docker-{container}.scope"
    cgroups = Path("/sys/fs/cgroup")
    proc = Path("/proc") / str(parent)
    if (proc / "cgroup").read_text() != f"0::{scope}\n":
        raise ValueError("Unexpected Zygote group")
    root = cgroups / scope.lstrip("/") / "system/uid_1000"
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline and proc.exists():
        for file in root.glob("pid_*/cgroup.procs"):
            group = "/" + str(file.parent.relative_to(cgroups))
            try:
                for member in file.read_text().split():
                    child = Path("/proc") / member
                    fields = dict(line.split(":", 1) for line in (child / "status").read_text().splitlines())
                    if matches_group(fields, parent, member, group, (child / "cgroup").read_text()):
                        if evidence:
                            limits = (child / "limits").read_text()
                            stat = (child / "stat").read_text()
                            sample = priority_sample(member, fields, limits, stat, int(limit))
                            if not sample:
                                continue
                            Path(evidence).write_text(sample + "\n")
                        print("pid", fields["NSpid"].split()[-1], "host", member, "parent", parent,
                              "group", file.parent.name, "uid", fields["Uid"].split()[0])
                        return
            except (FileNotFoundError, ProcessLookupError):
                continue
        time.sleep(0.003)
    raise TimeoutError("No verified system server cgroup membership")


if __name__ == "__main__":
    if sys.argv[1] == "--group":
        observe_group(sys.argv[2], int(sys.argv[3]), *sys.argv[4:])
    else:
        observe(int(sys.argv[1]), sys.argv[2])
