#!/bin/bash
# Run only on a dedicated x86_64 Linux Docker host with binder_linux loaded.
set -euo pipefail
[[ $EUID == 0 && $(uname -m) == x86_64 ]]
here=$(cd "$(dirname "$0")" && pwd)
source "$here/binder.sh"
work=$(mktemp -d)
holder=
tag=
cd "$work"
mkdir first second bin
cleanup() {
    if [[ -n $holder ]]; then docker rm -f "$holder" >/dev/null; fi
    if [[ -n $tag ]]; then docker image rm "$tag" >/dev/null; fi
    for dir in first second; do
        if mountpoint -q "$work/$dir"; then umount "$work/$dir" || return 1; fi
    done
    rm -rf -- "$work"
}
trap cleanup EXIT
compile_binder_probe "$work/bin/check"
candidate="cloudmobile/binder-probe:$(basename "$work")"
tar -cf - bin | docker import - "$candidate"
tag=$candidate
opts=(--cap-drop ALL --security-opt no-new-privileges --network none --read-only)
if docker run --rm "${opts[@]}" "$tag" /bin/check; then exit 1; else test $? -eq 2; fi
for dir in first second; do
    prepare_binder "$work/$dir" "$work/bin/check" devices
    if [[ $dir == first ]]; then
        created=$(docker run -d "${opts[@]}" "${devices[@]}" "$tag" /bin/check hold)
        holder=$created
        for _ in {1..30}; do
            if docker logs "$holder" | grep -qx ready; then break; fi
            sleep 0.2
        done
        docker logs "$holder" | tee first.log
        grep -qx ready first.log
        # A second manager using the same device must see EBUSY.
        if docker run --rm "${opts[@]}" "${devices[@]}" "$tag" /bin/check; then exit 1; else test $? -eq 5; fi
    else
        chmod 0666 "$work/$dir"/{binder,hwbinder,vndbinder}
        docker run --rm --user 1000:1000 "${opts[@]}" "${devices[@]}" "$tag" /bin/check extended
        [[ $(docker inspect --format '{{.State.Running}}' "$holder") == true ]]
    fi
done
echo "Independent Binder contexts verified"
