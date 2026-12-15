"""Bind the offline diagnostic to the exact verified APEX set and predict its module DER."""

import hashlib
from io import BytesIO
import re
import subprocess
import xml.etree.ElementTree as ET
import zipfile

from .apex import HOST, REQUIRED, describe


def field(tag, value):
    size = len(value)
    length = size.to_bytes(max(1, (size.bit_length() + 7) // 8), "big")
    return bytes([tag]) + (bytes([128 + len(length)]) if size >= 128 else b"") + length + value


def module_der(entries):
    # maintenance.rs uses DerOrd on the name OCTET STRING only, even when
    # different version widths change the outer SEQUENCE lengths.
    items = []
    for name, version in entries.items():
        if not 0 < version < 2**63:
            raise ValueError("Invalid module version")
        key = field(4, name.encode("ascii"))
        integer = version.to_bytes(version.bit_length() // 8 + 1, "big")
        items.append((key, field(48, key + field(2, integer))))
    return field(49, b"".join(item for _, item in sorted(items)))


def inventory(xml, trusted):
    root = ET.fromstring(xml)
    if root.tag != "apex-info-list" or root.attrib:
        raise ValueError("Unexpected APEX list")
    names, entries = set(), {}
    for item in root:
        path = item.get("modulePath", "").removeprefix("/")
        if item.tag != "apex-info" or len(item) or path not in trusted:
            raise ValueError("Unexpected APEX")
        manifest = trusted[path]
        if describe(manifest, path, names) != item.attrib:
            raise ValueError(f"APEX metadata mismatch: {path}")
        entries[manifest["name"]] = int(manifest["version"])
    if not REQUIRED <= names or len(trusted) != len(entries):
        raise ValueError("Incomplete APEX inventory")
    return entries


def package_manifest(package):
    with zipfile.ZipFile(package) as archive:
        if package.suffix == ".apex":
            return archive.read("apex_manifest.pb")
        with zipfile.ZipFile(BytesIO(archive.read("original_apex"))) as nested:
            return nested.read("apex_manifest.pb")


def prepare(product, config, dest):
    import json

    apex = config / "apex"
    trusted, hashes = {}, {}
    packages = {p.relative_to(product).as_posix(): p
                for partition in ("system", "system_ext", "vendor", "product")
                for p in (product / partition / "apex").glob("*") if p.suffix in (".capex", ".apex")}
    for line in (config / "packages.sha256").read_text().splitlines():
        digest, path = line.split("  ")
        package = packages.pop(path)
        with package.open("rb") as data:
            if hashlib.file_digest(data, "sha256").hexdigest() != digest:
                raise ValueError(f"Package digest mismatch: {path}")
        pb = package_manifest(package)
        name = package.stem
        deployed = apex / name / "apex_manifest.pb"
        if (apex / name).is_symlink() or deployed.is_symlink() or not pb or deployed.read_bytes() != pb:
            raise ValueError(f"Active manifest mismatch: {path}")
        text = subprocess.check_output([HOST / "aprotoc", "--decode=apex.proto.ApexManifest",
                                        "system/apex/proto/apex_manifest.proto"], input=pb).decode()
        manifest = json.loads(subprocess.check_output([HOST / "deapexer", "info", package]))
        if (re.findall(r'^name: "([^"]+)"$', text, re.M) != [name] or
                re.findall(r"^version: (\d+)$", text, re.M) != [str(manifest["version"])]):
            raise ValueError(f"Inner APEX name/version mismatch: {path}")
        trusted[path] = manifest
        hashes[name] = hashlib.sha256(pb).hexdigest()
    xml = (apex / "apex-info-list.xml").read_bytes()
    entries = inventory(xml, trusted)
    if packages or {p.name for p in apex.iterdir()} != set(entries) | {"apex-info-list.xml"}:
        raise ValueError("Unexpected active packages")
    der = module_der(entries)
    (dest / "modules.der").write_bytes(der)
    (dest / "modules.sha256").write_text(hashlib.sha256(der).hexdigest() + "\n")
    # Bind the parser to the exact serialized XML and inner payload manifests.
    (dest / "apex-info-list.xml").write_bytes(xml)
    (dest / "manifests.txt").write_text("".join(f"{n} {hashes[n]}\n" for n in entries))
    print(f"Verified {len(entries)} modules, DER bytes={len(der)} sha256={hashlib.sha256(der).hexdigest()}",
          flush=True)
