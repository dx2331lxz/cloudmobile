#!/bin/bash
# Create a private, offline Docker archive and its matching NAS launcher.
set -euo pipefail
umask 077
export DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
[[ $# == 2 && $1 =~ ^sha256:[0-9a-f]{64}$ ]] ||
    { echo 'Usage: bash bundle.sh IMAGE_ID NEW_DIRECTORY' >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd -P)
image=$1
profile=$(docker image inspect -f '{{.Id}} {{index .Config.Labels "cloudmobile.profile"}}' "$image")
[[ $profile == "$image desktop17-offline" ]]
mkdir -m 0700 -- "$2"
cd -- "$2"
mkdir -p container17/{desktop,diagnostic}
cp "$here/../../verify.py" .
cp "$here/run.sh" "$here/evidence.py" "$here/product.fingerprint" container17/desktop/
cp "$here/../diagnostic/"{nas_profile,nas_vmap}.py container17/diagnostic/
echo "$image" >image.id
docker image save "$image" | gzip -1 >android17-desktop.tar.gz.partial
gzip -t android17-desktop.tar.gz.partial
mv android17-desktop.tar.gz.partial android17-desktop.tar.gz
sha256sum android17-desktop.tar.gz >image.sha256
cat >start.sh <<'START'
#!/bin/bash
set -euo pipefail
umask 077
export DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
cd "$(dirname "$0")"
[[ $(stat -c %u:%a .) == "$(id -u):700" ]]
sha256sum --quiet -c launcher.sha256
image=$(cat image.id)
[[ $image =~ ^sha256:[0-9a-f]{64}$ ]]
if ! docker image inspect "$image" >/dev/null 2>&1; then
    sha256sum -c image.sha256
    docker image load --input android17-desktop.tar.gz
fi
exec bash container17/desktop/run.sh "$image" "$@"
START
chmod 0700 start.sh
sha256sum image.id image.sha256 start.sh verify.py container17/desktop/* container17/diagnostic/*.py >launcher.sha256
echo "Bundle ready in $PWD"
cat image.id image.sha256
