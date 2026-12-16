#!/bin/bash
# Standalone Linux Binder ABI or Android AIDL comparison. Never invoke Android init.
set -euo pipefail
objects=false
if [[ ${1:-} == --objects ]]; then
    objects=true
    shift
    [[ $# == 3 ]]
fi
[[ $EUID == 0 && $(uname -m) == x86_64 && ( $# == 0 || $# == 3 ) ]]
here=$(cd "$(dirname "$0")" && pwd)
source "$here/binder.sh"
if (( $# )); then
    image=$1
    apex=$(realpath -e "$2")
    binary=$(realpath -e "$3")
    [[ $image =~ ^sha256:[0-9a-f]{64}$ && -x $apex/com.android.runtime/bin/linker64 ]]
    [[ -x $binary && ${binary##*/} == binder-aidl && -s $apex/apex-info-list.xml ]]
    [[ $(docker image inspect --format '{{.Os}}/{{.Architecture}} {{json .Config.Entrypoint}}' "$image") == 'linux/amd64 ["/init"]' ]]
fi
work=$(mktemp -d)
container=
tag=
cd "$work"
mkdir bin
cleanup() {
    if [[ -n $container ]]; then docker rm -f "$container" >/dev/null; fi
    if [[ -n $tag ]]; then docker image rm "$tag" >/dev/null; fi
    for dir in "$work"/*-fs; do
        if mountpoint -q "$dir"; then umount "$dir" || return 1; fi
    done
    rm -rf -- "$work"
}
trap cleanup EXIT
compile_binder_probe "$work/create"
opts=(--pull never --cap-drop ALL --security-opt no-new-privileges --network none
      --read-only --memory 128m --pids-limit 16)
if (( $# )); then
    program=/system/bin/cm17-aidl
    opts+=(--mount "type=bind,src=$apex,dst=/apex,readonly"
           --mount "type=bind,src=$binary,dst=$program,readonly")
    baseline=stock
else
    g++ -std=c++17 -O2 -static -Wall -Wextra -Werror "$here/diagnostic/binder_ipc.cpp" -o bin/ipc
    candidate="cloudmobile/binder-ipc:$(basename "$work")"
    tar -cf - bin | docker import - "$candidate"
    tag=$candidate
    image=$tag
    program=/bin/ipc
    baseline=context
fi
failed=0
modes=("$baseline" plain legacy)
if $objects; then modes=(publish reverse); fi
for mode in "${modes[@]}"; do
    echo "Testing $program mode=$mode"
    dir="$work/$mode-fs"
    mkdir "$dir"
    prepare_binder "$dir" "$work/create" devices
    # Only expose the temporary /dev/binder node in this experiment.
    chmod 0666 "$dir/binder"
    if $objects; then
        server=(plain)
        marker='^listening$'
    elif (( $# )); then
        server=("$mode")
        client=(client)
        marker='^listening$'
    else
        server=(server "$mode")
        client=(client "$mode")
        marker="^ready mode=$mode "
    fi
    created=$(docker run -d "${opts[@]}" "${devices[@]:0:4}" --user 1000:1000 \
        --entrypoint "$program" "$image" "${server[@]}")
    container=$created
    for _ in {1..30}; do
        if docker logs "$container" 2>/dev/null | grep -q "$marker"; then break; fi
        [[ $(docker inspect --format '{{.State.Running}}' "$container") == true ]] || break
        sleep 0.1
    done
    docker logs "$container" | tee "$mode.start"
    grep -q "$marker" "$mode.start"
    if $objects; then
        timeout 28 docker exec --user 1017:1017 "$container" "$program" "$mode" > "$mode.server" &
        publisher=$!
        for _ in {1..50}; do
            if grep -q '^published pid=' "$mode.server"; then break; fi
            kill -0 "$publisher" || break
            sleep 0.1
        done
        pid=$(sed -n 's/^published pid=//p' "$mode.server")
        [[ $pid =~ ^[1-9][0-9]*$ && $pid != 1 ]] || { cat "$mode.server"; exit 2; }
        paths=(manager direct)
        if [[ $mode == reverse ]]; then paths=(direct manager); fi
        for path in "${paths[@]}"; do
            for uid in 2000 0 1000 1017; do
                status=0
                timeout 7 docker exec --user "$uid:$uid" "$container" "$program" "$path" \
                    > "$mode.client" || status=$?
                cat "$mode.client"
                if ((status)); then
                    echo "mode=$mode path=$path client=$uid exit=$status"
                    [[ $status == 9 ]] || exit 2
                    failed=1
                fi
                if ((uid != 2000)); then
                    for index in 0 1; do
                        sid=$index
                        if [[ $mode == reverse ]]; then sid=$((1 - index)); fi
                        grep -Eq "^probe path=$path uid=$uid pid=[0-9]+ index=$index .* verified=1 server=$pid sid=$sid$" \
                            "$mode.client" || failed=1
                    done
                fi
            done
        done
        kill -0 "$publisher"
        cat "$mode.server"
        docker logs "$container" > "$mode.log"
        cat "$mode.log"
        grep -qx 'self_registration=1' "$mode.log"
        for name in maintenance metrics apc; do
            grep -Fxq "add android.security.$name uid=1017 pid=$pid allowed=1" "$mode.log"
            grep -Eq "^find android[.]security[.]$name uid=2000 pid=[0-9]+ allowed=0$" "$mode.log"
        done
        [[ $(docker inspect --format '{{.State.Running}} {{.State.OOMKilled}}' "$container") == 'true false' ]]
        docker rm -f "$container" >/dev/null
        container=
        wait "$publisher" || true  # The publisher exits with the disposable container.
        continue
    fi
    # A successful negative control is an explicit denied reply, not an IPC failure.
    for uid in 2000 0 0 2000; do
        status=0
        timeout 7 docker exec --user "$uid:$uid" "$container" "$program" "${client[@]}" || status=$?
        if ((status)); then
            echo "mode=$mode client=$uid exit=$status"
            failed=1
        fi
    done
    docker logs "$container" > "$mode.log"
    cat "$mode.log"
    [[ $(docker inspect --format '{{.State.Running}} {{.State.OOMKilled}}' "$container") == 'true false' ]]
    if (( $# )); then
        grep -qx 'self_registration=1' "$mode.log"
        for action in 'find manager' 'add vold'; do
            for uid in 0 2000; do
                [[ $(grep -Ec "^$action uid=$uid pid=[0-9]+ allowed=$((uid == 0))$" "$mode.log") == 2 ]] || failed=1
            done
        done
    else
        [[ $(grep -c '^received ' "$mode.log") == 4 ]] || failed=1
    fi
    docker rm -f "$container" >/dev/null
    container=
done
exit "$failed"
