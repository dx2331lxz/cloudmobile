# Sourced by the service fixture only. No framework triggers, networking, or shared writable volumes.
prepare_isolated_service() {
    if [[ $artd == true ]]; then
        source "$here/diagnostic/artd.sh"
        prepare_artd
        if [[ $variant == artd ]]; then return; fi
    fi
    if [[ $variant == zygote-pair ]]; then
        [[ $isolated == zygote ]]
        python3 -B "$here/diagnostic/prepare_rc.py" --isolated-service "$variant" "$product/system" "$work/init"
        cc -static -std=c11 -O2 -Wall -Wextra -Werror "$here/diagnostic/zygote_query.c" -o "$work/query"
        "$work/query" --self-test
        chmod 0755 "$work/query"
        options+=(--name "lxz_cm17_${work##*.}" --cap-add SYS_ADMIN --security-opt apparmor=unconfined
                  --mount "type=bind,src=$work/query,dst=/system/bin/cm17-zygote-query,readonly")
        if [[ $system_scope == true ]]; then
            cc -static -std=c11 -O2 -Wall -Wextra -Werror "$here/diagnostic/cgroup_scope.c" -o "$work/scope"
            options+=(--cgroupns private --mount "type=bind,src=$work/scope,dst=/system/bin/cm17-scope,readonly")
        fi
        if [[ $offline_runtime == true ]]; then
            local runtime=$debug/runtime/libandroid_runtime.so
            [[ $system_scope == true && -s $runtime && ! -L $runtime ]]
            options+=(--mount "type=bind,src=$runtime,dst=/system/lib64/libandroid_runtime.so,readonly")
            if [[ $pair_nice == true ]]; then options+=(--ulimit "nice=$nice_limit:$nice_limit"); fi
        fi
        if [[ $pair_reader == true ]]; then
            source "$here/diagnostic/apex_reader.sh"
            prepare_apex_reader
        fi
        if [[ $pair_power_install == true ]]; then
            source "$here/diagnostic/power_install.sh"
            prepare_power_install
        fi
    else
        python3 -B "$here/diagnostic/prepare_rc.py" --isolated-service "$isolated" "$product/system" "$work/init"
    fi
    if [[ $joint_display == true ]]; then
        [[ $variant == zygote-pair && $pair_power_install == true && $system_scope == true ]]
        if [[ $input_service == true ]]; then
            [[ $supervision == true && $health_offline == true ]]
            options+=(--cap-add BLOCK_SUSPEND)
        fi
        if [[ $no_system_other == true ]]; then
            [[ ! -e $product/system_other && ! -e $product/system_other.img ]]
            python3 -B "$here/diagnostic/joint_display.py" --no-system-other \
                "$product/system/build.prop" "$work/system.prop"
            sha256sum "$product/system/build.prop" "$work/system.prop" >> "$log.inputs"
            options+=(--mount "type=bind,src=$work/system.prop,dst=/system/build.prop,readonly")
        fi
        python3 -B "$here/diagnostic/prepare_rc.py" --isolated-service surfaceflinger "$product/system" "$work/init"
        prepare_graphics surfaceflinger-vkms
        if [[ $joint_health == true ]]; then
            source "$here/diagnostic/health.sh"
            prepare_health
            if [[ $power_hal == true ]]; then
                source "$here/diagnostic/power_hal.sh"
                prepare_power_hal
            fi
        else
            [[ $manager_binary == "$debug/joint/servicemanager" ]]
        fi
    elif [[ $variant == surfaceflinger-* ]]; then
        prepare_graphics "$variant"
    fi
    if [[ $variant == lmkd-delay ]]; then
        [[ $isolated == lmkd && -x $debug/lmkd-query ]]
        options+=(--mount "type=bind,src=$debug/lmkd-query,dst=/system/bin/cm17-lmkd-query,readonly")
    fi
    if [[ $isolated == zygote* ]]; then
        cat >> "$work/init/hw/init.rc" <<'RC'

on property:cm17.test.art=start
    mkdir /data/system 0775 system system
    mkdir /data/system/environ 0700 system system
    mkdir /data/dalvik-cache 0771 root root
    mkdir /data/resource-cache 0771 system system
    mkdir /data/misc/profiles 0771 system system
    mkdir /data/misc/profiles/cur 0771 system system
    mkdir /data/misc/profiles/ref 0771 system system
    mkdir /data/misc/apexdata 0711 root root
RC
        if [[ $user_zero == true ]]; then
            [[ $joint_health == true && $health_offline == true ]]
            python3 -B "$here/diagnostic/user_zero.py" "$debug/reader/manifests.txt" >> "$work/init/hw/init.rc"
        fi
        cat >> "$work/init/hw/init.rc" <<'RC'
    exec_start derive_classpath
    load_exports /data/system/environ/classpath
    exec_start art_boot
    mkdir /dev/cm17-classpath-ready 0700 root root
RC
    fi
}

