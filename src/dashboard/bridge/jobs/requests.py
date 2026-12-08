"""Workbench run constants, storage helpers, metric and checkpoint line parsers, and run request normalization.

Part of :mod:`src.dashboard.bridge.jobs` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import datetime
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

from common.paths import repo_root

from src.shared.errors import JobError

JSON_CTYPE = "application/json; charset=utf-8"

RUN_KINDS = ("train", "finetune", "solver", "comfyui")
GPU_DEFAULT_KINDS = frozenset({"train", "finetune", "comfyui"})
CHECKPOINT_SUFFIXES = (".safetensors", ".pt", ".pth", ".ckpt")

_RUN_ID_RE = re.compile(r"^[a-f0-9]{12,32}$")
_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
_AGENT_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
_KV_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_.-]*)=([^\s]+)")

_ROUTE_RUN = re.compile(
    r"^/workbench/runs/([a-f0-9]{12,32})(?:/(logs|metrics|checkpoints|stop))?$"
)

_METRIC_KEYS = frozenset({
    "loss", "val_loss", "train_loss", "objective", "best_objective",
    "score", "composite", "composite_score", "accuracy", "lr", "grad_norm",
    "epoch", "step", "iter", "iteration", "evals", "metric",
})


def _utc_now() -> str:
    return datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _data_root() -> Path:
    raw = os.environ.get("ROGUE_PLAY_DATA", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return (Path.home() / "RoguePlay-Data").resolve()


def _hot_root() -> Path:
    raw = os.environ.get("ROGUE_PLAY_HOT", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return _data_root() / "hot"


def default_workbench_root() -> Path:
    return _data_root() / "workbench"


def default_gpu_lock_path(slot: int) -> Path:
    return _hot_root() / "style_lab" / f"gpu_slot_{slot}.lock"


def default_bus_path() -> Path:
    raw = os.environ.get("ROGUE_PLAY_AGENT_BUS", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return repo_root() / ".agent" / "cache" / "AGENT_BUS.md"


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n")
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True, separators=(",", ":"), default=str) + "\n")


def _read_jsonl(path: Path, *, since: int = 0, limit: int = 0) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    out: list[dict[str, Any]] = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and int(row.get("seq", 0)) > since:
            out.append(row)
    if limit > 0 and len(out) > limit:
        return out[-limit:]
    return out


def _coerce_number(val: str) -> int | float | str:
    try:
        if "." not in val and "e" not in val.lower():
            return int(val)
        return float(val)
    except ValueError:
        return val


def parse_metric_line(line: str) -> dict[str, Any] | None:
    """Extract a structured metric record from a child stdout/stderr line, or None."""
    text = line.strip()
    if not text:
        return None
    if text.startswith("{") and text.endswith("}"):
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            obj = None
        if isinstance(obj, dict) and "checkpoint" not in obj and any(k in obj for k in _METRIC_KEYS):
            values: dict[str, float | int] = {}
            step = obj.get("step", obj.get("epoch", obj.get("iter")))
            for k, v in obj.items():
                if k in ("step", "epoch", "iter", "iteration", "ts", "event", "type"):
                    continue
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    values[k] = v
            if values:
                rec: dict[str, Any] = {"values": values}
                if isinstance(step, (int, float)) and not isinstance(step, bool):
                    rec["step"] = int(step)
                return rec
    prefix_match = re.match(r"^(?:\[workbench\]\s+metric|METRIC)\s+(.+)$", text)
    if prefix_match:
        pairs = _KV_RE.findall(prefix_match.group(1))
        if pairs:
            values = {}
            step_val: int | None = None
            for k, v in pairs:
                num = _coerce_number(v)
                if k in ("step", "epoch", "iter", "iteration") and isinstance(num, int):
                    step_val = num
                elif isinstance(num, (int, float)):
                    values[k] = num
            if values:
                rec = {"values": values}
                if step_val is not None:
                    rec["step"] = step_val
                return rec
    return None


def parse_checkpoint_line(line: str) -> dict[str, Any] | None:
    """Extract a checkpoint event from a child stdout/stderr line, or None."""
    text = line.strip()
    if not text:
        return None
    if text.startswith("{") and text.endswith("}"):
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            obj = None
        if isinstance(obj, dict) and isinstance(obj.get("checkpoint"), str) and obj["checkpoint"].strip():
            rec: dict[str, Any] = {"path": obj["checkpoint"].strip()}
            if isinstance(obj.get("step"), int):
                rec["step"] = obj["step"]
            if isinstance(obj.get("metric"), (int, float)) and not isinstance(obj.get("metric"), bool):
                rec["metric"] = float(obj["metric"])
            return rec
    prefix_match = re.match(r"^(?:\[workbench\]\s+checkpoint|CHECKPOINT)\s+(.+)$", text)
    if prefix_match:
        pairs = dict(_KV_RE.findall(prefix_match.group(1)))
        ckpt_path = pairs.get("path") or pairs.get("checkpoint")
        if ckpt_path:
            rec = {"path": ckpt_path}
            if "step" in pairs and isinstance(_coerce_number(pairs["step"]), int):
                rec["step"] = int(pairs["step"])
            if "metric" in pairs and isinstance(_coerce_number(pairs["metric"]), (int, float)):
                rec["metric"] = float(_coerce_number(pairs["metric"]))
            return rec
    return None


def normalize_run_request(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize a direct launch request or an L3 ``rp-workbench-run@1`` export."""
    if not isinstance(payload, dict):
        raise JobError("request body must be a JSON object", 400)

    # Support L3 rp-workbench-run@1 exported configs directly.
    spec = payload.get("spec") if isinstance(payload.get("spec"), dict) else None
    if payload.get("schema") == "rp-workbench-run@1":
        spec = payload

    kind = payload.get("kind")
    if not kind and spec is not None:
        mode = spec.get("mode", "")
        if mode == "ml_model":
            kind = "train"
        elif mode == "solver":
            kind = "solver"

    if not isinstance(kind, str) or kind not in RUN_KINDS:
        raise JobError(f"kind must be one of {', '.join(RUN_KINDS)}", 400)

    raw_name = (
        payload.get("name")
        or (spec.get("name") if spec else None)
        or (spec.get("run_name") if spec else None)
        or f"{kind}-run"
    )
    if not isinstance(raw_name, str) or not _NAME_RE.fullmatch(raw_name):
        raise JobError("name must match ^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$", 400)

    agent = payload.get("agent") or os.environ.get("ROGUE_PLAY_AGENT") or "gemini"
    if not isinstance(agent, str) or not _AGENT_RE.fullmatch(agent):
        raise JobError("agent must be lowercase letters, digits, _ or - (up to 32)", 400)

    dry_run = bool(payload.get("dry_run", False))
    gpu_raw = payload.get("gpu")
    if gpu_raw is None:
        # A dry run does no GPU work, so it does not claim a slot unless asked (gpu=true).
        gpu = kind in GPU_DEFAULT_KINDS and not dry_run
    elif isinstance(gpu_raw, bool):
        gpu = gpu_raw
    else:
        raise JobError("gpu must be a boolean", 400)

    gpu_slot = payload.get("gpu_slot", 0 if gpu else None)
    if gpu:
        if isinstance(gpu_slot, bool) or not isinstance(gpu_slot, int) or not 0 <= gpu_slot <= 7:
            raise JobError("gpu_slot must be an integer 0..7 when gpu=true", 400)
    else:
        gpu_slot = None

    overrides = payload.get("overrides") or []
    if not isinstance(overrides, list) or any(not isinstance(x, str) for x in overrides):
        raise JobError("overrides must be a list of strings", 400)

    approved = bool(payload.get("approved_by_overseer", False))
    if kind == "comfyui" and not dry_run and not approved:
        raise JobError(
            "comfyui runs require approved_by_overseer=true (or dry_run=true) before generation",
            403,
        )

    workflow = payload.get("workflow") or ""
    if not isinstance(workflow, str):
        raise JobError("workflow must be a string", 400)

    return {
        "kind": kind,
        "name": raw_name,
        "agent": agent,
        "gpu": gpu,
        "gpu_slot": gpu_slot,
        "overrides": list(overrides),
        "workflow": workflow,
        "dry_run": dry_run,
        "approved_by_overseer": approved,
        "spec": spec,
    }


