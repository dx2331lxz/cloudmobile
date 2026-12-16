"""Check four raw r2 screencaps from the offline layer probe on a static background."""

import struct


WIDTH, HEIGHT = 720, 1280
HEADER = struct.pack("<4I", WIDTH, HEIGHT, 1, 1)  # RGBA_8888, sRGB
X, Y, W, H = 137, 241, 64, 32


def verify(before, red, green, after):
    """Require two exact color transitions, an unchanged surround and full removal."""
    size = len(HEADER) + WIDTH * HEIGHT * 4
    for label, frame in zip(("before", "red", "green", "after"), (before, red, green, after)):
        if len(frame) != size or not frame.startswith(HEADER):
            raise ValueError(f"Invalid {label} screencap format or length")
    if after != before:
        raise ValueError("Layer removal did not restore the full background")
    expected = bytearray(before)
    for label, frame, color in (("red", red, b"\xff\x00\x00\xff"),
                                ("green", green, b"\x00\xff\x00\xff")):
        for y in range(Y, Y + H):
            start = len(HEADER) + 4 * (y * WIDTH + X)
            expected[start:start + 4 * W] = color * W
        if frame == before or frame != expected:
            raise ValueError(f"Unexpected {label} layer pixels or surround")
