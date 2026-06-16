ARG BUILD_FROM=ghcr.io/home-assistant/amd64-base:3.23
FROM $BUILD_FROM

ARG BUILD_VERSION
ARG BUILD_ARCH
ARG DEHYDRATED_VERSION
ARG DEHYDRATED_SHA256=6f45ea1e9ad0d781ecc05ea7171036c4d3e0e10611f2080df6120458323c8d5b
LABEL \
  io.hass.version="${BUILD_VERSION}" \
  io.hass.type="addon" \
  io.hass.arch="${BUILD_ARCH}"

# Install requirements for add-on
RUN \
  apk add --no-cache \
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
    python3

# Copy data for add-on
COPY rootfs /
RUN printf '%s  /usr/bin/dehydrated\n' "${DEHYDRATED_SHA256}" | sha256sum -c - \
  && printf '%s' "${BUILD_VERSION}" > /root/addon_version \
  && chmod 0755 /usr/bin/dehydrated \
  && chmod +x /root/renew_certs.sh \
  && chmod +x /root/hooks.sh \
  && chmod +x /root/eventlog.sh \
  && chmod +x /etc/periodic/daily/check_certificate_renewal
