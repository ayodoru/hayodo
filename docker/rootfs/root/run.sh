#!/usr/bin/env bash
set -euo pipefail

API_URL="${API_URL:-https://api.ayodo.ru/v1}"
CERT_DIR="${CERT_DIR:-/data/letsencrypt}"
WORK_DIR="${WORK_DIR:-/data/dehydrated}"
TOKEN="${TOKEN:-}"
LOCAL_HOST="${LOCAL_HOST:-127.0.0.1}"
LOCAL_PORT="${LOCAL_PORT:-8123}"
EMAIL="${EMAIL:-}"
EXTERNAL_DOMAIN="${EXTERNAL_DOMAIN:-}"
ACCEPT_TERMS="${ACCEPT_TERMS:-false}"
KEY_TYPE="rsa"
KEY_LENGTH="4096"
KEY_NAME="ayodo_rsa"
KEY_COMMENT="${EMAIL}"
KEY_DIR="/data/.ssh"
KEY_PATH="${KEY_DIR}/${KEY_NAME}"
KNOWN_HOSTS_PATH="${KEY_DIR}/known_hosts"
RENEW_INTERVAL_SECONDS="${RENEW_INTERVAL_SECONDS:-86400}"

# shellcheck disable=SC1091
. /root/eventlog.sh

start_webui() {
  echo " Ⓐ [$(date +'%d-%m-%Y %H:%M:%S')] Start UI"
  exec python3 /root/webui.py
}

env_true() {
  case "$(printf '%s' "${1:-}" | tr '[:upper:]' '[:lower:]')" in
    1|true|yes|y|on) return 0 ;;
    *) return 1 ;;
  esac
}

require_env() {
  local name="${1}" value="${2:-}"
  if [ -z "${value}" ]; then
    echo " Ⓐ Environment variable ${name} is required"
    log_event "access" "error" "Environment variable ${name} is required"
    exit 1
  fi
}

prepare_known_hosts() {
  local host="${1}"
  local port="${2}"
  local known_host="[${host}]:${port}"
  local tmp_file

  mkdir -p "${KEY_DIR}"
  chmod 700 "${KEY_DIR}"
  touch "${KNOWN_HOSTS_PATH}"
  chmod 600 "${KNOWN_HOSTS_PATH}"

  if ssh-keygen -F "${known_host}" -f "${KNOWN_HOSTS_PATH}" >/dev/null 2>&1; then
    echo " Ⓐ [$(date +'%d-%m-%Y %H:%M:%S')] SSH host key already trusted for ${known_host}"
    return 0
  fi

  tmp_file="$(mktemp)"
  if ! ssh-keyscan -T 10 -p "${port}" -t rsa,ecdsa,ed25519 "${host}" > "${tmp_file}" 2>/dev/null; then
    rm -f "${tmp_file}"
    echo " Ⓐ Failed to fetch SSH host key for ${known_host}"
    log_event "access" "error" "Failed to fetch SSH host key for ${known_host}"
    exit 1
  fi
  if [ ! -s "${tmp_file}" ]; then
    rm -f "${tmp_file}"
    echo " Ⓐ Empty SSH host key scan result for ${known_host}"
    log_event "access" "error" "Empty SSH host key scan result for ${known_host}"
    exit 1
  fi

  cat "${tmp_file}" >> "${KNOWN_HOSTS_PATH}"
  rm -f "${tmp_file}"
  echo " Ⓐ [$(date +'%d-%m-%Y %H:%M:%S')] SSH host key trusted for ${known_host}"
  log_event "access" "info" "SSH host key trusted for ${known_host}" "${DOMAIN:-}"
}

