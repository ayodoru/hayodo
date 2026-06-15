from datetime import datetime, timezone


def format_event_time(raw_ts):
    if not raw_ts:
        return ""
    try:
        dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
        return dt.astimezone().strftime("%d.%m %H:%M")
    except ValueError:
        return raw_ts


def event_date(raw_ts):
    if not raw_ts:
        return ""
    try:
        return datetime.fromisoformat(raw_ts.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return ""


def parse_event_datetime(raw_ts):
    if not raw_ts:
        return None
    try:
        dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_backup_size(size):
    if size is None:
        return ""
    try:
        value = float(size)
    except (TypeError, ValueError):
        return str(size)
    return f"{value:.1f} МБ"
