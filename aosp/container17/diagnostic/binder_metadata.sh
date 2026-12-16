# Only for the offline fixture. Use the service's private search path, never replace /system's library.
prepare_metadata() {
    local rc=${1:-$work/init/keystore2.rc}
    local library=$debug/metadata/libbinder.so
    [[ -f $library && ! -L $library && -s $library ]]
    [[ $(grep -c '^service ' "$rc") == 1 ]]
    grep -Fq 'service keystore2 /system/bin/keystore2 /data/misc/keystore' "$rc"
    if grep -Eq '^ *setenv ' "$rc"; then return 1; fi
    options+=(--mount "type=bind,src=$library,dst=/system/lib64/cm17/libbinder.so,readonly")
    echo '    setenv LD_LIBRARY_PATH /system/lib64/cm17' >> "$rc"
    if [[ $metadata != inactive ]]; then echo '    setenv CM17_BINDER_METADATA 1' >> "$rc"; fi
}

check_metadata_libraries() {
    local service pid nspid path library source
    local -a services=(keystore2 servicemanager)
    if [[ $with_vold == true ]]; then services+=(vold); fi
    inside pidof keystore2 > "$log.keystore-pid"
    inside cat /proc/self/mountinfo | awk '
        $5 == "/system/lib64/cm17/libbinder.so" && $6 ~ /^ro(,|$)/ { ++n }
        END { exit n != 1 }'
    # A Binder thread may have renamed the process leader. Match namespace PID and executable.
    docker top "$container" -eo pid | awk 'NR>1 {print $1}' | while read -r pid; do
        [[ $pid =~ ^[1-9][0-9]*$ ]]
        awk -v host="$pid" '/^NSpid:/ {print host, $NF}' "/proc/$pid/status"
    done > "$log.processes"
    for service in "${services[@]}"; do
        nspid=$(inside pidof "$service")
        [[ $nspid =~ ^[1-9][0-9]*$ && $nspid != 1 ]]
        pid=$(awk -v id="$nspid" '$2 == id {print $1}' "$log.processes")
        [[ $pid =~ ^[1-9][0-9]*$ && $pid != 1 ]]
        [[ /proc/$pid/exe -ef /proc/$pid/root/system/bin/$service ]]
        for library in libbinder.so libselinux.so; do
            path=/system/lib64/$library
            source=$product$path
            if [[ $service == keystore2 && $library == libbinder.so ]]; then
                path=/system/lib64/cm17/$library
                source=$debug/metadata/$library
            fi
            python3 -B "$here/diagnostic/metadata_evidence.py" maps "$pid" "$path" "$source" \
                >> "$log.libraries"
        done
    done
}

check_metadata_audit() {
    inside logcat -d -b main -v threadtime -s CM17Binder:I CM17Scope:I > "$log.metadata"
    if [[ $metadata != active ]]; then
        if grep -Eq 'CM17(Binder|Scope)' "$log.metadata"; then return 1; fi
        return 0
    fi
    awk -v pid="$(cat "$log.keystore-pid")" '
        /CM17Scope *: unrelated object kept SID flag$/ && $3 == pid { ++n }
        END { exit n != 1 }' "$log.metadata"
    if [[ $with_vold == true ]]; then
        python3 -B "$here/diagnostic/metadata_evidence.py" audit "$log" "$1"
    else
        grep -Fq 'CM17Binder' "$log.metadata"
    fi
}
