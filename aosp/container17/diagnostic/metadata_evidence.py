"""Match the isolated fixture's process mappings and Binder audit to the three clients."""

from collections import Counter
import hashlib
import os
from pathlib import Path
import re
import sys
import time


# Independently checked against the product's generated r2 Rust transaction tables.
METHODS = {
    "android.system.keystore2.IKeystoreService": 10,
    "android.security.apc.IProtectedConfirmation": 3,
    "android.security.authorization.IKeystoreAuthorization": 8,
    "android.security.metrics.IKeystoreMetrics": 1,
}
NAMES = {name.rsplit(".", 1)[0] if name.startswith("android.security.") else name + "/default"
         for name in METHODS} | {"android.security.maintenance", "android.security.legacykeystore"}
METADATA = (int.from_bytes(b"_PNG", "big"), int.from_bytes(b"_NTF", "big"))
EXTRA = (0xffffff, 0xfffffe, int.from_bytes(b"_DMP", "big"), *METADATA)
MAIN = "android.system.keystore2.IKeystoreService"
CHILD = "android.system.keystore2.IKeystoreSecurityLevel"


def validate_odsign(server, pid, enabled, records):
    """Check stock odsign after the separate probe window. This is always a negative test."""
    if server <= 1 or pid <= 1 or server == pid:
        raise ValueError("Invalid odsign or keystore PID")
    expected = [(MAIN, 1, int(enabled))]
    if enabled:
        expected += [(MAIN, 2, 0), (CHILD, 2, 0), "HMAC denied"]
    expected.append("initialization failed")
    observed = []
    for line in records:
        if "CM17Binder" in line:
            match = re.search(rf"\s{server}\s+\d+ I CM17Binder\s*: (\S+) uid=0 pid={pid} "
                              r"sid=0 code=(\d+) allow=([01])$", line)
            if not match:
                raise ValueError("Unexpected odsign Binder identity or flags")
            item = match[1], int(match[2]), int(match[3])
            if item == (MAIN, METADATA[1], 1) and not observed:
                continue
            observed.append(item)
        elif "odsign" in line:
            match = re.search(rf"\s{pid}\s+\d+ [IWE] odsign\s*: (.*)$", line)
            if not match or "FAILED_TRANSACTION" in line or "Initialized Keystore key." in line:
                raise ValueError("Unexpected odsign caller or outcome")
            message = match[1]
            if message.startswith("Failed to create new HMAC key:") and "PERMISSION_DENIED" in message:
                observed.append("HMAC denied")
            if message.startswith("Could not create keystore key: Failed to initialize keystore key."):
                observed.append("initialization failed")
    if observed != expected:
        raise ValueError(f"Unexpected odsign transaction sequence: {observed}")


def mapped_files(proc, path):
    mappings = set()
    for row in (proc / "maps").read_text().splitlines():
        fields = row.split(maxsplit=5)
        if len(fields) == 6 and Path(fields[5]).name == path.name:
            major, minor = fields[3].split(":")
            mappings.add((os.makedev(int(major, 16), int(minor, 16)), int(fields[4])))
    return mappings


def check_mapping(pid, path, source, *, wait=False):
    proc = Path("/proc") / str(int(pid))
    file = proc / "root" / path.relative_to("/")
    stat = file.stat()
    # The exec observer can see app_process before the linker loads the runtime.
    # Retry absence only. Never retry a different inode, digest or dead PID.
    deadline = time.monotonic() + 2
    mappings = mapped_files(proc, path)
    while wait and not mappings and time.monotonic() < deadline:
        time.sleep(0.01)
        mappings = mapped_files(proc, path)
    if mappings != {(stat.st_dev, stat.st_ino)}:
        raise ValueError(f"{pid} did not map exactly the expected {path} ({mappings})")
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    if digest != hashlib.sha256(source.read_bytes()).hexdigest():
        raise ValueError(f"Unexpected library digest for {path}")
    print(pid, path, digest)


def child_expectations(reports, server, callers, expected):
    if len(reports) != 3:
        raise ValueError("Incomplete level results")
    for uid, line in zip((1000, 1017, 0), reports):
        result = "status=-1 handle=0" if uid else "status=0 handle=1 ping=0 exact=1"
        match = re.fullmatch(rf"uid={uid} gid=1000 pid=(\d+) {result}", line)
        if not match or int(match[1]) <= 1 or int(match[1]) in {*callers, server}:
            raise ValueError("Wrong process, child handle or descriptor")
        pid = int(match[1])
        callers[pid] = uid
        expected[MAIN, uid, pid, METADATA[1], 1] += 1
        expected[MAIN, uid, pid, 1, 0] += 1 if uid else 6
        if uid == 0:
            expected[MAIN, uid, pid, 1, 1] += 1
            for code in METADATA:
                expected[CHILD, uid, pid, code, 1] += 1
            for code in (*range(1, 8), *EXTRA):
                expected[CHILD, uid, pid, code, 0] += 1
    return pid


