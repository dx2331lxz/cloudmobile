#!/system/bin/sh
# One boot of the offline userdebug image, launched by Android init.
set -eu
export PATH=/system/bin
umask 077
test -p /dev/kmsg
exec >>/dev/kmsg 2>&1
state=/dev/cm17
mkdir "$state"
phase=preflight
trap 'echo "cm17-desktop exit=$? phase=$phase line=$LINENO"' EXIT

expect() {
    local wanted=$1 actual
    shift
    actual=$("$@") || return 1
    test "$actual" = "$wanted"
}
wait_for() {
    local end=$((SECONDS + $1))
    shift
    until "$@"; do
        if [ "$SECONDS" -ge "$end" ]; then
            echo "cm17-desktop timeout $*"
            exit 1
        fi
        sleep .4
    done
}
prop() {
    local value
    value=$(getprop "$1") || return 1
    test "$value" = "$2"
}
registered() {
    local value
    value=$(service check "$1") || return 1
    test "$value" = "Service $1: found"
}
owner() {
    local value
    value=$(dumpsys --pid "$1" 2>/dev/null) || return 1
    test "$value" = "$server"
}
logged() {
    local lines
    lines=$(logcat -d -b system -b main --pid="$1" '*:V') || return 1
    printf '%s\n' "$lines" | grep -Fq "$2"
}
start_service() {
    phase=$1
    echo "cm17-desktop start $1"
    setprop ctl.start "$1"
    wait_for 20 prop "init.svc.$1" running
    shift
    for iface in "$@"; do wait_for 25 registered "$iface"; done
}
# App names can appear before binding. Anchor the first pidof observation to
# the original SystemServer's unique start and bind, within the same deadline.
bound_pid() {
    local lines
    lines=$(logcat -b events -d -v threadtime --pid="$server" -s am_proc_start:I am_proc_bound:I '*:S') || return 2
    printf '%s\n' "$lines" | awk -v server="$server" -v app="$1" '
        $3 == server && $5 == "I" {
            split($7, fields, ",")
            if ($6 == "am_proc_start:" && fields[4] == app) {
                if (pid || fields[1] != "[0" || fields[2] !~ /^[1-9][0-9]*$/) bad=1
                pid=fields[2]
            }
            if ($6 == "am_proc_bound:" && fields[3] == app "]") {
                if (!pid || bound || $7 != "[0," pid "," app "]") bad=1
                bound=1
            }
        }
        END {
            if (bad) exit 2
            if (!bound) exit 1
            print pid
        }'
}
remember() {
    local pid ticks again check expected= end=$((SECONDS + $2))
    case "$1" in
        com.android.systemui|com.android.launcher3)
            until expected=$(bound_pid "$1"); do
                test "$?" -eq 1 && test "$SECONDS" -lt "$end" || exit 1
                sleep .1
            done
            test -n "$expected" && test "$SECONDS" -lt "$end" || exit 1
            ;;
    esac
    # A failed lookup with no match is the only retryable outcome. Never rebase
    # the identity on a second successful lookup after a restart.
    until pid=$(pidof "$1"); do
        test "$?" -eq 1 && test -z "$pid" && test "$SECONDS" -lt "$end" || exit 1
        sleep .4
        # Only bound apps share the binding deadline. Check before retrying
        # and again on success, since pidof itself can cross the deadline.
        test -z "$expected" || test "$SECONDS" -lt "$end" || exit 1
    done
    test -z "$expected" || test "$SECONDS" -lt "$end" || exit 1
    case "$pid" in ''|0*|*[!0-9]*) exit 1 ;; esac
    test -z "$expected" || test "$pid" = "$expected" || exit 1
    ticks=$(awk '{sub(/^.*\) /,""); print $20}' "/proc/$pid/stat")
    case "$ticks" in ''|*[!0-9]*) exit 1 ;; esac
    again=$(pidof "$1")
    test "$again" = "$pid"
    check=$(awk '{sub(/^.*\) /,""); print $20}' "/proc/$pid/stat")
    test "$check" = "$ticks"
    echo "$pid:$ticks" >"$state/$1"
    echo "cm17-desktop identity $1 $pid:$ticks"
}
cache() {
    expect null cmd device_config get activity_manager "$1"
    cmd device_config put activity_manager "$1" "$2"
    expect "$2" cmd device_config get activity_manager "$1"
}

