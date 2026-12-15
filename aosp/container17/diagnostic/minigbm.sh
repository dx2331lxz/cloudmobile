# Caller requires separate authorization for the ephemeral host VKMS module.
allocator_name=android.hardware.graphics.allocator.IAllocator/default
allocator_bin=android.hardware.graphics.allocator-service.minigbm
vkms_loaded=false

drm_snapshot() {
    local dev
    for dev in /dev/dri/card* /dev/dri/renderD*; do
        [[ -c $dev ]] || continue
        stat -c '%n %t:%T %i %u:%g %a' "$dev"
        readlink -f "/sys/class/drm/${dev##*/}"
    done
}

release_vkms() {
    [[ $vkms_loaded == true ]] || return 1
    local tick
    for tick in {1..30}; do
        if [[ $(cat /sys/module/vkms/refcnt) == 0 ]]; then break; fi
        sleep 0.1
    done
    if [[ $(cat /sys/module/vkms/refcnt) != 0 || -n $(ls -A /sys/module/vkms/holders) ]]; then
        echo "VKMS still in use, refusing to unload" >&2
        return 1
    fi
    /sbin/rmmod vkms || return 1
    vkms_loaded=false
    udevadm settle --timeout=5
    drm_snapshot > "$log.drm-after"
    [[ ! -e /sys/module/vkms ]] && cmp "$log.drm-before" "$log.drm-after" || return 1
    echo "Unloaded this test's VKMS module and verified original DRM nodes"
}

prepare_minigbm() {
    local dir=$debug/minigbm src dst path node
    if [[ $joint_display == false ]]; then manager_binary=$dir/servicemanager; fi
    [[ -x $manager_binary && ! -L $manager_binary && -x $dir/cm17-buffer && ! -L $dir/cm17-buffer ]]
    local -a files=("$dir/vendor/bin/hw/$allocator_bin" "$dir"/vendor/lib64/*.so
                    "$dir/vendor/etc/vintf/manifest/"{allocator,mapper.minigbm}.xml)
    [[ ${#files[@]} == 8 ]]
    for src in "${files[@]}"; do
        dst=${src#"$dir"}
        [[ -f $src && ! -L $src && ! -e $product$dst && ! -L $product$dst ]]
        [[ ! -e $debug/composer$dst && $dst != /vendor/lib64/libhardware.so ]]
        options+=(--mount "type=bind,src=$src,dst=$dst,readonly")
        sha256sum "$src" >> "$log.gbm-inputs"
    done
    options+=(--mount "type=bind,src=$dir/cm17-buffer,dst=/system/bin/cm17-buffer,readonly")
    cat > "$work/init/cm17-minigbm.rc" <<RC
service vendor.graphics.allocator /vendor/bin/hw/$allocator_bin
    disabled
    oneshot
    user system
    group graphics
    capabilities
RC
    chmod 0644 "$work/init/cm17-minigbm.rc"
    [[ ! -e /sys/module/vkms ]]
    drm_snapshot > "$log.drm-before"
    /sbin/modprobe -n -v vkms > "$log.modprobe"
    [[ $(wc -l < "$log.modprobe") == 1 ]]
    grep -Eq '^insmod /lib/modules/[^ ]+/kernel/drivers/gpu/drm/vkms/vkms\.ko(\.(zst|xz|gz))? *$' "$log.modprobe"
    /sbin/modprobe --first-time vkms
    vkms_loaded=true
    udevadm settle --timeout=5
    drm_snapshot > "$log.drm-during"
    vkms_node=
    for node in /dev/dri/card*; do
        [[ -c $node && ! -L $node ]] || continue
        if grep -Fq "$node " "$log.drm-before"; then continue; fi
        path=$(readlink -f "/sys/class/drm/${node##*/}")
        [[ $path =~ ^/sys/devices/platform/vkms([.][0-9]+)?/drm/card[0-9]+$ && -z $vkms_node ]]
        [[ $(stat -c %t "$node") == e2 ]]
        vkms_node=$node
    done
    [[ -n $vkms_node ]]
    echo "New VKMS device $vkms_node $(stat -c %t:%T "$vkms_node")"
    options+=(--device "$vkms_node:$vkms_node:rw" --env "CM17_VKMS_NODE=$vkms_node")
}

