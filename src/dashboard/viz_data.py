"""Read-only data for the Insights pages: ``GET /research/viz/<name>?range=1w|1m|3m|1y|all``.

Nine builders, one per route of the data contract (summary, flows, network, machines,
activity, scores, diverging, radar, bubbles). Every response is a JSON object with at least
``{"name", "range", "source", "empty", "note"}`` plus its payload. When a source is missing
or has nothing in the range the builder says so (``empty: true`` and a ``note``); it never
invents numbers.

Nothing here writes, creates a directory or opens a lock file. The existing readers that do
(``tasks.list_tasks`` takes a lock file, ``playtests_store.root`` makes its folder,
``run_index`` rebuilds SQLite, ``research_runs.launcher`` starts threads) are bypassed: the
same files are read directly with the same path rules. Scanned children that are symlinks
are skipped, so nothing outside the repo and data roots is followed. Work is bounded
(``MAX_RUNS`` run folders, ``MAX_CELLS`` heatmap cells, ``MAX_LOG_BYTES`` per log) so a
request stays well under a second on the real data.

Times: the agent bus writes naive local times; tasks, playtests and runs write UTC. All
stamps are turned into naive local time before they are compared.
"""

from __future__ import annotations

import csv
import importlib
import math
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from src.artlab.jobs import JobError, repo_root
from src.core import fsm
from src.dashboard import bench_analytics, bench_runs, hpo_studies, tasks, workbench_runs
from src.dashboard import bus as agent_bus
from src.dashboard import research_runs as rr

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
    """Same rule as ``jobs.data_root`` without its one-time legacy-folder migration."""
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
        return Path(agent_bus._parser().resolve_bus_path(start=agent_bus.REPO_ROOT))
    except Exception:  # noqa: BLE001 - the parser is loaded at run time; no bus is not an error
        return None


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
    text = path.read_text(encoding="utf-8", errors="replace")
    posts = agent_bus._parser().parse_posts(text)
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


