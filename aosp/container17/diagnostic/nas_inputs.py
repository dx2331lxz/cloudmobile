"""Prepare only the r2 source copies used by the offline NAS diagnostic."""

import argparse
import hashlib
from pathlib import Path
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent / "nas"
GBM = Path("external/minigbm")
DUMB = GBM / "dumb_driver.c"
DRIVER = GBM / "cros_gralloc/cros_gralloc_driver.cc"
MODULE = Path("hardware/interfaces/audio/aidl/default/Module.cpp")
CONFIG = Path("frameworks/av/services/audiopolicy/config")
TABLES = CONFIG / "default_volume_tables.xml"
VOLUMES = CONFIG / "audio_policy_volumes.xml"
COMPANION = Path("frameworks/native/data/etc/android.software.companion_device_setup.xml")
HELPER = Path("packages/modules/Connectivity/bpf/dns_helper/include/DnsHelperPublic.h")
INPUTS = {
    DUMB: "d778e831ef75778ac4e2b3582f6d291807a70d51673cb9e370bc39dabef20b32",
    DRIVER: "401650223bc18bef891b047b73accab7acd8d0aa65c2da017017be1c59544984",
    MODULE: "21aafb8f52d9ed64f66d1a72fd8d7d0458a6b15015355d31db354a517af1afa8",
    TABLES: "9b865f9fe272bdd0f23357f630da21ffd73742358e7e33bfcdf6c853e9e59f79",
    VOLUMES: "c76950c2751984d6edc10c892068e2dce1bfdc9ee4622a8a01a082ae3cb017b5",
    COMPANION: "c00547417ecc2f47dafa32fa8f72779059cf1e9e57cae87ff1bb38bc95a19233",
    HELPER: "31a468d63ce6d4d6e9031af21e45a61f46e3c98d16814dd37dd22bd521249e15",
}
OUTPUTS = {
    DUMB.name: "9995cab7755c35c61874c262ccab06f12427ab4dbb5ffb7d14066a94c02a39f8",
    DRIVER.name: "1b56a60fe6358b1eede0a4694b82ff87cf6e39e32b0549631540fd4902fc3183",
    MODULE.name: "822b1c27ac4f0758b0dcfb2212f606db0e4f2a4c51ba2286a239f8a18c4d0599",
    "phone_curves.inc": "b92863708e41dbc2771ea767bde39cd49a771fb9746eb22b9f9af4bad7aa661d",
}
CATEGORIES = {"HEADSET", "SPEAKER", "EARPIECE", "EXT_MEDIA", "HEARING_AID"}


def volume_curves(tables, volumes):
    references = {r.attrib["name"]: r for r in tables.findall("reference")}
    groups = {}
    for volume in volumes.findall("volume"):
        name = volume.attrib["stream"]
        device = volume.attrib["deviceCategory"].removeprefix("DEVICE_CATEGORY_")
        group = groups.setdefault(name, {})
        if (not re.fullmatch("AUDIO_STREAM_[A-Z_]+", name)
                or device not in CATEGORIES or device in group):
            raise ValueError("Unexpected volume group or duplicate device")
        target = references[volume.attrib["ref"]] if "ref" in volume.attrib else volume
        points = [tuple(map(int, point.text.split(","))) for point in target.findall("point")]
        if not points or any(not 0 <= index <= 100 or gain > 0 for index, gain in points):
            raise ValueError("Invalid volume points")
        group[device] = points
    if len(groups) != 14 or any(group.keys() != CATEGORIES for group in groups.values()):
        raise ValueError("Incomplete r2 phone volume tables")

    lines = []
    for name, group in groups.items():
        low, high = (0, 100) if name in {"AUDIO_STREAM_PATCH", "AUDIO_STREAM_REROUTING"} else (-1, -1)
        lines.append(f'  {{ auto &g=out->volumeGroups.emplace_back(); g.name="{name}"; '
                     f'g.minIndex={low}; g.maxIndex={high};')
        for device, points in group.items():
            lines.append("    { auto &c=g.volumeCurves.emplace_back(); "
                         f"c.deviceCategory=AudioHalVolumeCurve::DeviceCategory::{device};")
            for index, gain in points:
                lines.append("      { auto &p=c.curvePoints.emplace_back(); "
                             f"p.index={index}; p.attenuationMb={gain}; }}")
            lines.append("    }")
        lines.append("  }")
    return "\n".join(lines) + "\n"


def stub_module(source):
    source, count = re.subn(r'^#include "core-impl/Module(Bluetooth|Primary|RemoteSubmix|Usb).h"$',
                            "", source, flags=re.MULTILINE)
    if count != 4:
        raise ValueError("Unexpected audio module dependencies")
    start = source.index("    switch (type) {", source.index("Module::createInstance("))
    end = source.index("\n}", start)
    return source[:start] + """    if (type != Type::STUB) return nullptr;
    return ndk::SharedRefBase::make<ModuleStub>(std::move(config));""" + source[end:]


def sources(root):
    data = {}
    for path, digest in INPUTS.items():
        item = root / path
        if item.is_symlink() or not item.is_file():
            raise ValueError(f"Expected an original r2 file at {path}")
        raw = item.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Unexpected r2 source at {path}")
        data[path] = raw.decode()
    anchor = "static struct driver *init_try_nodes()\n{\n"
    if data[DRIVER].count(anchor) != 1:
        raise ValueError("Unexpected minigbm driver initialization")
    result = {
        DUMB.name: data[DUMB] + (HERE / "linear.inc").read_text() + "\n",
        DRIVER.name: data[DRIVER].replace(anchor, (HERE / "init.inc").read_text() + "\n"),
        MODULE.name: stub_module(data[MODULE]),
        "phone_curves.inc": volume_curves(ET.fromstring(data[TABLES]), ET.fromstring(data[VOLUMES])),
        COMPANION.name: data[COMPANION],
    }
    for name, digest in OUTPUTS.items():
        if hashlib.sha256(result[name].encode()).hexdigest() != digest:
            raise ValueError(f"Generated copy differs from the tested r2 file at {name}")
    return result


def prepare(root, parent):
    generated = sources(root)
    work = Path(tempfile.mkdtemp(prefix="nas-offline-", dir=parent))
    for name, content in generated.items():
        (work / name).write_text(content)
    for name in ("audio_pcm.cpp", "cm17-audio.rc", "cm17-audio.xml", "offline_helper.cpp"):
        shutil.copyfile(HERE / name, work / name)
    return work


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("output_parent", type=Path)
    args = parser.parse_args()
    print(prepare(args.source_root.resolve(), args.output_parent.resolve()))
