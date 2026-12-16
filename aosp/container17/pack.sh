#!/bin/bash
# Linux only. Supply trusted locally built images and a private output directory.
set -euo pipefail
[[ $EUID == 0 && $# == 2 ]] || { echo "Usage: sudo bash pack.sh PRODUCT_OUT OUTPUT.tar" >&2; exit 2; }
umask 077
here=$(cd "$(dirname "$0")" && pwd)
src=$(realpath -e "$1")
dest=$(realpath -e "$(dirname "$2")")/$(basename "$2")
[[ ! -L $dest && ! -d $dest && $dest == *.tar ]]
work=$(mktemp -d "$(dirname "$dest")/.pack.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/root"

# The private namespace releases the loop mounts before the outer cleanup runs.
unshare --mount --propagation private bash -euo pipefail -s "$src" "$work" "$here" <<'MOUNTS'
src=$1
work=$2
root=$work/root
fail() { echo "$*" >&2; exit 1; }
empty_dir() {
    [[ -d $1 && ! -L $1 ]] || fail "Invalid mount point: $1"
    local first
    first=$(find "$1" -mindepth 1 -maxdepth 1 -print -quit)
    [[ -z $first ]] || fail "Non-empty mount point: $1"
}
for part in system vendor product system_ext; do
    img=$src/$part.img
    [[ -f $img && ! -L $img && -s $img ]] || fail "Missing or invalid $part.img"
    target=$root
    if [[ $part != system ]]; then target=$root/$part; fi
    empty_dir "$target"
    if [[ $(od -An -N4 -tx1 "$img" | tr -d ' ') == 3aff26ed ]]; then
        command -v simg2img >/dev/null || fail "Sparse $part.img requires simg2img"
        simg2img "$img" "$work/$part.raw"
        img=$work/$part.raw
    fi
    mount -t ext4 -o loop,ro,noload,nodev,nosuid,noexec "$img" "$target"
done
for path in data dev sys proc mnt metadata cache; do
    # Android's create_root_structure.mk links /cache to the empty /data volume.
    if [[ $path == cache && -L $root/cache ]]; then
        [[ $(readlink "$root/cache") == /data/cache ]] || fail "Unexpected cache link"
    elif [[ -L $root/$path || -e $root/$path ]]; then
        empty_dir "$root/$path"
    fi
done
for path in system system/bin system/bin/init; do
    [[ ! -L $root/$path ]] || fail "Unexpected symlink in init path: $path"
done
init=$root/system/bin/init
[[ -f $init && -s $init ]] || fail "Missing system/bin/init"
mode=$(stat -c %a "$init")
(( (8#$mode & 0111) != 0 )) || fail "Non-executable system/bin/init"
case $(readlink "$root/init" || true) in
    /system/bin/init|system/bin/init) ;;
    *) fail "Expected /init symlink to /system/bin/init" ;;
esac
tar --create --file=- --format=pax --numeric-owner --sort=name \
    --xattrs --xattrs-include='*' --selinux --exclude=lost+found -C "$root" . |
    python3 "$3/link_metadata.py" >"$work/rootfs.tar"
MOUNTS
mv -T -- "$work/rootfs.tar" "$dest"
