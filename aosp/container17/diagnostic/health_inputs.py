"""Stage the stock Health AIDL service and only its missing vendor libraries."""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess

if __package__:
    from .composer_inputs import OUT, SOONG, collect, verify
else:
    from composer_inputs import OUT, SOONG, collect, verify

SOURCE = Path("hardware/interfaces/health/aidl/default")
NAME = "android.hardware.health-service.example"
HAL = SOONG / SOURCE / NAME / "android_vendor_x86_64" / NAME
RC = SOURCE / (NAME + ".rc")
XML = SOURCE / (NAME + ".xml")


def isolated_rc(text):
    """Keep the stock service identity and log file, never import the charger."""
    service, sep, other = text.partition("\n\n")
    expected = (f"service vendor.health-default /vendor/bin/hw/{NAME}\n"
                "    class hal\n    user system\n    group system\n"
                "    capabilities WAKE_ALARM BLOCK_SUSPEND\n    file /dev/kmsg w")
    if service != expected or not sep or not other.startswith("service vendor.charger "):
        raise ValueError("Unexpected Health init configuration")
    return service.replace("    class hal", "    disabled\n    oneshot").replace(
        "capabilities WAKE_ALARM BLOCK_SUSPEND", "capabilities") + "\n"


def stage(fixture):
    verify(HAL, "7c5e2e5315be15d67a5a48f363e1619ade40a8ee7482b6dfe0b93712461a6540")
    verify(RC, "c1a8a66c52719cdce5d0d6d88b39b3e453e7f1133405371162c7b86031cb63cc")
    verify(XML, "5492e2b7c3954aa6b6362762f6c499da3652cfb81690977570edb222f7185616")
    rc = isolated_rc(RC.read_text())
    libs = collect(fixture / "render", (HAL,), fixture / "composer/vendor/lib64")
    if sorted(lib.name for lib in libs) != ["android.hardware.health-V5-ndk.so", "libpng.so"]:
        raise ValueError("Unexpected Health dependency delta")
    dest = fixture / "health/vendor"
    for directory in ("bin/hw", "lib64", "etc/vintf/manifest"):
        (dest / directory).mkdir(parents=True)
    xml = dest / "etc/vintf/manifest" / XML.name
    subprocess.run([OUT / "host/linux-x86/bin/assemble_vintf", "-i", XML, "-o", xml], check=True)
    verify(xml, "56fb94fe88596561b53458ccb8d565b200a2b4f308704e56474993ee7668e91b")
    xml.chmod(0o444)
    with (dest.parent / "health.rc").open("x") as output:
        output.write(rc)
    for src in [HAL, *libs]:
        dst = dest / ("bin/hw" if src == HAL else "lib64") / src.name
        shutil.copyfile(src, dst)
        dst.chmod(0o555 if src == HAL else 0o444)
        print(hashlib.sha256(dst.read_bytes()).hexdigest(), str(src), sep="  ")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    stage(parser.parse_args().fixture)
