"""Summary, flow and network payloads for the viz tab.

Part of :mod:`src.dashboard.workbench.viz_data` (split from one module; the package re-exports every name)."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta

from src.dashboard.overseer import tasks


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


# Sibling imports come last so the modules can import each other in any order.
from .sources import (
    _BRANCH,
    _CLOSERS,
    _EMPTY_HINT,
    _LANE,
    _PATHISH,
    _TICK,
    MAX_FLOW_STEP,
    Window,
    _asset_area,
    _asset_source,
    _envelope,
    _gpu_pct,
    _kpi,
    _licence_state,
    _round,
    _spark,
    _status_at,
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
