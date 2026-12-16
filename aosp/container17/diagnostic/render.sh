# Test ANGLE through Android's loaders. Only the VKMS variants expose a DRM device.
prepare_renderer() {
    local client=$debug/render/cm17-render driver=$debug/render/vulkan.pastel.so
    [[ $isolated == surfaceflinger && -x $client && ! -L $client ]]
    if [[ $joint_display == false ]]; then options+=(--name "lxz_cm17_render_${work##*.}"); fi
    options+=(--mount "type=bind,src=$client,dst=/system/bin/cm17-render,readonly")
    case "$variant" in
        surfaceflinger-missing) ;;
        surfaceflinger-render|surfaceflinger-pbuffer|surfaceflinger-pastel|surfaceflinger-hwc|surfaceflinger-ranchu|surfaceflinger-vkms)
            [[ -s $driver && ! -L $driver && -s $debug/render/libhardware.so && ! -L $debug/render/libhardware.so ]]
            options+=(--mount "type=bind,src=$driver,dst=/vendor/lib64/hw/vulkan.pastel.so,readonly"
                      --mount "type=bind,src=$debug/render/libhardware.so,dst=/vendor/lib64/libhardware.so,readonly") ;;
        *) return 2 ;;
    esac
}

check_renderer() {
    local root=/proc/$init/root mode=pastel result=0 target id
    local driver=/vendor/lib64/hw/vulkan.pastel.so
    [[ $root/system/bin/cm17-render -ef $debug/render/cm17-render ]]
    if [[ $joint_display == true ]]; then
        [[ $variant == surfaceflinger-vkms ]]
        check_joint_bound "$bound"
        [[ $(cat "/proc/$init/attr/current") == unconfined ]]
    else
        [[ $bound == 00000000a00405fb && $(cat "/proc/$init/attr/current") != unconfined ]]
    fi
    grep -Eq '^Seccomp:[[:space:]]+2$' "/proc/$init/status"
    docker inspect -f '{{json .HostConfig.CapAdd}} {{json .HostConfig.SecurityOpt}}' "$container" > "$log.options"
    if [[ $variant == surfaceflinger-vkms ]]; then check_card; else inside test ! -e /dev/dri; fi
    inside sh -ec '
        test -f /.dockerenv
        for path in /dev/kvm /dev/graphics /dev/fb* /dev/nvidia* /dev/kgsl*; do test ! -e "$path"; done
        test -z "$(pidof surfaceflinger)" && test -z "$(pidof system_server)"
    '
    if [[ $variant == surfaceflinger-missing ]]; then
        mode=missing
        [[ ! -e $root$driver && ! -L $root$driver ]]
    else
        for target in "$driver" /vendor/lib64/libhardware.so; do
            [[ $root$target -ef $debug/render/${target##*/} ]]
            awk -v dst="$target" '$5==dst && $6 ~ /^ro,/ {++n; print $5,$6} END {exit n!=1}' \
                "/proc/$init/mountinfo" >> "$log.driver-mount"
            sha256sum "$debug/render/${target##*/}" >> "$log.inputs"
        done
    fi
    for target in libEGL libGLESv2 libvulkan libEGL_angle libGLESv2_angle libGLESv1_CM_angle; do
        cmp "$root/system/lib64/$target.so" "$product/system/lib64/$target.so"
    done
    for target in ro.hardware.egl ro.hardware.vulkan ro.egl.apex ro.vulkan.apex persist.graphics.egl; do
        require_empty "$target"
    done
    inside setprop ro.hardware.egl angle
    inside setprop ro.hardware.vulkan pastel
    [[ $(inside getprop ro.hardware.egl) == angle && $(inside getprop ro.hardware.vulkan) == pastel ]]
    printf 'ro.hardware.egl=angle\nro.hardware.vulkan=pastel\n' >> "$log.control"
    require_empty debug.angle.feature_overrides_disabled
    if [[ $variant =~ ^surfaceflinger-(pbuffer|pastel|hwc|ranchu|vkms)$ ]]; then
        # Compare with the default ANGLE query in the render variant. Do not emulate a mapper.
        inside setprop debug.angle.feature_overrides_disabled supportsSurfacelessQueryExtension
        [[ $(inside getprop debug.angle.feature_overrides_disabled) == supportsSurfacelessQueryExtension ]]
        echo 'debug.angle.feature_overrides_disabled=supportsSurfacelessQueryExtension' >> "$log.control"
    fi
    python3 -B "$here/diagnostic/render_check.py" "$container" "$log" "$product" "$debug/render" "$mode" \
        > "$log.readback" 2>&1 || result=$?
    cat "$log.readback"
    if [[ -f $log.render ]]; then
        id=$(awk '/^probe pid=/{split($2,v,"="); print v[2]}' "$log.render")
        if [[ $id =~ ^[1-9][0-9]+$ ]]; then
            inside logcat -d -b main -b system -b crash -v threadtime --pid="$id" '*:V' > "$log.render-log"
        fi
    fi
    require_empty sys.boot_completed
    require_empty apexd.status
    [[ $result == 0 ]]
}

observe_composer() {
    local target=$1 proc=/proc/$init/root/proc/$1 tick name
    python3 -c 'import time; print(time.monotonic_ns())' > "$log.sf-first"
    # Preserve the original PID's log even if init starts another process.
    for tick in {1..40}; do
        if grep -Eq "Service 'surfaceflinger' .* (received|exited)" "$log"; then break; fi
        if [[ -r $proc/maps ]]; then
            awk '$6 ~ /\/(libEGL(_angle)?|libGLESv2(_angle)?|libvulkan|vulkan\.pastel)\.so$/ {
                      print $4,$5,$6}' "$proc/maps" >> "$log.sf-libs" || break
        fi
        sleep 0.2
    done
    python3 -c 'import time; print(time.monotonic_ns())' > "$log.sf-last"
    service_snapshot "$target"
    for name in SurfaceFlinger SurfaceFlingerAIDL; do
        inside service check "$name" | tee -a "$log.sf-services"
    done
    for name in sys.boot_completed bpf.progs_loaded init.svc.netd; do require_empty "$name"; done
    [[ $(cat "$log.target-state") == running && $(grep -c "started service 'surfaceflinger' has pid " "$log") == 1 ]]
    if grep -Eq "Service 'surfaceflinger' .* (received|exited)" "$log"; then return 1; fi
    (( $(cat "$log.sf-last") - $(cat "$log.sf-first") >= 8000000000 ))
    verify_surfaceflinger "$target" "$log.displays"
}

verify_surfaceflinger() {
    local target=$1 proc=/proc/$init/root/proc/$1 host start name
    host=$(awk '$1=="HostPid:"{print $2}' "$log.target-identity")
    start=$(awk '$1=="StartTicks:"{print $2}' "$log.target-identity")
    [[ $(inside getprop init.svc.surfaceflinger) == running ]]
    [[ $(grep -c "started service 'surfaceflinger' has pid " "$log") == 1 ]]
    if grep -Eq "Service 'surfaceflinger' .* (received|exited)" "$log"; then return 1; fi
    [[ $proc/exe -ef /proc/$init/root/system/bin/surfaceflinger ]]
    [[ $(awk '{sub(/^.*\) /, ""); print $20}' "$proc/stat") == "$start" ]]
    awk '/^(CapBnd|CapInh|CapPrm|CapEff|CapAmb):/ && $2 ~ /^0+$/ {++n}
         /^Uid:/ && $2==1000 && $3==1000 && $4==1000 && $5==1000 {uid=1}
         END {exit !(uid && n==5)}' "$proc/status"
    for name in SurfaceFlinger SurfaceFlingerAIDL; do
        grep -Fxq "Service $name: found" "$log.sf-services"
        [[ $(inside dumpsys --pid "$name") == "$target" ]]
    done
    timeout 6 docker exec --user 1000:1000 "$container" /system/bin/cm17-render composer
    python3 -B "$here/diagnostic/metadata_evidence.py" maps "$host" /vendor/lib64/hw/vulkan.pastel.so \
        "$debug/render/vulkan.pastel.so" > "$log.sf-maps"
    inside dumpsys SurfaceFlinger --display-id > "$2"
    grep -Eq '^Display [0-9]+' "$2"
}
