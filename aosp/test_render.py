"""Host-side checks for the offline GLES readback. No device or GPU access."""

import unittest

from container17.diagnostic.render_check import check_frames, check_device


class RenderTests(unittest.TestCase):
    @staticmethod
    def sample():
        # RGBA values in glReadPixels order. Use a scalar oracle distinct from the row builder.
        data = bytearray()
        for frame in range(2):
            for y in range(13):
                for x in range(23):
                    r = x >= (15 if frame else 7)
                    g = y >= (9 if frame else 5)
                    data.extend((255 * r, 255 * g, 255 * (r ^ g ^ frame), 255))
        return bytes(data)

    def test_exact_two_frames(self):
        data = self.sample()
        self.assertEqual(len(set(check_frames(data))), 2)
        cut = len(data) // 2
        for bad in (data[:-1], data + b"\0", bytes(len(data)), data[:cut] * 2,
                    data[cut:] + data[:cut], data[::-1]):
            with self.assertRaises(ValueError):
                check_frames(bad)
        for index in (0, 3, cut - 1, cut, len(data) - 1):
            changed = bytearray(data)
            changed[index] ^= 1
            with self.assertRaises(ValueError):
                check_frames(changed)

    def test_renderer_and_vulkan_identity_both_required(self):
        sample = ("Vulkan CPU SwiftShader Device (LLVM 16.0.0)\n"
                  "GL renderer ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device), SwiftShader driver)\n"
                  "readback pid=142\n")
        self.assertEqual(check_device(sample), 142)
        for bad in ("", sample.replace("CPU", "GPU"), sample.replace("SwiftShader", "GPU", 1),
                    sample.replace("ANGLE", "Hardware"), sample.replace("Vulkan 1", "OpenGL 1"),
                    sample.replace("142", "0"), sample * 2):
            with self.assertRaises(ValueError):
                check_device(bad)
