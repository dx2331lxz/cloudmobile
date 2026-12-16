"""Verify an Android 17 QPR2 repo export or product-specific boot properties."""

import argparse
import hashlib
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

LOCK = Path(__file__).with_name("android-17.0.0_r2.xml")
LOCK_SHA256 = "aad9bc2e6687c025a5ba582506fac507fa05a88306f913c2787092f5404bc45f"
SAMPLE = {"build/make", "build/release", "build/soong", "device/google/cuttlefish"}
EXPECTED = {
    "sys.boot_completed": "1",
    "ro.build.version.release": "17",
    "ro.build.version.codename": "REL",
    "ro.build.version.sdk": "37",
    "ro.build.version.sdk_full": "37.2",
    "ro.build.version.security_patch": "2026-12-05",
    "ro.build.id": "CP4A.261205.010",
    "ro.build.type": "userdebug",
    "ro.product.cpu.abi": "x86_64",
    "ro.product.device": "vsoc_x86_64",
    "ro.dalvik.vm.native.bridge": "0",
}


def projects(source):
    result = {}
    for project in ET.parse(source).findall("project"):
        path = project.get("path", project.attrib["name"])
        revision = project.get("revision", "")
        if path in result or not re.fullmatch("[0-9a-f]{40}", revision):
            raise ValueError(f"duplicate or unpinned project: {path}")
        result[path] = (project.attrib["name"], revision)
    return result


def check_lock():
    if hashlib.sha256(LOCK.read_bytes()).hexdigest() != LOCK_SHA256:
        raise ValueError("unexpected reference manifest digest")


def verify_manifest(actual, sample=False):
    check_lock()
    expected = projects(LOCK)
    if sample:
        expected = {p: expected[p] for p in SAMPLE}
    found = projects(actual)
    changed = sorted(p for p in expected.keys() | found.keys()
                     if expected.get(p) != found.get(p))
    if changed:
        raise ValueError(f"{len(changed)} missing, extra or changed projects: {changed[:8]}")
    return len(found)


def verify_boot(properties, fingerprint):
    _verify_properties(properties, fingerprint, r"[^/\s]+/aosp_cf_x86_64_phone/vsoc_x86_64", EXPECTED)


def verify_container_properties(properties, fingerprint):
    name = "cloudmobile_x86_64"
    expected = {**EXPECTED, "ro.product.device": name, "ro.product.name": name,
                "init.svc.bootanim": "stopped", "service.bootanim.exit": "1",
                "ro.vendor.build.security_patch": EXPECTED["ro.build.version.security_patch"]}
    _verify_properties(properties, fingerprint, f"CloudMobile/{name}/{name}", expected)


def _verify_properties(properties, fingerprint, prefix, required):
    match = re.fullmatch(prefix + r":17/CP4A\.261205\.010/([^/:\s]+):userdebug/[^/\s]+", fingerprint)
    if not match:
        raise ValueError(f"unexpected build fingerprint: {fingerprint!r}")
    expected = dict(required)
    expected["ro.build.fingerprint"] = fingerprint
    expected["ro.build.version.incremental"] = match.group(1)
    props = {}
    for line in properties.splitlines():
        item = re.fullmatch(r"\[([^\]]+)\]: \[(.*)\]", line)
        if item and item[1] in expected:
            if item[1] in props:
                raise ValueError(f"duplicate property: {item[1]}")
            props[item[1]] = item[2]
    errors = [f"{k}: expected {v}, got {props.get(k)!r}"
              for k, v in expected.items() if props.get(k) != v]
    if errors:
        raise ValueError("\n".join(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("lock", help="check the manifest before downloading")
    check = commands.add_parser("manifest", help="check a repo manifest -r export")
    check.add_argument("actual", type=Path)
    check.add_argument("--sample", action="store_true", help="check only the four smoke-test projects")
    for name, product in (("boot", "Cuttlefish"), ("container-properties", "CloudMobile")):
        boot = commands.add_parser(name, help=f"check getprop against local {product} build")
        boot.add_argument("properties", type=Path)
        boot.add_argument("fingerprint", type=Path)
    args = parser.parse_args()
    if args.command == "lock":
        check_lock()
    elif args.command == "manifest":
        count = verify_manifest(args.actual, args.sample)
        print(f"Verified {count} projects ({'sample only' if args.sample else 'Linux default'}).")
    elif args.command == "container-properties":
        verify_container_properties(args.properties.read_text(), args.fingerprint.read_text().strip())
        print("Verified container build properties only. Check Binder, display and isolation separately.")
    else:
        verify_boot(args.properties.read_text(errors="replace"), args.fingerprint.read_text().strip())
        print("Verified Android 17 QPR2 native reference boot and fingerprint.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, ET.ParseError, OSError) as error:
        sys.exit(str(error))
