#!/bin/bash
# Foreground supervisor for a single blank offline Android 17 instance.
set -Eeuo pipefail
umask 077
export LC_ALL=C DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
expect() {
    local wanted=$1 actual
    shift
    actual=$("$@") || return 1
    [[ $actual == "$wanted" ]]
}
file_id() {
    local id
    id=$(stat -Lc '%d:%i' "$1") || return 1
    [[ $id =~ ^[0-9]+:[1-9][0-9]*$ ]] || return 1
    printf '%s\n' "$id"
}
private_namespace() {
    local ns=$1 inner outer
    inner=$(inside readlink "/proc/self/ns/$ns") || return 1
    outer=$(readlink "/proc/self/ns/$ns") || return 1
    [[ $inner =~ ^$ns:\[[0-9]+\]$ && $outer =~ ^$ns:\[[0-9]+\]$ && $inner != "$outer" ]] || return 1
    expect "$inner" inside readlink "/proc/1/ns/$ns"
}
here=$(cd "$(dirname "$0")" && pwd -P)
diag=$here/../diagnostic
image=${1:-}
mode=${2:---run}
[[ $# -le 2 && $image =~ ^sha256:[0-9a-f]{64}$ && ( $mode == --run || $mode == --check ) ]] ||
    { echo "Usage: bash run.sh IMAGE_ID [--check]" >&2; exit 2; }
expect 1000 id -u
expect x86_64 uname -m
expect 4096 getconf PAGESIZE
expect 'systemd 2' docker info -f '{{.CgroupDriver}} {{.CgroupVersion}}'
expect "$image desktop17-offline [\"/init\"] [\"second_stage\"]" docker image inspect -f '{{.Id}} {{index .Config.Labels "cloudmobile.profile"}} {{json .Config.Entrypoint}} {{json .Config.Cmd}}' "$image"
[[ ! -e /sys/fs/selinux/enforce ]]
if grep -qw selinuxfs /proc/filesystems; then exit 1; else [[ $? == 1 ]]; fi
major=$(awk '$2=="binder"{print $1}' /proc/devices)
[[ $major =~ ^[0-9]+$ ]]
vmap=$(python3 -B "$diag/nas_vmap.py")
[[ $vmap == y || $vmap == n ]]
pair=$(python3 -B - <<'PY'
import os
from pathlib import Path
affinity = os.sched_getaffinity(0)
def core(i):
    return (Path(f"/sys/devices/system/cpu/cpu{i}/topology/core_id")).read_text()
for i in sorted(affinity):
    if i+1 in affinity and core(i) != core(i+1):
        print(f"{i}-{i+1}")
        break
else:
    raise SystemExit("Two adjacent CPUs on distinct cores required")
PY
)
args=$(python3 -B "$diag/nas_profile.py" --desktop "$pair")
mapfile -t profile <<<"$args"
hostq=$(cat /proc/sys/net/unix/max_dgram_qlen)
tag=cm17-desk-$(cat /proc/sys/kernel/random/uuid)
vol=$tag-binder
label=cloudmobile.run=$tag
[[ $PWD != *,* ]]
expect "$PWD" pwd -P
expect 1000:700 stat -c %u:%a .
work=$(mktemp -d "$PWD/$tag.XXXXXXXX")
echo "run=$tag directory=$work"
ct=
hold=
sink=
root=
holder_root=
ready=no
checked=no
last_boot_sample=
check_limits() {
    local dir=$1
    expect "$2" cat "$dir/memory.max"
    expect "$3" cat "$dir/pids.max"
    awk -v share="$4" 'NF==2 && $2>0 && 100*$1==share*$2 {ok=1} END{exit !ok}' "$dir/cpu.max"
    expect "$pair" cat "$dir/cpuset.cpus.effective"
}
sample_boot_resources() {
    # The scope may disappear before the EXIT trap can read final counters.
    # Publish a complete sample only, and never use it to certify a healthy boot.
    local tasks memory task_max key value extra memory_max= oom= oom_kill=
    expect "$scope" stat -Lc '%d:%i' "$root" || return 1
    read -r tasks <"$root/pids.peak" && read -r memory <"$root/memory.peak" || return 1
    [[ $tasks =~ ^[1-9][0-9]*$ && $memory =~ ^[1-9][0-9]*$ ]] || return 1
    read -r key task_max extra <"$root/pids.events" || return 1
    [[ $key == max && $task_max =~ ^[0-9]+$ && -z $extra ]] || return 1
    while read -r key value extra; do
        [[ $value =~ ^[0-9]+$ && -z $extra ]] || return 1
        case "$key" in
            max) [[ -z $memory_max ]] || return 1; memory_max=$value ;;
            oom) [[ -z $oom ]] || return 1; oom=$value ;;
            oom_kill) [[ -z $oom_kill ]] || return 1; oom_kill=$value ;;
        esac
    done <"$root/memory.events" || return 1
    [[ -n $memory_max && -n $oom && -n $oom_kill ]] || return 1
    expect "$scope" stat -Lc '%d:%i' "$root" || return 1
    last_boot_sample="tasks=$tasks task_max=$task_max memory=$memory memory_max=$memory_max oom=$oom oom_kill=$oom_kill"
}
events() {
    local dir=$1 tasks memory limit
    tasks=$(cat "$dir/pids.peak") && memory=$(cat "$dir/memory.peak") && limit=$(cat "$dir/pids.max") || return 1
    echo "$2 peak tasks=$tasks memory=$memory"
    # Report and validate the same counters before their cgroup disappears.
    # A max event can occur without an OOM. Require zero for acceptance.
    awk -v check="$mode" '
        { print }
        FILENAME == ARGV[1] {
            if ($1 == "max") { tasks++; if ($0 != "max 0") bad=1 }
            next
        }
        $1 == "max" { memory++; if ($0 != "max 0") limited=1 }
        $1 == "oom" { oom++; if ($0 != "oom 0") bad=1 }
        $1 == "oom_kill" { kill++; if ($0 != "oom_kill 0") bad=1 }
        END {
            if (bad || tasks != 1 || oom != 1 || kill != 1) exit 1
            if (check == "--check" && (memory != 1 || limited)) exit 1
        }' "$dir/pids.events" "$dir/memory.events" &&
        [[ $tasks =~ ^[1-9][0-9]*$ && $memory =~ ^[1-9][0-9]*$ && $limit =~ ^[0-9]+$ && $tasks -le $limit ]]
}
final_snapshot() {
    [[ $checked == yes && $ready == yes && -d $root && -d $holder_root ]] &&
        expect "$scope" stat -Lc '%d:%i' "$root" &&
        expect true docker inspect -f '{{.State.Running}}' "$hold" &&
        expect "true $pid false healthy" docker inspect -f '{{.State.Running}} {{.State.Pid}} {{.State.OOMKilled}} {{.State.Health.Status}}' "$ct"
}
mark_failed() {
    # Keep an existing failure (including the exit code from docker wait).
    if [[ $status == 0 ]]; then status=1; fi
}
remove_instance() {
    local id=$1 name=$2 dir=$3 role=$4 found owner
    # Account for an interrupted create whose ID was not returned to the caller.
    found=$(docker ps -aq --no-trunc --filter "name=^/$name$") || return 1
    if [[ -z $id ]]; then id=$found; fi
    if [[ -n $id ]]; then
        [[ $id =~ ^[0-9a-f]{64}$ && $found == "$id" ]] || return 1
        owner=$(docker inspect -f '{{index .Config.Labels "cloudmobile.run"}}' "$id") || return 1
        [[ $owner == "$tag" ]] || return 1
        if [[ $mode == --check && $name == "$tag" && $status == 0 ]] && ! final_snapshot; then
            echo 'Missing final Android liveness or cgroup evidence' >&2
            mark_failed
        fi
        # Read each group's counters after its last Docker query. The reads
        # and removal are separate operations, even on a successful check.
        if [[ $mode == --check && -n $dir ]]; then
            events "$dir" "$role" || mark_failed
        fi
        docker rm -fv "$id" >/dev/null || return 1
        found=$(docker ps -aq --no-trunc --filter "id=$id") || return 1
        [[ -z $found ]] || return 1
    fi
    if [[ -n $dir ]]; then
        for _ in {1..80}; do [[ ! -e $dir ]] && break; sleep .1; done
        [[ ! -e $dir ]] || return 1
    fi
}
retain() {
    echo "Cleanup incomplete at $1. Retained dependencies for run=$tag directory=$work android=$ct holder=$hold reader=$sink" >&2
    mark_failed
    exit "$status"
}
cleanup() {
    local status=$? x left volumes
    trap - EXIT ERR
    trap '' HUP INT TERM
    set +e
    if [[ -n $root && -d $root ]]; then
        if [[ $mode == --check ]]; then
            # Diagnostic execs can themselves consume the remaining task slots.
            events "$root" android >"$work/before-diagnostics.events" || mark_failed
        else
            events "$root" android || mark_failed
        fi
        if [[ $mode == --check && $status != 0 ]]; then
            timeout 8 docker exec --user 0:0 "$ct" /system/bin/logcat -b main -b system -b crash -d \
                -v threadtime >"$work/failure.log" 2>&1
            if [[ $ready == yes && ! -s $work/process.events ]]; then
                process_events >"$work/failure.events" 2>&1
            fi
        fi
    elif [[ $mode == --check ]]; then
        echo 'Android cgroup disappeared before cleanup' >&2
        if [[ -n ${last_boot_sample:-} ]]; then
            echo "Last boot sample (not final) $last_boot_sample" >&2
        fi
        mark_failed
    fi
    # BinderFS must outlive Android. Never remove dependencies on an uncertain result.
    remove_instance "$ct" "$tag" "$root" android || retain android
    if [[ $mode == --run && -n $holder_root ]]; then events "$holder_root" holder || mark_failed; fi
    remove_instance "$hold" "$tag-holder" "$holder_root" holder || retain holder
    left=$(docker ps -aq --filter "label=$label") || retain containers
    [[ -z $left ]] || retain containers
    volumes=$(docker volume ls -q --filter "label=$label") || retain volumes
    for x in $volumes; do
        [[ $x == "$tag"-* ]] && docker volume rm "$x" >/dev/null || retain "$x"
    done
    volumes=$(docker volume ls -q --filter "label=$label") || retain volumes
    [[ -z $volumes ]] || retain volumes
    if [[ -n $sink ]]; then
        exec 8>&-
        for _ in {1..50}; do kill -0 "$sink" 2>/dev/null || break; sleep .1; done
        if kill -0 "$sink" 2>/dev/null; then kill -TERM "$sink"; mark_failed; fi
        wait "$sink" || mark_failed
    fi
    expect "$hostq" cat /proc/sys/net/unix/max_dgram_qlen || mark_failed
    rm -f -- "$work/stream" "$work/cpus" "$work/host" "$work/health" "$work/exit-status" || mark_failed
    if [[ $mode == --run ]]; then
        rm -f -- "$work/kmsg" "$work/audit"
        rmdir -- "$work" || mark_failed
    fi
    echo "cleanup run=$tag status=$status containers=${left:-none} volumes=${volumes:-none}"
    if [[ $mode == --check && $status == 0 && $checked == yes ]]; then echo 'PASS automatic desktop'; fi
    exit "$status"
}
trap cleanup EXIT
trap 'echo "failed line=$LINENO" >&2' ERR
trap 'exit 129' HUP
trap 'if [[ $mode == --run && $ready == yes ]]; then exit 0; else exit 130; fi' INT TERM

