"""Bench Lab step 4: analytics across benchmark and style-lab runs.

``GET /research/bench/analytics`` returns, for every scored run in the runs root:

- ``runs``: name, kind, base, scores per ``<split>_<tier>``, annotation counts per label,
  and ``params`` — the numeric sampling parameters of the run's config
  (``workflow_defaults`` cfg/steps/size, mean IP-Adapter weight, each LoRA strength as
  ``lora:<name>``), so runs can be compared in parameter space (parallel coordinates).
- ``per_image``: one row per scored image (run, file, shot, seed, metrics).
- ``metrics`` / ``params``: the column names present.

Runs recorded by the workbench launcher (``<data>/workbench/runs``) are listed too, as
``wb-<id>`` rows with ``source: "workbench"``. Their ``dry_run: true`` placeholders are hidden
unless the route is called with ``include_dry_runs=1`` (analytics and importance).

``GET /research/bench/embedding?runs=a,b&dims=3`` projects images (generated and their OG
frames) to 2 or 3 dimensions with PCA over cheap content features (a 16×16 grey thumbnail
plus 8-bin RGB histograms, 280 dims), returning the explained variance per axis. PIL and
numpy are imported lazily; without them the route answers 503.
"""

from __future__ import annotations

import functools
import math
import re
from pathlib import Path

from src.dashboard.bench import annotations as bench_annotations
from src.dashboard.bench import runs as bench_runs
from src.dashboard.bridge import workbench as workbench_bridge
from src.dashboard.research import runs as rr
from src.shared.errors import JobError

MAX_EMBED_IMAGES = 600
_LORA = re.compile(r"[^A-Za-z0-9_.-]+")
# Measured 2-seed paired 95% noise floors (harness/src/style_lab/significance.py).
DEFAULT_FLOOR95: dict[str, float] = {"dev": 0.0128, "eval": 0.0167}
LOWER_IS_BETTER: frozenset[str] = frozenset({"cel_low_zdist"})