prepare_graphics() {
    local isolated=surfaceflinger variant=$1
    source "$here/diagnostic/render.sh"
    prepare_renderer
    if [[ $variant =~ ^surfaceflinger-(hwc|ranchu|vkms)$ ]]; then
        source "$here/diagnostic/composer.sh"
        prepare_composer
        if [[ $variant == surfaceflinger-vkms ]]; then
            source "$here/diagnostic/minigbm.sh"
            prepare_minigbm
        fi
    fi
}

check_lmkd_queries() {
    local pid=$1 sample prop client=/system/bin/cm17-lmkd-query
    [[ $(inside sha256sum "$client" | cut -d' ' -f1) == "$(sha256sum "$debug/lmkd-query" | cut -d' ' -f1)" ]]
    sha256sum "$debug/lmkd-query" >> "$log.inputs"
    for sample in 1 2; do
        if [[ $sample == 2 ]]; then sleep 2; fi
        [[ $(inside getprop ro.lmk.delay_monitors_until_boot) == true ]]
        require_empty persist.device_config.lmkd_native.delay_monitors_until_boot
        require_empty sys.boot_completed
        timeout 4 docker exec --user 1000:1000 "$container" "$client" > "$log.query.$sample"
        cat "$log.query.$sample"
        # The fixture has no registered application processes. Expect a zero total.
        [[ $(cat "$log.query.$sample") == "LMK_GETKILLCNT pid=$pid uid=1069 count=0" ]]
        [[ $(inside getprop init.svc.lmkd) == running && $(inside pidof lmkd) == "$pid" ]]
    done
    service_snapshot "$pid"
    [[ $(cat "$log.target-state") == running && $(grep -c "started service 'lmkd' has pid " "$log") == 1 ]]
    if grep -Eq "Service 'lmkd' .* (received|exited)" "$log" ||
        grep -Eq 'Failed to initialize PSI monitors|Failure to initialize monitoring|Initialized monitors after boot completed' "$log.target"; then
        return 1
    fi
    for prop in sys.boot_completed bpf.progs_loaded init.svc.netd; do require_empty "$prop"; done
    echo "Verified only pre-boot lmkd queries with monitoring deferred"
}

configure_service_control() {
    local key
    case "$isolated:$1" in
        zygote:zygote-no-gl-preload|zygote:zygote-pair) key=ro.zygote.disable_gl_preload ;;
        lmkd:lmkd-delay)
            require_empty persist.device_config.lmkd_native.delay_monitors_until_boot
            key=ro.lmk.delay_monitors_until_boot ;;
        *) return 2 ;;
    esac
    require_empty "$key"
    inside setprop "$key" true
    [[ $(inside getprop "$key") == true ]] || return 1
    printf '%s=true\n' "$key" >> "$log.control"
}

service_snapshot() {
    # Capture the original process even if init already started a replacement.
    # Native dependencies such as libpsi and libEGL log under their own tags.
    local target=$1
    [[ $target =~ ^[1-9][0-9]+$ ]] || return 2
    inside logcat -d -b main -b system -b crash -v threadtime --pid="$target" '*:V' > "$log.target"
    inside getprop "init.svc.$isolated" > "$log.target-state"
    awk -v pid="$target" '/^--------- / {next} $3 != pid {exit 1}' "$log.target"
}

