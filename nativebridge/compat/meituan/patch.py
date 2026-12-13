"""Build a version-locked, reversible SHA-256 compatibility patch.

No APKs or third-party libraries are distributed with this tool.
The input must be an authorized copy of the exact verified dynamic library.
"""

import argparse
from hashlib import sha256
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from elftools.elf.elffile import ELFFile
from elftools.dwarf.callframe import FDE

from install import ORIGINAL as ORIGINAL_SHA256, VERIFIED

UPDATE = 0x86C08
FINAL = 0x86ED8
END = 0x87424
SOURCE = Path(__file__).resolve().parent


def tool(name, explicit=None):
    """Find an explicitly selected or PATH/Homebrew LLVM tool."""
    candidates = [explicit] if explicit else [
        f'/opt/homebrew/opt/llvm/bin/{name}',
        f'/opt/homebrew/opt/lld/bin/{name}', shutil.which(name),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    raise ValueError(f'{name} is required. Set its command-line option or PATH.')


def build(directory, clang=None, linker=None):
    """Compile freestanding baseline ARMv8 code at the original entry points."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    obj = directory / 'sha256.o'
    elf = directory / 'sha256.elf'
    subprocess.run([
        tool('clang', clang), '--target=aarch64-linux-android',
        '-march=armv8-a', '-mgeneral-regs-only', '-Oz', '-ffreestanding',
        '-fno-builtin', '-fno-stack-protector', '-funwind-tables',
        '-fno-ident',
        '-c', str(SOURCE / 'sha256.c'), '-o', str(obj),
    ], check=True)
    subprocess.run([
        tool('ld.lld', linker), '-T', str(SOURCE / 'layout.ld'),
        '--entry=portable_update', '--no-undefined', '-o', str(elf), str(obj),
    ], check=True)
    return elf


def payload_regions(payload):
    """Validate the linked payload and retain only the two reserved sections."""
    with Path(payload).open('rb') as stream:
        elf = ELFFile(stream)
        if elf['e_machine'] != 'EM_AARCH64' or not elf.little_endian:
            raise ValueError('Payload is not little-endian AArch64')
        if any(section['sh_type'] in ('SHT_REL', 'SHT_RELA')
               and section['sh_size'] for section in elf.iter_sections()):
            raise ValueError('Payload still has unresolved relocations')
        symbols = elf.get_section_by_name('.symtab')
        for name, expected in [('portable_update', UPDATE),
                               ('portable_final', FINAL)]:
            symbol = symbols.get_symbol_by_name(name)
            if not symbol or symbol[0]['st_value'] != expected:
                raise ValueError(f'Unexpected address for {name}')
        regions = []
        for name, start, stop in [('.update', UPDATE, FINAL),
                                  ('.final', FINAL, END)]:
            section = elf.get_section_by_name(name)
            data = section.data()
            if section['sh_addr'] != start or start + len(data) > stop:
                raise ValueError(f'{name} exceeds the verified code range')
            regions.append((start, data))
        # Keep stack unwinding consistent with the replacement functions.
        # Both original FDE slots are 64 bytes. Merge the adjacent update and
        # transform FDEs so the existing sorted lookup table remains valid.
        frame = elf.get_section_by_name('.eh_frame')
        entries = [entry for entry in elf.get_dwarf_info().EH_CFI_entries()
                   if isinstance(entry, FDE)]
        update, transform, final = sorted(entries, key=lambda item: item['initial_location'])
        if (update['initial_location'] != UPDATE or final['initial_location'] != FINAL
                or transform['initial_location'] != UPDATE + update['address_range']
                or transform['initial_location'] + transform['address_range'] > FINAL
                or FINAL + final['address_range'] > END):
            raise ValueError('Unexpected unwind function layout')
        for entry in entries:
            cie = entry.cie
            if (cie['code_alignment_factor'], cie['data_alignment_factor'],
                cie['return_address_register'], cie['augmentation']) != (1, -4, 30, b'zR'):
                raise ValueError('Unexpected unwind encoding')

        def body(entry):
            raw = frame.data()[entry.offset:entry.offset + entry['length'] + 4]
            if raw[16] != 0:
                raise ValueError('Unexpected unwind augmentation')
            padding = 0
            for instruction in reversed(entry.instructions):
                if instruction.opcode != 0:
                    break
                padding += 1
            return raw[17:len(raw) - padding if padding else len(raw)]

        current = update.get_decoded().table[-1]['pc']
        distance = transform['initial_location'] - current
        if not 0 <= distance <= 255:
            raise ValueError('Unexpected update unwind instruction range')
        merged = (b'\x0a' + body(update) + b'\x02' + bytes([distance]) +
                  b'\x0b' + body(transform))
        ranges = [(0x11A950, UPDATE, transform['initial_location'] +
                   transform['address_range'] - UPDATE, merged),
                  (0x11A990, FINAL, final['address_range'], body(final))]
        for offset, address, length, instructions in ranges:
            if 17 + len(instructions) > 64:
                raise ValueError('Replacement unwind data exceeds original slot')
            # Preserve the original CIE pointer and PC-relative start address.
            regions.append((offset, (address, length, instructions)))
        return regions


def patch_bytes(original, regions):
    """Patch verified code and unwind slots, preserving all other bytes."""
    if sha256(original).hexdigest() != ORIGINAL_SHA256:
        raise ValueError('Unverified libmquic.so. Refusing to patch this version.')
    result = bytearray(original)
    for address, data in regions:
        if isinstance(data, tuple):
            start, length, instructions = data
            if (address, start) not in [(0x11A950, UPDATE), (0x11A990, FINAL)]:
                raise ValueError('Unrecognized unwind slot')
            record = bytearray(original[address:address + 64])
            if (struct.unpack_from('<I', record)[0] != 60 or
                address + 8 + struct.unpack_from('<i', record, 8)[0] != start):
                raise ValueError('Original unwind slot does not match')
            struct.pack_into('<I', record, 12, length)
            record[17:] = instructions + b'\0' * (47 - len(instructions))
            result[address:address + 64] = record
            continue
        # This exact ELF has a single RX load segment with p_offset == p_vaddr.
        if not UPDATE <= address < address + len(data) <= END:
            raise ValueError('Payload write outside the verified functions')
        result[address:address + len(data)] = data
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--clang')
    parser.add_argument('--linker')
    args = parser.parse_args()
    if args.output.exists() or args.output.resolve() == args.input.resolve():
        parser.error('Output must be a new file. Keep the original for rollback.')
    original = args.input.read_bytes()
    if sha256(original).hexdigest() != ORIGINAL_SHA256:
        parser.error('Input hash does not match the verified version')
    with tempfile.TemporaryDirectory() as directory:
        payload = build(directory, args.clang, args.linker)
        result = patch_bytes(original, payload_regions(payload))
    with args.output.open('xb') as stream:
        stream.write(result)
    print(f'Original SHA256 {ORIGINAL_SHA256}')
    print(f'Patched SHA256  {sha256(result).hexdigest()}')
    if sha256(result).hexdigest() != VERIFIED:
        print('Local build differs from the tested build. install.py will reject it.')


if __name__ == '__main__':
    main()
