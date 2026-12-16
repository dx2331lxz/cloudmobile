# Only the isolated, no-output service test. Never start SurfaceFlinger on HAL death.
hwc_name=android.hardware.graphics.composer3.IComposer/default
hwc_bin=android.hardware.graphics.composer3-service.ranchu

prepare_composer() {
    local dir=$debug/composer src dst
    local client=$dir/cm17-composer
    if [[ $variant == surfaceflinger-vkms ]]; then client=$debug/minigbm/cm17-composer; fi
    if [[ $joint_display == false ]]; then manager_binary=$dir/servicemanager; fi
    [[ -x $manager_binary && ! -L $manager_binary && -x $client && ! -L $client ]]
    [[ -x $dir/vendor/bin/hw/$hwc_bin && ! -L $dir/vendor ]]
    local -a libs=("$dir"/vendor/lib64/*.so)
    [[ ${#libs[@]} == 28 ]]
    for src in "$dir/vendor/bin/hw/$hwc_bin" "$dir/vendor/etc/vintf/manifest/hwc3.xml" "${libs[@]}"; do
        dst=${src#"$dir"}
        [[ -f $src && ! -L $src && ! -e $product$dst && ! -L $product$dst ]]
        [[ $dst != /vendor/lib64/libhardware.so ]]
        options+=(--mount "type=bind,src=$src,dst=$dst,readonly")
        sha256sum "$src" >> "$log.hwc-inputs"
    done
    options+=(--mount "type=bind,src=$client,dst=/system/bin/cm17-composer,readonly")
    # Explicit one-shot launch with the original UID. No SYS_NICE or restart hooks.
    cat > "$work/init/cm17-composer.rc" <<RC
service vendor.hwcomposer-3 /vendor/bin/hw/$hwc_bin
    disabled
    oneshot
    user system
    group graphics
    capabilities
RC
    chmod 0644 "$work/init/cm17-composer.rc"
}

composer_log() {
    local original
    original=$(awk '/^Pid:/ {print $2}' "$log.hwc-identity" 2>/dev/null || :)
    if [[ $original =~ ^[1-9][0-9]+$ ]]; then
        inside logcat -d -b main -b system -b crash -v threadtime --pid="$original" '*:V' > "$log.hwc-log"
    fi
    inside logcat -d -b main -b system -b crash -v threadtime \
        -s linker:E ServiceManager:W servicemanager:W libvintf:W > "$log.hwc-errors"
}

verify_composer_pid() {
    local first ticks proc
    first=$(awk '/^Pid:/ {print $2}' "$log.hwc-identity")
    ticks=$(awk '/^StartTicks:/ {print $2}' "$log.hwc-identity")
    proc=/proc/$init/root/proc/$first
    [[ $first =~ ^[1-9][0-9]+$ && $proc/exe -ef $debug/composer/vendor/bin/hw/$hwc_bin ]]
    [[ $(awk '{sub(/^.*\) /, ""); print $20}' "$proc/stat") == "$ticks" ]]
    [[ $(grep -c "started service 'vendor.hwcomposer-3' has pid " "$log") == 1 ]]
    [[ $(inside getprop init.svc.vendor.hwcomposer-3) == running ]]
    [[ $(grep -Fxc "caller add $hwc_name uid=1000 pid=$first allowed=1" "$log.binder") == 1 ]]
    awk '/^(Uid|Gid|CapEff|CapPrm|CapInh|CapBnd|CapAmb|NoNewPrivs):/ {$1=$1; print}' "$proc/status" |
        sort > "$log.hwc-status"
    awk '/^(Uid|Gid|CapEff|CapPrm|CapInh|CapBnd|CapAmb|NoNewPrivs):/ {$1=$1; print}' "$log.hwc-identity" |
        sort | cmp - "$log.hwc-status"
}

composer_client() {
    local mode=$1 code=0
    timeout 8 docker exec --user 1000:1000 "$container" /system/bin/cm17-composer "$mode" \
        >> "$log.hwc-$mode" 2>&1 || code=$?
    tail -3 "$log.hwc-$mode"
    echo "$code" >> "$log.hwc-$mode.status"
    return "$code"
}

check_composer() {
    local root=/proc/$init/root pid end src dst key digest code=0
    local isolated=vendor.hwcomposer-3 exe=hw/$hwc_bin uid=1000 caps=0000000000000000
    local client=$debug/composer/cm17-composer
    if [[ $variant == surfaceflinger-vkms ]]; then client=$debug/minigbm/cm17-composer; fi
    [[ $root/system/bin/servicemanager -ef $manager_binary && $root/system/bin/cm17-composer -ef $client ]]
    cmp "$work/init/cm17-composer.rc" "$root/system/etc/init/cm17-composer.rc"
    while read -r digest src; do
        dst=${src#"$debug/composer"}
        [[ $root$dst -ef $src && $(sha256sum "$root$dst" | cut -d' ' -f1) == "$digest" ]]
        awk -v dst="$dst" '$5==dst && $6 ~ /^ro,/ {++n; print $5,$6} END {exit n!=1}' \
            "/proc/$init/mountinfo" >> "$log.hwc-mounts"
    done < "$log.hwc-inputs"
    for key in ro.vendor.hwcomposer.mode ro.vendor.hwcomposer.display_finder_mode; do
        require_empty "$key"
        inside setprop "$key" noop
        [[ $(inside getprop "$key") == noop ]]
        echo "$key=noop" >> "$log.control"
    done
    composer_client absent
    start_observed_service "$log.hwc-identity"
    end=$((SECONDS + 6))
    until grep -Fxq "caller add $hwc_name uid=1000 pid=$pid allowed=1" "$log.binder"; do
        if (( SECONDS >= end )) || [[ ! -d $root/proc/$pid ]]; then return 1; fi
        sleep 0.05
    done
    check_registered "$container" "$log.binder" 1000 "$hwc_name"
    timeout 5 docker exec --user 2000:2000 "$container" /system/bin/service check "$hwc_name" |
        grep -Fx "Service $hwc_name: not found"
    grep -Fxq "find $hwc_name uid=2000 allowed=0" "$log.binder"
    verify_composer_pid
    composer_client query
    python3 -c 'import time; print(time.monotonic_ns())' > "$log.hwc-first"
    sleep 8
    verify_composer_pid
    composer_client query
    python3 -c 'import time; print(time.monotonic_ns())' > "$log.hwc-last"
    (( $(cat "$log.hwc-last") - $(cat "$log.hwc-first") >= 8000000000 ))
    echo "Verified original Composer HAL, remote ping, interface and capabilities twice"
    composer_client enumerate || code=$?
    if (( code != 0 )); then
        echo "Display enumeration failed, status $code"
        sleep 1
        return "$code"
    fi
    verify_composer_pid
    if [[ $variant == surfaceflinger-vkms ]]; then
        verify_allocator_pid
        python3 -B "$here/diagnostic/metadata_evidence.py" maps "$(awk '/^HostPid:/ {print $2}' "$log.hwc-identity")" \
            /vendor/lib64/mapper.minigbm.so "$debug/minigbm/vendor/lib64/mapper.minigbm.so" > "$log.hwc-mapper"
    fi
    [[ -z $(inside pidof surfaceflinger || :) ]]
    require_empty sys.boot_completed
    require_empty apexd.status
}