check_service_bound() {
    [[ $2 =~ ^[0-9a-f]{16}$ ]] || return 1
    # Measured r2 fixture, minus NET_RAW and MKNOD. Never grant WAKE_ALARM.
    local expected=0xa00405fb
    case "$1" in
        zygote-pair) (( expected |= 1 << 21 )) ;;
        zygote-pair-input) (( expected |= (1 << 21) | (1 << 36) )) ;;
    esac
    (( 16#$2 == expected ))
}

check_joint_bound() {
    if [[ $input_service == true ]]; then
        check_service_bound zygote-pair-input "$1"
    else
        check_service_bound zygote-pair "$1"
    fi
}

check_isolated_service() {
    if [[ $variant == artd ]]; then
        probe_artd
        return
    fi
    if [[ $joint_display == true ]]; then
        [[ $variant == zygote-pair && $isolated == zygote && $pair_power_install == true ]]
        if [[ $no_system_other == true ]]; then
            local root_pid
            root_pid=$(docker inspect -f '{{.State.Pid}}' "$container")
            [[ /proc/$root_pid/root/system/build.prop -ef $work/system.prop ]]
            awk '$5=="/system/build.prop" && $6 ~ /^ro,/ {++n} END {exit n!=1}' "/proc/$root_pid/mountinfo"
            [[ $(inside getprop ro.cp_system_other_odex) == 0 ]]
            require_empty sys.cppreopt
            sample_preopt > "$log.preopt-control"
        fi
        check_selected_service surfaceflinger surfaceflinger-vkms
    fi
    check_selected_service "$isolated" "$variant"
    if [[ $joint_display == true ]]; then verify_joint_display; fi
}

joint_snapshot() {
    local root=/sys/fs/cgroup/system.slice/docker-$container.scope file
    for file in memory.events memory.peak pids.events pids.peak; do
        if [[ -r $root/$file ]]; then cat "$root/$file" > "$log.$file"; fi
    done
    # A stopped container can still have host counters but cannot run logcat.
    [[ ${1:-true} == true ]] || return 0
    if [[ $joint_health == true ]]; then
        local identity original
        for identity in health-identity member installd.identity hal-identity; do
            [[ -s $log.$identity ]] || continue
            original=$(awk '$1=="Pid:" || $1=="pid" {print $2}' "$log.$identity")
            if [[ $original =~ ^[1-9][0-9]+$ ]]; then
                inside logcat -d -b main -b system -b crash -v threadtime --pid="$original" '*:V' > "$log.$identity-final"
            fi
        done
    fi
    inside logcat -d -b main -b system -b crash -v threadtime -s SystemServerTiming:V SystemServer:V \
        CM17Apex:V BatteryService:V HealthServiceWrapperAidl:V \
        AndroidRuntime:E DisplayManagerService:V PackageManager:V SurfaceFlinger:W libc:F > "$log.joint"
}

sample_preopt() {
    local prop
    for prop in ro.cp_system_other_odex ro.postinstall.fstab.prefix sys.cppreopt init.svc.cppreopts; do
        printf '%s=' "$prop"
        inside getprop "$prop"
    done
    inside sh -ec '
        for p in /system/etc/init/cppreopts.rc /system/etc/fstab.postinstall /dev/block/by-name/system /postinstall/system-other-odex-marker; do
            if test -e "$p"; then echo "present $p"; else echo "absent $p"; fi
        done'
}

sample_display() {
    # Solely the empty, disposable fixture. No client apps, host screens or shared data.
    local display code=0
    display=$(awk '/^Display [0-9]+ / {print $2}' "$log.displays")
    [[ $display =~ ^[0-9]+$ ]]
    cmp "/proc/$init/root/system/bin/screencap" "$product/system/bin/screencap"
    timeout 8 docker exec --user 1000:1003 "$container" /system/bin/screencap -d "$display" \
        > "$log.capture" 2> "$log.capture-errors" || code=$?
    echo "$code" > "$log.capture-status"
    echo "Separate screencap probe returned $code, $(wc -c < "$log.capture") bytes"
}

verify_joint_display() {
    local init child target name
    init=$(docker inspect -f '{{.State.Pid}}' "$container")
    child=$(cat "$log.zygote.first.fork")
    target=$(awk '$1=="Pid:" {print $2}' "$log.target-identity")
    [[ $child =~ ^[1-9][0-9]*$ && $target =~ ^[1-9][0-9]*$ && $child != "$target" ]]
    cmp "$log.zygote.first.fork" "$log.zygote.last.fork"
    sample_preopt > "$log.preopt-first"
    sample_display
    verify_allocator_pid
    verify_composer_pid
    composer_client query
    verify_surfaceflinger "$target" "$log.displays-last"
    cmp "$log.displays" "$log.displays-last"
    for name in SurfaceFlinger SurfaceFlingerAIDL; do
        [[ $(grep -Fxc "caller add $name uid=1000 pid=$target allowed=1" "$log.binder") == 1 ]]
    done
    grep -Fxq "caller find SurfaceFlingerAIDL uid=1000 pid=$child allowed=1" "$log.binder"
    grep -Fxq "caller add display uid=1000 pid=$child allowed=1" "$log.binder"
    [[ $(inside dumpsys --pid display) == "$child" && $(inside pidof system_server) == "$child" ]]
    inside logcat -d -b main -b system -b crash -v threadtime --pid="$child" '*:V' > "$log.display-child"
    python3 -B "$here/diagnostic/joint_display.py" "$child" "$log.display-child"
    if [[ $joint_health == true ]]; then verify_battery "$child"; fi
    if [[ $user_zero == true ]]; then
        python3 -B "$here/diagnostic/joint_display.py" --user0 "$child" "$log.display-child"
        echo "Original SystemServer PID $child completed InstallSystemProviders"
    fi
    if [[ $power_hal == true ]]; then verify_hint_service "$child"; fi
    if [[ $supervision == true ]]; then verify_supervision "$child"; fi
    if [[ $input_service == true ]]; then
        python3 -B "$here/diagnostic/joint_display.py" --input "$child" "$log.display-child"
        [[ $(grep -Fxc 'add input uid=1000 allowed=1' "$log.binder") == 1 ]]
        check_registered "$container" "$log.binder" 1000 input
        [[ $(inside dumpsys --pid input) == "$child" ]]
        echo "Original SystemServer PID $child still owns input"
        if [[ $protolog == true ]]; then
            python3 -B "$here/diagnostic/joint_display.py" --protolog "$child" "$log.display-child"
            check_registered "$container" "$log.binder" 1000 window
            [[ $(inside dumpsys --pid window) == "$child" ]]
            echo "Original SystemServer PID $child registered ProtoLog and owns window"
            if [[ $platform_flags == true ]]; then
                for name in maps/system.package.map maps/system.flag.map boot/system.val; do
                    grep -Fq " /metadata/aconfig/$name" "$log.aconfig-maps"
                done
                python3 -B "$here/diagnostic/joint_display.py" --aconfig "$child" "$log.display-child"
                check_registered "$container" "$log.binder" 1000 advanced_protection
                [[ $(inside dumpsys --pid advanced_protection) == "$child" ]]
                echo "Original SystemServer PID $child owns advanced_protection"
                if [[ $artd == true ]]; then
                    verify_artd "$child"
                    python3 -B "$here/diagnostic/artd.py" --progress "$child" "$log.display-child"
                    if [[ $joint_netd == true ]]; then grep -Fxq 0 "$log.net-art-status"; fi
                fi
            fi
        fi
    fi
    sample_preopt > "$log.preopt-last"
    if [[ $no_system_other == true ]]; then
        require_empty sys.cppreopt
        grep -Fxq "all uid=1000 pid=$child count=40" <(sed 's/^.*CM17Apex: //' "$log.reader-audit")
    fi
    joint_snapshot
    grep -Fxq 'oom_kill 0' "$log.memory.events"
    grep -Fxq 'max 0' "$log.pids.events"
    for name in sys.boot_completed apexd.status bpf.progs_loaded init.svc.netd; do require_empty "$name"; done
    echo "SystemServer PID $child passed WaitForDisplay with SurfaceFlinger PID $target. No frame output tested."
}

check_selected_service() {
    local isolated=$1 variant=$2
    local exe uid caps pid init end actual file prop bound rc="/system/etc/init/$isolated.rc"
    case "$isolated" in
        lmkd) exe=$isolated; uid=1069; caps=0000000000000022 ;;
        surfaceflinger) exe=$isolated; uid=1000; caps=0000000000000000 ;;
        zygote) exe=app_process64; uid=0; caps= ;;
        zygote_secondary) exe=app_process32; uid=0; caps= ;;
        *) return 2 ;;
    esac
    [[ $(docker inspect --format '{{.HostConfig.ReadonlyRootfs}} {{.HostConfig.Privileged}} {{.HostConfig.NetworkMode}}' \
        "$container") == 'true false none' ]]
    bound=$(inside awk '/^CapBnd:/ {print $2}' /proc/1/status)
    if [[ $joint_display == true ]]; then
        check_joint_bound "$bound"
    else
        check_service_bound "$variant" "$bound"
    fi
    for file in "/system/bin/$exe" "$rc"; do
        actual=$product$file
        if [[ $file == "$rc" ]]; then actual=$work/init/$isolated.rc; fi
        [[ $(inside sha256sum "$file" | cut -d' ' -f1) == "$(sha256sum "$actual" | cut -d' ' -f1)" ]]
        sha256sum "$actual" >> "$log.inputs"
    done
    for prop in sys.boot_completed bpf.progs_loaded init.svc.netd; do require_empty "$prop"; done
    if [[ $variant == surfaceflinger-* ]]; then
        init=$(docker inspect --format '{{.State.Pid}}' "$container")
        check_renderer
        if [[ $variant =~ ^surfaceflinger-(hwc|ranchu|vkms)$ ]]; then
            if [[ $variant == surfaceflinger-vkms ]]; then check_allocator; fi
            check_composer
        fi
        if [[ ! $variant =~ ^surfaceflinger-(pastel|ranchu|vkms)$ ]]; then return 0; fi
    elif [[ $variant != "$isolated" ]]; then
        configure_service_control "$variant"
    fi
    if [[ $isolated == lmkd ]]; then
        inside sh -ec '
            for f in /proc/pressure/memory /sys/fs/cgroup/memory.pressure; do
                if test -e "$f"; then ls -ln "$f"; else echo "missing $f"; fi
            done
            getprop ro.lmk.psi_window_size_ms
        ' > "$log.pressure"
        inside awk '$5 == "/proc" || $5 == "/proc/pressure" || $5 == "/sys/fs/cgroup" {print $5, $6}' \
            /proc/self/mountinfo >> "$log.pressure"
    fi
    if [[ $isolated == zygote* ]]; then
        inside setprop cm17.test.art start
        end=$((SECONDS + 6))
        until inside test -d /dev/cm17-classpath-ready; do
            (( SECONDS < end )) || return 1
            sleep 0.1
        done
        grep -Eq "Service 'derive_classpath'.*exited with status 0 " "$log"
        grep -Eq "Service 'art_boot'.*exited with status 0 " "$log"
        inside grep -q '^export BOOTCLASSPATH /' /data/system/environ/classpath
        inside grep -q '^export SYSTEMSERVERCLASSPATH /' /data/system/environ/classpath
    fi
    init=$(docker inspect --format '{{.State.Pid}}' "$container")
    if [[ $variant == zygote-pair ]]; then
        source "$here/diagnostic/zygote_pair.sh"
        check_zygote_pair
        return
    fi
    start_observed_service "$log.target-identity"
    if [[ $variant =~ ^surfaceflinger-(pastel|ranchu|vkms)$ ]]; then
        observe_composer "$pid"
        if [[ $variant == surfaceflinger-ranchu || $variant == surfaceflinger-vkms ]]; then
            if [[ $variant == surfaceflinger-vkms ]]; then verify_allocator_pid; fi
            verify_composer_pid
            grep -Fxq "caller find $hwc_name uid=1000 pid=$pid allowed=1" "$log.binder"
            echo "No-output backend only. Frame presentation is unverified."
        fi
        return
    fi
    end=$((SECONDS + 8))
    while (( SECONDS < end )); do
        if grep -Eq "Service '$isolated' \(pid $pid\) (received|exited)" "$log"; then break; fi
        sleep 0.25
    done
    service_snapshot "$pid"
    for prop in sys.boot_completed bpf.progs_loaded init.svc.netd; do require_empty "$prop"; done
    if grep -Eq "Service '$isolated' \(pid $pid\) (received|exited)" "$log"; then
        echo "$isolated exited after exec" >&2
        return 1
    fi
    [[ $(cat "$log.target-state") == running && $(grep -c "started service '$isolated' has pid " "$log") == 1 ]]
    [[ /proc/$init/root/proc/$pid/exe -ef /proc/$init/root/system/bin/$exe ]]
    if [[ $isolated == surfaceflinger ]]; then
        check_registered "$container" "$log.binder" 1000 SurfaceFlinger
        inside dumpsys SurfaceFlinger --display-id > "$log.displays"
        grep -Eq '^Display [0-9]+' "$log.displays"
    elif [[ $variant == lmkd-delay ]]; then
        check_lmkd_queries "$pid"
    else
        echo "Process alive, functional readiness unverified" >&2
        return 1
    fi
}