def build_summary(window: Window, query: dict) -> dict:
    kpis: list[dict] = []
    sources: list[str] = []
    missing: list[str] = []
    prev = "previous " + window.key if window.start else None

    task_rows, ok = load_tasks()
    if ok:
        sources.append("<data>/dashboard/tasks.json")
        open_now = sum(1 for t in task_rows if t.get("status") in tasks.OPEN_STATUSES)
        delta = None
        if window.start is not None:
            delta = open_now - sum(1 for t in task_rows if _status_at(t, window.start) in tasks.OPEN_STATUSES)
        n = window.spark_days()
        spark = []
        for back in range(n - 1, -1, -1):
            day_end = datetime.combine(window.end.date() - timedelta(days=back), datetime.max.time())
            spark.append(float(sum(1 for t in task_rows if _status_at(t, min(day_end, window.end)) in tasks.OPEN_STATUSES)))
        kpis.append(_kpi("open_tasks", "Open tasks", open_now, "tasks", delta,
                         "pending + in progress now" + (f", change since the {window.key} window began" if delta is not None else ""),
                         spark))
    else:
        missing.append("task board")

    posts, ok = load_posts()
    if ok:
        sources.append(".agent/cache/AGENT_BUS.md")
        times = [t for p in posts if (t := post_time(p, window.end)) is not None]
        cur = [t for t in times if window.has(t)]
        delta = len(cur) - sum(1 for t in times if window.prev_has(t)) if prev else None
        kpis.append(_kpi("bus_posts", "Bus posts", len(cur), "posts", delta,
                         f"compared to the {prev}" if prev else "all posts on the agent bus", _spark(cur, window)))
        intervals, slots = gpu_intervals(posts, window.end)
        first = min(times) if times else None
        start = window.start or first
        pct = _gpu_pct(intervals, slots, start, window.end) if start else None
        if pct is not None:
            delta = None
            if window.start is not None:
                before = _gpu_pct(intervals, slots, window.start - timedelta(days=window.days), window.start)
                delta = None if before is None else pct - before
            n = window.spark_days()
            spark = []
            for back in range(n - 1, -1, -1):
                d0 = datetime.combine(window.end.date() - timedelta(days=back), datetime.min.time())
                d1 = min(d0 + timedelta(days=1), window.end)
                spark.append(_round(_gpu_pct(intervals, slots, d0, d1) or 0.0, 2))
            kpis.append(_kpi("gpu_claimed", "GPU slots claimed", pct, "%", delta,
                             f"share of slot time held per bus CLAIM/RELEASE posts ({len(slots)} slots)", spark))
        else:
            missing.append("GPU slot claims (no bus post names a slot)")
    else:
        missing.append("agent bus")

    studies, ok = list_studies()
    if ok:
        sources.append("temp/hpo/*/study.json")
        cur = [s for s in studies if window.has(_study_time(s))]
        value = sum(int(s.get("n_trials") or 0) for s in cur)
        delta = None
        if prev:
            delta = value - sum(int(s.get("n_trials") or 0) for s in studies if window.prev_has(_study_time(s)))
        timed = [(t, float(s.get("n_trials") or 0)) for s in cur if (t := _study_time(s))]
        kpis.append(_kpi("hpo_trials", "HPO trials", value, "trials", delta,
                         f"trials in studies updated in range, compared to the {prev}" if prev else "trials across all studies",
                         _spark([t for t, _ in timed], window, [w for _, w in timed])))
    else:
        missing.append("HPO studies")

    runs, ok = list_runs()
    if ok:
        sources.append("temp/ref-frames/runs/*")
        cur = [t for _, t in runs if window.has(t)]
        delta = len(cur) - sum(1 for _, t in runs if window.prev_has(t)) if prev else None
        kpis.append(_kpi("bench_runs", "Bench runs", len(cur), "runs", delta,
                         f"run folders changed in range, compared to the {prev}" if prev else "run folders under the runs root",
                         _spark(cur, window)))
    else:
        missing.append("research runs")

    sessions, ok = load_sessions()
    if ok:
        sources.append("<playtests>/*/session.json")
        times = [parse_ts(s.get("created_at")) for s in sessions]
        cur = [t for t in times if t is not None and window.has(t)]
        delta = len(cur) - sum(1 for t in times if window.prev_has(t)) if prev else None
        kpis.append(_kpi("playtest_sessions", "Playtest sessions", len(cur), "sessions", delta,
                         f"sessions created in range, compared to the {prev}" if prev else "all recorded sessions",
                         _spark(cur, window)))
    else:
        missing.append("playtests")

    note = "delta is this range minus the previous range of the same length" if prev else "delta is null for range=all"
    if missing:
        note += "; no data from: " + ", ".join(missing)
    empty = not kpis or all(k["value"] == 0 for k in kpis)
    return _envelope("summary", window, ", ".join(sources) or "none", empty, note, kpis=kpis)


# ------------------------------------------------------------------ 2 flows

def _flow_payload(counts: Counter, labels: dict[str, str], columns: dict[str, int]) -> dict:
    used = {n for pair in counts for n in pair}
    nodes = [{"id": n, "label": labels[n], "column": columns[n]} for n in sorted(used, key=lambda n: (columns[n], n))]
    links = [{"source": s, "target": t, "value": v} for (s, t), v in sorted(counts.items(), key=lambda kv: (columns[kv[0][0]], -kv[1], kv[0]))]
    return {"nodes": nodes, "links": links}


