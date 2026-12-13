"""Execute the actual AArch64 payload in Unicorn and compare with hashlib.

Set MEITUAN_ORIGINAL_LIBRARY for optional original-library differential tests.
Only tests run in the emulator. Production continues to use Native Bridge.
"""

from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import random
import struct
import tempfile
import unittest

from elftools.elf.elffile import ELFFile
from elftools.dwarf.callframe import FDE
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn import arm64_const as arm

import patch


class Machine:
    CTX = 0x500100
    OUTPUT = 0x500300
    INPUT = 0x600000
    STACK = 0x41F000
    STOP = 0x700000

    def __init__(self, payload, original=None, bias=0):
        self.uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.uc.mem_map(bias, 0x200000)
        self.uc.mem_map(0x400000, 0x20000)
        self.uc.mem_map(0x500000, 0x10000)
        self.uc.mem_map(0x600000, 0x200000)
        self.bias = bias
        if original:
            with Path(original).open('rb') as stream:
                elf = ELFFile(stream)
                for segment in elf.iter_segments():
                    if segment['p_type'] == 'PT_LOAD':
                        self.uc.mem_write(bias + segment['p_vaddr'],
                                          segment.data())
            self.uc.hook_add(UC_HOOK_CODE, self.runtime_call,
                             begin=bias + 0x19170, end=bias + 0x197D0)
        if payload:
            for address, data in patch.payload_regions(payload):
                if isinstance(data, bytes):
                    self.uc.mem_write(bias + address, data)
        self.reset()

    def runtime_call(self, uc, address, size, data):
        dest, source, length = [uc.reg_read(register) for register in (
            arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2)]
        if address == self.bias + 0x19170:
            uc.mem_write(dest, bytes(uc.mem_read(source, length)))
        elif address == self.bias + 0x197D0:
            uc.mem_write(dest, bytes([source & 255]) * length)
        else:
            return
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    def reset(self):
        self.uc.mem_write(self.CTX - 32, b'\xA5' * 192)
        initial = struct.pack('<8I', *[
            0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
            0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19])
        self.uc.mem_write(self.CTX, initial + b'\0' * 64 + b'\0' * 12)
        self.uc.mem_write(self.OUTPUT - 16, b'\xA6' * 64)

    def call(self, address, *arguments):
        uc = self.uc
        registers = [getattr(arm, f'UC_ARM64_REG_X{i}') for i in range(19, 30)]
        vectors = [getattr(arm, f'UC_ARM64_REG_D{i}') for i in range(8, 16)]
        preserved = {r: 0x12340000 + i for i, r in enumerate(registers + vectors)}
        preserved[arm.UC_ARM64_REG_X18] = 0x98765000
        for register, value in preserved.items():
            uc.reg_write(register, value)
        for i, value in enumerate(arguments):
            uc.reg_write(getattr(arm, f'UC_ARM64_REG_X{i}'), value)
        uc.reg_write(arm.UC_ARM64_REG_SP, self.STACK)
        uc.reg_write(arm.UC_ARM64_REG_LR, self.STOP)
        uc.emu_start(self.bias + address, self.STOP, count=100000000)
        assert uc.reg_read(arm.UC_ARM64_REG_PC) == self.STOP, 'Execution limit'
        assert uc.reg_read(arm.UC_ARM64_REG_SP) == self.STACK, 'Stack corruption'
        for register, value in preserved.items():
            assert uc.reg_read(register) == value, f'ABI clobber register {register}'
        assert bytes(uc.mem_read(self.CTX - 32, 32)) == b'\xA5' * 32
        assert bytes(uc.mem_read(self.CTX + 108, 52)) == b'\xA5' * 52
        result = uc.reg_read(arm.UC_ARM64_REG_W0)
        return result - 2**32 if result >= 2**31 else result

    def update(self, data):
        # End the input exactly at a mapped-page boundary.
        address = 0x800000 - len(data)
        if data:
            self.uc.mem_write(address, data)
        return self.call(patch.UPDATE, self.CTX, address, len(data))

    def finish(self):
        result = self.call(patch.FINAL, self.CTX, self.OUTPUT)
        assert result == 0
        assert bytes(self.uc.mem_read(self.OUTPUT - 16, 16)) == b'\xA6' * 16
        assert bytes(self.uc.mem_read(self.OUTPUT + 32, 16)) == b'\xA6' * 16
        return bytes(self.uc.mem_read(self.OUTPUT, 32))

    def meaningful_state(self):
        data = bytes(self.uc.mem_read(self.CTX, 108))
        used = struct.unpack_from('<I', data, 96)[0]
        return data[:32], data[32:32 + used], data[96:108]