def _spec_numeric_params(spec: dict[str, Any]) -> dict[str, float]:
    """Numeric defaults on an L3 export, for the viewer sidecars."""
    found: dict[str, float] = {}

    def take(params: object) -> None:
        if not isinstance(params, dict):
            return
        for key, value in params.items():
            if isinstance(key, str) and isinstance(value, (int, float)) and not isinstance(value, bool):
                found.setdefault(key, float(value))

    root = spec.get("root")
    take(root.get("params") if isinstance(root, dict) else None)
    for node in spec.get("nodes") or []:
        if isinstance(node, dict):
            take(node.get("params"))
    return found


def _publish_dry_run_viewers(run: dict[str, Any], rdir: Path) -> None:
    """Write the files L4 and L5 already list, inside this dry run's directory.

    L4 reads ``score_dev_t1.json`` under ``ROGUE_PLAY_RESEARCH_RUNS``.
    L5 reads ``study.json`` under ``ROGUE_PLAY_HPO_DIR``. Point both at
    ``<workbench>/runs`` and this directory shows up in both. The score is not a
    measurement: the dry run did not generate images. ``dry_run: true`` marks that.
    """
    spec: dict[str, Any] = {}
    spec_path = rdir / "spec.json"
    if spec_path.is_file():
        try:
            loaded = json.loads(spec_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            loaded = None
        if isinstance(loaded, dict):
            spec = loaded
    params = _spec_numeric_params(spec)
    cfg = params.get("cfg", next(iter(params.values()), 1.0))
    objective = 0.0
    latest = run.get("latest_metrics") if isinstance(run.get("latest_metrics"), dict) else {}
    for key in ("objective", "composite_score", "score"):
        value = latest.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            objective = float(value)
            break
    _atomic_write_json(
        rdir / "config.json",
        {"workflow_defaults": {"cfg": cfg}, "dry_run": True, "workbench_run": run.get("id")},
    )
    _atomic_write_json(
        rdir / "score_dev_t1.json",
        {"composite_score": objective, "dry_run": True, "per_image": []},
    )
    _atomic_write_json(
        rdir / "study.json",
        {
            "schema": "rp-hpo-study@1",
            "strategy": "dry-run",
            "evaluator": "workbench",
            "budget": 1,
            "seed": spec.get("seed") if isinstance(spec.get("seed"), int) else 0,
            "n_trials": 1,
            "n_failed": 0,
            "best": {"index": 0, "objective": objective, "params": params},
            "pareto": [0],
            "pareto_representative": 0,
            "importance": {},
            "trials": [
                {
                    "index": 0,
                    "status": "ok",
                    "objective": objective,
                    "fidelity": 0,
                    "values": [objective, cfg],
                    "params": params,
                    "info": {"dry_run": True},
                }
            ],
        },
    )


def default_command(run: dict[str, Any], run_dir: Path) -> list[str]:
    """Build the subprocess argv by delegating to existing controllers (no duplication)."""
    kind = run["kind"]
    overrides = list(run.get("overrides") or [])
    if kind in ("train", "finetune"):
        cmd = [sys.executable, "-m", "pipeline.controllers.train"]
        if run.get("dry_run"):
            cmd.append("--cfg")
            cmd.append("job")
        cmd.extend(overrides)
        return cmd
    if kind == "solver":
        cmd = [sys.executable, "-m", "pipeline.controllers.optim"]
        # A dry run must not execute a real solve, even when overrides were copied
        # off the L3 export. ``list`` is the read-only controller verb.
        if run.get("dry_run") or not overrides:
            cmd.append("list")
        else:
            cmd.extend(overrides)
        return cmd
    if kind == "comfyui":
        cmd = [sys.executable, "-m", "src.artlab.jobs"]
        if run.get("dry_run"):
            cmd.append("list")
        elif overrides:
            cmd.extend(overrides)
        else:
            cmd.append("list")
        return cmd
    raise JobError(f"unsupported run kind: {kind!r}", 400)
