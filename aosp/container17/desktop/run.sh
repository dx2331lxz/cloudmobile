#!/bin/bash
# Foreground supervisor for a single blank offline Android 17 instance.
set -Eeuo pipefail
umask 077
export LC_ALL=C DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
here=$(cd "$(dirname "$0")" && pwd -P)
diag=$here/../diagnostic
image=${1:-}
mode=${2:---run}
[[ $# -le 2 && $image =~ ^sha256:[0-9a-f]{64}$ && ( $mode == --run || $mode == --check ) ]] ||
    { echo "Usage: bash run.sh IMAGE_ID [--check]" >&2; exit 2; }
[[ $(id -u) == 1000 && $(uname -m) == x86_64 && $(getconf PAGESIZE) == 4096 ]]
[[ $(docker info -f '{{.CgroupDriver}} {{.CgroupVersion}}') == 'systemd 2' ]]
[[ $(docker image inspect -f '{{.Id}} {{index .Config.Labels "cloudmobile.profile"}} {{json .Config.Entrypoint}} {{json .Config.Cmd}}' "$image") == "$image desktop17-offline [\"/init\"] [\"second_stage\"]" ]]
[[ ! -e /sys/fs/selinux/enforce ]]
if grep -qw selinuxfs /proc/filesystems; then exit 1; fi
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
args=$(python3 -B "$diag/nas_profile.py" "$pair")
mapfile -t profile <<<"$args"
hostq=$(cat /proc/sys/net/unix/max_dgram_qlen)
tag=cm17-desk-$(cat /proc/sys/kernel/random/uuid)
vol=$tag-binder
label=cloudmobile.run=$tag
[[ $PWD == "$(pwd -P)" && $PWD != *,* && $(stat -c %u:%a .) == 1000:700 ]]
work=$(mktemp -d "$PWD/$tag.XXXXXXXX")
echo "run=$tag directory=$work"
ct=
hold=
sink=
root=
ready=no
cleanup() {
    local status=$? x
    trap - EXIT HUP INT TERM ERR
    set +e
    if [[ -n $root && -d $root ]]; then
        echo "peak tasks=$(cat "$root/pids.peak") memory=$(cat "$root/memory.peak")"
        cat "$root/pids.events" "$root/memory.events"
        grep -qx 'max 0' "$root/pids.events" && grep -qx 'oom 0' "$root/memory.events" &&
            grep -qx 'oom_kill 0' "$root/memory.events" || status=1
        if [[ $mode == --check && $status != 0 ]]; then
            timeout 8 docker exec --user 0:0 "$ct" /system/bin/logcat -b main -b system -b crash -d \
                -v threadtime >"$work/failure.log" 2>&1
        fi
    fi
    # The holder keeps BinderFS mounted until Android is gone. No global prune.
    for x in "$ct" "$hold"; do
        if [[ -n $x && $(docker inspect -f '{{index .Config.Labels "cloudmobile.run"}}' "$x") == "$tag" ]]; then
            docker rm -fv "$x" >/dev/null || status=1
        fi
    done
    for x in $(docker volume ls -q --filter "label=$label"); do
        [[ $x == "$tag"-* ]] && docker volume rm "$x" >/dev/null || status=1
    done
    if [[ -n $sink ]]; then
        exec 8>&-
        for _ in {1..50}; do kill -0 "$sink" 2>/dev/null || break; sleep .1; done
        if kill -0 "$sink" 2>/dev/null; then kill -TERM "$sink"; status=1; fi
        wait "$sink" || status=1
    fi
    if [[ -n $root ]]; then
        for _ in {1..80}; do [[ ! -e $root ]] && break; sleep .1; done
        [[ ! -e $root ]] || status=1
    fi
    local left volumes
    left=$(docker ps -aq --filter "label=$label") || status=1
    volumes=$(docker volume ls -q --filter "label=$label") || status=1
    [[ -z $left && -z $volumes && $(cat /proc/sys/net/unix/max_dgram_qlen) == "$hostq" ]] || status=1
    rm -f -- "$work/stream" "$work/cpus" "$work/host" "$work/health"
    if [[ $mode == --run ]]; then
        rm -f -- "$work/kmsg" "$work/audit"
        rmdir -- "$work" || status=1
    fi
    echo "cleanup run=$tag status=$status containers=${left:-none} volumes=${volumes:-none}"
    exit "$status"
}
trap cleanup EXIT
trap 'echo "failed line=$LINENO" >&2' ERR
trap 'exit 129' HUP
trap 'if [[ $mode == --run && $ready == yes ]]; then exit 0; else exit 130; fi' INT TERM

[[ $(docker volume create --driver local --opt type=binder --opt device=binder --opt o=max=3 --label "$label" "$vol") == "$vol" ]]
[[ $(docker volume inspect -f '{{index .Labels "cloudmobile.run"}} {{.Options.type}} {{.Options.o}}' "$vol") == "$tag binder max=3" ]]
mp=$(docker volume inspect -f '{{.Mountpoint}}' "$vol")
[[ $mp == /*/volumes/"$vol"/_data ]]
hold=$(docker run -d --pull never --network none --cap-drop ALL --security-opt no-new-privileges \
    --read-only --no-healthcheck --cpus 1 --pids-limit 32 --memory 1g --label "$label" \
    --mount "type=volume,src=$vol,dst=/binderfs,volume-nocopy" --entrypoint /system/bin/sh "$image" -ec '
    test "$(cat /proc/sys/vm/mmap_rnd_bits)" = 32
    test "$(cat /proc/sys/vm/mmap_rnd_compat_bits)" = 16
    cd /binderfs
    grep -Eq " /binderfs .* - binder binder " /proc/self/mountinfo
    for n in binder hwbinder vndbinder binder-control; do
        test -c "$n"
        test ! -L "$n"
        test "$(stat -c %a:%u:%g "$n")" = 600:0:0
    done
    chmod 0666 binder hwbinder vndbinder
    test "$(stat -c %a binder-control)" = 600
    while :; do sleep 3600; done')
for _ in {1..30}; do
    [[ $(docker inspect -f '{{.State.Running}}' "$hold") == true ]] || { docker logs --tail 5 "$hold"; exit 1; }
    [[ $(docker exec "$hold" /system/bin/stat -c %a /binderfs/vndbinder) == 666 ]] && break
    sleep .2
done
devices=()
pairs=()
for n in binder hwbinder vndbinder; do
    dev=$(docker exec "$hold" /system/bin/stat -c '%t:%T:%a:%u:%g' /binderfs/"$n")
    [[ $dev =~ ^([a-f0-9]+):([a-f0-9]+):666:0:0$ ]]
    [[ $((16#${BASH_REMATCH[1]})) -eq $major ]]
    minor=$((16#${BASH_REMATCH[2]}))
    pairs+=("$major:$minor")
    devices+=(--mount "type=bind,src=$mp/$n,dst=/dev/$n,readonly" --device-cgroup-rule "c $major:$minor rw")
done
[[ $(printf '%s\n' "${pairs[@]}" | sort -u | wc -l) == 3 ]]
echo "private binderfs ${pairs[*]}"
mounts=()
for path in apex system/app system/priv-app system_ext/app system_ext/priv-app product/app product/priv-app product/overlay system/framework; do
    name=$tag-${path//\//-}
    [[ $(docker volume create --label "$label" "$name") == "$name" ]]
    [[ $(docker volume inspect -f '{{index .Labels "cloudmobile.run"}} {{.Driver}}' "$name") == "$tag local" ]]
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
cat 8>&- <"$work/stream" >"$work/kmsg" &
sink=$!
ct=$(docker create "${profile[@]}" "${devices[@]}" "${mounts[@]}" --label "$label" --name "$tag" \
    --cap-add SYS_ADMIN --cap-add BLOCK_SUSPEND --security-opt apparmor=unconfined --ulimit nice=40:40 \
    --mount "type=bind,src=$work/health,dst=/dev/cm17-health-kmsg" \
    --mount "type=bind,src=$work/stream,dst=/dev/kmsg" \
    --mount "type=bind,src=$work/audit,dst=/dev/cm17-binder-report" \
    --mount "type=bind,src=$work/host,dst=/dev/cm17-host,readonly" "$image")
[[ $ct =~ ^[0-9a-f]{64}$ ]]
[[ $(docker inspect -f '{{.HostConfig.Privileged}} {{.HostConfig.NetworkMode}} {{.HostConfig.ReadonlyRootfs}} {{.HostConfig.CgroupnsMode}} {{.Path}} {{.Args}}' "$ct") == 'false none true private /init [second_stage]' ]]
unit=docker-$ct.scope
root=/sys/fs/cgroup/system.slice/$unit
start=$SECONDS
docker start "$ct" >/dev/null
echo "android=$ct"
inside() { timeout 12 docker exec --user 0:0 "$ct" "/system/bin/$@"; }
system_user() { timeout 12 docker exec --user 1000:1003 "$ct" "/system/bin/$@"; }
until [[ $(inside getprop servicemanager.ready 2>/dev/null || :) == true ]]; do
    (( SECONDS-start < 40 ))
    [[ $(docker inspect -f '{{.State.Running}}' "$ct") == true ]]
    sleep .4
done
pid=$(docker inspect -f '{{.State.Pid}}' "$ct")
[[ $(systemctl show -p Delegate --value "$unit") == yes && $(cat "/proc/$pid/cgroup") == "0::/system.slice/$unit" ]]
[[ $(cat "$root/memory.max") == 1073741824 && $(cat "$root/pids.max") == 512 ]]
awk '$1==2*$2 {ok=1} END{exit !ok}' "$root/cpu.max"
[[ $(cat "$root/cpuset.cpus.effective") == "$pair" ]]
grep -Eq '^Seccomp:[[:space:]]+2$' "/proc/$pid/status"
grep -Eq '^NoNewPrivs:[[:space:]]+1$' "/proc/$pid/status"
for ns in mnt net cgroup; do
    inner=$(inside readlink "/proc/self/ns/$ns")
    [[ $inner == "$ns:["*"]" && $inner != "$(readlink /proc/self/ns/"$ns")" && $inner == "$(inside readlink "/proc/1/ns/$ns")" ]]
done
[[ $(inside cat /proc/sys/net/unix/max_dgram_qlen) == 2400 ]]
[[ $(inside cat /proc/1/cgroup) == '0::/' && ! -e $root/system && ! -e $root/apps ]]
scope=$(stat -Lc '%d:%i' "$root")
[[ $scope != "$(stat -Lc '%d:%i' /sys/fs/cgroup)" && $scope == "$(inside stat -Lc %d:%i /sys/fs/cgroup)" ]]
inside cat /proc/1/mountinfo | awk '
    $5 == "/sys/fs/cgroup" && $6 ~ /^ro,/ && / - cgroup2 / && /,nsdelegate(,|$)/ { cg++ }
    $5 == "/sys" && $6 ~ /^ro,/ && / - sysfs / { sys++ }
    $5 == "/apex" && $6 ~ /^ro,/ { apex++ }
    $5 == "/data" && $4 == "/" && $6 ~ /^rw,/ && $6 ~ /nosuid/ && $6 ~ /nodev/ && / - tmpfs / { data++ }
    $5 ~ /^\/data\// || $5 ~ /^\/sys\/power(\/|$)/ || / shared:/ { bad=1 }
    END {exit !(cg==1 && sys==1 && apex==1 && data==1 && !bad)}'
inside cm17-scope "$scope"
psi=$(stat -Lc '%d:%i' "$root/system/memory.pressure")
[[ $psi != "$(stat -Lc '%d:%i' /proc/pressure/memory)" && $psi != "$(stat -Lc '%d:%i' "$root/memory.pressure")" ]]
[[ $psi == "$(inside stat -Lc %d:%i /proc/pressure/memory)" ]]
for group in system apps; do
    [[ $(stat -Lc '%d:%i' "$root/$group") == "$(inside stat -Lc %d:%i /sys/fs/cgroup/"$group")" ]]
done
[[ $(docker inspect -f '{{.State.Pid}}' "$ct") == "$pid" && $(stat -Lc '%d:%i' "$root") == "$scope" ]]
echo "$vmap $scope" >"$work/host"
echo 'Verified private mounts and resource limits'
while ! grep -q '^cm17-desktop ready' "$work/kmsg"; do
    if grep -q '^cm17-desktop exit=' "$work/kmsg" || (( SECONDS-start > 300 )); then
        grep '^cm17-desktop ' "$work/kmsg" | tail -8 >&2
        exit 1
    fi
    [[ -r $root/pids.current ]]
    kill -0 "$sink"
    sleep 1
done
desktop() {
    inside sh /system/etc/cm17/live.sh
    system_user sh /system/etc/cm17/health.sh
    echo "elapsed=$((SECONDS-start)) tasks=$(cat "$root/pids.current")"
}
desktop
ready=yes
echo "Desktop ready. Stop with Ctrl+C or docker stop $tag"
if [[ $mode == --check ]]; then
    display=$(system_user dumpsys SurfaceFlinger --display-id | awk '/^Display [0-9]+ / {print $2}')
    [[ $display =~ ^[0-9]+$ ]]
    for n in first last; do
        if [[ $n == last ]]; then sleep 150; desktop; fi
        system_user screencap -p -d "$display" >"$work/$n.png"
        [[ -s $work/$n.png ]]
        sha256sum "$work/$n.png"
    done
    [[ $(docker inspect -f '{{.State.Health.Status}}' "$ct") == healthy ]]
    inside getprop >"$work/properties"
    # Match the locked r2 product build, independently of the live getprop values.
    python3 -B "$here/../../verify.py" container-properties "$work/properties" "$here/product.fingerprint"
    inside logcat -b main -b system -b crash -d -v threadtime >"$work/boot.log"
    desktop
    echo 'PASS automatic desktop'
else
    docker wait "$ct" >/dev/null &
    wait "$!"
fi
