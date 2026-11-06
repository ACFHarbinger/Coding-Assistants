"""Read-only check of rp-comfy-segments workflows against models.lock.json."""

from __future__ import annotations

import json
from pathlib import Path

from src.artlab.jobs import repo_root

_FORMAT = "rp-comfy-segments@1"
_MODEL_SUFFIXES = (".safetensors", ".pth", ".pt", ".ckpt", ".onnx")


def _art() -> Path:
    return repo_root() / "game" / "tools" / "art" / "comfyui"


def _walk_strings(value: object) -> list[str]:
    found: list[str] = []
    if isinstance(value, str):
        found.append(value)
    elif isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str):
                found.append(key)
            found.extend(_walk_strings(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_walk_strings(item))
    return found


def _model_keys() -> set[str]:
    path = _art() / "models.lock.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    models = data.get("models") if isinstance(data, dict) else None
    if not isinstance(models, dict):
        return set()
    return {key for key in models if isinstance(key, str)}


def _known_model(text: str, keys: set[str]) -> bool:
    if text in keys:
        return True
    suffix = "/" + text
    return any(key.endswith(suffix) for key in keys)


def _is_model_reference(text: str) -> bool:
    if text.startswith("http"):
        return False
    if "/" not in text:
        return False
    return text.endswith(_MODEL_SUFFIXES)


def check_workflows() -> dict:
    directory = _art() / "workflows"
    keys = _model_keys()
    workflows = []
    paths = sorted(path for path in directory.glob("*.json") if path.is_file()) if directory.is_dir() else []
    for path in paths:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            workflows.append({"name": path.stem, "format": "", "issues": ["not a JSON object"]})
            continue
        if not isinstance(data, dict):
            workflows.append({"name": path.stem, "format": "", "issues": ["not a JSON object"]})
            continue
        raw_format = data.get("format")
        format_text = raw_format if isinstance(raw_format, str) else ""
        issues: list[str] = []
        if format_text != _FORMAT:
            issues.append(f"format is {raw_format!r}, expected {_FORMAT}")
        pipeline = data.get("pipeline")
        if not isinstance(pipeline, list) or not pipeline:
            issues.append("pipeline must be a non-empty list")
        seen: set[str] = set()
        for text in _walk_strings(data):
            if text in seen or not _is_model_reference(text):
                continue
            seen.add(text)
            if not _known_model(text, keys):
                issues.append(f"unknown model reference: {text}")
        workflows.append({"name": path.stem, "format": format_text, "issues": issues})
    return {"ok": all(not item["issues"] for item in workflows), "workflows": workflows}
