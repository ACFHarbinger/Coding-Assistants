"""Paths the dashboard may read, and the model ledger."""

from __future__ import annotations

import csv
import os
from pathlib import Path

from common.paths import repo_root

from src.shared.errors import JobError
from src.shared.paths import data_root

_LEDGER = repo_root() / "pipeline" / "data" / "generation" / "models-ledger.csv"


def models_root() -> Path:
    raw = os.environ.get("COMFYUI_MODELS", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return (Path.home() / "ComfyUI-Installs" / "Hyperion" / "ComfyUI" / "models").resolve()


def allowed_path(text: str) -> Path:
    """Resolve a path the overseer may point the dashboard at: home, repo, or data dir."""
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
    with _LEDGER.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    models = {}
    for row in rows:
        commercial = row.get("commercial_outputs")
        models[row["lock_key"]] = {
            "license": row.get("licence") or "",
            "commercial_use": True if commercial == "yes" else False if commercial == "no" else None,
            "source": row.get("source") or "",
            "sha256": row.get("sha256") or "",
            "notes": row.get("notes") or "",
        }
    return {"models": models}
