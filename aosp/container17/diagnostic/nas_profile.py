"""Print the resource and isolation options for one offline r2 test, without starting Docker."""

import re
import sys


def docker_args(pair: str, *, desktop: bool = False) -> list[str]:
    """The caller must check CPU affinity, topology and the effective cgroup after startup."""
    match = re.fullmatch(r"(0|[1-9][0-9]*)-([1-9][0-9]*)", pair)
    if not match or int(match[2]) != int(match[1]) + 1:
        raise ValueError("Expected two consecutive logical CPUs, e.g. 2-3")

    # The desktop's BinderFS holder takes the remaining 8 tasks, 0.05 CPU and 16 MiB.
    pids, cpus, memory = ("504", "1.95", "1008m") if desktop else ("512", "2", "1g")
    # Private mounts, device rules and any extra capabilities stay with the test harness.
    return [
        "--pull", "never", "--network", "none", "--read-only",
        "--pids-limit", pids, "--cpus", cpus, "--cpuset-cpus", pair, "--memory", memory,
        "--security-opt", "no-new-privileges", "--cap-drop", "NET_RAW", "--cap-drop", "MKNOD",
        "--cgroupns", "private",
        # Match system/core/rootdir/init.rc before init creates the logdw datagram socket.
        "--sysctl", "net.unix.max_dgram_qlen=2400",
        "--env", "CM17_SECOND_STAGE=1",
        "--tmpfs", "/data:nosuid,nodev,size=128m",
        "--tmpfs", "/metadata:nosuid,nodev,size=16m",
        "--tmpfs", "/mnt:nosuid,nodev,size=16m",
        "--tmpfs", "/dev/socket:nosuid,nodev,noexec,mode=0755,size=4m",
        "--tmpfs", "/linkerconfig:nosuid,nodev,noexec,mode=0755,size=16m",
        "--tmpfs", "/tmp:nosuid,nodev,noexec,mode=0771,uid=2000,gid=2000,size=16m",
    ]


if __name__ == "__main__":
    desktop_mode = sys.argv[1:2] == ["--desktop"]
    if len(sys.argv) != 2 + int(desktop_mode):
        sys.exit("Usage: nas_profile.py [--desktop] CPU_PAIR")
    try:
        print(*docker_args(sys.argv[-1], desktop=desktop_mode), sep="\n")
    except ValueError as error:
        sys.exit(str(error))
