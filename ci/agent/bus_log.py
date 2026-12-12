"""Structured JSONL agent bus store, schema validator, conflict lock, projections, and archiver.

Stdlib only. Storage layout:
- ``.agent/bus/events.jsonl``: append-only JSONL, one ``rp-bus-event@1`` object per line.
- ``.agent/bus/archive/events-YYYY-MM.jsonl.gz``: gzipped past months (never deleted).

Every write takes an exclusive ``flock`` on a sibling lockfile, validates the event
against ``rp-bus-event@1``, refuses any ``claim`` whose files or GPU slots overlap
an open claim, and appends one UTF-8 JSON line with ``O_APPEND`` + ``fsync``.
"""

from __future__ import annotations

import fcntl
import gzip
import json
import os
import re
import secrets
import subprocess
import tempfile
from collections.abc import Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

BUS_LOG_RELATIVE = Path(".agent") / "bus" / "events.jsonl"
BUS_ARCHIVE_RELATIVE = Path(".agent") / "bus" / "archive"
SCHEMA_PATH = Path(__file__).resolve().with_name("bus_event.schema.json")
ENV_BUS_LOG = "ROGUE_PLAY_BUS_LOG"
ENV_BUS = "ROGUE_PLAY_BUS"

DEFAULT_GPU_SLOTS = (0, 1)
STALE_AFTER = timedelta(hours=2)

EVENT_TYPES = (
    "task",
    "claim",
    "release",
    "status",
    "question",
    "answer",
    "result",
    "request",
    "note",
    "byproducts",
)
TASK_STATUSES = ("open", "in_progress", "blocked", "review", "done")
_REF_KEYS = frozenset({"branch", "commit", "worktree", "files", "gpu_slot", "issue"})
_EVENT_KEYS = frozenset(
    {"id", "ts", "from", "to", "type", "title", "task", "refs", "status", "options", "reply_to", "body"}
)
_ID_RE = re.compile(r"^ev-[a-z0-9][a-z0-9_-]{3,47}$")
_AGENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,31}$")
_TASK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


class BusLogError(Exception):
    """Schema, I/O, or operational error on the structured agent bus."""


class ClaimConflictError(BusLogError):
    """A claim overlaps files or GPU slots already held by an open claim."""

    def __init__(self, message: str, conflicts: list[dict[str, Any]]) -> None:
        super().__init__(message)
        self.conflicts = conflicts


def utc_now() -> datetime:
    return datetime.now(UTC)


