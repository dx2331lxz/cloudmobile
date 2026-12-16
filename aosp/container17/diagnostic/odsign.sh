# Sourced only by the disposable keystore fixture. Never run on persistent /data.
odsign_window() {
    inside logcat -d -b main -b system -v threadtime -s CM17Binder:I odsign:I
}

check_stock_odsign_rc() {
    local end=$((SECONDS + 3))
    grep -Fxq '    capabilities SYS_NICE' "$work/init/odsign.rc"
    cmp "$product/system/etc/init/odsign.rc" "$work/init/odsign.rc"
    inside setprop ctl.start odsign
    while (( SECONDS < end )); do
        if grep -Eq "Service 'odsign' .*exited with status 6$" "$log"; then break; fi
        sleep 0.1
    done
    inside setprop ctl.stop odsign
    odsign_window > "$log.odsign-after"
    [[ $(grep -c "started service 'odsign' has pid " "$log") == 1 ]]
    grep -Fq 'cap_set_proc(8388608) failed: Operation not permitted' "$log"
    grep -Fq 'cannot set capabilities for odsign' "$log"
    # r2 init's pre-exec SIGABRT handler calls _exit(6) in the forked child.
    grep -Eq "Service 'odsign' .*exited with status 6$" "$log"
    require_empty odsign.key.done
    require_empty odsign.verification.done
    require_empty odsign.verification.success
    cmp "$log.odsign-before" "$log.odsign-after"
    echo "Reproduced init SYS_NICE failure before stock odsign could run"
}

check_odsign_stop() {
    local pid=$1
    [[ $pid =~ ^[1-9][0-9]+$ ]] || return 1
    # r2 odsign_main requests ctl.stop itself after reporting its result.
    # Only the standalone docker exec invocation can return -1 normally.
    awk -v src="Processed ctl.stop for 'odsign' from pid: $pid (/system/bin/odsign)" \
        -v end="Service 'odsign' (pid $pid) received SIGKILL" '
        index($0, src) { stop=NR; ++requests }
        index($0, end) { kill=NR; ++signals }
        END { exit !(requests == 1 && signals == 1 && stop < kill) }'
}

check_empty_odsign_rc() {
    local watcher end=$((SECONDS + 10)) init
    init=$(docker inspect --format '{{.State.Pid}}' "$container")
    inside sh -ec 'test ! -e /dev/cm17-key-finished && test ! -e /dev/cm17-verification-finished'
    python3 -B "$here/diagnostic/observe_service.py" "$init" odsign > "$log.odsign-identity" &
    watcher=$!
    until grep -Fxq ready "$log.odsign-identity"; do
        (( SECONDS < end )) || return 1
        sleep 0.02
    done
    inside setprop cm17.test.odsign start
    wait "$watcher"
    pid=$(awk '$1 == "Pid:" {print $2}' "$log.odsign-identity")
    [[ $pid =~ ^[1-9][0-9]*$ ]]
    until inside sh -ec 'test -d /dev/cm17-key-finished && test -d /dev/cm17-verification-finished &&
            test "$(getprop init.svc.odsign)" = stopped'; do
        (( SECONDS < end )) || return 1
        sleep 0.15
    done
    [[ $(grep -c "started service 'odsign' has pid " "$log") == 1 ]]
    grep -Fq "started service 'odsign' has pid $pid" "$log"
    if grep -Fq 'cannot set capabilities for odsign' "$log"; then return 1; fi
    for prop in CapBnd CapEff CapPrm CapInh CapAmb; do
        grep -Fxq "$prop: 0000000000000000" "$log.odsign-identity"
    done
    check_odsign_stop "$pid" < "$log"
    echo "Verified odsign PID $pid, empty capabilities and both real init waits"
}

check_odsign() {
    local group=$1 expected pid cap code=0 prop
    [[ $group == control || $group == denied || $group == stock-rc || $group == empty-rc ]]
    [[ $(docker inspect --format '{{.HostConfig.ReadonlyRootfs}} {{.HostConfig.Privileged}} {{.HostConfig.NetworkMode}}' \
        "$container") == 'true false none' ]]
    inside cat /proc/self/mountinfo | awk '
        $5 == "/apex" && $6 ~ /^ro(,|$)/ { ++apex }
        $5 == "/data" && $0 ~ / - tmpfs / { ++data }
        $5 ~ /^\/data\// { nested=1 }
        END { exit !(apex == 1 && data == 1 && !nested) }'
    expected=$(sha256sum "$product/system/bin/odsign" | cut -d' ' -f1)
    [[ $(inside sha256sum /system/bin/odsign | cut -d' ' -f1) == "$expected" ]]
    echo "bin/odsign $expected" >> "$log.inputs"
    [[ $(inside getprop ro.apex.updatable) == true ]]
    for prop in odsign.key.done odsign.verification.done odsign.verification.success; do
        require_empty "$prop"
    done
    inside sh -ec '
        test ! -e /data/misc/odsign && test ! -e /data/misc/apexdata || exit 1
        mkdir -m 0710 /data/misc/odsign
        mkdir -m 0770 /data/misc/odsign/metrics
        chown 0:1000 /data/misc/odsign /data/misc/odsign/metrics
    '
    odsign_window > "$log.odsign-before"
    if [[ $group == stock-rc ]]; then
        check_stock_odsign_rc
        return
    elif [[ $group == empty-rc ]]; then
        check_empty_odsign_rc
        code=ctl.stop-SIGKILL
        group=denied
    else
        # exec preserves the shell PID. No additional capabilities or RC changes.
        timeout 15 docker exec --user 0:1000 "$container" /system/bin/sh -ec '
            grep -E "^(Pid|Uid|Gid|CapEff|CapBnd|NoNewPrivs):" /proc/$$/status
            exec /system/bin/odsign
        ' > "$log.odsign-identity" 2> "$log.odsign-stderr" || code=$?
        [[ $code == 255 ]]
    fi
    odsign_window > "$log.odsign-after"
    echo "exit=$code" > "$log.odsign-result"
    for prop in odsign.key.done odsign.verification.done odsign.verification.success; do
        printf '%s=' "$prop" >> "$log.odsign-result"
        inside getprop "$prop" >> "$log.odsign-result"
    done
    cat "$log.odsign-result"
    grep -Fxq 'odsign.key.done=1' "$log.odsign-result"
    grep -Fxq 'odsign.verification.done=1' "$log.odsign-result"
    grep -Fxq 'odsign.verification.success=0' "$log.odsign-result"
    pid=$(awk '$1 == "Pid:" {print $2}' "$log.odsign-identity")
    grep -Eq '^Uid:([[:space:]]+0){4}$' "$log.odsign-identity"
    grep -Eq '^Gid:([[:space:]]+1000){4}$' "$log.odsign-identity"
    grep -Eq '^NoNewPrivs:[[:space:]]+1$' "$log.odsign-identity"
    for prop in CapEff CapBnd; do
        cap=$(awk -v field="$prop:" '$1 == field {print $2}' "$log.odsign-identity")
        [[ $cap =~ ^[0-9a-f]{16}$ ]] && (( !(16#$cap & (1 << 23)) )) || return 1
    done
    [[ $(inside pidof keystore2) == "$(cat "$log.keystore-pid")" ]]
    require_empty sys.boot_completed
    require_empty apexd.status
    python3 -B "$here/diagnostic/metadata_evidence.py" odsign "$log" "$pid" "$group"
    echo "Verified stock odsign $group rejection, verification failed"
}
