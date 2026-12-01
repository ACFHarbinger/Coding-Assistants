"""Research runs: list and inspect style-lab run folders, serve their images, record T1
checks, and launch new experiments through ``harness/src/style_lab/exp.py``.

Roots come from the environment (never hard-coded home paths):

- ``ROGUE_PLAY_RESEARCH_RUNS``: run folders, default ``<repo>/temp/ref-frames/runs``.
- ``ROGUE_PLAY_REF_FRAMES``: reference frames, default ``<repo>/temp/ref-frames``.
- ``ROGUE_PLAY_STYLE_PYTHON``: the python that runs the experiment, default ``python3``.
- ``COMFYUI_URL``: ComfyUI, default ``http://127.0.0.1:8188``. Launching refuses with 503
  when ``GET /system_stats`` does not answer.

The launcher is an in-process queue with one worker thread: one job at a time. The
worker holds ``<runs root>/_claude_lab/gpu.lock`` (``fcntl.flock`` LOCK_EX) for the render,
and tells ``exp.py`` it already holds it (``ROGUE_PLAY_GPU_LOCK_HELD=1``). ``exp.py``
releases that hold when its renders are done (``ROGUE_PLAY_GPU_LOCK_FD``), so scoring does
not block the slot.

Read-only views for the Runs tab: ``lineage()`` (runs as a forest by base, joined with
the journal rows that cite them; the leaderboard reads the same nodes), ``comfy_queue()``
(ComfyUI ``/queue`` summary, 503 when ComfyUI is down) and ``gpu_lock_state()``.
``RunLauncher.submit_sweep`` queues one edit template over up to 12 values.
"""

from __future__ import annotations

import argparse
import collections
import fcntl
import json
import logging
import math
import os
import queue
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from pathlib import Path

from src.artlab.jobs import JobError, data_root, repo_root
from src.core.fsm import IllegalTransition, Machine, TransitionLog, TransitionRecord

DEV_SHOTS = ("dev1_cap", "dev2_bucket", "dev3_gym", "dev4_behind", "dev5_cheer_stand",
             "dev6_cheer_shock", "dev7_bikini_up", "dev8_closeup")
METRICS = ("composite_score", "dino_style_cos", "siglip_cos", "dino_cos", "cel_low_zdist")
LAB_DIR = "_claude_lab"
DEFAULT_BASE = "_dev8_t1_baseline_v2_20261130"

_RUN_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
_IMAGE_FILE = re.compile(r"^[A-Za-z0-9_.-]+\.png$")
_GRAPH_FILE = re.compile(r"^[A-Za-z0-9_.-]+\.json$")
_SHOT = re.compile(r"^[A-Za-z0-9_]{1,64}$")
_AGENT = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
_EXP_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
_AGENT_RUN = re.compile(r"^_agent_(gemini_[a-c]|[a-z0-9]+)_")
# Names the routes use under /research/runs/ that can never be run folders.
_RESERVED = {LAB_DIR, "jobs", "lineage", "sweep"}
STANDARD_SEEDS = (101, 202)
SWEEP_MAX = 12
_SCORE_FILES = {"dev": "score_dev_t1.json", "eval": "score_eval_t1.json"}
_EXTRA_FILES = {"dev": "score_extra_dev.json", "eval": "score_extra_eval.json"}
_NOTE_FILES = ("T1_NOTE.txt", "SUPERSEDED.txt")


# --------------------------------------------------------------------- config

def runs_root() -> Path:
    raw = os.environ.get("ROGUE_PLAY_RESEARCH_RUNS", "").strip()
    return (Path(raw).expanduser() if raw else repo_root() / "temp" / "ref-frames" / "runs").resolve()


def ref_root() -> Path:
    raw = os.environ.get("ROGUE_PLAY_REF_FRAMES", "").strip()
    return (Path(raw).expanduser() if raw else repo_root() / "temp" / "ref-frames").resolve()


def style_python() -> str:
    return os.environ.get("ROGUE_PLAY_STYLE_PYTHON", "").strip() or "python3"


def comfy_url() -> str:
    return (os.environ.get("COMFYUI_URL", "").strip() or "http://127.0.0.1:8188").rstrip("/")


def gpu_lock_path() -> Path:
    return runs_root() / LAB_DIR / "gpu.lock"


def transition_log_path() -> Path:
    """The launcher's hash-chained transition log (``src.core.fsm``): outside the repo.

    ``ROGUE_PLAY_LAUNCHER_LOG`` overrides it; default ``$ROGUE_PLAY_DATA/dashboard/
    research-runs-transitions.jsonl``."""
    raw = os.environ.get("ROGUE_PLAY_LAUNCHER_LOG", "").strip()
    return (Path(raw).expanduser() if raw else data_root() / "dashboard" / "research-runs-transitions.jsonl").resolve()


# --------------------------------------------------------------------- helpers

def _load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return True


def run_dir(name: str, *, must_exist: bool = True) -> Path:
    if not isinstance(name, str) or not _RUN_NAME.fullmatch(name) or name in _RESERVED or ".." in name:
        raise JobError("bad run name", 400)
    root = runs_root()
    path = root / name
    if not _inside(path, root) or path.resolve().parent != root:
        raise JobError("bad run name", 400)
    if must_exist and not path.is_dir():
        raise JobError(f"no run {name!r}", 404)
    return path


