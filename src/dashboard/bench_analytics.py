"""Bench Lab step 4: analytics across benchmark and style-lab runs.

``GET /research/bench/analytics`` returns, for every scored run in the runs root:

- ``runs``: name, kind, base, scores per ``<split>_<tier>``, annotation counts per label,
  and ``params`` — the numeric sampling parameters of the run's config
  (``workflow_defaults`` cfg/steps/size, mean IP-Adapter weight, each LoRA strength as
  ``lora:<name>``), so runs can be compared in parameter space (parallel coordinates).
- ``per_image``: one row per scored image (run, file, shot, seed, metrics).
- ``metrics`` / ``params``: the column names present.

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

from src.artlab.jobs import JobError
from src.dashboard import bench_annotations, bench_runs
from src.dashboard import research_runs as rr

MAX_EMBED_IMAGES = 600
_LORA = re.compile(r"[^A-Za-z0-9_.-]+")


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


def analytics() -> dict:
    runs, per_image = [], []
    metrics: set[str] = set()
    params: set[str] = set()
    listed = rr.list_runs()
    for row in listed["runs"]:
        run = rr.runs_root() / row["name"]
        is_bench = row.get("kind") == "benchmark"
        files = bench_runs.score_files(run) if is_bench else _style_lab_scores(run)
        if not files:
            continue
        scores = {key: bench_runs.scalars(s) for key, s in files.items()}
        for s in scores.values():
            metrics.update(s)
        p = run_params(rr._config(run))
        params.update(p)
        runs.append({"name": row["name"], "kind": row.get("kind"), "base": row.get("base"),
                     "agent": row.get("agent"), "mtime": row.get("mtime"), "scores": scores, "params": p,
                     "n_images": row.get("n_images"), "labels": bench_annotations.label_counts(run)})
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
    return {"runs": runs, "per_image": per_image, "metrics": sorted(metrics), "params": sorted(params)}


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
