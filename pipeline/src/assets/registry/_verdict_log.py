"""Read-only dashboard verdict-log helpers shared by registry and rig/clip tools.

Extracted from ``verdict_export.py`` in modularization step S10a (#191) to break
the circular import between ``verdict_export`` and ``rig_record``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

# T123: a guide preview is approved by a `keep` on its composite.png OR its
# strip_skeleton.png (same guide directory) — both are review surfaces of one guide.
PREVIEW_STRIP = "strip_skeleton.png"


def default_log() -> Path:
    raw = os.environ.get("ROGUE_PLAY_DATA", "").strip()
    root = Path(raw).expanduser() if raw else Path.home() / "RoguePlay-Data"
    return root / "media" / "verdicts.jsonl"


def load_verdicts(log: Path, root: str = "clips") -> list[dict[str, Any]]:
    if not log.is_file():
        return []
    rows = []
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("root") == root:
            rows.append(row)
    return rows


def load_rig_verdicts(log: Path) -> list[dict[str, Any]]:
    """Dashboard verdict rows for rig clips (log root "rigs", T139)."""
    return load_verdicts(log, root="rigs")


def latest_per_path(
    rows: list[dict[str, Any]], suffix: str | None = None
) -> dict[str, dict[str, Any]]:
    """clips-relative path -> newest verdict row (by ts, then log order).

    With ``suffix`` (e.g. ".ogv") only paths ending in it are indexed.
    """
    latest: dict[str, dict[str, Any]] = {}
    for row in rows:
        rel = str(row.get("path", ""))
        if suffix is not None and not rel.endswith(suffix):
            continue
        current = latest.get(rel)
        if current is None or int(row.get("ts", 0)) >= int(current.get("ts", 0)):
            latest[rel] = row
    return latest


def latest_per_ogv(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """ogv path relative to the clips root -> newest verdict row (by ts, then log order)."""
    return latest_per_path(rows, suffix=".ogv")


def guide_preview_paths(preview: str) -> list[str]:
    """All clips-relative paths whose verdict speaks for one guide preview."""
    directory = preview.rsplit("/", 1)[0] if "/" in preview else "."
    return [preview, f"{directory}/{PREVIEW_STRIP}"]


def guide_verdict(preview: str, log: Path) -> dict[str, Any] | None:
    """Newest verdict row across a guide's preview surfaces (composite + strip), or None."""
    latest = latest_per_path(load_verdicts(log))
    best: dict[str, Any] | None = None
    for path in guide_preview_paths(preview):
        row = latest.get(path)
        if row is not None and (best is None or int(row.get("ts", 0)) >= int(best.get("ts", 0))):
            best = row
    return best
