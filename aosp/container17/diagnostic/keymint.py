"""Stage AOSP's test-only Rust KeyMint for this isolated, offline r2 userdebug build."""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

OUT = Path("out/container17")
PRODUCT = OUT / "target/product/cloudmobile_x86_64"
SOURCE = Path("hardware/interfaces/security/keymint/aidl/default")
TARGET = "android.hardware.security.keymint-service.nonsecure"
BINARY = OUT / "soong/.intermediates" / SOURCE / TARGET / "android_vendor_x86_64" / TARGET
SERVICES = {
    "android.hardware.security.keymint.IKeyMintDevice/default": 5,
    "android.hardware.security.keymint.IRemotelyProvisionedComponent/default": 3,
    "android.hardware.security.secureclock.ISecureClock/default": 1,
    "android.hardware.security.sharedsecret.ISharedSecret/default": 1,
}


def check_manifest(root):
    if root.tag != "manifest" or root.get("type") != "device":
        raise ValueError("Expected a device manifest")
    found = {}
    for hal in root:
        if hal.tag != "hal" or hal.get("format") != "aidl":
            raise ValueError("Unexpected HAL")
        if [child.tag for child in hal] not in (["name", "version", "fqname"], ["name", "fqname"]):
            raise ValueError("Unexpected HAL layout")
        name = f"{hal.findtext('name')}.{hal.findtext('fqname')}"
        if name in found:
            raise ValueError(f"Duplicate HAL {name}")
        found[name] = int(hal.findtext("version", "1"))
    if found != SERVICES:
        raise ValueError("Unexpected KeyMint instance or interface version")


def check_identity(product, apex):
    for partition in ("vendor", "system", "product", "system_ext"):
        for database in ("passwd", "group"):
            if not (product / partition / "etc" / database).is_file():
                raise ValueError("Missing product identity database")
    for tree in (product / "system", product / "vendor", product / "product",
                 product / "system_ext", *apex.iterdir()):
        etc = tree / "etc"
        for path in (etc / "passwd", etc / "group"):
            if path.is_file() and re.search(r"(^|:)2900(:|$)", path.read_text(), re.MULTILINE):
                raise ValueError(f"Reserved test identity already present in {path}")
        for path in etc.rglob("*.rc"):
            if re.search(r"(?<![a-zA-Z0-9])(?:oem_)?2900\b", path.read_text()):
                raise ValueError(f"Reserved test identity referenced by {path}")


def prepare(debug):
    apex = (debug / "apex").resolve(strict=True)
    if not (debug / "servicemanager").is_file() or not (apex / "apex-info-list.xml").is_file():
        raise ValueError("Expected a prepared diagnostic directory")
    check_identity(PRODUCT, apex)
    if (PRODUCT / "vendor/etc/vintf/manifest.xml").exists():
        raise ValueError("Refusing to shadow an existing vendor manifest")
    if json.loads((OUT / "soong/soong.cloudmobile_x86_64.variables").read_text())[
            "Release_aidl_use_unfrozen"] is not False:
        raise ValueError("Expected frozen interfaces for this r2 product")
    rc = (SOURCE / (TARGET + ".rc")).read_text()
    if rc.strip().splitlines() != [f"service vendor.keymint-default /vendor/bin/hw/{TARGET}",
                                  "    class early_hal", "    user nobody"]:
        raise ValueError("Unexpected KeyMint service configuration")
    destination = debug / "keymint"
    if destination.exists():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(dir=debug) as temp:
        stage = Path(temp) / "keymint"
        stage.mkdir()
        binary = stage / TARGET
        shutil.copyfile(BINARY, binary)
        binary.chmod(0o755)
        (stage / "keymint.rc").write_text(rc.replace("user nobody", "user 2900\n    group 2900"))
        fragments = [SOURCE / f"android.hardware.security.{hal}-service.xml"
                     for hal in ("keymint", "secureclock", "sharedsecret")]
        manifest = stage / "manifest.xml"
        subprocess.run([OUT / "host/linux-x86/bin/assemble_vintf", "-i",
                        ":".join(map(str, fragments)), "-o", manifest], check=True)
        check_manifest(ET.parse(manifest).getroot())
        for filename in ("keymint.rc", "manifest.xml"):
            (stage / filename).chmod(0o644)
        stage.rename(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("diagnostic", type=Path)
    prepare(parser.parse_args().diagnostic.resolve(strict=True))
