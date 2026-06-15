import json
import logging
import os
import re
import shutil
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone

import requests

from .formatting import format_backup_size, format_event_time, parse_event_datetime
from .supervisor import supervisor_request, supervisor_stream

AYODO_API_URL = "https://api.ayodo.ru/v1"
BACKUP_CONFIG_FILE = "/data/backup_config.json"
BACKUP_STATE_FILE = "/data/backup_state.json"
BACKUP_HISTORY_FILE = "/data/backup_history.jsonl"
BACKUP_WORKER_INTERVAL_SECONDS = 60
BACKUP_REQUEST_TIMEOUT_SECONDS = 3600
BACKUP_UPLOAD_TIMEOUT_SECONDS = 3600
BACKUP_JOB_POLL_INTERVAL_SECONDS = 2
BACKUP_RUNNING_STALE_SECONDS = 7200
BACKUP_JOB_ACCESS_TEST_ID = "00000000-0000-0000-0000-000000000000"

backup_job_lock = threading.Lock()


def default_backup_config():
    return {
        "enabled": False,
        "frequency": "daily",
        "time": "03:00",
        "weekday": 0,
        "password": "",
        "compressed": True,
        "exclude_database": True,
        "cloud_upload": False,
    }


def config_bool(data, key, default=False):
    if hasattr(data, "getlist"):
        return key in data
    value = data.get(key, default)
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).lower() in ("1", "true", "yes", "on")


def sanitize_backup_config(data):
    config = default_backup_config()
    frequency = data.get("frequency", config["frequency"])
    if frequency not in ("daily", "weekly"):
        frequency = config["frequency"]

    time_value = data.get("time", config["time"])
    if not re.match(r"^\d{2}:\d{2}$", time_value or ""):
        time_value = config["time"]
    else:
        hour, minute = [int(part) for part in time_value.split(":", 1)]
        if hour > 23 or minute > 59:
            time_value = config["time"]

    try:
        weekday = int(data.get("weekday", config["weekday"]))
    except (TypeError, ValueError):
        weekday = config["weekday"]
    weekday = min(max(weekday, 0), 6)

    password = str(data.get("password", config["password"]) or "")[:256]

    cloud_upload = config_bool(data, "cloud_upload", config["cloud_upload"])
    exclude_database = config_bool(data, "exclude_database", config["exclude_database"])
    if cloud_upload:
        exclude_database = True

    config.update({
        "enabled": config_bool(data, "enabled", config["enabled"]),
        "frequency": frequency,
        "time": time_value,
        "weekday": weekday,
        "password": password,
        "compressed": config_bool(data, "compressed", config["compressed"]),
        "exclude_database": exclude_database,
        "cloud_upload": cloud_upload,
    })
    return config


