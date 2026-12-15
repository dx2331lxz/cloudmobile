# Only in the joint offline fixture. The stock HAL never enters charger mode.
health_name=android.hardware.health.IHealth/default
health_bin=android.hardware.health-service.example

prepare_health() {
    local dir=$debug/health src dst
    health_exec=$dir/vendor/bin/hw/$health_bin
    if [[ $health_offline == true ]]; then
        health_exec=$debug/health-offline/$health_bin
        [[ -x $health_exec && ! -L $health_exec ]]
        if cmp -s "$health_exec" "$dir/vendor/bin/hw/$health_bin"; then return 1; fi
    fi
    [[ $no_system_other == true ]]
    if [[ $power_hal == false ]]; then [[ $manager_binary == "$dir/servicemanager" ]]; fi
    [[ -x $dir/cm17-health && ! -L $dir/cm17-health && -x $dir/vendor/bin/hw/$health_bin ]]
    local -a files=("$dir/vendor/bin/hw/$health_bin" "$dir/vendor/etc/vintf/manifest/$health_bin.xml"
                    "$dir/vendor/lib64/"{android.hardware.health-V5-ndk,libpng}.so)
    for src in "${files[@]}"; do
        dst=${src#"$dir"}
        [[ -f $src && ! -L $src && ! -e $product$dst && ! -L $product$dst ]]
        [[ ! -e $debug/composer$dst && ! -e $debug/minigbm$dst ]]
        if [[ $dst == "/vendor/bin/hw/$health_bin" ]]; then src=$health_exec; fi
        options+=(--mount "type=bind,src=$src,dst=$dst,readonly")
        sha256sum "$src" >> "$log.health-inputs"
    done
    options+=(--mount "type=bind,src=$dir/cm17-health,dst=/system/bin/cm17-health,readonly")
    install -m 0644 "$dir/health.rc" "$work/init/cm17-health.rc"
}

health_client() {
    local sample=$1 mode=query
    if [[ $sample == absent ]]; then mode=absent; fi
    timeout 6 docker exec --user 1000:1000 "$container" /system/bin/cm17-health "$mode" 2>&1 |
        tee "$log.health-$sample"
}

sample_health() {
    local sample=$1 original ticks proc
    original=$(awk '/^Pid:/ {print $2}' "$log.health-identity")
    ticks=$(awk '/^StartTicks:/ {print $2}' "$log.health-identity")
    proc=/proc/$init/root/proc/$original
    [[ $original =~ ^[1-9][0-9]+$ && $proc/exe -ef $health_exec ]]
    [[ $(awk '{sub(/^.*\) /, ""); print $20}' "$proc/stat") == "$ticks" ]]
    printf '/vendor/bin/hw/%s\0' "$health_bin" | cmp - "$proc/cmdline"
    [[ $(grep -c "started service 'vendor.health-default' has pid " "$log") == 1 ]]
    [[ $(inside getprop init.svc.vendor.health-default) == running ]]
    [[ $(grep -Fxc "caller add $health_name uid=1000 pid=$original allowed=1" "$log.binder") == 1 ]]
    require_empty init.svc.vendor.charger
    awk '/^(Uid|Gid|CapEff|CapPrm|CapInh|CapBnd|CapAmb|NoNewPrivs):/ {$1=$1; print}' "$proc/status" |
        sort > "$log.health-$sample.status"
    awk '/^(Uid|Gid|CapEff|CapPrm|CapInh|CapBnd|CapAmb|NoNewPrivs):/ {$1=$1; print}' "$log.health-identity" |
        sort | cmp - "$log.health-$sample.status"
    check_registered "$container" "$log.binder" 1000 "$health_name"
    health_client "$sample"
    if [[ $health_offline == true ]]; then
        require_empty bpf.progs_loaded
        require_empty init.svc.netd
        inside logcat -d -b main -v threadtime --pid="$original" '*:V' > "$log.health-$sample.log"
        grep -Fq "CM17 offline Health: BPF unavailable, continuing to AttachFilter" "$log.health-$sample.log"
    fi
}

start_health() {
    local isolated=vendor.health-default exe=hw/$health_bin uid=1000 caps=0000000000000000
    local root=/proc/$init/root pid digest src dst end
    [[ $root/dev/kmsg -ef $log && -f $root/dev/kmsg && $root/system/bin/cm17-health -ef $debug/health/cm17-health ]]
    cmp "$debug/health/health.rc" "$root/system/etc/init/cm17-health.rc"
    while read -r digest src; do
        dst=${src#"$debug/health"}
        if [[ $src == "$health_exec" ]]; then dst=/vendor/bin/hw/$health_bin; fi
        [[ $root$dst -ef $src && $(sha256sum "$root$dst" | cut -d' ' -f1) == "$digest" ]]
        awk -v dst="$dst" '$5==dst && $6 ~ /^ro,/ {++n; print $5,$6} END {exit n!=1}' \
            "/proc/$init/mountinfo" >> "$log.health-mounts"
    done < "$log.health-inputs"
    check_power_mounts health
    require_empty bpf.progs_loaded
    require_empty init.svc.netd
    health_client absent
    start_observed_service "$log.health-identity"
    end=$((SECONDS + 6))
    until grep -Fxq "caller add $health_name uid=1000 pid=$pid allowed=1" "$log.binder"; do
        if (( SECONDS >= end )) || [[ ! -d $root/proc/$pid ]]; then return 1; fi
        sleep 0.05
    done
    timeout 5 docker exec --user 2000:2000 "$container" /system/bin/service check "$health_name" |
        grep -Fx "Service $health_name: not found"
    grep -Fxq "find $health_name uid=2000 allowed=0" "$log.binder"
    sample_health first
}

verify_battery() {
    local child=$1 name
    sample_health last
    grep -Fxq "caller find $health_name uid=1000 pid=$child allowed=1" "$log.binder"
    for name in battery batteryproperties; do
        [[ $(grep -Fxc "caller add $name uid=1000 pid=$child allowed=1" "$log.binder") == 1 ]]
        [[ $(inside dumpsys --pid "$name") == "$child" ]]
    done
    check_registered "$container" "$log.binder" 1000 battery batteryproperties
    python3 -B "$here/diagnostic/joint_display.py" --health "$child" "$log.display-child"
    echo "Original SystemServer PID $child completed BatteryService and entered StartUsageService"
}
