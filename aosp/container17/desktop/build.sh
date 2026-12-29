#!/bin/bash
# Add the boot services to a verified, never-started local runtime. No network build.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
export DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
[[ $# == 1 && $1 =~ ^sha256:[0-9a-f]{64}$ ]]
runtime=$1
base=$(docker image inspect -f '{{.Id}} {{.Os}}/{{.Architecture}} {{.RootFS.Layers}}' "$runtime")
[[ $base == "$runtime linux/amd64 [sha256:3c7495cd6a6df746e07a0b676189be1d88d07ebe83b44a236446cedc650308c9]" ]]
name=cm17-assemble-$(cat /proc/sys/kernel/random/uuid)
ct=
cleanup() {
    local status=$? found state
    trap - EXIT
    trap '' HUP INT TERM
    found=$(docker ps -aq --no-trunc --filter "name=^/$name$") || exit 1
    if [[ -n $found || -n $ct ]]; then
        [[ $found =~ ^[0-9a-f]{64}$ && ( -z $ct || $found == "$ct" ) ]] || exit 1
        state=$(docker inspect -f '{{.Name}} {{.Image}} {{.State.Status}} {{index .Config.Labels "cloudmobile.profile"}}' "$found") || exit 1
        [[ $state == "/$name $runtime created desktop17-offline" ]] || exit 1
        docker rm -v "$found" >/dev/null || exit 1
    fi
    exit "$status"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT TERM
echo "Assembling in $name" >&2
ct=$(docker create --name "$name" --pull never --network none --pids-limit 32 --memory 1g --cpus 1 \
    --cap-drop ALL --security-opt no-new-privileges --label cloudmobile.profile=desktop17-offline \
    --health-cmd '/system/bin/sh /system/etc/cm17/live.sh' --health-interval 15s \
    --health-timeout 8s --health-start-period 180s --health-retries 2 \
    --entrypoint /init "$1" second_stage)
[[ $ct =~ ^[0-9a-f]{64}$ ]]
state=$(docker inspect -f '{{.State.Status}}' "$ct")
[[ $state == created ]]
tar --owner=0 --group=0 --mode=0644 -cf - \
    --transform='s|^desktop.rc$|init/cm17-desktop.rc|' \
    --transform='s|^\(.*\.sh\)$|cm17/\1|' \
    desktop.rc boot.sh live.sh health.sh welcome.sh -C ../diagnostic/nas app_mirrors.sh |
    docker cp - "$ct:/system/etc/"
bash install_zygote.sh "$ct"
image=$(docker commit "$ct")
config=$(docker image inspect -f '{{json .Config.Entrypoint}} {{json .Config.Cmd}} {{.Config.Healthcheck.Interval}}' "$image")
[[ $config == '["/init"] ["second_stage"] 15s' ]]
echo "$image"
