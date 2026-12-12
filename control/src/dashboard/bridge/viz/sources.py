"""Readers for tasks, bus posts, runs, sessions and the asset register, plus shared helpers for the viz data.

Part of :mod:`src.dashboard.bridge.viz` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import csv
import math
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

from common.paths import repo_root

from src.dashboard import bus as agent_bus
from src.dashboard.bench import runs as bench_runs
from src.dashboard.overseer import tasks
from src.dashboard.research import hpo_studies
from src.dashboard.research import runs as rr
from src.shared.errors import JobError

NAMES = ("summary", "flows", "network", "machines", "activity", "scores", "diverging", "radar", "bubbles")
RANGES = {"1w": 7, "1m": 30, "3m": 91, "1y": 365, "all": None}
KINDS = {
    "flows": ("tasks", "assets"),
    "activity": ("bus", "gpu", "tasks"),
    "diverging": ("playtests", "bench"),
    "bubbles": ("hpo", "assets"),
}
MAX_CELLS = 5000
MAX_DAYS = MAX_CELLS // 24  # activity heatmap: days x 24 hours stays <= MAX_CELLS
MAX_RUNS = 80  # newest run folders read for radar / scores / diverging?kind=bench
MAX_LOG_BYTES = 16 * 1024 * 1024
MAX_SESSIONS = 2000
MAX_FLOW_STEP = 5
SPARK_DAYS = 30
RADAR_SERIES = 6
_SESSION_DIR = re.compile(r"^[0-9a-f]{32}$")
_LANE = re.compile(r"\blane[\s_-]?(\d{1,3}[a-z]?)\b", re.IGNORECASE)
_BRANCH = re.compile(r"\bagent/([A-Za-z0-9][A-Za-z0-9_.-]{0,60})")
_TICK = re.compile(r"`([^`\s]{2,120})`")
_PATHISH = re.compile(r"^[A-Za-z0-9_.][A-Za-z0-9_./-]*(/[A-Za-z0-9_.-]+|\.[A-Za-z0-9]{1,6})$")
_CLOSERS = {"RELEASE", "RESULT", "DONE"}
_EMPTY_HINT = {
    "tasks": "no tasks on the task board yet",
    "bus": "no agent bus posts in this range",
    "hpo": "no HPO studies under temp/hpo yet",
    "runs": "no scored runs under the research runs root yet",
    "playtests": "no playtest sessions recorded yet",
    "assets": "no rows in game/art/ai-register.csv in this range",
}


# ------------------------------------------------------------------ small helpers

def _num(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def _round(value: float, digits: int = 4) -> float:
    return round(float(value), digits)


def _local(dt: datetime) -> datetime:
    return dt.astimezone().replace(tzinfo=None) if dt.tzinfo is not None else dt


def parse_ts(raw) -> datetime | None:
    """ISO text (``Z``, offset, naive or date only) or epoch seconds -> naive local time."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        try:
            return datetime.fromtimestamp(float(raw)) if math.isfinite(raw) else None
        except (OverflowError, OSError, ValueError):
            return None
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return _local(datetime.fromisoformat(text))
    except ValueError:
        return None


def _mtime(path: Path) -> datetime | None:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime)
    except OSError:
        return None


class Window:
    """``[start, end]`` of the asked range; ``start`` is None for ``all``."""

    def __init__(self, key: str, now: datetime) -> None:
        self.key = key
        self.end = now
        days = RANGES[key]
        self.days = days
        self.start = now - timedelta(days=days) if days else None

    def has(self, ts: datetime | None) -> bool:
        if ts is None:
            return self.start is None
        return (self.start is None or ts >= self.start) and ts <= self.end

    def prev_has(self, ts: datetime | None) -> bool:
        """In the window of the same length just before this one (never for ``all``)."""
        if ts is None or self.start is None:
            return False
        return self.start - timedelta(days=self.days) <= ts < self.start

    def spark_days(self) -> int:
        return min(self.days or SPARK_DAYS, SPARK_DAYS)


def _spark(times: list[datetime], window: Window, weights: list[float] | None = None) -> list[float]:
    """Per-day totals for the last ``window.spark_days()`` days, oldest first."""
    n = window.spark_days()
    today = window.end.date()
    out = [0.0] * n
    for i, ts in enumerate(times):
        back = (today - ts.date()).days
        if 0 <= back < n:
            out[n - 1 - back] += weights[i] if weights else 1.0
    return [_round(v) for v in out]


def _envelope(name: str, window: Window, source: str, empty: bool, note: str, **payload) -> dict:
    return {"name": name, "range": window.key, "source": source, "empty": bool(empty), "note": note, **payload}


# ------------------------------------------------------------------ roots (no mkdir, no locks)

def data_dir() -> Path:
    """Same rule as ``src.shared.paths.data_root`` without its one-time legacy-folder migration."""
    raw = os.environ.get("ROGUE_PLAY_DATA", "").strip()
    return (Path(raw).expanduser() if raw else Path.home() / "RoguePlay-Data").resolve()


def tasks_file() -> Path:
    return data_dir() / "dashboard" / "tasks.json"


