#!/bin/bash
# Add the boot services to a verified, never-started local runtime. No network build.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
export DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
[[ $# == 1 && $1 == sha256:* && $(docker image inspect -f '{{.Id}} {{.Os}}/{{.Architecture}} {{.RootFS.Layers}}' "$1") == "$1 linux/amd64 [sha256:3c7495cd6a6df746e07a0b676189be1d88d07ebe83b44a236446cedc650308c9]" ]]
ct=$(docker create --pull never --network none --pids-limit 32 --memory 1g --cpus 1 \
    --cap-drop ALL --security-opt no-new-privileges --label cloudmobile.profile=desktop17-offline \
    --health-cmd '/system/bin/sh /system/etc/cm17/live.sh' --health-interval 15s \
    --health-timeout 8s --health-start-period 180s --health-retries 2 \
    --entrypoint /init "$1" second_stage)
trap 'docker rm -v "$ct" >/dev/null' EXIT
[[ $(docker inspect -f '{{.State.Status}}' "$ct") == created ]]
tar --owner=0 --group=0 --mode=0644 -cf - \
    --transform='s|^desktop.rc$|init/cm17-desktop.rc|' \
    --transform='s|^\(.*\.sh\)$|cm17/\1|' \
    desktop.rc boot.sh live.sh health.sh welcome.sh -C ../diagnostic/nas app_mirrors.sh |
    docker cp - "$ct:/system/etc/"
image=$(docker commit "$ct")
[[ $(docker image inspect -f '{{json .Config.Entrypoint}} {{json .Config.Cmd}} {{.Config.Healthcheck.Interval}}' "$image") == '["/init"] ["second_stage"] 15s' ]]
echo "$image"
