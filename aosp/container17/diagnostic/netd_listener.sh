# Offline r2 listener. The joint variant uses only the real framework client.
prepare_netd_listener() {
    local dir=$debug/netd
    if [[ $joint_netd == true ]]; then
        [[ $artd == true && $joint_display == true && $manager_binary == "$debug/joint-netd/servicemanager" ]]
    else
        [[ $mode == netd-listener ]]
        manager_binary=$dir/servicemanager
        options+=(--name "lxz_cm17_listener_${work##*.}")
    fi
    [[ -x $manager_binary && ! -L $manager_binary && -x $dir/cm17-netd-listener && ! -L $dir/cm17-netd-listener ]]
    options+=(--mount "type=bind,src=$dir/cm17-netd-listener,dst=/system/bin/cm17-netd-listener,readonly")
    cat > "$work/init/cm17-netd-listener.rc" <<'RC'
service cm17-netd-listener /system/bin/cm17-netd-listener serve
    user root
    group root
    capabilities
    disabled
    oneshot
RC
    chmod 0644 "$work/init/cm17-netd-listener.rc"
    if [[ $netbpf_version == true ]]; then
        [[ $joint_netd == true ]]
        python3 -B "$here/diagnostic/netbpf_version.py" --prepare \
            "$product/system/etc/init/netbpfload.rc" "$work/init/netbpfload.rc"
        if [[ $offline_clat == true ]]; then prepare_offline_clat; fi
        if [[ $offline_maps == true ]]; then prepare_offline_maps; fi
    fi
    sha256sum "$dir/cm17-netd-listener" "$manager_binary" "$work/init/"*.rc "$work/init/hw/init.rc" > "$log.net-inputs"
}

prepare_offline_clat() {
    local rel=com.android.tethering/lib64/libservice-connectivity.so
    local orig=$debug/apex/$rel copy=$apex/$rel candidate=$debug/clat/libservice-connectivity.so
    local digest
    # prepare_artd has already proved the sole init.rc change and made a private tree.
    [[ $apex == "$work/apex" && $artd == true && $joint_netd == true && $netbpf_version == true ]]
    [[ $(realpath -e "$copy") == "$copy" && -f $copy && ! $copy -ef $orig && $(stat -c %h "$copy") == 1 ]]
    [[ -f $candidate && ! -L $candidate && -s $candidate && ! $candidate -ef $orig ]]
    cmp "$orig" "$copy"
    [[ $(sha256sum "$orig" | cut -d' ' -f1) == 0e1562ef91936eb817c6a88a237d7d83963be72298ae784d86d62f89a40ef741 ]]
    digest=$(cat "$debug/clat/digest")
    [[ $digest =~ ^[a-f0-9]{64}$ && $(sha256sum "$candidate" | cut -d' ' -f1) == "$digest" ]]
    cat "$candidate" > "$copy"
    cmp "$candidate" "$copy"
    [[ $(stat -c '%u:%g:%a' "$orig") == "$(stat -c '%u:%g:%a' "$copy")" ]]
    LC_ALL=C diff -qr --no-dereference "$debug/apex/com.android.tethering" "$apex/com.android.tethering" \
        > "$log.clat-diff" || [[ $? == 1 ]]
    [[ $(cat "$log.clat-diff") == "Files $orig and $copy differ" ]]
    sha256sum "$orig" "$candidate" "$copy" > "$log.clat-inputs"
}

prepare_offline_maps() {
    local rel=com.android.tethering/javalib/service-connectivity.jar
    local orig=$debug/apex/$rel copy=$apex/$rel candidate=$debug/maps/service-connectivity.jar
    local digest
    [[ $offline_clat == true && $apex == "$work/apex" && -s $log.clat-inputs ]]
    [[ $(realpath -e "$copy") == "$copy" && -f $copy && ! $copy -ef $orig && $(stat -c %h "$copy") == 1 ]]
    [[ -f $candidate && ! -L $candidate && -s $candidate && ! $candidate -ef $orig ]]
    cmp "$orig" "$copy"
    [[ $(sha256sum "$orig" | cut -d' ' -f1) == 50603c8931eb1cc4e41bc972cf01498daae49ad2525b57052f20e7ef3a0384ce ]]
    digest=$(cat "$debug/maps/digest")
    [[ $digest =~ ^[a-f0-9]{64}$ && $(sha256sum "$candidate" | cut -d' ' -f1) == "$digest" ]]
    cat "$candidate" > "$copy"
    cmp "$candidate" "$copy"
    [[ $(stat -c '%u:%g:%a' "$orig") == "$(stat -c '%u:%g:%a' "$copy")" ]]
    # J15 already checked the only ART and CLAT differences. Require exactly one more.
    LC_ALL=C diff -qr --no-dereference "$debug/apex/com.android.tethering" "$apex/com.android.tethering" \
        > "$log.maps-diff" || [[ $? == 1 ]]
    { cat "$log.clat-diff"; echo "Files $orig and $copy differ"; } | LC_ALL=C sort > "$work/expected-diff"
    LC_ALL=C sort "$log.maps-diff" | cmp "$work/expected-diff" -
    sha256sum "$orig" "$candidate" "$copy" > "$log.maps-inputs"
}

