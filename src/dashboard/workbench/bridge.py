"""Read-only bridge from the workbench launcher's run tree into the L4/L5 viewers.

The L2 launcher (``workbench_runs.py``) records every run under
``<data>/workbench/runs/<id>/`` (``run.json`` plus optional ``metrics.jsonl``,
``config.json``, ``score_<split>_t1.json`` and ``study.json``). L4 analytics, the
run index, the training list and the L5 HPO study viewer also list those runs, each
marked ``source: "workbench"`` and named ``wb-<id>`` (the record's own name is
returned as ``title``).

Runs whose record has ``dry_run: true`` are placeholders, not measurements. They
are hidden unless the route is called with ``include_dry_runs=1`` (also ``true``
or ``yes``). A run asked for by its exact name is always served.

Nothing here writes. The root follows ``ROGUE_PLAY_DATA`` like the launcher.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from pathlib import Path

from src.dashboard.workbench import runs as workbench_runs

SOURCE = "workbench"
PREFIX = "wb-"
_ID = re.compile(r"^[a-f0-9]{12,32}$")
_TRUE = {"1", "true", "yes", "on"}


def want_dry(query: dict[str, list[str]] | None) -> bool:
    """True when the query carries ``include_dry_runs=1`` (or true/yes/on)."""
    raw = ((query or {}).get("include_dry_runs") or [""])[0]
    return str(raw).strip().lower() in _TRUE


def runs_dir() -> Path:
    return workbench_runs.default_workbench_root() / "runs"


def _record(path: Path) -> dict | None:
    try:
        doc = json.loads((path / "run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None
    return doc if isinstance(doc, dict) else None


def _safe_dir(root: Path, run_id: str) -> Path | None:
    path = root / run_id
    try:
        if path.is_symlink() or not path.is_dir() or path.resolve(strict=True).parent != root.resolve():
            return None
    except OSError:
        return None
    return path


def resolve(name: str) -> tuple[Path, dict] | None:
    """The run dir and record for ``wb-<id>``, or None (unknown, malformed, outside the root)."""
    if not isinstance(name, str) or not name.startswith(PREFIX):
        return None
    run_id = name[len(PREFIX):]
    if not _ID.fullmatch(run_id):
        return None
    path = _safe_dir(runs_dir(), run_id)
    rec = _record(path) if path is not None else None
    return (path, rec) if path is not None and rec is not None else None


def iter_runs(include_dry_runs: bool = False, exclude_roots: Iterable[Path] = ()) -> list[tuple[str, Path, dict]]:
    """``(name, run dir, record)`` for each recorded run, dry-run placeholders only when asked.

    ``exclude_roots``: roots the caller already lists itself. When the workbench runs dir is
    one of them (a viewer root pointed straight at it) nothing is returned, so a run is
    never listed twice, once plain and once as ``wb-<id>``.
    """
    root = runs_dir()
    out: list[tuple[str, Path, dict]] = []
    if not root.is_dir():
        return out
    resolved = root.resolve()
    for other in exclude_roots:
        try:
            if Path(other).resolve() == resolved:
                return out
        except OSError:
            continue
    for child in sorted(root.iterdir(), key=lambda p: p.name):
        if not _ID.fullmatch(child.name):
            continue
        path = _safe_dir(root, child.name)
        rec = _record(path) if path is not None else None
        if path is None or rec is None:
            continue
        if rec.get("dry_run") and not include_dry_runs:
            continue
        out.append((PREFIX + child.name, path, rec))
    return out


def marker(name: str, rec: dict) -> dict:
    """Fields every bridged row carries."""
    title = rec.get("name")
    return {
        "source": SOURCE,
        "dry_run": bool(rec.get("dry_run")),
        "title": title if isinstance(title, str) else name,
        "status": rec.get("status") if isinstance(rec.get("status"), str) else None,
    }
