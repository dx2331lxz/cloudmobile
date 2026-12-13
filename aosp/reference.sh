#!/usr/bin/env bash
# Build an unmodified Cuttlefish reference in a dedicated workspace.
set -eo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd -P)
lock="$here/android-17.0.0_r2.xml"
target=aosp_cf_x86_64_phone
action=${1:-}
jobs=${JOBS:-4}

fail() { echo "$*" >&2; exit 1; }
[[ $# = 2 && "$jobs" =~ ^[1-9][0-9]*$ ]] ||
    fail "Usage: $0 {sample|sync|build|boot} WORKSPACE  (JOBS defaults to 4)"
case "$action" in
    sample) groups=path:build/make,path:build/release,path:build/soong,path:device/google/cuttlefish ;;
    sync|build|boot)
        [[ $(uname -sm) = "Linux x86_64" ]] || fail "Full reference requires x86_64 Linux"
        groups=default ;;
    *) fail "Unknown action: $action" ;;
esac
python3 "$here/verify.py" lock
mkdir -p -- "$2"
work=$(cd "$2" && pwd -P)
if [[ $action = build || $action = boot ]]; then
    [[ $work != *[[:space:]]* ]] || fail "Use container.sh to mount this workspace at /work"
fi
evidence="$work/evidence"
if [[ ! -f "$work/.cloudmobile-groups" ]]; then
    [[ $action = sample || $action = sync ]] || fail "Run sync first"
    [[ -z $(ls -A "$work") ]] || fail "Choose an empty workspace"
    printf '%s\n' "$groups" > "$work/.cloudmobile-groups"
fi
[[ $(cat "$work/.cloudmobile-groups") = "$groups" ]] || fail "Use separate sample and full workspaces"
mkdir -p "$work/src" "$evidence"
cd "$work/src"

if [[ ! -f .repo/manifest.xml ]]; then
    [[ $action = sample || $action = sync ]] || fail "Run sync first"
    if [[ $action = sync ]]; then
        df -h .
        free -h
        (( $(df -Pk . | awk 'END {print $4}') >= 390625000 )) ||
            fail "A fresh AOSP workspace needs at least 400 GB free"
    fi
    repo init --standalone-manifest -u "file://$lock" --repo-rev=v2.74.1 \
        --depth=1 --platform=none -g "$groups" --no-clone-bundle
fi
repo_bin="$PWD/.repo/repo/repo"
cmp "$lock" .repo/manifests/default.xml || fail "Workspace lock changed"
[[ ! -e .repo/local_manifests ]] || fail "Remove local overrides from the reference build"
[[ $(git -C .repo/repo rev-parse HEAD) = 83eb32ef8758d5f89bdc7237b7513e40cadd1409 ]] ||
    fail "Unexpected repo version"

if [[ $action = sample || $action = sync ]]; then
    rm -f "$evidence/sync.complete"
    "$repo_bin" version > "$evidence/repo.txt"
    "$repo_bin" sync -c -j"$jobs" --no-tags --no-clone-bundle --optimized-fetch --fail-fast 2>&1 | tee "$evidence/sync.log"
fi
export_path="$evidence/manifest.xml"
if [[ $action = build || $action = boot ]]; then export_path="$evidence/$action-manifest.xml"; fi
"$repo_bin" manifest -r -o "$export_path"
args=()
if [[ $action = sample ]]; then args+=(--sample); fi
python3 "$here/verify.py" manifest "$export_path" "${args[@]}"
"$repo_bin" forall -e -j"$jobs" -c '
    changes=$(git status --porcelain) || exit 1
    if [ -n "$changes" ]; then echo "Dirty source: $REPO_PATH"; exit 1; fi'