observe_clat_state() {
    local lib=/apex/com.android.tethering/lib64/libservice-connectivity.so
    [[ /proc/$init/root$lib -ef $work$lib ]] || return 1
    sha256sum --quiet -c "$log.clat-inputs" || return 1
    if [[ $offline_maps == true ]]; then
        local jar=/apex/com.android.tethering/javalib/service-connectivity.jar
        [[ /proc/$init/root$jar -ef $work$jar && ! -e /proc/$init/root/sys/fs/bpf/netd_shared ]] || return 1
        sha256sum --quiet -c "$log.maps-inputs" || return 1
    fi
    [[ $(docker inspect -f '{{.HostConfig.NetworkMode}}' "$container") == none ]] || return 1
    awk -F: 'NR>2 {gsub(/ /, "", $1); print $1; if ($1 != "lo") bad=1}
             END {exit (NR != 3 || bad)}' "/proc/$init/net/dev" || return 1
    docker top "$container" -eo pid,comm | awk 'NR>1 && $2=="clatd"{bad=1} END{exit (NR<2 || bad)}'
}

listener_snapshot() {
    inside logcat -b main -d -v threadtime -s CM17Net:I > "$log.net-events"
}

listener_live() {
    [[ /proc/$host/exe -ef $debug/netd/cm17-netd-listener ]] || return 1
    [[ $(awk '{print $22}' "/proc/$host/stat") == "$ticks" ]] || return 1
    [[ $(inside getprop init.svc.cm17-netd-listener) == running ]] || return 1
    [[ $(inside dumpsys --pid netd) == "$server" ]]
}

check_version_mount() {
    local file=/system/etc/init/netbpfload.rc
    [[ /proc/$init/root$file -ef $work/init/netbpfload.rc ]]
    awk '$5=="/system/etc/init" && $6 ~ /^ro,/ {print $5,$6; ++n} END {exit n!=1}' \
        "/proc/$init/mountinfo" > "$log.version-mount"
    timeout 5 docker exec --user 1000:1000 "$container" /system/bin/cat "$file" > "$log.version-read"
    python3 -B "$here/diagnostic/netbpf_version.py" --check "$log.version-read"
    cmp "$log.version-read" "$work/init/netbpfload.rc"
    [[ $(inside getprop ro.build.version.sdk_full) == 37.2 ]]
    echo "Verified original API 37.2 comment read by UID 1000 on the read-only init mount"
}

record_offline_state() {
    local prop value
    for prop in bpf.progs_loaded init.svc.bpfloader init.svc.netd1shot init.svc.netd sys.boot_completed; do
        value=$(inside getprop "$prop") || return 1
        printf '%s=%s\n' "$prop" "$value"
        [[ -z $value ]] || return 1
    done
    ! grep -Eq "started service '(bpfloader|netd1shot|netd)'|action=load-bpf-programs" "$log"
}

watch_stats_mapping() {
    local child=$1 host end=$((SECONDS + 125)) lib=/apex/com.android.tethering/lib64/libnetworkstats.so
    host=$(awk '$1=="pid" {print $4}' "$log.member")
    [[ $host =~ ^[1-9][0-9]+$ && $(awk '/^NSpid:/ {print $NF}' "/proc/$host/status") == "$child" ]]
    if [[ $offline_clat == true ]]; then
        python3 -B "$here/diagnostic/clat.py" --maps "$host" "$debug" "$child" "$log.binder"
        return
    fi
    until grep -Fxq "caller add network_management uid=1000 pid=$child allowed=1" "$log.binder"; do
        [[ -d /proc/$host && $SECONDS -lt $end ]] || return 1
        sleep 0.05
    done
    python3 -B "$here/diagnostic/metadata_evidence.py" wait-maps "$host" "$lib" "$debug$lib"
}

