#!/bin/bash
# Import a trusted merged Android rootfs. Only print the image ID after validation.
set -euo pipefail
[[ $# == 1 && -s $1 ]] || { echo "Usage: bash import.sh rootfs.tar" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
image=$(docker import --platform linux/amd64 --change 'ENTRYPOINT ["/init"]' "$1")
echo "Checking local candidate $image" >&2
[[ $(docker image inspect --format '{{.Os}}/{{.Architecture}} {{json .Config.Entrypoint}}' "$image") == 'linux/amd64 ["/init"]' ]]
probe=$(docker create --network none --read-only --cap-drop ALL --security-opt no-new-privileges "$image")
trap 'docker rm "$probe" >/dev/null' EXIT
docker export "$probe" | python3 "$here/verify_image.py" "$1" >&2
echo "$image"
