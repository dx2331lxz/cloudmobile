"""Prepare Android links and inode capabilities for Docker layer extraction."""

import sys
import tarfile


def write_etc(writer, config_dir, entries):
    # Docker creates these files under a real /etc when creating a container.
    if config_dir is None or not config_dir.isdir():
        raise ValueError("Missing /system/etc directory")
    directory = tarfile.TarInfo("./etc")
    directory.type, directory.mode = tarfile.DIRTYPE, config_dir.mode
    directory.uid, directory.gid = config_dir.uid, config_dir.gid
    directory.mtime = config_dir.mtime
    writer.addfile(directory)
    for name in sorted(entries.keys() - {"hosts", "hostname", "resolv.conf", "mtab"}):
        source = entries[name]
        link = tarfile.TarInfo("./etc/" + name)
        if source.isfile() or source.islnk():
            # Android opens task profiles with O_NOFOLLOW. Preserve the real inode.
            link.type = tarfile.LNKTYPE
            link.linkname = source.linkname if source.islnk() else source.name
            link.uid, link.gid, link.mode = source.uid, source.gid, source.mode
            link.pax_headers = {k: v for k, v in source.pax_headers.items() if k.startswith("SCHILY.xattr.")}
        else:
            link.type, link.mode = tarfile.SYMTYPE, 0o777
            link.linkname = "/system/etc/" + name
        link.mtime = source.mtime
        writer.addfile(link)


def copy_archive(source, destination):
    key = "SCHILY.xattr.security.capability"
    capabilities = {}
    android_etc = False
    config_dir = None
    config_entries = {}
    with tarfile.open(fileobj=source, mode="r|", bufsize=1024 * 1024) as reader, \
            tarfile.open(fileobj=destination, mode="w|", format=tarfile.PAX_FORMAT,
                         bufsize=1024 * 1024) as writer:
        for member in reader:
            path = member.name.removeprefix("./")
            if path == "etc" and member.issym():
                if member.linkname != "/system/etc":
                    raise ValueError("Unexpected /etc symlink")
                android_etc = True
                continue
            if path == "system/etc":
                config_dir = member
            elif path.startswith("system/etc/") and path.count("/") == 2:
                config_entries[path.rsplit("/", 1)[1]] = member
            if member.issym():
                # Linux recreates symlinks with 0777 regardless of the ext4 mode.
                member.mode = 0o777
            if member.isfile() and key in member.pax_headers:
                capabilities[member.name] = member.pax_headers[key]
            elif member.islnk() and member.linkname in capabilities:
                # The importer applies ownership after linking, clearing the inode's xattr.
                member.pax_headers[key] = capabilities[member.linkname]
            writer.addfile(member, reader.extractfile(member) if member.isfile() else None)
        if android_etc:
            write_etc(writer, config_dir, config_entries)


if __name__ == "__main__":
    copy_archive(sys.stdin.buffer, sys.stdout.buffer)
