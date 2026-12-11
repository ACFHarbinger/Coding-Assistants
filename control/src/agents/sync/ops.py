"""Resume state, quotas and owner-started retry (``ops.rs``).

Retry is owner-started only: no background, interval, watch or shutdown sync. Puts stay
sequential; ``max_concurrent`` is stored, not used. ``sync/limits.json`` and
``sync/resume.json`` are pretty JSON in struct field order.
"""

from __future__ import annotations

import json
from pathlib import Path

from src.agents.sync.errors import invalid, io_error
from src.agents.sync.types import OBJECT_KINDS, atomic_write, is_u32, is_u64, struct_bytes

DEFAULT_MAX_OBJECTS = 10_000
DEFAULT_MAX_BYTES = 536_870_912
DEFAULT_MAX_CONCURRENT = 2
QUOTA_WARNING = "quota reached; owner retry to continue"


def limits_path(home: Path) -> Path:
    return Path(home) / "sync" / "limits.json"


def resume_path(home: Path) -> Path:
    return Path(home) / "sync" / "resume.json"


def default_limits() -> dict:
    return {"max_objects": DEFAULT_MAX_OBJECTS, "max_bytes": DEFAULT_MAX_BYTES,
            "max_concurrent": DEFAULT_MAX_CONCURRENT}


def _read_json(path: Path, what: str) -> object:
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise io_error(error) from error
    try:
        return json.loads(raw)
    except (ValueError, RecursionError) as error:
        raise invalid(f"{what} is not valid JSON") from error


def parse_limits(value: object) -> dict:
    """``SyncLimits`` with serde defaults for missing fields."""
    if not isinstance(value, dict):
        raise invalid("sync limits must be a JSON object")
    limits = default_limits()
    for name, check in (("max_objects", is_u64), ("max_bytes", is_u64), ("max_concurrent", is_u32)):
        if name in value:
            if not check(value[name]):
                raise invalid(f"sync limits: {name} must be a non-negative integer")
            limits[name] = value[name]
    return limits


def ensure_limits(home: Path) -> dict:
    """Read ``sync/limits.json``, writing the defaults first when it is missing."""
    path = limits_path(home)
    if path.is_file():
        return parse_limits(_read_json(path, "sync/limits.json"))
    limits = default_limits()
    write_limits(home, limits)
    return limits


def write_limits(home: Path, limits: dict) -> None:
    atomic_write(limits_path(home), struct_bytes(parse_limits(limits), pretty=True))


def _parse_done(row: object) -> dict:
    if not isinstance(row, dict):
        raise invalid("sync resume entry must be an object")
    for name in ("content_hash", "blob_id", "relative_path"):
        if not isinstance(row.get(name), str):
            raise invalid(f"sync resume entry: {name} must be a string")
    if not is_u64(row.get("size")):
        raise invalid("sync resume entry: size must be a non-negative integer")
    if row.get("kind") not in OBJECT_KINDS:
        raise invalid("sync resume entry: unknown object kind")
    return {"content_hash": row["content_hash"], "blob_id": row["blob_id"],
            "relative_path": row["relative_path"], "size": row["size"], "kind": row["kind"]}


def load_resume(home: Path) -> dict | None:
    path = resume_path(home)
    if not path.is_file():
        return None
    value = _read_json(path, "sync/resume.json")
    if not isinstance(value, dict) or not isinstance(value.get("action"), str) \
            or not isinstance(value.get("done"), list):
        raise invalid("sync resume state must have an action and a done list")
    return {"action": value["action"], "done": [_parse_done(row) for row in value["done"]]}


def save_resume(home: Path, state: dict) -> None:
    atomic_write(resume_path(home), struct_bytes(
        {"action": state["action"], "done": [_parse_done(row) for row in state["done"]]}, pretty=True))


def begin_resume(home: Path, action: str) -> dict:
    """The existing resume state, or a new empty one for ``action`` (saved)."""
    existing = load_resume(home)
    if existing is not None:
        return existing
    state = {"action": action, "done": []}
    save_resume(home, state)
    return state


def clear_resume(home: Path) -> None:
    path = resume_path(home)
    if path.exists():
        try:
            path.unlink()
        except OSError as error:
            raise io_error(error) from error


def pending_retry(home: Path) -> str | None:
    """The action a retry resumes; None when there is no usable resume file."""
    try:
        state = load_resume(home)
    except Exception:  # noqa: BLE001 — Rust's .ok(): any failure means "no resume"
        return None
    if state is None or not state["action"]:
        return None
    return state["action"]


def find_done(resume: dict, content_hash: str, kind: str) -> dict | None:
    for row in resume["done"]:
        if row["content_hash"] == content_hash and row["kind"] == kind:
            return row
    return None


def would_exceed(limits: dict, resume: dict, extra_bytes: int) -> bool:
    objects = len(resume["done"])
    total = sum(row["size"] for row in resume["done"])
    return objects + 1 > limits["max_objects"] or min(total + extra_bytes, 2**64 - 1) > limits["max_bytes"]


def record_done(home: Path, resume: dict, entry: dict) -> None:
    if find_done(resume, entry["content_hash"], entry["kind"]) is None:
        resume["done"].append(entry)
    save_resume(home, resume)