# A read-only, per-instance file becomes non-empty only after the host matches
# the private cgroup and pressure mount to the new container's identity.
wait_for 60 test -s /dev/cm17-host
read -r vmap scope </dev/cm17-host
case "$vmap" in y|n) ;; *) exit 1 ;; esac
expect "$scope" stat -c %d:%i /sys/fs/cgroup
reference=$(stat -c %d:%i /sys/fs/cgroup/system/memory.pressure)
test -n "$reference"
expect "$reference" stat -c %d:%i /proc/pressure/memory
expect 0 id -u
test -e /.dockerenv
prop ro.product.name cloudmobile_x86_64
prop ro.build.type userdebug
prop ro.init.mnt_ns.count 1
prop ro.zygote zygote64_32
prop sys.boot_completed ''
prop ro.crypto.type ''
prop ro.crypto.state ''
test ! -e /dev/kvm
test ! -e /dev/dri
test ! -e /sys/fs/bpf/netd_shared
expect tmpfs stat -f -c %T /data
expect 1000:1000:700 stat -c %u:%g:%a /data/misc/adb
expect '' ls -A /data/misc/adb
test ! -e /data/system/packages.list
if pids=$(pidof adbd zygote zygote64); then exit 1; else test "$?" -eq 1; fi
test -z "$pids"
setprop persist.sys.usb.config none
for buf in main system; do logcat -b "$buf" -G 4M; done

phase=storage
wait_for 20 prop init.svc.keystore2 running
ks=$(pidof keystore2)
wait_for 25 logged "$ks" 'Shared secret negotiation concluded successfully.'
start_service gatekeeperd
wait_for 15 grep -Fq 'caller add android.service.gatekeeper.IGateKeeperService uid=1000 ' /dev/cm17-binder-report
setprop ctl.start cm17-early
wait_for 25 prop keystore.module_hash.sent true
wait_for 25 prop init.svc.cm17-early stopped
prop keystore.boot_level 30
mkdir -m 0710 /data/misc/odsign
mkdir -m 0770 /data/misc/odsign/metrics
chown 0:1000 /data/misc/odsign /data/misc/odsign/metrics
phase=odsign
setprop cm17.test.odsign start
wait_for 40 test -d /dev/cm17-verification-finished
wait_for 10 prop init.svc.odsign stopped
prop keystore.boot_level 1000000000
verification=$(getprop odsign.verification.success)
echo "cm17-desktop odsign.verification.success=$verification"

phase=art
setprop ro.cm17.vmap_stack "$vmap"
mkdir -m 0551 /data/vendor_ce
setprop dalvik.vm.extra-opts '-XX:ParallelGCThreads=1 -Dkotlinx.coroutines.scheduler.core.pool.size=1'
setprop dalvik.vm.perfetto_hprof false
prop dalvik.vm.perfetto_hprof false
# Limit concurrent receiver starts on the blank, offline desktop. The r2
# scheduler reserves an extra urgent queue in addition to the normal limit.
setprop persist.sys.activity_manager_native_boot.bcast_max_running_process_queues 1
setprop persist.sys.activity_manager_native_boot.bcast_extra_running_urgent_process_queues 0
prop persist.sys.activity_manager_native_boot.bcast_max_running_process_queues 1
prop persist.sys.activity_manager_native_boot.bcast_extra_running_urgent_process_queues 0
# r2 frameworks/native/build/phone-xhdpi-1024-dalvik-heap.mk
setprop dalvik.vm.heapstartsize 8m
setprop dalvik.vm.heapgrowthlimit 96m
setprop dalvik.vm.heapsize 256m
setprop dalvik.vm.heaptargetutilization 0.75
setprop dalvik.vm.heapminfree 512k
setprop dalvik.vm.heapmaxfree 8m
# r2 ART adds 1.0 to this option when calculating foreground GC headroom.
setprop dalvik.vm.foreground-heap-growth-multiplier 0.1
prop dalvik.vm.foreground-heap-growth-multiplier 0.1
setprop ro.zygote.disable_gl_preload true
setprop cm17.test.art start
wait_for 30 test -d /dev/cm17-classpath-ready
grep -q '^export SYSTEMSERVERCLASSPATH /' /data/system/environ/classpath
grep -q '^export BOOTCLASSPATH /' /data/system/environ/classpath
for dir in /data/media /data/vendor_ce /data/system_ce/0 /data/misc_ce/0 /data/user/0 /data/data; do
    test -d "$dir"
    test ! -L "$dir"
