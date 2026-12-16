"""M1-09 host checks using synthetic raw Android screencap frames."""

import struct
import unittest

from container17.diagnostic import nas_layer


HEADER = struct.pack("<4I", 720, 1280, 1, 1)
BLACK = bytes((0, 0, 0, 255))
RED = bytes((255, 0, 0, 255))
GREEN = bytes((0, 255, 0, 255))
BLUE = bytes((0, 0, 255, 255))


def paint(frame, rgba, x=137, y=241, width=64, height=32):
    data = bytearray(frame)
    row = rgba * width
    for line in range(y, y + height):
        start = 16 + 4 * (720 * line + x)
        data[start:start + len(row)] = row
    return bytes(data)


class NasLayerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = HEADER + BLACK * (720 * 1280)
        cls.frames = (base, paint(base, RED), paint(base, GREEN), bytes(bytearray(base)))

    def reject_frame(self, index, replacement):
        frames = list(self.frames)
        frames[index] = replacement
        with self.assertRaises(ValueError):
            nas_layer.verify(*frames)

    def test_exact_layer_on_black_and_nonuniform_backgrounds(self):
        nas_layer.verify(*self.frames)
        # A single different pixel makes the initial block distinguishable.
        base = paint(self.frames[0], BLUE, 719, 1279, 1, 1)
        for color, other in ((RED, GREEN), (GREEN, RED)):
            with self.subTest(color=color):
                before = paint(paint(base, color), other, 200, 272, 1, 1)
                nas_layer.verify(before, paint(base, RED), paint(base, GREEN), before)

    def test_preexisting_solid_layer_and_wrong_order(self):
        base, red, green, _ = self.frames
        for background in (red, green):
            with self.assertRaises(ValueError):
                nas_layer.verify(background, red, green, background)
        with self.assertRaises(ValueError):
            nas_layer.verify(base, green, red, base)
        for index, repeated in ((1, green), (2, red), (1, base), (2, base)):
            self.reject_frame(index, repeated)

    def test_shifted_layer_wrong_channels_and_transparency(self):
        base = self.frames[0]
        for index, color in ((1, RED), (2, GREEN)):
            for x, y in ((136, 241), (138, 241), (137, 240), (137, 242), (241, 137)):
                with self.subTest(frame=index, origin=(x, y)):
                    self.reject_frame(index, paint(base, color, x, y))
            for wrong in (BLUE, color[:3] + b"\x00"):
                with self.subTest(frame=index, rgba=wrong):
                    self.reject_frame(index, paint(base, wrong))
        # Equal areas in both captures still have a fixed origin and shape.
        for rect in ((138, 241, 64, 32), (137, 241, 32, 64)):
            with self.subTest(rect=rect), self.assertRaises(ValueError):
                nas_layer.verify(base, paint(base, RED, *rect), paint(base, GREEN, *rect), base)

    def test_one_bit_inside_including_all_four_corners(self):
        for index, color in ((1, RED), (2, GREEN)):
            for x, y, channel in ((137, 241, 0), (200, 241, 1), (137, 272, 2),
                                  (200, 272, 3), (163, 258, 0)):
                with self.subTest(frame=index, pixel=(x, y), channel=channel):
                    wrong = bytearray(color)
                    wrong[channel] ^= 1
                    self.reject_frame(index, paint(self.frames[index], wrong, x, y, 1, 1))

    def test_outside_must_match_before_even_when_both_colors_agree(self):
        base, red, green, _ = self.frames
        for index, color in ((1, RED), (2, GREEN)):
            for x, y in ((136, 241), (201, 272), (137, 240), (200, 273), (0, 0), (719, 1279)):
                with self.subTest(frame=index, pixel=(x, y)):
                    self.reject_frame(index, paint(self.frames[index], color, x, y, 1, 1))
        for drift in (BLUE, bytes((0, 0, 0, 254))):
            with self.subTest(drift=drift), self.assertRaises(ValueError):
                nas_layer.verify(base, paint(red, drift, 0, 0, 1, 1), paint(green, drift, 0, 0, 1, 1), base)

    def test_removal_restores_every_pixel(self):
        base, red, green, _ = self.frames
        for stale in (red, green):
            self.reject_frame(3, stale)
        for index in (0, 3):
            for x, y in ((200, 272), (201, 272), (719, 1279)):
                with self.subTest(frame=index, pixel=(x, y)):
                    self.reject_frame(index, paint(base, BLUE, x, y, 1, 1))

    def test_each_frame_requires_exact_header_and_length(self):
        for index, frame in enumerate(self.frames):
            for fields in ((719, 1280, 1, 1), (720, 1281, 1, 1), (1280, 720, 1, 1),
                           (720, 1280, 2, 1), (720, 1280, 1, 0)):
                with self.subTest(frame=index, header=fields):
                    self.reject_frame(index, struct.pack("<4I", *fields) + frame[16:])
            for length in (0, 15, 16, len(frame) - 4, len(frame) - 1, len(frame) + 1, len(frame) + 4):
                with self.subTest(frame=index, length=length):
                    self.reject_frame(index, frame[:length].ljust(length, b"\0"))
        # Identical malformed captures must not pass by pairwise comparison.
        for header in (struct.pack(">4I", 720, 1280, 1, 1), struct.pack("<4I", 720, 1280, 2, 1),
                       struct.pack("<4I", 720, 1280, 1, 0)):
            with self.subTest(header=header), self.assertRaises(ValueError):
                nas_layer.verify(*(header + frame[16:] for frame in self.frames))
        with self.assertRaises(ValueError):
            nas_layer.verify(*(frame + BLACK for frame in self.frames))