check_card() {
    local root=/proc/$init/root node=/proc/$init/root$vkms_node
    local -a devices=("$root"/dev/dri/*)
    [[ ${#devices[@]} == 1 && -c $node && ! -L $node && ! $node -ef $vkms_node ]]
    [[ $(stat -c '%t:%T' "$node") == "$(stat -c '%t:%T' "$vkms_node")" ]]
    [[ $(stat -c %d "$node") == "$(stat -c %d "$root/dev")" ]]
    [[ $(docker inspect -f '{{range .HostConfig.Devices}}{{.PathOnHost}}={{.PathInContainer}}:{{.CgroupPermissions}}{{end}}' \
        "$container") == "$vkms_node=$vkms_node:rw" ]]
    # Only change the freshly created, non-bind-mounted node on this container's /dev tmpfs.
    inside chgrp 1003 "$vkms_node"
    inside chmod 0660 "$vkms_node"
    stat -c '%n %t:%T %i %u:%g %a' "$node" "$vkms_node" > "$log.node"
    drm_snapshot | cmp "$log.drm-during" -
}

allocator_log() {
    local original
    original=$(awk '/^Pid:/ {print $2}' "$log.gbm-identity" 2>/dev/null || :)
    if [[ $original =~ ^[1-9][0-9]+$ ]]; then
        inside logcat -d -b main -b system -b crash -v threadtime --pid="$original" '*:V' > "$log.gbm-log"
    fi
    inside logcat -d -b main -b system -b crash -v threadtime \
        -s Gralloc5:V Gralloc4:V GraphicBufferMapper:V GraphicBufferAllocator:V \
        minigbm:V gralloc:V AHardwareBuffer:V libvintf:W linker:E > "$log.mapper-log"
}

verify_allocator_pid() {
    local first start proc fd found=false
    first=$(awk '$1=="Pid:" {print $2}' "$log.gbm-identity")
    start=$(awk '$1=="StartTicks:" {print $2}' "$log.gbm-identity")
    proc=/proc/$init/root/proc/$first
    [[ $first =~ ^[1-9][0-9]+$ && $proc/exe -ef $debug/minigbm/vendor/bin/hw/$allocator_bin ]]
    [[ $(awk '{sub(/^.*\) /, ""); print $20}' "$proc/stat") == "$start" ]]
    [[ $(grep -c "started service 'vendor.graphics.allocator' has pid " "$log") == 1 ]]
    [[ $(inside getprop init.svc.vendor.graphics.allocator) == running ]]
    [[ $(grep -Fxc "caller add $allocator_name uid=1000 pid=$first allowed=1" "$log.binder") == 1 ]]
    for fd in "$proc"/fd/*; do
        if [[ $fd -ef /proc/$init/root$vkms_node ]]; then found=true; break; fi
    done
    [[ $found == true ]]
    awk '/^(Uid|Gid|CapEff|CapPrm|CapInh|CapBnd|CapAmb|NoNewPrivs):/ {$1=$1; print}' "$proc/status" |
        sort > "$log.gbm-status"
    awk '/^(Uid|Gid|CapEff|CapPrm|CapInh|CapBnd|CapAmb|NoNewPrivs):/ {$1=$1; print}' "$log.gbm-identity" |
        sort | cmp - "$log.gbm-status"
}

check_allocator() {
    local root=/proc/$init/root pid end src dst digest code=0
    local isolated=vendor.graphics.allocator exe=hw/$allocator_bin uid=1000 caps=0000000000000000
    [[ $root/system/bin/cm17-buffer -ef $debug/minigbm/cm17-buffer ]]
    while read -r digest src; do
        dst=${src#"$debug/minigbm"}
        [[ $root$dst -ef $src && $(sha256sum "$root$dst" | cut -d' ' -f1) == "$digest" ]]
        awk -v dst="$dst" '$5==dst && $6 ~ /^ro,/ {++n; print $5,$6} END {exit n!=1}' \
            "/proc/$init/mountinfo" >> "$log.gbm-mounts"
    done < "$log.gbm-inputs"
    inside service check "$allocator_name" | grep -Fx "Service $allocator_name: not found"
    start_observed_service "$log.gbm-identity"
    end=$((SECONDS + 6))
    until grep -Fxq "caller add $allocator_name uid=1000 pid=$pid allowed=1" "$log.binder"; do
        if (( SECONDS >= end )) || [[ ! -d $root/proc/$pid ]]; then return 1; fi
        sleep 0.05
    done
    check_registered "$container" "$log.binder" 1000 "$allocator_name"
    timeout 5 docker exec --user 2000:2000 "$container" /system/bin/service check "$allocator_name" |
        grep -Fx "Service $allocator_name: not found"
    grep -Fxq "find $allocator_name uid=2000 allowed=0" "$log.binder"
    verify_allocator_pid
    timeout 12 docker exec --user 1000:1003 "$container" /system/bin/cm17-buffer > "$log.buffers" 2>&1 || code=$?
    cat "$log.buffers"
    [[ $code == 0 ]]
    python3 -B "$here/diagnostic/buffer_check.py" "$log.buffers" "$debug/minigbm/vendor/lib64/mapper.minigbm.so"
    verify_allocator_pid
    echo "Verified imported buffer in both directions"
}
