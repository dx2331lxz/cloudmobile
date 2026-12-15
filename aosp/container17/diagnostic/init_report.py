"""Read-only preflight and bounded, allowlisted init evidence for the service fixture."""

import os
from pathlib import Path
import re
import stat
import sys


# The offline maps fixture is x86_64 with 4 KiB pages and a secondary 32-bit ABI.
ENTROPY = {"mmap_rnd_bits": 32, "mmap_rnd_compat_bits": 16}
CHECKPOINTS = {
    b"Container property storage uses private tmpfs without SELinux labels": "environment",
    b"PropertyInit complete, product cloudmobile_x86_64": "properties",
    b"Using the container mount namespace": "mount_namespace",
    b"Container uses Docker cgroup limits and POSIX process groups": "cgroups",
    **{f"Verified read-only /proc/sys/vm/{key}={value}".encode(): key
       for key, value in ENTROPY.items()},
}
ERRORS = {
    f"Unexpected current value of /proc/sys/vm/{key}, expected {value}".encode(): key
    for key, value in ENTROPY.items()
}
ERRORS.update({f"Cannot open for reading: /proc/sys/vm/{key}".encode(): f"read_{key}"
               for key in ENTROPY})


def check_entropy(root: Path) -> bool:
    valid = True
    for key, expected in ENTROPY.items():
        try:
            raw = (root / key).read_bytes()
        except OSError:
            raw = b""
        if raw != f"{expected}\n".encode():
            actual = raw.strip().decode("ascii") if re.fullmatch(rb"[0-9]{1,2}\n", raw) else "unavailable"
            print(f"init_preflight {key}={actual} expected={expected}", file=sys.stderr)
            valid = False
    return valid


def read_log(path: str, identity: str) -> bytes:
    # Do not follow a replacement link or block on a FIFO during EXIT cleanup.
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        st = os.fstat(stream.fileno())
        if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid() or st.st_nlink != 1
                or stat.S_IMODE(st.st_mode) != 0o600 or identity != f"{st.st_dev}:{st.st_ino}"):
            raise ValueError
        return stream.read(4 * 1024 * 1024 + 1)


def report(data: bytes) -> bool:
    last = fatal = detail = pending = "none"
    fatal_line = 0
    evidence = "unknown" if data else "empty"
    for index, row in enumerate(data.splitlines(keepends=True), 1):
        if not row.endswith(b"\n") or len(row) > 8192 or b"\0" in row:
            evidence = "incomplete"
            break
        match = re.fullmatch(rb"<([0-7])>init: (.+)\n", row)
        if not match:
            continue
        level, message = match.groups()
        evidence = "observed"
        if level == b"6" and message in CHECKPOINTS:
            last = CHECKPOINTS[message]
        if level <= b"2":
            fatal_line = index
            fatal = "unknown"
            if message == b"Unable to set adequate mmap entropy value!":
                fatal = "mmap_entropy"
                detail = pending
            elif message.startswith(b"Check failed: CheckContainerEnvironment()"):
                fatal = "environment"
            break
        pending = ERRORS.get(message, "none") if level == b"3" else "none"
    if len(data) > 4 * 1024 * 1024:
        evidence = "truncated"
    print(f"init_report evidence={evidence} last={last} fatal={fatal} line={fatal_line} detail={detail}")
    return evidence == "observed"


def main() -> bool:
    if sys.argv[1:] == ["--preflight"]:
        if os.sysconf("SC_PAGE_SIZE") != 4096 or os.uname().machine != "x86_64":
            print("init_preflight unsupported_page_size_or_arch", file=sys.stderr)
            return False
        return check_entropy(Path("/proc/sys/vm"))
    try:
        return report(read_log(*sys.argv[1:]))
    except (OSError, ValueError):
        print("init_report evidence=unavailable")
        return False


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
