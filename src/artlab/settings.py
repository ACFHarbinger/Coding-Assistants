"""Overseer-only settings management for cloud upload switches.

Provides:
- GET /settings/cloud: Read cloud settings (overseer only, partner 403)
- PUT /settings/cloud: Update cloud settings (overseer only, partner 403)

Settings are persisted under $ROGUE_PLAY_DATA/settings/cloud.json with:
- wandb: boolean, default false
- huggingface_public: boolean, default false

Both settings are independent and default to false.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

# Default cloud settings
DEFAULT_CLOUD_SETTINGS = {
    "wandb": False,
    "huggingface_public": False,
}


def _settings_dir() -> Path:
    """Get the settings directory path."""
    base = os.environ.get("ROGUE_PLAY_DATA", "").strip()
    if not base:
        base = os.path.expanduser("~/RoguePlay-Data")
    return Path(base) / "settings"


def _cloud_settings_path() -> Path:
    """Get the cloud settings file path."""
    return _settings_dir() / "cloud.json"


def load_cloud_settings() -> dict[str, bool]:
    """Load cloud settings from disk.

    Returns:
        Dict with 'wandb' and 'huggingface_public' boolean values.
        Defaults to both False if file doesn't exist or is invalid.
    """
    path = _cloud_settings_path()
    if not path.is_file():
        return dict(DEFAULT_CLOUD_SETTINGS)

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {
            "wandb": bool(data.get("wandb", False)),
            "huggingface_public": bool(data.get("huggingface_public", False)),
        }
    except (json.JSONDecodeError, OSError):
        return dict(DEFAULT_CLOUD_SETTINGS)


def save_cloud_settings(settings: dict[str, bool]) -> None:
    """Save cloud settings to disk.

    Args:
        settings: Dict with 'wandb' and/or 'huggingface_public' keys

    Raises:
        OSError: If the file cannot be written
        ValueError: If settings contains invalid keys
    """
    # Validate keys
    valid_keys = {"wandb", "huggingface_public"}
    for key in settings:
        if key not in valid_keys:
            raise ValueError(f"Invalid cloud setting key: {key!r}; must be one of {valid_keys}")

    # Ensure directory exists
    settings_dir = _settings_dir()
    settings_dir.mkdir(parents=True, exist_ok=True)

    # Load existing settings
    current = load_cloud_settings()

    # Update with new values
    updated = dict(current)
    for key, value in settings.items():
        if isinstance(value, bool):
            updated[key] = value
        else:
            raise TypeError(f"Setting {key!r} must be a boolean, got {type(value).__name__}")

    # Write to file
    path = _cloud_settings_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(updated, f, indent=2)


def get_cloud_settings_handler(request: Any) -> tuple[int, dict[str, Any]]:
    """Handle GET /settings/cloud.

    Returns current cloud settings. Overseer-only; the route layer rejects
    partners with 403 before this runs.

    Args:
        request: The HTTP request object with auth info

    Returns:
        Tuple of (status_code, response_body)
    """
    settings = load_cloud_settings()
    return 200, {
        "ok": True,
        "cloud": settings,
    }


def put_cloud_settings_handler(request: Any, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Handle PUT /settings/cloud.

    Update cloud settings. Overseer-only; partner gets 403.

    Args:
        request: The HTTP request object with auth info
        body: Request body with cloud settings to update

    Returns:
        Tuple of (status_code, response_body)
    """
    # Check authorization - this will be handled by the caller
    # If we get here, the caller has already verified overseer role

    # Validate body
    if not isinstance(body, dict):
        return 400, {"ok": False, "error": "Request body must be a JSON object"}

    cloud = body.get("cloud")
    if cloud is None:
        return 400, {"ok": False, "error": "Missing 'cloud' field in request body"}

    if not isinstance(cloud, dict):
        return 400, {"ok": False, "error": "'cloud' must be a JSON object"}

    # Validate and save
    try:
        save_cloud_settings(cloud)
        return 200, {
            "ok": True,
            "cloud": load_cloud_settings(),
        }
    except (TypeError, ValueError) as e:
        return 400, {"ok": False, "error": str(e)}
    except OSError as e:
        return 500, {"ok": False, "error": f"Failed to save settings: {e}"}


__all__ = [
    "DEFAULT_CLOUD_SETTINGS",
    "get_cloud_settings_handler",
    "load_cloud_settings",
    "put_cloud_settings_handler",
    "save_cloud_settings",
]
