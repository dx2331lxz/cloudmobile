"""Merge only the locked r2 runtime inputs. Never unpack a root filesystem on the host."""

import hashlib
from pathlib import Path, PurePosixPath
import sys
import tarfile


BASE = "65076dad78ba63d8180d72e30a7e8f96ec18de0f928bb024201187883b813dc1"
STAGE = "3458eb7567e0e1f3e3f156897a864848d3631cb6893367fe1435768395afe4a2"
SERVICES = "876f19fd098d771eab244ba840aef4bffbbefe6739baa21cb8b71e95c775aac8"
JAR = "system/framework/services.jar"


def checked(path, digest):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"Unexpected r2 input: {path.name}")
    return path


def overlay(archive):
    # A one-column mapping installs the file at the same relative path.
    targets = {}
    for line in Path(__file__).with_name("paths.txt").read_text().splitlines():
        fields = line.split()
        source, target = fields[0], fields[-1]
        if len(fields) > 2 or source in targets:
            raise ValueError(line)
        targets[source] = target
    paths = {}
    seen = set()
    for entry in archive:
        if entry.name == "aux/services.jar":
            continue  # Never install the instrumentation build.
        source = entry.name
        if source.startswith(("apex/", "initrc/")):
            source = source.split("/", 1)[0]
        name = targets[source] + entry.name[len(source):]
        path = PurePosixPath(name)
        if (path.is_absolute() or ".." in path.parts or str(path) != name or name in paths
                or entry.uid or entry.gid or not (entry.isfile() or entry.isdir() or entry.issym())):
            raise ValueError(f"Unexpected overlay entry: {entry.name}")
        seen.add(entry.name)
        paths[name] = entry
    if targets.keys() - seen or JAR in paths:
        raise ValueError("Missing runtime inputs or duplicate services.jar")
    return paths


def assemble(folder, output):
    with (tarfile.open(checked(folder / "base.tar", BASE)) as base,
          tarfile.open(checked(folder / "inputs.tar", STAGE)) as stage,
          checked(folder / "services.jar", SERVICES).open("rb") as jar):
        paths = overlay(stage)
        originals = {m.name: m for m in base}
        if not originals[JAR].isfile() or not originals["system/etc/init"].isdir():
            raise ValueError("Missing original system inputs")
        with tarfile.open(output, "x", format=tarfile.PAX_FORMAT) as dest:
            for name, member in originals.items():
                if (name in paths or name == ".dockerenv" or name.startswith(
                        ("dev/", "system/etc/init/", "apex/"))):
                    continue
                if name == JAR:
                    member.size = jar.seek(0, 2)
                    jar.seek(0)
                    dest.addfile(member, jar)
                else:
                    dest.addfile(member, base.extractfile(member) if member.isfile() else None)
            for name in ("system/lib64/cm17", "vendor/bin/hw", "vendor/etc/vintf/manifest"):
                if name in originals:
                    raise ValueError(name)
                directory = tarfile.TarInfo(name)
                directory.type = tarfile.DIRTYPE
                directory.mode = 0o755
                dest.addfile(directory)
            for name, entry in paths.items():
                entry.name = name
                entry.pax_headers.pop("path", None)
                dest.addfile(entry, stage.extractfile(entry) if entry.isfile() else None)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: assemble.py INPUT_DIRECTORY NEW_RUNTIME.tar")
    assemble(Path(sys.argv[1]), Path(sys.argv[2]))
