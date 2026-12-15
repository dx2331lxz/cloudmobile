# Explicit, offline pair only. No class triggers or calls to power/installation APIs.
suspend_names=(suspend_control suspend_control_internal android.system.suspend.ISystemSuspend/default)

prepare_power_install() {
    local probe=$debug/power-install/probe
    [[ $pair_reader == true && -x $probe && ! -L $probe ]]
    python3 -B "$here/diagnostic/power_install.py" "$product/system" "$work/init"
    options+=(--mount "type=bind,src=$probe,dst=/system/bin/cm17-services,readonly")
}

check_power_mounts() {
    local sample=$1
    # Only the user 0 fixture can have a nested bind, verified on the same private tmpfs.
    if [[ $user_zero == true ]]; then
        python3 -B "$here/diagnostic/user_zero.py" "$debug/reader/manifests.txt" "$init" "$sample" > "$log.user0-$sample"
    fi
    awk -v allow="$user_zero" '$5=="/sys" && $6 ~ /^ro,/ && / - sysfs / {++sys; print $5,$6}
         $5=="/data" && $6 ~ /^rw,/ && / - tmpfs / && $4=="/" {++data; print $5,$6}
         $5=="/sys/power" || $5 ~ /^\/sys\/power\// || ($5 ~ /^\/data\// && allow!="true") {bad=1}
         END {exit !(sys==1 && data==1 && !bad)}' "/proc/$init/mountinfo" > "$log.power-$sample.mounts"
    inside sh -ec '
        for p in /sys /sys/power/state /sys/power/wakeup_count; do
            test ! -w "$p"
            if test -e "$p"; then echo "$p read-only"; else echo "$p absent"; fi
        done' >> "$log.power-$sample.mounts"
}

start_power_install() {
    local isolated exe uid caps pid name end file root=/proc/$init/root
    check_power_mounts before
    [[ ! -e $root/data/misc/installd/layout_version && -d $root/data/misc/installd ]]
    if [[ $user_zero == true ]]; then
        [[ $(ls -A "$root/data/user") == 0 ]]
    else
        [[ -z $(ls -A "$root/data/user") && -z $(ls -A "$root/data/app") ]]
    fi
    [[ $root/system/bin/cm17-services -ef $debug/power-install/probe ]]
    for file in hw/android.system.suspend-service installd; do
        cmp "$root/system/bin/$file" "$product/system/bin/$file"
        sha256sum "$product/system/bin/$file" >> "$log.inputs"
    done
    for file in system_suspend.rc installd.rc; do
        cmp "$root/system/etc/init/$file" "$work/init/$file"
        sha256sum "$work/init/$file" >> "$log.inputs"
    done
    for name in "${suspend_names[@]}" installd; do
        inside service check "$name" | grep -Fx "Service $name: not found"
    done
    for isolated in system_suspend installd; do
        if [[ $isolated == system_suspend ]]; then
            exe=hw/android.system.suspend-service
            uid=1000
            caps=0000000000000000
            name=${suspend_names[2]}
        else
            exe=installd
            uid=0
            caps=00000000002000fb
            name=installd
        fi
        start_observed_service "$log.$isolated.identity"
        end=$((SECONDS + 5))
        until grep -Fxq "caller add $name uid=$uid pid=$pid allowed=1" "$log.binder"; do
            if (( SECONDS >= end )) || [[ ! -d $root/proc/$pid ]]; then return 1; fi
            sleep 0.05
        done
    done
    sample_power_install first
}