start_joint_listener() {
    local isolated=cm17-netd-listener exe=cm17-netd-listener uid=0 caps=0000000000000000
    local pid host ticks server end
    [[ /proc/$init/root/system/bin/$exe -ef $debug/netd/$exe ]]
    [[ /proc/$init/root/system/bin/servicemanager -ef $manager_binary ]]
    sha256sum --quiet -c "$log.net-inputs"
    require_empty init.svc.netd
    require_empty bpf.progs_loaded
    if [[ $netbpf_version == true ]]; then
        check_version_mount
        record_offline_state > "$log.version-before"
        if [[ $offline_clat == true ]]; then observe_clat_state > "$log.clat-before"; fi
    fi
    if grep -q '^caller add netd ' "$log.binder"; then return 1; fi
    start_observed_service "$log.net-identity"
    host=$(awk '$1=="HostPid:" {print $2}' "$log.net-identity")
    ticks=$(awk '$1=="StartTicks:" {print $2}' "$log.net-identity")
    server=$pid
    end=$((SECONDS + 5))
    until grep -Fxq "caller add netd uid=0 pid=$server allowed=1" "$log.binder"; do
        (( SECONDS < end )) || return 1
        sleep 0.05
    done
    listener_live
}

observe_joint_listener() {
    local child=$1 server host ticks tick
    server=$(awk '$1=="Pid:" {print $2}' "$log.net-identity")
    host=$(awk '$1=="HostPid:" {print $2}' "$log.net-identity")
    ticks=$(awk '$1=="StartTicks:" {print $2}' "$log.net-identity")
    # Keep evidence even if a later fatal exception kills the child before final sampling.
    for tick in {1..40}; do
        [[ -d /proc/$init/root/proc/$child ]] || break
        if grep -Eq "Service 'zygote(_secondary)?' .* (received|exited)" "$log"; then break; fi
        sleep 0.2
    done
    listener_snapshot || return 1
    inside logcat -d -b main -b system -b crash -v threadtime --pid="$child" '*:V' > "$log.net-child" || return 1
    if [[ $netbpf_version == true ]]; then
        record_offline_state > "$log.version-after" || return 1
        cmp "$log.version-before" "$log.version-after" || return 1
        if [[ $offline_clat == true ]]; then
            observe_clat_state > "$log.clat-after" || return 1
            cmp "$log.clat-before" "$log.clat-after" || return 1
            python3 -B "$here/diagnostic/clat.py" "$child" "$log.net-child" || return 1
            if [[ $offline_maps == true ]]; then
                python3 -B "$here/diagnostic/netbpf_version.py" --maps "$child" "$log.net-child" || return 1
            fi
        fi
    fi
    python3 -B "$here/diagnostic/netd_listener.py" --joint "$log" "$server" "$child" || return 1
    listener_live || return 1
    sha256sum --quiet -c "$log.net-inputs" || return 1
    [[ $(inside pidof system_server) == "$child" ]] || return 1
    inside dumpsys --pid network_management > "$log.net-owner" || return 1
    [[ $(cat "$log.net-owner") == "$child" ]] || return 1
    [[ $(grep 'listeners=' "$log.net-events" | tail -1) =~ listeners=[1-9][0-9]*$ ]] || return 1
    require_empty bpf.progs_loaded || return 1
    require_empty init.svc.netd || return 1
    require_empty sys.boot_completed || return 1
    echo "Verified live network_management owner $child and offline listener $server"
    if [[ $netbpf_version == true ]]; then
        python3 -B "$here/diagnostic/netbpf_version.py" --progress "$child" "$log" || return 1
        inside dumpsys --pid netstats > "$log.stats-owner" || return 1
        [[ $(cat "$log.stats-owner") == "$child" ]] || return 1
        echo "Verified live netstats owner $child"
    fi
}

listener_sync() {
    local deadline=$((SECONDS + 6))
    until grep -Eq '^registered uid=1000 pid=[0-9]+ version=18 unsupported=109$' "$log.net-1000"; do
        (( SECONDS < deadline )) || return 1
        sleep 0.05
    done
    until listener_snapshot && grep -q 'listeners=1$' "$log.net-events"; do
        (( SECONDS < deadline )) || return 1
        sleep 0.05
    done
    listener_live
    cut -d' ' -f1 /proc/uptime > "$log.net-time"
    sleep 8
    listener_live
    listener_snapshot
    [[ $(grep 'listeners=' "$log.net-events" | tail -1) == *listeners=1 ]]
    cut -d' ' -f1 /proc/uptime >> "$log.net-time"
    printf y
    deadline=$((SECONDS + 4))
    until grep -Eq '^repeated uid=1000 pid=[0-9]+$' "$log.net-1000"; do
        (( SECONDS < deadline )) || return 1
        sleep 0.05
    done
    sleep 0.2
    listener_snapshot
    [[ $(grep -c 'registered uid=1000 ' "$log.net-events") == 2 ]]
    printf z
}