def build_flows(window: Window, query: dict, kind: str) -> dict:
    counts: Counter = Counter()
    labels: dict[str, str] = {}
    columns: dict[str, int] = {}

    def add(a: tuple[str, str, int], b: tuple[str, str, int]) -> None:
        for ident, label, col in (a, b):
            labels[ident], columns[ident] = label, col
        counts[(a[0], b[0])] += 1

    if kind == "tasks":
        rows, ok = load_tasks()
        truncated = 0
        for task in rows:
            events = _task_events(task)
            prev_node = ("0:created", "created", 0)
            for step, (ts, status) in enumerate(events, start=1):
                if step > MAX_FLOW_STEP:
                    truncated += 1
                    continue
                node = (f"{step}:{status}", status.replace("_", " "), step)
                when = ts if step > 1 else (parse_ts(task.get("created_at")) or ts)
                if window.has(when):
                    add(prev_node, node)
                prev_node = node
        payload = _flow_payload(counts, labels, columns)
        note = ("status changes from task history; a node is 'step:status' so a reopened task moves right, "
                "never back")
        if truncated:
            note += f"; {truncated} changes past step {MAX_FLOW_STEP} not drawn"
        empty = not payload["links"]
        if empty:
            note = (_EMPTY_HINT["tasks"] if not rows else "no task status changes in this range") + "; " + note
        return _envelope("flows", window, "<data>/dashboard/tasks.json" if ok else "none", empty, note, kind=kind, **payload)

    rows, ok = load_register()
    rows = [r for r in rows if window.has(parse_ts(r.get("date")))] if window.start else rows
    models = Counter((r.get("model") or "unknown").strip() or "unknown" for r in rows if _asset_source(r) == "generator")
    top = {m for m, _ in models.most_common(6)}
    for row in rows:
        src = _asset_source(row)
        model = (row.get("model") or "unknown").strip() or "unknown"
        tool = model if src == "generator" and model in top else ("other generator" if src == "generator" else src)
        area = _asset_area(row.get("file") or "")
        lic = _licence_state(row)
        add((f"src:{src}", src, 0), (f"tool:{tool}", tool, 1))
        add((f"tool:{tool}", tool, 1), (f"area:{area}", area, 2))
        add((f"area:{area}", area, 2), (f"lic:{lic}", lic, 3))
    payload = _flow_payload(counts, labels, columns)
    note = ("game/art/ai-register.csv has no tier column: stages are source kind -> model/tool -> "
            "asset folder -> licence (unknown licence = not shippable); range uses the date column")
    empty = not payload["links"]
    if empty:
        note = _EMPTY_HINT["assets"] + "; " + note
    return _envelope("flows", window, "game/art/ai-register.csv" if ok else "none", empty, note, kind=kind, **payload)


# ------------------------------------------------------------------ 3 network

def _post_targets(post) -> list[tuple[str, str, str]]:
    """``(id, label, kind)`` lane and path nodes a post names."""
    text = f"{post.title} {post.header}"
    out: dict[str, tuple[str, str, str]] = {}
    for m in _LANE.finditer(text):
        lane = f"lane {m.group(1).lower()}"
        out[f"lane:{lane}"] = (f"lane:{lane}", lane, "lane")
    for m in _BRANCH.finditer(text):
        lane = f"agent/{m.group(1)}"
        out[f"lane:{lane}"] = (f"lane:{lane}", lane, "lane")
    for m in _TICK.finditer(post.title):
        token = m.group(1).strip().rstrip(".,:;")
        if _PATHISH.fullmatch(token) and ".." not in token and "key" not in token.lower():
            out[f"path:{token}"] = (f"path:{token}", token, "path")
    return list(out.values())


