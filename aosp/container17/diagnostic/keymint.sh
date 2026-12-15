# Source only from disposable, offline diagnostics. No persistent keystore data.
keymint_target=android.hardware.security.keymint-service.nonsecure
keymint_names=(
    android.hardware.security.keymint.IKeyMintDevice/default
    android.hardware.security.keymint.IRemotelyProvisionedComponent/default
    android.hardware.security.secureclock.ISecureClock/default
    android.hardware.security.sharedsecret.ISharedSecret/default
)
keystore_names=(
    android.system.keystore2.IKeystoreService/default android.security.apc
    android.security.authorization android.security.maintenance
    android.security.metrics android.security.legacykeystore
)

keymint_mounts() {
    local dir=$1
    local -n opts=$2
    [[ -x $dir/$keymint_target && -s $dir/keymint.rc && -s $dir/manifest.xml ]] || return 1
    opts+=(--mount "type=bind,src=$dir/$keymint_target,dst=/vendor/bin/hw/$keymint_target,readonly"
           --mount "type=bind,src=$dir/manifest.xml,dst=/vendor/etc/vintf/manifest.xml,readonly"
           --mount "type=bind,src=$dir/keymint.rc,dst=/vendor/etc/init/cm17-keymint.rc,readonly")
}

check_registered() {
    local container=$1 audit=$2 uid=$3 name
    shift 3
    for name in "$@"; do
        grep -Fxq "add $name uid=$uid allowed=1" "$audit" || return 1
        timeout 4 docker exec --user 0:0 "$container" /system/bin/service check "$name" |
            grep -Fx "Service $name: found" || return 1
        grep -Fxq "find $name uid=0 allowed=1" "$audit" || return 1
    done
}

keystore_log() {
    # Only these service tags from a fresh test instance. Keep raw logs private.
    timeout 5 docker exec --user 0:0 "$1" /system/bin/logcat -d -b system -b main -v threadtime \
        -s keystore2:D keymint-hal-nonsecure:I vold:W > "$2"
}

check_keystore_descriptors() {
    # A published handle can still fail its first IPC. Check the descriptors used by vold.
    local services=$1
    grep -Fq $'\tandroid.security.maintenance: [android.security.maintenance.IKeystoreMaintenance]' "$services" &&
        grep -Fq $'\tandroid.system.keystore2.IKeystoreService/default: [android.system.keystore2.IKeystoreService]' "$services"
}

check_maintenance() {
    local mode=$1 container=$2 log=$3 client=$4 maintenance=$5 uid name patch
    local service=android.security.maintenance
    patch=$(inside getprop ro.build.version.security_patch)
    [[ $patch =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ && $(inside getprop ro.vendor.build.security_patch) == "$patch" ]]
    [[ -z $(inside getprop apexd.status) ]]
    timeout 4 docker exec --user 2000:2000 "$container" /system/bin/service check "$service" |
        grep -Fx "Service $service: not found"
    grep -Fxq "find $service uid=2000 allowed=0" "$log.binder"
    inside service list > "$log.services"
    grep -Fq $'\tandroid.security.legacykeystore: [android.security.legacykeystore.ILegacyKeystore]' "$log.services"
    if [[ ${6:-none} == active ]]; then
        check_keystore_descriptors "$log.services"
    else
        for name in android.security.apc android.security.authorization android.security.metrics \
                android.system.keystore2.IKeystoreService/default; do
            grep -Fq $'\t'"$name: []" "$log.services"
        done
    fi
    if [[ $mode != offline ]]; then
        grep -Fq $'\tandroid.security.maintenance: []' "$log.services"
        timeout 8 docker exec --user 0:0 "$container" "$client" stock
        [[ -z $(inside getprop keystore.module_hash.sent) ]]
        return
    fi
    grep -Fq $'\tandroid.security.maintenance: [android.security.maintenance.IKeystoreMaintenance]' "$log.services"
    for uid in 1000 1017; do
        timeout 6 docker exec --user "$uid:$uid" "$container" "$client" deny
    done
    timeout 6 docker exec --user 0:0 "$container" "$client" query
    timeout 18 docker exec --user 0:0 "$container" "$client" early
    [[ $(inside getprop keystore.module_hash.sent) == true ]]
    keystore_log "$container" "$log.calls"
    for uid in 1000 1017; do
        grep -Fq "CM17 maintenance uid=$uid early=true allowed=false" "$log.calls"
    done
    grep -Fq 'CM17 maintenance uid=0 early=false allowed=false' "$log.calls"
    grep -Fq 'CM17 maintenance uid=0 early=true allowed=true' "$log.calls"
    check_submission "$log" "$maintenance" "$patch"
}

check_submission() {
    local log=$1 maintenance=$2 patch=$3 digest size
    grep -Fq 'CM17 VINTF default only, StrongBox not declared' "$log.calls"
    if grep -Fq 'add android.security.compat uid=1017 allowed=1' "$log.binder"; then return 1; fi
    grep -Fq 'Call to earlyBootEnded succeeded for security level TRUSTED_ENVIRONMENT' "$log.calls"
    grep -Fq 'kmr_ta: early boot ended' "$log.calls"
    grep -F 'Setting hal_info to ' "$log.calls" | grep -Fq "vendor_patchlevel: ${patch//-/}"
    digest=$(sha256sum "$maintenance/src/maintenance/modules.der" | cut -d' ' -f1)
    size=$(stat -c %s "$maintenance/src/maintenance/modules.der")
    awk -v needle="CM17 module DER bytes=$size sha256=$digest" '
        index($0, needle) { der=NR; ++encodings }
        /Call to setAdditionalAttestationInfo succeeded for security level TRUSTED_ENVIRONMENT/ { hal=NR; ++calls }
        /CM17 module property written/ { prop=NR; ++writes }
        END { exit !(0 < der && der < hal && hal < prop && calls == 1 && writes == 1 && encodings == 1) }
    ' "$log.calls"
    echo "Verified maintenance UID rules, KeyMint and module submission $digest"
}
