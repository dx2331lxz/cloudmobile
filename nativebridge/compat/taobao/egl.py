"""Add the missing ANGLE uniform-location binding to the API 36 r07 EGL proxy."""

import argparse
import hashlib
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ORIGINAL = 'cf82d6016dfd76544bfc112a7993e1918e762e6700c3292045669f29c5d79f49'
PATCHED = '8fbe93a6fe6dc7b183cb7e43e88f16ba479d34c6a9d81b3ac7f0ae407fe95dcb'
NAME, LOOKUP, CHECK = 0x37108, 0x38680, 0x57FE0


def tool(name: str, formula: str) -> str:
    program = shutil.which(name)
    if program:
        return program
    for prefix in ('/opt/homebrew', '/usr/local'):
        path = Path(prefix) / 'opt' / formula / 'bin' / name
        if path.is_file():
            return str(path)
    raise FileNotFoundError(name)


def assemble() -> bytes:
    with tempfile.TemporaryDirectory() as directory:
        obj = Path(directory) / 'lookup.o'
        binary = Path(directory) / 'lookup.bin'
        subprocess.run([
            tool('clang', 'llvm'), '--target=x86_64-linux-android36', '-c',
            HERE / 'egl_lookup.S', '-o', obj,
        ], check=True)
        subprocess.run([
            tool('ld.lld', 'lld'), '--oformat=binary', '-T', HERE / 'egl_lookup.ld',
            obj, '-o', binary,
        ], check=True)
        return binary.read_bytes()


def adapt(original: bytes) -> bytes:
    if hashlib.sha256(original).hexdigest() != ORIGINAL:
        raise ValueError('Expected the unmodified API 36 r07 x86_64 EGL proxy')
    code = assemble()
    result = bytearray(original)
    # The first and third ranges fit entirely in the padding immediately
    # after existing R and RX segments. No writable executable mappings.
    for start, length in ((NAME, 30), (LOOKUP, 16), (CHECK, 31)):
        offset = start - NAME
        result[start:start + length] = code[offset:offset + length]
    # ELF64 PT_LOAD p_filesz and p_memsz. All original virtual addresses,
    # alignment, permissions, relocations and file offsets stay unchanged.
    for index, size in ((1, NAME + 30), (2, 0x20000)):
        struct.pack_into('<QQ', result, 64 + index * 56 + 32, size, size)
    if hashlib.sha256(result).hexdigest() != PATCHED:
        raise ValueError('Unexpected output from the EGL proxy build')
    return bytes(result)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = adapt(args.original.read_bytes())
    with args.output.open('xb') as output:
        output.write(result)
    print(f'{PATCHED}  {args.output}')


if __name__ == '__main__':
    main()