def _images_dir(run: Path) -> Path | None:
    for sub in ("images", "t1"):
        if (run / sub).is_dir():
            return run / sub
    return None


def _full16_dir(run: Path) -> Path | None:
    for sub in ("full16", "full16_images"):
        if (run / sub).is_dir():
            return run / sub
    return None


def _pngs(folder: Path | None) -> list[str]:
    if folder is None:
        return []
    return sorted(p.name for p in folder.iterdir() if p.is_file() and _IMAGE_FILE.fullmatch(p.name))


def _shot_of(file: str) -> str:
    return file[:-4].rsplit("_s", 1)[0] if file.endswith(".png") else file


def _change(run: Path) -> str | None:
    try:
        text = (run / "change.txt").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None
    lines = [ln for ln in text.splitlines() if not re.match(r"^\s*#?\s*BASE\s*=", ln)]
    return "\n".join(lines).strip() or None


def _base(run: Path, summary: dict | None) -> str | None:
    if isinstance(summary, dict) and isinstance(summary.get("base"), str) and summary["base"]:
        return summary["base"]
    try:
        for line in (run / "change.txt").read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*#?\s*BASE\s*=\s*(\S+)\s*$", line)
            if m:
                return m.group(1)
    except (OSError, UnicodeError):
        pass
    from src.dashboard import bench_runs  # Bench Lab: the --base-config run is the parent
    meta = bench_runs.run_meta(run)
    if meta is not None:
        return bench_runs.base_run(meta)
    for name in ("config_used.json", "config.json"):
        data = _load_json(run / name)
        if isinstance(data, dict):
            for key in ("BASE", "base", "_base"):
                if isinstance(data.get(key), str) and data[key]:
                    return data[key]
    return None


def _config(run: Path) -> dict | None:
    for name in ("config.json", "config_used.json", "baseline_config.json"):
        data = _load_json(run / name)
        if isinstance(data, dict):
            return data
    return None


def _shots(run: Path, summary: dict | None, images: list[str], config: dict | None) -> str | None:
    if isinstance(summary, dict) and isinstance(summary.get("shots"), str):
        return summary["shots"]
    if not images:
        return None
    rendered = sorted({_shot_of(f) for f in images})
    every = set(config["shots"]) if isinstance(config, dict) and isinstance(config.get("shots"), dict) else set(DEV_SHOTS)
    if set(rendered) >= every:
        return "all"
    return ",".join(rendered)


def _score_pair(summary: dict | None, run: Path, split: str) -> dict | None:
    if isinstance(summary, dict) and isinstance(summary.get(split), dict):
        pair = summary[split].get("composite_score")
        if isinstance(pair, (list, tuple)) and len(pair) == 2:
            b, v = pair
            bv = b if _number(b) else None
            vv = v if _number(v) else None
            delta = round(vv - bv, 4) if (bv is not None and vv is not None) else None
            return {"base": bv, "value": vv, "delta": delta}
    score = _load_json(run / _SCORE_FILES[split])
    if not (isinstance(score, dict) and _number(score.get("composite_score"))):
        from src.dashboard import bench_runs  # Bench Lab: score_<split>_<t1|t2|all>.json
        score = bench_runs.split_score(run, split) if bench_runs.is_benchmark(run) else None
    if isinstance(score, dict) and _number(score.get("composite_score")):
        return {"base": None, "value": score["composite_score"], "delta": None}
    return None


def _t1_map(run: Path) -> dict:
    data = _load_json(run / "t1_checked.json")
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, bool)}


def _significance(run: Path) -> dict | None:
    """``significance.json`` as ``harness/src/style_lab/significance.py`` wrote it, or None."""
    data = _load_json(run / "significance.json")
    return data if isinstance(data, dict) else None


def _sig_label(run: Path) -> str | None:
    """Compact noise-floor label for the runs list: ``real``, ``noise``, ``mixed`` or None."""
    data = _significance(run)
    sig = data.get("sig") if data else None
    return sig if sig in ("real", "noise", "mixed") else None


def _sig_splits(run: Path) -> dict | None:
    """Per-split noise-floor labels, ``{"dev": "real"|"noise"|None, "eval": ...}``, or None."""
    data = _significance(run)
    if not data:
        return None
    out = {}
    for split in ("dev", "eval"):
        block = data.get(split)
        noise = block.get("noise") if isinstance(block, dict) else None
        label = noise.get("label") if isinstance(noise, dict) else None
        out[split] = label if label in ("real", "noise") else None
    return out


def _slot_dict(value) -> dict | None:
    """A slot record reduced to its known fields, or None."""
    if not isinstance(value, dict):
        return None
    index, cuda = value.get("index"), value.get("cuda")
    return {"index": index if isinstance(index, int) and not isinstance(index, bool) else None,
            "url": value["url"] if isinstance(value.get("url"), str) else None,
            "cuda": str(cuda) if isinstance(cuda, (str, int)) and not isinstance(cuda, bool) else None,
            "render_mode": value["render_mode"] if isinstance(value.get("render_mode"), str) else None}


