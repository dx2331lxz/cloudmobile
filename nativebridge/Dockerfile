ARG REDROID_BASE=redroid/redroid:16.0.0-latest
ARG BUILD_IMAGE=python:3.11-slim
FROM ${REDROID_BASE} AS redroid
FROM ${BUILD_IMAGE} AS memfd
USER root
COPY --from=redroid /system/lib64/libcutils.so /compat/system/lib64/libcutils.so
COPY --from=redroid /system/lib/libcutils.so /compat/system/lib/libcutils.so
COPY --from=redroid /vendor/lib64/libcutils.so /compat/vendor/lib64/libcutils.so
COPY --from=redroid /vendor/lib/libcutils.so /compat/vendor/lib/libcutils.so
COPY memfd.py /memfd.py
RUN python3 /memfd.py /compat

FROM redroid
COPY --from=memfd /compat/ /
ADD nativebridge-overlay.tar.gz /
