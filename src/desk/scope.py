"""Paths the desk may read, and the training deny list from the model lock."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from src.artlab.jobs import JobError, data_root, repo_root

_LOCK = repo_root() / "game" / "tools" / "art" / "comfyui" / "models.lock.json"


def models_root() -> Path:
    raw = os.environ.get("COMFYUI_MODELS", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return (Path.home() / "ComfyUI-Installs" / "Hyperion" / "ComfyUI" / "models").resolve()


def allowed_path(text: str) -> Path:
    """Resolve a path the owner may point the desk at: home, repo, or data dir."""
    if not isinstance(text, str) or not text.strip():
        raise JobError("path is empty")
    if "\x00" in text:
        raise JobError("path is empty")
    resolved = Path(text).expanduser().resolve()
    roots = (Path.home().resolve(), repo_root().resolve(), data_root().resolve())
    if any(resolved == root or root in resolved.parents for root in roots):
        return resolved
    raise JobError("path is outside the home directory")


def load_lock() -> dict:
    return json.loads(_LOCK.read_text(encoding="utf-8"))


def deny_tags() -> list[str]:
    policy = load_lock().get("lora_policy") or {}
    tags = policy.get("deny_tags") or []
    return [str(tag).strip().lower().replace("_", " ") for tag in tags if str(tag).strip()]


def denied_in_text(text: str) -> list[str]:
    """Whole-word hits from lora_policy.deny_tags, same rule as the dataset gate."""
    normalized = (text or "").strip().lower().replace("_", " ")
    found = []
    for term in deny_tags():
        if re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", normalized):
            found.append(term)
    return found
