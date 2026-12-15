# Sourced by the isolated service runner. Never mount a business-method client here.
check_vold_evidence() {
    [[ $1 =~ ^[1-9][0-9]*$ && $1 != 1 ]] || return 1
    awk -v pid="$1" '
        /Unable to connect to keystore2 maintenance|[EW] vold *: .*earlyBootEnded/ { error=1 }
        /CM17 maintenance/ { ++requests }
        /CM17 maintenance uid=0 early=true allowed=true pid=/ && $NF == "pid=" pid { caller=NR }
        /kmr_ta: early boot ended/ { hal=NR; ++calls }
        /Call to earlyBootEnded succeeded for security level TRUSTED_ENVIRONMENT/ { ack=NR; ++acks }
        END { exit !(!error && requests == 1 && calls == 1 && acks == 1 && 0 < caller && caller < hal && hal < ack) }
    '
}

check_vold_call() {
    local mode=$1 container=$2 log=$3 maintenance=$4 product=$5
    local pid uid name patch before file expected observed profile=stock
    if [[ $mode == offline ]]; then profile=offline; fi
    if [[ ${6:-none} == active ]]; then profile=metadata; fi
    patch=$(inside getprop ro.build.version.security_patch)
    [[ $patch =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ && $(inside getprop ro.vendor.build.security_patch) == "$patch" ]]
    require_empty apexd.status
    inside sh -c 'test ! -e /system/bin/cm17-maintenance-test && test -z "$(find /dev -type b)"'
    inside cat /proc/self/mountinfo | awk '$5 == "/sys" && $6 ~ /^ro(,|$)/ { ok=1 } END { exit !ok }'
    for file in bin/vdc bin/vold etc/init/vold.rc; do
        expected=$(sha256sum "$product/system/$file" | cut -d' ' -f1)
        observed=$(inside sha256sum "/system/$file" | cut -d' ' -f1)
        [[ $expected == "$observed" ]]
        echo "$file $observed" >> "$log.inputs"
    done
    check_registered "$container" "$log.binder" 0 vold android.system.vold.IVold/default
    pid=$(inside pidof vold)
    [[ $pid =~ ^[1-9][0-9]*$ && $pid != 1 ]]
    inside ps -A -n -o UID,PID,NAME | grep -Eq "^ *0 +$pid +vold$"
    echo "$pid" > "$log.vold-pid"
    inside service list > "$log.services"
    if [[ $profile == metadata ]]; then check_keystore_descriptors "$log.services"; fi
    for uid in 0 1000 1017 2000; do
        timeout 10 docker exec --user "$uid:$uid" "$container" /system/bin/cm17-keystore-probe "$profile" \
            > "$log.ipc.$uid"
        [[ $(wc -l < "$log.ipc.$uid") == 6 ]]
    done
    for name in "${keystore_names[@]}"; do
        grep -Fxq "find $name uid=2000 allowed=0" "$log.binder"
    done
    keystore_log "$container" "$log.before"
    if grep -Eq 'CM17 maintenance|kmr_ta: early boot ended|Call to earlyBootEnded' "$log.before"; then return 1; fi
    before=$(wc -l < "$log.binder")
    # This is the command and identity from r2 init.rc. Its exit code alone is insufficient.
    timeout 25 docker exec --user 1000:1000 "$container" /system/bin/vdc keymaster earlyBootEnded \
        > "$log.vdc" 2>&1
    echo "vdc exit=0 vold_pid=$pid"
    tail -n "+$((before + 1))" "$log.binder" > "$log.route"
    awk '
        /^find vold uid=1000 allowed=1$/ { client=1 }
        /^find android.security.maintenance uid=0 allowed=1$/ && client { server=1 }
        END { exit !server }
    ' "$log.route"
    keystore_log "$container" "$log.calls"
    if [[ $mode != offline ]]; then
        grep -Fq 'Unable to connect to keystore2 maintenance service for earlyBootEnded' "$log.calls"
        if grep -Eq 'CM17 maintenance|kmr_ta: early boot ended|Call to earlyBootEnded succeeded' "$log.calls"; then
            return 1
        fi
        require_empty keystore.module_hash.sent
        echo 'Reproduced maintenance IPC failure despite vdc exit=0'
        return
    fi
    [[ $(inside getprop keystore.module_hash.sent) == true ]]
    check_vold_evidence "$pid" < "$log.calls"
    check_submission "$log" "$maintenance" "$patch"
    echo "Verified vdc -> vold (PID $pid) -> maintenance -> software KeyMint"
}
