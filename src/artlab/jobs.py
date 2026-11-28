"""Human-in-the-loop art jobs.

Image bytes stay under ``$ROGUE_PLAY_DATA`` (default ``~/RoguePlay-Data``).
Nothing here writes into ``game/`` or starts ComfyUI.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import threading
import urllib.parse
import uuid
from datetime import datetime, timezone
from pathlib import Path

from src.artlab.png_edit import crop, decode_png, encode_png, rotate

JOB_ID = re.compile(r"^[a-f0-9]{32}$")
ASSET_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")
_LOCK = threading.Lock()
_SEED_MAX = 2_147_483_647
_NOTE_MAX = 2000
_PROMPT_MAX = 4000


class JobError(Exception):
    """A request the dashboard can refuse without a traceback."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


def repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def data_root() -> Path:
    raw = os.environ.get("ROGUE_PLAY_DATA", "").strip()
    root = (Path(raw).expanduser() if raw else Path.home() / "RoguePlay-Data").resolve()
    _migrate_legacy_desk_dir(root)
    return root


def _migrate_legacy_desk_dir(root: Path) -> None:
    """One-time move of ``<data>/desk/`` (pre-rename) to ``<data>/dashboard/``."""
    legacy, current = root / "desk", root / "dashboard"
    if legacy.is_dir() and not current.exists():
        try:
            legacy.rename(current)
        except OSError:
            pass


def jobs_dir() -> Path:
    path = data_root() / "artlab" / "jobs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def workflow_names() -> list[str]:
    directory = repo_root() / "pipeline" / "data" / "comfyui" / "workflows"
    if not directory.is_dir():
        return []
    names = []
    for path in sorted(directory.glob("*.json")):
        if path.is_file() and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,64}", path.stem):
            names.append(path.stem)
    return names


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _folder(job_id: str) -> Path:
    if not JOB_ID.fullmatch(job_id or ""):
        raise JobError("unknown job", 404)
    root = jobs_dir().resolve()
    folder = (root / job_id).resolve()
    if folder.parent != root:
        raise JobError("unknown job", 404)
    return folder


def _load(job_id: str) -> dict:
    path = _folder(job_id) / "job.json"
    if not path.is_file():
        raise JobError("unknown job", 404)
    return json.loads(path.read_text(encoding="utf-8"))


def _write(record: dict) -> None:
    folder = _folder(record["id"])
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder / "job.json.tmp"
    temporary.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    temporary.replace(folder / "job.json")


def _public(record: dict) -> dict:
    folder = _folder(record["id"])
    return {
        "id": record["id"],
        "workflow": record["workflow"],
        "prompt": record["prompt"],
        "seed": record["seed"],
        "asset_id": record.get("asset_id") or "",
        "status": record["status"],
        "created": record["created"],
        "note": record.get("note") or "",
        "edits": list(record.get("edits") or []),
        "image_sha256": record.get("image_sha256"),
        "width": record.get("width"),
        "height": record.get("height"),
        "has_image": (folder / "current.png").is_file(),
        "comfy": record.get("comfy"),
        "decision_at": record.get("decision_at"),
        "overseer_rating": record.get("overseer_rating"),
    }


def _require_open(record: dict) -> None:
    if record.get("status") in ("kept", "rejected"):
        raise JobError("job is already decided", 409)


