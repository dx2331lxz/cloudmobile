#!/bin/bash
# Bounded, disposable boot diagnostic for a locally imported image. No host data volume.
set -euo pipefail
[[ $EUID == 0 && ( $# == 2 || $# == 3 || ( $# == 4 && $4 == --keymint ) ||
                  ( $# == 5 && ( $4 == --offline || $4 == --offline-zygote ) && -x $5/keystore2 ) ) &&
   $1 =~ ^sha256:[0-9a-f]{64}$ && -s $2 ]] || {
    echo "Usage: sudo bash smoke.sh IMAGE_ID BUILD_FINGERPRINT_FILE [DIAGNOSTIC_DIR [--keymint | --offline[-zygote] MAINTENANCE_DIR]]" >&2
    exit 2
}
here=$(cd "$(dirname "$0")" && pwd)
source "$here/binder.sh"
source "$here/diagnostic/keymint.sh"
keymint=false
offline=false
if [[ ${4:-} == --keymint ]]; then keymint=true; fi
if [[ ${4:-} == --offline* ]]; then keymint=true; offline=true; fi
image=$1
fingerprint=$(realpath -e "$2")
[[ $(docker image inspect --format '{{.Os}}/{{.Architecture}} {{json .Config.Entrypoint}}' "$image") == 'linux/amd64 ["/init"]' ]]
work=$(mktemp -d)
container=
stream_pid=
log=
cleanup() {
    if [[ -n $container ]]; then
        if [[ -n $log ]]; then
            docker logs --tail 100 "$container" >"$log.stderr" 2>&1 || true
            if [[ $offline == true ]]; then offline_logs last || true; fi
            docker inspect --format 'before cleanup: running={{.State.Running}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' "$container" >&2 || true
        fi
        docker rm -f "$container" >/dev/null
        if [[ -n $stream_pid ]]; then wait "$stream_pid" || true; fi
    fi
    if mountpoint -q "$work/binderfs"; then umount "$work/binderfs" || return 1; fi
    rm -rf -- "$work"
}
trap cleanup EXIT
umask 077
options=()
arguments=()
if [[ $# -ge 3 ]]; then
    debug=$(realpath -e "$3")
    apex=$(realpath -e "$debug/apex")
    [[ -x $debug/init && -s $debug/libc.so && -x $debug/servicemanager ]]
    [[ -x $apex/com.android.runtime/bin/linker64 && -s $apex/apex-info-list.xml ]]
    # Android rejects group/world-writable init files. Use private copies.
    install -m 0644 "$debug"/{init,logd,keystore2}.rc "$work/"
    [[ ! -e /sys/fs/selinux/enforce ]]
    if grep -qw selinuxfs /proc/filesystems; then exit 2; fi
    log=$(mktemp "$debug/boot.XXXXXXXX")
    echo "Diagnostic log $log" >&2
    install -m 0644 "$here/diagnostic/probe.sh" "$work/probe.sh"
    install -m 0600 /dev/null "$log.report"
    install -o 1000 -g 1000 -m 0600 /dev/null "$log.binder"
    # Never pass the host kernel log device. Each attempt gets a new regular file.
    options+=(--env CM17_SECOND_STAGE=1
              --mount "type=bind,src=$log,dst=/dev/kmsg"
              --mount "type=bind,src=$log.report,dst=/dev/cm17-report"
              --mount "type=bind,src=$log.binder,dst=/dev/cm17-binder-report"
              --mount "type=bind,src=$work/probe.sh,dst=/dev/cm17-probe,readonly"
              --mount "type=bind,src=$debug/init,dst=/system/bin/init,readonly"
              --mount "type=bind,src=$debug/libc.so,dst=/system/lib64/bootstrap/libc.so,readonly"
              --mount "type=bind,src=$debug/servicemanager,dst=/system/bin/servicemanager,readonly"
              --mount "type=bind,src=$work/init.rc,dst=/system/etc/init/hw/init.rc,readonly"
              --mount "type=bind,src=$work/logd.rc,dst=/system/etc/init/logd.rc,readonly"
              --mount "type=bind,src=$work/keystore2.rc,dst=/system/etc/init/keystore2.rc,readonly"
              --mount "type=bind,src=$apex,dst=/apex,readonly"
              --tmpfs /tmp:nosuid,nodev,noexec,mode=0771,uid=2000,gid=2000,size=16m
              --tmpfs /dev/socket:nosuid,nodev,noexec,mode=0755,size=4m
              --tmpfs /linkerconfig:nosuid,nodev,noexec,mode=0755,size=16m)
    arguments+=(second_stage)
    if [[ $keymint == true ]]; then keymint_mounts "$debug/keymint" options; fi
    if [[ $offline == true ]]; then
        maintenance=$(realpath -e "$5")
        product=$(dirname "$fingerprint")
        [[ -s $debug/vendor-build.prop && -x $product/system/bin/odsign ]]
        cmp "$maintenance/src/maintenance/apex-info-list.xml" "$apex/apex-info-list.xml"
        cmp "$maintenance/src/maintenance/cm17-vintf.xml" "$debug/keymint/manifest.xml"
        python3 -B "$here/diagnostic/prepare_rc.py" --odsign-only "$product/system" "$work"
        if [[ $4 == --offline-zygote ]]; then
            mkdir "$work/expected"
            python3 -B "$here/diagnostic/prepare_rc.py" --offline-zygote "$product/system" "$work/expected"
            for rc in init.rc logd.rc keystore2.rc init.zygote64.rc init.zygote64_32.rc; do
                cmp "$work/expected/$rc" "$debug/$rc"
            done
            for rc in init.zygote64.rc init.zygote64_32.rc; do
                options+=(--mount "type=bind,src=$debug/$rc,dst=/system/etc/init/hw/$rc,readonly")
            done
        fi
        line='service keystore2 /system/bin/keystore2 /data/misc/keystore'
        grep -Fxq "$line" "$work/keystore2.rc"
        sed -i "s|^$line$|$line --cm17-offline|" "$work/keystore2.rc"
        source "$here/diagnostic/binder_metadata.sh"
        metadata=active
        with_vold=true
        prepare_metadata "$work/keystore2.rc"
        echo '    setenv CM17_BINDER_LEVEL 1' >> "$work/keystore2.rc"
        options+=(--mount "type=bind,src=$work/odsign.rc,dst=/system/etc/init/odsign.rc,readonly"
                  --mount "type=bind,src=$debug/vendor-build.prop,dst=/vendor/build.prop,readonly"
                  --mount "type=bind,src=$maintenance/keystore2,dst=/system/bin/keystore2,readonly")
    fi
fi
inside() { timeout 5 docker exec --user 0:0 "$container" /system/bin/"$@"; }
offline_logs() {
    inside logcat -d -b system -b main -b crash -v threadtime -t 600 -s \
        CM17Binder:I odsign:I keystore2:I vold:W zygote64:W zygote:W AndroidRuntime:E \
        art:W libc:F ServiceManager:W SystemServer:I SurfaceFlinger:W linker:E > "$log.offline.$1" 2>> "$log.capture-errors"
}
mkdir "$work/binderfs"
compile_binder_probe "$work/binder"
prepare_binder "$work/binderfs" "$work/binder" devices
if [[ -n $log ]]; then
    # Android's init.rc mode on these three disposable nodes only.
    chmod 0666 "$work/binderfs"/{binder,hwbinder,vndbinder}
fi
created=$(docker create --pull never --network none --read-only --pids-limit 2048 \
    --memory 4g --security-opt no-new-privileges --cap-drop NET_RAW --cap-drop MKNOD \
    --tmpfs /data:nosuid,nodev,size=2g --tmpfs /mnt:nosuid,nodev,size=64m \
    --tmpfs /metadata:nosuid,nodev,size=16m "${devices[@]}" "${options[@]}" "$image" "${arguments[@]}")
container=$created
docker start "$container" >/dev/null
if [[ ${4:-} == --offline-zygote ]]; then
    # Capture short-lived failures before the first slow service enumeration.
    timeout 190 docker exec --user 0:0 "$container" /system/bin/logcat -b main -b system -b crash \
        -v threadtime -s CM17Binder:I odsign:I keystore2:I vold:W zygote64:I zygote:I \
        AndroidRuntime:E art:W libc:F ServiceManager:W SystemServer:I SurfaceFlinger:W linker:E \
        > "$log.stream" 2> "$log.stream-errors" &
    stream_pid=$!
fi
docker inspect --format 'readonly={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}} network={{.HostConfig.NetworkMode}}' "$container"
probe() {
    timeout 5 docker exec --user 0:0 "$container" /system/bin/sh /dev/cm17-probe "$1"
}
check_vold() {
    check_registered "$container" "$log.binder" 0 vold android.system.vold.IVold/default
}
check_keystore() {
    check_registered "$container" "$log.binder" 2900 "${keymint_names[@]}" &&
        check_registered "$container" "$log.binder" 1017 "${keystore_names[@]}" &&
        grep -Fxq "find ${keymint_names[0]} uid=1017 allowed=1" "$log.binder"
}
deadline=$((SECONDS + 180))
properties_verified=false
binder_verified=false
vold_verified=false
logd_verified=false
keystore_verified=false
next_log=0
last_state=
while (( SECONDS < deadline )); do
    if [[ $(docker inspect --format '{{.State.Running}}' "$container") != true ]]; then
        docker inspect --format 'init exited: code={{.State.ExitCode}} oom={{.State.OOMKilled}}' "$container" >&2
        exit 1
    fi
    if [[ -n $log && $properties_verified == false ]]; then
        if [[ $(timeout 5 docker exec "$container" /system/bin/getprop ro.build.fingerprint 2>/dev/null) == "$(<"$fingerprint")" ]]; then
            properties_verified=true
            echo "getprop fingerprint matched"
        fi
    fi
    if [[ -n $log && $properties_verified == true && $binder_verified == false ]]; then
        if [[ $(timeout 3 docker exec "$container" /system/bin/getprop servicemanager.ready 2>/dev/null) == true ]] &&
           timeout 5 docker exec "$container" /system/bin/service check manager | grep -Fx 'Service manager: found'; then
            binder_verified=true
            echo "Binder manager responded"
        fi
    fi
    if [[ -n $log && $properties_verified == true ]]; then
        if [[ ${4:-} == --offline-zygote && ! -e $log.rc ]]; then
            inside sha256sum /system/etc/init/hw/init{,.zygote64,.zygote64_32}.rc > "$log.rc.tmp"
            (cd "$debug"; sha256sum init.rc init.zygote64.rc init.zygote64_32.rc) > "$work/expected.rc"
            sed 's|  /system/etc/init/hw/|  |' "$log.rc.tmp" | cmp - "$work/expected.rc"
            mv "$log.rc.tmp" "$log.rc"
        fi
        if [[ $binder_verified == true && $vold_verified == false ]] && check_vold; then
            vold_verified=true
        fi
        if [[ $keymint == true ]]; then
            if (( SECONDS >= next_log )); then
                if [[ $offline == true ]]; then offline_logs "$SECONDS" || true; fi
                if keystore_log "$container" "$work/ks" && [[ -s $work/ks ]]; then
                    install -m 0600 "$work/ks" "$log.keystore.$SECONDS"
                fi
                next_log=$((SECONDS + 5))
            fi
            if [[ $keystore_verified == false ]] &&
               grep -Fxq "add ${keystore_names[5]} uid=1017 allowed=1" "$log.binder" &&
               check_keystore; then
                keystore_verified=true
                if ! timeout 5 docker exec --user 0:0 "$container" /system/bin/service list > "$work/services" ||
                   ! check_keystore_descriptors "$work/services"; then
                    echo "Keystore registered but Binder descriptors could not be verified" >&2
                fi
            fi
        fi
        if state=$(probe state); then
            if [[ $state != "$last_state" ]]; then
                echo "$state" | tee -a "$log.states"
                last_state=$state
            fi
            if [[ $logd_verified == false && $state == *" logd.ready=true "* ]] && probe logd; then
                logd_verified=true
            fi
        fi
    fi
    if [[ $(timeout 5 docker exec "$container" /system/bin/getprop sys.boot_completed 2>/dev/null || true) == 1 ]]; then
        [[ -z $log || ( $properties_verified == true && $binder_verified == true ) ]]
        if [[ -n $log ]]; then
            [[ $vold_verified == true && $logd_verified == true ]]
            grep -Fxq 'add manager uid=1000 allowed=1' "$log.binder"
            grep -Fxq 'find manager uid=0 allowed=1' "$log.binder"
            grep -Fxq 'find manager uid=2000 allowed=0' "$log.binder"
            grep -Fx 'UID 2000 denied and root lookup succeeded' "$log.report"
            grep -Fx 'Classpath generated' "$log.report"
            timeout 5 docker exec --user 0:0 "$container" /system/bin/sh -c '
                test "$(getprop init.svc.zygote)" = running &&
                test "$(getprop init.svc.vold)" = running &&
                test -n "$(pidof system_server)"'
            check_vold
            probe logd
            if [[ $keymint == true ]]; then
                [[ $keystore_verified == true ]]
                check_keystore
                timeout 5 docker exec --user 0:0 "$container" /system/bin/service list > "$work/services"
                check_keystore_descriptors "$work/services"
                if [[ $offline == true ]]; then
                    check_metadata_libraries
                    [[ $(inside getprop keystore.boot_level) == 1000000000 ]]
                    [[ $(inside getprop odsign.key.done) == 1 ]]
                    [[ $(inside getprop odsign.verification.done) == 1 ]]
                    echo "odsign verification result: $(inside getprop odsign.verification.success)"
                    if [[ $4 == --offline-zygote ]]; then
                        [[ -z $(inside getprop bpf.progs_loaded) ]]
                        if grep -Eq "starting service '(bpfloader|netd1shot|netd)'" "$log"; then exit 1; fi
                    fi
                fi
                timeout 5 docker exec --user 0:0 "$container" /system/bin/sh -c '
                    test "$(getprop init.svc.keystore2)" = running &&
                    test "$(getprop init.svc.vendor.keymint-default)" = running &&
                    test "$(getprop keystore.module_hash.sent)" = true'
            fi
        fi
        timeout 10 docker exec "$container" /system/bin/getprop >"$work/properties"
        python3 "$here/../verify.py" container-properties "$work/properties" "$fingerprint"
        timeout 10 docker exec "$container" /system/bin/sh -c \
            'test ! -e /dev/kvm && test "$(readlink /proc/1/exe)" = /system/bin/init'
        [[ $(timeout 10 docker exec "$container" /system/bin/uname -r) == "$(uname -r)" ]]
        timeout 10 docker exec "$container" /system/bin/service check SurfaceFlinger | grep -Fx 'Service SurfaceFlinger: found'
        timeout 15 docker exec "$container" /system/bin/dumpsys SurfaceFlinger --display-id >"$work/display"
        grep -E '^Display [0-9]+' "$work/display"
        [[ $(docker inspect --format '{{.State.Running}}' "$container") == true ]]
        echo "Cold boot checks passed"
        exit 0
    fi
    if (( deadline - SECONDS > 170 )); then sleep 0.2; else sleep 2; fi
done
echo "No boot completion within 180 seconds" >&2
exit 1