def build_network(window: Window, query: dict) -> dict:
    posts, ok = load_posts()
    agents: dict[str, str] = {}
    targets: dict[str, tuple[str, str]] = {}
    weights: Counter = Counter()
    n_posts = 0
    for post in posts:
        if not window.has(post_time(post, window.end)):
            continue
        n_posts += 1
        aid = f"agent:{post.agent_key}"
        agents[aid] = post.agent_label.strip()[:60] or post.agent_key
        kind = "claim" if post.kind == "CLAIM" else "release" if post.kind in _CLOSERS else "post"
        for tid, label, tkind in _post_targets(post):
            targets[tid] = (label, tkind)
            weights[(aid, tid, kind)] += 1
    # Bound the graph: keep the 60 heaviest lane/path nodes and the 400 heaviest edges.
    node_weight: Counter = Counter()
    for (_, tid, _), w in weights.items():
        node_weight[tid] += w
    keep = {t for t, _ in node_weight.most_common(60)}
    edges = [{"source": a, "target": t, "weight": w, "kind": k}
             for (a, t, k), w in sorted(weights.items(), key=lambda kv: (-kv[1], kv[0])) if t in keep][:400]
    linked = {e["target"] for e in edges}
    nodes = [{"id": a, "label": label, "kind": "agent"} for a, label in sorted(agents.items())]
    nodes += [{"id": t, "label": targets[t][0], "kind": targets[t][1]} for t in sorted(linked)]
    empty = not nodes
    note = (f"{n_posts} posts; agents link to the lanes (lane N, agent/<branch>) and backticked paths their post "
            "titles name; edge kind: claim = CLAIM, release = RELEASE/RESULT/DONE, post = anything else")
    if empty:
        note = _EMPTY_HINT["bus"] + "; " + note
    return _envelope("network", window, ".agent/cache/AGENT_BUS.md" if ok else "none", empty, note,
                     nodes=nodes, edges=edges)


# ------------------------------------------------------------------ 4 machines

_MACHINE_MODULES = ("src.core.fsm", "src.dashboard.research_runs", "src.dashboard.workbench_runs", "src.dashboard.tasks")


def discover_machines() -> list[tuple[str, fsm.Machine]]:
    """Every ``fsm.Machine`` bound at module level in the known users and in any loaded
    ``src.*`` module, so a machine added later (a task board or run-attempt machine) shows
    up without a change here."""
    for name in _MACHINE_MODULES:
        try:
            importlib.import_module(name)
        except ImportError:
            continue
    found: dict[int, tuple[str, fsm.Machine]] = {}
    for mod_name, module in sorted(sys.modules.items()):
        if not (mod_name == "src" or mod_name.startswith("src.")) or module is None:
            continue
        for value in list(vars(module).values()):
            if isinstance(value, fsm.Machine) and id(value) not in found:
                found[id(value)] = (mod_name, value)
    return sorted(found.values(), key=lambda item: item[1].name)


def _task_board_machine() -> fsm.Machine | None:
    """The task board's own ``STATUSES``/``_TRANSITIONS`` table as a Machine, when the board
    does not bind one itself."""
    try:
        statuses = tuple(tasks.STATUSES)
        table = {s: tuple(tasks._TRANSITIONS.get(s, ())) for s in statuses}
        terminal = tuple(s for s, t in table.items() if not t)
        return fsm.Machine("task_board", statuses, statuses[0], terminal, table)
    except (AttributeError, ValueError, IndexError):
        return None


def _log_counts(path: Path, machine: str, window: Window) -> tuple[dict[str, int], bool]:
    """Latest state per entity from a transition log, for entities that moved in range."""
    if path.is_symlink() or not _readable_file(path):
        return {}, False
    try:
        records = fsm.read_records(path)
    except (OSError, ValueError):
        return {}, False
    last: dict = {}
    for row in records:
        if not isinstance(row, dict) or row.get("kind") != "transition" or row.get("machine") != machine:
            continue
        if window.has(parse_ts(row.get("at"))):
            last[row.get("entity")] = row.get("to")
    return dict(Counter(str(v) for v in last.values() if isinstance(v, str))), True


def _machine_logs() -> dict[str, Path]:
    return {
        rr.LAUNCHER_FSM.name: rr.transition_log_path(),
        fsm.WORKBENCH_RUN_MACHINE.name: workbench_runs.default_workbench_root() / "transitions.jsonl",
    }


