"""Listing, inspecting and serving style-lab runs and their images.

Part of :mod:`src.dashboard.research_runs` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import json
import math
import os
import tempfile
import threading
from pathlib import Path

from src.artlab.jobs import JobError

# --------------------------------------------------------------------- read API

def list_runs(prefix: str = "") -> dict:
    from src.dashboard import bench_runs  # Bench Lab: kind + benchmark fields per run
    root = runs_root()
    runs = []
    if root.is_dir():
        for path in sorted(root.iterdir(), key=lambda p: p.name):
            if prefix and not path.name.startswith(prefix):
                continue
            if not _is_run(path):
                continue
            summary = _load_json(path / "summary.json")
            summary = summary if isinstance(summary, dict) else None
            images = _pngs(_images_dir(path))
            t1 = _t1_map(path)
            m = _AGENT_RUN.match(path.name)
            runs.append({
                "name": path.name,
                "agent": m.group(1) if m else None,
                "change": _change(path),
                "shots": _shots(path, summary, images, _config(path)),
                "base": _base(path, summary),
                "mtime": int(path.stat().st_mtime),
                "dev": _score_pair(summary, path, "dev"),
                "eval": _score_pair(summary, path, "eval"),
                "has_summary": summary is not None,
                "n_images": len(images),
                "t1": {"checked": sum(1 for f in images if t1.get(f) is True), "total": len(images)},
                "has_t1_note": (path / "T1_NOTE.txt").is_file(),
                "sig": _sig_label(path),
                "sig_splits": _sig_splits(path),
                **_slot_fields(path, summary),
                **bench_runs.list_fields(path),
            })
    return {"root": str(root), "runs": runs}


def og_frames() -> dict[str, str]:
    """Shot name -> ``dev/t1/<file>`` by sorted filename index."""
    folder = ref_root() / "dev" / "t1"
    if not folder.is_dir():
        return {}
    files = sorted(p.name for p in folder.glob("*.png") if p.is_file())
    return {shot: f"dev/t1/{name}" for shot, name in zip(DEV_SHOTS, files)}


def get_run(name: str) -> dict:
    run = run_dir(name)
    summary = _load_json(run / "summary.json")
    summary = summary if isinstance(summary, dict) else None
    scores: dict = {}
    shot_deltas: dict = {"dev": {}, "eval": {}}
    for split in ("dev", "eval"):
        if summary is not None and isinstance(summary.get(split), dict):
            scores[split] = {k: list(summary[split][k]) for k in METRICS
                             if isinstance(summary[split].get(k), (list, tuple))}
            deltas = summary.get(f"{split}_shots")
            if isinstance(deltas, dict):
                shot_deltas[split] = deltas
            continue
        score = _split_score_dict(run, split)
        if isinstance(score, dict):
            scores[split] = {k: [None, score[k]] for k in METRICS if _number(score.get(k))}
    base, base_via = _resolved_base(run, summary)
    base_images: list[str] = []
    base_run = None
    if base:
        try:
            base_run = run_dir(base)
        except JobError:
            base_run = None
        if base_run is not None:
            base_images = _pngs(_full16_dir(base_run) or _images_dir(base_run))
    notes = []
    for note in _NOTE_FILES:
        try:
            notes.append((run / note).read_text(encoding="utf-8").strip())
        except (OSError, UnicodeError):
            pass
    images = _pngs(_images_dir(run))
    return {
        "name": run.name,
        "change": _change(run),
        "config": _config(run),
        "base": base,
        "base_via": base_via,
        "shots": _shots(run, summary, images, _config(run)),
        "scores": scores,
        "extra": _extra(run, summary),
        "shot_deltas": shot_deltas,
        "images": images,
        "full16": _pngs(_full16_dir(run)),
        "base_images": base_images,
        "og": og_frames(),
        "t1": _t1_map(run),
        "notes": notes,
        "graphs": _graphs(run),
        "significance": _significance(run),
        "scored": {split: {"run": _n_scored(run, split), "base": _n_scored(base_run, split)}
                   for split in ("dev", "eval")},
        **_slot_fields(run, summary),
    }


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _extra(run: Path, summary: dict | None) -> dict | None:
    """Extra style metrics of a run: ``{"dev": {...} | None, "eval": {...} | None}``, read from
    ``score_extra_{dev,eval}.json`` (``score_extra.py`` / ``exp.py --extra``). ``None`` when
    neither file is there.

    Each split has ``mean`` (metric -> the run's mean over ``n_images`` images of
    ``image_dir``), ``lower_is_better`` (metrics where less is better) and, when
    ``summary.json`` has them, ``pairs`` (metric -> ``[base, new]`` on the full-16 scale)."""
    pairs = summary.get("extra") if isinstance(summary, dict) else None
    pairs = pairs if isinstance(pairs, dict) else {}
    out: dict = {}
    for split, fname in _EXTRA_FILES.items():
        data = _load_json(run / fname)
        if not isinstance(data, dict):
            out[split] = None
            continue
        raw_mean = data.get("mean") if isinstance(data.get("mean"), dict) else {}
        mean = {m: v for m, v in raw_mean.items() if isinstance(m, str) and _number(v)}
        orient = data.get("orientation") if isinstance(data.get("orientation"), dict) else {}
        n_images, image_dir = data.get("n_images"), data.get("image_dir")
        row: dict = {"mean": mean,
                     "n_images": n_images if isinstance(n_images, int) and not isinstance(n_images, bool) else None,
                     "image_dir": image_dir if isinstance(image_dir, str) else None,
                     "lower_is_better": sorted(m for m in mean if orient.get(m) == -1)}
        rows = pairs.get(split)
        clean = {m: [pair[0], pair[1]] for m, pair in (rows.items() if isinstance(rows, dict) else ())
                 if isinstance(m, str) and isinstance(pair, (list, tuple)) and len(pair) == 2
                 and all(v is None or _number(v) for v in pair)}
        if clean:
            row["pairs"] = clean
        out[split] = row
    return out if any(v is not None for v in out.values()) else None


def journal_base(name: str, recorded: str | None = None, journals: list[dict] | None = None) -> str | None:
    """The base run the lineage view resolves through the journal for run ``name``.

    Same rule as ``lineage()``: the Base cell of the newest journal row citing the run (or
    the recorded base label) is looked up among that journal's row IDs, and the run that
    row cites is the base when it exists and is not the run itself."""
    index = journal_index(journals)
    cite = index["by_run"].get(name) or {}
    ids = index["id_runs"].get(cite.get("journal", ""), {})
    for label in (cite.get("base"), recorded):
        target = ids.get(label) if label else None
        if target and target != name:
            try:
                run_dir(target)
            except JobError:
                continue
            return target
    return None


def _resolved_base(run: Path, summary: dict | None, journals: list[dict] | None = None) -> tuple[str | None, str | None]:
    """``(base, via)``: the recorded base when that run exists (``via`` ``"run"``), else the
    journal-resolved one (``"journal"``), else the recorded label as is (``None``)."""
    base = _base(run, summary)
    if base:
        try:
            run_dir(base)
            return base, "run"
        except JobError:
            pass
    try:
        target = journal_base(run.name, base, journals)
    except (JobError, OSError, ValueError):  # a broken journal never breaks the run view
        target = None
    if target:
        return target, "journal"
    return base, None


def _graphs(run: Path) -> list[str]:
    gdir = run / "graphs"
    if not gdir.is_dir():
        return []
    return sorted(p.name for p in gdir.iterdir() if p.is_file() and _GRAPH_FILE.fullmatch(p.name))


def graph_bytes(name: str, file: str) -> bytes:
    """API-format workflow JSON the runner wrote for one shot and seed."""
    run = run_dir(name)
    if not isinstance(file, str) or not _GRAPH_FILE.fullmatch(file) or file.startswith("."):
        raise JobError("bad graph file name", 400)
    root = run / "graphs"
    path = root / file
    if not _inside(path, root) or not _inside(path, runs_root()):  # graphs/ itself may be a symlink
        raise JobError("path escapes its root", 400)
    if not path.is_file():
        raise JobError("graph not found", 404)
    return path.read_bytes()


def image_file(name: str, file: str, which: str = "run") -> Path:
    """Resolve an image path, refusing anything that escapes its root."""
    which = which or "run"
    if which not in {"run", "full16", "base", "og"}:
        raise JobError("set must be run, full16, base or og", 400)
    run = run_dir(name)
    if which == "og":
        if not isinstance(file, str) or not _SHOT.fullmatch(file):
            raise JobError("bad shot name", 400)
        rel = og_frames().get(file)
        if rel is None:
            raise JobError(f"no reference frame for {file!r}", 404)
        root = ref_root()
        path = root / rel
    else:
        if not isinstance(file, str) or not _IMAGE_FILE.fullmatch(file) or file.startswith("."):
            raise JobError("bad image file name", 400)
        if which == "run":
            root = _images_dir(run)
        elif which == "full16":
            root = _full16_dir(run)
        else:
            base, _via = _resolved_base(run, _load_json(run / "summary.json"))
            if not base:
                raise JobError("run has no recorded base", 404)
            base_run = run_dir(base)
            root = _full16_dir(base_run) or _images_dir(base_run)
        if root is None:
            raise JobError("no such image set", 404)
        path = root / file
        if not _inside(path, runs_root()):  # the image folder itself may be a symlink
            raise JobError("path escapes its root", 400)
    if not _inside(path, root):
        raise JobError("path escapes its root", 400)
    if not path.is_file():
        raise JobError("image not found", 404)
    return path


def image_bytes(name: str, file: str, which: str = "run") -> bytes:
    return image_file(name, file, which).read_bytes()


def _atomic_json(path: Path, data) -> None:
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=1, sort_keys=True)
            handle.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


_T1_LOCK = threading.Lock()


def save_t1(name: str, payload: dict) -> dict:
    run = run_dir(name)
    if not isinstance(payload, dict) or not payload:
        raise JobError("body must map image file names to true or false", 400)
    known = set(_pngs(_images_dir(run))) | set(_pngs(_full16_dir(run)))
    for key, value in payload.items():
        if not isinstance(key, str) or not _IMAGE_FILE.fullmatch(key):
            raise JobError(f"bad image file name {key!r}", 400)
        if not isinstance(value, bool):
            raise JobError(f"{key}: value must be true or false", 400)
        if key not in known:
            raise JobError(f"{key} is not an image of this run", 400)
    with _T1_LOCK:
        merged = _t1_map(run)
        merged.update(payload)
        _atomic_json(run / "t1_checked.json", merged)
    return merged


# Sibling imports come last so the modules can import each other in any order.
from .lab import journal_index
from .paths import (
    _AGENT_RUN,
    _EXTRA_FILES,
    _GRAPH_FILE,
    _IMAGE_FILE,
    _NOTE_FILES,
    _SHOT,
    DEV_SHOTS,
    METRICS,
    _base,
    _change,
    _config,
    _full16_dir,
    _images_dir,
    _inside,
    _is_run,
    _load_json,
    _n_scored,
    _pngs,
    _score_pair,
    _shots,
    _sig_label,
    _sig_splits,
    _significance,
    _slot_fields,
    _split_score_dict,
    _t1_map,
    ref_root,
    run_dir,
    runs_root,
)
