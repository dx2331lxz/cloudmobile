#!/usr/bin/env bash
# Run after the host-side sync. No external network, host ports or Docker socket.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd -P)
action=${1:-}
case "$action" in
    build|boot|probe) ;;
    *) echo "Usage: $0 probe | {build|boot} WORKSPACE" >&2; exit 1 ;;
esac
image=$(docker image inspect "${BUILDER_IMAGE:-cloudmobile/aosp-build:17-r2}" --format '{{.Id}}')
user="$(id -u):$(id -g)"
common=(--rm --pull=never --security-opt no-new-privileges --cap-drop ALL)
options=(--init --user "$user" --cpus 4 --pids-limit 4096 --shm-size 1g)
if [[ $action != probe ]]; then
    work=$(cd "${2:?missing workspace}" && pwd -P)
    [[ -f "$work/.cloudmobile-groups" && $(cat "$work/.cloudmobile-groups") = default ]] ||
        { echo "Run reference.sh sync first" >&2; exit 1; }
    if [[ -n ${WORKSPACE_GID:-} ]]; then
        # Some storage mounts also check the caller's supplementary group.
        [[ $WORKSPACE_GID =~ ^[0-9]+$ && " $(id -G) " == *" $WORKSPACE_GID "* ]] ||
            { echo "WORKSPACE_GID must be one of your existing groups" >&2; exit 1; }
        options+=(--group-add "$WORKSPACE_GID")
    fi
    printf '%s\n' "$image" > "$work/evidence/$action-image.txt"
    options+=(-e JOBS="${JOBS:-2}" --mount "type=bind,src=$here,dst=/opt/aosp,readonly"
              --mount "type=bind,src=$work,dst=/work")
fi
if [[ $action = build ]]; then
    options+=(--network none --memory 20g --memory-swap 20g -e GOMEMLIMIT=12GiB -e GOMAXPROCS=4)
    if [[ -n ${BUILD_CPUSET:-} ]]; then options+=(--cpuset-cpus "$BUILD_CPUSET"); fi
    if [[ ${LOW_MEMORY_BUILD:-0} = 1 ]]; then options+=(-e LOW_MEMORY_BUILD=1); fi
    exec docker run "${common[@]}" "${options[@]}" "$image" /opt/aosp/reference.sh build /work
fi

for dev in /dev/kvm /dev/net/tun; do
    [[ -c "$dev" ]] || { echo "Missing $dev" >&2; exit 1; }
    options+=(--device "$dev:$dev:rw")
done
# Android 17 run_cvd checks three TAPs even when crosvm does not use them.
# Create them in an isolated namespace. Only the short-lived ip process has
# NET_ADMIN. It has no access to the workspace, KVM or the host network.
helper=(--read-only --cpus 0.5 --memory 96m --memory-swap 96m --pids-limit 32)
net=$(docker run -d "${common[@]}" "${helper[@]}" --user "$user" --network none "$image" sleep 2h)
trap 'docker stop -t 2 "$net" >/dev/null || true' EXIT
docker run "${common[@]}" "${helper[@]}" --user 0:0 --network "container:$net" \
    --cap-add NET_ADMIN --device /dev/net/tun:/dev/net/tun:rw "$image" sh -ec '
    for tap in cvd-mtap-01 cvd-etap-01 cvd-wtap-01; do
        ip tuntap add dev "$tap" mode tap user "$1" vnet_hdr
    done' sh "$(id -u)"
options+=(--network "container:$net" --memory 10g --memory-swap 10g
          --group-add "$(stat -c %g /dev/kvm)" --group-add cvdnetwork)
if [[ $action = probe ]]; then
    docker run "${common[@]}" "${options[@]}" "$image" python3 -c '
import fcntl, grp, os, struct, subprocess
subprocess.run(["/usr/lib/cuttlefish-common/bin/capability_query.py", "qemu_cli"], check=True)
if grp.getgrnam("cvdnetwork").gr_gid not in os.getgroups():
    raise SystemExit("Missing container cvdnetwork group")
for tap in (b"cvd-mtap-01", b"cvd-etap-01", b"cvd-wtap-01"):
    with open("/dev/net/tun", "rb+", buffering=0) as tun:
        fcntl.ioctl(tun, 0x400454ca, struct.pack("16sH22x", tap, 0x5002))
print("Opened all three isolated TAP interfaces", flush=True)
with open("/dev/kvm", "rb+", buffering=0) as kvm:
    print("KVM API", fcntl.ioctl(kvm, 0xAE00), flush=True)
    os.close(fcntl.ioctl(kvm, 0xAE01, 0))
    print("Created and closed a test VM", flush=True)
'
else
    docker run "${common[@]}" "${options[@]}" "$image" /opt/aosp/reference.sh boot /work
fi