cleanup() {
  if [ -n "${AUTOSSH_PID:-}" ] && kill -0 "${AUTOSSH_PID}" >/dev/null 2>&1; then
    kill "${AUTOSSH_PID}" >/dev/null 2>&1 || true
  fi
  if [ -n "${RENEW_PID:-}" ] && kill -0 "${RENEW_PID}" >/dev/null 2>&1; then
    kill "${RENEW_PID}" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT TERM INT

require_env "TOKEN" "${TOKEN}"
require_env "EMAIL" "${EMAIL}"

mkdir -p "${CERT_DIR}" "${WORK_DIR}" /data /ssl

if [[ -f "${KEY_PATH}" && -f "${KEY_PATH}.pub" ]]; then
  echo " Ⓐ [$(date +'%d-%m-%Y %H:%M:%S')] SSH keys already exists"
else
  echo " Ⓐ [$(date +'%d-%m-%Y %H:%M:%S')] Generating SSH key pair..."
  log_event "access" "info" "Generating SSH key pair"
  rm -rf "${KEY_DIR}"
  mkdir -p "${KEY_DIR}"
  ssh-keygen -t "${KEY_TYPE}" -b "${KEY_LENGTH}" -f "${KEY_PATH}" -C "${KEY_COMMENT}" -N ""
  chmod 700 "${KEY_DIR}"
  chmod 600 "${KEY_PATH}"
  chmod 644 "${KEY_PATH}.pub"
  echo " Ⓐ [$(date +'%d-%m-%Y %H:%M:%S')] SSH key pair generated successfully"
  log_event "access" "success" "SSH key pair generated"
fi

PUBLIC_KEY="$(cat "${KEY_PATH}.pub")"
if [[ "${EXTERNAL_DOMAIN}" == "null" ]]; then
  EXTERNAL_DOMAIN=""
fi
EXTERNAL_DOMAIN="$(echo "${EXTERNAL_DOMAIN}" | tr '[:upper:]' '[:lower:]' | xargs)"

echo " Ⓐ Request to Ayodo API..."
log_event "access" "info" "Requesting Ayodo access data"
if ! RESPONSE="$(curl -X POST \
    -L "${API_URL}/connect/home" \
    -H "Content-Type: application/json" \
    -H "Accept: application/json" \
    -d "{\"token\":\"${TOKEN}\", \"email\":\"${EMAIL}\", \"public_key\":\"${PUBLIC_KEY}\", \"synonym\":\"${EXTERNAL_DOMAIN}\"}")"; then
  log_event "access" "error" "Ayodo API request failed"
  save_access_status "" "" "" "" "" "${LOCAL_HOST}" "${LOCAL_PORT}" "error"
  echo " Ⓐ Something went wrong contacting the API"
  exit 1
fi

RESPONSE_FILE="$(mktemp)"
printf '%s' "${RESPONSE}" > "${RESPONSE_FILE}"

read_json() {
  local key="${1}"
  python3 - "$RESPONSE_FILE" "$key" <<'PY'
import json
import sys

with open(sys.argv[1], "r", encoding="utf-8") as f:
    data = json.load(f)
value = data
for key in sys.argv[2].split("."):
    if not isinstance(value, dict):
        value = None
        break
    value = value.get(key)
print("" if value is None else value)
PY
}

CODE="$(read_json code)"
MESSAGE="$(read_json message)"
if [ "${CODE}" = "409" ]; then
  HOME_ID="$(read_json home_id)"
  if [ -z "${HOME_ID}" ]; then
    HOME_ID="$(read_json homeId)"
  fi
  if [ -z "${HOME_ID}" ]; then
    HOME_ID="$(read_json home.id)"
  fi
  log_event "access" "error" "${MESSAGE:-Home connect is not approved}"
  save_access_status "" "" "" "" "" "${LOCAL_HOST}" "${LOCAL_PORT}" "connect_not_approved" "${CODE}" "${MESSAGE:-Home connect is not approved}" "${HOME_ID}"
  echo " Ⓐ ${MESSAGE:-Home connect is not approved}. Enable home connect before retrying."
  rm -f "${RESPONSE_FILE}"
  start_webui
fi

if [ -n "${CODE}" ] && [ "${CODE}" != "200" ]; then
  log_event "access" "error" "Ayodo API returned an error"
  save_access_status "" "" "" "" "" "${LOCAL_HOST}" "${LOCAL_PORT}" "error"
  echo " Ⓐ Something went wrong contacting the API. Response: ${RESPONSE}"
  rm -f "${RESPONSE_FILE}"
  exit 1
fi

TUNNEL_USER="$(read_json tunnel_user)"
HOST="$(read_json tunnel_host)"
TUNNEL_PORT="$(read_json tunnel_port)"
SSH_PORT="$(read_json ssh_port)"
DOMAIN="$(read_json domain)"
SYNONYM="$(read_json synonym)"
rm -f "${RESPONSE_FILE}"

if [[ -z "${TUNNEL_USER}" || -z "${HOST}" || -z "${TUNNEL_PORT}" || -z "${SSH_PORT}" || -z "${DOMAIN}" ]]; then
  log_event "access" "error" "Ayodo API response is incomplete"
  save_access_status "" "" "" "" "" "${LOCAL_HOST}" "${LOCAL_PORT}" "error"
  echo " Ⓐ Something went wrong contacting the API. Response: ${RESPONSE}"
  exit 1
fi

echo " Ⓐ Got data from API."
log_event "access" "success" "Ayodo access data received" "${DOMAIN}"

DOMAIN="$(echo "${DOMAIN}" | tr '[:upper:]' '[:lower:]' | xargs)"
if [[ "${SYNONYM}" == "null" ]]; then
  SYNONYM=""
fi
SYNONYM="$(echo "${SYNONYM}" | tr '[:upper:]' '[:lower:]' | xargs)"
if [[ -z "${SYNONYM}" ]]; then
  SYNONYM="${EXTERNAL_DOMAIN}"
fi

if [[ -n "${SYNONYM}" && "${SYNONYM}" != "${DOMAIN}" ]]; then
  echo "${DOMAIN} ${SYNONYM}" > "${WORK_DIR}/domains.txt"
  echo " Ⓐ [$(date +'%d-%m-%Y %H:%M:%S')] External domain synonym enabled: ${SYNONYM}"
  log_event "access" "info" "External domain synonym enabled: ${SYNONYM}" "${DOMAIN}"
else
  echo "${DOMAIN}" > "${WORK_DIR}/domains.txt"
fi

if env_true "${ACCEPT_TERMS}"; then
  # shellcheck disable=SC1091
  . /root/renew_certs.sh
  renew_certs "${CERT_DIR}" "${WORK_DIR}"

  (
    while true; do
      sleep "${RENEW_INTERVAL_SECONDS}"
      # shellcheck disable=SC1091
      . /root/renew_certs.sh
      renew_certs "${CERT_DIR}" "${WORK_DIR}"
    done
  ) &
  RENEW_PID="$!"
fi

echo " Ⓐ Create tunnel..."
log_event "access" "info" "Creating tunnel" "${DOMAIN}"
prepare_known_hosts "${HOST}" "${SSH_PORT}"

export AUTOSSH_LOGFILE="/data/autossh.log"
export AUTOSSH_LOGLEVEL=7
export AUTOSSH_GATETIME=0

autossh -M 20000 -N -p "${SSH_PORT}" -R "${TUNNEL_PORT}:${LOCAL_HOST}:${LOCAL_PORT}" "${TUNNEL_USER}@${HOST}" -i "${KEY_PATH}" \
  -E /data/ssh_tunnel.log \
  -o "ServerAliveInterval=10" \
  -o "ServerAliveCountMax=3" \
  -o "PubkeyAuthentication=yes" \
  -o "PasswordAuthentication=no" \
  -o "LogLevel=VERBOSE" \
  -o "UserKnownHostsFile=${KNOWN_HOSTS_PATH}" \
  -o "StrictHostKeyChecking=yes" \
  -o "UpdateHostKeys=yes" &
AUTOSSH_PID="$!"

echo " Ⓐ [$(date +'%d-%m-%Y %H:%M:%S')] Tunnel successfully created."
log_event "access" "success" "Tunnel successfully created" "${DOMAIN}"
save_access_status "${DOMAIN}" "${SYNONYM}" "${HOST}" "${TUNNEL_PORT}" "${SSH_PORT}" "${LOCAL_HOST}" "${LOCAL_PORT}" "connected"

echo " Ⓐ Установка успешно завершена!"
echo " Ⓐ Home Assistant будет доступен по адресу:"
echo " Ⓐ https://${DOMAIN}"
if [[ -n "${SYNONYM}" && "${SYNONYM}" != "${DOMAIN}" ]]; then
  echo " Ⓐ Также через внешний домен: https://${SYNONYM}"
fi
echo " Ⓐ Web UI: http://127.0.0.1:8099"

start_webui
