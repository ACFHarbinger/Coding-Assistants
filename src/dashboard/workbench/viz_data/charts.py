"""Machine, activity, score, diverging, radar and bubble payloads, and the combined build.

Part of :mod:`src.dashboard.workbench.viz_data` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import importlib
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from src.artlab.jobs import JobError
from src.core import fsm
from src.dashboard.bench import analytics as bench_analytics
from src.dashboard.bench import runs as bench_runs
from src.dashboard.overseer import tasks
from src.dashboard.research import runs as rr
from src.dashboard.workbench import runs as workbench_runs

# ------------------------------------------------------------------ 4 machines

_MACHINE_MODULES = ("src.core.fsm", "src.dashboard.research.runs", "src.dashboard.workbench.runs", "src.dashboard.overseer.tasks")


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
            entries.append(("src.dashboard.overseer.tasks", board))
    logs = _machine_logs()
    task_rows, tasks_ok = load_tasks()
    out = []
    sources = set()
    any_counts = False
    for module, machine in entries:
        states = [machine.initial] + sorted(machine.states - {machine.initial})
        if machine.name == "task_board" or (module == "src.dashboard.overseer.tasks"):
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


# Sibling imports come last so the modules can import each other in any order.
from .sources import (
    _EMPTY_HINT,
    KINDS,
    MAX_CELLS,
    MAX_DAYS,
    MAX_RUNS,
    NAMES,
    RADAR_SERIES,
    RANGES,
    Window,
    _asset_area,
    _asset_source,
    _envelope,
    _licence_state,
    _local,
    _num,
    _overlap_seconds,
    _readable_file,
    _round,
    _score_for,
    _study_time,
    _task_events,
    gpu_intervals,
    list_runs,
    list_studies,
    load_posts,
    load_register,
    load_sessions,
    load_tasks,
    parse_ts,
    post_time,
)
from .summary import build_flows, build_network, build_summary