def _num(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def run_params(config: dict | None) -> dict[str, float]:
    """Numeric parameters of a run config, flattened for comparison across runs."""
    out: dict[str, float] = {}
    if not isinstance(config, dict):
        return out
    wd = config.get("workflow_defaults") if isinstance(config.get("workflow_defaults"), dict) else {}
    for key in ("cfg", "steps", "width", "height", "denoise", "ipadapter_weight"):
        v = _num(wd.get(key))
        if v is not None:
            out[key] = v
    for item in wd.get("loras") or []:
        name, strength = None, None
        if isinstance(item, (list, tuple)) and item and isinstance(item[0], str):
            name, strength = item[0], _num(item[1]) if len(item) > 1 else None
        elif isinstance(item, dict) and isinstance(item.get("name"), str):
            name, strength = item["name"], _num(item.get("strength", item.get("strength_model")))
        if name and strength is not None:
            out["lora:" + _LORA.sub("_", Path(name).stem)[:48]] = strength
    weights = [_num(s.get("ipadapter_weight")) for s in (config.get("shots") or {}).values() if isinstance(s, dict)]
    weights = [w for w in weights if w is not None]
    if weights:
        out["ipadapter_weight_mean"] = round(sum(weights) / len(weights), 5)
    return out


def _style_lab_scores(run: Path) -> dict[str, dict]:
    out = {}
    for split, name in rr._SCORE_FILES.items():
        data = rr._load_json(run / name)
        if isinstance(data, dict) and _num(data.get("composite_score")) is not None:
            out[f"{split}_t1"] = data
    return out


def _sig_split_block(raw: dict | None) -> dict | None:
    if not isinstance(raw, dict):
        return None
    comp = raw.get("composite") if isinstance(raw.get("composite"), dict) else {}
    noise = raw.get("noise") if isinstance(raw.get("noise"), dict) else {}
    delta = _num(comp.get("delta"))
    if delta is None:
        delta = _num(raw.get("reported_delta"))
    if delta is None:
        return None
    ci_raw = comp.get("ci95")
    ci95 = None
    if isinstance(ci_raw, list) and len(ci_raw) == 2:
        lo, hi = _num(ci_raw[0]), _num(ci_raw[1])
        if lo is not None and hi is not None:
            ci95 = [round(lo, 5), round(hi, 5)]
    floor95 = _num(noise.get("floor95"))
    label = noise.get("label") if noise.get("label") in ("real", "noise") else (
        ("real" if floor95 is not None and abs(delta) > floor95 else "noise") if floor95 is not None else None
    )
    out = {
        "delta": round(delta, 5),
        "ci95": ci95,
        "floor95": round(floor95, 5) if floor95 is not None else None,
        "z": round(_num(noise.get("z")), 3) if _num(noise.get("z")) is not None else None,
        "label": label,
        "n_images": raw.get("n_images") if isinstance(raw.get("n_images"), int) else None,
        "n_changed": raw.get("n_changed") if isinstance(raw.get("n_changed"), int) else None,
        "shots_improved": comp.get("shots_improved") if isinstance(comp.get("shots_improved"), int) else None,
        "shots_worsened": comp.get("shots_worsened") if isinstance(comp.get("shots_worsened"), int) else None,
        "one_shot_carries": bool(comp.get("one_shot_carries")) if "one_shot_carries" in comp else None,
        "wilcoxon_p": round(_num(comp.get("wilcoxon_p")), 4) if _num(comp.get("wilcoxon_p")) is not None else None,
        "source": "significance.json",
    }
    return out


def _pick_split_composite(scores: dict[str, dict], split: str) -> float | None:
    for tier in ("t1", "t2", "all"):
        blk = scores.get(f"{split}_{tier}")
        if isinstance(blk, dict) and _num(blk.get("composite_score")) is not None:
            return float(blk["composite_score"])
    return None


def _extract_significance(run_path: Path, row: dict, runs_by_name: dict[str, dict]) -> dict | None:
    raw = rr._significance(run_path)
    if isinstance(raw, dict):
        dev = _sig_split_block(raw.get("dev"))
        ev = _sig_split_block(raw.get("eval"))
        if dev or ev:
            labels = {b["label"] for b in (dev, ev) if b and b.get("label")}
            sig = raw.get("sig") if raw.get("sig") in ("real", "noise", "mixed") else (
                "mixed" if len(labels) > 1 else next(iter(labels), None)
            )
            return {"base": raw.get("base") or row.get("base"), "sig": sig,
                    "dev": dev, "eval": ev, "source": "significance.json"}
    base_name = row.get("base")
    if not base_name or base_name not in runs_by_name:
        return None
    base_scores = runs_by_name[base_name]["scores"]
    splits: dict[str, dict | None] = {}
    labels: set[str] = set()
    for split in ("dev", "eval"):
        cur = _pick_split_composite(row["scores"], split)
        ref = _pick_split_composite(base_scores, split)
        if cur is None or ref is None:
            splits[split] = None
            continue
        delta = round(cur - ref, 5)
        floor95 = DEFAULT_FLOOR95[split]
        lbl = "real" if abs(delta) > floor95 else "noise"
        labels.add(lbl)
        splits[split] = {
            "delta": delta, "ci95": None, "floor95": floor95,
            "z": round(delta / (floor95 / 1.96), 3) if floor95 > 0 else None,
            "label": lbl, "n_images": row.get("n_images"), "n_changed": None,
            "shots_improved": None, "shots_worsened": None, "one_shot_carries": None,
            "wilcoxon_p": None, "source": "paired_fallback",
        }
    if not any(splits.values()):
        return None
    sig = "mixed" if len(labels) > 1 else next(iter(labels), None)
    return {"base": base_name, "sig": sig, "dev": splits["dev"], "eval": splits["eval"], "source": "paired_fallback"}


def analytics(include_dry_runs: bool = False) -> dict:
    """Scored runs of the research root plus workbench-launched runs (``source: "workbench"``).

    Workbench runs whose record has ``dry_run: true`` are hidden unless ``include_dry_runs``
    (query flag ``include_dry_runs=1``).
    """
    runs, per_image = [], []
    metrics: set[str] = set()
    params: set[str] = set()
    listed = rr.list_runs()
    run_paths: dict[str, Path] = {}
    sources: list[tuple[dict, Path, dict]] = []
    for row in listed["runs"]:
        sources.append((row, rr.runs_root() / row["name"], {"source": "research"}))
    for name, path, rec in workbench_bridge.iter_runs(include_dry_runs, (rr.runs_root(),)):
        row = {"name": name, "kind": "workbench", "base": None, "agent": rec.get("agent"),
               "mtime": int(path.stat().st_mtime), "n_images": 0}
        sources.append((row, path, workbench_bridge.marker(name, rec)))
    for row, run, extra in sources:
        is_bench = row.get("kind") == "benchmark"
        files = bench_runs.score_files(run) if is_bench else _style_lab_scores(run)
        if not files:
            continue
        scores = {key: bench_runs.scalars(s) for key, s in files.items()}
        for s in scores.values():
            metrics.update(s)
        p = run_params(rr._config(run))
        params.update(p)
        run_paths[row["name"]] = run
        labels = {} if extra["source"] == workbench_bridge.SOURCE else bench_annotations.label_counts(run)
        runs.append({"name": row["name"], "kind": row.get("kind"), "base": row.get("base"),
                     "agent": row.get("agent"), "mtime": row.get("mtime"), "scores": scores, "params": p,
                     "n_images": row.get("n_images"), "labels": labels, **extra})
        for key, score in files.items():
            for img in score.get("per_image") or []:
                if not isinstance(img, dict) or not isinstance(img.get("file"), str):
                    continue
                file = Path(img["file"]).name
                m = bench_runs._SEED_FILE.fullmatch(file)
                vals = {k: img[k] for k in bench_runs.PER_IMAGE if _num(img.get(k)) is not None}
                per_image.append({"run": row["name"], "score": key, "file": file,
                                  "shot": m.group("shot") if m else rr._shot_of(file),
                                  "seed": int(m.group("seed")) if m else None, **vals})
    runs_by_name = {r["name"]: r for r in runs}
    for r in runs:
        r["significance"] = _extract_significance(run_paths[r["name"]], r, runs_by_name)
    return {"runs": runs, "per_image": per_image, "metrics": sorted(metrics), "params": sorted(params),
            "default_floors": dict(DEFAULT_FLOOR95)}


# --------------------------------------------------------------------- L4: parameter importance

def _ranks(values: list[float]) -> list[float]:
    n = len(values)
    order = sorted(range(n), key=lambda i: values[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i + 1
        while j < n and values[order[j]] == values[order[i]]:
            j += 1
        avg = (i + j - 1) / 2.0 + 1.0
        for k in range(i, j):
            ranks[order[k]] = avg
        i = j
    return ranks


def _spearman(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    if n < 3:
        return 0.0
    rx, ry = _ranks(xs), _ranks(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return (num / (dx * dy)) if dx > 0 and dy > 0 else 0.0


def _eta_squared(xs: list[float], ys: list[float]) -> float:
    """Variance explained across distinct values (<=5) or quantile bins (up to 4) for non-monotonic effects."""
    n = len(xs)
    if n < 3:
        return 0.0
    my = sum(ys) / n
    ss_tot = sum((y - my) ** 2 for y in ys)
    if ss_tot <= 1e-18:
        return 0.0
    distinct = sorted(set(xs))
    if len(distinct) < 2:
        return 0.0
    groups: dict[int, list[float]] = {}
    if len(distinct) <= 5:
        idx_map = {v: i for i, v in enumerate(distinct)}
        for x, y in zip(xs, ys):
            groups.setdefault(idx_map[x], []).append(y)
    else:
        n_bins = min(4, max(2, n // 2))
        order = sorted(range(n), key=lambda i: xs[i])
        for rank, idx in enumerate(order):
            b = min(n_bins - 1, (rank * n_bins) // n)
            groups.setdefault(b, []).append(ys[idx])
    ss_between = sum(len(g) * ((sum(g) / len(g)) - my) ** 2 for g in groups.values())
    return max(0.0, min(1.0, ss_between / ss_tot))


def parameter_importance(metric: str = "composite_score", score_key: str = "", kind: str = "all",
                         data: dict | None = None, include_dry_runs: bool = False) -> dict:
    """Rank numeric parameters by combined Spearman |rho| and binned eta^2 variance explained.

    Workbench runs count (``kind="workbench"``); their dry-run placeholders only with
    ``include_dry_runs`` (query flag ``include_dry_runs=1``).
    """
    snap = data if isinstance(data, dict) else analytics(include_dry_runs)
    runs = snap.get("runs") or []
    if kind and kind != "all":
        runs = [r for r in runs if r.get("kind") == kind]
    if not score_key:
        keys = sorted({k for r in runs for k in (r.get("scores") or {})})
        for pref in ("dev_t1", "dev_t2", "eval_t1"):
            if pref in keys:
                score_key = pref
                break
        if not score_key and keys:
            score_key = keys[0]
    lower = metric in LOWER_IS_BETTER
    scored_runs = []
    for r in runs:
        sc = (r.get("scores") or {}).get(score_key) or {}
        val = _num(sc.get(metric))
        if val is not None:
            scored_runs.append((r, val))
    param_names = sorted({p for r, _ in scored_runs for p in (r.get("params") or {})})
    items = []
    for pname in param_names:
        pairs = [(float(r["params"][pname]), y) for r, y in scored_runs if _num((r.get("params") or {}).get(pname)) is not None]
        if len(pairs) < 3:
            continue
        xs = [p[0] for p in pairs]
        ys = [p[1] for p in pairs]
        if len(set(xs)) < 2:
            continue
        rho = _spearman(xs, ys)
        eta2 = _eta_squared(xs, ys)
        raw_score = max(0.0, min(1.0, 0.5 * abs(rho) + 0.5 * eta2))
        best_pair = min(pairs, key=lambda p: p[1]) if lower else max(pairs, key=lambda p: p[1])
        direction = (-1 if rho > 0 else 1) if lower else (1 if rho > 0 else -1)
        if abs(rho) < 1e-6:
            direction = 0
        items.append({
            "param": pname, "raw_score": round(raw_score, 4), "importance": 0.0,
            "spearman": round(rho, 4), "eta2": round(eta2, 4), "direction": direction,
            "n": len(pairs), "min": min(xs), "max": max(xs),
            "best_value": best_pair[0], "best_score": round(best_pair[1], 5),
        })
    total = sum(it["raw_score"] for it in items)
    for it in items:
        it["importance"] = round(it["raw_score"] / total, 4) if total > 0 else round(1.0 / len(items), 4)
    items.sort(key=lambda it: (-it["importance"], -abs(it["spearman"]), it["param"]))
    return {"metric": metric, "score_key": score_key, "kind": kind or "all",
            "lower_is_better": lower, "runs_considered": len(scored_runs), "params": items}


# --------------------------------------------------------------------- L4: run comparison

def _run_path(name: str) -> Path:
    """A research run dir, or a workbench run (``wb-<id>``) by its exact name, dry or not."""
    if isinstance(name, str) and name.startswith(workbench_bridge.PREFIX):
        hit = workbench_bridge.resolve(name)
        if hit is None:
            raise JobError(f"no run {name!r}", 404)
        return hit[0]
    return rr.run_dir(name)


def compare_runs(run_a: str, run_b: str, score_key: str = "") -> dict:
    """Side-by-side comparison of two runs: metric deltas vs noise floor, param diff, per-shot deltas."""
    if not run_a or not run_b:
        raise JobError("parameters 'a' and 'b' are required", 400)
    path_a = _run_path(run_a)
    path_b = _run_path(run_b)
    files_a = bench_runs.score_files(path_a) if bench_runs.is_benchmark(path_a) else _style_lab_scores(path_a)
    files_b = bench_runs.score_files(path_b) if bench_runs.is_benchmark(path_b) else _style_lab_scores(path_b)
    shared = sorted(set(files_a) & set(files_b))
    available = sorted(set(files_a) | set(files_b))
    chosen = score_key if score_key and (score_key in files_a or score_key in files_b) else ""
    if not chosen:
        for pref in ("dev_t1", "dev_t2", "eval_t1", "eval_t2"):
            if pref in shared:
                chosen = pref
                break
    if not chosen:
        chosen = shared[0] if shared else (available[0] if available else "")
    split = chosen.split("_", 1)[0] if "_" in chosen else "dev"
    sa = bench_runs.scalars(files_a[chosen]) if chosen in files_a else {}
    sb = bench_runs.scalars(files_b[chosen]) if chosen in files_b else {}

    sig_raw = rr._significance(path_a)
    sig_match = sig_raw if isinstance(sig_raw, dict) and sig_raw.get("base") == run_b else None
    sig_split = _sig_split_block(sig_match.get(split)) if sig_match else None

    metric_rows = []
    for m in sorted(set(sa) | set(sb)):
        va, vb = _num(sa.get(m)), _num(sb.get(m))
        delta = round(va - vb, 5) if va is not None and vb is not None else None
        floor95 = None
        label = None
        if m == "composite_score" and delta is not None:
            floor95 = sig_split["floor95"] if sig_split and sig_split.get("floor95") is not None else DEFAULT_FLOOR95.get(split)
            if sig_split and sig_split.get("label"):
                label = sig_split["label"]
            elif floor95 is not None:
                label = "real" if abs(delta) > floor95 else "noise"
        metric_rows.append({"metric": m, "a": va, "b": vb, "delta": delta, "floor95": floor95,
                            "label": label, "lower_is_better": m in LOWER_IS_BETTER})

    pa = run_params(rr._config(path_a))
    pb = run_params(rr._config(path_b))
    changed, same = [], []
    for k in sorted(set(pa) | set(pb)):
        va, vb = pa.get(k), pb.get(k)
        if va == vb:
            same.append({"param": k, "value": va})
        else:
            changed.append({"param": k, "a": va, "b": vb,
                            "delta": round(va - vb, 5) if va is not None and vb is not None else None})

    def _per_img(files: dict[str, dict]) -> dict[tuple[str, int | None], dict]:
        out: dict[tuple[str, int | None], dict] = {}
        raw = files.get(chosen) or {}
        for img in raw.get("per_image") or []:
            if not isinstance(img, dict) or not isinstance(img.get("file"), str):
                continue
            fname = Path(img["file"]).name
            m = bench_runs._SEED_FILE.fullmatch(fname)
            shot = m.group("shot") if m else rr._shot_of(fname)
            seed = int(m.group("seed")) if m else None
            vals = {k: float(img[k]) for k in bench_runs.PER_IMAGE if _num(img.get(k)) is not None}
            out[(shot, seed)] = {"file": fname, "vals": vals}
        return out

    imgs_a, imgs_b = _per_img(files_a), _per_img(files_b)
    shots = []
    for key in sorted(set(imgs_a) & set(imgs_b), key=lambda k: (k[0], k[1] or -1)):
        ia, ib = imgs_a[key], imgs_b[key]
        deltas = {m: round(ia["vals"][m] - ib["vals"][m], 5)
                  for m in sorted(set(ia["vals"]) & set(ib["vals"]))}
        shots.append({"shot": key[0], "seed": key[1], "file_a": ia["file"], "file_b": ib["file"], "deltas": deltas})

    return {"run_a": run_a, "run_b": run_b, "score_key": chosen, "available_keys": available,
            "metrics": metric_rows, "params": {"changed": changed, "same": same},
            "shots": shots, "significance": sig_split}


# --------------------------------------------------------------------- embedding

@functools.lru_cache(maxsize=4096)
def _features(path: str, mtime_ns: int) -> tuple[float, ...]:  # mtime in the key: re-read when it changes
    from PIL import Image

    with Image.open(path) as im:
        rgb = im.convert("RGB")
        grey = rgb.convert("L").resize((16, 16), Image.BILINEAR)
        thumb = [v / 255.0 for v in grey.tobytes()]
        hist = rgb.resize((64, 64), Image.BILINEAR).histogram()  # 3 x 256
    feats = list(thumb)
    for c in range(3):
        bins = hist[c * 256:(c + 1) * 256]
        total = float(sum(bins)) or 1.0
        feats += [sum(bins[i * 32:(i + 1) * 32]) / total for i in range(8)]
    return tuple(feats)


def pca(rows: list[list[float]], dims: int) -> tuple[list[list[float]], list[float]]:
    """Project rows on their first ``dims`` principal axes: (coordinates, explained ratios)."""
    import numpy as np

    x = np.asarray(rows, dtype=float)
    x = x - x.mean(axis=0, keepdims=True)
    if x.shape[0] < 2:
        return [[0.0] * dims for _ in rows], [0.0] * dims
    _, s, vt = np.linalg.svd(x, full_matrices=False)
    k = min(dims, vt.shape[0])
    coords = x @ vt[:k].T
    var = s ** 2
    ratio = (var[:k] / var.sum()).tolist() if var.sum() > 0 else [0.0] * k
    coords = np.pad(coords, ((0, 0), (0, dims - k)))
    ratio += [0.0] * (dims - k)
    return coords.round(5).tolist(), [round(r, 5) for r in ratio]


def embedding(run_names: list[str], dims: int = 3) -> dict:
    if dims not in (2, 3):
        raise JobError("dims must be 2 or 3", 400)
    deduped = list(dict.fromkeys(r for r in run_names if r))
    if not deduped or len(deduped) > 12:
        raise JobError("pick 1..12 runs", 400)
    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
    except ImportError as exc:
        raise JobError(f"embedding needs numpy and Pillow in the control python ({exc.name} missing)", 503) from exc
    points, rows, seen_og = [], [], set()
    for name in deduped:
        data = bench_runs.compare(name)
        for shot in data["shots"]:
            if shot["og"] and shot["og"] not in seen_og:
                try:
                    path = bench_runs.image_path(name, "og", shot=shot["shot"])
                except JobError:
                    path = None
                if path is not None:
                    seen_og.add(shot["og"])
                    points.append({"kind": "og", "run": name, "shot": shot["shot"], "seed": None, "file": None})
                    rows.append(path)
            for v in shot["variants"]:
                if v["exists"] and v["file"]:
                    try:
                        img_path = bench_runs.image_path(name, "gen", file=v["file"])
                    except JobError:
                        continue
                    points.append({"kind": "gen", "run": name, "shot": shot["shot"], "seed": v["seed"], "file": v["file"]})
                    rows.append(img_path)
        if len(points) > MAX_EMBED_IMAGES:
            raise JobError(f"at most {MAX_EMBED_IMAGES} images per embedding", 400)
    valid_points, feats, skipped = [], [], 0
    for point, path in zip(points, rows):
        try:
            st = path.stat()
            feats.append(list(_features(str(path), st.st_mtime_ns)))
            valid_points.append(point)
        except (OSError, ValueError):
            skipped += 1
    coords, ratio = pca(feats, dims) if feats else ([], [0.0] * dims)
    for p, c in zip(valid_points, coords):
        p["xyz"] = c
    return {"method": "pca", "features": "grey16x16+rgb_hist8", "dims": dims, "explained": ratio,
            "points": valid_points, "skipped": skipped}
