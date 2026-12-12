"""Bench Lab launcher: a ``benchmark`` job kind for ``research_runs.RunLauncher``.

A benchmark job runs ``python -m pipeline.benchmark run`` -> ``score --run-dir`` ->
``sheet`` through ``control/src/dashboard/bench/job.py``, on the same queue, GPU pool,
slot lock and cancel as the ``exp.py`` jobs. The job gives the slot back after the renders
(``[style_lab] slot released``) and scores on the CPU by default.

The config is a saved one (``generation/benchmark/configs/<name>.json``, override the
folder with ``ROGUE_PLAY_BENCH_CONFIGS``) or an existing run's ``config.json``. A launch
may change ``workflow_defaults`` sampling fields only, never a prompt: any new prompt
needs Cross's approval first, so prompts are not editable here.

A launch that could reach a remote (paid) slot is refused unless this server was started
with a positive ``ROGUE_PLAY_BUDGET_USD`` (``require_budget``). The request cannot carry a
budget: the server's own environment is where it comes from, and the job inherits it.
"""

from __future__ import annotations

import json
import math
import os
import re
import tempfile
from pathlib import Path

from common import gpu_lock
from common.paths import repo_root

from src.dashboard.bench import runs as bench_runs
from src.dashboard.research import runs as rr
from src.shared.errors import JobError

_CONFIG_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
_SUITE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
_TEXT = re.compile(r"^[A-Za-z0-9_.+-]{1,64}$")
_MODEL = re.compile(r"^(?:[A-Za-z0-9_. ()+-]+/)*[A-Za-z0-9_. ()+-]{1,120}\.safetensors$")
# The scorer reads dev, eval and test only (``pipeline.benchmark score --ref-split``; never heldout).
SPLITS = ("dev", "eval", "test")
TIERS = ("t1", "t2", "all")
MAX_SEEDS = 8
MAX_SEED_VALUE = 10**9 - 1  # matches _SEED_FILE \d{1,9}
BENCH_DIR = "bench_configs"


def configs_dir() -> Path:
    raw = os.environ.get("ROGUE_PLAY_BENCH_CONFIGS", "").strip()
    return (Path(raw).expanduser() if raw else repo_root() / "generation" / "benchmark" / "configs").resolve()


def suites_dir() -> Path:
    return repo_root() / "pipeline" / "data" / "comfyui" / "scene_composer" / "suites"


def _config_file(name: str) -> Path:
    if not isinstance(name, str) or not _CONFIG_NAME.fullmatch(name) or ".." in name or "key" in name.lower():
        raise JobError("bad config name", 400)
    folder = configs_dir()
    path = folder / f"{name}.json"
    if not bench_runs._no_symlinks(path, folder) or not path.is_file():
        raise JobError(f"no saved config {name!r}", 404)
    return path


def _suite_file(name: str) -> Path:
    if not isinstance(name, str) or not _SUITE_NAME.fullmatch(name) or ".." in name or "key" in name.lower():
        raise JobError("unknown suite", 400)
    folder = suites_dir().resolve()
    path = folder / f"{name}.json"
    if not bench_runs._no_symlinks(path, folder) or not path.is_file():
        raise JobError("unknown suite", 400)
    return path


def _run_config_file(run: Path) -> Path | None:
    for fname in ("config.json", "baseline_config.json"):
        cand = run / fname
        if cand.is_file() and bench_runs._no_symlinks(cand, run):
            return cand
    return None


def list_configs() -> dict:
    """Saved configs: name, shot names and sampling defaults (prompts are not returned)."""
    out = []
    folder = configs_dir()
    if folder.is_dir():
        for path in sorted(folder.glob("*.json")):
            if not _CONFIG_NAME.fullmatch(path.stem) or ".." in path.stem or not bench_runs._no_symlinks(path, folder):
                continue
            data = rr._load_json(path)
            if not isinstance(data, dict):
                continue
            wd = data.get("workflow_defaults") if isinstance(data.get("workflow_defaults"), dict) else {}
            shots = data.get("shots") if isinstance(data.get("shots"), dict) else {}
            out.append({"name": path.stem, "shots": sorted(shots),
                        "defaults": {k: wd[k] for k in ("ckpt", "loras", "width", "height", "steps", "cfg",
                                                         "denoise", "ipadapter_weight",
                                                         "sampler", "scheduler", "seeds") if k in wd}})
    sdir = suites_dir().resolve()
    suites = sorted(
        p.stem for p in sdir.glob("*.json")
        if _SUITE_NAME.fullmatch(p.stem) and ".." not in p.stem and bench_runs._no_symlinks(p, sdir)
    ) if sdir.is_dir() else []
    return {"configs": out, "suites": suites, "splits": list(SPLITS), "tiers": list(TIERS)}


