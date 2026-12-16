"""Print the resource and isolation options for one offline r2 test, without starting Docker."""

import re
import sys


def docker_args(pair: str) -> list[str]:
    """The caller must check CPU affinity, topology and the effective cgroup after startup."""
    match = re.fullmatch(r"(0|[1-9][0-9]*)-([1-9][0-9]*)", pair)
    if not match or int(match[2]) != int(match[1]) + 1:
        raise ValueError("Expected two consecutive logical CPUs, e.g. 2-3")

    # Private mounts, device rules and any extra capabilities stay with the test harness.
    return [
        "--pull", "never", "--network", "none", "--read-only",
        "--pids-limit", "512", "--cpus", "2", "--cpuset-cpus", pair, "--memory", "1g",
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
    if len(sys.argv) != 2:
        sys.exit("Usage: nas_profile.py CPU_PAIR")
    try:
        print(*docker_args(sys.argv[1]), sep="\n")
    except ValueError as error:
        sys.exit(str(error))
