# Sourced only by explicit Zygote pair modes. No late-init or class_start.
verify_runtime_maps() {
    local host=$1 lib=$2 runtime=$3
    [[ $host =~ ^[1-9][0-9]+$ ]] || return 1
    python3 -B "$here/diagnostic/metadata_evidence.py" wait-maps "$host" "/system/$lib/libandroid_runtime.so" \
        "$runtime" >> "$log.runtime-maps" || return 1
    python3 -B "$here/diagnostic/metadata_evidence.py" wait-maps "$host" "/system/$lib/libselinux.so" \
        "$product/system/$lib/libselinux.so" >> "$log.runtime-maps"
}

query_zygote() {
    local name=$1 target=$2 sample=$3 binary=$4 file="$log.$1.$3"
    local proc="/proc/$init/root/proc/$target" status=0
    timeout 14 docker exec --user 1000:1000 "$container" /system/bin/cm17-zygote-query "$name" "$target" \
        > "$file.query" || status=$?
    cat "$file.query"
    if [[ $status == 0 && $proc/exe -ef /proc/$init/root/system/bin/$binary ]]; then
        awk '{sub(/^.*\) /, ""); print $20}' "$proc/stat" > "$file.start"
        [[ $(cat "$file.start") == "$(awk '$1=="StartTicks:"{print $2}' "$log.$name.identity")" ]] || return 1
        readlink "$proc/ns/mnt" > "$file.ns"
        awk '$5 == "/" { ++roots; print $1, $3, $5, $6 } / shared:/ { shared=1 }
             $5 == "/storage" || index($5, "/storage/")==1 { inherited=1 }
             END { exit !(roots == 1 && !shared && !inherited) }' "$proc/mountinfo" > "$file.root"
    else
        status=1
    fi
    # Save the first PID's evidence even if the system server child has already died.
    inside logcat -d -b main -b system -b crash -v threadtime --pid="$target" '*:V' > "$file.log"
    if [[ $name == zygote ]]; then
        local child
        child=$(awk -v p="$target" '$3==p && /System server process [0-9]+ has been created/ {print $(NF-3)}' "$file.log")
        if [[ $child =~ ^[1-9][0-9]*$ ]]; then
            if [[ $sample == first ]]; then echo "Observed system server fork PID $child"; fi
            echo "$child" > "$file.fork"
            inside logcat -d -b main -b system -b crash -v threadtime --pid="$child" '*:V' > "$file.child"
        fi
    fi
    [[ $status == 0 && $(inside getprop "init.svc.$name") == running ]]
    [[ $(grep -c "started service '$name' has pid " "$log") == 1 ]]
    ! grep -Eq "Service '$name' .* (received|exited)" "$log" || return 1
    grep -Fq 'Accepting command socket connections' "$file.log"
    if grep -Eq 'Failed to unshare|Failed to mount\(\) rootfs|Failed to mount tmpfs' "$file.log"; then return 1; fi
    if cmp -s "$file.ns" "$log.init.ns"; then return 1; fi
}

check_input_environment() {
    local proc=$1 sample=$2 path
    awk '$5=="/sys" && $6 ~ /^ro,/ && / - sysfs / {print $5,$6; ++sys}
         END {exit sys!=1}' "$proc/mountinfo" > "$log.input-$sample.mounts"
    for path in /dev/input /dev/uinput; do
        [[ ! -e $proc/root$path && ! -L $proc/root$path ]]
        echo "absent $path" >> "$log.input-$sample.mounts"
    done
}