done
data_id=$(stat -c %d:%i /data/data)
test -n "$data_id"
expect "$data_id" stat -c %d:%i /data/user/0
setprop ro.cm17.blank_ce 1
setprop sys.use_memfd true
setprop ro.cm17.offline_system_server 1
setprop ro.cm17.no_jit_profile 1
prop ro.cm17.no_jit_profile 1
setprop ro.lmk.psi_window_size_ms 2000
start_service lmkd
setprop ro.hardware.egl angle
setprop ro.hardware.vulkan pastel
setprop debug.angle.feature_overrides_disabled supportsSurfacelessQueryExtension:alwaysRunLinkSubJobsThreaded:enableParallelCompileAndLink
prop debug.angle.feature_overrides_disabled supportsSurfacelessQueryExtension:alwaysRunLinkSubJobsThreaded:enableParallelCompileAndLink
start_service cm17-audio android.hardware.audio.core.IConfig/default \
    android.hardware.audio.core.IModule/default android.hardware.audio.effect.IFactory/default
start_service vendor.graphics.allocator android.hardware.graphics.allocator.IAllocator/default
setprop ro.vendor.hwcomposer.mode noop
setprop ro.vendor.hwcomposer.display_finder_mode noop
start_service vendor.hwcomposer-3 android.hardware.graphics.composer3.IComposer/default
start_service surfaceflinger SurfaceFlinger SurfaceFlingerAIDL
wait_for 20 prop init.svc.bootanim running

mkdir -p /metadata/apex/sessions
expect '' ls -A /metadata/apex/sessions
start_service cm17-apex apexservice
start_service system_suspend android.system.suspend.ISystemSuspend/default
start_service installd installd
start_service vendor.health-default android.hardware.health.IHealth/default
start_service vendor.power-default android.hardware.power.IPower/default
mkdir /mnt/expand
start_service cm17-offline-dns
wait_for 15 grep -Fq 'caller add dnsresolver uid=0 ' /dev/cm17-binder-report
phase=mirrors
sh /system/etc/cm17/app_mirrors.sh
phase=boot_cache
/system/bin/cm17-boot-cache "$scope" &
cache_pid=$!
wait_for 10 test -f "$state/cache.running"
start_service zygote_secondary
remember zygote 45
secondary=$(cut -d: -f1 "$state/zygote")
wait_for 45 logged "$secondary" 'Accepting command socket connections'
start_service zygote
remember zygote64 45
primary=$(cut -d: -f1 "$state/zygote64")
remember system_server 60
server=$(cut -d: -f1 "$state/system_server")
# The page policy must survive both exec and the SystemServer fork.
for pid in "$secondary" "$primary" "$server"; do
    expect 0 awk '$1=="THP_enabled:" {print $2}' "/proc/$pid/status"
done
echo 'cm17-desktop Zygote and SystemServer THP disabled'
phase=system_server
wait_for 85 owner display
expect "$primary" awk '/^PPid:/{print $2}' /proc/"$server"/status
expect '1000 1000' awk '/^Uid:/{print $2,$3}' /proc/"$server"/status
expect "0::/system/uid_1000/pid_$server" cat /proc/"$server"/cgroup
ticks=$(cut -d: -f2 "$state/system_server")
expect "$server:$ticks" cat "$state/system_server"
setprop ro.cm17.boot_server "$server:$primary:$ticks"
wait_for 70 owner device_config
prop sys.boot_completed ''
cache max_cached_processes 1
cache no_kill_cached_processes_post_boot_completed_duration_millis 0
cache no_kill_cached_processes_until_boot_completed false
wait_for 120 owner advanced_protection
start_service audioserver media.audio_flinger media.audio_policy
phase=launcher
remember com.android.systemui 90
remember com.android.launcher3 90
for app in com.android.systemui com.android.launcher3; do
    app_pid=$(cut -d: -f1 "$state/$app")
    parent=$(awk '/^PPid:/{print $2}' "/proc/$app_pid/status")
    test "$parent" = "$primary" || test "$parent" = "$secondary"
