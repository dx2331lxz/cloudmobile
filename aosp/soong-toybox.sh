#!/bin/sh
# Only used by the bootstrap Ninja file. Blueprint runs soong_build under
# "env -i", which discards memory settings inherited from the container.
set -eu
toybox=/work/src/prebuilts/build-tools/linux-x86/bin/toybox
if [ "${1-}" = env ] && [ "${2-}" = -i ] &&
   [ "${3-}" = /work/src/out/host/linux-x86/bin/soong_build ]; then
    shift 2
    exec "$toybox" env -i GOMEMLIMIT=14GiB GOGC=50 "$@"
fi
exec "$toybox" "$@"
