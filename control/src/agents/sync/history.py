"""Append-only sync history and redacted diagnostics (``history.rs``).

Never puts tokens, keys, key file names, refresh tokens or journal text in history or
diagnostics. ``sync/history.jsonl`` has one compact ``HistoryEntry`` per line.
"""

from __future__ import annotations

import json
from pathlib import Path

from src.agents.store.clock import now_rfc3339
from src.agents.sync import ops, trust
from src.agents.sync.errors import SyncError, io_error
from src.agents.sync.types import SyncResult, is_u64, parse_blob_id, struct_bytes

SCHEMA = 1
HISTORY_LIMIT = 50


def history_path(home: Path) -> Path:
    return Path(home) / "sync" / "history.jsonl"


def is_leaky(text: str) -> bool:
    lower = text.encode("utf-8").lower().decode("utf-8")  # ASCII-only lower-casing
    return any(word in lower for word in ("token", "key", "ya29", "bearer"))


def append_history(home: Path, action: str, result: SyncResult, ok: bool) -> dict:
    entry = {
        "at": now_rfc3339(),
        "action": action,
        "uploaded": result.uploaded,
        "downloaded": result.downloaded,
        "conflicts": result.conflicts,
        "pruned": result.pruned,
        "warnings": [row for row in result.warnings if not is_leaky(row)],
        "ok": ok,
    }
    path = history_path(home)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "ab") as handle:
            handle.write(struct_bytes(entry) + b"\n")
    except OSError as error:
        raise io_error(error) from error
    return entry


def _parse_entry(line: str) -> dict | None:
    try:
        row = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not isinstance(row, dict):
        return None
    if not isinstance(row.get("at"), str) or not isinstance(row.get("action"), str):
        return None
    if not all(is_u64(row.get(name)) for name in ("uploaded", "downloaded", "conflicts", "pruned")):
        return None
    warnings = row.get("warnings")
    if not isinstance(warnings, list) or not all(isinstance(w, str) for w in warnings):
        return None
    if not isinstance(row.get("ok"), bool):
        return None
    return {"at": row["at"], "action": row["action"], "uploaded": row["uploaded"],
            "downloaded": row["downloaded"], "conflicts": row["conflicts"], "pruned": row["pruned"],
            "warnings": list(warnings), "ok": row["ok"]}


def list_history(home: Path) -> list[dict]:
    """The last ``HISTORY_LIMIT`` well-formed entries, oldest first."""
    path = history_path(home)
    if not path.is_file():
        return []
    try:
        text = path.read_bytes().decode("utf-8")
    except OSError as error:
        raise io_error(error) from error
    except UnicodeDecodeError as error:
        raise SyncError("invalid", "stream did not contain valid UTF-8") from error
    rows = []
    for line in text.split("\n"):
        line = line.removesuffix("\r")
        if not line.strip():
            continue
        entry = _parse_entry(line)
        if entry is not None:
            rows.append(entry)
    return rows[-HISTORY_LIMIT:]


def read_last_verified_base(home: Path) -> str | None:
    try:
        value = json.loads((Path(home) / "sync" / "last-verified.json").read_bytes())
    except (OSError, ValueError, RecursionError):
        return None
    base = value.get("base") if isinstance(value, dict) else None
    if not isinstance(base, str):
        return None
    try:
        return parse_blob_id(base)
    except SyncError:
        return None


def export_diagnostics(home: Path) -> dict:
    devices = trust.list_trust(home)["devices"]
    return {
        "schema": SCHEMA,
        "last_verified_base": read_last_verified_base(home),
        "trust": [{"folder": row["folder"], "status": row["status"]} for row in devices],
        "limits": ops.ensure_limits(home),
        "resume_action": ops.pending_retry(home),
        "history": list_history(home),
    }