done
package_listed() {
    local packages
    packages=$(cmd package list packages --user 0 "$1" "$2") || return 1
    printf '%s\n' "$packages" | grep -Fxq "package:$2"
}
# A blank one-shot instance has no upgraded data to migrate. Disable the
# packages that own the PRE_BOOT_COMPLETED receivers before the pre-boot query,
# plus the photo picker, so that the empty migration pass cannot pull in its
# extra processes. Re-enable them after BOOT_COMPLETED has been posted.
for package in \
    com.android.documentsui \
    com.android.managedprovisioning \
    com.android.providers.calendar \
    com.android.providers.contacts \
    com.android.providers.media.module \
    com.android.settings \
    com.android.inputmethod.latin \
    com.android.photopicker \
    com.android.cellbroadcastreceiver \
    com.android.nfc \
    android.ext.services \
    com.android.keychain
do
    cmd package disable-user --user 0 "$package"
    package_listed -d "$package"
    echo "cm17-desktop disabled package $package"
done
prop sys.boot_completed ''
echo "cm17-desktop packages disabled before boot completion"
wait_for 90 prop sys.boot_completed 1
# Package changes can start providers asynchronously. Require two samples
# one second apart, including after the last package before waking the screen.
restore_ready() {
    local current limit events
    read -r current </sys/fs/cgroup/pids.current || exit 1
    read -r limit </sys/fs/cgroup/pids.max || exit 1
    read -r events </sys/fs/cgroup/pids.events || exit 1
    case "$current" in ''|0*|*[!0-9]*) exit 1 ;; esac
    case "$limit" in ''|0*|*[!0-9]*) exit 1 ;; esac
    test "$events" = 'max 0' || exit 1
    test "$((limit - current))" -ge "$1"
}
wait_restore() {
    local stable=no sample_end=$((SECONDS + 30))
    while [ "$SECONDS" -lt "$sample_end" ]; do
        if [ "$phase" = late_restore ]; then
            check_deadline
        elif [ "$SECONDS" -ge "$restore_end" ]; then
            break
        fi
        if restore_ready "$1"; then
            if [ "$stable" = yes ]; then return 0; fi
            stable=yes
        else
            stable=no
        fi
        sleep 1
    done
    echo "cm17-desktop timeout restore $2"
    exit 1
}
phase=restore
sleep 15
# I11u needed 13 s and 11 s for two separate bursts, leaving no time
# for the final check. Bound both each wait and the entire restore phase.
restore_end=$((SECONDS + 60))
for package in \
    com.android.documentsui \
    com.android.managedprovisioning \
    com.android.providers.calendar \
    com.android.settings \
    com.android.providers.contacts
do
    # I11r/s both sampled 18 extra acore threads at the second peak.
    reserve=32
    if [ "$package" = com.android.providers.contacts ]; then reserve=50; fi
    wait_restore "$reserve" "$package"
    package_listed -d "$package"
    test "$SECONDS" -lt "$restore_end"
    restore_ready "$reserve"
    cmd package enable --user 0 "$package"
    package_listed -e "$package"
    echo "cm17-desktop enabled package $package elapsed=$SECONDS"