# Sets the caller's pid from the first exec, never a replacement started by init.
start_observed_service() {
    local identity=$1 watcher end field
    python3 -B "$here/diagnostic/observe_service.py" "$init" "$exe" > "$identity" &
    watcher=$!
    end=$((SECONDS + 5))
    until grep -Fxq ready "$identity"; do
        (( SECONDS < end )) || return 1
        sleep 0.02
    done
    inside setprop ctl.start "$isolated"
    if ! wait "$watcher"; then
        inside getprop "init.svc.$isolated" > "$log.target-state"
        return 1
    fi
    pid=$(awk '$1 == "Pid:" {print $2}' "$identity")
    [[ $pid =~ ^[1-9][0-9]+$ ]]
    grep -Eq "started service '$isolated' has pid $pid$" "$log"
    grep -Eq "^Uid:([[:space:]]+$uid){4}$" "$identity"
    grep -Fxq 'NoNewPrivs: 1' "$identity"
    if [[ -n $caps ]]; then
        for field in CapBnd CapEff CapPrm CapInh CapAmb; do grep -Fxq "$field: $caps" "$identity"; done
    else
        grep -Fxq 'Nice: 0' "$identity"
        grep -Fxq "CapBnd: $bound" "$identity"
    fi
    echo "Observed $exe exec PID $pid UID $uid"
}
