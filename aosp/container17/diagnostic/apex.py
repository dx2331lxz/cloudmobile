"""Stage only the installed packages from a verified container17 rootfs for read-only diagnostics."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
import zipfile


PACKAGE = re.compile(r"(system|system_ext|product|vendor)/apex/([a-zA-Z0-9_.-]+)\.(c?apex)")
HOST = Path("out/container17/host/linux-x86/bin")
REQUIRED = {"com.android.runtime", "com.android.art", "com.android.i18n", "com.android.sdkext"}


def describe(manifest, path, modules):
    match = PACKAGE.fullmatch(path)
    if not match or not match[2].startswith("com.") or match[2] != manifest["name"]:
        raise ValueError(f"Unexpected APEX name: {path}")
    name = match[2]
    if name in modules or int(manifest["version"]) <= 0 or manifest.get("provideSharedApexLibs"):
        raise ValueError(f"Duplicate or unsupported APEX: {name}")
    modules.add(name)
    return dict(moduleName=name, modulePath="/" + path, preinstalledModulePath="/" + path,
                versionCode=str(int(manifest["version"])), versionName=manifest.get("versionName", ""),
                isFactory="true", isActive="true", provideSharedApexLibs="false", partition=match[1].upper())


def extract(package, path, dest, modules):
    command = [HOST / "deapexer", "--debugfs_path", HOST / "debugfs_static",
               "--fsckerofs_path", HOST / "fsck.erofs"]
    manifest = json.loads(subprocess.check_output([*command, "info", package]))
    attributes = describe(manifest, path, modules)
    target = dest / attributes["moduleName"]
    if package.suffix == ".capex":
        original = package.with_suffix(".apex")
        with zipfile.ZipFile(package) as outer:
            with outer.open("original_apex") as inp, original.open("xb") as out:
                shutil.copyfileobj(inp, out)
        package = original
    with zipfile.ZipFile(package) as archive:
        expected = archive.read("apex_manifest.pb")
    subprocess.run([*command, "extract", package, target], check=True)
    actual = target / "apex_manifest.pb"
    if actual.is_symlink() or not expected or actual.read_bytes() != expected:
        raise ValueError(f"APEX payload manifest mismatch: {path}")
    return attributes


def stage(stream, work):
    dest = work / "apex"
    if dest.exists():
        raise FileExistsError(dest)
    modules = set()
    info = ET.Element("apex-info-list")
    checksums = []
    with tempfile.TemporaryDirectory(dir=work) as temp:
        payloads = Path(temp) / "apex"
        payloads.mkdir(mode=0o755)
        with tarfile.open(fileobj=stream, mode="r|", bufsize=1024 * 1024) as archive:
            for member in archive:
                path = member.name.removeprefix("./")
                if not path.endswith((".apex", ".capex")):
                    continue
                if not PACKAGE.fullmatch(path) or not member.isfile():
                    raise ValueError(f"Unexpected package location: {path}")
                package = Path(temp) / Path(path).name
                with package.open("xb") as output:
                    shutil.copyfileobj(archive.extractfile(member), output)
                with package.open("rb") as data:
                    digest = hashlib.file_digest(data, "sha256").hexdigest()
                checksums.append(f"{digest}  {path}\n")
                attrs = extract(package, path, payloads, modules)
                ET.SubElement(info, "apex-info", attrs)
        if REQUIRED - modules:
            raise ValueError(f"Missing APEX packages: {sorted(REQUIRED - modules)}")
        for rel in ("com.android.runtime/bin/linker64", "com.android.runtime/bin/linkerconfig",
                    "com.android.sdkext/bin/derive_classpath", "com.android.art/bin/dex2oat64"):
            binary = payloads / rel
            if binary.is_symlink() or not binary.is_file() or not binary.stat().st_mode & 0o111:
                raise ValueError(f"Missing APEX executable: {rel}")
        ET.indent(info)
        ET.ElementTree(info).write(payloads / "apex-info-list.xml", encoding="utf-8", xml_declaration=True)
        (work / "packages.sha256").write_text("".join(checksums))
        payloads.rename(dest)
    print(f"Verified payload manifests for {len(modules)} installed packages")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    stage(sys.stdin.buffer, args.directory.resolve())
