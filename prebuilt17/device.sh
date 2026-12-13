#!/usr/bin/env bash
# Usage: ANDROID17_DIR=/path/to/prebuilt17 ./device.sh up -d --wait
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd -P)
export RUN_UID RUN_GID KVM_GID STORAGE_GID ANDROID17_DIR ROOT_DIR
ROOT_DIR=$(cd "$here/.." && pwd -P)
RUN_UID=$(id -u)
RUN_GID=$(id -g)
KVM_GID=$(stat -c %g /dev/kvm)
STORAGE_GID=${WORKSPACE_GID:-$RUN_GID}
[[ "$STORAGE_GID" =~ ^[0-9]+$ && " $(id -G) " = *" $STORAGE_GID "* ]] || exit 1
ANDROID17_DIR=$(cd "${ANDROID17_DIR:?set ANDROID17_DIR to the dedicated SSD directory}" && pwd -P)
if [[ ${1:-} = up ]]; then
    test -s "$ANDROID17_DIR/sdk/system-images/android-37.2/google_apis_ps16k/x86_64/system.img"
    mkdir -p "$ANDROID17_DIR/state" "$ANDROID17_DIR/state/tmp"
    chmod 700 "$ANDROID17_DIR/state" "$ANDROID17_DIR/state/tmp"
    sed 's/CloudMobile · ReDroid/CloudMobile · Android 17/g; s/ReDroid 的 Android 容器/Android 17 虚拟机/g; s/容器中 Android 状态/Android 虚拟机状态/g' \
        "$ROOT_DIR/console/index.html" > "$ANDROID17_DIR/index.html"
    sed 's/ReDroid/Android Emulator/g' "$ROOT_DIR/console/main.py" > "$ANDROID17_DIR/main.py"
    chmod 600 "$ANDROID17_DIR/main.py"
fi
exec docker compose -p cloudmobile-android17 -f "$here/compose.yaml" "$@"
