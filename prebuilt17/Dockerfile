ARG BASE=cloudmobile/aosp-build:17-r2@sha256:430451790c5b6e3b945342eaac1953ffa52826d98c87545642a48f5dad939ea7
FROM ${BASE}
USER root
RUN set -eu; \
    sed -i "s|http://deb.debian.org|https://deb.debian.org|g" /etc/apt/sources.list.d/debian.sources; \
    apt-get -o Acquire::Retries=3 update; \
    DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=3 install -y --no-install-recommends \
      libpulse0 libxi6 libdbus-1-3 libxkbfile1; \
    rm -rf /var/lib/apt/lists/*
USER builder
WORKDIR /home/builder
ENV LANG=C.UTF-8