def _slot_fields(run: Path, summary: dict | None) -> dict:
    """What a run recorded about GPU slots: ``slot`` (``summary.json``, else ``gpu_slot.txt``
    as ``<index> <url> [<cuda>]``), ``base_slot``, ``base_rebased`` (the same-slot re-render
    the run was compared against) and ``slot_warning``. Each is None when not recorded."""
    summary = summary if isinstance(summary, dict) else {}
    slot = _slot_dict(summary.get("slot"))
    if slot is None:
        try:
            parts = (run / "gpu_slot.txt").read_text(encoding="utf-8").split()
        except (OSError, UnicodeError):
            parts = []
        if len(parts) >= 2 and parts[0].isdigit():
            slot = {"index": int(parts[0]), "url": parts[1], "cuda": parts[2] if len(parts) > 2 else None,
                    "render_mode": None}
    rebased, warning = summary.get("base_rebased"), summary.get("slot_warning")
    return {"slot": slot, "base_slot": _slot_dict(summary.get("base_slot")),
            "base_rebased": rebased if isinstance(rebased, str) and rebased else None,
            "slot_warning": warning if isinstance(warning, str) and warning else None}


def _split_score_dict(run: Path, split: str) -> dict | None:
    score = _load_json(run / _SCORE_FILES[split])
    if isinstance(score, dict) and _number(score.get("composite_score")):
        return score
    from src.dashboard import bench_runs
    return bench_runs.split_score(run, split) if bench_runs.is_benchmark(run) else None


def _n_scored(run: Path | None, split: str) -> int | None:
    """How many images a run's score file of ``split`` covers, or None when unknown."""
    score = _split_score_dict(run, split) if run is not None else None
    if not isinstance(score, dict):
        return None
    if isinstance(score.get("per_image"), list):
        return len(score["per_image"])
    n = score.get("n_cand")
    return n if isinstance(n, int) and not isinstance(n, bool) else None


def _is_run(path: Path) -> bool:
    if not path.is_dir() or path.name == LAB_DIR or not _RUN_NAME.fullmatch(path.name):
        return False
    if path.name in _RESERVED or path.is_symlink():  # run_dir() refuses these: never list them
        return False
    return (path / "config.json").is_file() or any(path.glob("score*.json"))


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


# --------------------------------------------------------------------- lineage + leaderboard

def _seeds(config: dict | None) -> list[int] | None:
    if not isinstance(config, dict) or not isinstance(config.get("workflow_defaults"), dict):
        return None
    seeds = config["workflow_defaults"].get("seeds")
    if not isinstance(seeds, list) or not all(isinstance(x, int) and not isinstance(x, bool) for x in seeds):
        return None
    return list(seeds)


def _cited_run(cell: str | None) -> str | None:
    """Run folder a journal Run cell names (a bare name or a path ending in it)."""
    if not isinstance(cell, str):
        return None
    name = cell.strip().rstrip("/").rsplit("/", 1)[-1]
    return name if _RUN_NAME.fullmatch(name or "-") and name not in _RESERVED else None


def journal_index(journals: list[dict] | None = None) -> dict:
    """Journal rows keyed by the run they cite, plus each journal's ID -> run map.

    Returns ``{"by_run": {run: {journal, id, verdict, verdict_text, base}},
    "id_runs": {journal: {row id: run}}}``. Sessions are newest first, so the first
    row that cites a run (the newest) wins. A journal that fails to load is skipped.
    """
    from src.dashboard import research_journals  # local: keeps the runs CLI light

    if journals is None:
        journals = []
        try:
            listed = research_journals.list_journals()["journals"]
        except (JobError, OSError, KeyError):
            listed = []
        for summary in listed:
            try:
                journals.append(research_journals.get_journal(summary["id"]))
            except (JobError, OSError, KeyError):
                continue
    by_run: dict = {}
    id_runs: dict = {}
    for journal in journals:
        jid = journal.get("id") or ""
        ids = id_runs.setdefault(jid, {})
        for session in journal.get("sessions") or []:
            for row in session.get("rows") or []:
                run = _cited_run(row.get("run"))
                if not run:
                    continue
                ids.setdefault(row.get("id") or "", run)
                by_run.setdefault(run, {"journal": jid, "id": row.get("id"), "verdict": row.get("verdict"),
                                        "verdict_text": row.get("verdict_text"), "base": row.get("base")})
    return {"by_run": by_run, "id_runs": id_runs}


def _split_node(pair: dict | None) -> dict | None:
    if not isinstance(pair, dict) or not isinstance(pair.get("value"), (int, float)):
        return None
    has_delta = isinstance(pair.get("delta"), (int, float))
    return {"value": pair["value"], "delta": pair["delta"] if has_delta else None,
            "delta_from": "summary" if has_delta else None}


