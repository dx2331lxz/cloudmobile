"""Supply just the r2 quarterly version record to the offline network libraries."""

import hashlib
from pathlib import Path
import re
import sys


# Verified against both the pinned Connectivity source and the system partition.
STOCK = "ff0c6871ab0a2e89eab60c56ba691d19cd5b3897a1bfcbd5bed219ef4550aaa7"
COMMENT = "b88b365b812ae8ffb647fabaafe3e16ecb7b7c7526a245f1e10d7a1498d8f23c"


def check_version(path):
    if path.is_symlink() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != COMMENT:
        raise ValueError("Expected only the original r2 netbpfload.rc version comment")


def prepare(source, target):
    if source.is_symlink() or not source.is_file():
        raise ValueError("Missing stock netbpfload.rc")
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != STOCK:
        raise ValueError("Unexpected r2 netbpfload.rc digest")
    line = data.splitlines(keepends=True)[0]
    if not line.startswith(b"# ") or hashlib.sha256(line).hexdigest() != COMMENT:
        raise ValueError("Invalid version comment")
    with target.open("xb") as output:
        output.write(line)
    target.chmod(0o444)
    check_version(target)


def check_offline_maps(child, rows):
    """Check the original process, without assuming L4S or a CLAT instance was needed."""
    entry = re.compile(rf"\S+\s+\S+\s+{child}\s+\d+ I CM17Maps\s*: TestBpfMap (\w+) (new|shared)")
    opened = set()
    shared = set()
    for line in rows:
        match = entry.fullmatch(line)
        if not match:
            continue
        name, state = match.groups()
        if (name in opened) != (state == "shared"):
            raise ValueError(f"Inconsistent offline table lifetime for {name}")
        if state == "shared":
            shared.add(name)
        opened.add(name)
    required = {"configuration_map", "cookie_tag_map", "stats_map_A", "stats_map_B",
                "uid_counterset_map", "app_uid_stats_map", "iface_stats_map", "iface_index_name_map"}
    if child <= 1 or not required <= opened or "cookie_tag_map" not in shared:
        raise ValueError("Incomplete offline stats table initialization or missing shared cookie map")
    return len(opened)


def stats_progress(child, rows, audit):
    """Report the startup milestone independently of the subsequent liveness test."""
    if child <= 1 or [s for s in audit if s.startswith("add netstats ")] != ["add netstats uid=1000 allowed=1"]:
        raise ValueError("Missing or repeated netstats registration")
    thread = rf"\S+\s+\S+\s+{child}\s+{child}\s+[VDI] SystemServerTiming:\s+"
    last = -1
    for label in ("StartNetworkStatsService", r"StartNetworkStatsService took to complete: \d+ms",
                  "StartNetworkPolicyManagerService"):
        pattern = re.compile(thread + label)
        indices = [i for i, row in enumerate(rows) if pattern.fullmatch(row)]
        if len(indices) != 1 or indices[0] <= last:
            raise ValueError(f"Missing, duplicate or out-of-order {label}")
        last = indices[0]


if __name__ == "__main__":
    action, *args = sys.argv[1:]
    if action == "--prepare":
        prepare(*map(Path, args))
    elif action == "--check":
        check_version(Path(args[0]))
    elif action == "--maps":
        child, path = args
        count = check_offline_maps(int(child), Path(path).read_text(errors="replace").splitlines())
        print(f"SystemServer PID {child} opened {count} offline tables and reused the cookie map")
    elif action == "--progress":
        child, prefix = args
        stats_progress(int(child), Path(prefix + ".net-child").read_text(errors="replace").splitlines(),
                       Path(prefix + ".binder").read_text().splitlines())
        print(f"SystemServer PID {child} reached StartNetworkPolicyManagerService after netstats")
    else:
        raise ValueError("Unknown mode")
