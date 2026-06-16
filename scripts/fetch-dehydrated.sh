#!/usr/bin/env bash
set -euo pipefail

version="${DEHYDRATED_VERSION:-v0.7.2}"
sha256="${DEHYDRATED_SHA256:-6f45ea1e9ad0d781ecc05ea7171036c4d3e0e10611f2080df6120458323c8d5b}"
output="${DEHYDRATED_OUTPUT:-hayodo-canary/rootfs/usr/bin/dehydrated}"
url="https://raw.githubusercontent.com/dehydrated-io/dehydrated/${version}/dehydrated"

tmp_file="$(mktemp)"
cleanup() {
  rm -f "${tmp_file}"
}
trap cleanup EXIT

mkdir -p "$(dirname "${output}")"
curl --retry 5 --retry-all-errors --retry-delay 3 -fsSL -o "${tmp_file}" "${url}"
printf '%s  %s\n' "${sha256}" "${tmp_file}" | sha256sum -c -
install -m 0755 "${tmp_file}" "${output}"
