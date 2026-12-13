#!/usr/bin/env bash
# One pass over two independent source, output and boot directories, in order.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd -P)
[[ $# = 1 ]] || { echo "Usage: $0 BASE_DIRECTORY" >&2; exit 1; }
mkdir -p "$1"
base=$(cd "$1" && pwd -P)
exec 9>"$base/.stage1.lock"
flock -n 9 || { echo "Stage 1 is already running" >&2; exit 1; }
step() {
    printf '%s %s\n' "$(date -Is)" "$*" | tee "$base/stage1.status"
}
phase=preflight
trap 'rc=$?; if (( rc != 0 )); then step "failed: $phase (exit $rc)"; fi' EXIT
step "$phase"
BUILDER_IMAGE=$(docker image inspect "${BUILDER_IMAGE:-cloudmobile/aosp-build:17-r2}" --format '{{.Id}}')
export BUILDER_IMAGE
if [[ "$base/reference-a" -ef "$base/reference-b" || -L "$base/reference-a" || -L "$base/reference-b" ]]; then
    echo 'Two independent workspace directories are required' >&2
    exit 1
fi
"$here/container.sh" probe
for name in reference-a reference-b; do
    work="$base/$name"
    phase="$name sync"
    step "$phase"
    # A completed host sync already produced this export. The build independently
    # re-exports every HEAD and checks for dirty trees before invoking lunch.
    if [[ ! -s "$work/evidence/sync.complete" || ! -s "$work/evidence/manifest.xml" ]]; then
        JOBS=${SYNC_JOBS:-1} ionice -c 3 "$here/reference.sh" sync "$work"
    fi
    python3 "$here/verify.py" manifest "$work/evidence/manifest.xml"
    phase="$name build"
    step "$phase"
    "$here/container.sh" build "$work"
    phase="$name boot"
    step "$phase"
    "$here/container.sh" boot "$work"
    cmp "$work/evidence/build-image.txt" "$work/evidence/boot-image.txt"
done
phase=compare
step "$phase"
cmp "$base/reference-a/evidence/manifest.xml" "$base/reference-b/evidence/manifest.xml"
cmp "$base/reference-a/evidence/build-image.txt" "$base/reference-b/evidence/build-image.txt"
step "passed: two independent Android 17 QPR2 builds and boots"
