# The example vendor HAL only. system_suspend is a different service.
power_hal_name=android.hardware.power.IPower/default
power_hal_bin=android.hardware.power-service.example

prepare_power_hal() {
    local dir=$debug/power-hal src dst
    [[ $user_zero == true ]]
    if [[ $joint_netd == true ]]; then
        [[ $artd == true && $manager_binary == "$debug/joint-netd/servicemanager" ]]
    elif [[ $artd == true ]]; then
        [[ $manager_binary == "$debug/artd/servicemanager" ]]
    elif [[ $supervision == true ]]; then
        [[ $manager_binary == "$debug/supervision/servicemanager" ]]
    else
        [[ $manager_binary == "$dir/servicemanager" ]]
    fi
    [[ -x $dir/cm17-power && ! -L $dir/cm17-power && -x $dir/vendor/bin/hw/$power_hal_bin ]]
    local -a files=("$dir/vendor/bin/hw/$power_hal_bin" "$dir/vendor/etc/vintf/manifest/power-default.xml"
                    "$dir/vendor/lib64/"{android.hardware.common.fmq-V1-ndk,android.hardware.power-V7-ndk,libfmq}.so)
    for src in "${files[@]}"; do
        dst=${src#"$dir"}
        [[ -f $src && ! -L $src && ! -e $product$dst && ! -L $product$dst ]]
        [[ ! -e $debug/composer$dst && ! -e $debug/minigbm$dst && ! -e $debug/health$dst ]]
        options+=(--mount "type=bind,src=$src,dst=$dst,readonly")
        sha256sum "$src" >> "$log.hal-inputs"
    done
    options+=(--mount "type=bind,src=$dir/cm17-power,dst=/system/bin/cm17-power,readonly")
    install -m 0644 "$dir/power.rc" "$work/init/cm17-power.rc"
}

power_hal_client() {
    local sample=$1 mode=query
    if [[ $sample == absent ]]; then mode=absent; fi
    timeout 6 docker exec --user 1000:1000 "$container" /system/bin/cm17-power "$mode" 2>&1 |
        tee "$log.hal-$sample"
}

sample_power_hal() {
    local sample=$1 original ticks proc
    original=$(awk '/^Pid:/ {print $2}' "$log.hal-identity")
    ticks=$(awk '/^StartTicks:/ {print $2}' "$log.hal-identity")
    proc=/proc/$init/root/proc/$original
    [[ $original =~ ^[1-9][0-9]+$ && $proc/exe -ef $debug/power-hal/vendor/bin/hw/$power_hal_bin ]]
    [[ $(awk '{sub(/^.*\) /, ""); print $20}' "$proc/stat") == "$ticks" ]]
    [[ $(grep -c "started service 'vendor.power-default' has pid " "$log") == 1 ]]
    [[ $(inside getprop init.svc.vendor.power-default) == running ]]
    [[ $(grep -Fxc "caller add $power_hal_name uid=9999 pid=$original allowed=1" "$log.binder") == 1 ]]
    awk '/^(Uid|Gid|CapEff|CapPrm|CapInh|CapBnd|CapAmb|NoNewPrivs):/ {$1=$1; print}' "$proc/status" |
        sort > "$log.hal-$sample.status"
    awk '/^(Uid|Gid|CapEff|CapPrm|CapInh|CapBnd|CapAmb|NoNewPrivs):/ {$1=$1; print}' "$log.hal-identity" |
        sort | cmp - "$log.hal-$sample.status"
    check_registered "$container" "$log.binder" 9999 "$power_hal_name"
    power_hal_client "$sample"
}

start_power_hal() {
    local isolated=vendor.power-default exe=hw/$power_hal_bin uid=9999 caps=0000000000000000
    local root=/proc/$init/root pid digest src dst end
    [[ $root/system/bin/cm17-power -ef $debug/power-hal/cm17-power ]]
    cmp "$debug/power-hal/power.rc" "$root/system/etc/init/cm17-power.rc"
    while read -r digest src; do
        dst=${src#"$debug/power-hal"}
        [[ $root$dst -ef $src && $(sha256sum "$root$dst" | cut -d' ' -f1) == "$digest" ]]
        awk -v dst="$dst" '$5==dst && $6 ~ /^ro,/ {++n; print $5,$6} END {exit n!=1}' \
            "/proc/$init/mountinfo" >> "$log.hal-mounts"
    done < "$log.hal-inputs"
    power_hal_client absent
    start_observed_service "$log.hal-identity"
    grep -Eq '^Gid:([[:space:]]+1000){4}$' "$log.hal-identity"
    end=$((SECONDS + 6))
    until grep -Fxq "caller add $power_hal_name uid=$uid pid=$pid allowed=1" "$log.binder"; do
        if (( SECONDS >= end )) || [[ ! -d $root/proc/$pid ]]; then return 1; fi
        sleep 0.05
    done
    timeout 5 docker exec --user 2000:2000 "$container" /system/bin/service check "$power_hal_name" |
        grep -Fx "Service $power_hal_name: not found"
    grep -Fxq "find $power_hal_name uid=2000 allowed=0" "$log.binder"
    sample_power_hal first
}

verify_hint_service() {
    local child=$1
    sample_power_hal last
    grep -Fxq "caller find $power_hal_name uid=1000 pid=$child allowed=1" "$log.binder"
    [[ $(grep -Fxc "caller add performance_hint uid=1000 pid=$child allowed=1" "$log.binder") == 1 ]]
    [[ $(inside dumpsys --pid performance_hint) == "$child" ]]
    check_registered "$container" "$log.binder" 1000 performance_hint
    python3 -B "$here/diagnostic/joint_display.py" --power-hal "$child" "$log.display-child"
    echo "Original SystemServer PID $child completed StartHintManager and published performance_hint"
}

verify_supervision() {
    local child=$1
    [[ $(grep -Fxc "caller add supervision uid=1000 pid=$child allowed=1" "$log.binder") == 1 ]]
    check_registered "$container" "$log.binder" 1000 supervision
    [[ $(inside dumpsys --pid supervision) == "$child" ]]
    python3 -B "$here/diagnostic/joint_display.py" --supervision "$child" "$log.display-child"
    echo "Original SystemServer PID $child published supervision and passed service startup"
}
