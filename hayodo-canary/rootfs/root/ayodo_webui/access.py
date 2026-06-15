import json
import logging
import os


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
        "last_success": last_success,
        "last_error": last_error,
    }