def _integer(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise JobError(f"{label} must be an integer")
    return value


def list_jobs() -> list[dict]:
    with _LOCK:
        found = []
        root = jobs_dir()
        for entry in root.iterdir():
            record_path = entry / "job.json"
            if not JOB_ID.fullmatch(entry.name) or not record_path.is_file():
                continue
            found.append(_public(json.loads(record_path.read_text(encoding="utf-8"))))
        found.sort(key=lambda item: item["created"], reverse=True)
        return found


def get_job(job_id: str) -> dict:
    with _LOCK:
        return _public(_load(job_id))


def create_job(*, workflow: str, prompt: str, seed: object, asset_id: str | None = None) -> dict:
    if not isinstance(workflow, str) or workflow not in workflow_names():
        raise JobError("unknown workflow")
    if not isinstance(prompt, str) or not prompt.strip():
        raise JobError("prompt is empty")
    if len(prompt) > _PROMPT_MAX:
        raise JobError("prompt is too long")
    seed_value = _integer(seed, "seed")
    if seed_value < 0 or seed_value > _SEED_MAX:
        raise JobError("seed must be an integer from 0 to 2147483647")
    if asset_id is not None:
        if not isinstance(asset_id, str) or not ASSET_ID.fullmatch(asset_id):
            raise JobError("asset id must be a short token")
    record = {
        "id": uuid.uuid4().hex,
        "workflow": workflow,
        "prompt": prompt,
        "seed": seed_value,
        "asset_id": asset_id or "",
        "status": "pending",
        "created": _now(),
        "note": "",
        "edits": [],
        "image_sha256": None,
        "width": None,
        "height": None,
        "comfy": None,
        "decision_at": None,
    }
    with _LOCK:
        _write(record)
        return _public(record)


def image_bytes(job_id: str) -> bytes:
    with _LOCK:
        path = _folder(job_id) / "current.png"
        _load(job_id)
        if not path.is_file():
            raise JobError("job has no image", 404)
        return path.read_bytes()


def attach_image(job_id: str, data: bytes) -> dict:
    try:
        width, height, _bpp, _rows = decode_png(data)
    except ValueError as exc:
        raise JobError(str(exc)) from exc
    with _LOCK:
        record = _load(job_id)
        _require_open(record)
        folder = _folder(job_id)
        (folder / "original.png").write_bytes(data)
        (folder / "current.png").write_bytes(data)
        record["edits"] = []
        record["width"] = width
        record["height"] = height
        record["image_sha256"] = None
        _write(record)
        return _public(record)


def edit_job(
    job_id: str,
    *,
    x: object = None,
    y: object = None,
    w: object = None,
    h: object = None,
    rotate_degrees: object = None,
) -> dict:
    crop_values = (x, y, w, h)
    wants_crop = any(value is not None for value in crop_values)
    if wants_crop and any(value is None for value in crop_values):
        raise JobError("crop needs x, y, w, and h")
    if not wants_crop and rotate_degrees is None:
        raise JobError("edit needs a crop or a rotation")
    with _LOCK:
        record = _load(job_id)
        _require_open(record)
        current = _folder(job_id) / "current.png"
        if not current.is_file():
            raise JobError("job has no image", 404)
        try:
            width, height, bpp, rows = decode_png(current.read_bytes())
            edit: dict[str, int] = {}
            if wants_crop:
                xi, yi, wi, hi = (_integer(value, label) for value, label in zip(crop_values, ("x", "y", "w", "h")))
                width, height, rows = crop(width, height, bpp, rows, xi, yi, wi, hi)
                edit.update({"x": xi, "y": yi, "w": wi, "h": hi})
            if rotate_degrees is not None:
                degrees = _integer(rotate_degrees, "rotate")
                width, height, rows = rotate(width, height, bpp, rows, degrees)
                edit["rotate"] = degrees
            encoded = encode_png(width, height, bpp, rows)
        except ValueError as exc:
            raise JobError(str(exc)) from exc
        current.write_bytes(encoded)
        record["width"] = width
        record["height"] = height
        record["image_sha256"] = None
        record.setdefault("edits", []).append(edit)
        _write(record)
        return _public(record)


def undo_job(job_id: str) -> dict:
    with _LOCK:
        record = _load(job_id)
        _require_open(record)
        folder = _folder(job_id)
        original = folder / "original.png"
        if not original.is_file():
            raise JobError("job has no image", 404)
        data = original.read_bytes()
        (folder / "current.png").write_bytes(data)
        width, height, _bpp, _rows = decode_png(data)
        record["edits"] = []
        record["width"] = width
        record["height"] = height
        record["image_sha256"] = None
        _write(record)
        return _public(record)


def decide_job(job_id: str, *, decision: str, note: str = "") -> dict:
    if decision not in ("keep", "reject"):
        raise JobError("decision must be keep or reject")
    if not isinstance(note, str) or len(note) > _NOTE_MAX:
        raise JobError("note is too long")
    with _LOCK:
        record = _load(job_id)
        _require_open(record)
        current = _folder(job_id) / "current.png"
        if decision == "keep" and not current.is_file():
            raise JobError("keep requires an image")
        if current.is_file():
            data = current.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            bucket = "approved" if decision == "keep" else "rejected"
            destination_dir = data_root() / "artlab" / bucket
            destination_dir.mkdir(parents=True, exist_ok=True)
            (destination_dir / f"{job_id}.png").write_bytes(data)
            record["image_sha256"] = digest
        record["status"] = "kept" if decision == "keep" else "rejected"
        record["note"] = note
        record["decision_at"] = _now()
        _write(record)
        return _public(record)


def _loopback_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or host not in ("127.0.0.1", "localhost", "::1"):
        raise JobError("ComfyUI URL must be loopback")
    if parsed.username or parsed.password:
        raise JobError("ComfyUI URL must be loopback")
    return url.strip().rstrip("/")


def _probe(url: str) -> tuple[bool, str]:
    parsed = urllib.parse.urlparse(url)
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    path = (parsed.path or "") + "/system_stats"
    if parsed.query:
        path += "?" + parsed.query
    connection_cls = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
    connection = connection_cls(parsed.hostname, port, timeout=2)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        body = response.read(240).decode("utf-8", "replace")
        if response.status == 200:
            return True, "system_stats answered"
        return False, f"HTTP {response.status}: {body}"
    except (OSError, http.client.HTTPException, TimeoutError) as exc:
        return False, str(exc)
    finally:
        connection.close()


def rate_job(job_id: str, *, overseer_rating: object, note: str = "") -> dict:
    """Record the overseer's 1–5 score. The model does not rate images."""
    if isinstance(overseer_rating, bool) or not isinstance(overseer_rating, int) or not 1 <= overseer_rating <= 5:
        raise JobError("overseer rating must be an integer from 1 to 5")
    if not isinstance(note, str) or len(note) > _NOTE_MAX:
        raise JobError("note is too long")
    with _LOCK:
        record = _load(job_id)
        record["overseer_rating"] = overseer_rating
        if note:
            record["note"] = note
        _write(record)
        return _public(record)


def batch_command(asset_id: str) -> str:
    command = "python3 pipeline/src/assets/images/run_batch.py"
    if asset_id:
        return command + " --only " + asset_id
    return command


def record_comfy(job_id: str, url: str | None = None) -> dict:
    target = _loopback_url(url or os.environ.get("COMFYUI_URL") or "http://127.0.0.1:8188")
    reachable, detail = _probe(target)
    with _LOCK:
        record = _load(job_id)
        _require_open(record)
        record["comfy"] = {
            "url": target,
            "reachable": reachable,
            "detail": detail[:300],
            "batch_command": batch_command(record.get("asset_id") or ""),
        }
        if reachable and record["status"] == "pending":
            record["status"] = "ready_for_batch"
        _write(record)
        return _public(record)