check_platform_flags() {
    local root=/proc/$init/root service=system_aconfigd_platform_init pid
    cmp "$root/system/bin/aconfigd-system" "$product/system/bin/aconfigd-system"
    cmp "$root/system/etc/init/cm17-aconfig.rc" "$work/init/cm17-aconfig.rc"
    awk '$5=="/metadata" && $6 ~ /^rw,/ && / - tmpfs / {++n; print $5,$6}
         $5 ~ /^\/metadata\// {bad=1} END {exit !(n==1 && !bad)}' "/proc/$init/mountinfo" > "$log.aconfig-mount"
    grep -F "$service" "$log" > "$log.aconfig-init"
    pid=$(awk -v name="'$service'" '/started service/ && index($0,name) {print $NF}' "$log.aconfig-init")
    [[ $pid =~ ^[1-9][0-9]+$ ]]
    [[ $(grep -Fc "Service '$service' (pid $pid) exited with status 0 " "$log.aconfig-init") == 1 ]]
    [[ $(inside getprop "init.svc.$service") == stopped ]]
    require_empty init.svc.system_aconfigd_socket_service
    require_empty init.svc.mainline_aconfigd_socket_service
    [[ ! -e $root/dev/socket/aconfigd_system && ! -e $root/dev/socket/aconfigd_mainline ]]
    [[ -z $(inside pidof aconfigd-system || true) ]]
    python3 -B "$here/diagnostic/aconfig.py" --check "$product" "$root" > "$log.aconfig-files"
    awk '$2!=1000 || $3!=1000 || $4!=($1 ~ /\/maps\// ? 444 : 644) {bad=1}
         END {exit !(NR==24 && !bad)}' "$log.aconfig-files"
    echo "Platform flags initialized once by PID $pid, 24 files match across four partitions"
}

check_protolog_path() {
    local root=/proc/$init/root file source=$product/system/etc/core.protolog.pb
    # Resolve the absolute link inside Android, never relative to the host root.
    [[ $(readlink "$root/etc/core.protolog.pb") == /system/etc/core.protolog.pb ]]
    [[ -f $root/system/etc/core.protolog.pb && ! -L $root/system/etc/core.protolog.pb ]]
    [[ $(inside readlink -f /etc/core.protolog.pb) == /system/etc/core.protolog.pb ]]
    inside sha256sum /etc/core.protolog.pb /system/etc/core.protolog.pb > "$log.protolog-path"
    [[ $(cut -d' ' -f1 "$log.protolog-path" | sort -u) == "$(sha256sum "$source" | cut -d' ' -f1)" ]]
    for file in cgroups.json task_profiles.json; do
        [[ ! -L $root/etc/$file && $root/etc/$file -ef $root/system/etc/$file ]]
        cmp "$root/etc/$file" "$product/system/etc/$file"
    done
}

observe_input_service() {
    local child=$1 primary=$2 proc="/proc/$init/root/proc/$1" end=$((SECONDS + 8))
    [[ $child =~ ^[1-9][0-9]+$ ]]
    grep -E '^(Pid|PPid|Uid|Gid|CapEff|CapPrm|CapInh|CapBnd|CapAmb|NoNewPrivs):' "$proc/status" > "$log.input-status"
    [[ $(awk '{sub(/^.*\) /, ""); print $20}' "$proc/stat") == "$(awk '{print $2}' "$log.priority")" ]]
    python3 -B "$here/diagnostic/joint_display.py" --input-status "$child" "$primary" "$log.input-status"
    check_input_environment "$proc" child
    if [[ $platform_flags == true ]]; then
        awk '$6 ~ /^\/metadata\/aconfig\/(boot|maps)\// {print $2,$5,$6}' "$proc/maps" > "$log.aconfig-maps"
    fi
    # Have the client ready before publication. A later exception can kill the child in milliseconds.
    {
        until grep -Fxq 'add input uid=1000 allowed=1' "$log.binder"; do
            [[ -d $proc && $SECONDS -lt $end ]] || return 1
            sleep 0.01
        done
        echo query
    } | timeout 12 docker exec -i --user 0:0 "$container" /system/bin/sh -ec '
        read -r signal && test "$signal" = query || exit 1
        /system/bin/dumpsys --pid input
        /system/bin/service check input
    ' > "$log.input-owner"
    [[ $(head -1 "$log.input-owner") == "$child" ]]
    grep -Fxq 'Service input: found' "$log.input-owner"
    grep -Fxq 'find input uid=0 allowed=1' "$log.binder"
}

