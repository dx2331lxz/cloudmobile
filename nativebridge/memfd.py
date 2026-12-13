"""ReDroid BP2A.250605.031.A3 on Linux without ashmem ioctls on memfds."""

from hashlib import sha256
from pathlib import Path
import sys


# Mirrors remote-android/redroid-patches#5 in has_memfd_support only.
# Keep the memfd creation, sizing and sealing tests. The final legacy
# ASHMEM_GET_SIZE comparison is not applicable to this host kernel.
ORIGINALS = {
    'system/lib64': '5b1c7cd44ce8ded7ff0d5cdafcb3040dce1c3d47d9f0e1d7bc6e609081fa80e4',
    'vendor/lib64': '36f7fd2d364145435af0b6a13c54fae44143d3fb936c5add89ea595ac161faba',
    'system/lib': '6560d989f788b201f0bc4101c03ed6be853dfda2aea54f90f51c2b42439d72dc',
    'vendor/lib': 'c265bad32f1be6274f2c7f60a2d30838341192f85662cc5d4d61a37ea977c1b5',
}


def adapt(root: Path) -> None:
    for directory, expected in ORIGINALS.items():
        path = root / directory / 'libcutils.so'
        data = bytearray(path.read_bytes())
        match = bytes.fromhex('b3 01 45 39 fc 74 54' if directory.endswith('64')
                              else 'b0 01 39 f7 74 48')
        if sha256(data).hexdigest() != expected or data.count(match) != 1:
            raise ValueError(f'Unverified ReDroid library: {path}')
        # Jump to the existing success path after the legacy probe.
        data[data.index(match) + len(match) - 2] = 0xEB
        path.write_bytes(data)
        path.chmod(0o644)


if __name__ == '__main__':
    adapt(Path(sys.argv[1]))
