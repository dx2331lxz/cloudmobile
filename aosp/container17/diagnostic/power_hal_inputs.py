"""Stage r2's original Power HAL as a read-only delta over the joint graphics stack."""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess

from composer_inputs import OUT, SOONG, collect, verify

SOURCE = Path("hardware/interfaces/power/aidl/default")
NAME = "android.hardware.power-service.example"
HAL = SOONG / SOURCE / NAME / "android_vendor_x86_64" / NAME


def stage(fixture):
    verify(HAL, "993ca646cd2dbfab389126d487e554190b7ab4904c4aa21f902b9c5004f5d10d")
    rc = SOURCE / "power-default.rc"
    xml = SOURCE / "power-default.xml"
    verify(rc, "12326790b57d19de204ad26bfd9f12381c1b9d6becf0409686cce6dcdb2d8c70")
    verify(xml, "31292ec20cb010484cfa17d64bc280f7d1fd15d3c7cee87022a698928820b34a")
    libs = collect(fixture / "render", (HAL,), fixture / "composer/vendor/lib64")
    if sorted(lib.name for lib in libs) != ["android.hardware.common.fmq-V1-ndk.so",
                                            "android.hardware.power-V7-ndk.so", "libfmq.so"]:
        raise ValueError("Unexpected Power HAL vendor inputs")
    dest = fixture / "power-hal/vendor"
    for directory in ("bin/hw", "lib64", "etc/vintf/manifest"):
        (dest / directory).mkdir(parents=True)
    fragment = dest / "etc/vintf/manifest" / xml.name
    subprocess.run([OUT / "host/linux-x86/bin/assemble_vintf", "-i", xml, "-o", fragment], check=True)
    verify(fragment, "15db679648069f9c3bca9aaa7f348f010950fffaa1afb72e4241bd71330255ef")
    fragment.chmod(0o444)
    with (dest.parent / "power.rc").open("x") as output:
        output.write(rc.read_text().replace("    class hal", "    disabled\n    oneshot").rstrip()
                     + "\n    capabilities\n")
    for src in [HAL, *libs]:
        dst = dest / ("bin/hw" if src == HAL else "lib64") / src.name
        shutil.copyfile(src, dst)
        dst.chmod(0o555 if src == HAL else 0o444)
        print(hashlib.sha256(dst.read_bytes()).hexdigest(), str(src), sep="  ")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    stage(parser.parse_args().fixture)