check_netd_listener() {
    local init host ticks server watcher uid field prop end=$((SECONDS + 15)) idfile=$log.net-identity
    local path=/system/bin/cm17-netd-listener
    init=$(docker inspect -f '{{.State.Pid}}' "$container")
    [[ /proc/$init/root$path -ef $debug/netd/cm17-netd-listener ]]
    [[ /proc/$init/root/system/bin/servicemanager -ef $manager_binary ]]
    docker inspect -f '{{.HostConfig.NetworkMode}} {{.HostConfig.Privileged}} {{.HostConfig.ReadonlyRootfs}} {{len .HostConfig.CapAdd}} {{.HostConfig.Memory}} {{.HostConfig.PidsLimit}}' \
        "$container" > "$log.net-limits"
    grep -Fxq 'none false true 0 1073741824 256' "$log.net-limits"
    until [[ $(inside getprop servicemanager.ready 2>/dev/null || :) == true ]]; do
        (( SECONDS < end )) || return 1
        sleep 0.1
    done
    [[ $(inside getprop logd.ready) == true ]]
    if grep -q '^caller add netd ' "$log.binder"; then return 1; fi
    python3 -B "$here/diagnostic/observe_service.py" "$init" cm17-netd-listener > "$idfile" &
    watcher=$!
    end=$((SECONDS + 4))
    until grep -Fxq ready "$idfile"; do
        (( SECONDS < end )) || return 1
        sleep 0.02
    done
    inside setprop ctl.start cm17-netd-listener
    wait "$watcher"
    server=$(awk '$1=="Pid:" {print $2}' "$idfile")
    host=$(awk '$1=="HostPid:" {print $2}' "$idfile")
    ticks=$(awk '$1=="StartTicks:" {print $2}' "$idfile")
    [[ $server =~ ^[1-9][0-9]+$ && $host =~ ^[1-9][0-9]+$ ]]
    grep -Eq '^Uid:([[:space:]]+0){4}$' "$idfile"
    grep -Eq '^Gid:([[:space:]]+0){4}$' "$idfile"
    grep -Fxq 'NoNewPrivs: 1' "$idfile"
    for field in CapEff CapPrm CapInh CapBnd CapAmb; do
        grep -Fxq "$field: 0000000000000000" "$idfile"
    done
    until grep -Fxq "caller add netd uid=0 pid=$server allowed=1" "$log.binder"; do
        (( SECONDS < end )) || return 1
        sleep 0.05
    done
    listener_live
    echo "Verified offline service pid=$server, no capabilities"
    for uid in 0 1017 2000 10000; do
        timeout 6 docker exec --user "$uid:$uid" "$container" "$path" check > "$log.net-$uid"
        cat "$log.net-$uid"
    done
    listener_sync | timeout 22 docker exec -i --user 1000:1000 "$container" "$path" check > "$log.net-1000"
    end=$((SECONDS + 5))
    while true; do
        listener_snapshot
        if [[ $(grep -c 'listeners=0$' "$log.net-events") == 2 ]]; then break; fi
        (( SECONDS < end )) || return 1
        sleep 0.1
    done
    listener_live
    python3 -B "$here/diagnostic/netd_listener.py" "$log" "$server"
    [[ $(grep -c "started service 'cm17-netd-listener' has pid " "$log") == 1 ]]
    grep -Eq "started service 'cm17-netd-listener' has pid $server$" "$log"
    if grep -Eq "started service '(netd|bpfloader|zygote|zygote_secondary|keystore2|vold|vendor.keymint-default)'|Service '(logd|servicemanager|cm17-netd-listener)' .* (received|exited)" "$log"; then
        return 1
    fi
    for prop in sys.boot_completed bpf.progs_loaded init.svc.netd init.svc.zygote init.svc.zygote_secondary; do
        require_empty "$prop"
    done
    [[ -z $(inside pidof system_server || true) ]]
    sha256sum --quiet -c "$log.net-inputs"
    for field in memory.events memory.peak pids.events pids.peak; do
        cat "/sys/fs/cgroup/system.slice/docker-$container.scope/$field" > "$log.$field"
    done
    awk '$1 ~ /^(oom|oom_kill|max)$/ && $2 != 0 {exit 1}' "$log.memory.events" "$log.pids.events"
    echo "Offline listener checks passed"
}
