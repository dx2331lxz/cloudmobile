# Use the local Debian 13 Python image when available. Keep the host package set intact.
ARG BASE=python:3.11-slim-trixie
FROM ${BASE}
ARG MIRROR=https://deb.debian.org
ARG BUILD_UID=1000
ARG BUILD_GID=1000
RUN set -eu; \
    sed -i "s|http://deb.debian.org|$MIRROR|g" /etc/apt/sources.list.d/debian.sources; \
    apt-get -o Acquire::Retries=3 update; \
    DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=3 install -y --no-install-recommends \
      bc bison build-essential ca-certificates curl file flex fontconfig gawk git gnupg gperf \
      libc6-dev-i386 lib32z1-dev libelf-dev libgl1-mesa-dev lz4 libssl-dev \
      libx11-dev libxml2-utils lzop openssh-client procps rsync unzip xsltproc zip zlib1g-dev \
      iproute2 libcap2-bin libdrm2 libglib2.0-0t64 libnss3 libpixman-1-0 libslirp0 \
      libusb-1.0-0 libwayland-client0 qemu-system-x86; \
    rm -rf /var/lib/apt/lists/*; \
    groupadd -g "$BUILD_GID" builder; \
    useradd -m -u "$BUILD_UID" -g "$BUILD_GID" -s /bin/bash builder
# Use only the upstream capability helper. Device setup and networking are
# intentionally left to the isolated runtime, without installing host services.
RUN set -eu; \
    groupadd --system cvdnetwork; \
    if [ ! -e /usr/bin/python3 ]; then ln -s "$(command -v python3)" /usr/bin/python3; fi; \
    helper=/usr/lib/cuttlefish-common/bin/capability_query.py; \
    mkdir -p "$(dirname "$helper")"; \
    curl -fsSL --retry 3 --connect-timeout 12 --max-time 90 -o "$helper" \
      https://raw.githubusercontent.com/google/android-cuttlefish/de4c8b977427d96cb387876232f8492e1a765960/base/host/deploy/capability_query.py; \
    echo "916d0d759108899667805efb7fc33e9140c8e39d00163bf7109248f6ccb9f134  $helper" | sha256sum -c -; \
    chmod 755 "$helper"; \
    "$helper" qemu_cli
USER builder
ENV LANG=C.UTF-8
WORKDIR /home/builder
