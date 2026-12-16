"""Validate both GLES frames and the actual libraries of the waiting Android client."""

import hashlib
from pathlib import Path
import re
import subprocess
import sys
import time


def check_frames(data):
    magenta = bytes.fromhex("ff00ffff")
    cyan = bytes.fromhex("00ffffff")
    black = bytes.fromhex("000000ff")
    yellow = bytes.fromhex("ffff00ff")
    blue = bytes.fromhex("0000ffff")
    # Independently specify each rectangle in bottom-to-top scanline order.
    expected = (
        (black * 7 + magenta * 16) * 5 + (cyan * 7 + yellow * 16) * 8,
        (blue * 15 + bytes.fromhex("ff0000ff") * 8) * 9
        + (bytes.fromhex("00ff00ff") * 15 + bytes.fromhex("ffffffff") * 8) * 4,
    )
    if len(data) != 2 * 23 * 13 * 4:
        raise ValueError(f"Wrong readback size {len(data)}")
    hashes = []
    for frame, reference in enumerate(expected):
        actual = data[frame * len(reference):(frame + 1) * len(reference)]
        if actual != reference:
            offset = next(i for i, (a, b) in enumerate(zip(actual, reference)) if a != b)
            raise ValueError(f"Frame {frame}, pixel {offset // 4}, channel {offset % 4} differs")
        hashes.append(hashlib.sha256(actual).hexdigest())
    return hashes


def check_device(report):
    identities = re.findall(r"^Vulkan CPU SwiftShader Device \([^\n]+\)$", report, re.MULTILINE)
    renderers = re.findall(r"^GL renderer ANGLE \([^\n]*Vulkan [^\n]*SwiftShader[^\n]*\)$",
                           report, re.MULTILINE)
    pids = re.findall(r"^readback pid=([1-9][0-9]+)$", report, re.MULTILINE)
    if len(identities) != 1 or len(renderers) != 1 or len(pids) != 1:
        raise ValueError("Expected exactly one SwiftShader CPU and one ANGLE Vulkan readback")
    return int(pids[0])


def mappings(container, pid, product, fixture):
    from metadata_evidence import check_mapping

    rows = subprocess.check_output(["docker", "top", container, "-eo", "pid,comm"], text=True)
    matches = re.findall(r"^\s*(\d+)\s+cm17-render$", rows, re.MULTILINE)
    if len(matches) != 1:
        raise ValueError("Expected a single render process")
    host = int(matches[0])
    proc = Path("/proc") / str(host)
    status = dict(row.split(":", 1) for row in (proc / "status").read_text().splitlines())
    if (status["NSpid"].split() != [str(host), str(pid)] or status["Uid"].split() != ["1000"] * 4
            or int(status["CapEff"], 16) or status["NoNewPrivs"].strip() != "1"
            or not (proc / "exe").samefile(fixture / "cm17-render")):
        raise ValueError("Unexpected renderer identity")
    for lib in ("libEGL", "libGLESv2", "libvulkan", "libEGL_angle", "libGLESv2_angle"):
        path = Path(f"/system/lib64/{lib}.so")
        check_mapping(host, path, product / path.relative_to("/"))
    check_mapping(host, Path("/vendor/lib64/hw/vulkan.pastel.so"), fixture / "vulkan.pastel.so")


def run(container, log, product, fixture, mode):
    if not re.fullmatch("[a-f0-9]{64}", container) or mode not in ("missing", "pastel"):
        raise ValueError("Unexpected render fixture")
    raw = Path(log + ".rgba")
    report = Path(log + ".render")
    command = ["docker", "exec", "-i", "--user", "1000:1000", container, "/system/bin/cm17-render", "draw"]
    with raw.open("xb") as pixels, report.open("xb") as trace, subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=pixels, stderr=trace) as client:
        try:
            deadline = time.monotonic() + 22
            while client.poll() is None and "readback pid=" not in report.read_text():
                if time.monotonic() >= deadline:
                    raise TimeoutError("No readback from renderer")
                time.sleep(0.05)
            output = report.read_text()
            print(output, end="", flush=True)
            if mode == "missing":
                if client.poll() != 20 or "Vulkan devices=0\n" not in output or raw.stat().st_size:
                    raise ValueError("Missing Vulkan HAL did not give the expected zero devices")
                print("Verified no devices and no pixels with driver absent")
                return
            if client.poll() is not None:
                raise ValueError(f"Renderer exited before mapping check, status {client.returncode}")
            pid = check_device(output)
            if f"probe pid={pid}\n" not in output or "Vulkan devices=1\n" not in output:
                raise ValueError("Wrong device count or original PID")
            mappings(container, pid, product, fixture)
            hashes = check_frames(raw.read_bytes())
            client.communicate(input=b"K", timeout=5)
            if client.returncode != 0:
                raise ValueError(f"Renderer cleanup failed with status {client.returncode}")
            print("Matched both RGBA frames, 598 pixels", *hashes)
        finally:
            if client.poll() is None:
                client.kill()


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[5])