def validate(server, clients, records, level=None, children=None):
    if server <= 1 or set(clients) != {0, 1000, 1017}:
        raise ValueError("Unexpected identities")
    expected, observed = Counter(), Counter()
    callers = {}
    for uid, lines in clients.items():
        names = set()
        for line in lines:
            match = re.fullmatch(rf"(\S+) uid={uid} ping=0 descriptor_tx=0 exact=1 pid=(\d+)", line)
            if not match:
                raise ValueError("Client did not confirm both transactions")
            name, pid = match[1], int(match[2])
            if pid <= 1 or pid == server or name in names or callers.setdefault(pid, uid) != uid:
                raise ValueError("Bad client identity or duplicate")
            names.add(name)
        if names != NAMES:
            raise ValueError("Incomplete service set")
    if len(callers) != 3:
        raise ValueError("Expected one independent client per UID")
    for pid, uid in callers.items():
        for interface, count in METHODS.items():
            for code in METADATA:
                expected[interface, uid, pid, code, 1] += 1
            for code in (*range(1, count + 1), *EXTRA):
                expected[interface, uid, pid, code, 0] += 1
    if level is not None:
        match = re.fullmatch(r"uid=0 gid=1000 pid=(\d+) status=-1 handle=0", level)
        if not match or int(match[1]) <= 1 or int(match[1]) in {*callers, server}:
            raise ValueError("Expected an independent typed rejection with no security level")
        pid = int(match[1])
        callers[pid] = 0
        expected[MAIN, 0, pid, METADATA[1], 1] += 1
        expected[MAIN, 0, pid, 1, 0] += 1
    child_pid = None
    if children is not None:
        if level is not None:
            raise ValueError("Different control groups")
        child_pid = child_expectations(children, server, callers, expected)
    async_denials = 0
    for line in records:
        if "CM17Binder" not in line:
            continue
        match = re.search(r"\s(\d+)\s+\d+ I CM17Binder\s*: (\S+) uid=(\d+) pid=(\d+) "
                          r"sid=0 code=(\d+) allow=([01])( oneway)?$", line)
        if not match or int(match[1]) != server or match[2] not in (*METHODS, CHILD):
            raise ValueError("Unexpected Binder audit identity")
        uid, pid, code, allowed = map(int, match.groups()[2:6])
        if match[7]:
            # The kernel can omit the sender PID for asynchronous Binder transactions.
            if (not child_pid or match[2] != CHILD or pid not in (0, child_pid) or uid != 0
                    or code != METADATA[0] or allowed):
                raise ValueError("Unexpected one-way transaction")
            async_denials += 1
            continue
        # The runner also invokes 'service list' from separate UID 0 processes.
        if match[2] != CHILD and pid not in callers and pid > 1 and uid == 0 and code in METADATA and allowed:
            continue
        observed[match[2], uid, pid, code, allowed] += 1
    if async_denials != int(child_pid is not None):
        raise ValueError("Missing or duplicate one-way denial")
    if expected != observed:
        raise ValueError(f"Binder audit mismatch: missing={sum((expected-observed).values())} "
                         f"extra={sum((observed-expected).values())}")


if __name__ == "__main__":
    if sys.argv[1] in ("maps", "wait-maps"):
        check_mapping(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]), wait=sys.argv[1] == "wait-maps")
    elif sys.argv[1] == "odsign":
        prefix = sys.argv[2]
        before, after = ([line for line in Path(prefix + suffix).read_text().splitlines()
                          if "CM17Binder" in line or "odsign" in line]
                         for suffix in (".odsign-before", ".odsign-after"))
        if before != after[:len(before)] or sys.argv[4] not in ("control", "denied"):
            raise ValueError("Unstable odsign audit window or invalid mode")
        validate_odsign(int(Path(prefix + ".keystore-pid").read_text()), int(sys.argv[3]),
                        sys.argv[4] == "denied", after[len(before):])
    elif sys.argv[1] == "audit":
        prefix = sys.argv[2]
        level = Path(prefix + ".level").read_text().strip() if sys.argv[3] == "vold-level" else None
        children = Path(prefix + ".child").read_text().splitlines() if sys.argv[3] == "vold-child" else None
        validate(int(Path(prefix + ".keystore-pid").read_text()),
                 {uid: Path(f"{prefix}.ipc.{uid}").read_text().splitlines() for uid in (0, 1000, 1017)},
                 Path(prefix + ".metadata").read_text().splitlines(), level, children)
        if children is not None:
            print("Verified one real level handle, eight rejected queries and thirteen child denials")
        if level is not None:
            print("Verified typed getSecurityLevel rejection with no handle")
        print("Matched three callers, 24 metadata transactions and 126 explicit rejections")
    else:
        raise SystemExit(2)
