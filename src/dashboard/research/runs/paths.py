"""Run folder locations, config readers and score helpers for the research runs.

Part of :mod:`src.dashboard.research.runs` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from common.paths import repo_root

from src.shared.errors import JobError
from src.shared.paths import data_root

DEV_SHOTS = ("dev1_cap", "dev2_bucket", "dev3_gym", "dev4_behind", "dev5_cheer_stand",
             "dev6_cheer_shock", "dev7_bikini_up", "dev8_closeup")
METRICS = ("composite_score", "dino_style_cos", "siglip_cos", "dino_cos", "cel_low_zdist")
LAB_DIR = "_claude_lab"
DEFAULT_BASE = "_agent_rogueplay_pC1_v2refs"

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
    from src.dashboard.bench import runs as bench_runs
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
        from src.dashboard.bench import runs as bench_runs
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
    from src.dashboard.bench import runs as bench_runs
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


# Sibling imports come last so the modules can import each other in any order.
from .runs import _number