def _valid_model_name(value: object) -> bool:
    return isinstance(value, str) and ".." not in value and bool(_MODEL.fullmatch(value))


def _check_override(key: str, value):
    ints = {"steps": (1, 150), "width": (256, 2048), "height": (256, 2048)}
    if key in ints:
        lo, hi = ints[key]
        if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
            raise JobError(f"{key} must be an integer {lo}..{hi}", 400)
        if key in ("width", "height") and value % 8:
            raise JobError(f"{key} must be a multiple of 8", 400)
        return value
    if key == "cfg":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 < value <= 30:
            raise JobError("cfg must be a finite number in (0, 30]", 400)
        return float(value)
    if key == "denoise":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 < value <= 1:
            raise JobError("denoise must be a finite number in (0, 1]", 400)
        return float(value)
    if key == "ipadapter_weight":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 2:
            raise JobError("ipadapter_weight must be a finite number in [0, 2]", 400)
        return float(value)
    if key in ("sampler", "scheduler"):
        if not isinstance(value, str) or not _TEXT.fullmatch(value):
            raise JobError(f"{key} must be a sampler/scheduler name", 400)
        return value
    if key == "ckpt":
        if not _valid_model_name(value):
            raise JobError("ckpt must be a .safetensors file path", 400)
        return value
    if key == "loras":
        if not isinstance(value, list) or len(value) > 6:
            raise JobError("loras must be a list of up to 6 [name, strength] pairs", 400)
        out = []
        for item in value:
            if isinstance(item, dict) and isinstance(item.get("name"), str):
                sm = item.get("strength", item.get("strength_model", 1.0))
                sc = item.get("strength_clip", sm)
                pair = [item["name"], sm] if sc == sm else [item["name"], sm, sc]
                item = pair
            if (not isinstance(item, list) or len(item) not in (2, 3) or not _valid_model_name(item[0])
                    or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or not -3 <= x <= 3 for x in item[1:])):
                raise JobError("each lora must be [name.safetensors, strength(, clip strength)]", 400)
            out.append(list(item))
        return out
    raise JobError(f"override {key!r} is not allowed (sampling fields only; prompts need Cross's approval)", 400)


