#!/bin/bash
# Install only in a never-started offline assembly copy. The init services keep
# their sockets, user, groups, class, restart actions and original arguments.
set -euo pipefail
umask 077
export LC_ALL=C DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
cd "$(dirname "$0")"
[[ $# == 1 && $1 =~ ^[0-9a-f]{64}$ ]]
ct=$1
[[ $(docker inspect -f '{{.Id}} {{.State.Status}} {{.HostConfig.NetworkMode}}' "$ct") == "$ct created none" ]]
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
for service in zygote zygote_secondary; do
    docker cp "$ct:/system/etc/init/$service.rc" - | tar -xOf - >"$tmp/$service.rc"
done
(
    cd "$tmp"
    sha256sum -c - >&2 <<'HASHES'
dcdf27ecc7b61a55e398f389cce91abdd75c292e3a149d901e80f0ba91cbc7e3  zygote.rc
f83803db4f4f032aad4f4499a8a094f8fda0f3fdcc862619228fcfc461e8d726  zygote_secondary.rc
HASHES
    for service in zygote zygote_secondary; do
        sed -i "s|^service $service /system/bin/app_process|service $service /system/bin/cm17-zygote-pages /system/bin/app_process|" "$service.rc"
        [[ $(grep -c ' /system/bin/cm17-zygote-pages ' "$service.rc") == 1 ]]
    done
)
"${CC:-cc}" -std=c11 -Wall -Wextra -Werror -O2 -static zygote_pages.c -o "$tmp/cm17-zygote-pages"
"${CC:-cc}" -std=c11 -Wall -Wextra -Werror -O2 -static boot_cache.c -o "$tmp/cm17-boot-cache"
tar --owner=0 --group=0 --mode=0755 -C "$tmp" -cf - cm17-zygote-pages cm17-boot-cache | docker cp - "$ct:/system/bin/"
tar --owner=0 --group=0 --mode=0644 -C "$tmp" -cf - zygote.rc zygote_secondary.rc | docker cp - "$ct:/system/etc/init/"
for file in bin/cm17-zygote-pages bin/cm17-boot-cache etc/init/zygote.rc etc/init/zygote_secondary.rc; do
    docker cp "$ct:/system/$file" - | tar -xOf - | cmp - "$tmp/${file##*/}"
done
