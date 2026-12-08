"""Blind best-of-four sheets and append-only overseer pick records."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import secrets
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from src.dashboard.research import runs as research_runs
from src.shared.errors import JobError
from src.shared.paths import data_root

_LOCK = threading.Lock()
_SET_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")
_REVIEWER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.-]{0,39}$")
REJECT_REASONS = (
    "anatomy",
    "identity",
    "line_art",
    "cel_shading",
    "detail",
    "composition",
    "other",
)


def _folder() -> Path:
    path = data_root() / "dashboard" / "best_of_four"
    path.mkdir(parents=True, exist_ok=True)
    return path


def log_path() -> Path:
    return _folder() / "picks.jsonl"


def _sheet_path(sheet_id: str) -> Path:
    try:
        parsed = uuid.UUID(sheet_id)
    except (ValueError, AttributeError, TypeError) as exc:
        raise JobError("invalid sheet id") from exc
    if str(parsed) != sheet_id:
        raise JobError("invalid sheet id")
    return _folder() / "sheets" / f"{sheet_id}.json"


def _number(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _candidate(raw: object) -> dict:
    if not isinstance(raw, dict):
        raise JobError("each candidate must be an object")
    run = raw.get("run")
    file = raw.get("file")
    recipe = raw.get("recipe")
    seed = raw.get("seed")
    if not isinstance(run, str) or not run or not isinstance(file, str) or not file:
        raise JobError("candidate run and file are required")
    if not isinstance(recipe, str) or not recipe.strip() or len(recipe) > 200:
        raise JobError("candidate recipe must be 1-200 characters")
    if type(seed) is not int:
        raise JobError("candidate seed must be an integer")
    checked = research_runs.get_run(run).get("t1", {})
    if checked.get(file) is not True:
        raise JobError(f"{file}: only T1-checked run images may enter a pick sheet", 403)
    image = research_runs.image_bytes(run, file, "run")
    scores_raw = raw.get("scores")
    if not isinstance(scores_raw, dict) or not scores_raw:
        raise JobError("candidate scores must be a non-empty object")
    scores = {}
    for name, value in scores_raw.items():
        if not isinstance(name, str) or not name or len(name) > 80 or not _number(value):
            raise JobError("score names must be text and values must be finite numbers")
        scores[name] = value
    return {
        "run": run,
        "file": file,
        "recipe": recipe.strip(),
        "seed": seed,
        "scores": scores,
        "image_sha256": hashlib.sha256(image).hexdigest(),
    }


def create_sheet(payload: dict) -> dict:
    set_id = payload.get("set_id")
    candidates_raw = payload.get("candidates")
    if not isinstance(set_id, str) or not _SET_ID.fullmatch(set_id):
        raise JobError("set_id must be a short identifier using letters, digits, dot, dash or underscore")
    if not isinstance(candidates_raw, list) or len(candidates_raw) != 4:
        raise JobError("exactly four candidates are required")
    candidates = [_candidate(raw) for raw in candidates_raw]
    if len({(c["run"], c["file"]) for c in candidates}) != 4:
        raise JobError("the four candidates must be distinct images")
    order = list(range(4))
    secrets.SystemRandom().shuffle(order)
    sheet_id = str(uuid.uuid4())
    sheet = {"sheet_id": sheet_id, "set_id": set_id, "candidates": candidates, "order": order,
             "created_at": datetime.now(timezone.utc).isoformat()}
    path = _sheet_path(sheet_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sheet, indent=1) + "\n", encoding="utf-8")
    return _public_sheet(sheet)


def _load_sheet(sheet_id: str) -> dict:
    path = _sheet_path(sheet_id)
    if not path.is_file():
        raise JobError("unknown pick sheet", 404)
    sheet = json.loads(path.read_text(encoding="utf-8"))
    if sorted(sheet.get("order", [])) != [0, 1, 2, 3] or len(sheet.get("candidates", [])) != 4:
        raise JobError("pick sheet is invalid", 500)
    return sheet


def _public_sheet(sheet: dict) -> dict:
    return {
        "sheet_id": sheet["sheet_id"],
        "set_id": sheet["set_id"],
        "order": [slot + 1 for slot in range(4)],
        "reject_reasons": list(REJECT_REASONS),
    }


def image_bytes(sheet_id: str, slot: int) -> bytes:
    if type(slot) is not int or not 1 <= slot <= 4:
        raise JobError("slot must be an integer from 1 to 4")
    sheet = _load_sheet(sheet_id)
    candidate = sheet["candidates"][sheet["order"][slot - 1]]
    image = research_runs.image_bytes(candidate["run"], candidate["file"], "run")
    if hashlib.sha256(image).hexdigest() != candidate["image_sha256"]:
        raise JobError("candidate image changed after the sheet was created", 409)
    return image


def sheet_ids() -> list[str]:
    """Every readable sheet id, oldest first (the queue order)."""
    folder = _folder() / "sheets"
    found = []
    if folder.is_dir():
        for path in folder.glob("*.json"):
            try:
                sheet = json.loads(path.read_text(encoding="utf-8"))
                created = sheet.get("created_at") or ""
                if sheet.get("sheet_id") != path.stem:
                    continue
            except (OSError, ValueError, AttributeError):
                continue
            found.append((created, path.stat().st_mtime, path.stem))
    return [sheet_id for _created, _mtime, sheet_id in sorted(found)]


def progress() -> dict:
    """Queue progress. Counts only: nothing here can reveal a recipe, seed, run or file."""
    ids = sheet_ids()
    picked = _picked_ids()
    return {"picked": sum(1 for sheet_id in ids if sheet_id in picked), "total": len(ids)}


def next_sheet() -> dict:
    """The oldest sheet with no logged pick, in its public (blind) form, plus the progress."""
    picked = _picked_ids()
    for sheet_id in sheet_ids():
        if sheet_id not in picked:
            return {"sheet": _public_sheet(_load_sheet(sheet_id)), "progress": progress()}
    return {"sheet": None, "progress": progress()}


def _picked_ids() -> set[str]:
    path = log_path()
    picked = set()
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                picked.add(json.loads(line)["sheet_id"])
    return picked


def record_pick(payload: dict) -> dict:
    sheet_id = payload.get("sheet_id")
    reviewer = payload.get("reviewer")
    selected_slot = payload.get("selected_slot")
    reason = payload.get("reject_reason") or ""
    if not isinstance(reviewer, str) or not _REVIEWER.fullmatch(reviewer):
        raise JobError("reviewer name must be 1-40 letters, digits, spaces, dot, dash or underscore")
    if type(selected_slot) is not int or not 0 <= selected_slot <= 4:
        raise JobError("selected_slot must be 0 for reject-all or a slot from 1 to 4")
    if selected_slot == 0 and reason not in REJECT_REASONS:
        raise JobError("reject-all needs a valid reject_reason")
    if selected_slot != 0 and reason:
        raise JobError("reject_reason is only valid for reject-all")
    with _LOCK:
        sheet = _load_sheet(sheet_id)
        if sheet_id in _picked_ids():
            raise JobError("this pick sheet is already logged", 409)
        candidates = []
        for slot, index in enumerate(sheet["order"], 1):
            candidate = sheet["candidates"][index]
            candidates.append({"slot": slot, **candidate})
        row = {
            "type": "rp-blind4-pick@1",
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "sheet_id": sheet_id,
            "set_id": sheet["set_id"],
            "reviewer": reviewer,
            "selected_slot": selected_slot,
            "reject_reason": reason or None,
            "candidates": candidates,
        }
        encoded = (json.dumps(row, separators=(",", ":")) + "\n").encode("utf-8")
        fd = os.open(log_path(), os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "ab") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        count = len(_picked_ids())
    return {"logged": True, "sheet_id": sheet_id, "selected_slot": selected_slot, "pick_count": count}
