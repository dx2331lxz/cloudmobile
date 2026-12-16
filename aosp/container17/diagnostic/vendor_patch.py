"""Recreate the one-line read-only overlay for the original container17 vendor image."""

import argparse
from datetime import date
from pathlib import Path
import shlex

VENDOR = "ro.vendor.build.security_patch="


def properties(text):
    pairs = [item.split("=", 1) for item in shlex.split(text)]
    values = dict(pairs)
    if (len(values) != len(pairs) or set(values) != {
            "TARGET_PRODUCT", "PLATFORM_SECURITY_PATCH", "VENDOR_SECURITY_PATCH",
            "BOOT_SECURITY_PATCH", "ADDITIONAL_VENDOR_PROPERTIES"} or
            values["TARGET_PRODUCT"] != "cloudmobile_x86_64" or values["BOOT_SECURITY_PATCH"]):
        raise ValueError("Unexpected product variables")
    return values


def overlay(system, vendor, before, after):
    old, new = properties(before), properties(after)
    patch = new["PLATFORM_SECURITY_PATCH"]
    if (date.fromisoformat(patch).isoformat() != patch or old["PLATFORM_SECURITY_PATCH"] != patch
            or old["VENDOR_SECURITY_PATCH"] or new["VENDOR_SECURITY_PATCH"] != patch):
        raise ValueError("Unexpected security patch levels")
    key = b"ro.build.version.security_patch="
    if [line for line in system.splitlines() if line.startswith(key)] != [key + patch.encode()]:
        raise ValueError("Platform date does not match system/build.prop")
    props = old["ADDITIONAL_VENDOR_PROPERTIES"].split()
    if ([p for p in props if p.startswith(VENDOR)] != [VENDOR]
            or [VENDOR + patch if p == VENDOR else p for p in props]
            != new["ADDITIONAL_VENDOR_PROPERTIES"].split()):
        raise ValueError("Unexpected vendor property changes")
    key = VENDOR.encode()
    if [line for line in vendor.splitlines(keepends=True) if line.startswith(key)] != [key + b"\n"]:
        raise ValueError("Expected a single empty vendor date")
    return b"".join(key + patch.encode() + b"\n" if line == key + b"\n" else line
                    for line in vendor.splitlines(keepends=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("product", "before", "after", "destination"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    data = overlay((args.product / "system/build.prop").read_bytes(),
                   (args.product / "vendor/build.prop").read_bytes(),
                   args.before.read_text(), args.after.read_text())
    with args.destination.open("xb") as output:
        output.write(data)
    args.destination.chmod(0o644)