def playtests_dir() -> Path:
    """Same rule as ``playtests_store.root`` without creating the folder."""
    raw = os.environ.get("ROGUE_PLAY_PLAYTESTS_DIR", "").strip()
    path = Path(raw).expanduser() if raw else Path.home() / "RoguePlay-Data" / "private" / "playtests"
    return path.resolve()


def register_file() -> Path:
    return repo_root() / "game" / "art" / "ai-register.csv"


def _readable_file(path: Path, limit: int = MAX_LOG_BYTES) -> bool:
    try:
        return path.is_file() and path.stat().st_size <= limit
    except OSError:
        return False


# ------------------------------------------------------------------ source readers

def load_tasks() -> tuple[list[dict], bool]:
    path = tasks_file()
    if not _readable_file(path, 64 * 1024 * 1024):
        return [], False
    return tasks._load(path), True  # the store's own tolerant parser; no lock, no mkdir


def _task_events(task: dict) -> list[tuple[datetime | None, str]]:
    """``(time, status)`` for each real status change, creation first."""
    out: list[tuple[datetime | None, str]] = []
    last = None
    for event in task.get("history") or []:
        if not isinstance(event, dict) or not isinstance(event.get("status"), str):
            continue
        status = event["status"]
        if status == last:
            continue  # a note on the same status, not a transition
        out.append((parse_ts(event.get("at")), status))
        last = status
    if not out and isinstance(task.get("status"), str):
        out.append((parse_ts(task.get("created_at")), task["status"]))
    return out


def _status_at(task: dict, when: datetime) -> str | None:
    state = None
    for ts, status in _task_events(task):
        if ts is not None and ts <= when:
            state = status
    return state


_BUS_CACHE: dict[str, tuple[tuple, list]] = {}


def bus_path() -> Path | None:
    try:
        return agent_bus._resolve_active_path()
    except Exception:  # noqa: BLE001 - the parser is loaded at run time; no bus is not an error
        return None


def bus_source() -> str:
    path = bus_path()
    return ".agent/bus/events.jsonl" if path is not None and path.suffix == ".jsonl" else ".agent/cache/AGENT_BUS.md"


def _structured_posts(path: Path) -> list:
    bus = agent_bus._bus_log()
    post = agent_bus._parser().Post
    active: list[dict] = []
    posts = []
    for event in bus.read_events(path):
        kind = event["type"]
        refs = event.get("refs", {})
        slots = tuple(refs.get("gpu_slot", ())) if kind == "claim" else ()
        sender = event["from"]
        agent = bus.canonical_agent(sender)
        if kind == "claim":
            active.append({"id": event["id"], "agent": agent, "task": event.get("task"),
                           "files": refs.get("files", []), "gpu_slot_ids": slots})
        elif kind == "release":
            before = {slot for claim in active for slot in claim["gpu_slot_ids"]}
            active = bus.release_claims(active, event)
            after = {slot for claim in active for slot in claim["gpu_slot_ids"]}
            slots = tuple(sorted(before - after))
        targets = " ".join(f"`{file}`" for file in refs.get("files", ()))
        posts.append(post(
            event["_line"], parse_ts(event["ts"]), True, agent, sender, kind.upper(),
            bus._event_title(event), f"{refs.get('branch', '')} {targets}", slots,
        ))
    return posts


def load_posts() -> tuple[list, bool]:
    """Parsed bus posts (cached on path, mtime and size; the cache is memory only)."""
    path = bus_path()
    if path is None or not _readable_file(path, 64 * 1024 * 1024):
        return [], False
    st = path.stat()
    key = (st.st_mtime_ns, st.st_size)
    hit = _BUS_CACHE.get(str(path))
    if hit and hit[0] == key:
        return hit[1], True
    try:
        if path.suffix == ".jsonl":
            posts = _structured_posts(path)
        else:
            posts = agent_bus._parser().parse_posts(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, UnicodeError, agent_bus._bus_log().BusLogError):
        return [], False
    _BUS_CACHE.clear()
    _BUS_CACHE[str(path)] = (key, posts)
    return posts, True


def post_time(post, end: datetime) -> datetime | None:
    """The post's time capped at ``end``: a date-only header counts as 23:59 of its day
    (``bus_parse``), which must not push today's posts out of every range."""
    return min(post.ts, end) if post.ts is not None else None


def gpu_intervals(posts: list, now: datetime) -> tuple[list[tuple[int, datetime, datetime]], set[int]]:
    """``(slot, start, end)`` per GPU slot claim, from CLAIM/RELEASE posts naming slots.

    File order, like ``bus_parse.analyze``: a CLAIM naming slot N opens it; a
    RELEASE/RESULT/DONE naming N closes it; a second CLAIM on a held slot closes the first.
    Still-held slots end at ``now``.
    """
    open_at: dict[int, datetime] = {}
    out: list[tuple[int, datetime, datetime]] = []
    slots: set[int] = set()
    for post in posts:
        if not post.slots or post.ts is None:
            continue
        ts = min(post.ts, now)
        for slot in post.slots:
            slots.add(slot)
            if post.kind == "CLAIM":
                if slot in open_at:
                    out.append((slot, open_at[slot], max(ts, open_at[slot])))
                open_at[slot] = ts
            elif post.kind in _CLOSERS and slot in open_at:
                start = open_at.pop(slot)
                out.append((slot, start, max(ts, start)))
    out += [(slot, start, now) for slot, start in open_at.items()]
    return out, slots


