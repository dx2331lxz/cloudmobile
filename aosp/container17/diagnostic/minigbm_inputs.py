"""Stage the minigbm allocator, mapper and vendor dependency delta over Ranchu."""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess

from composer_inputs import OUT, SOONG, collect, verify

SOURCE = Path("external/minigbm/cros_gralloc")
NAME = "android.hardware.graphics.allocator-service.minigbm"
ALLOCATOR = SOONG / SOURCE / "aidl" / NAME / "android_vendor_x86_64" / NAME
MAPPER = SOONG / SOURCE / "mapper_stablec/mapper.minigbm/android_vendor_x86_64_shared/mapper.minigbm.so"
FRAGMENTS = {
    "aidl/allocator.xml": "7f2924173b7b9a4ec765986032fda70c67dba08bc1b1241505be2aaa3f20454a",
    "mapper_stablec/mapper.minigbm.xml": "89ea599e25d05f4316d88982b4ea9aa817add552da1817895d5e104e3a33d4c6",
}


def stage(fixture):
    verify(ALLOCATOR, "4606bb65ab9f362380de6e6639996790fd0b176c034c8cfe5f9db7428b8a44fb")
    verify(MAPPER, "d8586dfd1a62e1ea15627cac201c26608e927c7ee454b92369aef1dfdfe61351")
    libs = collect(fixture / "render", (MAPPER, ALLOCATOR), fixture / "composer/vendor/lib64")
    dest = fixture / "minigbm/vendor"
    for directory in ("bin/hw", "lib64", "etc/vintf/manifest"):
        (dest / directory).mkdir(parents=True)
    for fragment, checksum in FRAGMENTS.items():
        src = SOURCE / fragment
        xml = dest / "etc/vintf/manifest" / src.name
        subprocess.run([OUT / "host/linux-x86/bin/assemble_vintf", "-i", src, "-o", xml], check=True)
        verify(xml, checksum)
        xml.chmod(0o444)
    for src in [ALLOCATOR, MAPPER, *libs]:
        dst = dest / ("bin/hw" if src == ALLOCATOR else "lib64") / src.name
        shutil.copyfile(src, dst)
        dst.chmod(0o555 if src == ALLOCATOR else 0o444)
        print(hashlib.sha256(dst.read_bytes()).hexdigest(), str(src), sep="  ")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    stage(parser.parse_args().fixture)
