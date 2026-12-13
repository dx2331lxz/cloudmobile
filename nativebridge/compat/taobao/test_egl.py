"""Test lookup placement and the optional build against a private r07 input."""

import hashlib
import os
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import egl


class TestEgl(unittest.TestCase):
    def test_unknown_input_rejected_before_build(self):
        with patch.object(egl, 'assemble') as assemble:
            with self.assertRaises(ValueError):
                egl.adapt(b'not the original proxy')
            assemble.assert_not_called()

    def test_relative_addresses(self):
        code = egl.assemble()
        self.assertEqual(code[:30], b'glBindUniformLocationCHROMIUM\0')
        self.assertEqual(len(code), egl.CHECK + 31 - egl.NAME)

        def destination(end: int) -> int:
            return end + struct.unpack_from('<i', code, end - egl.NAME - 4)[0]

        self.assertEqual(destination(egl.LOOKUP + 5), egl.CHECK)
        self.assertEqual(destination(egl.LOOKUP + 16), 0x58b20)  # Original table.
        self.assertEqual(destination(egl.CHECK + 11), egl.NAME)
        self.assertEqual(destination(egl.CHECK + 16), 0x57f10)  # strcmp@plt.
        self.assertEqual(destination(egl.CHECK + 30), 0x3aa40)  # ABI adapter.

    @unittest.skipUnless(os.getenv('EGL_PROXY_ORIGINAL'), 'private EGL input not provided')
    def test_full_build(self):
        source = Path(os.environ['EGL_PROXY_ORIGINAL']).read_bytes()
        result = egl.adapt(source)
        self.assertEqual(len(result), len(source))
        self.assertEqual(hashlib.sha256(result).hexdigest(), egl.PATCHED)
        self.assertEqual(source[0x58000:], result[0x58000:])
        self.assertEqual(source[egl.LOOKUP + 16:egl.CHECK], result[egl.LOOKUP + 16:egl.CHECK])
        with self.assertRaises(ValueError):
            egl.adapt(result)


if __name__ == '__main__':
    unittest.main()
