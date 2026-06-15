import json
import logging
import os
from urllib.parse import quote


CONNECT_APPROVAL_BASE_URL = "https://my.ayodo.ru/home"


def connect_approval_url(status):
    home_id = str(status.get("home_id") or "").strip().strip("/")
    if not home_id:
        return CONNECT_APPROVAL_BASE_URL
    return f"{CONNECT_APPROVAL_BASE_URL}/{quote(home_id, safe='')}"


def load_access_status():
    default_status = {
        "state": "unknown",
        "domain": "",
        "synonym": "",
        "tunnel_host": "",
        "tunnel_port": "",
        "ssh_port": "",
        "local_host": "",
        "local_port": "",
        "error_code": "",
        "error_message": "",
        "home_id": "",
        "updated_at": "",
    }

    status_path = "/data/ayodo_status.json"
    if not os.path.isfile(status_path):
        return default_status

    try:
        with open(status_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        default_status.update({k: v for k, v in data.items() if v is not None})
    except Exception as e:
        logging.exception(e)

    return default_status


def access_summary(status, events):
    access_events = [event for event in events if event.get("type") == "access"]
    last_success = next((event for event in access_events if event.get("status") == "success"), None)
    last_error = next((event for event in access_events if event.get("status") == "error"), None)

    state = status.get("state") or "unknown"
    if state == "connected":
        label = "Подключено"
    elif state == "connect_not_approved":
        label = "Требуется разрешение"
    elif state == "error":
        label = "Ошибка"
    else:
        label = "Нет данных"

    primary_domain = status.get("domain", "")
    additional_domain = status.get("synonym", "")
    if additional_domain == primary_domain:
        additional_domain = ""
    local_host = status.get("local_host") or "homeassistant.local"
    if local_host == "homeassistant":
        local_host = "homeassistant.local"
    local_port = status.get("local_port")
    local_address = f"{local_host}:{local_port}" if local_port else local_host

    return {
        "state": state,
        "label": label,
        "primary_url": f"https://{primary_domain}" if primary_domain else "",
        "additional_url": f"https://{additional_domain}" if additional_domain else "",
        "local_address": local_address,
        "local_url": f"https://{local_address}" if local_address else "",
        "error_code": status.get("error_code", ""),
        "error_message": status.get("error_message", ""),
        "connect_approval_url": connect_approval_url(status),
        "last_success": last_success,
        "last_error": last_error,
    }