def build_machines(window: Window, query: dict) -> dict:
    found = discover_machines()
    names = {m.name for _, m in found}
    entries: list[tuple[str, fsm.Machine]] = list(found)
    if "task_board" not in names and not any("task" in n for n in names):
        board = _task_board_machine()
        if board is not None:
            entries.append(("src.dashboard.tasks", board))
    logs = _machine_logs()
    task_rows, tasks_ok = load_tasks()
    out = []
    sources = set()
    any_counts = False
    for module, machine in entries:
        states = [machine.initial] + sorted(machine.states - {machine.initial})
        if machine.name == "task_board" or (module == "src.dashboard.tasks"):
            counts = dict(Counter(str(t.get("status")) for t in task_rows
                                  if window.has(parse_ts(t.get("created_at"))) and t.get("status") in machine.states))
            src = "<data>/dashboard/tasks.json" if tasks_ok else None
        elif machine.name in logs:
            counts, ok = _log_counts(logs[machine.name], machine.name, window)
            src = f"{machine.name} transition log" if ok else None
        else:
            counts, src = {}, None
        if src:
            sources.add(src)
        counts = {s: int(counts.get(s, 0)) for s in states}
        any_counts = any_counts or any(counts.values())
        out.append({
            "id": machine.name, "label": machine.name.replace("_", " "), "module": module,
            "states": states, "initial": machine.initial, "terminal": sorted(machine.terminal),
            "transitions": [{"from": a, "event": b, "to": b} for a, b in machine.edges()],
            "counts": counts, "counts_source": src,
        })
    note = ("machines found by introspecting src.* modules for fsm.Machine (the task board table is wrapped "
            "when no Machine is bound for it); fsm tables carry no event names, so event = target state; "
            "counts = latest state of entities that moved in range (tasks: created in range)")
    if not any_counts:
        note = "no entity has moved through any machine in this range; " + note
    return _envelope("machines", window, "control/src/core/fsm.py users" + (", " + ", ".join(sorted(sources)) if sources else ""),
                     not out, note, machines=out)


# ------------------------------------------------------------------ 5 activity

def _heatmap(values: dict[tuple[datetime, int], float], window: Window, first: datetime | None) -> dict:
    end = window.end.date()
    start = (window.start.date() if window.start else (first.date() if first else end))
    span = (end - start).days + 1
    capped = span > MAX_DAYS
    if capped:
        start = end - timedelta(days=MAX_DAYS - 1)
    days = [(start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)]
    cells = []
    for (day, hour), value in sorted(values.items()):
        idx = (day - start).days
        if 0 <= idx < len(days) and value:
            cells.append([idx, hour, _round(value, 2)])
    return {"days": days, "cells": cells[:MAX_CELLS], "max": max((c[2] for c in cells), default=0), "capped": capped}


def build_activity(window: Window, query: dict, kind: str) -> dict:
    values: dict = defaultdict(float)
    first = None
    if kind in ("bus", "gpu"):
        posts, ok = load_posts()
        source = ".agent/cache/AGENT_BUS.md" if ok else "none"
        if kind == "bus":
            untimed = 0
            for post in posts:
                ts = post_time(post, window.end)
                if ts is None or not window.has(ts):
                    continue
                if not getattr(post, "time_known", True):
                    untimed += 1  # date-only header: no real hour, keep it off the hour axis
                    continue
                values[(ts.date(), ts.hour)] += 1
                first = ts if first is None or ts < first else first
            unit = "posts"
            note = "bus posts per local day and hour"
            if untimed:
                note += f"; {untimed} date-only posts in range have no hour and are not drawn"
        else:
            intervals, slots = gpu_intervals(posts, window.end)
            lo = window.start
            for _, s, e in intervals:
                s2 = max(s, lo) if lo else s
                if e <= s2:
                    continue
                first = s2 if first is None or s2 < first else first
                cur = s2.replace(minute=0, second=0, microsecond=0)
                while cur < e:
                    nxt = cur + timedelta(hours=1)
                    values[(cur.date(), cur.hour)] += _overlap_seconds(s2, e, cur, nxt) / 60.0
                    cur = nxt
            note = (f"GPU slot-minutes claimed per hour across {len(slots)} slots, from bus CLAIM/RELEASE posts "
                    "naming a slot (an unreleased claim runs to now)")
            unit = "slot-min"
    else:
        rows, ok = load_tasks()
        source = "<data>/dashboard/tasks.json" if ok else "none"
        for task in rows:
            for ts, _ in _task_events(task):
                if ts is not None and window.has(ts):
                    values[(ts.date(), ts.hour)] += 1
                    first = ts if first is None or ts < first else first
        note = "task creations and status changes per local day and hour"
        unit = "events"
    heat = _heatmap(values, window, first)
    if heat.pop("capped"):
        note += f"; only the last {MAX_DAYS} days are drawn"
    empty = not heat["cells"]
    if empty:
        note = {"bus": _EMPTY_HINT["bus"], "gpu": "no GPU slot claims on the bus in this range",
                "tasks": "no task activity in this range"}[kind] + "; " + note
    return _envelope("activity", window, source, empty, note, kind=kind, unit=unit, **heat)


