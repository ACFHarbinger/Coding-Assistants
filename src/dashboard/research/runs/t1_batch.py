"""Overseer bulk T1 checks for one shot and seed across every run that rendered it.

A preview lists the images. ``apply`` writes ``t1_checked.json`` only for those that
are not already true, and stores enough of the previous values to undo just that
batch. Nothing here marks T1 on its own: the dashboard confirm dialog is the only
caller, after the overseer clicks through it.
"""

from __future__ import annotations

import json
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from src.dashboard.research.runs import paths as run_paths
from src.dashboard.research.runs.runs import save_t1
from src.shared.errors import JobError
from src.shared.paths import data_root

_SHOT = run_paths._SHOT
_SEED = re.compile(r"^[0-9]+$")
_BATCH = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_LOCK = threading.Lock()


def _folder() -> Path:
    path = data_root() / "dashboard" / "t1_batches"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _batch_path(batch_id: str) -> Path:
    if not isinstance(batch_id, str) or not _BATCH.fullmatch(batch_id):
        raise JobError("invalid batch id")
    return _folder() / f"{batch_id}.json"


def _seed(value: object) -> int:
    if type(value) is int and not isinstance(value, bool) and 0 <= value <= 2_147_483_647:
        return value
    if isinstance(value, str) and _SEED.fullmatch(value):
        return _seed(int(value))
    raise JobError("seed must be an integer")


def _target(shot: object, seed: object) -> tuple[str, int, str]:
    if not isinstance(shot, str) or not _SHOT.fullmatch(shot):
        raise JobError("shot must be a short identifier")
    seed = _seed(seed)
    file = f"{shot}_s{seed}.png"
    if not run_paths._IMAGE_FILE.fullmatch(file):
        raise JobError("shot and seed do not name a run image")
    return shot, seed, file


def _images(file: str) -> list[dict]:
    root = run_paths.runs_root()
    rows = []
    if not root.is_dir():
        return rows
    for path in sorted(root.iterdir(), key=lambda p: p.name):
        if not run_paths._is_run(path):
            continue
        images = run_paths._pngs(run_paths._images_dir(path))
        if file not in images:
            continue
        rows.append({
            "run": path.name,
            "file": file,
            "checked": run_paths._t1_map(path).get(file) is True,
        })
    return rows


def preview(shot: object, seed: object) -> dict:
    """Images of this shot and seed, and how many are not yet T1-checked. Read-only."""
    shot, seed, file = _target(shot, seed)
    images = _images(file)
    already = sum(1 for row in images if row["checked"])
    return {
        "shot": shot,
        "seed": seed,
        "file": file,
        "count": len(images),
        "already_checked": already,
        "would_mark": len(images) - already,
        "images": images,
    }


def apply(payload: dict) -> dict:
    """Mark every listed image T1-checked. Already-true images are left alone."""
    if not isinstance(payload, dict):
        raise JobError("body must be an object")
    with _LOCK:
        view = preview(payload.get("shot"), payload.get("seed"))
        changes = []
        for row in view["images"]:
            if row["checked"]:
                continue
            run = run_paths.run_dir(row["run"])
            previous = run_paths._t1_map(run).get(row["file"])
            save_t1(row["run"], {row["file"]: True})
            changes.append({
                "run": row["run"],
                "file": row["file"],
                "previous": False if previous is False else None,
            })
        batch_id = None
        if changes:
            batch_id = str(uuid.uuid4())
            record = {
                "batch_id": batch_id,
                "shot": view["shot"],
                "seed": view["seed"],
                "file": view["file"],
                "recorded_at": datetime.now(timezone.utc).isoformat(),
                "undone": False,
                "changes": changes,
            }
            encoded = (json.dumps(record, indent=1) + "\n").encode("utf-8")
            path = _batch_path(batch_id)
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
        return {
            "batch_id": batch_id,
            "shot": view["shot"],
            "seed": view["seed"],
            "file": view["file"],
            "count": view["count"],
            "already_checked": view["already_checked"],
            "marked": len(changes),
            "images": view["images"],
        }


def undo(payload: dict) -> dict:
    """Restore the T1 values this batch changed. A second undo is refused."""
    if not isinstance(payload, dict):
        raise JobError("body must be an object")
    path = _batch_path(payload.get("batch_id"))
    with _LOCK:
        if not path.is_file():
            raise JobError("unknown T1 batch", 404)
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("undone") is True:
            raise JobError("this batch has already been undone", 409)
        restored = 0
        for change in record.get("changes") or []:
            run, file = change.get("run"), change.get("file")
            previous = change.get("previous")
            if not isinstance(run, str) or not isinstance(file, str):
                continue
            value = False if previous is not True else True
            save_t1(run, {file: value})
            restored += 1
        record["undone"] = True
        path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
        return {
            "batch_id": record["batch_id"],
            "undone": True,
            "restored": restored,
            "shot": record.get("shot"),
            "seed": record.get("seed"),
            "file": record.get("file"),
        }
