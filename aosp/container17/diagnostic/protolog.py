"""Make a separate r2 test archive with the canonical ProtoLog path restored."""

from pathlib import Path
import shutil
import sys
import tarfile


ALIAS = "./etc/core.protolog.pb"
SOURCE = "./system/etc/core.protolog.pb"


def relink(source, output):
    """Accept only a trusted, uncompressed output of the existing Docker packer."""
    source.seek(0)
    with tarfile.open(fileobj=source, mode="r:") as archive:
        members = archive.getmembers()
        aliases = [m for m in members if m.name.removeprefix("./") == ALIAS[2:]]
        targets = [m for m in members if m.name.removeprefix("./") == SOURCE[2:]]
        if len(aliases) != 1 or len(targets) != 1:
            raise ValueError("Expected exactly one ProtoLog alias and source")
        alias, target = aliases[0], targets[0]
        if (alias.name != ALIAS or not alias.islnk() or alias.linkname != SOURCE or alias.size
                or target.name != SOURCE or not target.isfile() or not target.size
                or target.offset >= alias.offset or (target.uid, target.gid, target.mode) != (0, 0, 0o644)
                or (alias.uid, alias.gid, alias.mode) != (target.uid, target.gid, target.mode)
                or any(m.islnk() and m.linkname.removeprefix("./") == ALIAS[2:] for m in members)):
            raise ValueError("Unexpected ProtoLog link or file metadata")
        # Preserve the original PAX records. Only this short, unextended header changes.
        if "linkpath" in alias.pax_headers or "path" in alias.pax_headers:
            raise ValueError("Unexpected PAX path override")
        alias.type, alias.linkname, alias.mode = tarfile.SYMTYPE, SOURCE[1:], 0o777
        header = alias.tobuf(format=tarfile.USTAR_FORMAT)
        if len(header) != tarfile.BLOCKSIZE:
            raise ValueError("Expected one tar header")
    source.seek(0)
    shutil.copyfileobj(source, output, length=1024 * 1024)
    output.seek(alias.offset_data - len(header))
    output.write(header)


if __name__ == "__main__":
    original, candidate = map(Path, sys.argv[1:])
    with original.open("rb") as src, candidate.open("xb") as dest:
        relink(src, dest)