# ------------------------------------------------------------------ 6 scores

_SCORE_METRICS = bench_runs.PER_IMAGE


def _per_image_cells(run: Path, score: dict, metric: str) -> list[dict]:
    cells: dict[tuple[str, object], list[float]] = defaultdict(list)
    for row in score.get("per_image") or []:
        if not isinstance(row, dict) or not isinstance(row.get("file"), str):
            continue
        value = _num(row.get(metric))
        if value is None:
            continue
        name = Path(row["file"]).name
        m = bench_runs._SEED_FILE.fullmatch(name)
        shot, seed = (m.group("shot"), int(m.group("seed"))) if m else (Path(name).stem, "-")
        cells[(shot[:64], seed)].append(value)
    return [{"shot": shot, "seed": seed, "value": _round(sum(v) / len(v)), "run": run.name}
            for (shot, seed), v in sorted(cells.items(), key=lambda kv: (kv[0][0], str(kv[0][1])))]


def build_scores(window: Window, query: dict) -> dict:
    metric = (query.get("metric") or [_SCORE_METRICS[0]])[0]
    if metric not in _SCORE_METRICS:
        raise JobError(f"metric must be one of {', '.join(_SCORE_METRICS)}", 400)
    wanted = (query.get("run") or [""])[0]
    runs, ok = list_runs()
    candidates = [r for r, t in runs if window.has(t)][:MAX_RUNS]
    chosen = None
    if wanted:
        try:
            path = rr.run_dir(wanted)
        except JobError as exc:
            raise JobError("unknown run", 404) from exc
        if path.is_symlink() or "key" in wanted.lower():
            raise JobError("unknown run", 404)
        hit = _score_for(path)
        chosen = (path, hit) if hit else (path, None)
    else:
        for run in candidates:
            hit = _score_for(run)
            if hit and any(isinstance(r, dict) and _num(r.get(metric)) is not None for r in hit[1].get("per_image") or []):
                chosen = (run, hit)
                break
    cells: list[dict] = []
    run_name, score_key = None, None
    if chosen and chosen[1]:
        run_name, score_key = chosen[0].name, chosen[1][0]
        cells = _per_image_cells(chosen[0], chosen[1][1], metric)[:MAX_CELLS]
    shots = sorted({c["shot"] for c in cells})
    seeds = sorted({c["seed"] for c in cells}, key=lambda s: (isinstance(s, str), s if isinstance(s, int) else 0, str(s)))
    note = (f"per-image {metric} from {score_key}" if run_name else "") + (
        "; pick another run with ?run=<name>" if run_name else "")
    empty = not cells
    if empty:
        note = (_EMPTY_HINT["runs"] if not candidates and not wanted else
                f"no per-image {metric} scores in the newest {len(candidates)} runs in this range")
    return _envelope("scores", window, "temp/ref-frames/runs/*/score_*.json" if ok else "none", empty, note,
                     metric=metric, shots=shots, seeds=seeds, cells=cells, run=run_name, score_key=score_key,
                     runs=[r.name for r in candidates[:30]])


# ------------------------------------------------------------------ 7 diverging