class SHA256Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.payload = patch.build(cls.temp.name, os.getenv('CLANG'),
                                  os.getenv('LD_LLD'))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_vectors_streaming_reset_and_abi(self):
        machine = Machine(self.payload)
        rng = random.Random(20261213)
        vectors = [b'', b'abc', b'a' * 1000000]
        vectors += [rng.randbytes(n) for n in [
            1, 31, 55, 56, 57, 63, 64, 65, 119, 120, 127, 128,
            129, 255, 256, 257, 1023, 1024, 4097, 65536]]
        vectors += [rng.randbytes(rng.randrange(0, 10000)) for _ in range(80)]
        for index, data in enumerate(vectors):
            with self.subTest(vector=index, length=len(data)):
                machine.reset()
                remaining = data
                while remaining:
                    count = rng.randrange(1, min(len(remaining), 1024) + 1)
                    self.assertEqual(machine.update(remaining[:count]), 0)
                    remaining = remaining[count:]
                self.assertEqual(machine.call(patch.UPDATE, machine.CTX, 0, 0), 0)
                self.assertEqual(machine.finish(), sha256(data).digest())
                # Final resets the digest/counters for reuse without init.
                self.assertEqual(machine.update(b'abc'), 0)
                self.assertEqual(machine.finish(), sha256(b'abc').digest())

    def test_null_arguments(self):
        machine = Machine(self.payload)
        for args in [(0, machine.INPUT, 1), (machine.CTX, 0, 1), (0, 0, 0)]:
            self.assertEqual(machine.call(patch.UPDATE, *args), -173)
        for args in [(0, machine.OUTPUT), (machine.CTX, 0), (0, 0)]:
            self.assertEqual(machine.call(patch.FINAL, *args), -173)

    def test_relocation(self):
        for bias in [0x4000, 0x180000]:
            machine = Machine(self.payload, bias=bias)
            self.assertEqual(machine.update(b'abc' * 100), 0)
            self.assertEqual(machine.finish(), sha256(b'abc' * 100).digest())

    def test_original_differential(self):
        original = os.getenv('MEITUAN_ORIGINAL_LIBRARY')
        if not original:
            self.skipTest('Set MEITUAN_ORIGINAL_LIBRARY for differential tests')
        original_path = Path(original)
        self.assertEqual(sha256(original_path.read_bytes()).hexdigest(), patch.ORIGINAL_SHA256)
        patched = Machine(self.payload, original_path)
        baseline = Machine(None, original_path)
        rng = random.Random(17)
        for length in [0, 55, 56, 63, 64, 65, 128, 4096, 65536]:
            for chunk_size in [1, 31, 64, 67, 1024, 100000]:
                with self.subTest(length=length, chunk=chunk_size):
                    patched.reset()
                    baseline.reset()
                    data = rng.randbytes(length)
                    for offset in range(0, length, chunk_size):
                        chunk = data[offset:offset + chunk_size]
                        self.assertEqual(patched.update(chunk), baseline.update(chunk))
                        self.assertEqual(patched.meaningful_state(),
                                         baseline.meaningful_state())
                    self.assertEqual(patched.finish(), baseline.finish())
                    self.assertEqual(patched.meaningful_state(),
                                     baseline.meaningful_state())
        # Exercise the 32-bit processed-byte counter carry without 4GB input.
        for low, high in [(0xffffffc0, 0), (0xffffffc0, 0xffffffff)]:
            patched.reset()
            baseline.reset()
            for machine in [patched, baseline]:
                machine.uc.mem_write(machine.CTX + 100, struct.pack('<II', low, high))
                machine.update(b'Z' * 64)
            self.assertEqual(patched.meaningful_state(), baseline.meaningful_state())
            self.assertEqual(patched.finish(), baseline.finish())

    def test_patch_guards(self):
        with self.assertRaises(ValueError):
            patch.patch_bytes(b'unsupported library', patch.payload_regions(self.payload))
        original = os.getenv('MEITUAN_ORIGINAL_LIBRARY')
        if not original:
            return
        data = Path(original).read_bytes()
        result = patch.patch_bytes(data, patch.payload_regions(self.payload))
        self.assertEqual(len(data), len(result))
        self.assertEqual(data[:patch.UPDATE], result[:patch.UPDATE])
        self.assertEqual(data[patch.END:0x11A950], result[patch.END:0x11A950])
        self.assertEqual(data[0x11A9D0:], result[0x11A9D0:])
        self.assertEqual(sha256(result).hexdigest(), patch.VERIFIED)

    def test_unwind_tables(self):
        original = os.getenv('MEITUAN_ORIGINAL_LIBRARY')
        if not original:
            self.skipTest('Set MEITUAN_ORIGINAL_LIBRARY to test unwinding')
        data = Path(original).read_bytes()
        result = patch.patch_bytes(data, patch.payload_regions(self.payload))

        def unwind_rows(blob):
            elf = ELFFile(BytesIO(blob))
            rows = []
            for entry in elf.get_dwarf_info().EH_CFI_entries():
                if not isinstance(entry, FDE):
                    continue
                if not patch.UPDATE <= entry['initial_location'] < patch.END:
                    continue
                for row in entry.get_decoded().table:
                    cfa = row['cfa']
                    rules = {reg: (rule.type, rule.arg) for reg, rule in row.items()
                             if isinstance(reg, int)}
                    rows.append((row['pc'], cfa.reg, cfa.offset, cfa.expr, rules))
            return rows

        self.assertEqual(unwind_rows(result), unwind_rows(self.payload.read_bytes()))


if __name__ == '__main__':
    unittest.main(verbosity=2)