check_zygote_pair() {
    local isolated=zygote_secondary exe=app_process32 pid primary secondary prop file actual
    local host watcher child tick first last failed=0
    local -a priority=()
    if [[ $pair_nice == true ]]; then
        priority=("$log.priority" "$nice_limit")
        awk -v n="$nice_limit" '/^Max nice priority / && $4 == n && $5 == n {++ok; print}
                  END {exit ok != 1}' "/proc/$init/limits" > "$log.nice"
    fi
    if [[ $pair_memfd == true ]]; then
        # libcutils caches this decision on first use. Set it before either fork.
        require_empty sys.use_memfd
        inside setprop sys.use_memfd true
        [[ $(inside getprop sys.use_memfd) == true ]]
        echo 'sys.use_memfd=true' >> "$log.control"
    fi
    if [[ $pair_platform == true ]]; then
        [[ /proc/$init/root/system/bin/servicemanager -ef $manager_binary ]]
        sha256sum "$manager_binary" >> "$log.inputs"
    fi
    [[ $(inside getprop ro.zygote) == zygote64_32 ]]
    [[ $(cat "/proc/$init/attr/current") == unconfined ]]
    grep -Eq '^Seccomp:[[:space:]]+2$' "/proc/$init/status"
    docker inspect --format '{{json .HostConfig.CapAdd}} {{json .HostConfig.SecurityOpt}}' "$container" > "$log.options"
    readlink "/proc/$init/ns/mnt" > "$log.init.ns"
    [[ $(cat "$log.init.ns") != "$(readlink /proc/self/ns/mnt)" ]]
    awk '$5 == "/mnt" && / - tmpfs / {mnt=$3}
         $5 == "/storage" && $4 == "/user/0" {store=$3; print $3, $4, $5}
         END { exit !(mnt && mnt==store) }' "/proc/$init/mountinfo" > "$log.init.storage"
    for file in /system/bin/app_process32 /system/etc/init/zygote_secondary.rc /system/bin/cm17-zygote-query; do
        case "$file" in
            */app_process32) actual=$product$file ;;
            */zygote_secondary.rc) actual=$work/init/zygote_secondary.rc ;;
            */cm17-zygote-query) actual=$work/query ;;
        esac
        [[ $(inside sha256sum "$file" | cut -d' ' -f1) == "$(sha256sum "$actual" | cut -d' ' -f1)" ]]
        sha256sum "$actual" >> "$log.inputs"
    done
    if [[ $system_scope == true ]]; then
        source "$here/diagnostic/cgroup_scope.sh"
        [[ $(inside sha256sum /system/bin/cm17-scope | cut -d' ' -f1) == "$(sha256sum "$work/scope" | cut -d' ' -f1)" ]]
        sha256sum "$work/scope" >> "$log.inputs"
        prepare_system_scope "$container" "$init" /system/bin/cm17-scope > "$log.scope"
        cat "$log.scope"
    fi
    if [[ $offline_runtime == true ]]; then
        [[ $(inside getprop ro.debuggable) == 1 && $(inside getprop ro.build.type) == userdebug ]]
        inside test -e /.dockerenv
        sha256sum "$debug/runtime/libandroid_runtime.so" >> "$log.inputs"
        awk '$5 == "/system/lib64/libandroid_runtime.so" && $6 ~ /^ro,/ {++n; print $3, $5, $6}
             END {exit n != 1}' "/proc/$init/mountinfo" > "$log.runtime-mount"
        require_empty ro.cm17.offline_system_server
        inside setprop ro.cm17.offline_system_server 1
        [[ $(inside getprop ro.cm17.offline_system_server) == 1 ]]
        echo 'ro.cm17.offline_system_server=1' >> "$log.control"
    fi
    if [[ $platform_flags == true ]]; then check_platform_flags; fi
    if [[ $pair_reader == true ]]; then check_apex_reader; fi
    if [[ $pair_power_install == true ]]; then start_power_install; fi
    if [[ $joint_health == true ]]; then start_health; fi
    if [[ $power_hal == true ]]; then start_power_hal; fi
    if [[ $joint_netd == true ]]; then start_joint_listener; fi
    if [[ $input_service == true ]]; then
        check_input_environment "/proc/$init" init
        if [[ $protolog == true ]]; then check_protolog_path; fi
        cmp "/proc/$init/root/system/lib64/libinputflinger.so" "$product/system/lib64/libinputflinger.so"
        sha256sum "$product/system/lib64/libinputflinger.so" >> "$log.inputs"
        inside service check input | grep -Fx 'Service input: not found'
    fi
    start_observed_service "$log.$isolated.identity"
    secondary=$pid
    query_zygote "$isolated" "$secondary" first "$exe"
    if [[ $offline_runtime == true ]]; then
        host=$(awk '$1=="HostPid:" {print $2}' "$log.$isolated.identity")
        verify_runtime_maps "$host" lib "$product/system/lib/libandroid_runtime.so"
    fi
    isolated=zygote
    exe=app_process64
    start_observed_service "$log.$isolated.identity"
    primary=$pid
    if [[ $input_service == true ]]; then grep -Fxq "CapEff: $bound" "$log.zygote.identity"; fi
    if [[ $system_scope == true ]]; then
        host=$(awk '$1=="HostPid:" {print $2}' "$log.zygote.identity")
        python3 -B "$here/diagnostic/observe_service.py" --group "$container" "$host" "${priority[@]}" > "$log.member" &
        watcher=$!
    fi
    # A child failure can terminate the primary just after a successful first query.
    # Always collect both final samples and wait for the membership observer.
    query_zygote "$isolated" "$primary" first "$exe" &
    first=$!
    if [[ $offline_runtime == true ]]; then
        # Read mappings during preload, before an early child exit can kill the primary.
        verify_runtime_maps "$host" lib64 "$debug/runtime/libandroid_runtime.so" &
        local maps=$!
        wait "$maps" || failed=1
    fi
    local input_watcher art_watcher stats_watcher
    if [[ $input_service == true ]]; then
        wait "$watcher" || failed=1
        child=$(awk '$1=="pid" {print $2}' "$log.member")
        observe_input_service "$child" "$primary" &
        input_watcher=$!
        if [[ $artd == true ]]; then
            [[ $child =~ ^[1-9][0-9]+$ ]]
            watch_artd
            if [[ $netbpf_version == true ]]; then
                watch_stats_mapping "$child" > "$log.stats-maps" &
                stats_watcher=$!
            fi
            # Keep the original child and ART records even if the log buffers roll over.
            timeout 155 docker exec --user 0:0 "$container" /system/bin/logcat -b main -b system -b crash \
                -v threadtime -s artd:V dex2oat:V dex2oat64:V ArtService:V SystemServerTiming:V \
                PackageManager:V SystemServer:V AndroidRuntime:E CM17Net:I NetdService:V \
                NetworkManagement:V > "$log.art-stream" &
        fi
    fi
    wait "$first" || failed=1
    python3 -c 'import time; print(time.monotonic_ns())' > "$log.time-first"
    if [[ $system_scope == true ]]; then
        if [[ $input_service == false ]]; then wait "$watcher" || failed=1; fi
        cat "$log.member"
        child=$(awk '$1=="pid" {print $2}' "$log.member")
        [[ -n $child && -s $log.zygote.first.fork && $child == "$(cat "$log.zygote.first.fork")" ]] || failed=1
    fi
    [[ $primary != "$secondary" ]]
    if cmp -s "$log.zygote.first.ns" "$log.zygote_secondary.first.ns"; then return 1; fi
    for tick in {1..40}; do
        if grep -Eq "Service 'zygote(_secondary)?' .* (received|exited)" "$log"; then break; fi
        sleep 0.2
    done
    if [[ $artd == true ]]; then
        wait_dexopt "$child" || failed=1
        wait "$art_watcher" || failed=1
        if [[ $joint_netd == true ]]; then
            observe_joint_listener "$child" || failed=1
            if [[ $netbpf_version == true ]]; then wait "$stats_watcher" || failed=1; fi
            # The last poll may precede the final dexopt results if the child dies.
            # Keep the poll and its failure, and independently check the final log.
            local art_result=0
            for file in art-progress net-child; do
                python3 -B "$here/diagnostic/artd.py" --progress "$child" "$log.$file" \
                    > "$log.net-art-$file" 2>&1 || art_result=$?
            done
            echo "$art_result" > "$log.net-art-status"
        fi
    fi
    python3 -c 'import time; print(time.monotonic_ns())' > "$log.time-last"
    if [[ $input_service == true ]]; then wait "$input_watcher" || failed=1; fi
    query_zygote zygote "$primary" last app_process64 &
    first=$!
    query_zygote zygote_secondary "$secondary" last app_process32 &
    last=$!
    wait "$first" || failed=1
    wait "$last" || failed=1
    if [[ $pair_power_install == true ]]; then
        sample_power_install last
        verify_power_clients "$child"
    fi
    if [[ $pair_reader == true ]]; then
        inside logcat -d -b main -v threadtime -s CM17Apex:I > "$log.reader-audit"
        require_empty apexd.status
        [[ $(inside getprop init.svc.cm17-apex) == running ]]
        grep -Fq "active uid=1000 pid=$child count=40" "$log.reader-audit"
        grep -Fxq 'add platform_compat uid=1000 allowed=1' "$log.binder"
    fi
    [[ $failed == 0 ]]
    (( $(cat "$log.time-last") - $(cat "$log.time-first") >= 8000000000 ))
    for file in zygote zygote_secondary; do
        cmp "$log.$file.first.ns" "$log.$file.last.ns"
    done
    if [[ $offline_runtime == true ]]; then
        grep -Fq 'CM17 offline system_server: no SELinux domain available' "$log.zygote.last.child"
        [[ $(inside pidof system_server) == "$child" ]]
        if [[ $pair_nice == true ]]; then
            priority=("$log.priority-final" "$nice_limit")
            grep -Fq 'Entered the Android system server!' "$log.zygote.last.child"
            grep -Fq 'SystemServerInitThreadPool: Creating instance' "$log.zygote.last.child"
            if grep -Eq 'FATAL EXCEPTION IN SYSTEM PROCESS|System zygote died with fatal exception' "$log.zygote.last.child"; then
                return 1
            fi
        fi
        if [[ $pair_memfd == true ]]; then
            grep -F '/memfd:ApplicationSharedMemory' "/proc/$init/root/proc/$child/maps" > "$log.shared-memory"
        fi
        if [[ $pair_platform == true ]]; then
            grep -Fxq 'add system_server_dumper uid=1000 allowed=1' "$log.binder"
            inside service check system_server_dumper | grep -Fx 'Service system_server_dumper: found'
        fi
        python3 -B "$here/diagnostic/observe_service.py" --group "$container" "$host" "${priority[@]}" > "$log.member-group-final"
        if [[ $pair_nice == true ]]; then cmp "$log.priority" "$log.priority-final"; fi
        [[ $(awk '{print $2, $4}' "$log.member") == "$(awk '{print $2, $4}' "$log.member-group-final")" ]]
        grep -Eq ' uid 1000$' "$log.member-group-final"
    fi
    for prop in sys.boot_completed bpf.progs_loaded init.svc.netd; do require_empty "$prop"; done
    echo "Verified both Zygote sockets and mount namespaces only"
}