def build_diverging(window: Window, query: dict, kind: str) -> dict:
    if kind == "playtests":
        sessions, ok = load_sessions()
        cur = [s for s in sessions if window.has(parse_ts(s.get("created_at")))]
        series = []
        for key in ("fun", "clarity", "difficulty", "pacing", "appeal", "would_replay"):
            vals = [v for s in cur if isinstance((v := (s.get("scores") or {}).get(key)), int) and not isinstance(v, bool)]
            if vals:
                series.append({"label": key.replace("_", " "), "up": sum(1 for v in vals if v >= 6),
                               "down": sum(1 for v in vals if v <= 5)})
        empty = not series
        note = f"{len(cur)} sessions in range; per score, how many sessions rated it 6-10 (up) and 1-5 (down)"
        if empty:
            note = (_EMPTY_HINT["playtests"] if not sessions else "no scored playtest sessions in this range") + "; " + note
        return _envelope("diverging", window, "<playtests>/*/session.json" if ok else "none", empty, note, kind=kind,
                         up_label="rated 6-10", down_label="rated 1-5", series=series)

    runs, ok = list_runs()
    by_name = {r.name: r for r, _ in runs}
    series = []
    for run in [r for r, t in runs if window.has(t)][:MAX_RUNS]:
        if len(series) >= 40:
            break
        summary = rr._load_json(run / "summary.json") if (run / "summary.json").is_file() else None
        try:
            base = rr._base(run, summary if isinstance(summary, dict) else None)
        except OSError:
            base = None
        if not base or base not in by_name:
            continue
        mine, theirs = bench_runs.split_score(run, "dev"), bench_runs.split_score(by_name[base], "dev")
        a = _num((mine or {}).get("composite_score"))
        b = _num((theirs or {}).get("composite_score"))
        if a is None or b is None:
            continue
        delta = a - b
        series.append({"label": run.name, "up": _round(max(delta, 0.0)), "down": _round(max(-delta, 0.0)),
                       "delta": _round(delta), "base": base})
    empty = not series
    note = f"dev composite_score of each run minus its base run's (up to 40 of the newest {MAX_RUNS} runs in range that have a scored base)"
    if empty:
        note = (_EMPTY_HINT["runs"] if not runs else "no runs with a scored base run in this range") + "; " + note
    return _envelope("diverging", window, "temp/ref-frames/runs/*/score_dev_*.json" if ok else "none", empty, note,
                     kind=kind, up_label="composite above base", down_label="composite below base", series=series)


# ------------------------------------------------------------------ 8 radar

def _lower_is_better(metric: str) -> bool:
    return metric in bench_analytics.LOWER_IS_BETTER or metric.endswith("mmd2")


def build_radar(window: Window, query: dict) -> dict:
    runs, ok = list_runs()
    rows = []
    in_range = sum(1 for _, ts in runs if window.has(ts))
    for run, ts in runs:
        if not window.has(ts):
            continue
        if len(rows) >= MAX_RUNS:
            break
        hit = _score_for(run)
        if not hit:
            continue
        vals = {k: v for k, v in bench_runs.scalars(hit[1]).items() if _num(v) is not None}
        if "composite_score" in vals:
            rows.append((run.name, hit[0], vals))
    present = Counter(k for _, _, v in rows for k in v)
    axes = [m for m in bench_runs.SCALARS if rows and present[m] >= 0.6 * len(rows)]
    rows = [r for r in rows if all(a in r[2] for a in axes)]
    if len(axes) < 3 or not rows:
        note = _EMPTY_HINT["runs"] if not runs else f"fewer than 3 score metrics shared by the newest {MAX_RUNS} runs in range"
        return _envelope("radar", window, "temp/ref-frames/runs/*/score_*.json" if ok else "none", True, note,
                         axes=[], series=[], inverted=[])
    lo = {a: min(r[2][a] for r in rows) for a in axes}
    hi = {a: max(r[2][a] for r in rows) for a in axes}

    def norm(axis: str, value: float) -> float:
        if hi[axis] == lo[axis]:
            return 1.0
        x = (value - lo[axis]) / (hi[axis] - lo[axis])
        return _round(1.0 - x if _lower_is_better(axis) else x)

    top = sorted(rows, key=lambda r: -r[2]["composite_score"])[:RADAR_SERIES]
    series = [{"id": name, "label": name, "score_key": key, "values": [norm(a, v[a]) for a in axes],
               "raw": [_round(v[a], 6) for a in axes]} for name, key, v in top]
    inverted = [a for a in axes if _lower_is_better(a)]
    sample = (f"the {len(rows)} scored runs among the newest {MAX_RUNS} by folder time ({in_range} runs in range)"
              if in_range > MAX_RUNS else f"{len(rows)} scored runs in range")
    note = (f"top {len(series)} of {sample} by composite_score; each axis is min-max scaled over "
            f"those {len(rows)} runs so 1 = best seen" + (f"; lower is better (flipped): {', '.join(inverted)}" if inverted else ""))
    return _envelope("radar", window, "temp/ref-frames/runs/*/score_*.json", False, note,
                     axes=axes, series=series, inverted=inverted)


