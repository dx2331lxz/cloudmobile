#!/bin/bash
# Linux integration test. Only synthetic files in a fresh directory are used.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
container_id=
tag=
cleanup() {
    if [[ -n $container_id ]]; then docker rm -f "$container_id" >/dev/null; fi
    if [[ -n $tag ]]; then docker image rm "$tag" >/dev/null; fi
    rm -rf -- "$work"
}
trap cleanup EXIT
cd "$work"

mkdir -p system/{system/{bin,etc},vendor,system_ext,product,data} {vendor,product,system_ext}/etc
case ${1:-} in
    --docker|--dockerfile)
        cp /usr/bin/busybox system/system/bin/
        cp /usr/bin/busybox system/system/bin/init
        ;;
    '') printf 'init fixture\n' >system/system/bin/init ;;
    *) echo "Expected --docker or --dockerfile" >&2; exit 2 ;;
esac
ln -s /system/bin/init system/init
ln -s /data/cache system/cache
ln -s /system/etc system/etc
echo '127.0.0.1 localhost' >system/system/etc/hosts
for prop in system/system/build.prop vendor/build.prop product/etc/build.prop system_ext/etc/build.prop; do
    echo "test.fixture=true" >"$prop"
done
chmod 0750 system/system/bin/init
ln system/system/bin/init system/system/bin/alias
setcap cap_net_bind_service=ep system/system/bin/init
for part in system vendor product system_ext; do
    dir=$part
    if [[ $part == system ]]; then dir=system/system; fi
    echo "$part" >"$dir/etc/probe"
    chown 1000:2000 "$dir/etc/probe"
    mkfs.ext4 -q -F -d "$part" "$part.img" 24M
done
pack() {
    bash "$here/pack.sh" "$work" "$work/rootfs.tar"
}
img2simg vendor.img vendor.sparse
mv vendor.sparse vendor.img
pack
if [[ -n ${1:-} ]]; then
    if [[ $1 == --dockerfile ]]; then
        candidate="cloudmobile/pack-test:$(basename "$work")"
        mkdir context
        cp rootfs.tar context/
        docker build --platform linux/amd64 -q -t "$candidate" -f "$here/Dockerfile" context
    else
        candidate=$(bash "$here/import.sh" rootfs.tar)
    fi
    tag=$candidate
    created=$(docker run -d --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
        --entrypoint /system/bin/busybox "$tag" sleep 90)
    container_id=$created
    pid=$(docker inspect --format '{{.State.Pid}}' "$container_id")
    [[ $pid -gt 1 ]]
    [[ $(docker exec "$container_id" /system/bin/busybox cat /etc/probe) == system ]]
    export PROBE_ROOT="/proc/$pid/root"
    docker export "$container_id" >export.tar
    python3 "$here/verify_image.py" rootfs.tar <export.tar
fi
python3 - <<'PY'
from pathlib import Path
import os
import tarfile

with tarfile.open("rootfs.tar") as tar:
    names = [m.name.removeprefix("./") for m in tar]
    if len(names) != len(set(names)):
        raise ValueError("duplicate archive paths")
    for part in ("system", "vendor", "product", "system_ext"):
        name = f"./{part}/etc/probe"
        member = tar.getmember(name)
        if (member.uid, member.gid, tar.extractfile(name).read()) != (1000, 2000, (part + "\n").encode()):
            raise ValueError(name)
    link = tar.getmember("./init")
    if not link.issym() or link.linkname != "/system/bin/init":
        raise ValueError("wrong init symlink")
    if tar.getmember("./cache").linkname != "/data/cache":
        raise ValueError("wrong Android cache symlink")
    config = tar.getmember("./etc/probe")
    if not tar.getmember("./etc").isdir() or not config.islnk() or config.linkname != "./system/etc/probe":
        raise ValueError("missing Android configuration link")
    if "etc/hosts" in names or "system/etc/hosts" not in names:
        raise ValueError("unexpected Docker hosts path")
    a, b = (tar.getmember("./system/bin/" + f) for f in ("alias", "init"))
    if not b.islnk() or b.linkname != a.name or a.mode != 0o750:
        raise ValueError("hardlink or file mode lost")
    key = "SCHILY.xattr.security.capability"
    capability = os.getxattr("system/system/bin/init", "security.capability")
    for entry in (a, b):
        if entry.pax_headers[key].encode("utf-8", "surrogateescape") != capability:
            raise ValueError("capability mismatch")
    if any("lost+found" in Path(name).parts for name in names):
        raise ValueError("ext4 bookkeeping leaked")
if Path("export.tar").exists():
    root = Path(os.environ["PROBE_ROOT"])
    fd = os.open(root / "etc/probe", os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        if stream.read() != b"system\n" or not (root / "etc/probe").samefile(root / "system/etc/probe"):
            raise ValueError("Docker configuration mismatch")
    probe = Path(os.environ["PROBE_ROOT"]) / "system/bin/init"
    if probe.stat().st_mode & 0o7777 != 0o750 or not probe.samefile(probe.with_name("alias")):
        raise ValueError("Docker runtime mode or hardlink mismatch")
    if os.getxattr(probe, "security.capability") != os.getxattr("system/system/bin/init", "security.capability"):
        raise ValueError("Docker runtime capability mismatch")
    print("Runtime file mode, hardlink and capability verified")
    with tarfile.open("export.tar") as tar:
        members = {m.name.removeprefix("./"): m for m in tar}
        for part in ("system", "vendor", "product", "system_ext"):
            member = members[f"{part}/etc/probe"]
            if (member.uid, member.gid, tar.extractfile(member).read()) != (1000, 2000, (part + "\n").encode()):
                raise ValueError(f"Docker export mismatch for {part}")
        files = [members["system/bin/" + f] for f in ("init", "alias")]
        if sum(m.islnk() for m in files) != 1 or members["init"].linkname != "/system/bin/init":
            raise ValueError("Docker link mismatch")
        real = next(m for m in files if m.isfile())
        if real.mode != 0o750 or "SCHILY.xattr.security.capability" not in real.pax_headers:
            raise ValueError("Docker export lost mode or capability")
PY
sha256sum rootfs.tar >expected
reject() {
    if pack 2>error.log; then echo "Unexpected success: $1" >&2; exit 1; fi
    grep -F "$1" error.log
    sha256sum -c expected
}
mv product.img product.orig
reject product
mv product.orig product.img
ln -sfn /tmp system/cache
mkfs.ext4 -q -F -d system system.img
reject cache
ln -sfn /data/cache system/cache
touch system/data/private
mkfs.ext4 -q -F -d system system.img
reject data
rm system/data/private system/init
mkfs.ext4 -q -F -d system system.img
reject init
ln -s /system/bin/init system/init
rmdir system/vendor
ln -s /tmp system/vendor
mkfs.ext4 -q -F -d system system.img
reject vendor
echo "Synthetic ext4 packaging checks passed"