sample_power_install() {
    local sample=$1 root=/proc/$init/root service exe uid pid tick proc name item target inode
    local -a names
    check_power_mounts "$sample"
    for service in system_suspend installd; do
        if [[ $service == system_suspend ]]; then
            exe=hw/android.system.suspend-service
            uid=1000
            names=("${suspend_names[@]}")
        else
            exe=installd
            uid=0
            names=(installd)
        fi
        pid=$(awk '$1=="Pid:" {print $2}' "$log.$service.identity")
        tick=$(awk '$1=="StartTicks:" {print $2}' "$log.$service.identity")
        proc=$root/proc/$pid
        [[ $pid =~ ^[1-9][0-9]*$ && $proc/exe -ef $root/system/bin/$exe ]]
        [[ $(awk '{sub(/^.*\) /, ""); print $20}' "$proc/stat") == "$tick" ]]
        [[ $(inside getprop "init.svc.$service") == running && $(grep -c "started service '$service' has pid " "$log") == 1 ]]
        if grep -Eq "Service '$service' .* (received|exited)" "$log"; then return 1; fi
        awk '/^(Uid|CapEff|CapPrm|CapInh|CapBnd|CapAmb|NoNewPrivs):/ {$1=$1; print}' "$proc/status" |
            sort > "$log.$service.$sample.status"
        awk '/^(Uid|CapEff|CapPrm|CapInh|CapBnd|CapAmb|NoNewPrivs):/ {$1=$1; print}' "$log.$service.identity" |
            sort | cmp - "$log.$service.$sample.status"
        for name in "${names[@]}"; do
            [[ $(grep -Fxc "caller add $name uid=$uid pid=$pid allowed=1" "$log.binder") == 1 ]]
        done
        check_registered "$container" "$log.binder" "$uid" "${names[@]}"
        inside logcat -d -b main -b system -b crash -v threadtime --pid="$pid" '*:V' > "$log.$service.$sample.log"
        if [[ $service == system_suspend ]]; then
            for name in wakeup_count state; do
                grep -Fq "error opening /sys/power/$name" "$log.$service.$sample.log"
            done
            # Both ends of the virtual fallback are unnamed, connected Unix stream sockets.
            : > "$log.$service.$sample.sockets"
            for item in "$proc"/fd/*; do
                target=$(readlink "$item") || continue
                case "$target" in
                    /sys/power/state|/sys/power/wakeup_count) return 1 ;;
                    socket:*) inode=${target//[!0-9]/}
                              awk -v id="$inode" 'NF==7 && $7==id && $5=="0001" && $6=="03" {print $7}' \
                                  "$proc/net/unix" >> "$log.$service.$sample.sockets" ;;
                esac
            done
            [[ $(sort -u "$log.$service.$sample.sockets" | wc -l) -ge 2 ]]
        else
            printf '3\0' | cmp - "$root/data/misc/installd/layout_version"
            [[ -d $root/data/misc/user/0 ]]
        fi
    done
    for uid in 2000 1000; do
        timeout 6 docker exec --user "$uid:1000" "$container" /system/bin/cm17-services power-install |
            tee "$log.power-$sample.probe-$uid"
    done
    python3 -c 'import time; print(time.monotonic_ns())' > "$log.power-$sample.time"
    if [[ $sample == last ]]; then
        (( $(cat "$log.power-last.time") - $(cat "$log.power-first.time") >= 8000000000 ))
        cmp "$log.system_suspend.first.sockets" "$log.system_suspend.last.sockets"
    fi
    echo "Verified power and install service identities and four Binder descriptors ($sample)"
}

verify_power_clients() {
    local child=$1 name
    [[ $child =~ ^[1-9][0-9]*$ ]]
    for name in installd "${suspend_names[2]}"; do
        grep -Fxq "caller find $name uid=1000 pid=$child allowed=1" "$log.binder"
    done
    if grep -Eq 'installd (not found|died)|Waited one second for android.system.suspend.ISystemSuspend/default' \
            "$log.zygote.last.child"; then return 1; fi
    grep -Fq 'StartPowerManager took to complete:' "$log.zygote.last.child"
    grep -Fq 'SystemServerTiming: StartThermalManager' "$log.zygote.last.child"
    echo "SystemServer PID $child found installd and reached StartThermalManager"
}
