"""Stage the opt-in user-0 fixture in an already validated r2 maintenance copy."""

import hashlib
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
KEYSTORE = Path("system/security/keystore2")
SOURCES = {
    "security_level.rs": "4408c8dcbf64294cd533527e47d74da9ba2f7886e50b508dbf14844bf6cadc6a",
    "service.rs": "5fcc0041e5f65110e17285e92a8e06f9a4a32b944fe6a2768b9cd86cdf7f3532",
    "maintenance.rs": "7ff51384dac68080521bcfa37e82ab3a68ea17da4897784131a274001de34e18",
    "authorization.rs": "747c3649f450eb85bf0cf99a73bb96d1d5b00571f60d0080778edaeeb944ca4a",
    "operation.rs": "104f32cfb6b96cbea1184fe2047867bf220764366d6c51373634589f6dc0ca8a",
    "globals.rs": "d98044a9563f419132690c9821b907458165ea10a6c5922a2f3a5efcdd362e4e",
}
MAINTENANCE_COPY = {
    "maintenance.rs": "018cadece042ce93d7683459d34b4cfb6168b003f97c876184987bf5f98de3f4",
    "globals.rs": "c6ea87c253187332802aa5d646181a71deb88d506d3a4890847577c3e593a084",
}


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Missing or repeated maintenance anchor")
    return text.replace(old, new)


def checked(path, digest):
    if not path.is_file() or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected r2 keystore input {path.name}")


def stage(root, work):
    original = root / KEYSTORE
    private = work / "src"
    for name, digest in SOURCES.items():
        checked(original / "src" / name, digest)
        copy = private / name
        checked(copy, MAINTENANCE_COPY.get(name, digest))
        if not copy.resolve().is_relative_to(work.resolve()) or copy.stat().st_nlink != 1:
            raise ValueError("Private copy required")
    aidl = original / "aidl/android/security"
    checked(aidl / "maintenance/IKeystoreMaintenance.aidl",
            "b16d2b2ee369c0061ce927254d7156dd8ef098cfd7319da490351073e262cc45")
    checked(aidl / "authorization/IKeystoreAuthorization.aidl",
            "8378a71d611eaf5b48988e7c3cc4b49e3539391d546aebf856b348dcfecedac9")
    module = private / "maintenance"
    offline = module / "offline.rs"
    checked(offline, hashlib.sha256((HERE / "offline.rs").read_bytes()).hexdigest())
    if module.is_symlink() or offline.stat().st_nlink != 1:
        raise ValueError("Private module required")
    source = replace_once(offline.read_text(), "    Ok(result)\n}",
                          "    super::first_user::preflight()?;\n    Ok(result)\n}")
    for name in ("first_user.rs", "first_user_policy.rs"):
        dest = module / name
        if dest.exists() or dest.is_symlink():
            raise ValueError("First-user module already present")
        shutil.copyfile(HERE / "nas" / name, dest)
    subprocess.run(["patch", "--batch", "--fuzz=0", "-p1", "-i", HERE / "nas/first_user.patch"],
                   cwd=work, check=True)
    offline.write_text(source)