def lineage(journals: list[dict] | None = None) -> dict:
    """Runs as a forest by base, for the lineage view and the leaderboard.

    A node's parent is its recorded base (summary.json, change.txt ``BASE=`` or the
    config) when that run exists. Otherwise, when a journal row cites the run, its Base
    cell is resolved through the same journal's row IDs to the run that row cites. No
    parent (or a cycle) makes the node a root. DEV/EVAL deltas come from summary.json,
    or are computed against the parent's score when the summary has none.
    """
    listed = list_runs()
    index = journal_index(journals)
    runs = listed["runs"]
    names = {r["name"] for r in runs}
    nodes: dict[str, dict] = {}
    for r in runs:
        seeds = _seeds(_config(run_dir(r["name"])))
        cite = index["by_run"].get(r["name"]) or {}
        ids = index["id_runs"].get(cite.get("journal", ""), {})
        parent, via = None, None
        if r["base"] in names and r["base"] != r["name"]:
            parent, via = r["base"], "run"
        else:
            for label in (cite.get("base"), r["base"]):
                target = ids.get(label) if label else None
                if target in names and target != r["name"]:
                    parent, via = target, "journal"
                    break
        nodes[r["name"]] = {
            "name": r["name"], "agent": r["agent"], "change": r["change"], "shots": r["shots"],
            "base": r["base"], "base_label": r["base"] or cite.get("base"),
            "parent": parent, "parent_via": via, "mtime": r["mtime"],
            "dev": _split_node(r["dev"]), "eval": _split_node(r["eval"]),
            "seeds": seeds, "standard_seeds": None if seeds is None else tuple(seeds) == STANDARD_SEEDS,
            "verdict": cite.get("verdict"), "verdict_text": cite.get("verdict_text"),
            "journal": cite.get("journal"), "row_id": cite.get("id"),
            "sig": r["sig"], "sig_splits": r["sig_splits"], "slot": r["slot"],
            "slot_warning": r["slot_warning"], "base_rebased": r["base_rebased"],
        }
    # Break cycles: walk up from each node; a revisit drops the edge that closes the loop.
    for name in sorted(nodes):
        seen = {name}
        cur = nodes[name]
        while cur["parent"] is not None:
            if cur["parent"] in seen:
                cur["parent"], cur["parent_via"] = None, None
                break
            seen.add(cur["parent"])
            cur = nodes[cur["parent"]]
    # Fill missing deltas from the parent's score.
    for node in nodes.values():
        parent = nodes.get(node["parent"]) if node["parent"] else None
        for split in ("dev", "eval"):
            mine = node[split]
            theirs = parent[split] if parent else None
            if mine and mine["delta"] is None and theirs:
                mine["delta"] = round(mine["value"] - theirs["value"], 4)
                mine["delta_from"] = "parent"
    ordered = [nodes[r["name"]] for r in runs]
    edges = [{"from": n["parent"], "to": n["name"], "via": n["parent_via"]} for n in ordered if n["parent"]]
    roots = [n["name"] for n in ordered if not n["parent"]]
    return {"root": listed["root"], "nodes": ordered, "edges": edges, "roots": roots}


# --------------------------------------------------------------------- queue watcher

def comfy_queue(timeout: float = 2.0) -> dict:
    """Compact summary of ComfyUI's own ``/queue`` (read-only). 503 when it does not answer."""
    try:
        with urllib.request.urlopen(f"{comfy_url()}/queue", timeout=timeout) as resp:
            data = json.loads(resp.read(4 * 1024 * 1024).decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError, UnicodeError) as exc:
        raise JobError(f"ComfyUI is not answering at {comfy_url()}/queue ({type(exc).__name__})", 503) from exc
    if not isinstance(data, dict):
        raise JobError("ComfyUI /queue reply is not an object", 502)

    def items(key: str, state: str) -> list[dict]:
        out = []
        entries = data.get(key)
        for entry in entries if isinstance(entries, list) else []:
            if not isinstance(entry, list) or len(entry) < 2:
                continue
            number, prompt_id = entry[0], entry[1]
            graph = entry[2] if len(entry) > 2 and isinstance(entry[2], dict) else {}
            ok = isinstance(number, (int, float)) and not isinstance(number, bool)
            out.append({"state": state, "number": number if ok else None,
                        "prompt_id": str(prompt_id)[:64], "nodes": len(graph)})
        return out

    running = items("queue_running", "running")
    pending = sorted(items("queue_pending", "pending"), key=lambda i: (i["number"] is None, i["number"] or 0))
    return {"running": len(running), "pending": len(pending), "items": (running + pending)[:25]}


def _lock_state(path: Path) -> str:
    """``held`` when someone holds an exclusive flock on ``path``, else ``free``."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0))
    except FileNotFoundError:
        return "free"
    except OSError as exc:
        raise JobError(f"cannot read the GPU lock: {exc.strerror}", 500) from exc
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "held"
        fcntl.flock(fd, fcntl.LOCK_UN)
        return "free"
    finally:
        os.close(fd)


def gpu_lock_state() -> dict:
    """Lock state of every GPU slot: ``{"lock", "slots": [{"index", "url", "cuda", "lock"}]}``.

    ``lock`` is the first slot's state (``gpu.lock``; what older clients read); each entry of
    ``slots`` is ``held`` or ``free`` for that slot's own lock file."""
    try:
        pool = pool_slots()
    except ValueError as exc:
        raise JobError(f"bad GPU pool: {exc}", 500) from exc
    slots = [dict(_slot_view(slot), lock=_lock_state(slot["lock"])) for slot in pool]
    return {"lock": _lock_state(gpu_lock_path()), "slots": slots}


# --------------------------------------------------------------------- launcher

_LAB_PATHS = None


def lab_paths():
    """The style lab's ``lab_paths`` module (stdlib only), loaded from the harness by path:
    the GPU slot pool, its lock files and ``acquire_slot`` are defined there once."""
    global _LAB_PATHS
    if _LAB_PATHS is None:
        import importlib.util

        path = repo_root() / "harness" / "src" / "style_lab" / "lab_paths.py"
        spec = importlib.util.spec_from_file_location("_style_lab_paths", path)
        if spec is None or spec.loader is None:
            raise JobError("the style lab's lab_paths.py is missing", 500)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _LAB_PATHS = module
    return _LAB_PATHS