if [[ $action = sample || $action = sync ]]; then
    grep -Fx 'BUILD_ID=CP4A.261205.010' build/make/core/build_id.mk
    grep -F 'aosp_cf_x86_64_phone:' device/google/cuttlefish/AndroidProducts.mk
    grep -F 'string_value: "37.2"' build/release/flag_values/cp4a/RELEASE_PLATFORM_SDK_VERSION_FULL.textproto
    grep -F 'string_value: "2026-12-05"' build/release/flag_values/cp4a/RELEASE_PLATFORM_SECURITY_PATCH.textproto
    date -u +%FT%TZ > "$evidence/sync.complete"
    exit 0
fi
cmp "$evidence/manifest.xml" "$export_path" || fail "Checkout differs from host sync"

unset OUT_DIR_COMMON_BASE ANDROID_BUILD_TOP TARGET_PRODUCT TARGET_RELEASE TARGET_BUILD_VARIANT
export OUT_DIR="$PWD/out"
export ANDROID_PRODUCT_OUT="$OUT_DIR/target/product/vsoc_x86_64"
export ANDROID_HOST_OUT="$OUT_DIR/host/linux-x86"
if [[ $action = build ]]; then
    rm -f "$evidence/images.sha256"
    source build/envsetup.sh || fail "envsetup failed"
    lunch "$target" cp4a userdebug || fail "lunch failed"
    [[ "$TARGET_PRODUCT-$TARGET_RELEASE-$TARGET_BUILD_VARIANT" = "$target-cp4a-userdebug" ]] ||
        fail "Unexpected lunch target"
    if [[ ${LOW_MEMORY_BUILD:-0} = 1 ]]; then
        [[ "$work" = /work && -x /opt/aosp/soong-toybox.sh ]] || fail "Use container.sh for LOW_MEMORY_BUILD"
        # Siso reads the last -f argument. Include the live generated graph
        # unchanged and use a wrapper only for the bootstrap tool's env -i.
        mkdir -p "$OUT_DIR/soong"
        printf '%s\n' 'include out/soong/bootstrap.ninja' \
            'g.bootstrap.toybox = /opt/aosp/soong-toybox.sh' > "$OUT_DIR/soong/limited.ninja"
        export SOONG_UI_NINJA_ARGS="-f $OUT_DIR/soong/limited.ninja"
        export SOONG_INCREMENTAL_ANALYSIS=false
    fi
    {
        uname -smr
        cat /etc/os-release
        free -h
        df -h .
        grep '^Cpus_allowed_list:' /proc/self/status
        echo "LOW_MEMORY_BUILD=${LOW_MEMORY_BUILD:-0}"
        echo "lunch ANDROID_JAVA_HOME=$ANDROID_JAVA_HOME"
        "$ANDROID_JAVA_HOME/bin/java" -version
        prebuilts/clang/host/linux-x86/clang-r596125/bin/clang --version
        echo "lunch $target cp4a userdebug"
        echo "m -j$jobs"
    } > "$evidence/build-env.txt" 2>&1
    if command -v dpkg-query >/dev/null; then dpkg-query -W > "$evidence/packages.txt"; fi
    m -j"$jobs" 2>&1 | tee "$evidence/build.log"
    soong_java=$(python3 -c 'import json, sys
with open(sys.argv[1]) as f:
    print(json.load(f)["entries"]["ANDROID_JAVA_HOME"])' "$OUT_DIR/soong/soong.environment.available")
    [[ "$soong_java" = prebuilts/jdk/jdk25/linux-x86 ]] || fail "Unexpected Soong JDK: $soong_java"
    {
        echo "Soong ANDROID_JAVA_HOME=$soong_java"
        "$soong_java/bin/java" -version
    } >> "$evidence/build-env.txt" 2>&1
    cd "$ANDROID_PRODUCT_OUT"
    for img in boot.img super.img userdata.img; do [[ -s $img ]] || fail "Missing $img"; done
    cp "build_fingerprint-$target.txt" "$evidence/fingerprint.txt"
    for tool in adb assemble_cvd run_cvd stop_cvd; do
        [[ -x "$ANDROID_HOST_OUT/bin/$tool" ]] || fail "Missing host tool: $tool"
    done
    sha256sum ./*.img "build_fingerprint-$target.txt" > "$evidence/images.sha256.tmp"
    mv "$evidence/images.sha256.tmp" "$evidence/images.sha256"
    exit 0
fi

[[ -r /dev/kvm && -w /dev/kvm ]] || fail "KVM is unavailable"
(cd "$ANDROID_PRODUCT_OUT" && sha256sum -c "$evidence/images.sha256")
cmp "$ANDROID_PRODUCT_OUT/build_fingerprint-$target.txt" "$evidence/fingerprint.txt"
export PATH="$ANDROID_HOST_OUT/bin:$PATH"
for tool in adb assemble_cvd run_cvd stop_cvd; do
    [[ -x "$ANDROID_HOST_OUT/bin/$tool" ]] || fail "Missing host tool: $tool"
done
# Only use a fresh instance on an isolated host. Never select an implicit adb device.
export HOME
HOME=$(mktemp -d "$work/boot.XXXXXXXX")
cd "$HOME"
echo "Boot evidence: $HOME"
export CUTTLEFISH_INSTANCE=1
serial=127.0.0.1:6520
if (echo > /dev/tcp/127.0.0.1/6520) 2>/dev/null; then fail "ADB port 6520 already occupied"; fi
# On this branch launch_cvd redirects to the separately installed /usr/bin/cvd.
# Use the same AOSP assembly and per-instance runner directly for one offline VM.
timeout 300 assemble_cvd --vm_manager=crosvm --vhost_user_vsock=true \
    --enable_tap_devices=false --enable_wifi=false --daemon=true --start_webrtc=false \
    --gpu_mode=guest_swiftshader --system_image_dir="$ANDROID_PRODUCT_OUT" \
    </dev/null > assembly.txt 2> >(tee launch.log >&2)
CUTTLEFISH_CONFIG_FILE=$(grep '/cuttlefish_config.json$' assembly.txt | tail -1)
export CUTTLEFISH_CONFIG_FILE
[[ -s "$CUTTLEFISH_CONFIG_FILE" && $CUTTLEFISH_CONFIG_FILE = "$HOME/"* ]] || fail "Missing local CVD config"
instance=$(python3 -c 'import json, sys
with open(sys.argv[1]) as f:
    instances = json.load(f)["instances"]
if set(instances) != {"1"}:
    sys.exit("Expected instance 1 only")
print(instances["1"]["instance_dir"])' "$CUTTLEFISH_CONFIG_FILE")
[[ -d "$instance" && $instance = "$HOME/"* ]] || fail "Missing local CVD instance"
trap 'timeout 60 stop_cvd > "$HOME/stop.log" 2>&1 || echo "Check $HOME/stop.log" >&2' EXIT
(cd "$instance" && timeout 600 run_cvd </dev/null) 2>&1 | tee -a launch.log
for attempt in {1..15}; do
    timeout 5 adb connect "$serial" >> adb.log 2>&1 || true
    if [[ $(timeout 5 adb -s "$serial" get-state 2>> adb.log) = device ]]; then break; fi
    sleep 2
done
timeout 300 adb -s "$serial" wait-for-device shell 'until [ "$(getprop sys.boot_completed)" = 1 ]; do sleep 2; done' ||
    { timeout 30 adb -s "$serial" logcat -b all -d > logcat.txt || true; fail "Boot timeout"; }
adb -s "$serial" shell getprop > getprop.txt
adb -s "$serial" logcat -b all -d > logcat.txt
adb -s "$serial" shell 'uname -a; getconf PAGE_SIZE; getenforce; cat /proc/mounts' > system.txt
adb -s "$serial" shell dumpsys SurfaceFlinger > surfaceflinger.txt
python3 "$here/verify.py" boot getprop.txt "$evidence/fingerprint.txt" | tee verification.txt
