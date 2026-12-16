#!/bin/bash
# Standalone service test. Only explicit Zygote modes fork SystemServer. No full boot.
set -euo pipefail
[[ $EUID == 0 && $# -ge 4 && $1 =~ ^sha256:[0-9a-f]{64}$ && ( ( $# == 4 && $4 =~ ^(control|hal|paired|netd-listener)$ ) ||
   ( $# == 5 && ( $4 =~ ^((vold-)?(stock|unmarked|offline|metadata)|vold-(inactive|no-offline|level|child|odsign-(control|denied|stock-rc|empty-rc|schedule))|(metadata-)?reject-(vintf|apex)|missing-hal)$ ||
                  $4 =~ ^vold-isolate-(artd|lmkd|lmkd-delay|surfaceflinger(-(missing|render|pbuffer|pastel|hwc|ranchu|vkms))?|zygote|zygote-no-gl-preload|zygote_secondary|zygote-pair(-cgroup|-runtime|-nice|-memfd|-platform|-android|-reader|-power-install|-supervision|-input(-protolog)?|-aconfig|-artd|-netd(-version(-clat(-maps)?)?)?|-display|-display-no-system-other|-display-health(-offline(-user0(-power)?)?)?)?)$ ) ) ) ]] || {
    echo 'Usage: sudo bash test-keystore.sh IMAGE_ID PRODUCT_OUT DEBUG_DIR MODE [MAINTENANCE_DIR]' >&2
    exit 2
}
here=$(cd "$(dirname "$0")" && pwd)
source "$here/binder.sh"
source "$here/diagnostic/keymint.sh"
image=$1
product=$(realpath -e "$2")
debug=$(realpath -e "$3")
apex=$(realpath -e "$debug/apex")
mode=$4
isolated=
variant=
system_scope=false
offline_runtime=false
pair_nice=false
pair_memfd=false
pair_platform=false
pair_reader=false
pair_power_install=false
joint_display=false
joint_health=false
health_offline=false
user_zero=false
power_hal=false
supervision=false
input_service=false
protolog=false
platform_flags=false
artd=false
joint_netd=false
netbpf_version=false
offline_clat=false
offline_maps=false
no_system_other=false
nice_limit=22
manager_binary=$debug/servicemanager
if [[ $mode == vold-isolate-* ]]; then
    variant=${mode#vold-isolate-}
    if [[ $variant == zygote-pair-netd-version-clat-maps ]]; then
        offline_maps=true
        variant=zygote-pair-netd-version-clat
    fi
    if [[ $variant == zygote-pair-netd-version-clat ]]; then
        offline_clat=true
        variant=zygote-pair-netd-version
    fi
    if [[ $variant == zygote-pair-netd-version ]]; then
        netbpf_version=true
        variant=zygote-pair-netd
    fi
    if [[ $variant == zygote-pair-netd ]]; then
        joint_netd=true
        variant=zygote-pair-artd
    fi
    if [[ $variant == artd || $variant == zygote-pair-artd ]]; then artd=true; fi
    if [[ $variant == zygote-pair-aconfig || $variant == zygote-pair-artd ]]; then platform_flags=true; fi
    if [[ $variant == zygote-pair-input-protolog || $platform_flags == true ]]; then protolog=true; fi
    if [[ $variant == zygote-pair-input || $protolog == true ]]; then input_service=true; fi
    if [[ $variant == zygote-pair-supervision || $input_service == true ]]; then supervision=true; fi
    if [[ $variant == zygote-pair-display-health-offline-user0-power || $supervision == true ]]; then power_hal=true; fi
    if [[ $variant == zygote-pair-display-health-offline-user0 || $power_hal == true ]]; then user_zero=true; fi
    if [[ $variant == zygote-pair-display-health-offline || $user_zero == true ]]; then health_offline=true; fi
    if [[ $variant == zygote-pair-display-health || $health_offline == true ]]; then joint_health=true; fi
    if [[ $variant == zygote-pair-display-no-system-other || $joint_health == true ]]; then no_system_other=true; fi
    if [[ $variant == zygote-pair-display || $no_system_other == true ]]; then joint_display=true; fi
    if [[ $variant == zygote-pair-power-install || $joint_display == true ]]; then pair_power_install=true; fi
    if [[ $variant == zygote-pair-reader || $pair_power_install == true ]]; then pair_reader=true; fi
    if [[ $variant == zygote-pair-android || $pair_reader == true ]]; then
        grep -Fxq '    setrlimit nice 40 40' "$product/system/etc/init/hw/init.rc"
        nice_limit=40
    fi
    if [[ $variant == zygote-pair-platform || $nice_limit == 40 ]]; then
        pair_platform=true
        manager_binary=$debug/platform/servicemanager
        if [[ $pair_power_install == true ]]; then manager_binary=$debug/power-install/servicemanager; fi
        if [[ $joint_display == true ]]; then manager_binary=$debug/joint/servicemanager; fi
        if [[ $joint_health == true ]]; then manager_binary=$debug/health/servicemanager; fi
        if [[ $power_hal == true ]]; then manager_binary=$debug/power-hal/servicemanager; fi
        if [[ $supervision == true ]]; then manager_binary=$debug/supervision/servicemanager; fi
    fi
    if [[ $artd == true ]]; then manager_binary=$debug/artd/servicemanager; fi
    if [[ $joint_netd == true ]]; then manager_binary=$debug/joint-netd/servicemanager; fi
    [[ -x $manager_binary && ! -L $manager_binary ]]
    if [[ $variant == zygote-pair-memfd || $pair_platform == true ]]; then pair_memfd=true; fi
    if [[ $variant == zygote-pair-nice || $pair_memfd == true ]]; then pair_nice=true; fi
    if [[ $variant == zygote-pair-runtime || $pair_nice == true ]]; then
        offline_runtime=true
    fi
    if [[ $variant == zygote-pair-cgroup || $offline_runtime == true ]]; then
        system_scope=true
        variant=zygote-pair
    fi
    isolated=${variant%%-*}
    mode=vold-odsign-empty-rc
fi
[[ $(docker image inspect --format '{{.Os}}/{{.Architecture}} {{json .Config.Entrypoint}}' "$image") == 'linux/amd64 ["/init"]' ]]
[[ ! -e /sys/fs/selinux/enforce && -s $apex/apex-info-list.xml ]]
if grep -qw selinuxfs /proc/filesystems; then exit 2; fi
if [[ $offline_maps == true ]]; then
    python3 -I -B "$here/diagnostic/init_report.py" --preflight
fi
umask 077
log=$(mktemp "$debug/ks-$mode.XXXXXXXX")
echo "Diagnostic log $log"
work=$(mktemp -d)
container=
probe=untried
log_identity=$(stat -c '%d:%i' "$log")
cleanup() {
    local result=$? cleanup_error=0 running=unknown pid_exit=unknown oom=unknown state
    trap - EXIT
    if [[ -n $container ]]; then
        if state=$(docker inspect --format '{{.State.Running}} {{.State.ExitCode}} {{.State.OOMKilled}}' "$container") &&
                [[ $state =~ ^(true|false)\ ([0-9]+)\ (true|false)$ ]]; then
            running=${BASH_REMATCH[1]} oom=${BASH_REMATCH[3]}
            if [[ $running == false ]]; then pid_exit=${BASH_REMATCH[2]}; fi
        fi
        echo "running=$running exit=$pid_exit oom=$oom probe=$probe result=$result"
        if [[ $running != true || $oom != false ]]; then
            if (( result == 0 )); then result=1; fi
        fi
        if (( result != 0 )); then
            python3 -I -B "$here/diagnostic/init_report.py" "$log" "$log_identity" ||
                echo "init_report collection_failed" >&2
        fi
        if [[ $joint_display == true ]]; then joint_snapshot "$running" || true; fi
        if [[ $running == true ]]; then
            if [[ $variant =~ ^surfaceflinger-(hwc|ranchu|vkms)$ || $joint_display == true ]]; then
                composer_log || true
                if [[ $variant == surfaceflinger-vkms || $joint_display == true ]]; then allocator_log || true; fi
            fi
            if [[ $pair_power_install == true ]]; then
                timeout 5 docker exec --user 0:0 "$container" /system/bin/logcat -d -b main -b system -b crash \
                    -v threadtime -s android.system.suspend-service:V SystemSuspend:V installd:V \
                    ServiceManager:W servicemanager:W AndroidRuntime:E linker:E > "$log.power-last" || true
            fi
            if [[ $artd == true ]]; then
                inside logcat -d -b main -b system -b crash -v threadtime -s artd:V dex2oat:V dex2oat64:V \
                    ArtService:V ServiceManager:W AndroidRuntime:E libc:F > "$log.art-last" || true
            fi
            if [[ $mode == netd-listener || $joint_netd == true ]]; then
                inside logcat -d -b main -b system -b crash -v threadtime -s CM17Net:V \
                    libc:F linker:E servicemanager:W > "$log.net-last" || true
            fi
            if [[ $mode != netd-listener ]]; then
                keystore_log "$container" "$log.last" || true
            fi
        fi
        if ! docker rm -f "$container" >/dev/null; then
            # The container might still be using its devices and mounts.
            echo "cleanup_failed container" >&2
            if (( result == 0 )); then result=1; fi
            exit "$result"
        fi
    fi
    if [[ ${vkms_loaded:-false} == true ]]; then release_vkms || cleanup_error=1; fi
    if mountpoint -q "$work/binderfs" && ! umount "$work/binderfs"; then
        cleanup_error=1
    else
        rm -rf -- "$work" || cleanup_error=1
    fi
    if (( cleanup_error )); then
        echo "cleanup_failed resources" >&2
        if (( result == 0 )); then result=1; fi
    fi
    exit "$result"
}
trap cleanup EXIT
mkdir -p "$work/init/hw" "$work/binderfs"
install -m 0644 "$debug/logd.rc" "$product/system/etc/init/servicemanager.rc" "$work/init/"
if [[ $mode != netd-listener ]]; then install -m 0644 "$debug/keystore2.rc" "$work/init/"; fi
install -o 1000 -g 1000 -m 0600 /dev/null "$log.binder"
# Only the selected services are started. No class_start, late-init, boot or zygote triggers.
cat > "$work/init/hw/init.rc" <<'RC'
import /init.environ.rc
on early-init
    setrlimit nofile 32768 524288
    perform_apex_config
on init
    setprop ro.logd.kernel false
    setprop ro.logd.auditd false
    start logd
    wait_for_prop logd.ready true
    start servicemanager
    wait_for_prop servicemanager.ready true
RC
if [[ $mode != netd-listener ]]; then
    cat >> "$work/init/hw/init.rc" <<'RC'
    mkdir /data/misc 01771 system misc
    mkdir /data/misc/keystore 0700 keystore keystore
RC
fi
if [[ $platform_flags == true ]]; then
    python3 -B "$here/diagnostic/aconfig.py" --prepare "$product" "$work/init" >> "$work/init/hw/init.rc"
    sha256sum "$product/system/bin/aconfigd-system" "$product/system/etc/init/aconfigd.rc" >> "$log.inputs"
fi
options=()
hal_dir=$debug/keymint
with_vold=false
if [[ $mode == vold-* ]]; then
    source "$here/diagnostic/vold.sh"
    mode=${mode#vold-}
    with_vold=true
    install -m 0644 "$product/system/etc/init/vold.rc" "$work/init/"
    echo '    mkdir /dev/block 0755 root root' >> "$work/init/hw/init.rc"
    echo '    start vold' >> "$work/init/hw/init.rc"
fi
if [[ $# == 5 ]]; then
    maintenance=$(realpath -e "$5")
    metadata=none
    case "$mode" in
        inactive) metadata=inactive; mode=offline ;;
        no-offline) metadata=marked; mode=unmarked ;;
        metadata|level|child|odsign-*) metadata=active; mode=offline ;;
        metadata-reject-*) metadata=active; mode=${mode#metadata-} ;;
    esac
    client=/system/bin/cm17-maintenance-test
    [[ -s $debug/vendor-build.prop ]]
    # Reproduce only the r2 input before vdc. Never advance to the post-boot level.
    awk '
        $1 == "setprop" && $2 == "keystore.boot_level" && !calls { level=$0; ++levels }
        $0 == "    exec - system system -- /system/bin/vdc keymaster earlyBootEnded" { ++calls }
        END {
            if (calls != 1 || levels != 1 || level != "    setprop keystore.boot_level 30") exit 1
            print level
        }
    ' "$product/system/etc/init/hw/init.rc" >> "$work/init/hw/init.rc"
    options+=(--mount "type=bind,src=$debug/vendor-build.prop,dst=/vendor/build.prop,readonly")
    if [[ $with_vold == true ]]; then
        [[ -x $debug/keystore-probe ]]
        options+=(--mount "type=bind,src=$debug/keystore-probe,dst=/system/bin/cm17-keystore-probe,readonly")
    else
        [[ -x $maintenance/cm17-maintenance-test ]]
        options+=(--mount "type=bind,src=$maintenance/cm17-maintenance-test,dst=$client,readonly")
    fi
    if [[ $mode != stock ]]; then
        [[ -x $maintenance/keystore2 ]]
        options+=(--mount "type=bind,src=$maintenance/keystore2,dst=/system/bin/keystore2,readonly")
    fi
    if [[ $mode == offline || $mode == reject-* || $mode == missing-hal ]]; then
        cmp "$maintenance/src/maintenance/apex-info-list.xml" "$apex/apex-info-list.xml"
        line='service keystore2 /system/bin/keystore2 /data/misc/keystore'
        grep -Fxq "$line" "$work/init/keystore2.rc"
        sed -i "s|^$line$|$line --cm17-offline|" "$work/init/keystore2.rc"
    fi
    if [[ $metadata != none ]]; then
        source "$here/diagnostic/binder_metadata.sh"
        prepare_metadata
        if [[ $4 == vold-level || $4 == vold-child ]]; then
            [[ -x $debug/level-probe ]]
            options+=(--mount "type=bind,src=$debug/level-probe,dst=/system/bin/cm17-level-probe,readonly")
        fi
        if [[ -n $isolated || $4 == vold-child || ( $4 == vold-odsign-* && $4 != vold-odsign-control ) ]]; then
            echo '    setenv CM17_BINDER_LEVEL 1' >> "$work/init/keystore2.rc"
        fi
        if [[ $4 == vold-odsign-stock-rc ]]; then
            install -m 0644 "$product/system/etc/init/odsign.rc" "$work/init/"
        elif [[ -n $isolated || $4 == vold-odsign-empty-rc || $4 == vold-odsign-schedule ]]; then
            python3 -B "$here/diagnostic/prepare_rc.py" --odsign-only "$product/system" "$work/init"
        fi
    fi
    # Alter one disposable copy only. The pinned build and its inputs must stay intact.
    if [[ $mode == reject-vintf ]]; then
        cmp "$maintenance/src/maintenance/cm17-vintf.xml" "$hal_dir/manifest.xml"
        cp -a "$hal_dir" "$work/keymint"
        hal_dir=$work/keymint
        [[ ! -L $hal_dir && ! -L $hal_dir/manifest.xml ]]
        sed -i '/<fqname>IKeyMintDevice\/default<\/fqname>/a\        <fqname>IKeyMintDevice/strongbox</fqname>' "$hal_dir/manifest.xml"
        grep -Fq 'IKeyMintDevice/strongbox' "$hal_dir/manifest.xml"
        expected='unverified KeyMint deployment'
    elif [[ $mode == reject-apex ]]; then
        cp -a --reflink=auto "$apex" "$work/apex"
        pb=com.android.wifi/apex_manifest.pb
        [[ ! -L $work/apex/com.android.wifi && ! -L $work/apex/$pb && -s $work/apex/$pb ]]
        [[ ! $work/apex/$pb -ef $apex/$pb ]]
        printf '\000' >> "$work/apex/$pb"
        apex=$work/apex
        expected='payload mismatch'
    fi
fi
if [[ $mode == netd-listener ]]; then
    source "$here/diagnostic/netd_listener.sh"
    prepare_netd_listener
elif [[ $mode != control ]]; then
    keymint_mounts "$hal_dir" options
    if [[ $mode != missing-hal ]]; then
        echo '    start vendor.keymint-default' >> "$work/init/hw/init.rc"
    fi
fi
if [[ $mode != hal && $mode != netd-listener ]]; then
    echo '    start keystore2' >> "$work/init/hw/init.rc"
fi
if [[ $4 == vold-odsign-schedule ]]; then
    python3 -B "$here/diagnostic/schedule_probe.py" "$product/system" "$work/schedule" >> "$work/init/hw/init.rc"
fi
if [[ -n $isolated || $4 == vold-odsign-empty-rc || $4 == vold-odsign-schedule ]]; then
    # The harness triggers only the original waits. Never set either completion property.
    cat >> "$work/init/hw/init.rc" <<'RC'

on property:cm17.test.odsign=start
    start odsign
    wait_for_prop odsign.key.done 1
    mkdir /dev/cm17-key-finished 0700 root root
    wait_for_prop odsign.verification.done 1
    mkdir /dev/cm17-verification-finished 0700 root root
RC
fi
if [[ -n $isolated ]]; then
    source "$here/diagnostic/service_probe.sh"
    prepare_isolated_service
    if [[ $joint_netd == true ]]; then
        source "$here/diagnostic/netd_listener.sh"
        prepare_netd_listener
    fi
fi
chmod 0755 "$work/init" "$work/init/hw"
chmod 0644 "$work/init/hw/init.rc"
compile_binder_probe "$work/binder"
prepare_binder "$work/binderfs" "$work/binder" devices
chmod 0666 "$work/binderfs"/{binder,hwbinder,vndbinder}
container=$(docker create --pull never --network none --read-only --pids-limit 256 \
    --memory 1g --security-opt no-new-privileges --cap-drop NET_RAW --cap-drop MKNOD \
    --env CM17_SECOND_STAGE=1 --tmpfs /data:nosuid,nodev,size=128m \
    --tmpfs /metadata:nosuid,nodev,size=16m --tmpfs /mnt:nosuid,nodev,size=16m \
    --tmpfs /dev/socket:nosuid,nodev,noexec,mode=0755,size=4m \
    --tmpfs /linkerconfig:nosuid,nodev,noexec,mode=0755,size=16m \
    --tmpfs /tmp:nosuid,nodev,noexec,mode=0771,uid=2000,gid=2000,size=16m \
    --mount "type=bind,src=$log,dst=/dev/kmsg" \
    --mount "type=bind,src=$log.binder,dst=/dev/cm17-binder-report" \
    --mount "type=bind,src=$work/init,dst=/system/etc/init,readonly" \
    --mount "type=bind,src=$debug/init,dst=/system/bin/init,readonly" \
    --mount "type=bind,src=$debug/libc.so,dst=/system/lib64/bootstrap/libc.so,readonly" \
    --mount "type=bind,src=$manager_binary,dst=/system/bin/servicemanager,readonly" \
    --mount "type=bind,src=$apex,dst=/apex,readonly" \
    "${devices[@]}" "${options[@]}" "$image" second_stage)
docker start "$container" >/dev/null
inside() { timeout 4 docker exec --user 0:0 "$container" /system/bin/"$@"; }
manager_ready() {
    local value
    probe=0
    value=$(inside getprop servicemanager.ready 2>/dev/null) || probe=$?
    [[ $probe == 0 && $value == true ]]
}
require_empty() {
    local value
    value=$(inside getprop "$1") || return 1
    [[ -z $value ]]
}
if [[ $mode == netd-listener ]]; then
    check_netd_listener
    exit 0
fi
if [[ $mode == missing-hal ]]; then
    # All declarations and inputs are authentic. Only the default service is absent.
    # r2 retries the real default six times, with a total backoff of 31 seconds.
    deadline=$((SECONDS + 85))
    while (( SECONDS < deadline )); do
        if manager_ready &&
                keystore_log "$container" "$log.logcat" &&
                grep -Fq "Failed (attempt 6 of 6) to get_interface ${keymint_names[0]}: NAME_NOT_FOUND" "$log.logcat" &&
                grep -Fq 'Give up retrying after 6 failures' "$log.logcat"; then
            grep -Fq 'CM17 module DER bytes=' "$log.logcat"
            grep -Fxq "find ${keymint_names[0]} uid=1017 allowed=1" "$log.binder"
            if grep -Eq 'CM17 module property written|setAdditionalAttestationInfo succeeded' "$log.logcat" ||
                    grep -Eq 'android.security.compat|^add .* uid=(1017|2900) ' "$log.binder"; then exit 1; fi
            require_empty keystore.module_hash.sent
            require_empty apexd.status
            require_empty sys.boot_completed
            echo 'Declared default KeyMint unavailable, no module submission'
            exit 0
        fi
        sleep 0.5
    done
    echo 'Missing default KeyMint error was not observed' >&2
    exit 1
fi
deadline=$((SECONDS + 25))
while (( SECONDS < deadline )); do
    [[ $(docker inspect --format '{{.State.Running}}' "$container") == true ]] || exit 1
    if [[ $mode == reject-* ]]; then
        if manager_ready &&
                keystore_log "$container" "$log.logcat" &&
                grep -Fq "CM17 offline preflight failed: $expected" "$log.logcat"; then
            require_empty keystore.module_hash.sent
            require_empty apexd.status
            require_empty sys.boot_completed
            if grep -Eq 'CM17 module|setAdditionalAttestationInfo|early boot ended' "$log.logcat" ||
                    grep -Eq '^add .* uid=1017 ' "$log.binder"; then exit 1; fi
            echo "Rejected before registration and submission: $expected"
            exit 0
        fi
        sleep 0.2
        continue
    fi
    if grep -Eq "Service '(vold|keystore2|vendor.keymint-default|logd|servicemanager)' .* (received SIG|exited with status)" "$log"; then
        echo "Service exited during $mode" >&2
        exit 1
    fi
    if manager_ready; then
        keystore_log "$container" "$log.logcat" || :
        if grep -Eq 'panicked at|HAL service failed' "$log.logcat"; then
            cp "$log.logcat" "$log.panic"
            echo "Service panic during $mode" >&2
            exit 1
        fi
        if [[ $mode == hal ]]; then
            grep -Fxq "add ${keymint_names[3]} uid=2900 allowed=1" "$log.binder" && break
        elif [[ $mode != control ]]; then
            if [[ $with_vold == true ]] && ! grep -Fxq 'add android.system.vold.IVold/default uid=0 allowed=1' "$log.binder"; then
                sleep 0.3
                continue
            fi
            grep -Fxq "add ${keystore_names[5]} uid=1017 allowed=1" "$log.binder" && break
        fi
    fi
    sleep 0.3
done
[[ $mode != control && $mode != reject-* && $SECONDS -lt $deadline ]] || { echo "Unmet expectation in $mode" >&2; exit 1; }
inside sh -c 'test ! -e /dev/kvm && test -z "$(getprop sys.boot_completed)" &&
    test -z "$(pidof zygote64)" && test -z "$(pidof system_server)"'
timeout 4 docker exec --user 2000:2000 "$container" /system/bin/service check manager |
    grep -Fx 'Service manager: not found'
grep -Fxq 'find manager uid=2000 allowed=0' "$log.binder"
if [[ $# == 5 ]]; then
    [[ $(inside getprop keystore.boot_level) == 30 ]]
    if [[ $metadata != none ]]; then check_metadata_libraries; fi
    if [[ $with_vold == true ]]; then
        check_vold_call "$mode" "$container" "$log" "$maintenance" "$product" "$metadata"
        if [[ $4 == vold-level ]]; then
            timeout 10 docker exec --user 0:1000 "$container" /system/bin/cm17-level-probe > "$log.level"
        elif [[ $4 == vold-child ]]; then
            for uid in 1000 1017 0; do
                timeout 10 docker exec --user "$uid:1000" "$container" /system/bin/cm17-level-probe child \
                    >> "$log.child"
            done
        fi
    else
        check_maintenance "$mode" "$container" "$log" "$client" "$maintenance" "$metadata"
    fi
fi
for sample in 1 2; do
    if [[ $sample == 2 ]]; then sleep 6; fi
    check_registered "$container" "$log.binder" 2900 "${keymint_names[@]}"
    [[ $(inside getprop init.svc.vendor.keymint-default) == running ]]
    if [[ $mode != hal ]]; then
        check_registered "$container" "$log.binder" 1017 "${keystore_names[@]}"
        [[ $(inside getprop init.svc.keystore2) == running ]]
        grep -Fxq "find ${keymint_names[0]} uid=1017 allowed=1" "$log.binder"
    fi
    if [[ $with_vold == true ]]; then
        check_registered "$container" "$log.binder" 0 vold android.system.vold.IVold/default
        [[ $(inside getprop init.svc.vold) == running ]]
        [[ $(inside pidof vold) == "$(cat "$log.vold-pid")" ]]
    fi
    inside ps -A -n -o UID,PID,NAME | grep -E '(^ *2900 |keystore2$| vold$)' |tee "$log.pids.$sample"
done
cmp "$log.pids.1" "$log.pids.2"
if [[ ${metadata:-none} != none ]]; then
    [[ $(inside pidof keystore2) == "$(cat "$log.keystore-pid")" ]]
    check_metadata_audit "$4"
fi
grep -Eq '^ *2900 ' "$log.pids.1"
if [[ $mode != hal ]]; then
    grep -Eq '^ *1017 +[0-9]+ +keystore2$' "$log.pids.1"
    keystore_log "$container" "$log.logcat"
    grep -Fq 'Successfully registered Keystore 2.0 service.' "$log.logcat"
    if [[ $# == 5 ]]; then
        require_empty apexd.status
        require_empty sys.boot_completed
        if [[ $mode == offline ]]; then
            [[ $(inside getprop keystore.module_hash.sent) == true ]]
            grep -Fq 'Read keystore.boot_level value BootLevel(30)' "$log.logcat"
            if grep -Fq ' android.security.compat uid=1017 ' "$log.binder"; then exit 1; fi
            if grep -Eq 'watch_boot_level failed|Failed to send HAL info|panicked at' "$log.logcat"; then
                exit 1
            fi
        else
            require_empty keystore.module_hash.sent
        fi
    fi
fi
if [[ -n $isolated || $4 == vold-odsign-* ]]; then
    source "$here/diagnostic/odsign.sh"
    if [[ -n $isolated ]]; then
        check_odsign empty-rc
        check_isolated_service
    elif [[ $4 == vold-odsign-schedule ]]; then
        check_odsign empty-rc
        source "$here/diagnostic/schedule.sh"
        check_schedule
    else
        check_odsign "${4#vold-odsign-}"
    fi
fi
echo "Passed $4 service checks"
