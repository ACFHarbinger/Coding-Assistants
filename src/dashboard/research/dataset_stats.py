"""Read-only ``GET /research/datasets``: E8 dataset-screen summaries under the data root.

The E8 dataset screen (Kimi Cross, 2026-12-02) writes three files into one output directory:
``e8_manifest.json`` (the rows that passed the deny/quality/caption screen), ``e8_review.json``
(rows a human should clear) and ``e8_counts.json`` (stage counts). Nothing in this module writes:
it only finds those manifests under ``$ROGUE_PLAY_DATA`` (depth-limited walk, so a large data
root is cheap) and folds the counts into one row per output directory. The row carries the
directory *name relative to the data root* and never an absolute path, so the dashboard does not
leak machine layout.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path

from src.shared.errors import JobError

JSON = "application/json; charset=utf-8"
DATA_ENV = "ROGUE_PLAY_DATA"
_MAX_DEPTH = 4
_MAX_DATASETS = 40


def data_root() -> Path:
    raw = os.environ.get(DATA_ENV, "").strip()
    return Path(raw).expanduser() if raw else Path.home() / "RoguePlay-Data"


def _walk_manifests(root: Path):
    """Yield ``e8_manifest.json`` paths up to ``_MAX_DEPTH`` below ``root`` (sorted, no symlinks)."""
    base_depth = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        here = Path(dirpath)
        if len(here.parts) - base_depth >= _MAX_DEPTH:
            dirnames[:] = []
            continue
        dirnames.sort()
        if "e8_manifest.json" in filenames:
            yield here / "e8_manifest.json"


def _read_json(path: Path) -> dict:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise JobError(f"cannot read {path.name}", 500) from exc
    if not isinstance(doc, dict):
        raise JobError(f"{path.name} is not an object", 500)
    return doc


def _counts(directory: Path) -> dict:
    path = directory / "e8_counts.json"
    if not path.is_file() or path.is_symlink():
        return {}
    doc = _read_json(path)
    raw = doc.get("counts")
    if not isinstance(raw, dict):
        return {}
    return {str(key): int(value) for key, value in raw.items() if isinstance(value, (int, float))}


def _row(directory: Path, manifest: dict, root: Path) -> dict:
    counts = _counts(directory)
    rows = manifest.get("rows")
    created = manifest.get("created_at") if isinstance(manifest.get("created_at"), str) else ""
    review_n = 0
    review_path = directory / "e8_review.json"
    if review_path.is_file() and not review_path.is_symlink():
        try:
            review = _read_json(review_path)
            if isinstance(review.get("rows"), list):
                review_n = len(review["rows"])
        except JobError:
            review_n = 0
    label = str(directory.relative_to(root)) if directory != root else "."
    return {
        "name": directory.name,
        "path": label,
        "created_at": created,
        "total": counts.get("total", len(rows) if isinstance(rows, list) else 0),
        "pass": counts.get("pass", len(rows) if isinstance(rows, list) else 0),
        "review": counts.get("review", review_n),
        "excluded": counts.get("excluded", 0),
        "manifest_rows": len(rows) if isinstance(rows, list) else 0,
    }


def report(root: Path | str | None = None, now: datetime | None = None) -> dict:
    base = Path(root).expanduser() if root else data_root()
    now = now or datetime.now(UTC)
    datasets: list[dict] = []
    if not base.is_dir():
        return {"root": base.name, "generated_at": now.isoformat(timespec="seconds"), "datasets": []}
    for manifest_path in _walk_manifests(base):
        directory = manifest_path.parent
        try:
            manifest = _read_json(manifest_path)
        except JobError:
            continue
        datasets.append(_row(directory, manifest, base))
        if len(datasets) >= _MAX_DATASETS:
            break
    datasets.sort(key=lambda row: (str(row.get("created_at") or ""), str(row.get("path") or "")), reverse=True)
    return {"root": base.name, "generated_at": now.isoformat(timespec="seconds"), "datasets": datasets}


def claims(method: str, path: str) -> bool:
    return method == "GET" and path == "/research/datasets"


def handle(method: str, path: str, query: dict[str, list[str]], body: dict | None) -> tuple[int, dict, str]:
    if not claims(method, path):
        raise JobError("not found", 404)
    return 200, report(), JSON
