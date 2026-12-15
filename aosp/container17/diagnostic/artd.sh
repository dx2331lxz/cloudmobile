# Ordinary lazy ART service only. Both tests use the same pinned r2 binary.
prepare_artd() {
    local module=$apex/com.android.art dir=$debug/artd
    if [[ $joint_netd == true ]]; then dir=$debug/joint-netd; fi
    [[ $manager_binary == "$dir/servicemanager" && ! -L $module && ! -L $module/etc ]]
    [[ -x $module/bin/artd && ! -L $module/bin/artd ]]
    python3 -B "$here/diagnostic/artd.py" --prepare "$module/etc/init.rc" "$work/artd.rc"
    sha256sum "$module/etc/init.rc" "$module/bin/artd" "$work/artd.rc" "$manager_binary" > "$log.art-inputs"
    # The verified keystore2 fixture rejects nested mounts below /apex. Keep a single
    # read-only mount, preserve metadata, and edit an independent copy of the one file.
    local copy=$work/apex/com.android.art/etc/init.rc
    [[ ! -e $work/apex && ! -L $work/apex ]]
    cp -a --reflink=auto "$apex" "$work/apex"
    [[ ! -L $copy && ! $copy -ef $module/etc/init.rc && $(stat -c %h "$copy") == 1 ]]
    cmp "$copy" "$module/etc/init.rc"
    cat "$work/artd.rc" > "$copy"
    cmp "$copy" "$work/artd.rc"
    LC_ALL=C diff -qr --no-dereference "$apex" "$work/apex" > "$log.art-diff" || [[ $? == 1 ]]
    [[ $(cat "$log.art-diff") == "Files $module/etc/init.rc and $copy differ" ]]
    apex=$work/apex
    if [[ $variant == artd ]]; then
        [[ -x $dir/cm17-artd && ! -L $dir/cm17-artd ]]
        options+=(--name "lxz_cm17_artd_${work##*.}"
                  --mount "type=bind,src=$dir/cm17-artd,dst=/system/bin/cm17-artd,readonly")
        sha256sum "$dir/cm17-artd" >> "$log.art-inputs"
    fi
}

watch_artd() {
    local root=/proc/$init/root end=$((SECONDS + 4))
    [[ $root/system/bin/servicemanager -ef $manager_binary ]]
    cmp "$root/apex/com.android.art/etc/init.rc" "$work/artd.rc"
    [[ $root/apex/com.android.art/bin/artd -ef $apex/com.android.art/bin/artd ]]
    sha256sum --quiet -c "$log.art-inputs"
    awk '$5=="/apex" && $6 ~ /^ro,/ {++base; print $5,$6}
         $5 ~ /^\/apex\// {bad=1}
         END {exit !(base==1 && !bad)}' "/proc/$init/mountinfo" > "$log.art-mounts"
    if grep -Fq "started service 'artd' " "$log"; then return 1; fi
    python3 -B "$here/diagnostic/observe_service.py" "$init" artd > "$log.art-identity" &
    art_watcher=$!
    until grep -Fxq ready "$log.art-identity"; do
        (( SECONDS < end )) || return 1
        sleep 0.02
    done
}

verify_artd() {
    local client=$1 identity=$log.art-identity target field
    target=$(awk '$1=="Pid:" {print $2}' "$identity")
    [[ $target =~ ^[1-9][0-9]+$ && $client =~ ^[1-9][0-9]+$ && $target != "$client" ]]
    grep -Eq "^Uid:([[:space:]]+1082){4}$" "$identity"
    grep -Eq "^Gid:([[:space:]]+1082){4}$" "$identity"
    grep -Fxq 'NoNewPrivs: 1' "$identity"
    for field in CapEff CapPrm CapBnd CapInh CapAmb; do
        grep -Fxq "$field: 000000000000000b" "$identity"
    done
    [[ $(grep -c "started service 'artd' has pid " "$log") == 1 ]]
    grep -Eq "started service 'artd' has pid $target$" "$log"
    # A lazy server also goes through canAdd for callback registration and unregistration.
    grep -Fxq "caller add artd uid=1082 pid=$target allowed=1" "$log.binder"
    grep -Fxq "caller find artd uid=1000 pid=$client allowed=1" "$log.binder"
    if grep -E "cannot set capabilities for artd|started service '(artd_pre_reboot|dexopt_chroot_setup)'|Service 'artd' .* (received|exited with status [1-9])" "$log"; then
        return 1
    fi
    sha256sum --quiet -c "$log.art-inputs"
    echo "Verified stock artd PID $target UID 1082 capabilities 0xb and client PID $client"
}

probe_artd() {
    local init art_watcher client end
    init=$(docker inspect -f '{{.State.Pid}}' "$container")
    [[ /proc/$init/root/system/bin/cm17-artd -ef $debug/artd/cm17-artd ]]
    check_service_bound artd "$(awk '/^CapBnd:/ {print $2}' "/proc/$init/status")"
    watch_artd
    end=$((SECONDS + 8))
    {
        until grep -Eq '^IArtd remote client=[0-9]+ sample=1 isAlive=1$' "$log.art-client"; do
            (( SECONDS < end )) || return 1
            sleep 0.03
        done
        inside dumpsys --pid artd > "$log.art-owner"
        [[ $(inside getprop init.svc.artd) == running ]]
        printf y
    } | timeout 10 docker exec -i --user 1000:1000 "$container" /system/bin/cm17-artd > "$log.art-client"
    wait "$art_watcher"
    client=$(sed -n 's/^IArtd remote client=\([0-9]*\) sample=1 isAlive=1$/\1/p' "$log.art-client")
    grep -Fxq "IArtd remote client=$client sample=2 isAlive=1" "$log.art-client"
    [[ $(cat "$log.art-owner") == "$(awk '$1=="Pid:" {print $2}' "$log.art-identity")" ]]
    verify_artd "$client"
    cat "$log.art-client"
    require_empty sys.boot_completed
    [[ -z $(inside pidof system_server || true) ]]
}

wait_dexopt() {
    local child=$1 end=$((SECONDS + 120)) root=/proc/$init/root
    while (( SECONDS < end )); do
        if [[ ! -d $root/proc/$child ]] || grep -Eq "Service 'zygote(_secondary)?' .* (received|exited)" "$log"; then
            return 1
        fi
        inside logcat -d -b main -b system -b crash -v threadtime --pid="$child" \
            -s SystemServerTiming:V SystemServer:V ArtService:V PackageManager:V AndroidRuntime:E \
            > "$log.art-progress" || return 1
        if grep -Eq 'BOOT FAILURE update packages|FATAL EXCEPTION IN SYSTEM PROCESS' "$log.art-progress"; then
            return 1
        fi
        if grep -Eq " +$child +$child [VDI] SystemServerTiming: PerformFstrimIfNeeded$" "$log.art-progress"; then
            return 0
        fi
        echo "Waiting for dexopt, file results=$(grep -c 'Dexopt result:' "$log.art-progress" || true)"
        sleep 1
    done
    echo "No post-dexopt milestone within the observation window" >&2
    return 1
}