done
wait_restore 32 foreground
wait_for 30 prop init.svc.bootanim stopped
prop service.bootanim.exit 1
expect "$server" pidof system_server
owner activity
read_clock() {
    local time idle
    read -r time idle </proc/uptime || exit 1
    case "$time" in *.[0-9][0-9]) ;; *) exit 1 ;; esac
    now=${time%.*}${time#*.}
    case "$now" in ''|*[!0-9]*) exit 1 ;; esac
}
check_deadline() {
    read_clock
    test "$now" -lt "$welcome_end" || exit 1
}
check_foreground_processes() {
    local name pid ticks recorded
    prop ro.cm17.blank_ce 1
    for name in zygote zygote64 system_server com.android.systemui com.android.launcher3; do
        pid=$(pidof "$name")
        case "$pid" in ''|0*|*[!0-9]*) exit 1 ;; esac
        ticks=$(awk '{sub(/^.*\) /, ""); print $20}' "/proc/$pid/stat")
        read -r recorded <"$state/$name"
        test "$recorded" = "$pid:$ticks"
    done
}
phase=foreground
setprop ctl.start cm17-welcome
wait_for 45 prop cm17.desktop.focus launcher
# Keep the media provider and Photo Picker out of the boot-completion burst.
# Enable them only after Launcher3 has been independently observed as stable.
phase=late_restore
# The system UID publishes its absolute deadline before the launcher signal.
welcome_end=$(getprop cm17.desktop.deadline)
case "$welcome_end" in ''|0*|*[!0-9]*) exit 1 ;; esac
check_deadline
test "$((welcome_end - now))" -le 6000
echo "cm17-desktop launcher_cs=$now deadline_cs=$welcome_end"
check_foreground_processes
for package in \
    com.android.providers.media.module \
    com.android.photopicker
do
    wait_restore 32 "$package"
    package_listed -d "$package"
    restore_ready 32
    check_deadline
    cmd package enable --user 0 "$package"
    package_listed -e "$package"
    echo "cm17-desktop enabled delayed package $package elapsed=$SECONDS"
done
wait_restore 32 delayed_foreground
check_foreground_processes
check_deadline
# The setting is scoped to user 0 on the disposable /data tmpfs.
cmd settings --user 0 put system screen_off_timeout 1800000
expect 1800000 cmd settings --user 0 get system screen_off_timeout
check_foreground_processes
check_deadline
cmd input keyevent KEYCODE_WAKEUP
check_deadline
phase=wake
setprop cm17.desktop.wake sent
end=$((SECONDS + 55))
check_wake_time() {
    check_deadline
    test "$SECONDS" -lt "$end"
}
next=1
retry=yes
while :; do
    focus=$(getprop cm17.desktop.focus)
    check_wake_time
    if [ "$focus" = home ]; then break; fi
    turn=
    if [ "$retry" = yes ] && [ "$next" -eq 1 ] && [ "$focus" = asleep ]; then
        retry=no
        turn=wake
    elif [ "$next" -le 3 ] && [ "$focus" = "shade$next" ]; then
        turn=$next
        next=$((next + 1))
    fi
    if [ -n "$turn" ]; then
        check_foreground_processes
        # Both gestures and the one wake retry need a new system-UID snapshot.
        check_wake_time
        requested=$now
        setprop cm17.desktop.wake "check$turn"
        while :; do
            decision=$(getprop cm17.desktop.confirm)
            check_wake_time
            case "$decision" in "no$turn"|"yes$turn:"*) break ;; esac
            sleep .03
        done
        reply=skip
        if [ "$decision" != "no$turn" ]; then
            issued=${decision#*:}
            case "$issued" in ''|*[!0-9]*) exit 1 ;; esac
            # Recheck after the round trip and count its cost against freshness.
            check_foreground_processes
            check_wake_time
            if [ "$issued" -ge "$requested" ] && [ "$issued" -le "$now" ] &&
                    [ "$((now - issued))" -le 25 ] && [ "$((now - requested))" -le 200 ]; then
                if [ "$turn" = wake ]; then
                    cmd input keyevent KEYCODE_WAKEUP
                    echo 'cm17-desktop retry wake'
                else
                    cmd input touchscreen swipe 360 1080 360 215 320
                    echo "cm17-desktop swipe $turn"
                fi
                reply=done
            fi
        fi
        check_wake_time
        setprop cm17.desktop.wake "$reply$turn"
    fi
    sleep .3
done
echo "cm17-desktop home_cs=$now"
touch "$state/cache.stop"
wait "$cache_pid"
touch "$state/ready"
sh /system/etc/cm17/live.sh
phase=ready
echo 'cm17-desktop ready'
