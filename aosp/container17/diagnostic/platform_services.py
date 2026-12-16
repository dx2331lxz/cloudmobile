"""Generate only the reviewed r2 platform registration subset for the offline fixture."""

import hashlib
from pathlib import Path
import re
import subprocess


EXCLUDED = {"android.system.vmtethering.IVmTethering", "ranging", "supervision"}
NAMES_DIGEST = "404e1c0a8366bdba8352b445539033e63ce6289337d503e4d906436e3a73277b"


def matching_services(lines, types):
    names = set()
    seen = set()
    for line in lines:
        line = line.partition("#")[0].strip()
        if not line:
            continue
        match = re.fullmatch(r"([A-Za-z0-9_.:/-]+|\*)\s+u:object_r:(\w+):s0", line)
        if not match or match[1] in seen:
            raise ValueError("Malformed or duplicate r2 service mapping")
        seen.add(match[1])
        if match[2] in types and match[1] not in EXCLUDED and match[1] != "*":
            names.add(match[1])
    return sorted(names)


def approved_names(lines, types):
    names = matching_services(lines, types)
    data = "".join(name + "\n" for name in names).encode("ascii")
    if len(names) != 284 or hashlib.sha256(data).hexdigest() != NAMES_DIGEST:
        raise ValueError("Unreviewed platform service list")
    return names


def generate(out, destination):
    product = out / "target/product/cloudmobile_x86_64"
    policy = product / "vendor/etc/selinux/precompiled_sepolicy"
    contexts = product / "system/etc/selinux/plat_service_contexts"
    analyzer = out / "host/linux-x86/bin/sepolicy-analyze"
    rules = Path("system/sepolicy/private/system_server.te")
    for path, expected in (
            (policy, "9a9ba87a6597f02d6d90700d7888f0ad425a83d6c2d2a6afb071791937d31267"),
            (contexts, "746da7c95fe518671df27061f8014bc24df016744f8765bd03f0626d86315dd1"),
            (rules, "5f9be862aa0b057b00ac2f7579bcc8ff28e9cb593402b0fb99205224d5f9f127"),
            (analyzer, "479ffe4ffb435e7f1b29190fae55f91ec71724a4bc8c9419a90d939ed706d663")):
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Different policy input: {path}")
    if "add_service(system_server, system_server_service);" not in rules.read_text().splitlines():
        raise ValueError("Missing r2 system_server rule")
    types = subprocess.check_output([analyzer, policy, "attribute", "system_server_service"], text=True)
    names = approved_names(contexts.read_text().splitlines(), set(types.splitlines()))
    destination.write_text("".join(f'    "{name}",\n' for name in names))
