import os

import requests


def supervisor_headers():
    token = os.environ.get("SUPERVISOR_TOKEN", "")
    if not token:
        raise RuntimeError("SUPERVISOR_TOKEN is not available")
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def supervisor_request(method, path, **kwargs):
    response = requests.request(
        method,
        f"http://supervisor{path}",
        headers=supervisor_headers(),
        **kwargs,
    )
    response.raise_for_status()
    if response.content:
        data = response.json()
        if isinstance(data, dict) and isinstance(data.get("data"), dict):
            return data["data"]
        return data
    return {}


def supervisor_stream(method, path, **kwargs):
    response = requests.request(
        method,
        f"http://supervisor{path}",
        headers=supervisor_headers(),
        stream=True,
        **kwargs,
    )
    response.raise_for_status()
    return response