def pool_slots() -> list[dict]:
    """The GPU slot pool (``lab_paths.gpu_slots``): one ComfyUI and lock file per slot."""
    return lab_paths().gpu_slots()


def comfy_up(timeout: float = 3.0, url: str | None = None) -> bool:
    try:
        with urllib.request.urlopen(f"{url or comfy_url()}/system_stats", timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, OSError, ValueError):
        return False


def comfy_interrupt(slot: dict, timeout: float = 3.0) -> None:
    """``POST <slot url>/interrupt``: stop the prompt that ComfyUI is running now."""
    req = urllib.request.Request(f"{slot['url']}/interrupt", data=b"{}",
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        resp.read()


def default_command(job: dict) -> list[str]:
    if job["request"].get("kind") == "benchmark":  # Bench Lab: pipeline.benchmark run/score/sheet
        from src.dashboard import bench_launch
        return bench_launch.command(job)
    cmd = [style_python(), str(repo_root() / "harness" / "src" / "style_lab" / "exp.py"),
           job["request"]["name"], job["request"]["shots"], job["request"]["edit"]]
    # Optional exp.py flags the launch form can tick (both default to off).
    if job["request"].get("rebase"):
        cmd.append("--rebase")
    if job["request"].get("extra"):
        cmd.append("--extra")
    return cmd


_PHASE = re.compile(r"^\[style_lab\] phase=(\w+)")
_TERMINAL = {"done", "failed", "cancelled"}
# Every status change of a launcher job goes through this table (``RunLauncher._apply``).
# A same-status write (``running`` again on a later phase line) is not a transition.
LAUNCHER_FSM = Machine(
    "research_run",
    states=("queued", "waiting_gpu", "running", "scoring", "done", "failed", "cancelled"),
    initial="queued",
    terminal=_TERMINAL,
    transitions={
        "queued": {"waiting_gpu", "cancelled", "failed"},
        "waiting_gpu": {"running", "cancelled", "failed"},
        "running": {"scoring", "done", "failed", "cancelled"},
        "scoring": {"running", "done", "failed", "cancelled"},
        "done": set(),
        "failed": set(),
        "cancelled": set(),
    },
)
_logger = logging.getLogger(__name__)


def _slot_view(slot: dict) -> dict:
    return {"index": slot.get("index"), "url": slot.get("url"), "cuda": slot.get("cuda")}


class RunLauncher:
    """Up to one job per GPU slot at a time; a job holds its slot's lock from start to end.

    ``slots`` returns the pool (default: ``pool_slots``); one worker thread per slot takes
    jobs off one queue, and each job takes the first free slot through
    ``lab_paths.acquire_slot``. ``lock_path`` alone (the older signature) means a single slot
    with that lock. ``slot_up`` tells whether a slot's ComfyUI answers; slots that do not are
    skipped (default: checked for the pool, not for an explicit ``slots``/``lock_path``).
    ``interrupt`` stops the prompt a cancelled job left running on its slot's ComfyUI (default
    for the pool: ``POST <url>/interrupt``; none for an explicit ``slots``/``lock_path``).

    Status changes are checked against ``LAUNCHER_FSM`` and appended to ``transition_log``
    (a path or a ``TransitionLog``; default ``transition_log_path()``, read when the first
    job is queued). An illegal change (e.g. a worker reaching ``waiting_gpu`` after a
    queued job was cancelled) is refused: the job keeps its state and fields, the refusal
    goes in the log and the job's log tail, and the worker thread carries on. A log write
    that fails never blocks or fails the job; it is reported in the job's log tail."""

    def __init__(self, *, command: Callable[[dict], list[str]] = default_command,
                 health: Callable[[], bool] = comfy_up, lock_path: Callable[[], Path] | None = None,
                 slots: Callable[[], list[dict]] | None = None,
                 slot_up: Callable[[dict], bool] | None = None,
                 interrupt: Callable[[dict], None] | None = None,
                 tail: int = 60, lock_poll: float = 0.5,
                 transition_log: str | os.PathLike | TransitionLog | None = None) -> None:
        self._command = command
        self._fsm = LAUNCHER_FSM
        self._transition_log = transition_log
        self._health = health
        if slots is None and lock_path is not None:
            def slots() -> list[dict]:
                return [{"index": 0, "url": comfy_url(), "cuda": None, "lock": lock_path()}]
        elif slots is None:
            slots = pool_slots
            if slot_up is None:
                def slot_up(slot: dict) -> bool:
                    return comfy_up(url=slot["url"])
            if interrupt is None:
                interrupt = comfy_interrupt
            if health is comfy_up:  # a job can run when any slot's ComfyUI answers
                def health() -> bool:
                    return any(comfy_up(url=slot["url"]) for slot in pool_slots())
        self._slots = slots
        self._slot_up = slot_up
        self._interrupt = interrupt
        self._workers: list[threading.Thread] = []
        self._tail = tail
        self._lock_poll = lock_poll
        self._jobs: dict[str, dict] = {}
        self._order: list[str] = []
        self._procs: dict[str, subprocess.Popen] = {}
        self._cancel: set[str] = set()
        self._queue: queue.Queue[str] = queue.Queue()
        self._mutex = threading.Lock()

    # -- public API
    def submit(self, payload: dict) -> dict:
        request = self._validate(payload or {})
        if not self._health():
            raise JobError(f"ComfyUI is not answering at {comfy_url()}/system_stats", 503)
        with self._mutex:
            for jid in self._order:
                job = self._jobs[jid]
                if job["name"] == request["run"] and job["status"] not in _TERMINAL:
                    raise JobError(f"a job for {request['run']} is already queued", 409)
            return self._enqueue(request)

    def submit_sweep(self, payload: dict) -> dict:
        """Queue one edit template over a list of values: jobs ``<name>_<i>`` (1-based).

        Every job is validated before any is queued; nothing is queued on a refusal.
        """
        payload = payload or {}
        template = payload.get("template")
        if not isinstance(template, str) or "{v}" not in template:
            raise JobError("template must be a python edit containing {v}", 400)
        values = payload.get("values")
        if not isinstance(values, list) or not values:
            raise JobError("values must be a non-empty list", 400)
        if len(values) > SWEEP_MAX:
            raise JobError(f"a sweep is capped at {SWEEP_MAX} values", 400)
        texts = []
        for v in values:
            if isinstance(v, bool) or not isinstance(v, (str, int, float)):
                raise JobError("each value must be a string or a number", 400)
            text = str(v).strip()
            if not text or len(text) > 200 or "\n" in text or "\r" in text:
                raise JobError(f"bad sweep value {str(v)[:40]!r}", 400)
            texts.append(text)
        if len(set(texts)) != len(texts):
            raise JobError("sweep values must be distinct", 400)
        name = payload.get("name")
        if not isinstance(name, str) or not _EXP_NAME.fullmatch(name):
            raise JobError("name must be letters, digits, _ . - (up to 80)", 400)
        requests = []
        for i, text in enumerate(texts, start=1):
            one = {k: payload.get(k) for k in ("agent", "base", "shots", "rebase", "extra")}
            one["name"] = f"{name}_{i}"
            one["edit"] = template.replace("{v}", text)
            requests.append(self._validate(one))
        if not self._health():
            raise JobError(f"ComfyUI is not answering at {comfy_url()}/system_stats", 503)
        with self._mutex:
            active = {self._jobs[j]["name"] for j in self._order if self._jobs[j]["status"] not in _TERMINAL}
            clash = [r["run"] for r in requests if r["run"] in active]
            if clash:
                raise JobError(f"a job for {clash[0]} is already queued", 409)
            return {"jobs": [self._enqueue(request) for request in requests]}

    def list(self) -> dict:
        with self._mutex:
            return {"jobs": [self._view(self._jobs[j]) for j in reversed(self._order)]}

    def get(self, job_id: str) -> dict:
        with self._mutex:
            job = self._jobs.get(job_id)
            if job is None:
                raise JobError("no such job", 404)
            return self._view(job)

    def cancel(self, job_id: str) -> dict:
        with self._mutex:
            job = self._jobs.get(job_id)
            if job is None:
                raise JobError("no such job", 404)
            if job["status"] in _TERMINAL:
                return self._view(job)
            self._cancel.add(job_id)
            if job["status"] == "queued":
                self._apply(job, {"status": "cancelled", "ended": time.time()})
            proc = self._procs.get(job_id)
        if proc is not None:
            _terminate(proc)
        return self.get(job_id)

    def wait(self, job_id: str, timeout: float = 30.0) -> dict:
        deadline = time.time() + timeout
        while time.time() < deadline:
            view = self.get(job_id)
            if view["status"] in _TERMINAL:
                return view
            time.sleep(0.02)
        return self.get(job_id)

    # -- internals
    def _enqueue(self, request: dict) -> dict:
        """Add one validated job (the caller holds the mutex)."""
        jid = uuid.uuid4().hex
        job = {"id": jid, "status": "queued", "name": request["run"], "request": request,
               "log_tail": collections.deque(maxlen=self._tail), "created": time.time(),
               "started": None, "ended": None, "result": None, "error": None, "returncode": None,
               "slot": None}
        self._jobs[jid] = job
        self._order.append(jid)
        self._record(job, None, "queued", {"run": request["run"]})
        self._ensure_worker()
        self._queue.put(jid)
        return self._view(job)

    def _validate(self, payload: dict) -> dict:
        if payload.get("kind") == "benchmark":
            from src.dashboard import bench_launch
            return bench_launch.validate(payload)
        name = payload.get("name")
        if not isinstance(name, str) or not _EXP_NAME.fullmatch(name):
            raise JobError("name must be letters, digits, _ . - (up to 80)", 400)
        agent = payload.get("agent") or "claude"
        if not isinstance(agent, str) or not _AGENT.fullmatch(agent):
            raise JobError("agent must be lowercase letters, digits or _", 400)
        base = payload.get("base") or DEFAULT_BASE
        base_dir = run_dir(base if isinstance(base, str) else "")
        cfg = None
        for cfg_name in ("baseline_config.json", "config.json"):
            if (base_dir / cfg_name).is_file():
                cfg = _load_json(base_dir / cfg_name)
                break
        if not isinstance(cfg, dict):
            raise JobError(f"base run {base} has no readable config", 400)
        shots = payload.get("shots") or "all"
        if not isinstance(shots, str):
            raise JobError("shots must be 'all' or a comma list", 400)
        shots = shots.replace(" ", "")
        if shots != "all":
            names = [s for s in shots.split(",") if s]
            if not names or any(not _SHOT.fullmatch(s) for s in names):
                raise JobError("shots must be 'all' or a comma list of shot names", 400)
            known = cfg.get("shots") if isinstance(cfg.get("shots"), dict) else {}
            unknown = [s for s in names if s not in known]
            if unknown:
                raise JobError("unknown shots for this base: " + ", ".join(unknown), 400)
            shots = ",".join(names)
        edit = payload.get("edit")
        if not isinstance(edit, str) or not edit.strip() or len(edit) > 8000:
            raise JobError("edit must be a non-empty python statement (up to 8000 chars)", 400)
        flags = {}
        for flag in ("rebase", "extra"):  # optional: exp.py --rebase / --extra
            value = payload.get(flag)
            if value is not None and not isinstance(value, bool):
                raise JobError(f"{flag} must be true or false", 400)
            flags[flag] = bool(value)
        run = f"_agent_{agent}_{name}"
        out = run_dir(run, must_exist=False)
        if out.exists():
            raise JobError(f"run {run} already exists", 409)
        return {"name": name, "agent": agent, "base": base, "shots": shots, "edit": edit, "run": run, **flags}

    def _ensure_worker(self) -> None:
        """One worker per slot in the pool (the caller holds the mutex)."""
        try:
            want = max(1, len(self._slots()))
        except Exception:  # noqa: BLE001 — an unreadable pool still gets one worker; the job reports it
            want = 1
        self._workers = [w for w in self._workers if w.is_alive()]
        while len(self._workers) < want:
            worker = threading.Thread(target=self._loop, name=f"research-runs-{len(self._workers)}", daemon=True)
            worker.start()
            self._workers.append(worker)

    def _view(self, job: dict) -> dict:
        out = {k: v for k, v in job.items() if k != "log_tail"}
        out["request"] = dict(job["request"])
        out["log_tail"] = list(job["log_tail"])
        return out

    def _set(self, jid: str, **fields) -> bool:
        with self._mutex:
            return self._apply(self._jobs[jid], fields)

    # -- state machine (the caller holds the mutex)
    def transitions(self) -> TransitionLog:
        if not isinstance(self._transition_log, TransitionLog):
            self._transition_log = TransitionLog(self._transition_log or transition_log_path())
        return self._transition_log

    def _apply(self, job: dict, fields: dict) -> bool:
        """The one place a job's status changes. False (and nothing applied) when refused."""
        new = fields.get("status")
        current = job["status"]
        if new is not None and new != current:
            meta = {k: fields[k] for k in ("error", "returncode") if fields.get(k) is not None}
            try:
                self._fsm.check(current, new)
            except IllegalTransition as exc:
                self._record(job, current, new, {"reason": str(exc), **meta}, kind="refused")
                job["log_tail"].append(f"[launcher] refused {current} -> {new}")
                _logger.warning("research run %s: refused %s -> %s", job["id"], current, new)
                return False
            self._record(job, current, new, meta)
        job.update(fields)
        return True

    def _record(self, job: dict, current: str | None, new: str, meta: dict, kind: str = "transition") -> None:
        try:
            if kind == "transition":
                record = self._fsm.advance(current, new, entity=job["id"], **meta)
            else:
                record = TransitionRecord(self._fsm.name, job["id"], current, new, time.time(), dict(meta))
            self.transitions().append(record, kind=kind)
        except (OSError, ValueError) as exc:  # the audit log never blocks or fails a job
            job["log_tail"].append(f"[launcher] transition log not written: {exc}")
            _logger.warning("research run %s: transition log not written: %s", job["id"], exc)

    def _log(self, jid: str, line: str) -> None:
        with self._mutex:
            self._jobs[jid]["log_tail"].append(line)

    def _cancelled(self, jid: str) -> bool:
        with self._mutex:
            return jid in self._cancel

    def _loop(self) -> None:
        while True:
            jid = self._queue.get()
            try:
                self._run(jid)
            except Exception as exc:  # noqa: BLE001 — a failed job must not kill the worker
                self._set(jid, status="failed", error=f"launcher error: {exc}", ended=time.time())
            finally:
                self._queue.task_done()

    def _run(self, jid: str) -> None:
        if self._cancelled(jid):
            self._set(jid, status="cancelled", ended=self._jobs[jid]["ended"] or time.time())
            return
        if not self._set(jid, status="waiting_gpu", started=time.time()):
            return  # cancelled while queued, after the check above: it stays cancelled
        pool = list(self._slots())
        slots = pool
        if self._slot_up is not None:
            slots = [slot for slot in pool if self._slot_up(slot)]
            if not slots:
                self._set(jid, status="failed", ended=time.time(), error="no ComfyUI in the GPU pool is answering")
                return
        lock, slot = lab_paths().acquire_slot(poll=self._lock_poll, announce=lambda message: None,
                                              cancelled=lambda: self._cancelled(jid), slots=slots)
        if lock is None:
            self._set(jid, status="cancelled", ended=time.time())
            return
        try:
            self._set(jid, slot=_slot_view(slot))
            self._run_locked(jid, slot, pool, lock.fileno())
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
            lock.close()

    def _run_locked(self, jid: str, slot: dict, pool: list[dict], lock_fd: int | None = None) -> None:
        with self._mutex:
            job = self._jobs[jid]
            request = dict(job["request"])
        cmd = self._command({"id": jid, "request": request, "slot": _slot_view(slot)})
        # The child gets the launcher's pool and the index of the slot it holds, so exp.py
        # renders and scores on that slot (ComfyUI URL + CUDA device) and records it.
        env = lab_paths().slot_env(slot)
        env.update({"BASE": request["base"], "AGENT": request["agent"], "ROGUE_PLAY_GPU_LOCK_HELD": "1",
                    "ROGUE_PLAY_GPU_SLOT": str(pool.index(slot)),
                    "ROGUE_PLAY_GPU_POOL": ",".join(
                        f"{x['url']}={x['cuda']}" if x.get("cuda") is not None else str(x["url"]) for x in pool),
                    "ROGUE_PLAY_RESEARCH_RUNS": str(runs_root()), "ROGUE_PLAY_REF_FRAMES": str(ref_root()),
                    "ROGUE_PLAY_STYLE_PYTHON": style_python(), "PYTHONUNBUFFERED": "1"})
        if lock_fd is not None:
            # exp.py unlocks this descriptor once its renders are done (the open file
            # description is shared, so that ends our hold too): scoring is mostly CPU and
            # must not block the slot. The scorers then take the slot themselves.
            env["ROGUE_PLAY_GPU_LOCK_FD"] = str(lock_fd)
        released = False
        self._set(jid, status="running")
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                env=env, cwd=str(repo_root()), text=True, errors="replace",
                                start_new_session=True,
                                # The experiment inherits the lock's descriptor: it runs in its own
                                # session, so if this server dies it keeps rendering, and the flock
                                # must stay held until it exits, not until we do.
                                pass_fds=() if lock_fd is None else (lock_fd,))
        with self._mutex:
            self._procs[jid] = proc
            cancel_now = jid in self._cancel
        if cancel_now:
            _terminate(proc)
        assert proc.stdout is not None
        for raw in proc.stdout:
            line = raw.rstrip("\n")
            self._log(jid, line)
            m = _PHASE.match(line)
            if m and m.group(1) in {"render", "running"}:
                self._set(jid, status="running")
            elif m and m.group(1) == "score":
                self._set(jid, status="scoring")
            if line == "[style_lab] slot released":
                released = True
        rc = proc.wait()
        with self._mutex:
            self._procs.pop(jid, None)
        if self._cancelled(jid):
            # The experiment is gone but its prompt may still be sampling. Stop it while the
            # slot's lock is still ours, so the next job does not queue behind it.
            # Not after the experiment gave the slot back: a prompt sampling there now
            # belongs to someone else.
            if self._interrupt is not None and not released:
                try:
                    self._interrupt(slot)
                except Exception as exc:  # noqa: BLE001 — a failed interrupt never fails the cancel
                    self._log(jid, f"[launcher] could not interrupt ComfyUI at {slot.get('url')}: {exc}")
            self._set(jid, status="cancelled", ended=time.time(), returncode=rc)
            return
        if rc != 0:
            self._set(jid, status="failed", ended=time.time(), returncode=rc, error=f"exit code {rc}")
            return
        result = None
        try:
            run = run_dir(request["run"])
            if request.get("kind") == "benchmark":
                from src.dashboard import bench_runs
                self._set(jid, status="done", ended=time.time(), returncode=rc, result=bench_runs.job_result(run))
                return
            summary = _load_json(run / "summary.json")
            summary = summary if isinstance(summary, dict) else None
            result = {"dev": _score_pair(summary, run, "dev"), "eval": _score_pair(summary, run, "eval")}
        except JobError:
            pass
        self._set(jid, status="done", ended=time.time(), returncode=rc, result=result)


