#!/usr/bin/env bash
set -euo pipefail

API_URL="${API_URL:-https://api.ayodo.ru/v1}"
SYS_TOKEN="${TOKEN:-}"
SYS_CERTFILE="${LETS_ENCRYPT_CERTFILE:-fullchain.pem}"
SYS_KEYFILE="${LETS_ENCRYPT_KEYFILE:-privkey.pem}"

# shellcheck disable=SC1091
. /root/eventlog.sh

deploy_challenge() {
  local DOMAIN="${1}" TOKEN_FILENAME="${2}" TOKEN_VALUE="${3}"

  echo " Ⓐ $(date +'%d-%m-%Y %H:%M:%S') Prepare challenge for ${DOMAIN}"
  log_event "certificate" "info" "Preparing ACME challenge" "${DOMAIN}"

  curl -X POST -L "${API_URL}/connect/acme-challenge" \
    -H "Content-Type: application/json" \
    -H "Accept: application/json" \
    -d "{\"token\":\"${SYS_TOKEN}\", \"domain\":\"${DOMAIN}\",
          \"challenge_token\":\"${TOKEN_FILENAME}\",
          \"challenge_value\":\"${TOKEN_VALUE}\",
          \"action\":\"add\"
    }"
}

clean_challenge() {
  local DOMAIN="${1}" TOKEN_FILENAME="${2}" TOKEN_VALUE="${3}"

  echo " Ⓐ $(date +'%d-%m-%Y %H:%M:%S') Rollback challenge for ${DOMAIN}"
  log_event "certificate" "info" "Cleaning ACME challenge" "${DOMAIN}"

  curl -X POST -L "${API_URL}/connect/acme-challenge" \
    -H "Content-Type: application/json" \
    -H "Accept: application/json" \
    -d "{\"token\":\"${SYS_TOKEN}\", \"domain\":\"${DOMAIN}\",
          \"challenge_token\":\"${TOKEN_FILENAME}\",
          \"challenge_value\":\"${TOKEN_VALUE}\",
          \"action\":\"clean\"
    }"
}

deploy_cert() {
  local DOMAIN="${1}" KEYFILE="${2}" CERTFILE="${3}" FULLCHAINFILE="${4}" CHAINFILE="${5}" TIMESTAMP="${6}"

  echo " Ⓐ $(date +'%d-%m-%Y %H:%M:%S') Deploying certificate for ${DOMAIN}"
  log_event "certificate" "info" "Deploying certificate" "${DOMAIN}"

  mkdir -p "/ssl"
  chmod 755 "/ssl"

  cp -f "${FULLCHAINFILE}" "/ssl/${SYS_CERTFILE}"
  cp -f "${KEYFILE}" "/ssl/${SYS_KEYFILE}"

  echo " Ⓐ $(date +'%d-%m-%Y %H:%M:%S') Certificate for ${DOMAIN} deployed!"
  log_event "certificate" "success" "Certificate deployed" "${DOMAIN}"
}

HANDLER="${1:-}"
if [ -n "${HANDLER}" ]; then
  shift
fi

if [[ "${HANDLER}" =~ ^(deploy_challenge|clean_challenge|deploy_cert)$ ]]; then
  "${HANDLER}" "$@"
fi
