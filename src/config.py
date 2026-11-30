"""Flat YAML settings for the dashboard. The file is ``control/config/default.yaml``."""

from __future__ import annotations

from pathlib import Path

_DEFAULTS = {
    "host": "127.0.0.1",
    "port": "8877",
    "comfy_url": "http://127.0.0.1:8188",
    "llama_port": "9933",
    # Comma-separated. Empty means only the server's own loopback origin and loopback Host names.
    "allowed_origins": "",
    "allowed_hosts": "",
}


def config_path() -> Path:
    return Path(__file__).resolve().parents[1] / "config" / "default.yaml"


def load_config() -> dict[str, str]:
    values = dict(_DEFAULTS)
    path = config_path()
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key in values and value:
            values[key] = value
    return values


def port() -> int:
    return int(load_config()["port"])


def host() -> str:
    return load_config()["host"]


def allowed(key: str) -> frozenset[str]:
    """The ``allowed_origins`` or ``allowed_hosts`` list, lower-cased, without trailing slashes."""
    items = load_config()[key].split(",")
    return frozenset(item.strip().lower().rstrip("/") for item in items if item.strip())
