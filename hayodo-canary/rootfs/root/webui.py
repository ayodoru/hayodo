import os

from ayodo_webui.app import create_app
from ayodo_webui.backups import start_backup_worker
from ayodo_webui.healthchecks import start_healthcheck_worker

app = create_app()


# Home Assistant ingress starts on port 8099
if __name__ == "__main__":
    from waitress import serve

    start_healthcheck_worker()
    start_backup_worker()
    host = os.environ.get("AYODO_WEBUI_HOST", "127.0.0.1")
    port = int(os.environ.get("AYODO_WEBUI_PORT", "8099"))
    serve(app, host=host, port=port)