expect "$vol" docker volume create --driver local --opt type=binder --opt device=binder --opt o=max=3 --label "$label" "$vol"
expect "$tag binder max=3" docker volume inspect -f '{{index .Labels "cloudmobile.run"}} {{.Options.type}} {{.Options.o}}' "$vol"
mp=$(docker volume inspect -f '{{.Mountpoint}}' "$vol")
[[ $mp == /*/volumes/"$vol"/_data ]]
hold=$(docker create --pull never --network none --cap-drop ALL --security-opt no-new-privileges \
    --read-only --no-healthcheck --cpuset-cpus "$pair" --cpus 0.05 --pids-limit 8 --memory 16m \
    --label "$label" --name "$tag-holder" \
    --mount "type=volume,src=$vol,dst=/binderfs,volume-nocopy" --entrypoint /system/bin/sh "$image" -ec '
    bits=$(cat /proc/sys/vm/mmap_rnd_bits)
    compat=$(cat /proc/sys/vm/mmap_rnd_compat_bits)
    test "$bits" = 32
    test "$compat" = 16
    cd /binderfs
    grep -Eq " /binderfs .* - binder binder " /proc/self/mountinfo
    for n in binder hwbinder vndbinder binder-control; do
        test -c "$n"
        test ! -L "$n"
        owner=$(stat -c %a:%u:%g "$n")
        test "$owner" = 600:0:0
    done
    chmod 0666 binder hwbinder vndbinder
    mode=$(stat -c %a binder-control)
    test "$mode" = 600
    for n in binder hwbinder vndbinder; do
        dev=$(stat -c %t:%T:%a:%u:%g "$n")
        echo "cm17-device $n $dev"
    done
    echo cm17-binder-ready
    exec sleep 2147483647')
[[ $hold =~ ^[0-9a-f]{64}$ ]]
holder_root=/sys/fs/cgroup/system.slice/docker-$hold.scope
docker start "$hold" >/dev/null
echo "holder=$hold"
check_limits "$holder_root" 16777216 8 5
for _ in {1..30}; do
    expect true docker inspect -f '{{.State.Running}}' "$hold" || { docker logs --tail 5 "$hold"; exit 1; }
    report=$(docker logs "$hold" 2>&1)
    grep -qx cm17-binder-ready <<<"$report" && break
    sleep .2
done
grep -qx cm17-binder-ready <<<"$report"
grep -qx 'max 0' "$holder_root/pids.events"
devices=()
pairs=()
for n in binder hwbinder vndbinder; do
    dev=$(sed -n "s/^cm17-device $n //p" <<<"$report")
    [[ $dev =~ ^([a-f0-9]+):([a-f0-9]+):666:0:0$ ]]
    [[ $((16#${BASH_REMATCH[1]})) -eq $major ]]
    minor=$((16#${BASH_REMATCH[2]}))
    pairs+=("$major:$minor")
    devices+=(--mount "type=bind,src=$mp/$n,dst=/dev/$n,readonly" --device-cgroup-rule "c $major:$minor rw")
done
count=$(printf '%s\n' "${pairs[@]}" | sort -u | wc -l)
[[ $count == 3 ]]
echo "private binderfs ${pairs[*]}"
mounts=()
for path in apex system/app system/priv-app system_ext/app system_ext/priv-app product/app product/priv-app product/overlay system/framework; do
    name=$tag-${path//\//-}
    expect "$name" docker volume create --label "$label" "$name"
    expect "$tag local" docker volume inspect -f '{{index .Labels "cloudmobile.run"}} {{.Driver}}' "$name"
    mounts+=(--mount "type=volume,src=$name,dst=/$path,readonly")
done
echo "$pair" >"$work/cpus"
chmod 0644 "$work/cpus"
for file in possible online present; do
    mounts+=(--mount "type=bind,src=$work/cpus,dst=/sys/devices/system/cpu/$file,readonly")
done
for f in audit host health; do : >"$work/$f"; done
mkfifo -m 600 "$work/stream"
exec 8<>"$work/stream"
(trap '' HUP INT; exec cat 8>&- <"$work/stream" >"$work/kmsg") &
sink=$!
ct=$(docker create "${profile[@]}" "${devices[@]}" "${mounts[@]}" --label "$label" --name "$tag" \
    --cap-add SYS_ADMIN --cap-add BLOCK_SUSPEND --security-opt apparmor=unconfined --ulimit nice=40:40 \
    --mount "type=bind,src=$work/health,dst=/dev/cm17-health-kmsg" \
    --mount "type=bind,src=$work/stream,dst=/dev/kmsg" \
    --mount "type=bind,src=$work/audit,dst=/dev/cm17-binder-report" \
    --mount "type=bind,src=$work/host,dst=/dev/cm17-host,readonly" "$image")
[[ $ct =~ ^[0-9a-f]{64}$ ]]
expect 'false none true private /init [second_stage]' docker inspect -f '{{.HostConfig.Privileged}} {{.HostConfig.NetworkMode}} {{.HostConfig.ReadonlyRootfs}} {{.HostConfig.CgroupnsMode}} {{.Path}} {{.Args}}' "$ct"
unit=docker-$ct.scope
root=/sys/fs/cgroup/system.slice/$unit
start=$SECONDS
docker start "$ct" >/dev/null
echo "android=$ct"
inside() { timeout 12 docker exec --user 0:0 "$ct" "/system/bin/$@"; }
system_user() { timeout 12 docker exec --user 1000:1003 "$ct" "/system/bin/$@"; }
until manager=$(inside getprop servicemanager.ready 2>/dev/null) && [[ $manager == true ]]; do
    (( SECONDS-start < 40 ))
    expect true docker inspect -f '{{.State.Running}}' "$ct"
    sleep .4
done
pid=$(docker inspect -f '{{.State.Pid}}' "$ct")
[[ $pid =~ ^[1-9][0-9]*$ ]]
expect yes systemctl show -p Delegate --value "$unit"
expect "0::/system.slice/$unit" cat "/proc/$pid/cgroup"
check_limits "$root" 1056964608 504 195
grep -Eq '^Seccomp:[[:space:]]+2$' "/proc/$pid/status"
grep -Eq '^NoNewPrivs:[[:space:]]+1$' "/proc/$pid/status"
for ns in mnt net cgroup; do private_namespace "$ns"; done
expect 2400 inside cat /proc/sys/net/unix/max_dgram_qlen
expect '0::/' inside cat /proc/1/cgroup
[[ ! -e $root/system && ! -e $root/apps ]]
scope=$(file_id "$root")
host_scope=$(file_id /sys/fs/cgroup)
[[ $scope != "$host_scope" ]]
expect "$scope" inside stat -Lc %d:%i /sys/fs/cgroup
inside cat /proc/1/mountinfo | awk '
    $5 == "/sys/fs/cgroup" && $6 ~ /^ro,/ && / - cgroup2 / && /,nsdelegate(,|$)/ { cg++ }
    $5 == "/sys" && $6 ~ /^ro,/ && / - sysfs / { sys++ }
    $5 == "/apex" && $6 ~ /^ro,/ { apex++ }
    $5 == "/data" && $4 == "/" && $6 ~ /^rw,/ && $6 ~ /nosuid/ && $6 ~ /nodev/ && / - tmpfs / { data++ }
    $5 ~ /^\/data\// || $5 ~ /^\/sys\/power(\/|$)/ || / shared:/ { bad=1 }
    END {exit !(cg==1 && sys==1 && apex==1 && data==1 && !bad)}'
inside cm17-scope "$scope"
psi=$(file_id "$root/system/memory.pressure")
host_psi=$(file_id /proc/pressure/memory)
parent_psi=$(file_id "$root/memory.pressure")
[[ $psi != "$host_psi" && $psi != "$parent_psi" ]]
expect "$psi" inside stat -Lc %d:%i /proc/pressure/memory
for group in system apps; do
    group_id=$(file_id "$root/$group")
    expect "$group_id" inside stat -Lc %d:%i /sys/fs/cgroup/"$group"
done
expect "$pid" docker inspect -f '{{.State.Pid}}' "$ct"
expect "$scope" stat -Lc '%d:%i' "$root"
echo "$vmap $scope" >"$work/host"
echo 'Verified private mounts and resource limits'
while ! grep -q '^cm17-desktop ready' "$work/kmsg"; do
    if grep -q '^cm17-desktop exit=[1-9]' "$work/kmsg" || (( SECONDS-start > 300 )); then
        grep '^cm17-desktop ' "$work/kmsg" | tail -8 >&2
        exit 1
    fi
    [[ -r $root/pids.current ]]
    kill -0 "$sink"
    if [[ $mode == --check ]]; then sample_boot_resources 2>/dev/null || :; fi
    sleep 1
done
desktop() {
    local tasks
    expect true docker inspect -f '{{.State.Running}}' "$hold"
    inside logcat -d -b system -b main -v threadtime -s ActivityManager:I Zygote:I '*:S' |
        tee "${1:-/dev/null}" | python3 -B "$here/evidence.py" starts "$work/kmsg"
    inside sh /system/etc/cm17/live.sh
    system_user sh /system/etc/cm17/health.sh
    tasks=$(cat "$root/pids.current")
    [[ $tasks =~ ^[1-9][0-9]*$ ]]
    echo "elapsed=$((SECONDS-start)) tasks=$tasks"
}
process_events() {
    inside logcat -b events -d -v threadtime -s am_proc_start:I am_proc_bound:I \
        am_proc_start_timeout:I am_anr:I am_crash:I '*:S'
}
check_services() {
    local sample=$1 server dns ticks service
    server=$(inside cut -d: -f1 /dev/cm17/system_server)
    dns=$(inside pidof cm17-offline-dns)
    [[ $server =~ ^[1-9][0-9]*$ && $dns =~ ^[1-9][0-9]*$ && $server != "$dns" ]]
    for service in activity network_management netstats connectivity; do
        expect "$server" inside dumpsys -t 3 --pid "$service"
    done
    for service in netd dnsresolver; do
        expect "$dns" system_user dumpsys -t 3 --pid "$service"
    done
    ticks=$(inside awk '{sub(/^.*\) /,""); print $20}' "/proc/$dns/stat")
    [[ $ticks =~ ^[1-9][0-9]*$ ]]
    echo "$server $dns $ticks" >"$work/$sample.owners"
    system_user dumpsys -t 4 network_management >"$work/$sample.network"
    expect 1 grep -Fxc 'Netd service status: alive' "$work/$sample.network"
    if [[ $sample == last ]]; then cmp "$work/first.owners" "$work/last.owners"; fi
    echo "Verified service owners and network management at $sample"
}
desktop
ready=yes
echo "Desktop ready. Stop with Ctrl+C or docker stop $tag"
if [[ $mode == --check ]]; then
    display=$(system_user dumpsys SurfaceFlinger --display-id | awk '/^Display [0-9]+ / {print $2}')
    [[ $display =~ ^[0-9]+$ ]]
    for n in first last; do
        if [[ $n == last ]]; then sleep 150; desktop; fi
        check_services "$n"
        if ! system_user screencap -d "$display" | python3 -B "$here/evidence.py" capture >"$work/$n.png"; then
            echo "$n screenshot failed: screencap=${PIPESTATUS[0]} capture=${PIPESTATUS[1]}" >&2
            exit 1
        fi
        sha256sum "$work/$n.png"
    done
    expect healthy docker inspect -f '{{.State.Health.Status}}' "$ct"
    inside getprop >"$work/properties"
    # Match the locked r2 product build, independently of the live getprop values.
    python3 -B "$here/../../verify.py" container-properties "$work/properties" "$here/product.fingerprint"
    inside logcat -b main -b system -b crash -d -v threadtime >"$work/boot.log"
    desktop "$work/desktop.log"
    process_events >"$work/process.events"
    python3 -B "$here/evidence.py" bindings "$work/kmsg" "$work/boot.log" "$work/process.events" "$work/desktop.log"
    checked=yes
else
    docker wait "$ct" 8>&- >"$work/exit-status" &
    wait "$!"
    result=$(cat "$work/exit-status")
    [[ $result =~ ^(0|[1-9][0-9]{0,2})$ && $result -le 255 ]] ||
        { echo 'Invalid docker wait status' >&2; exit 1; }
    echo "Android exited with status $result"
    exit "$result"
fi
