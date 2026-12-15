"""Correlate both caller PIDs and the shared buffer identity in the minigbm test."""

from pathlib import Path
import re
import sys


def verify(report, inode):
    parents = re.findall(r"^buffer parent=(\d+) child=(\d+)$", report, re.MULTILINE)
    if len(parents) != 1 or min(map(int, parents[0])) <= 1 or len(set(parents[0])) != 2:
        raise ValueError("Expected a unique parent and child")
    parent, child = parents[0]
    maps = re.findall(r"^mapper pid=(\d+) inode=(\d+)$", report, re.MULTILINE)
    if maps != [(parent, str(inode)), (child, str(inode))]:
        raise ValueError("Both processes must map the pinned minigbm implementation")
    samples = re.findall(r"^pid=(\d+) id=(\d+) stride=(\d+) (write|read) phase=([01]) matched=1 unlock=0$",
                         report, re.MULTILINE)
    if (len(samples) != 4 or len({row[1:3] for row in samples}) != 1
            or int(samples[0][1]) == 0 or int(samples[0][2]) < 37
            or [(pid, method, phase) for pid, _, _, method, phase in samples] != [
                (parent, "write", "0"), (child, "read", "0"), (child, "write", "1"), (parent, "read", "1")]):
        raise ValueError("Missing or inconsistent cross-process buffer exchange")
    if (report.splitlines().count("AHardwareBuffer_allocate=0") != 1
            or report.count("matched=") != 4 or report.count("mapper pid=") != 2
            or report.splitlines()[-1] != "Round trip verified, zero layers and invalid socket rejected"):
        raise ValueError("Missing allocation or negative controls")


if __name__ == "__main__":
    verify(Path(sys.argv[1]).read_text(), Path(sys.argv[2]).stat().st_ino)
