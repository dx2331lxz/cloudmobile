"""Bind the offline read-only AIDL fixture to the verified r2 factory set."""

import hashlib
import json
import xml.etree.ElementTree as ET

from . import module_inventory


def generate(product, config, work):
    for path, expected in (
            (config / "packages.sha256", "e36ca86780f79b938489eb79d59b7e484c549ff1118962234ec423b5fe5f0a8b"),
            (config / "apex/apex-info-list.xml", "aaca1291cdb2d3d04f9aa3f5a3e8e028542ee112d13ddc6377a0a6d146d08f69")):
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Unverified APEX input {path}")
    module_inventory.prepare(product, config, work)
    root = ET.parse(work / "apex-info-list.xml").getroot()
    if len(root) != 40:
        raise ValueError("Unexpected r2 package count")
    lines = []
    for row in root:
        item = row.attrib
        if (item["isActive"] != "true" or item["isFactory"] != "true"
                or item["preinstalledModulePath"] != item["modulePath"]):
            raise ValueError("Only active factory APEXes are supported")
        args = [json.dumps(item[key]) for key in ("moduleName", "modulePath", "versionName")]
        args.extend([str(int(item["versionCode"])), "ApexInfo::Partition::" + item["partition"]])
        lines.append("    add(" + ", ".join(args) + ");\n")
    (work / "verified_apex.inc").write_text("".join(lines))
