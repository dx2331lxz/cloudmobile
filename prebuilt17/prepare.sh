#!/usr/bin/env bash
# Install the pinned Linux x86_64 Android SDK archives in an isolated workspace.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd -P)
lock="$here/downloads.lock"
[[ $(uname -sm) = "Linux x86_64" ]] || { echo "Requires Linux x86_64" >&2; exit 1; }
cd "${ANDROID17_DIR:?set ANDROID17_DIR to the dedicated SSD directory}"
exec 9>.prepare.lock
flock -n 9 || { echo "Preparation is in progress" >&2; exit 1; }
mkdir -p downloads evidence
if [[ -e sdk ]]; then
    cmp "$lock" sdk/downloads.lock && (cd sdk && sha256sum -c installed.sha256) || {
        echo "Existing SDK differs. Use a fresh workspace." >&2
        exit 1
    }
    exit 0
fi
stage=$(mktemp -d "$PWD/.sdk.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
while read -r digest url; do
    name=${url##*/}
    file=downloads/$name
    if [[ ! -f $file ]]; then
        curl --fail --location --proto '=https' --retry 3 --connect-timeout 15 \
            --speed-time 90 --speed-limit 8192 --continue-at - --output "$file.part" \
            "https://dl.google.com/android/repository/$url"
        if ! printf '%s  %s\n' "$digest" "$file.part" | sha256sum -c -; then
            mv "$file.part" "$file.rejected.$(date +%s)"
            exit 1
        fi
        mv "$file.part" "$file"
    else
        printf '%s  %s\n' "$digest" "$file" | sha256sum -c -
    fi
    dest=$stage
    case "$url" in
        sys-img/*) dest="$stage/system-images/android-37.2/google_apis_ps16k" ;;
    esac
    mkdir -p "$dest"
    unzip -q "$file" -d "$dest"
done < "$lock"
cp "$lock" "$stage/downloads.lock"
(
    cd "$stage"
    test -x emulator/emulator && test -x platform-tools/adb
    test -s system-images/android-37.2/google_apis_ps16k/x86_64/system.img
    find . -type f ! -name installed.sha256 -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > installed.sha256
)
mv -T "$stage" sdk
trap - EXIT
