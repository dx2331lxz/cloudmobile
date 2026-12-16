"""Check the boot sources and archive an unmodified r2 RGBA screencap as PNG."""

from pathlib import Path
import re
import struct
import sys
import zlib


def check_starts(kmsg: str, log: str) -> None:
    def identity(name: str) -> str:
        pids = re.findall(rf"^cm17-desktop identity {re.escape(name)} ([1-9][0-9]*):[0-9]+$", kmsg, re.M)
        if len(pids) != 1:
            raise ValueError(f"Missing or duplicate identity for {name}")
        return pids[0]

    for service, name in (("zygote", "zygote64"), ("zygote_secondary", "zygote")):
        starts = re.findall(rf"^<6>init: \.\.\. started service '{service}' has pid ([0-9]+)$", kmsg, re.M)
        if starts != [identity(name)]:
            raise ValueError(f"Unexpected init starts for {service}")

    # threadtime logcat: match both the writer PID and the new process PID.
    prefix = r"^\d\d-\d\d [0-9:.]+\s+([0-9]+)\s+[0-9]+ I "
    forks = re.findall(prefix + r"Zygote\s*: System server process ([0-9]+) has been created$", log, re.M)
    server = identity("system_server")
    if forks != [(identity("zygote64"), server)]:
        raise ValueError("Unexpected SystemServer fork")
    for app in ("com.android.systemui", "com.android.launcher3"):
        pattern = prefix + rf"ActivityManager\s*: Start proc ([0-9]+):{re.escape(app)}/u0a[0-9]+ "
        if re.findall(pattern, log, re.M) != [(server, identity(app))]:
            raise ValueError(f"Unexpected ActivityManager starts for {app}")


WIDTH, HEIGHT = 720, 1280
HEADER = struct.pack("<4I", WIDTH, HEIGHT, 1, 1)  # Same RGBA_8888/sRGB format as nas_layer.
SIZE = len(HEADER) + WIDTH * HEIGHT * 4


def capture(raw: bytes) -> bytes:
    if len(raw) != SIZE or not raw.startswith(HEADER):
        raise ValueError("Invalid desktop screencap header or size")
    pixels = raw[len(HEADER):]
    # Ignore status/navigation bars. Focus and activity are checked separately.
    center = pixels[WIDTH * 4 * 100:-WIDTH * 4 * 100]
    channels = [center[i::4] for i in range(3)]
    # Sparse noise and near-black gradients are not usable desktop evidence.
    if (center[3::4].count(255) != len(center) // 4 or max(len(set(c)) for c in channels) < 16
            or not any(sum(value >= 48 for value in c) >= len(c) // 100 for c in channels)):
        raise ValueError("Transparent, blank or nearly uniform desktop")

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    stride = WIDTH * 4
    rows = b"".join(b"\0" + pixels[i:i + stride] for i in range(0, len(pixels), stride))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", WIDTH, HEIGHT, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "starts":
        check_starts(Path(sys.argv[2]).read_text(errors="replace"), sys.stdin.read())
    elif sys.argv[1:] == ["capture"]:
        sys.stdout.buffer.write(capture(sys.stdin.buffer.read(SIZE + 1)))
    else:
        sys.exit("Usage: evidence.py starts KMSG | capture")
