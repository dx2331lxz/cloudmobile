"""Check the CLAT milestone separately from subsequent SystemServer and ART failures."""

from pathlib import Path
import re
import sys
import time

if __package__:
    from .metadata_evidence import check_mapping
else:
    from metadata_evidence import check_mapping


def verify_registration(child, rows):
    if child <= 1:
        raise ValueError("Invalid SystemServer PID")
    thread = re.compile(rf"^\S+\s+\S+\s+{child}\s+{child}\s+")
    log = [thread.sub("", row) for row in rows if thread.match(row)]
    start = "D SystemServerTiming: StartNetworkStatsService"
    marker = "W jniClatCoordinator: CM17 offline CLAT unavailable: validation failed, 11 methods disabled"
    if log.count(start) != 1 or log.count(marker) != 1:
        raise ValueError("Missing or repeated network stats start or offline CLAT registration")
    messages = [s for s in log[log.index(start):log.index(marker)] if s.startswith("E jniClatCoordinator: ")]
    clatd = "/apex/com.android.tethering/bin/for-system/clatd"
    for prefix in (f"'{clatd}' mode is ", f"context of '{clatd}' is ",
                   "bpf_obj_get '/sys/fs/bpf/net_shared/prog_clatd_",
                   "bpf_obj_get '/sys/fs/bpf/net_shared/map_clatd_"):
        if not any(s.startswith("E jniClatCoordinator: " + prefix) for s in messages):
            raise ValueError(f"Missing original CLAT diagnostic: {prefix}")
    return len(messages)


def check_libraries(host, fixture, child, audit, *, proc_root=Path("/proc")):
    # Start Python before publication. J15 had only 52 ms from listener
    # registration to removal, shorter than a shell poll plus interpreter startup.
    event = f"caller add network_management uid=1000 pid={child} allowed=1"
    deadline = time.monotonic() + 125
    pending = ""
    with audit.open() as stream:
        while True:
            if not (proc_root / str(host)).is_dir():
                raise ProcessLookupError(host)
            if time.monotonic() >= deadline:
                raise TimeoutError(event)
            pending += stream.read()
            rows = pending.split("\n")
            pending = rows.pop()
            if event in rows:
                break
            time.sleep(0.002)

    path = Path("/apex/com.android.tethering/lib64")
    check_mapping(host, path / "libservice-connectivity.so", fixture / "clat/libservice-connectivity.so", wait=True)
    check_mapping(host, path / "libnetworkstats.so", fixture / path.relative_to("/") / "libnetworkstats.so", wait=True)


if __name__ == "__main__" and sys.argv[1] == "--maps":
    check_libraries(int(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5]))
elif __name__ == "__main__":
    pid, path = sys.argv[1:]
    count = verify_registration(int(pid), Path(path).read_text(errors="replace").splitlines())
    print(f"PID {pid} retained {count} CLAT errors and registered 11 unavailable methods")
