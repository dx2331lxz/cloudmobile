# Isolated init actions and sleep processes only. Never execute BPF loaders or app_process.
check_schedule() {
    local mode end=$((SECONDS + 8)) pid name prop
    [[ $(inside getprop ro.zygote) == zygote64_32 ]]
    [[ $(docker inspect --format '{{.HostConfig.NetworkMode}} {{.HostConfig.Privileged}} {{.HostConfig.ReadonlyRootfs}}' \
        "$container") == "none false true" ]]
    inside cat /proc/1/limits > "$log.limits"
    awk '/^Max locked memory/ {locked=($4==8388608 && $5==8388608)}
         /^Max nice priority/ {nice=($4==0 && $5==0)} END {exit !(locked && nice)}' "$log.limits"
    inside cat /proc/1/status | awk '/^CapBnd:/ {print $2}' > "$log.cap-bound"
    inside sh -ec 'test ! -e /dev/cm17-original-zygote-start && test ! -e /dev/cm17-offline-zygote-start'
    for mode in original offline; do
        inside setprop cm17.test.schedule "$mode"
        until inside test -d "/dev/cm17-$mode-zygote-start"; do
            (( SECONDS < end )) || return 1
            sleep 0.1
        done
        inside test -d "/dev/cm17-$mode-post-fs-data"
    done
    inside sh -ec 'test -d /dev/cm17-original-load-bpf-programs && test ! -e /dev/cm17-offline-load-bpf-programs'
    grep -Fq 'cannot set attribute for cm17-original: setpriority failed' "$log"
    for name in primary secondary; do
        [[ $(inside getprop "init.svc.cm17-$name") == running ]]
        pid=$(awk -v svc="'cm17-$name'" '/started service/ && index($0,svc) {print $NF}' "$log")
        [[ $pid =~ ^[1-9][0-9]+$ ]]
        inside cat "/proc/$pid/stat" | awk -v pid="$pid" '
            $1==pid && $2=="(sleep)" && $4==1 && $19==0 { ++ok } END {exit ok!=1}'
        inside cat "/proc/$pid/status" | awk '/^CapBnd:/ {print $2}' | cmp - "$log.cap-bound"
        echo "Verified $name scheduler probe PID $pid nice=0"
    done
    for prop in bpf.progs_loaded init.svc.netd init.svc.netd1shot init.svc.bpfloader sys.boot_completed; do
        require_empty "$prop"
    done
    inside sh -ec 'test -z "$(pidof zygote zygote64 system_server netd netbpfload)"'
    (cd "$work/schedule"; sha256sum init.rc init.zygote64.rc init.zygote64_32.rc) > "$log.schedule"
    echo "Verified trigger control, no offline BPF event, scheduling and original limits"
}