def format_utc(dt: datetime | None = None) -> str:
    moment = (dt or utc_now()).astimezone(UTC)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(value: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise BusLogError("ts must be a non-empty ISO-8601 UTC string")
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise BusLogError(f"invalid ISO-8601 timestamp: {value!r}") from exc
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def canonical_agent(name: str) -> str:
    text = re.sub(r"[^a-z0-9]", "", name.lower())
    return text or "unknown"


def default_bus_log_path(start: Path | None = None) -> Path:
    """The main checkout's ``.agent/bus/events.jsonl`` (works from any worktree)."""
    probe = Path(start) if start else Path.cwd()
    if probe.is_file():
        probe = probe.parent
    out = subprocess.run(
        ["git", "-C", str(probe), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    ).stdout.strip()
    return Path(out).parent / BUS_LOG_RELATIVE


def resolve_bus_log_path(
    explicit: str | os.PathLike[str] | None = None,
    start: Path | None = None,
) -> Path:
    """Resolve the JSONL event log path: explicit > ROGUE_PLAY_BUS_LOG > .jsonl ROGUE_PLAY_BUS > main checkout."""
    if explicit:
        return Path(explicit)
    env_log = os.environ.get(ENV_BUS_LOG, "").strip()
    if env_log:
        return Path(env_log)
    env_bus = os.environ.get(ENV_BUS, "").strip()
    if env_bus and env_bus.endswith(".jsonl"):
        return Path(env_bus)
    return default_bus_log_path(start)


def _norm_file(path: str) -> str:
    cleaned = path.strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned.rstrip("/")


def _norm_gpu_slots(raw: Any) -> list[int]:
    if raw is None:
        return []
    if isinstance(raw, bool):
        raise BusLogError("refs.gpu_slot must be an integer or list of integers")
    if isinstance(raw, int):
        if raw < 0:
            raise BusLogError("refs.gpu_slot must be >= 0")
        return [raw]
    if isinstance(raw, list):
        slots: list[int] = []
        for item in raw:
            if isinstance(item, bool) or not isinstance(item, int) or item < 0:
                raise BusLogError("refs.gpu_slot entries must be integers >= 0")
            if item not in slots:
                slots.append(item)
        return sorted(slots)
    raise BusLogError("refs.gpu_slot must be an integer or list of integers")


def _norm_options(raw: Any) -> list[dict[str, str]]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise BusLogError("options must be a list")
    out: list[dict[str, str]] = []
    for idx, item in enumerate(raw):
        if isinstance(item, str) and item.strip():
            text = item.strip()
            if ":" in text:
                k, _, v = text.partition(":")
                key, label = k.strip(), v.strip() or k.strip()
            else:
                key, label = chr(ord("a") + idx), text
            out.append({"key": key, "label": label})
        elif isinstance(item, Mapping):
            extra = set(item) - {"key", "label"}
            if extra:
                raise BusLogError(f"unknown option keys: {sorted(extra)}")
            key = str(item.get("key", "")).strip()
            label = str(item.get("label", "")).strip()
            if not key or not label:
                raise BusLogError("each option requires non-empty key and label")
            out.append({"key": key, "label": label})
        else:
            raise BusLogError("each option must be an object with key and label")
    return out


def validate_event(event: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize an ``rp-bus-event@1`` event dict. Raises :class:`BusLogError`."""
    if not isinstance(event, Mapping):
        raise BusLogError("event must be a JSON object")
    unknown = set(event) - _EVENT_KEYS
    if unknown:
        raise BusLogError(f"unknown event fields: {sorted(unknown)}")
    for req in ("id", "ts", "from", "type", "body"):
        if req not in event:
            raise BusLogError(f"missing required field {req!r}")

    ev_id = event["id"]
    if not isinstance(ev_id, str) or not _ID_RE.fullmatch(ev_id):
        raise BusLogError(f"invalid event id: {ev_id!r}")
    ts = format_utc(parse_utc(event["ts"]))
    sender = event["from"]
    if not isinstance(sender, str) or not _AGENT_RE.fullmatch(sender):
        raise BusLogError(f"invalid 'from' agent handle: {sender!r}")
    ev_type = event["type"]
    if ev_type not in EVENT_TYPES:
        raise BusLogError(f"invalid event type {ev_type!r}; expected one of {', '.join(EVENT_TYPES)}")
    body = event["body"]
    if not isinstance(body, str):
        raise BusLogError("body must be a string")

    raw_to = event.get("to")
    to_val: list[str] = []
    if isinstance(raw_to, str) and raw_to.strip():
        to_val = [raw_to.strip()]
    elif isinstance(raw_to, list):
        for item in raw_to:
            if not isinstance(item, str) or not item.strip():
                raise BusLogError("'to' entries must be non-empty strings")
            to_val.append(item.strip())
    elif raw_to is not None:
        raise BusLogError("'to' must be a string, list of strings, or null")

    title = event.get("title")
    if title is not None and not isinstance(title, str):
        raise BusLogError("title must be a string or null")

    task = event.get("task")
    if task is not None and (not isinstance(task, str) or not _TASK_RE.fullmatch(task)):
        raise BusLogError(f"invalid task id: {task!r}")

    status = event.get("status")
    if status is not None and status not in TASK_STATUSES:
        raise BusLogError(f"invalid status {status!r}; expected one of {', '.join(TASK_STATUSES)}")

    reply_to = event.get("reply_to")
    if reply_to is not None and (not isinstance(reply_to, str) or not _ID_RE.fullmatch(reply_to)):
        raise BusLogError(f"invalid reply_to id: {reply_to!r}")

    raw_refs = event.get("refs") or {}
    if not isinstance(raw_refs, Mapping):
        raise BusLogError("refs must be an object")
    bad_refs = set(raw_refs) - _REF_KEYS
    if bad_refs:
        raise BusLogError(f"unknown refs fields: {sorted(bad_refs)}")
    refs: dict[str, Any] = {}
    for key in ("branch", "commit", "worktree"):
        val = raw_refs.get(key)
        if val is not None:
            if not isinstance(val, str):
                raise BusLogError(f"refs.{key} must be a string")
            if val.strip():
                refs[key] = val.strip()
    if "files" in raw_refs and raw_refs["files"] is not None:
        raw_files = raw_refs["files"]
        if not isinstance(raw_files, list) or not all(isinstance(f, str) and f.strip() for f in raw_files):
            raise BusLogError("refs.files must be a list of non-empty strings")
        refs["files"] = list(dict.fromkeys(_norm_file(f) for f in raw_files if _norm_file(f)))
    if "gpu_slot" in raw_refs and raw_refs["gpu_slot"] is not None:
        slots = _norm_gpu_slots(raw_refs["gpu_slot"])
        if slots:
            refs["gpu_slot"] = slots
    if "issue" in raw_refs and raw_refs["issue"] is not None:
        issue = raw_refs["issue"]
        if isinstance(issue, bool) or not isinstance(issue, (int, str)):
            raise BusLogError("refs.issue must be an int or string")
        refs["issue"] = issue

    options = _norm_options(event.get("options"))

    out: dict[str, Any] = {
        "id": ev_id,
        "ts": ts,
        "from": sender,
        "to": to_val,
        "type": ev_type,
        "title": title.strip() if isinstance(title, str) and title.strip() else None,
        "task": task,
        "refs": refs,
        "status": status,
        "options": options,
        "reply_to": reply_to,
        "body": body,
    }
    return out


def make_event(
    *,
    sender: str,
    ev_type: str,
    body: str = "",
    title: str | None = None,
    to: Sequence[str] | str | None = None,
    task: str | None = None,
    refs: Mapping[str, Any] | None = None,
    status: str | None = None,
    options: Sequence[Any] | None = None,
    reply_to: str | None = None,
    event_id: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Construct and validate a new bus event."""
    raw: dict[str, Any] = {
        "id": event_id or f"ev-{secrets.token_hex(6)}",
        "ts": format_utc(now),
        "from": sender,
        "to": list(to) if isinstance(to, (list, tuple)) else to,
        "type": ev_type,
        "title": title,
        "task": task,
        "refs": dict(refs) if refs else {},
        "status": status,
        "options": list(options) if options else [],
        "reply_to": reply_to,
        "body": body,
    }
    return validate_event(raw)


def read_events(log_path: Path) -> list[dict[str, Any]]:
    """Read and parse all JSONL events from ``log_path``."""
    path = Path(log_path)
    if not path.is_file():
        raise FileNotFoundError(f"bus log not found: {path}")
    events: list[dict[str, Any]] = []
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise BusLogError(f"{path.name}:{lineno}: invalid JSON: {exc}") from exc
        ev = validate_event(obj)
        ev["_line"] = lineno
        events.append(ev)
    return events


def _files_overlap(a: str, b: str) -> bool:
    """True when two repo-relative file or glob patterns collide."""
    a_clean = a.removesuffix("/**").removesuffix("/*")
    b_clean = b.removesuffix("/**").removesuffix("/*")
    if a_clean == b_clean:
        return True
    if a.endswith(("/**", "/*")) and b_clean.startswith(a_clean + "/"):
        return True
    return bool(b.endswith(("/**", "/*")) and a_clean.startswith(b_clean + "/"))


def _event_title(ev: Mapping[str, Any]) -> str:
    if ev.get("title"):
        return str(ev["title"])
    first = str(ev.get("body", "")).strip().splitlines()
    return first[0][:120] if first else (str(ev.get("task") or ev["type"]))


def release_claims(
    open_claims: list[dict[str, Any]], event: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Apply a release to the active claims, without mutating its input."""
    refs = event.get("refs") or {}
    files = refs.get("files") or []
    gpu_slots = refs.get("gpu_slot") or []
    task = event.get("task")
    sender_key = canonical_agent(str(event["from"]))
    reply_to = event.get("reply_to")
    if reply_to:
        open_claims = [c for c in open_claims if c["id"] != reply_to]
    elif gpu_slots:
        slot_set = set(gpu_slots)
        remaining: list[dict[str, Any]] = []
        for claim in open_claims:
            left = [s for s in claim["gpu_slot_ids"] if s not in slot_set]
            if claim["gpu_slot_ids"] and not left and not claim["files"]:
                continue
            remaining.append({**claim, "gpu_slot_ids": left})
        open_claims = remaining
    elif files:
        open_claims = [
            c
            for c in open_claims
            if not (
                c["agent"] == sender_key
                and any(_files_overlap(f, rf) for f in c["files"] for rf in files)
            )
        ]
    elif task:
        open_claims = [
            c for c in open_claims if not (c["agent"] == sender_key and c["task"] == task)
        ]
    else:
        for pos in range(len(open_claims) - 1, -1, -1):
            if open_claims[pos]["agent"] == sender_key:
                open_claims = open_claims[:pos] + open_claims[pos + 1:]
                break
    return open_claims


def project_state(
    events: Sequence[Mapping[str, Any]],
    *,
    now: datetime | None = None,
    stale_after: timedelta = STALE_AFTER,
    bus_path_name: str = "events.jsonl",
) -> dict[str, Any]:
    """Project open claims, GPU slots, task board, unanswered questions, and feed from events."""
    ref_now = (now or utc_now()).astimezone(UTC)
    open_claims: list[dict[str, Any]] = []
    board: dict[str, dict[str, Any]] = {}
    questions: dict[str, dict[str, Any]] = {}
    feed: list[dict[str, Any]] = []

    for idx, ev in enumerate(events, start=1):
        ev_id = str(ev["id"])
        ev_type = str(ev["type"])
        sender = str(ev["from"])
        sender_key = canonical_agent(sender)
        ts_dt = parse_utc(str(ev["ts"]))
        refs = ev.get("refs") or {}
        files = list(refs.get("files") or [])
        gpu_slots = list(refs.get("gpu_slot") or [])
        task = ev.get("task")
        title = _event_title(ev)
        line_no = int(ev.get("_line", idx))

        if ev_type == "claim":
            open_claims.append(
                {
                    "id": ev_id,
                    "line": line_no,
                    "ts": ts_dt.strftime("%Y-%m-%dT%H:%M"),
                    "ts_utc": str(ev["ts"]),
                    "agent": sender_key,
                    "agent_label": sender,
                    "title": title,
                    "task": task,
                    "files": files,
                    "gpu_slot_ids": gpu_slots,
                    "_ts_dt": ts_dt,
                }
            )
        elif ev_type == "release":
            open_claims = release_claims(open_claims, ev)

        if task:
            entry = board.setdefault(
                str(task),
                {
                    "task": str(task),
                    "title": title,
                    "status": "open",
                    "assignee": None,
                    "from": sender,
                    "updated_at": str(ev["ts"]),
                    "refs": dict(refs),
                    "last_event_id": ev_id,
                },
            )
            if ev.get("title"):
                entry["title"] = str(ev["title"])
            if ev.get("status"):
                entry["status"] = str(ev["status"])
            elif ev_type == "claim":
                entry["status"] = "in_progress"
                entry["assignee"] = sender
            elif ev_type == "result" or (ev_type == "release" and entry["status"] == "in_progress"):
                entry["status"] = "review"
            if ev_type == "claim":
                entry["assignee"] = sender
            elif ev_type == "task" and ev.get("to"):
                entry["assignee"] = ev["to"][0]
            if refs:
                entry["refs"] = {**entry["refs"], **refs}
            entry["updated_at"] = str(ev["ts"])
            entry["last_event_id"] = ev_id

        if ev_type == "question":
            questions[ev_id] = {
                "id": ev_id,
                "ts": str(ev["ts"]),
                "from": sender,
                "to": list(ev.get("to") or []),
                "task": task,
                "title": title,
                "options": list(ev.get("options") or []),
                "body": str(ev.get("body") or ""),
                "answered": False,
                "answers": [],
            }
        elif ev_type == "answer" and ev.get("reply_to") in questions:
            q = questions[str(ev["reply_to"])]
            q["answered"] = True
            q["answers"].append(
                {
                    "id": ev_id,
                    "ts": str(ev["ts"]),
                    "from": sender,
                    "body": str(ev.get("body") or ""),
                }
            )

        feed.append(
            {
                "id": ev_id,
                "line": line_no,
                "when": ts_dt.strftime("%Y-%m-%dT%H:%M"),
                "ts": str(ev["ts"]),
                "time_known": True,
                "agent": sender,
                "from": sender,
                "to": list(ev.get("to") or []),
                "kind": ev_type.upper(),
                "type": ev_type,
                "task": task,
                "status": ev.get("status"),
                "title": title,
                "options": list(ev.get("options") or []),
                "reply_to": ev.get("reply_to"),
                "refs": dict(refs),
                "body": str(ev.get("body") or ""),
            }
        )

    all_slots: set[int] = set(DEFAULT_GPU_SLOTS)
    claim_rows: list[dict[str, Any]] = []
    stale_rows: list[dict[str, Any]] = []
    slot_holders: dict[int, dict[str, Any]] = {}

    for claim in open_claims:
        age = max(0, int((ref_now - claim["_ts_dt"]).total_seconds() // 60))
        is_stale = (ref_now - claim["_ts_dt"]) > stale_after
        row = {
            "id": claim["id"],
            "line": claim["line"],
            "ts": claim["ts"],
            "agent": claim["agent"],
            "agent_label": claim["agent_label"],
            "title": claim["title"],
            "task": claim["task"],
            "files": claim["files"],
            "gpu_slot_ids": claim["gpu_slot_ids"],
            "age_minutes": age,
            "time_known": True,
            "stale": is_stale,
        }
        claim_rows.append(row)
        if is_stale:
            stale_rows.append(row)
        for slot in claim["gpu_slot_ids"]:
            all_slots.add(slot)
            slot_holders[slot] = row

    gpu_rows: list[dict[str, Any]] = []
    for slot in sorted(all_slots):
        holder = slot_holders.get(slot)
        if holder is None:
            gpu_rows.append(
                {
                    "slot": slot,
                    "state": "free",
                    "holder": None,
                    "holder_label": None,
                    "since": None,
                    "age_minutes": None,
                    "title": None,
                    "stale": False,
                    "line": None,
                }
            )
        else:
            gpu_rows.append(
                {
                    "slot": slot,
                    "state": "held",
                    "holder": holder["agent"],
                    "holder_label": holder["agent_label"],
                    "since": holder["ts"],
                    "title": holder["title"],
                    "age_minutes": holder["age_minutes"],
                    "stale": holder["stale"],
                    "line": holder["line"],
                    "claim_id": holder["id"],
                }
            )

    return {
        "bus_path_name": bus_path_name,
        "posts": len(events),
        "now": ref_now.strftime("%Y-%m-%dT%H:%M"),
        "stale_after_minutes": int(stale_after.total_seconds() // 60),
        "open_claims": claim_rows,
        "gpu_slots": gpu_rows,
        "stale": stale_rows,
        "board": list(board.values()),
        "questions": list(questions.values()),
        "events": feed,
    }


@contextmanager
def _bus_lock(log_path: Path):
    log_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = log_path.with_name(log_path.name + ".lock")
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def _find_claim_conflicts(
    existing_claims: Sequence[Mapping[str, Any]],
    new_event: Mapping[str, Any],
) -> list[dict[str, Any]]:
    refs = new_event.get("refs") or {}
    req_files = list(refs.get("files") or [])
    req_slots = set(refs.get("gpu_slot") or [])
    conflicts: list[dict[str, Any]] = []
    for claim in existing_claims:
        for slot in claim.get("gpu_slot_ids") or []:
            if slot in req_slots:
                conflicts.append(
                    {
                        "kind": "gpu_slot",
                        "resource": slot,
                        "holder": claim["agent_label"],
                        "claim_id": claim["id"],
                    }
                )
        for held in claim.get("files") or []:
            for wanted in req_files:
                if _files_overlap(held, wanted):
                    conflicts.append(
                        {
                            "kind": "file",
                            "resource": wanted,
                            "held": held,
                            "holder": claim["agent_label"],
                            "claim_id": claim["id"],
                        }
                    )
    return conflicts


def append_event(log_path: Path, event: Mapping[str, Any]) -> dict[str, Any]:
    """Validate, check claim conflicts under flock, and append one JSONL line."""
    clean = validate_event(event)
    path = Path(log_path)
    with _bus_lock(path):
        if clean["type"] == "claim" and path.is_file():
            existing = read_events(path)
            state = project_state(existing, bus_path_name=path.name)
            conflicts = _find_claim_conflicts(state["open_claims"], clean)
            if conflicts:
                summary = ", ".join(
                    f"{c['kind']}={c['resource']} (held by {c['holder']} in {c['claim_id']})"
                    for c in conflicts
                )
                raise ClaimConflictError(f"claim refused; already held: {summary}", conflicts)
        line = (json.dumps(clean, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        try:
            os.write(fd, line)
            os.fsync(fd)
        finally:
            os.close(fd)
    return clean


def analyze_log_file(
    log_path: Path,
    now: datetime | None = None,
    stale_after: timedelta = STALE_AFTER,
) -> dict[str, Any]:
    """Read ``log_path`` and return the projected state."""
    path = Path(log_path)
    events = read_events(path)
    return project_state(events, now=now, stale_after=stale_after, bus_path_name=path.name)


def archive_old_months(
    log_path: Path,
    *,
    keep_month: str | None = None,
    archive_dir: Path | None = None,
) -> dict[str, Any]:
    """Gzip closed events from months earlier than ``keep_month`` (``YYYY-MM``). Never deletes archives."""
    path = Path(log_path)
    cutoff = keep_month or utc_now().strftime("%Y-%m")
    if not re.fullmatch(r"\d{4}-\d{2}", cutoff):
        raise BusLogError(f"keep_month must be YYYY-MM, got {cutoff!r}")
    dest_dir = Path(archive_dir) if archive_dir else path.parent / "archive"

    with _bus_lock(path):
        if not path.is_file():
            return {"archived": 0, "kept": 0, "months": []}
        events = read_events(path)
        state = project_state(events, bus_path_name=path.name)
        active_ids = {c["id"] for c in state["open_claims"]} | {
            q["id"] for q in state["questions"] if not q["answered"]
        }

        by_month: dict[str, list[dict[str, Any]]] = {}
        kept: list[dict[str, Any]] = []
        for raw in events:
            clean = {k: v for k, v in raw.items() if k != "_line"}
            month = str(clean["ts"])[:7]
            if month < cutoff and clean["id"] not in active_ids:
                by_month.setdefault(month, []).append(clean)
            else:
                kept.append(clean)

        if not by_month:
            return {"archived": 0, "kept": len(kept), "months": []}

        dest_dir.mkdir(parents=True, exist_ok=True)
        for month, rows in sorted(by_month.items()):
            gz_path = dest_dir / f"events-{month}.jsonl.gz"
            existing_lines: list[str] = []
            seen_ids: set[str] = set()
            if gz_path.is_file():
                with gzip.open(gz_path, "rt", encoding="utf-8") as gz_in:
                    for line in gz_in:
                        stripped = line.strip()
                        if stripped:
                            existing_lines.append(stripped)
                            seen_ids.add(str(json.loads(stripped)["id"]))
            for row in rows:
                if row["id"] not in seen_ids:
                    existing_lines.append(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
                    seen_ids.add(row["id"])
            tmp_fd, tmp_name = tempfile.mkstemp(dir=str(dest_dir), prefix=f".{month}-", suffix=".gz")
            os.close(tmp_fd)
            try:
                with gzip.open(tmp_name, "wt", encoding="utf-8") as gz_out:
                    gz_out.write("\n".join(existing_lines) + "\n")
                os.replace(tmp_name, gz_path)
            except Exception:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
                raise

        tmp_fd, tmp_log = tempfile.mkstemp(dir=str(path.parent), prefix=".events-", suffix=".jsonl")
        os.close(tmp_fd)
        try:
            with open(tmp_log, "w", encoding="utf-8") as out_f:
                for row in kept:
                    out_f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
                out_f.flush()
                os.fsync(out_f.fileno())
            os.replace(tmp_log, path)
        except Exception:
            if os.path.exists(tmp_log):
                os.unlink(tmp_log)
            raise

        archived_count = sum(len(v) for v in by_month.values())
        return {"archived": archived_count, "kept": len(kept), "months": sorted(by_month)}