def validate(payload: dict) -> dict:
    """A launcher request for a benchmark job, or JobError (nothing is written here)."""
    name = payload.get("name")
    if not isinstance(name, str) or not rr._EXP_NAME.fullmatch(name):
        raise JobError("name must be letters, digits, _ . - (up to 80)", 400)
    agent = payload.get("agent") or "claude"
    if not isinstance(agent, str) or not rr._AGENT.fullmatch(agent):
        raise JobError("agent must be lowercase letters, digits or _", 400)
    source = payload.get("config")
    if isinstance(source, str) and source.startswith("run:"):
        src_run = rr.run_dir(source[4:])
        cfg_path = _run_config_file(src_run)
        if cfg_path is None:
            raise JobError(f"source run {source[4:]} has no config.json", 404)
    else:
        cfg_path = _config_file(source if isinstance(source, str) else "")
    cfg = rr._load_json(cfg_path)
    if not isinstance(cfg, dict) or not isinstance(cfg.get("shots"), dict) or not cfg["shots"]:
        raise JobError("config has no shots", 400)
    base = payload.get("base") or ""
    base_cfg = None
    if base:
        base_run = rr.run_dir(base)
        base_cfg = _run_config_file(base_run)
        if base_cfg is None or not isinstance(rr._load_json(base_cfg), dict):
            raise JobError(f"base run {base} has no valid config.json", 400)
    shots = payload.get("shots") or "all"
    if not isinstance(shots, str):
        raise JobError("shots must be 'all' or a comma list", 400)
    shots = shots.replace(" ", "")
    if shots != "all":
        names = [s for s in shots.split(",") if s]
        unknown = [s for s in names if s not in cfg["shots"]]
        if not names or len(set(names)) != len(names) or any(".." in s or not bench_runs._SHOT.fullmatch(s) for s in names) or unknown:
            raise JobError("unknown or duplicate shots for this config: " + ", ".join(unknown or names), 400)
        shots = ",".join(names)
    seeds = payload.get("seeds") or list(rr.STANDARD_SEEDS)
    if (not isinstance(seeds, list) or len(seeds) < 2 or len(seeds) > MAX_SEEDS
            or any(isinstance(s, bool) or not isinstance(s, int) or not 0 <= s <= MAX_SEED_VALUE for s in seeds)
            or len(set(seeds)) != len(seeds)):
        raise JobError(f"seeds must be 2..{MAX_SEEDS} distinct integers in 0..{MAX_SEED_VALUE}", 400)
    split = payload.get("split") or "dev"
    tier = payload.get("tier") or "t1"
    if split not in SPLITS or tier not in TIERS:
        raise JobError("bad split or tier", 400)
    overrides = payload.get("overrides") or {}
    if not isinstance(overrides, dict):
        raise JobError("overrides must be an object", 400)
    overrides = {k: _check_override(k, v) for k, v in overrides.items()}
    suite = payload.get("suite") or ""
    if suite:
        _suite_file(suite)
    device = payload.get("score_device") or "cpu"
    if device not in ("cpu", "cuda", "none"):
        raise JobError("score_device must be cpu, cuda or none", 400)
    run = f"_agent_{agent}_{name}"
    if rr.run_dir(run, must_exist=False).exists():
        raise JobError(f"run {run} already exists", 409)
    return {"kind": "benchmark", "name": name, "agent": agent, "base": base, "run": run,
            "config": source, "config_path": str(cfg_path), "base_config": str(base_cfg) if base_cfg else "",
            "shots": shots, "seeds": seeds, "split": split, "tier": tier, "overrides": overrides,
            "suite": suite, "score_device": device}


def require_budget(slots: list[dict]) -> None:
    """JobError unless a benchmark job may be started on every slot in ``slots``.

    The launcher gives a job the first free slot of its pool, so each remote (paid) one
    counts. The rule is the style lab's (``gpu_slot.require_budget``: a positive
    ``ROGUE_PLAY_BUDGET_USD``, read only when a slot is remote), applied to this server's
    environment. ``pipeline.benchmark`` asks again before its first request; that check is
    the backstop, this one refuses before a job is queued or a slot locked."""
    from src.dashboard.research import gpu_usage

    remote = [slot for slot in slots if slot.get("remote")]
    if not remote:
        return
    helper = gpu_usage._module()
    for slot in remote:
        try:
            helper.require_budget(slot)
        except gpu_lock.RemoteBudgetError as exc:
            raise JobError("a benchmark job may be given a remote (paid) slot of the GPU pool, and the "
                           f"control server has no budget for one. {exc}. Set it where the control "
                           "server is started.", 409) from exc


def merged_config(request: dict) -> Path:
    """Write the config this job runs (source + overrides) under ``<runs>/_claude_lab/bench_configs/``."""
    cfg = json.loads(Path(request["config_path"]).read_text(encoding="utf-8"))
    if request.get("overrides"):
        wd = dict(cfg.get("workflow_defaults") or {})
        wd.update(request["overrides"])
        cfg["workflow_defaults"] = wd
    folder = rr.runs_root() / rr.LAB_DIR / BENCH_DIR
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{request['run']}.json"
    fd, tmp = tempfile.mkstemp(prefix=f".{request['run']}.", suffix=".json", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(cfg, indent=2, allow_nan=False) + "\n")
        os.replace(tmp, out)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return out


def command(job: dict) -> list[str]:
    """The child command for one benchmark job (see ``bench_job.py``)."""
    req = job["request"]
    cmd = [rr.style_python(), str(repo_root() / "control" / "src" / "dashboard" / "bench" / "job.py"),
           "--config", str(merged_config(req)), "--out-dir", str(rr.runs_root() / req["run"]),
           "--split", req["split"], "--tier", req["tier"], "--seeds", ",".join(str(s) for s in req["seeds"]),
           "--score-device", req["score_device"]]
    if req.get("shots") and req["shots"] != "all":
        cmd += ["--shots", req["shots"]]
    if req.get("base_config"):
        cmd += ["--base-config", req["base_config"]]
    if req.get("suite"):
        cmd += ["--suite", str(_suite_file(req["suite"]))]
    return cmd
