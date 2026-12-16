#!/system/bin/sh
# Docker liveness after the first confirmed desktop. Opening an app or sleeping is OK.
set -eu
export PATH=/system/bin
test -f /dev/cm17/ready
for pair in sys.boot_completed=1 init.svc.bootanim=stopped service.bootanim.exit=1; do
    value=$(getprop "${pair%=*}")
    test "$value" = "${pair#*=}"
done
adbd=$(getprop init.svc.adbd)
case "$adbd" in ''|stopped) ;; *) exit 1 ;; esac
if pidof adbd; then exit 1; else test "$?" -eq 1; fi
events=$(cat /sys/fs/cgroup/pids.events)
test "$events" = 'max 0'
grep -qx 'oom 0' /sys/fs/cgroup/memory.events
grep -qx 'oom_kill 0' /sys/fs/cgroup/memory.events
for name in zygote zygote64 system_server com.android.systemui com.android.launcher3; do
    pid=$(pidof "$name")
    case "$pid" in ''|0*|*[!0-9]*) exit 1 ;; esac
    start=$(awk '{sub(/^.*\) /, ""); print $20}' "/proc/$pid/stat")
    test -n "$start"
    recorded=$(cat "/dev/cm17/$name")
    test "$recorded" = "$pid:$start"
done
