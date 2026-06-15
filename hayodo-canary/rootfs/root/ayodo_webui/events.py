import json
import logging
import os
import re
from datetime import datetime, timedelta, timezone

from .formatting import event_date, format_event_time, parse_event_datetime

EVENT_PAGE_SIZE = 30


def parse_syslog_time(raw_line):
    match = re.match(r"^([A-Z][a-z]{2}\s+\d{1,2}\s+\d\d:\d\d:\d\d)\s+(.*)$", raw_line)
    if not match:
        return "", raw_line

    timestamp, message = match.groups()
    year = datetime.now().year
    try:
        dt = datetime.strptime(f"{year} {timestamp}", "%Y %b %d %H:%M:%S")
        return dt.astimezone().isoformat(timespec="seconds"), message
    except ValueError:
        return "", message


def classify_tunnel_line(line):
    lowered = line.lower()
    if any(token in lowered for token in ["exited", "timeout", "failed", "error", "disconnect", "connection reset"]):
        return "warning"
    if any(token in lowered for token in ["starting ssh", "restart", "restarting", "successful", "remote forward success"]):
        return "success"
    return "info"


def clean_tunnel_message(line):
    message = re.sub(r"^autossh\[\d+\]:\s*", "", line).strip()
    message = re.sub(r"^debug\d?:\s*", "", message).strip()
    return message


def load_tunnel_events(limit=30):
    events = []
    sources = [
        ("/data/autossh.log", "Auto SSH"),
        ("/data/ssh_tunnel.log", "SSH tunnel"),
    ]

    for path, source in sources:
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
                if limit is not None:
                    lines = lines[-limit:]
        except Exception as e:
            logging.exception(e)
            continue

        for line in lines:
            raw = line.strip()
            if not raw:
                continue
            raw_ts, message = parse_syslog_time(raw)
            message = clean_tunnel_message(message)
            if not message:
                continue
            events.append({
                "type": "tunnel",
                "status": classify_tunnel_line(message),
                "message": f"{source}: {message}",
                "time": format_event_time(raw_ts) if raw_ts else "",
                "ts": raw_ts,
                "date": event_date(raw_ts),
            })

    events.sort(key=lambda event: event.get("ts") or "", reverse=True)
    return events[:limit] if limit is not None else events


def load_events(limit=80):
    events = []
    events_path = "/data/events.jsonl"

    if os.path.isfile(events_path):
        try:
            with open(events_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
                if limit is not None:
                    lines = lines[-limit:]
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                event = json.loads(line)
                event["time"] = format_event_time(event.get("ts", ""))
                event["date"] = event_date(event.get("ts", ""))
                events.append(event)
        except Exception as e:
            logging.exception(e)

    tunnel_events = load_tunnel_events()

    if events:
        merged_events = list(reversed(events)) + tunnel_events
        merged_events.sort(key=lambda event: event.get("ts") or "", reverse=True)
        return merged_events

    log_path = "/data/last_run.log"
    if not os.path.isfile(log_path):
        return tunnel_events

    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
            if limit is not None:
                lines = lines[-limit:]
        for line in lines:
            clean = line.strip().replace("Ⓐ", "").strip()
            if not clean:
                continue
            status = "info"
            lowered = clean.lower()
            if "error" in lowered or "failed" in lowered or "not valid" in lowered:
                status = "warning"
            elif "success" in lowered or "valid" in lowered or "deployed" in lowered:
                status = "success"
            events.append({
                "type": "legacy",
                "status": status,
                "message": clean,
                "time": "",
                "date": "",
            })
    except Exception as e:
        logging.exception(e)

    merged_events = list(reversed(events)) + tunnel_events
    merged_events.sort(key=lambda event: event.get("ts") or "", reverse=True)
    return merged_events


def event_page(events, offset=0, limit=EVENT_PAGE_SIZE, date_filter=""):
    if date_filter:
        events = [event for event in events if event.get("date") == date_filter]

    page = events[offset:offset + limit]
    return {
        "events": page,
        "has_more": offset + limit < len(events),
        "next_offset": offset + len(page),
        "total": len(events),
    }


def cleanup_jsonl_events(cutoff):
    events_path = "/data/events.jsonl"
    if not os.path.isfile(events_path):
        return

    kept_lines = []
    try:
        with open(events_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception as e:
        logging.exception(e)
        return

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            event = json.loads(stripped)
        except json.JSONDecodeError:
            kept_lines.append(line)
            continue

        event_dt = parse_event_datetime(event.get("ts", ""))
        if event_dt is None or event_dt >= cutoff:
            kept_lines.append(line)

    try:
        with open(events_path, "w", encoding="utf-8") as f:
            f.writelines(kept_lines)
    except Exception as e:
        logging.exception(e)


def cleanup_tunnel_log(path, cutoff):
    if not os.path.isfile(path):
        return

    kept_lines = []
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except Exception as e:
        logging.exception(e)
        return

    for line in lines:
        raw_ts, _message = parse_syslog_time(line.strip())
        event_dt = parse_event_datetime(raw_ts)
        if event_dt is None or event_dt >= cutoff:
            kept_lines.append(line)

    try:
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(kept_lines)
    except Exception as e:
        logging.exception(e)


def cleanup_old_events(days=14):
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    cleanup_jsonl_events(cutoff)
    cleanup_tunnel_log("/data/autossh.log", cutoff)
    cleanup_tunnel_log("/data/ssh_tunnel.log", cutoff)


def build_event_chart(events):
    today = datetime.now(timezone.utc).date()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    buckets = {day: {"date": day, "total": 0, "success": 0, "warning": 0, "error": 0} for day in days}

    for event in events:
        raw_ts = event.get("ts")
        if not raw_ts:
            continue
        try:
            day = datetime.fromisoformat(raw_ts.replace("Z", "+00:00")).date()
        except ValueError:
            continue
        if day not in buckets:
            continue

        status = event.get("status", "info")
        buckets[day]["total"] += 1
        if status in buckets[day]:
            buckets[day][status] += 1

    max_total = max([item["total"] for item in buckets.values()] + [1])
    chart = []
    for day in days:
        item = buckets[day]
        item["height"] = max(6, round(item["total"] / max_total * 72)) if item["total"] else 4
        item["label"] = day.strftime("%d.%m")
        item["iso_date"] = day.isoformat()
        chart.append(item)
    return chart
