# Linux systemd + Docker cgroup v2. The only writable hierarchy must belong
# to this container. Never pass a host cgroup bind mount to Docker.
prepare_system_scope() {
    local id=$1 init=$2 helper=$3 unit root identity
    [[ $id =~ ^[a-f0-9]{64}$ && $init =~ ^[1-9][0-9]+$ ]] || return 1
    unit=docker-$id.scope
    root=/sys/fs/cgroup/system.slice/$unit
    [[ $(docker inspect -f '{{.State.Pid}} {{.HostConfig.CgroupnsMode}} {{.HostConfig.Privileged}} {{.HostConfig.NetworkMode}} {{.HostConfig.ReadonlyRootfs}}' "$id") == "$init private false none true" ]]
    [[ $(systemctl show -p Delegate --value "$unit") == yes ]]
    [[ $(cat "/proc/$init/cgroup") == "0::/system.slice/$unit" ]]
    [[ ! /proc/$init/ns/cgroup -ef /proc/self/ns/cgroup && ! /proc/$init/ns/mnt -ef /proc/self/ns/mnt ]]
    [[ /proc/$init/root/sys/fs/cgroup -ef $root && ! -e $root/system ]]
    awk '$5=="/sys/fs/cgroup" && $6 ~ /^ro,/ && / - cgroup2 / && /,nsdelegate(,|$)/ {++n}
         / shared:/ {shared=1} END {exit !(n==1 && !shared)}' "/proc/$init/mountinfo"
    identity=$(stat -Lc '%d:%i' "$root")
    [[ $identity != "$(stat -Lc '%d:%i' /sys/fs/cgroup)" ]]
    timeout 5 docker exec --user 0:0 "$id" "$helper" "$identity"
    [[ /proc/$init/root/sys/fs/cgroup/system -ef $root/system && -f $root/system/cgroup.procs ]]
    awk '$5=="/sys/fs/cgroup" && $6 ~ /^ro,/ && / - cgroup2 / {++parent}
         $5=="/sys/fs/cgroup/system" && $6 ~ /^rw,/ && / - cgroup2 / {++child}
         / - cgroup2 / {++total}
         END {exit !(parent==1 && child==1 && total==2)}' "/proc/$init/mountinfo"
    [[ $(cat "$root/memory.max") == 1073741824 && $(cat "$root/pids.max") == 256 ]]
}