def _overlap_seconds(a0: datetime, a1: datetime, b0: datetime, b1: datetime) -> float:
    return max(0.0, (min(a1, b1) - max(a0, b0)).total_seconds())


def list_studies() -> tuple[list[dict], bool]:
    root = hpo_studies.studies_root()
    try:
        rows = hpo_studies.list_studies(False)["studies"]  # read-only lister
    except (OSError, JobError):
        return [], False
    out = []
    for row in rows:
        if not isinstance(row, dict) or "error" in row or not isinstance(row.get("name"), str):
            continue
        if row.get("source", "hpo") == "hpo":
            folder = root / row["name"]
            if folder.is_symlink() or (folder / "study.json").is_symlink():
                continue  # the lister follows these; viz never reads outside the studies root
        out.append(row)
    return out, root.is_dir() or bool(rows)


def _study_time(row: dict) -> datetime | None:
    return parse_ts(row.get("updated_at"))


def list_runs() -> tuple[list[tuple[Path, datetime]], bool]:
    """Run folders under the research runs root, newest first (symlinks skipped)."""
    root = rr.runs_root()
    if not root.is_dir():
        return [], False
    out = []
    try:
        children = list(root.iterdir())
    except OSError:
        return [], False
    for child in children:
        if child.is_symlink() or "key" in child.name.lower():
            continue
        try:
            if not rr._is_run(child):
                continue
        except OSError:
            continue
        ts = _mtime(child)
        if ts is not None:
            out.append((child, ts))
    out.sort(key=lambda item: item[1], reverse=True)
    return out, True


def _score_for(run: Path) -> tuple[str, dict] | None:
    """The run's preferred score file: dev_t1 first, then any other."""
    files = bench_runs.score_files(run)
    for key in ("dev_t1", "dev_t2", "dev_all"):
        if key in files:
            return key, files[key]
    if files:
        key = min(files)
        return key, files[key]
    return None


def load_sessions() -> tuple[list[dict], bool]:
    root = playtests_dir()
    try:
        if root == repo_root().resolve() or repo_root().resolve() in root.parents:
            return [], False  # same refusal as playtests_store.root
    except OSError:
        return [], False
    if not root.is_dir():
        return [], False
    out = []
    try:
        children = sorted(root.iterdir())
    except OSError:
        return [], False
    for child in children:
        if len(out) >= MAX_SESSIONS:
            break
        if child.is_symlink() or not _SESSION_DIR.fullmatch(child.name) or not child.is_dir():
            continue
        path = child / "session.json"
        if path.is_symlink() or not _readable_file(path, 4 * 1024 * 1024):
            continue
        doc = rr._load_json(path)
        if isinstance(doc, dict):
            out.append(doc)
    return out, True


def load_register() -> tuple[list[dict], bool]:
    path = register_file()
    if path.is_symlink() or not _readable_file(path, 8 * 1024 * 1024):
        return [], False
    try:
        with path.open(encoding="utf-8", newline="") as fh:
            rows = [row for row in csv.DictReader(fh) if isinstance(row, dict) and row.get("file")]
    except (OSError, UnicodeError, csv.Error):
        return [], False
    return rows[:20000], True


def _asset_area(file: str) -> str:
    parts = [p for p in file.split("/") if p]
    if len(parts) >= 4 and parts[0] == "game" and parts[1] == "art":
        return parts[2]
    if len(parts) >= 2:
        return parts[0] if parts[0] != "game" else parts[1]
    return "other"


def _asset_source(row: dict) -> str:
    model = (row.get("model") or "").strip()
    licence = (row.get("licence") or "").strip().lower()
    if licence.startswith("project-owned") or model.lower() in {"none", "hand-made"}:
        return "hand-made"
    if not model or model.lower() == "unknown":
        return "unknown source"
    return "generator"


def _licence_state(row: dict) -> str:
    licence = (row.get("licence") or "").strip().lower()
    return "licence unknown (not shippable)" if not licence or licence == "unknown" else "licence recorded"


# ------------------------------------------------------------------ 1 summary

def _kpi(ident: str, label: str, value: float, unit: str, delta, caption: str, spark: list[float]) -> dict:
    return {"id": ident, "label": label, "value": _round(value, 3), "unit": unit,
            "delta": None if delta is None else _round(delta, 3), "caption": caption, "spark": spark}


def _gpu_pct(intervals, slots: set[int], start: datetime, end: datetime) -> float | None:
    span = (end - start).total_seconds()
    if span <= 0 or not slots:
        return None
    held = sum(_overlap_seconds(s, e, start, end) for _, s, e in intervals)
    return 100.0 * held / (span * len(slots))
