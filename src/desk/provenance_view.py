"""Read the art runner's provenance log. This module does not append to it."""

from __future__ import annotations

import json

from src.artlab.jobs import repo_root


def provenance(limit: int = 40) -> dict:
    if isinstance(limit, bool) or not isinstance(limit, int):
        limit = 40
    limit = min(max(limit, 1), 200)
    path = repo_root() / "game" / "tools" / "art" / "comfyui" / "provenance.jsonl"
    if not path.is_file():
        return {"rows": [], "path": str(path), "missing": True}
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            rows.append({"error": "unreadable provenance row"})
            continue
        if isinstance(value, dict):
            rows.append(value)
    return {"rows": rows[-limit:], "path": str(path), "missing": False}