# ------------------------------------------------------------------ 9 bubbles

def build_bubbles(window: Window, query: dict, kind: str) -> dict:
    if kind == "hpo":
        studies, ok = list_studies()
        items = []
        for s in studies:
            if not window.has(_study_time(s)):
                continue
            items.append({"id": s["name"], "label": s["name"], "group": s.get("strategy") or s.get("source") or "study",
                          "value": int(s.get("n_trials") or 0),
                          "extra": {"best_objective": _num(s.get("best_objective")), "n_failed": int(s.get("n_failed") or 0),
                                    "pareto_n": int(s.get("pareto_n") or 0), "evaluator": s.get("evaluator") or "",
                                    "source": s.get("source") or "hpo", "updated_at": s.get("updated_at")}})
        items = sorted(items, key=lambda i: -i["value"])[:200]
        empty = not items
        note = "one bubble per study: value = trials, group = strategy"
        if empty:
            note = (_EMPTY_HINT["hpo"] if not studies else "no HPO study updated in this range") + "; " + note
        return _envelope("bubbles", window, "temp/hpo/*/study.json" if ok else "none", empty, note, kind=kind, items=items)

    rows, ok = load_register()
    rows = [r for r in rows if window.has(parse_ts(r.get("date")))] if window.start else rows
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        model = (row.get("model") or "unknown").strip() or "unknown"
        groups[(_asset_area(row.get("file") or ""), model[:60])].append(row)
    items = [{"id": f"{area}|{model}", "label": model, "group": area, "value": len(rs),
              "extra": {"licence_unknown": sum(1 for r in rs if _licence_state(r).startswith("licence unknown")),
                        "source": _asset_source(rs[0])}}
             for (area, model), rs in groups.items()]
    items = sorted(items, key=lambda i: (-i["value"], i["id"]))[:200]
    empty = not items
    note = "register rows grouped by asset folder (group) and model/tool (label); value = rows"
    if empty:
        note = _EMPTY_HINT["assets"] + "; " + note
    return _envelope("bubbles", window, "game/art/ai-register.csv" if ok else "none", empty, note, kind=kind, items=items)


# ------------------------------------------------------------------ dispatch

def build(name: str, query: dict[str, list[str]] | None = None, now: datetime | None = None) -> dict:
    """The JSON for ``GET /research/viz/<name>``; ``JobError`` 400/404 for bad input."""
    query = query or {}
    if name not in NAMES:
        raise JobError("unknown viz route", 404)
    key = (query.get("range") or ["all"])[0] or "all"
    if key not in RANGES:
        raise JobError("range must be one of 1w, 1m, 3m, 1y, all", 400)
    window = Window(key, _local(now) if now else datetime.now())
    if name in KINDS:
        kind = (query.get("kind") or [KINDS[name][0]])[0] or KINDS[name][0]
        if kind not in KINDS[name]:
            raise JobError(f"kind must be one of {', '.join(KINDS[name])}", 400)
        return {"flows": build_flows, "activity": build_activity, "diverging": build_diverging,
                "bubbles": build_bubbles}[name](window, query, kind)
    return {"summary": build_summary, "network": build_network, "machines": build_machines,
            "scores": build_scores, "radar": build_radar}[name](window, query)
