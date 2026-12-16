"""Verify Android Binder caller PIDs against the isolated r2 EventReporter."""

from pathlib import Path
import re
import sys


def verify_events(events, client, root, keystore):
    expected = [f"denied uid=0 pid={root}", f"denied uid=1017 pid={keystore}",
                f"registered uid=1000 pid={client} count=1"]
    calls = [line for line in events if not line.startswith("listeners=")]
    sizes = [line for line in events if line.startswith("listeners=")]
    # The reporting thread samples independently from the Binder thread. Two proxy
    # objects can reference the same remote callback. Both must disappear on death.
    for count in (1, 2):
        if calls != expected + [f"registered uid=1000 pid={client} count={count}"]:
            continue
        pattern = ["listeners=0", "listeners=1"]
        if count == 2:
            pattern += ["listeners=2"]
        if sizes in (pattern + ["listeners=0"], pattern + ["listeners=1", "listeners=0"]):
            if events[0] == events[-1] == "listeners=0":
                return count
    raise ValueError("Unexpected listener registration or cleanup")


def joint_progress(server, child, events, audit, log):
    """Check the r2 connection milestone separately from later crashes and ART."""
    owner = f"caller add netd uid=0 pid={server} allowed=1"
    lookup = f"caller find netd uid=1000 pid={child} allowed=1"
    publish = f"caller add network_management uid=1000 pid={child} allowed=1"
    if (server <= 1 or child <= 1 or server == child or
            [s for s in audit if s.startswith(("caller add netd ", "caller add network_management "))]
            != [owner, publish] or lookup not in audit[audit.index(owner):audit.index(publish)]):
        raise ValueError("Wrong network service owner, lookup or publication order")
    prefix = rf"\S+\s+\S+\s+{server}\s+\d+\s+I CM17Net\s*:\s*"
    if (not any(re.fullmatch(prefix + rf"registered uid=1000 pid={child} count=1", s) for s in events)
            or not any(re.fullmatch(prefix + "listeners=1", s) for s in events)):
        raise ValueError("No live SystemServer listener in EventReporter")
    if any(text in log for text in ("Failed to set Netd unsolicited event listener",
                                    "BOOT FAILURE starting NetworkManagement Service",
                                    "returning null INetd instance")):
        raise ValueError("Framework reported a network management connection error")
    thread = rf"^\S+\s+\S+\s+{child}\s+{child}\s+[VDI] SystemServerTiming:\s+"
    last = -1
    for label in ("StartNetworkManagementService", r"StartNetworkManagementService took to complete: \d+ms",
                  "StartFontManagerService"):
        matches = list(re.finditer(thread + label + "$", log, re.M))
        if len(matches) != 1 or matches[0].start() <= last:
            raise ValueError(f"Missing, duplicate or out-of-order {label}")
        last = matches[0].end()


def verify(prefix, server):
    def lines(suffix):
        return Path(prefix + suffix).read_text().splitlines()

    audit = lines(".binder")
    if [s for s in audit if s.startswith("caller add netd ")] != [
            f"caller add netd uid=0 pid={server} allowed=1"]:
        raise ValueError("Unexpected service owner")
    clients = {}
    for uid in (0, 1017, 2000, 10000, 1000):
        output = lines(f".net-{uid}")
        if uid == 1000:
            pattern = r"registered uid=1000 pid=(\d+) version=18 unsupported=109"
        elif uid in (0, 1017):
            pattern = rf"denied uid={uid} pid=(\d+)"
        else:
            pattern = rf"uid={uid} pid=(\d+) no handle"
        match = re.fullmatch(pattern, output[0]) if output else None
        if not match:
            raise ValueError(f"Invalid Binder response for {uid}")
        pid = int(match[1])
        if pid <= 1 or pid == server or pid in clients.values():
            raise ValueError("Client PID is not independent")
        if output[1:] != ([f"repeated uid=1000 pid={pid}"] if uid == 1000 else []):
            raise ValueError(f"Unexpected response for {uid}")
        allowed = int(uid in (0, 1017, 1000))
        if f"caller find netd uid={uid} pid={pid} allowed={allowed}" not in audit:
            raise ValueError(f"Missing lookup decision for {uid}")
        clients[uid] = pid
    events = []
    for row in lines(".net-events"):
        if row.startswith("---------"):
            continue
        match = re.fullmatch(rf"\S+\s+\S+\s+{server}\s+\d+\s+I CM17Net\s*:\s*(.*)", row)
        if not match:
            raise ValueError("Unrecognized log entry or sender")
        events.append(match[1])
    count = verify_events(events, clients[1000], clients[0], clients[1017])
    print(f"Verified INetd v18 server={server} client={clients[1000]} unsupported=109 "
          f"listeners=0->1->{count}->0")


if __name__ == "__main__":
    if sys.argv[1] == "--joint":
        _, _, prefix, server, child = sys.argv
        joint_progress(int(server), int(child), Path(prefix + ".net-events").read_text().splitlines(),
                       Path(prefix + ".binder").read_text().splitlines(),
                       Path(prefix + ".net-child").read_text(errors="replace"))
        print(f"SystemServer PID {child} registered with PID {server} and entered StartFontManagerService")
    else:
        verify(sys.argv[1], int(sys.argv[2]))
