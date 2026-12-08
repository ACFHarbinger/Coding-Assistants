"""Read-only benchmark review over style-lab run folders (REQUESTS lane 1).

Lists runs under ``ROGUE_PLAY_RESEARCH_RUNS`` (default ``<repo>/temp/ref-frames/runs``),
builds DEV/EVAL score trends, per-shot ``dino_cos`` deltas versus a chosen base, and
serves comparison sheets. No writes. Never reads ``generation/benchmark/keys/``.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

from src.dashboard.research import runs as rr
from src.shared.errors import JobError

METRICS = rr.METRICS
_SHEET = re.compile(r"^sheet[A-Za-z0-9_.-]{0,96}\.(?:jpg|jpeg|png|webp)$")
_CONTENT = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
_JSON = "application/json; charset=utf-8"
_SPLITS = ("dev", "eval")


def _finite(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _q(query: dict[str, list[str]], key: str, default: str = "") -> str:
    raw = (query.get(key) or [default])[0]
    return raw if isinstance(raw, str) else default


def _metric(name: str) -> str:
    if name not in METRICS:
        raise JobError(f"metric must be one of {', '.join(METRICS)}", 400)
    return name


def _splits(raw: str) -> tuple[str, ...]:
    value = (raw or "both").strip().lower()
    if value in {"", "both", "all"}:
        return _SPLITS
    if value in _SPLITS:
        return (value,)
    raise JobError("split must be dev, eval or both", 400)


def _sheet_names(run: Path) -> list[str]:
    names = []
    try:
        entries = list(run.iterdir())
    except OSError:
        return names
    for path in sorted(entries, key=lambda p: p.name):
        if not path.is_file() or path.is_symlink():
            continue
        if not _SHEET.fullmatch(path.name):
            continue
        if not rr._inside(path, run) or "key" in path.name.lower():
            continue
        names.append(path.name)
    return names


def _split_metrics(run: Path, split: str) -> dict[str, float]:
    score = rr._split_score_dict(run, split)
    if not isinstance(score, dict):
        return {}
    return {k: float(score[k]) for k in METRICS if _finite(score.get(k))}


def _per_image_dino(run: Path, split: str) -> list[dict]:
    score = rr._split_score_dict(run, split)
    rows: list[dict] = []
    if not isinstance(score, dict) or not isinstance(score.get("per_image"), list):
        return rows
    for item in score["per_image"]:
        if not isinstance(item, dict):
            continue
        file = item.get("file")
        if not isinstance(file, str) or not file or ".." in file or "/" in file:
            continue
        dino = item.get("dino_cos")
        rows.append({
            "file": file,
            "shot": rr._shot_of(file) if file.endswith(".png") else file.rsplit(".", 1)[0].rsplit("_s", 1)[0],
            "dino_cos": float(dino) if _finite(dino) else None,
        })
    return rows


def list_runs() -> dict:
    listed = rr.list_runs()
    runs = []
    for row in listed.get("runs") or []:
        name = row.get("name")
        if not isinstance(name, str):
            continue
        try:
            path = rr.run_dir(name)
        except JobError:
            continue
        sheets = _sheet_names(path)
        runs.append({
            "name": name,
            "mtime": row.get("mtime"),
            "base": row.get("base"),
            "agent": row.get("agent"),
            "n_images": row.get("n_images") or 0,
            "n_sheets": len(sheets),
            "sheets": sheets,
            "dev": _split_metrics(path, "dev") or None,
            "eval": _split_metrics(path, "eval") or None,
        })
    return {"root": listed.get("root"), "metrics": list(METRICS), "runs": runs}


def trends(metric: str = "composite_score", split: str = "both") -> dict:
    key = _metric(metric or "composite_score")
    wanted = _splits(split)
    listed = list_runs()
    series = {s: [] for s in wanted}
    for row in listed["runs"]:
        for s in wanted:
            scores = row.get(s) or {}
            if key not in scores:
                continue
            series[s].append({
                "name": row["name"],
                "mtime": row["mtime"],
                "value": scores[key],
            })
    for points in series.values():
        points.sort(key=lambda p: (p["mtime"] is None, p["mtime"] or 0, p["name"]))
    return {"metric": key, "splits": list(wanted), "series": series}


def deltas(run: str, base: str, split: str = "both") -> dict:
    if not run or not base:
        raise JobError("run and base are required", 400)
    if run == base:
        raise JobError("run and base must differ", 400)
    wanted = _splits(split)
    run_dir = rr.run_dir(run)
    base_dir = rr.run_dir(base)
    out = {"run": run_dir.name, "base": base_dir.name, "splits": {}}
    for s in wanted:
        by_file = {row["file"]: row for row in _per_image_dino(base_dir, s)}
        rows = []
        for row in _per_image_dino(run_dir, s):
            other = by_file.get(row["file"])
            run_v, base_v = row["dino_cos"], other["dino_cos"] if other else None
            delta = round(run_v - base_v, 6) if (run_v is not None and base_v is not None) else None
            rows.append({
                "file": row["file"],
                "shot": row["shot"],
                "run": run_v,
                "base": base_v,
                "delta": delta,
            })
        out["splits"][s] = rows
    return out


def sheets(run: str) -> dict:
    path = rr.run_dir(run)
    items = []
    for name in _sheet_names(path):
        file = path / name
        try:
            size = file.stat().st_size
        except OSError:
            continue
        items.append({"file": name, "bytes": size, "content_type": _CONTENT.get(file.suffix.lower(), "application/octet-stream")})
    return {"run": path.name, "sheets": items}


def sheet_bytes(run: str, file: str) -> tuple[bytes, str]:
    if not isinstance(file, str) or not _SHEET.fullmatch(file) or ".." in file or "/" in file:
        raise JobError("bad sheet name", 400)
    path = rr.run_dir(run) / file
    if not path.is_file() or path.is_symlink() or not rr._inside(path, rr.run_dir(run)):
        raise JobError("no sheet", 404)
    if "key" in path.name.lower():
        raise JobError("no sheet", 404)
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise JobError("no sheet", 404) from exc
    return data, _CONTENT.get(path.suffix.lower(), "application/octet-stream")


def claims(method: str, path: str) -> bool:
    if method != "GET":
        return False
    if path in {"/bench-review/runs", "/bench-review/trends", "/bench-review/deltas", "/bench-review/sheets"}:
        return True
    return path == "/bench-review/sheet"


def handle(method: str, path: str, query: dict[str, list[str]], body: dict | None):
    del body
    if method != "GET":
        return None
    if path == "/bench-review/runs":
        return 200, list_runs(), _JSON
    if path == "/bench-review/trends":
        return 200, trends(_q(query, "metric", "composite_score"), _q(query, "split", "both")), _JSON
    if path == "/bench-review/deltas":
        return 200, deltas(_q(query, "run"), _q(query, "base"), _q(query, "split", "both")), _JSON
    if path == "/bench-review/sheets":
        return 200, sheets(_q(query, "run")), _JSON
    if path == "/bench-review/sheet":
        data, ctype = sheet_bytes(_q(query, "run"), _q(query, "file"))
        return 200, data, ctype
    return None
