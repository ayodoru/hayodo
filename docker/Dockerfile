FROM alpine:3.23

ARG BUILD_VERSION=dev
ARG BUILD_ARCH
ARG DEHYDRATED_VERSION=v0.7.2
ARG DEHYDRATED_SHA256=6f45ea1e9ad0d781ecc05ea7171036c4d3e0e10611f2080df6120458323c8d5b

LABEL \
  org.opencontainers.image.title="Ayodo Home Assistant Docker" \
  org.opencontainers.image.description="Ayodo remote access sidecar for Home Assistant Container" \
  org.opencontainers.image.url="https://ayodo.ru" \
  org.opencontainers.image.version="${BUILD_VERSION}" \
  io.hass.version="${BUILD_VERSION}" \
  io.hass.type="container" \
  io.hass.arch="${BUILD_ARCH}"

RUN apk add --no-cache \
    autossh \
    bash \
    coreutils \
    curl \
    openssh-client \
    openssl \
    py3-cryptography \
    py3-flask \
    py3-requests \
    py3-waitress \
    python3 \
  && curl -fsSL -o /usr/bin/dehydrated \
    "https://raw.githubusercontent.com/dehydrated-io/dehydrated/${DEHYDRATED_VERSION}/dehydrated" \
  && printf '%s  /usr/bin/dehydrated\n' "${DEHYDRATED_SHA256}" | sha256sum -c - \
  && chmod 0755 /usr/bin/dehydrated

COPY hayodo-canary/rootfs/root/ayodo.html /root/ayodo.html
COPY hayodo-canary/rootfs/root/ayodo_webui /root/ayodo_webui
COPY hayodo-canary/rootfs/root/dehydrated.config /root/dehydrated.config
COPY hayodo-canary/rootfs/root/eventlog.sh /root/eventlog.sh
COPY hayodo-canary/rootfs/root/webui.py /root/webui.py
COPY docker/rootfs/root/hooks.sh /root/hooks.sh
COPY docker/rootfs/root/renew_certs.sh /root/renew_certs.sh
COPY docker/rootfs/root/run.sh /usr/local/bin/ayodo

RUN printf '%s' "${BUILD_VERSION}" > /root/addon_version \
  && chmod +x /root/hooks.sh /root/renew_certs.sh /root/eventlog.sh /usr/local/bin/ayodo \
  && mkdir -p /data /ssl

VOLUME ["/data", "/ssl"]
EXPOSE 8099

ENTRYPOINT ["/usr/local/bin/ayodo"]