def load_backup_config():
    config = default_backup_config()
    if not os.path.isfile(BACKUP_CONFIG_FILE):
        return config

    try:
        with open(BACKUP_CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        config.update(sanitize_backup_config(data))
    except Exception as e:
        logging.exception(e)

    return config


def save_backup_config(config):
    try:
        os.makedirs(os.path.dirname(BACKUP_CONFIG_FILE), exist_ok=True)
        with open(BACKUP_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(sanitize_backup_config(config), f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.exception(e)


def load_backup_state():
    state = {
        "running": False,
        "last_run_at": "",
        "last_status": "",
        "last_error": "",
        "last_slug": "",
        "last_name": "",
        "last_cloud_status": "",
        "last_cloud_error": "",
        "last_cloud_name": "",
        "started_at": "",
        "job_id": "",
        "progress": 0,
        "progress_stage": "",
        "phase": "",
        "local_progress": 0,
        "local_progress_stage": "",
        "cloud_progress": 0,
        "cloud_progress_stage": "",
        "trigger": "",
    }
    if not os.path.isfile(BACKUP_STATE_FILE):
        return state

    try:
        with open(BACKUP_STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        state.update({key: value for key, value in data.items() if key in state})
    except Exception as e:
        logging.exception(e)

    return reset_stale_running_state(state)


def reset_stale_running_state(state):
    if not state.get("running"):
        return state

    started_at = parse_event_datetime(state.get("started_at", ""))
    if started_at is None:
        started_at = parse_event_datetime(state.get("last_run_at", ""))

    if started_at is None:
        is_stale = True
    else:
        is_stale = datetime.now(timezone.utc) - started_at > timedelta(seconds=BACKUP_RUNNING_STALE_SECONDS)

    if not is_stale:
        return state

    state.update({
        "running": False,
        "last_status": "error",
        "last_error": "Создание бэкапа не завершилось. Возможно, аддон был перезапущен во время операции.",
        "progress": 0,
        "progress_stage": "Ошибка",
        "phase": "error",
        "local_progress_stage": "Ошибка",
        "cloud_progress_stage": "",
    })
    save_backup_state(state)
    return state


def save_backup_state(state):
    try:
        os.makedirs(os.path.dirname(BACKUP_STATE_FILE), exist_ok=True)
        with open(BACKUP_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.exception(e)


def update_backup_state(**updates):
    state = load_backup_state()
    state.update(updates)
    save_backup_state(state)
    return state


def update_backup_progress(phase, progress, stage):
    progress = min(max(int(progress or 0), 0), 100)
    updates = {
        "phase": phase,
        "progress": progress,
        "progress_stage": stage,
    }
    if phase == "local":
        updates.update({
            "local_progress": progress,
            "local_progress_stage": stage,
        })
    elif phase == "cloud":
        updates.update({
            "cloud_progress": progress,
            "cloud_progress_stage": stage,
        })
    update_backup_state(**updates)


def append_backup_history(entry):
    try:
        os.makedirs(os.path.dirname(BACKUP_HISTORY_FILE), exist_ok=True)
        with open(BACKUP_HISTORY_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception as e:
        logging.exception(e)


def backup_history_message(raw_message):
    messages = {
        "Backup created locally": "Создан локальный бэкап",
        "Backup uploaded to Ayodo cloud": "Загружен в облако Ayodo",
        "Backup cloud upload failed": "Ошибка загрузки в облако Ayodo",
        "Backup creation failed": "Ошибка создания бэкапа",
    }
    return messages.get(raw_message, raw_message or "")


def load_backup_history(limit=20):
    if not os.path.isfile(BACKUP_HISTORY_FILE):
        return []

    history = []
    try:
        with open(BACKUP_HISTORY_FILE, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception as e:
        logging.exception(e)
        return []

    for sequence, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            item = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        item["_history_sequence"] = sequence
        item["time"] = format_event_time(item.get("ts", ""))
        item["display_message"] = backup_history_message(item.get("message", ""))
        history.append(item)
    history.sort(
        key=lambda item: (
            parse_event_datetime(item.get("ts", "")).timestamp()
            if parse_event_datetime(item.get("ts", ""))
            else 0,
            item.get("_history_sequence", 0),
        ),
        reverse=True,
    )
    if limit is not None:
        history = history[:limit]
    for item in history:
        item.pop("_history_sequence", None)
    return history


def cloud_uploaded_backup_slugs():
    slugs = set()
    for item in load_backup_history(limit=None):
        if item.get("status") == "success" and item.get("message") == "Backup uploaded to Ayodo cloud" and item.get("slug"):
            slugs.add(item["slug"])
    return slugs


def addon_token_configured():
    return bool(addon_token())


def addon_token():
    try:
        with open("/data/options.json", "r", encoding="utf-8") as f:
            return str(json.load(f).get("token") or "").strip()
    except Exception:
        return ""


def addon_email():
    try:
        with open("/data/options.json", "r", encoding="utf-8") as f:
            return str(json.load(f).get("email") or "").strip()
    except Exception:
        return ""


def safe_backup_upload_name(backup_name, slug):
    base = backup_name or slug or "ayodo-backup"
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._-")
    if not safe:
        safe = slug or "ayodo-backup"
    if not re.search(r"\.tar(\.gz)?$", safe):
        safe = f"{safe}.tar"
    return safe[:255]


def backup_domain_suffix():
    try:
        with open("/data/ayodo_status.json", "r", encoding="utf-8") as f:
            status = json.load(f)
    except Exception:
        return ""

    domain = str(status.get("domain") or status.get("synonym") or "").strip().lower()
    if not domain:
        return ""

    first_part = domain.split(".", 1)[0]
    suffix = re.sub(r"[^a-z0-9_-]+", "", first_part)
    return suffix[:8]


def build_backup_name(now):
    name = f"Ayodo backup {now.astimezone().strftime('%Y.%m.%d %H:%M')}"
    suffix = backup_domain_suffix()
    if suffix:
        return f"{name}-{suffix}"
    return name


def download_backup_to_temp(slug):
    if not slug:
        raise RuntimeError("Backup slug is missing")

    with supervisor_stream("get", f"/backups/{slug}/download", timeout=BACKUP_REQUEST_TIMEOUT_SECONDS) as response:
        response.raw.decode_content = True
        tmp = tempfile.NamedTemporaryFile(prefix="ayodo-backup-", suffix=".tar", delete=False)
        try:
            with tmp:
                shutil.copyfileobj(response.raw, tmp)
            return tmp.name
        except Exception:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass
            raise


def upload_backup_to_cloud(slug, backup_name, progress_callback=None):
    token = addon_token()
    if not token:
        raise RuntimeError("Ayodo token is not configured")
    email = addon_email()
    if not email:
        raise RuntimeError("Ayodo email is not configured")

    file_name = safe_backup_upload_name(backup_name, slug)
    tmp_path = download_backup_to_temp(slug)
    try:
        with open(tmp_path, "rb") as backup_file:
            if progress_callback:
                progress_callback(5)
            response = requests.post(
                f"{AYODO_API_URL}/connect/backups",
                data={
                    "token": token,
                    "email": email,
                    "name": file_name,
                },
                files={
                    "file": (file_name, backup_file, "application/octet-stream"),
                },
                timeout=BACKUP_UPLOAD_TIMEOUT_SECONDS,
            )
        if response.status_code >= 400:
            logging.error(
                "Ayodo backup upload failed: status=%s body=%s",
                response.status_code,
                response.text,
            )
            raise RuntimeError(response_error_message(response))
        response.raise_for_status()
        data = response.json() if response.content else {}
        return data.get("name", file_name)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def response_error_message(response):
    body = response.text.strip()
    if not body:
        return f"{response.status_code} Client Error"

    try:
        data = response.json()
    except ValueError:
        return body

    if isinstance(data, dict):
        for key in ("message", "error", "detail"):
            value = data.get(key)
            if value:
                return str(value)
        errors = data.get("errors")
        if isinstance(errors, list) and errors:
            return "; ".join(str(error) for error in errors)
        if isinstance(errors, dict) and errors:
            return "; ".join(f"{key}: {value}" for key, value in errors.items())

    return body


def job_value(job, key, default=None):
    if not isinstance(job, dict):
        return default
    if key in job:
        return job.get(key, default)
    data = job.get("data")
    if isinstance(data, dict):
        return data.get(key, default)
    return default


def job_slug(job, fallback=""):
    extra = job_value(job, "extra", {})
    if isinstance(extra, dict):
        for key in ("slug", "backup_slug", "backup"):
            if extra.get(key):
                return extra[key]
    for key in ("slug", "backup_slug", "reference"):
        value = job_value(job, key, "")
        if value:
            return value
    return fallback


def job_error_message(job):
    errors = job_value(job, "errors", None)
    if isinstance(errors, list) and errors:
        return "; ".join(str(error) for error in errors)[:220]
    if isinstance(errors, str) and errors:
        return errors[:220]
    error = job_value(job, "error", "")
    if error:
        return str(error)[:220]
    return ""


def job_progress(job):
    try:
        return min(max(int(job_value(job, "progress", 0) or 0), 0), 100)
    except (TypeError, ValueError):
        return 0


def backup_stage_key(stage):
    return str(stage or "").strip().lower().replace("-", "_")


def backup_stage_label(stage):
    key = backup_stage_key(stage)
    if "addon" in key:
        return "Аддоны"
    if "home" in key:
        return "Home Assistant"
    if "folder" in key:
        return "Папки Home Assistant"
    return str(stage or "") or "Создание локального бэкапа"


def local_backup_progress(job):
    if job_value(job, "done", False):
        return 100

    raw_progress = job_progress(job)
    key = backup_stage_key(job_value(job, "stage", ""))
    if "addon" in key:
        return max(raw_progress, 50)
    if "folder" in key:
        return max(raw_progress, 75)
    if "home" in key:
        return raw_progress
    return raw_progress


def supervisor_status_code(error):
    response = getattr(error, "response", None)
    return getattr(response, "status_code", None)


def can_poll_supervisor_jobs():
    try:
        supervisor_request("get", f"/jobs/{BACKUP_JOB_ACCESS_TEST_ID}", timeout=8)
        return True
    except requests.HTTPError as error:
        if supervisor_status_code(error) == 403:
            return False
        return True
    except requests.RequestException:
        return True


def wait_for_backup_job(job_id, fallback_slug=""):
    if not job_id:
        return fallback_slug

    while True:
        job = supervisor_request("get", f"/jobs/{job_id}", timeout=30)
        progress = local_backup_progress(job)
        stage = backup_stage_label(job_value(job, "stage", ""))
        update_backup_progress("local", progress, stage)
        update_backup_state(job_id=job_id)

        if job_value(job, "done", False):
            error = job_error_message(job)
            if error:
                raise RuntimeError(error)
            return job_slug(job, fallback_slug)

        time.sleep(BACKUP_JOB_POLL_INTERVAL_SECONDS)


def mark_backup_running(trigger):
    state = load_backup_state()
    state.update({
        "running": True,
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "last_status": "running",
        "last_error": "",
        "last_cloud_status": "",
        "last_cloud_error": "",
        "last_cloud_name": "",
        "job_id": "",
        "progress": 0,
        "progress_stage": "Подготовка",
        "phase": "local",
        "local_progress": 0,
        "local_progress_stage": "Подготовка",
        "cloud_progress": 0,
        "cloud_progress_stage": "",
        "trigger": trigger,
    })
    save_backup_state(state)
    return state


def create_homeassistant_backup(config, trigger="manual", lock_acquired=False):
    if not lock_acquired and not backup_job_lock.acquire(blocking=False):
        raise RuntimeError("Backup creation is already running")

    state = mark_backup_running(trigger)

    now = datetime.now(timezone.utc)
    backup_name = build_backup_name(now)
    use_background_job = can_poll_supervisor_jobs()
    payload = {
        "name": backup_name,
        "compressed": bool(config.get("compressed", True)),
        "location": None,
        "homeassistant_exclude_database": bool(config.get("exclude_database", True)),
    }
    if use_background_job:
        payload["background"] = True
    if config.get("password"):
        payload["password"] = config["password"]

    try:
        if not use_background_job:
            update_backup_progress("local", 5, "Создание локального бэкапа")
        result = supervisor_request(
            "post",
            "/backups/new/full",
            json=payload,
            timeout=BACKUP_REQUEST_TIMEOUT_SECONDS,
        )
        job_id = result.get("job_id", "")
        slug = result.get("slug", "")
        if job_id:
            update_backup_state(job_id=job_id)
            update_backup_progress("local", 1, "Создание локального бэкапа")
            slug = wait_for_backup_job(job_id, slug)
        else:
            update_backup_progress("local", 100, "Локальный бэкап создан")
        if not slug:
            raise RuntimeError("Backup job finished without slug")
        update_backup_progress("local", 100, "Локальный бэкап создан")
        append_backup_history({
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "status": "success",
            "message": "Backup created locally",
            "name": backup_name,
            "slug": slug,
            "trigger": trigger,
        })
        cloud_status = "skipped"
        cloud_error = ""
        cloud_name = ""

        if config.get("cloud_upload"):
            try:
                update_backup_progress("cloud", 0, "Подготовка загрузки")
                cloud_name = upload_backup_to_cloud(
                    slug,
                    backup_name,
                    lambda percent: update_backup_progress("cloud", percent, "Загрузка в облако Ayodo"),
                )
                update_backup_progress("cloud", 100, "Загрузка завершена")
                cloud_status = "success"
                append_backup_history({
                    "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "status": "success",
                    "message": "Backup uploaded to Ayodo cloud",
                    "name": cloud_name,
                    "slug": slug,
                    "trigger": trigger,
                })
            except Exception as upload_error:
                logging.exception(upload_error)
                cloud_status = "error"
                cloud_error = str(upload_error)[:1000]
                update_backup_state(
                    phase="cloud",
                    progress_stage="Ошибка загрузки в облако Ayodo",
                    cloud_progress_stage="Ошибка загрузки в облако Ayodo",
                )
                append_backup_history({
                    "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "status": "error",
                    "message": "Backup cloud upload failed",
                    "error": cloud_error,
                    "name": backup_name,
                    "slug": slug,
                    "trigger": trigger,
                })

        state = load_backup_state()
        state.update({
            "running": False,
            "last_run_at": now.isoformat(timespec="seconds"),
            "last_status": "success",
            "last_error": "",
            "last_slug": slug,
            "last_name": backup_name,
            "last_cloud_status": cloud_status,
            "last_cloud_error": cloud_error,
            "last_cloud_name": cloud_name,
            "job_id": job_id,
            "progress": 100,
            "progress_stage": "Готово",
            "phase": "done",
            "local_progress": 100,
            "local_progress_stage": "Локальный бэкап создан",
            "cloud_progress": 100 if cloud_status == "success" else state.get("cloud_progress", 0),
            "cloud_progress_stage": "Загрузка завершена" if cloud_status == "success" else state.get("cloud_progress_stage", ""),
            "trigger": trigger,
        })
    except Exception as e:
        logging.exception(e)
        state.update({
            "running": False,
            "last_status": "error",
            "last_error": str(e)[:220],
            "progress": 0,
            "progress_stage": "Ошибка",
            "phase": "error",
            "trigger": trigger,
        })
        append_backup_history({
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "status": "error",
            "message": "Backup creation failed",
            "error": state["last_error"],
            "trigger": trigger,
        })
    finally:
        save_backup_state(state)
        backup_job_lock.release()


def start_backup_job(trigger="manual"):
    if not backup_job_lock.acquire(blocking=False):
        return False
    try:
        config = load_backup_config()
        mark_backup_running(trigger)
        worker = threading.Thread(target=create_homeassistant_backup, args=(config, trigger, True), daemon=True)
        worker.start()
        return True
    except Exception:
        backup_job_lock.release()
        raise


def backup_time_today(config, now):
    hour, minute = [int(part) for part in config.get("time", "03:00").split(":", 1)]
    return now.replace(hour=hour, minute=minute, second=0, microsecond=0)


def should_run_backup(config, state, now):
    if not config.get("enabled"):
        return False
    if state.get("running") or backup_job_lock.locked():
        return False

    last_run = parse_event_datetime(state.get("last_run_at", ""))
    if last_run:
        last_run = last_run.astimezone(now.tzinfo)

    target = backup_time_today(config, now)
    if config.get("frequency") == "weekly":
        days_back = (now.weekday() - int(config.get("weekday", 0))) % 7
        target = target - timedelta(days=days_back)

    if now < target:
        return False
    return last_run is None or last_run < target


def next_backup_run(config, state):
    if not config.get("enabled"):
        return ""

    now = datetime.now().astimezone()
    last_run = parse_event_datetime(state.get("last_run_at", ""))
    if last_run:
        last_run = last_run.astimezone(now.tzinfo)

    target = backup_time_today(config, now)
    if config.get("frequency") == "weekly":
        days_ahead = (int(config.get("weekday", 0)) - now.weekday()) % 7
        target = target + timedelta(days=days_ahead)
        if target <= now:
            target = target + timedelta(days=7)
    elif target <= now:
        target = target + timedelta(days=1)

    return target.strftime("%d.%m %H:%M")


def backup_frequency_label(config):
    if config.get("frequency") == "weekly":
        weekdays = ["понедельникам", "вторникам", "средам", "четвергам", "пятницам", "субботам", "воскресеньям"]
        return f"по {weekdays[int(config.get('weekday', 0))]} в {config.get('time', '03:00')}"
    return f"ежедневно в {config.get('time', '03:00')}"


def load_supervisor_backups(limit=8):
    try:
        data = supervisor_request("get", "/backups", timeout=8)
    except Exception as e:
        return [], str(e)[:220]

    backups = data.get("backups", [])
    backups.sort(key=lambda item: item.get("date", ""), reverse=True)
    result = []
    for item in backups[:limit]:
        result.append({
            "slug": item.get("slug", ""),
            "name": item.get("name", ""),
            "date": format_event_time(item.get("date", "")),
            "type": "полный" if item.get("type") == "full" else "частичный",
            "size": format_backup_size(item.get("size")),
            "protected": bool(item.get("protected")),
        })
    return result, ""


def build_backup_summary():
    config = load_backup_config()
    state = load_backup_state()
    backups, api_error = load_supervisor_backups()
    cloud_slugs = cloud_uploaded_backup_slugs()
    for backup in backups:
        backup["cloud_uploaded"] = backup.get("slug") in cloud_slugs

    return {
        "config": config,
        "state": state,
        "history": load_backup_history(),
        "local_backups": backups,
        "api_error": api_error,
        "next_run": next_backup_run(config, state),
        "frequency_label": backup_frequency_label(config),
        "token_configured": addon_token_configured(),
    }


def backup_worker():
    time.sleep(30)
    while True:
        try:
            config = load_backup_config()
            state = load_backup_state()
            if should_run_backup(config, state, datetime.now().astimezone()):
                create_homeassistant_backup(config, "schedule")
        except Exception as e:
            logging.exception(e)
        time.sleep(BACKUP_WORKER_INTERVAL_SECONDS)


def start_backup_worker():
    worker = threading.Thread(target=backup_worker, daemon=True)
    worker.start()
