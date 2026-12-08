"""Bench Lab step 4: training / fine-tune run analytics (curves, health, loss landscape).

A training run is a folder under ``ROGUE_PLAY_TRAINING_RUNS`` (default
``<repo>/temp/training/runs``) with:

- ``metrics.jsonl`` (required): one JSON object per line, ``{"step": int, ...}`` plus any
  numeric keys (``train_loss``, ``val_loss``, ``reward``, ``lr``, ``grad_norm``,
  ``entropy``, …). Lines that are not JSON objects with an int ``step`` are skipped.
- ``meta.json`` (optional): ``{"schema": "rp-train-run@1", "kind": "lora"|"finetune"|"rl",
  "base_model": str, "params": {...}, "created_at": str}``.
- ``landscape.json`` (optional): ``{"schema": "rp-landscape@1", "method": str,
  "x": [..], "y": [..], "loss": [[..] per y]}`` — a loss surface on a 2D plane (e.g.
  filter-normalised random directions or PCA of the trajectory).
- ``trajectory.json`` (optional): ``{"points": [{"step", "x", "y", "loss"}]}`` on that plane.

Analysis (stdlib only): curves downsampled to ≤``MAX_POINTS`` per key; health alerts
(non-finite loss, grad-norm spikes, val loss rising while train falls, reward
stagnation); landscape geometry (global minimum, Laplacian curvature at the minimum as a
Hessian-trace proxy → flat/moderate/sharp) and topology (0-dimensional persistent
homology of the sublevel-set filtration on the grid: one (birth, death) pair per basin).

``python -m src.dashboard.bench.training --demo <dir>`` writes a synthetic run (tests,
screenshots); it is labelled ``"synthetic": true`` in its meta.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
from pathlib import Path

from common.paths import repo_root

from src.dashboard.bridge import workbench as workbench_bridge
from src.shared.errors import JobError

MAX_POINTS = 2000
MAX_LINES = 200_000
_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")


def training_root() -> Path:
    raw = os.environ.get("ROGUE_PLAY_TRAINING_RUNS", "").strip()
    return (Path(raw).expanduser() if raw else repo_root() / "temp" / "training" / "runs").resolve()


def hpo_root() -> Path:
    raw = os.environ.get("ROGUE_PLAY_HPO_RUNS", "").strip()
    return (Path(raw).expanduser() if raw else repo_root() / "temp" / "hpo").resolve()


def _safe_file(run: Path, name: str) -> Path | None:
    cand = run / name
    try:
        if cand.is_symlink() or not cand.is_file():
            return None
        resolved_run = run.resolve(strict=True)
        resolved_cand = cand.resolve(strict=True)
        if resolved_cand.parent != resolved_run:
            return None
        return resolved_cand
    except OSError:
        return None


def _run_dir(name: str) -> Path:
    if isinstance(name, str) and name.startswith(workbench_bridge.PREFIX):
        hit = workbench_bridge.resolve(name)
        if hit is not None and _safe_file(hit[0], "metrics.jsonl") is not None:
            return hit[0]
        raise JobError(f"no training run {name!r}", 404)
    if not isinstance(name, str) or not _NAME.fullmatch(name) or ".." in name:
        raise JobError("bad training run name", 400)
    for root in (training_root(), hpo_root()):
        path = root / name
        if path.is_symlink():
            continue
        try:
            if path.resolve(strict=True).parent != root.resolve():
                continue
        except OSError:
            continue
        if _safe_file(path, "metrics.jsonl") is not None:
            return path
    raise JobError(f"no training run {name!r}", 404)


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None


def _finite(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def read_metrics(path: Path) -> tuple[list[dict], int]:
    """(rows sorted by step, number of non-finite values seen)."""
    rows, bad = [], 0
    with path.open(encoding="utf-8", errors="replace") as fh:
        for i, line in enumerate(fh):
            if i >= MAX_LINES:
                break
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict) and isinstance(rec.get("values"), dict):
                # Workbench launcher rows: {"seq", "ts", "step"?, "values": {...}}.
                rec = {"step": rec.get("step", rec.get("seq")), **rec["values"]}
            if not isinstance(rec, dict) or not isinstance(rec.get("step"), int) or isinstance(rec.get("step"), bool):
                continue
            row = {"step": rec["step"]}
            for k, v in rec.items():
                if k == "step" or not isinstance(k, str) or len(k) > 64:
                    continue
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    if math.isfinite(v):
                        row[k] = v
                    else:
                        bad += 1
            rows.append(row)
    rows.sort(key=lambda r: r["step"])
    return rows, bad


def curves(rows: list[dict]) -> dict[str, list[list[float]]]:
    keys = sorted({k for r in rows for k in r if k != "step"})
    out = {}
    for k in keys:
        pts = [[r["step"], r[k]] for r in rows if k in r]
        if len(pts) > MAX_POINTS:  # keep first, last and an even stride (min/max of each inner bucket)
            inner = pts[1:-1]
            buckets = max(1, (MAX_POINTS - 2) // 2)
            stride = len(inner) / buckets
            thin: list[list[float]] = []
            seen: set[int] = set()
            for b in range(buckets):
                lo_i = int(b * stride)
                hi_i = len(inner) if b == buckets - 1 else int((b + 1) * stride)
                if lo_i >= len(inner):
                    break
                idxs = range(lo_i, max(lo_i + 1, hi_i))
                lo_idx = min(idxs, key=lambda idx: inner[idx][1])
                hi_idx = max(idxs, key=lambda idx: inner[idx][1])
                for idx in sorted({lo_idx, hi_idx}):
                    if idx not in seen:
                        seen.add(idx)
                        thin.append(inner[idx])
            pts = [pts[0], *thin[: MAX_POINTS - 2], pts[-1]]
        out[k] = pts
    return out


def _slope(pts: list[list[float]]) -> float:
    n = len(pts)
    if n < 3:
        return 0.0
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    den = sum((p[0] - mx) ** 2 for p in pts)
    return sum((p[0] - mx) * (p[1] - my) for p in pts) / den if den else 0.0


def _read_health_alerts(path: Path | None) -> list[dict]:
    if path is None:
        return []
    out: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    for raw in text.splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            item = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind") or "health")
        level = str(item.get("level") or item.get("severity") or "warn")
        msg = str(item.get("text") or item.get("message") or kind)
        key = (kind, level, msg)
        if key in seen:
            continue
        seen.add(key)
        entry = {"kind": kind, "level": level, "text": msg}
        if _finite(item.get("step")):
            entry["step"] = item["step"]
        out.append(entry)
    return out


def health(rows: list[dict], non_finite: int, extra_alerts: list[dict] | None = None) -> list[dict]:
    alerts = []
    if non_finite:
        alerts.append({"kind": "non_finite", "level": "error", "text": f"{non_finite} NaN/inf metric values"})
    grads = [(r["step"], r["grad_norm"]) for r in rows if "grad_norm" in r]
    if len(grads) >= 10:
        vals = sorted(g for _, g in grads)
        median = vals[len(vals) // 2]
        spikes = [s for s, g in grads if median > 0 and g > 10 * median]
        if spikes:
            alerts.append({"kind": "grad_norm_spike", "level": "warn",
                           "text": f"grad_norm > 10× median ({median:.3g}) at {len(spikes)} step(s), first {spikes[0]}"})

    va_all = [[r["step"], r["val_loss"]] for r in rows if "val_loss" in r]
    va = va_all[-max(5, len(va_all) // 5):] if va_all else []
    if len(va) >= 5:
        lo_s, hi_s = va[0][0], va[-1][0]
        tr = [[r["step"], r["train_loss"]] for r in rows if "train_loss" in r and lo_s <= r["step"] <= hi_s]
        if len(tr) >= 5 and _slope(tr) < 0 < _slope(va):
            alerts.append({"kind": "overfit", "level": "warn", "text": "val_loss rising while train_loss falls (last 20%)"})
    rewards = [[r["step"], r["reward"]] for r in rows if "reward" in r]
    if len(rewards) >= 20:
        cut = int(len(rewards) * 0.7)
        if max(p[1] for p in rewards[cut:]) <= max(p[1] for p in rewards[:cut]):
            alerts.append({"kind": "reward_stagnation", "level": "info", "text": "no new best reward in the last 30%"})
    if extra_alerts:
        seen = {(a["kind"], a["level"], a["text"]) for a in alerts}
        for a in extra_alerts:
            key = (a["kind"], a["level"], a["text"])
            if key not in seen:
                seen.add(key)
                alerts.append(a)
    return alerts


# --------------------------------------------------------------------- landscape

def _grid(data: dict) -> tuple[list[float], list[float], list[list[float]]] | None:
    x, y, z = data.get("x"), data.get("y"), data.get("loss")
    if not (isinstance(x, list) and isinstance(y, list) and isinstance(z, list)) or len(z) != len(y):
        return None
    if not (2 <= len(x) <= 401 and 2 <= len(y) <= 401) or not all(_finite(v) for v in x + y):
        return None
    if any(not isinstance(row, list) or len(row) != len(x) or not all(_finite(v) for v in row) for row in z):
        return None
    return x, y, z


def persistence(z: list[list[float]]) -> list[dict]:
    """0-dim sublevel-set persistence on a 4-connected grid: one pair per basin."""
    h, w = len(z), len(z[0])
    order = sorted((z[i][j], i, j) for i in range(h) for j in range(w))
    parent: dict[tuple[int, int], tuple[int, int]] = {}
    birth: dict[tuple[int, int], float] = {}
    where: dict[tuple[int, int], tuple[int, int]] = {}
    pairs = []

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for v, i, j in order:
        cell = (i, j)
        parent[cell], birth[cell], where[cell] = cell, v, cell
        for ni, nj in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)):
            if (ni, nj) not in parent:
                continue
            a, b = find(cell), find((ni, nj))
            if a == b:
                continue
            young, old = (a, b) if birth[a] > birth[b] else (b, a)  # elder rule: the younger basin dies
            if birth[young] < v:
                pairs.append({"birth": birth[young], "death": v, "persistence": v - birth[young],
                              "at": list(where[young])})
            parent[young] = old
    root = find(order[0][1:])
    top = order[-1][0]
    pairs.append({"birth": birth[root], "death": top, "persistence": top - birth[root], "at": list(where[root]),
                  "essential": True})
    pairs.sort(key=lambda p: -p["persistence"])
    return pairs


def landscape_analysis(data: dict) -> dict | None:
    grid = _grid(data) if isinstance(data, dict) else None
    if grid is None:
        return None
    x, y, z = grid
    h, w = len(y), len(x)
    zmin, i0, j0 = min((z[i][j], i, j) for i in range(h) for j in range(w))
    zmax = max(max(r) for r in z)
    span = (zmax - zmin) or 1.0
    # Discrete Laplacian at the minimum (interior neighbours only), in loss per unit².
    dx = abs(x[-1] - x[0]) / (w - 1)
    dy = abs(y[-1] - y[0]) / (h - 1)
    lap = 0.0
    if 0 < j0 < w - 1 and dx > 1e-12:
        lap += (z[i0][j0 - 1] - 2 * zmin + z[i0][j0 + 1]) / dx ** 2
    if 0 < i0 < h - 1 and dy > 1e-12:
        lap += (z[i0 - 1][j0] - 2 * zmin + z[i0 + 1][j0]) / dy ** 2
    extent = max(abs(x[-1] - x[0]), abs(y[-1] - y[0])) or 1.0
    sharpness = lap * extent ** 2 / span  # scale-free: curvature relative to the surface's range
    if not (_finite(lap) and _finite(sharpness)):
        return None
    label = "flat" if sharpness < 5 else "moderate" if sharpness < 40 else "sharp"
    pairs = persistence(z)
    significant = [p for p in pairs if p["persistence"] >= 0.05 * span]
    return {"min": {"loss": zmin, "x": x[j0], "y": y[i0], "ij": [i0, j0]}, "max": zmax,
            "laplacian": round(lap, 6), "sharpness": round(sharpness, 4), "basin": label,
            "persistence": pairs[:64], "n_basins": len(pairs), "n_significant": len(significant)}


# --------------------------------------------------------------------- read API

def list_training(include_dry_runs: bool = False) -> dict:
    """Training and HPO runs; workbench-launched runs too (``source: "workbench"``, ``wb-<id>``).
    Their ``dry_run: true`` placeholders are hidden unless ``include_dry_runs``."""
    root = training_root()
    hroot = hpo_root()
    out = []
    seen_names: set[str] = set()
    for source, base in (("training", root), ("hpo", hroot)):
        if not base.is_dir():
            continue
        resolved_base = base.resolve()
        for path in sorted(base.iterdir()):
            if path.is_symlink() or not path.is_dir() or not _NAME.fullmatch(path.name) or ".." in path.name:
                continue
            try:
                if path.resolve(strict=True).parent != resolved_base:
                    continue
            except OSError:
                continue
            metrics_path = _safe_file(path, "metrics.jsonl")
            if metrics_path is None or path.name in seen_names:
                continue
            seen_names.add(path.name)
            rows, bad = read_metrics(metrics_path)
            meta_file = _safe_file(path, "meta.json")
            meta = _json(meta_file) if meta_file else None
            meta = meta if isinstance(meta, dict) else {}
            extra = _read_health_alerts(_safe_file(path, "training_health.jsonl"))
            last = rows[-1] if rows else {}
            vals = [r["val_loss"] for r in rows if "val_loss" in r]
            kind = meta.get("kind") or ("hpo" if source == "hpo" else None)
            mtime = int(max(path.stat().st_mtime, metrics_path.stat().st_mtime))
            out.append({"name": path.name, "kind": kind, "source": source,
                        "status": meta.get("status"), "backend": meta.get("backend"),
                        "created_at": meta.get("created_at"), "base_model": meta.get("base_model"),
                        "synthetic": bool(meta.get("synthetic")), "steps": len(rows),
                        "last_step": last.get("step"), "last": {k: v for k, v in last.items() if k != "step"},
                        "best_val_loss": min(vals) if vals else None,
                        "has_landscape": _safe_file(path, "landscape.json") is not None,
                        "alerts": len(health(rows, bad, extra)), "mtime": mtime})
    for name, path, rec in workbench_bridge.iter_runs(include_dry_runs, (root, hroot)):
        metrics_path = _safe_file(path, "metrics.jsonl")
        if metrics_path is None:
            continue
        rows, bad = read_metrics(metrics_path)
        last = rows[-1] if rows else {}
        vals = [r["val_loss"] for r in rows if "val_loss" in r]
        info = workbench_bridge.marker(name, rec)
        out.append({"name": name, "kind": rec.get("kind"), "source": info["source"],
                    "status": rec.get("status"), "backend": None, "created_at": rec.get("created_at"),
                    "base_model": None, "synthetic": False, "dry_run": info["dry_run"], "title": info["title"],
                    "steps": len(rows), "last_step": last.get("step"),
                    "last": {k: v for k, v in last.items() if k != "step"},
                    "best_val_loss": min(vals) if vals else None,
                    "has_landscape": _safe_file(path, "landscape.json") is not None,
                    "alerts": len(health(rows, bad, _read_health_alerts(_safe_file(path, "training_health.jsonl")))),
                    "mtime": int(max(path.stat().st_mtime, metrics_path.stat().st_mtime))})
    out.sort(key=lambda r: r["name"])
    return {"root": str(root), "hpo_root": str(hroot), "runs": out}


def get_training(name: str) -> dict:
    run = _run_dir(name)
    metrics_path = _safe_file(run, "metrics.jsonl")
    if metrics_path is None:
        raise JobError(f"no training run {name!r}", 404)
    rows, bad = read_metrics(metrics_path)
    meta_file = _safe_file(run, "meta.json")
    land_file = _safe_file(run, "landscape.json")
    traj_file = _safe_file(run, "trajectory.json")
    meta = _json(meta_file) if meta_file else None
    if meta is None and name.startswith(workbench_bridge.PREFIX):
        hit = workbench_bridge.resolve(name)
        meta = {**(hit[1] if hit else {}), **workbench_bridge.marker(name, hit[1])} if hit else None
    land = _json(land_file) if land_file else None
    traj = _json(traj_file) if traj_file else None
    extra = _read_health_alerts(_safe_file(run, "training_health.jsonl"))
    grid = _grid(land) if isinstance(land, dict) else None
    trajectory = None
    if isinstance(traj, dict) and isinstance(traj.get("points"), list):
        trajectory = []
        for p in traj["points"][:MAX_POINTS]:
            if not isinstance(p, dict):
                continue
            if not (_finite(p.get("x")) and _finite(p.get("y")) and _finite(p.get("loss"))):
                continue
            pt = {"x": p["x"], "y": p["y"], "loss": p["loss"]}
            for key in ("step", "loss_actual", "off_plane"):
                if _finite(p.get(key)):
                    pt[key] = p[key]
            trajectory.append(pt)
    land_payload = None
    if grid and isinstance(land, dict):
        land_payload = {"method": land.get("method"), "x": grid[0], "y": grid[1], "loss": grid[2],
                        "analysis": landscape_analysis(land)}
        for extra_key in ("checkpoint_step", "directions", "seed"):
            if extra_key in land:
                land_payload[extra_key] = land[extra_key]
    return {"name": name, "meta": meta if isinstance(meta, dict) else {}, "steps": len(rows),
            "curves": curves(rows), "alerts": health(rows, bad, extra),
            "landscape": land_payload,
            "trajectory": trajectory}


# --------------------------------------------------------------------- demo data

def write_demo_run(folder: Path, *, steps: int = 400, n: int = 41, seed: int = 7) -> Path:
    """A synthetic LoRA-like run: noisy decaying losses, a two-basin landscape and a
    trajectory descending into the deeper basin. Labelled synthetic in meta.json."""
    import random

    rnd = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=False)
    with (folder / "metrics.jsonl").open("w", encoding="utf-8") as fh:
        for s in range(0, steps + 1, 2):
            t = s / steps
            train = 0.9 * math.exp(-4 * t) + 0.08 + rnd.gauss(0, 0.015)
            val = 0.95 * math.exp(-3.5 * t) + 0.12 + 0.6 * max(0.0, t - 0.7) + rnd.gauss(0, 0.01)
            rec = {"step": s, "train_loss": round(train, 5), "lr": round(1e-4 * (1 - t) + 1e-6, 8),
                   "grad_norm": round(abs(rnd.gauss(1.0 - 0.6 * t, 0.1)) + (12.0 if s == 120 else 0), 5),
                   "reward": round(1 - math.exp(-3 * t) + rnd.gauss(0, 0.02), 5)}
            if s % 10 == 0:
                rec["val_loss"] = round(val, 5)
            fh.write(json.dumps(rec) + "\n")
    xs = [round(-1 + 2 * k / (n - 1), 4) for k in range(n)]

    def surface(a: float, b: float) -> float:
        deep = 0.15 + 1.4 * ((a - 0.35) ** 2 + (b + 0.2) ** 2)
        shallow = 0.45 + 3.0 * ((a + 0.5) ** 2 + (b - 0.45) ** 2)
        return round(min(deep, shallow) + 0.03 * math.sin(6 * a) * math.cos(5 * b), 5)

    (folder / "landscape.json").write_text(json.dumps({
        "schema": "rp-landscape@1", "method": "synthetic two-basin surface",
        "x": xs, "y": xs, "loss": [[surface(a, b) for a in xs] for b in xs]}), encoding="utf-8")
    pts = []
    for k in range(25):
        t = k / 24
        a, b = -0.9 + (0.35 + 0.9) * (1 - (1 - t) ** 2), 0.8 - (0.8 + 0.2) * t
        pts.append({"step": int(t * steps), "x": round(a, 4), "y": round(b, 4), "loss": surface(a, b)})
    (folder / "trajectory.json").write_text(json.dumps({"points": pts}), encoding="utf-8")
    (folder / "meta.json").write_text(json.dumps({
        "schema": "rp-train-run@1", "kind": "lora", "base_model": "demo", "synthetic": True,
        "params": {"rank": 16, "alpha": 16, "lr": 1e-4}, "created_at": "2026-12-01T00:00:00Z"}), encoding="utf-8")
    return folder


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Bench Lab training-run analytics")
    ap.add_argument("--demo", type=Path, help="write a synthetic training run into this new folder")
    ap.add_argument("--show", help="print the analysis of one run under ROGUE_PLAY_TRAINING_RUNS")
    a = ap.parse_args(argv)
    if a.demo:
        print(write_demo_run(a.demo))
    elif a.show:
        data = get_training(a.show)
        print(json.dumps({"alerts": data["alerts"], "landscape": (data["landscape"] or {}).get("analysis")}, indent=1))
    else:
        print(json.dumps(list_training(), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
