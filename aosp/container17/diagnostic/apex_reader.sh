# Explicit reader fixture only. Start only after validating the private mount.
prepare_apex_reader() {
    local reader=$debug/reader/apex-reader
    [[ -x $reader && ! -L $reader && $pair_platform == true ]]
    options+=(--mount "type=bind,src=$reader,dst=/system/bin/cm17-apex,readonly")
    cat > "$work/init/cm17-apex.rc" <<'RC'
service cm17-apex /system/bin/cm17-apex serve
    user root
    group system
    capabilities
    disabled
    oneshot
RC
    chmod 0644 "$work/init/cm17-apex.rc"
}

check_apex_reader() {
    local root=/proc/$init/root reader=$debug/reader end id pid
    [[ $root/system/bin/cm17-apex -ef $reader/apex-reader ]]
    awk '$5=="/apex" && $6 ~ /^ro,/ {++n} END {exit n!=1}' "/proc/$init/mountinfo"
    cmp "$root/apex/apex-info-list.xml" "$reader/apex-info-list.xml"
    cmp "$root/system/lib64/apex_aidl_interface-cpp.so" "$product/system/lib64/apex_aidl_interface-cpp.so"
    awk -v root="$root/apex/" '
         NF != 2 || $1 !~ /^com\.[A-Za-z0-9_.-]+$/ || seen[$1]++ || length($2)!=64 {exit 1}
         {print $2 "  " root $1 "/apex_manifest.pb"}
         END {if(NR!=40)exit 1}' "$reader/manifests.txt" | sha256sum --quiet -c -
    sha256sum "$reader"/{apex-reader,manifests.txt,apex-info-list.xml} >> "$log.inputs"
    require_empty apexd.status
    inside service check apexservice | grep -Fx 'Service apexservice: not found'
    inside setprop ctl.start cm17-apex
    end=$((SECONDS + 6))
    until inside service check apexservice | grep -Fxq 'Service apexservice: found'; do
        if (( SECONDS >= end )); then
            inside logcat -d -b main -b crash -v threadtime -s cm17-apex:V linker:V > "$log.reader-error"
            return 1
        fi
        sleep 0.1
    done
    pid=$(inside pidof cm17-apex)
    [[ $pid =~ ^[1-9][0-9]*$ && $root/proc/$pid/exe -ef $reader/apex-reader ]]
    awk '/^Uid:/ && $2==0 && $3==0 {uid=1}
         /^CapEff:/ && $2 ~ /^0+$/ {caps=1}
         END {exit !(uid && caps)}' "$root/proc/$pid/status"
    for id in 0 1017 2000 10000 1000; do
        timeout 5 docker exec --user "$id:1000" "$container" /system/bin/cm17-apex check |
            tee -a "$log.reader-check"
    done
    [[ $(inside getprop init.svc.cm17-apex) == running && $(inside pidof cm17-apex) == "$pid" ]]
    require_empty apexd.status
}
