import json
import logging
import os
import time
import threading
from datetime import datetime, timedelta, timezone

import requests

from .access import load_access_status
from .formatting import format_event_time, parse_event_datetime

HEALTHCHECK_FILE = "/data/healthchecks.jsonl"
HEALTHCHECK_CONFIG_FILE = "/data/healthcheck_config.json"
HEALTHCHECK_INTERVAL_SECONDS = 300
HEALTHCHECK_TIMEOUT_SECONDS = 8
HEALTHCHECK_PATHS = ["/manifest.json", "/static/icons/favicon.ico"]
HEALTHCHECK_RETENTION_DAYS = 14
HEALTHCHECK_MAX_LINES = (
    int(timedelta(days=HEALTHCHECK_RETENTION_DAYS).total_seconds() // HEALTHCHECK_INTERVAL_SECONDS) + 24
)
HEALTHCHECK_PERIODS = [
    {"key": "3h", "label": "3 часа", "duration": timedelta(hours=3)},
    {"key": "1d", "label": "день", "duration": timedelta(days=1)},
    {"key": "14d", "label": "14 дней", "duration": timedelta(days=14)},
]
DEFAULT_HEALTHCHECK_PERIOD = "3h"


def healthcheck_base_url(status):
    domain = status.get("domain", "")
    if not domain:
        return ""
    return f"https://{domain}"


def healthcheck_urls(status):
    base_url = healthcheck_base_url(status)
    if not base_url:
        return []
    return [f"{base_url}{path}" for path in HEALTHCHECK_PATHS]


def load_healthcheck_config():
    config = {"enabled": True}
    if not os.path.isfile(HEALTHCHECK_CONFIG_FILE):
        return config

    try:
        with open(HEALTHCHECK_CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        config["enabled"] = bool(data.get("enabled", True))
    except Exception as e:
        logging.exception(e)

    return config


def save_healthcheck_config(enabled):
    try:
        os.makedirs(os.path.dirname(HEALTHCHECK_CONFIG_FILE), exist_ok=True)
        with open(HEALTHCHECK_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({"enabled": bool(enabled)}, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.exception(e)


def append_healthcheck(entry):
    try:
        os.makedirs("/data", exist_ok=True)
        with open(HEALTHCHECK_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception as e:
        logging.exception(e)


def trim_healthchecks(days=HEALTHCHECK_RETENTION_DAYS, max_lines=HEALTHCHECK_MAX_LINES):
    if not os.path.isfile(HEALTHCHECK_FILE):
        return

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    kept_lines = []
    try:
        with open(HEALTHCHECK_FILE, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception as e:
        logging.exception(e)
        return

    for line in lines[-max_lines:]:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            item = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        item_dt = parse_event_datetime(item.get("ts", ""))
        if item_dt is None or item_dt >= cutoff:
            kept_lines.append(line)

    try:
        with open(HEALTHCHECK_FILE, "w", encoding="utf-8") as f:
            f.writelines(kept_lines)
    except Exception as e:
        logging.exception(e)


def run_healthcheck_once():
    status = load_access_status()
    urls = healthcheck_urls(status)
    if not urls:
        return

    entry = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "domain": status.get("domain", ""),
        "url": urls[0],
        "path": HEALTHCHECK_PATHS[0],
        "ok": False,
        "status_code": None,
        "elapsed_ms": None,
        "error": "",
    }

    for url, path in zip(urls, HEALTHCHECK_PATHS):
        started = time.monotonic()
        entry["url"] = url
        entry["path"] = path
        try:
            response = requests.get(url, timeout=HEALTHCHECK_TIMEOUT_SECONDS, allow_redirects=True)
            entry["elapsed_ms"] = round(response.elapsed.total_seconds() * 1000)
            entry["status_code"] = response.status_code
            entry["ok"] = response.status_code < 500
            entry["error"] = ""
        except requests.RequestException as e:
            entry["elapsed_ms"] = round((time.monotonic() - started) * 1000)
            entry["status_code"] = None
            entry["ok"] = False
            entry["error"] = str(e)[:180]

        if entry["ok"]:
            break

    append_healthcheck(entry)
    trim_healthchecks()


def healthcheck_worker():
    time.sleep(20)
    while True:
        try:
            if load_healthcheck_config().get("enabled", True):
                run_healthcheck_once()
        except Exception as e:
            logging.exception(e)
        time.sleep(HEALTHCHECK_INTERVAL_SECONDS)


def start_healthcheck_worker():
    worker = threading.Thread(target=healthcheck_worker, daemon=True)
    worker.start()


def load_healthchecks(limit=HEALTHCHECK_MAX_LINES):
    if not os.path.isfile(HEALTHCHECK_FILE):
        return []

    checks = []
    try:
        with open(HEALTHCHECK_FILE, "r", encoding="utf-8") as f:
            lines = f.readlines()
            if limit is not None:
                lines = lines[-limit:]
    except Exception as e:
        logging.exception(e)
        return []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            item = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        item["time"] = format_event_time(item.get("ts", ""))
        checks.append(item)

    return checks


def healthcheck_period(period_key):
    return next(
        (period for period in HEALTHCHECK_PERIODS if period["key"] == period_key),
        HEALTHCHECK_PERIODS[0],
    )


def filter_healthchecks_by_period(checks, period_key):
    period = healthcheck_period(period_key)
    cutoff = datetime.now(timezone.utc) - period["duration"]
    return [
        item
        for item in checks
        if (parse_event_datetime(item.get("ts", "")) or datetime.min.replace(tzinfo=timezone.utc)) >= cutoff
    ], period


def build_health_summary(checks, status, period_key=DEFAULT_HEALTHCHECK_PERIOD):
    config = load_healthcheck_config()
    checks, active_period = filter_healthchecks_by_period(checks, period_key)
    latest = checks[-1] if checks else None
    successful = [item for item in checks if item.get("ok")]
    latencies = [item.get("elapsed_ms") for item in successful if item.get("elapsed_ms") is not None]
    max_latency = max(latencies + [1])
    availability = round(len(successful) / len(checks) * 100) if checks else None

    points = []
    chart_width = 640
    chart_height = 180
    padding_x = 34
    padding_y = 18
    plot_width = chart_width - padding_x * 2
    plot_height = chart_height - padding_y * 2
    point_count = max(len(checks) - 1, 1)

    for index, item in enumerate(checks):
        elapsed = item.get("elapsed_ms")
        height = max(8, round((elapsed or 0) / max_latency * 82)) if item.get("ok") and elapsed is not None else 8
        x = padding_x + round(index / point_count * plot_width)
        y = chart_height - padding_y
        if item.get("ok") and elapsed is not None:
            y = padding_y + round((max_latency - elapsed) / max_latency * plot_height)
        points.append({
            "ok": item.get("ok", False),
            "height": height,
            "label": format_event_time(item.get("ts", "")),
            "timestamp": item.get("ts", ""),
            "elapsed_ms": elapsed,
            "status_code": item.get("status_code"),
            "error": item.get("error", ""),
            "x": x,
            "y": y,
        })

    line_points = " ".join(f"{point['x']},{point['y']}" for point in points)
    grid_lines = []
    y_labels = []
    for step in range(0, 4):
        value = round(max_latency / 3 * step)
        y = chart_height - padding_y - round(plot_height / 3 * step)
        grid_lines.append({"y": y})
        y_labels.append({"y": y + 4, "value": value})

    x_labels = []
    if checks:
        first_dt = parse_event_datetime(checks[0].get("ts", ""))
        last_dt = parse_event_datetime(checks[-1].get("ts", ""))
        same_day = first_dt and last_dt and first_dt.date() == last_dt.date()
        label_count = min(len(checks), 5)
        if label_count == 1:
            label_indexes = [0]
        else:
            label_indexes = sorted({round(index * (len(checks) - 1) / (label_count - 1)) for index in range(label_count)})

        for index in label_indexes:
            item_dt = parse_event_datetime(checks[index].get("ts", ""))
            if not item_dt:
                continue
            label = item_dt.astimezone().strftime("%H:%M" if same_day else "%d.%m")
            x = padding_x + round(index / point_count * plot_width)
            x_labels.append({"x": x, "label": label})

    return {
        "enabled": config.get("enabled", True),
        "status_label": "каждые 5 минут" if config.get("enabled", True) else "выключен",
        "periods": [
            {
                "key": period["key"],
                "label": period["label"],
                "active": period["key"] == active_period["key"],
            }
            for period in HEALTHCHECK_PERIODS
        ],
        "url": healthcheck_base_url(status),
        "path": latest.get("path", HEALTHCHECK_PATHS[0]) if latest else HEALTHCHECK_PATHS[0],
        "latest": latest,
        "points": points,
        "line_points": line_points,
        "grid_lines": grid_lines,
        "y_labels": y_labels,
        "chart_width": chart_width,
        "chart_height": chart_height,
        "axis_y": chart_height - padding_y,
        "axis_x": padding_x,
        "x_labels": x_labels,
        "availability": availability,
        "avg_ms": round(sum(latencies) / len(latencies)) if latencies else None,
    }
