import os

from flask import Flask, jsonify, redirect, render_template, request

from .access import access_summary, load_access_status
from .backups import (
    build_backup_summary,
    load_backup_config,
    load_backup_state,
    sanitize_backup_config,
    save_backup_config,
    start_backup_job,
)
from .certificates import load_cert_info
from .events import (
    EVENT_PAGE_SIZE,
    build_event_chart,
    cleanup_old_events,
    event_page,
    load_events,
)
from .healthchecks import (
    build_health_summary,
    load_healthcheck_config,
    load_healthchecks,
    save_healthcheck_config,
)
from .metadata import addon_version
from .theme import default_theme


def redirect_back(fragment=""):
    referrer = request.headers.get("Referer", "")
    if referrer:
        target = referrer.split("#", 1)[0]
        if fragment:
            target = f"{target}#{fragment}"
        return redirect(target)
    return redirect(f"./#{fragment}" if fragment else "./")


def wants_json_response():
    return request.is_json or "application/json" in request.headers.get("Accept", "")


def create_app():
    template_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    app = Flask(__name__, template_folder=template_dir)

    @app.route("/")
    def index():
        theme = default_theme()
        status = load_access_status()
        events = load_events(limit=None)
        access = access_summary(status, events)
        if access["state"] == "connect_not_approved":
            return render_template(
                "connect_not_approved.html",
                access=access,
                version=addon_version(),
                status=status,
                theme=theme,
            )

        certs = load_cert_info()
        initial_events = event_page(events)
        chart = build_event_chart(events)
        health = build_health_summary(load_healthchecks(), status, request.args.get("health_period", ""))
        backup = build_backup_summary()

        return render_template(
            "ayodo.html",
            access=access,
            backup=backup,
            chart=chart,
            certs=certs,
            events=initial_events["events"],
            events_has_more=initial_events["has_more"],
            events_next_offset=initial_events["next_offset"],
            health=health,
            version=addon_version(),
            status=status,
            theme=theme,
        )

    @app.route("/events")
    def events_api():
        try:
            offset = max(0, int(request.args.get("offset", 0)))
        except ValueError:
            offset = 0

        try:
            limit = int(request.args.get("limit", EVENT_PAGE_SIZE))
        except ValueError:
            limit = EVENT_PAGE_SIZE
        limit = min(max(limit, 1), 100)

        date_filter = request.args.get("date", "")
        page = event_page(load_events(limit=None), offset=offset, limit=limit, date_filter=date_filter)
        return jsonify(page)

    @app.route("/health")
    def health_api():
        status = load_access_status()
        health = build_health_summary(load_healthchecks(), status, request.args.get("health_period", ""))
        return jsonify(health)

    @app.route("/cleanup-events", methods=["POST"])
    def cleanup_events():
        cleanup_old_events(days=14)
        return redirect_back()

    @app.route("/toggle-healthcheck", methods=["POST"])
    def toggle_healthcheck():
        enabled = not load_healthcheck_config().get("enabled", True)
        save_healthcheck_config(enabled)
        return redirect_back()

    @app.route("/backups/config", methods=["POST"])
    def backup_config_api():
        current_config = load_backup_config()
        payload = request.get_json(silent=True) if request.is_json else None
        data = payload if isinstance(payload, dict) else request.form
        next_config = sanitize_backup_config(data)
        if data.get("clear_password"):
            next_config["password"] = ""
        elif not data.get("password") and current_config.get("password"):
            next_config["password"] = current_config["password"]
        save_backup_config(next_config)
        if wants_json_response():
            return jsonify({"ok": True, "reload": True, "hash": "backups"})
        return redirect_back("backups")

    @app.route("/backups/create", methods=["POST"])
    def backup_create_api():
        started = start_backup_job("manual")
        if wants_json_response():
            return jsonify({"ok": True, "started": started, "reload": True, "hash": "backups"})
        return redirect_back("backups")

    @app.route("/backups/status")
    def backup_status_api():
        return jsonify(load_backup_state())

    return app