def _terminate(proc: subprocess.Popen) -> None:
    """Stop the experiment and its children (the runner and scorer). ComfyUI's queue is untouched."""
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        try:
            proc.terminate()
        except ProcessLookupError:
            return

    def _reap() -> None:
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                proc.kill()

    threading.Thread(target=_reap, name="research-runs-reap", daemon=True).start()


_LAUNCHER: RunLauncher | None = None
_LAUNCHER_LOCK = threading.Lock()


def launcher() -> RunLauncher:
    global _LAUNCHER
    with _LAUNCHER_LOCK:
        if _LAUNCHER is None:
            _LAUNCHER = RunLauncher()
        return _LAUNCHER


def set_launcher(value: RunLauncher | None) -> None:
    """Swap the process-wide launcher (tests use a fake command)."""
    global _LAUNCHER
    with _LAUNCHER_LOCK:
        _LAUNCHER = value


# --------------------------------------------------------------------- CLI

def add_cli_parser(sub) -> None:
    p = sub.add_parser("research-runs", help="List or show style-lab research runs")
    p.add_argument("action", nargs="?", choices=("list", "show"), default="list")
    p.add_argument("run", nargs="?", help="run folder name for 'show'")
    p.add_argument("--prefix", default="", help="only runs whose name starts with this")


def run_cli(args) -> int:
    try:
        if args.action == "show":
            if not args.run:
                print("research-runs show needs a run name", file=sys.stderr)
                return 2
            print(json.dumps(get_run(args.run), ensure_ascii=False, indent=2))
            return 0
        print(json.dumps(list_runs(args.prefix), ensure_ascii=False, indent=2))
        return 0
    except JobError as exc:
        print(str(exc), file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.dashboard.research_runs")
    sub = parser.add_subparsers(dest="command", required=True)
    add_cli_parser(sub)
    return run_cli(parser.parse_args(["research-runs", *(argv if argv is not None else sys.argv[1:])]))


if __name__ == "__main__":
    sys.exit(main())
