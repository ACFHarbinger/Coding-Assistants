"""Workbench L2 Launch & Monitor backend: train, finetune, solver and ComfyUI runs.

Extends ``control/src/core/fsm.py`` (``WORKBENCH_RUN_MACHINE`` + hash-chained
``TransitionLog``) and delegates execution to the existing controllers
(``pipeline.controllers.train``, ``pipeline.controllers.optim``, and the ComfyUI
job path) without duplicating them.

GPU runs follow the GPU CLAIM and RELEASE rules:
- Exclusive ``fcntl.flock`` on the GPU slot lock file + ``<lock>.holder.json``
  sidecar (compatible with ``harness/src/style_lab/gpu_slot.py``).
- Optional append-only ``CLAIM`` / ``RELEASE`` audit lines to the agent bus
  (enabled when ``bus_audit=True`` or ``ROGUE_PLAY_WORKBENCH_BUS_AUDIT=1``).
- Child processes receive ``ROGUE_PLAY_GPU_SLOT`` and ``ROGUE_PLAY_GPU_LOCK_HELD=1``.

Logs, metrics and checkpoints are persisted as append-only JSONL under
``$ROGUE_PLAY_DATA/workbench/runs/<id>/`` and served with monotonic sequence
cursors for live streaming to the ``training`` and ``jobs`` dashboard screens.
"""

from __future__ import annotations

import datetime
import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from src.artlab.jobs import JobError, repo_root
from src.core.fsm import (
    WORKBENCH_RUN_MACHINE,
    IllegalTransition,
    TransitionLog,
    TransitionRecord,
    read_records,
    verify,
)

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


class WorkbenchRunManager:
    """FSM-backed launcher and live stream manager for L2 workbench runs."""

    def __init__(
        self,
        *,
        root: Path | None = None,
        command: Callable[[dict[str, Any], Path], list[str]] | None = None,
        lock_path: Callable[[int], Path] | None = None,
        bus_path: Path | None = None,
        bus_audit: bool | None = None,
        lock_poll: float = 0.05,
        cwd: Path | None = None,
    ) -> None:
        self._root = root
        self._command_fn = command or default_command
        self._lock_path_fn = lock_path or default_gpu_lock_path
        self._bus_path = bus_path
        self._bus_audit = (
            bus_audit
            if bus_audit is not None
            else os.environ.get("ROGUE_PLAY_WORKBENCH_BUS_AUDIT", "").strip() in ("1", "true", "yes")
        )
        self._lock_poll = max(0.01, float(lock_poll))
        self._cwd = cwd or repo_root()

        self._mu = threading.Lock()
        self._runs: dict[str, dict[str, Any]] = {}
        self._procs: dict[str, subprocess.Popen[str]] = {}
        self._threads: dict[str, threading.Thread] = {}
        self._stop_events: dict[str, threading.Event] = {}
        self._log_seqs: dict[str, int] = {}
        self._metric_seqs: dict[str, int] = {}
        self._ckpt_seqs: dict[str, int] = {}

    @property
    def root(self) -> Path:
        return self._root if self._root is not None else default_workbench_root()

    @property
    def runs_dir(self) -> Path:
        return self.root / "runs"

    @property
    def transition_log(self) -> TransitionLog:
        return TransitionLog(self.root / "transitions.jsonl")

    def _run_dir(self, run_id: str) -> Path:
        return self.runs_dir / run_id

    def _append_bus(self, text: str) -> None:
        if not self._bus_audit:
            return
        bus = self._bus_path if self._bus_path is not None else default_bus_path()
        bus.parent.mkdir(parents=True, exist_ok=True)
        with open(bus, "a", encoding="utf-8") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                fh.write(text)
                fh.flush()
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    def _transition(self, run_id: str, new_status: str, **meta: Any) -> bool:
        with self._mu:
            run = self._runs.get(run_id)
            if run is None:
                return False
            current = run.get("status")
            if current == new_status:
                return True
            try:
                record = WORKBENCH_RUN_MACHINE.advance(current, new_status, entity=run_id, **meta)
            except IllegalTransition:
                refused = TransitionRecord(
                    WORKBENCH_RUN_MACHINE.name, run_id, current, new_status, time.time(), dict(meta)
                )
                self.transition_log.append(refused, kind="refused")
                return False
            self.transition_log.append(record, kind="transition")
            run["status"] = new_status
            run["updated_at"] = _utc_now()
            if new_status == "running" and not run.get("started_at"):
                run["started_at"] = run["updated_at"]
            if new_status in WORKBENCH_RUN_MACHINE.terminal:
                run["finished_at"] = run["updated_at"]
            for k, v in meta.items():
                if k in ("returncode", "error", "gpu_slot", "pid"):
                    run[k] = v
            _atomic_write_json(self._run_dir(run_id) / "run.json", run)
            return True

    def _record_log(self, run_id: str, stream: str, line: str) -> None:
        rdir = self._run_dir(run_id)
        with self._mu:
            seq = self._log_seqs.get(run_id, 0) + 1
            self._log_seqs[run_id] = seq
        row = {"seq": seq, "ts": time.time(), "stream": stream, "line": line}
        _append_jsonl(rdir / "logs.jsonl", row)

        metric = parse_metric_line(line)
        if metric is not None:
            with self._mu:
                mseq = self._metric_seqs.get(run_id, 0) + 1
                self._metric_seqs[run_id] = mseq
                if run_id in self._runs:
                    self._runs[run_id]["latest_metrics"] = dict(metric["values"])
                    if "step" in metric:
                        self._runs[run_id]["latest_step"] = metric["step"]
            _append_jsonl(rdir / "metrics.jsonl", {"seq": mseq, "ts": time.time(), **metric})

        ckpt = parse_checkpoint_line(line)
        if ckpt is not None:
            self._record_checkpoint(run_id, ckpt)

    def _record_checkpoint(self, run_id: str, ckpt: dict[str, Any]) -> None:
        rdir = self._run_dir(run_id)
        with self._mu:
            cseq = self._ckpt_seqs.get(run_id, 0) + 1
            self._ckpt_seqs[run_id] = cseq
            if run_id in self._runs:
                self._runs[run_id]["checkpoint_count"] = cseq
        _append_jsonl(rdir / "checkpoints.jsonl", {"seq": cseq, "ts": time.time(), **ckpt})

    def _scan_checkpoints(self, run_id: str) -> None:
        ckpt_dir = self._run_dir(run_id) / "checkpoints"
        if not ckpt_dir.is_dir():
            return
        existing = {row.get("path") for row in _read_jsonl(self._run_dir(run_id) / "checkpoints.jsonl")}
        for p in sorted(ckpt_dir.rglob("*")):
            if p.is_file() and p.suffix.lower() in CHECKPOINT_SUFFIXES:
                s = str(p)
                if s not in existing:
                    self._record_checkpoint(run_id, {"path": s, "size_bytes": p.stat().st_size})
                    existing.add(s)

    def _acquire_gpu_slot(
        self, run_id: str, slot: int, agent: str, kind: str, name: str, stop_ev: threading.Event
    ) -> tuple[Any, Path, Path] | None:
        lpath = self._lock_path_fn(slot)
        lpath.parent.mkdir(parents=True, exist_ok=True)
        holder = Path(str(lpath) + ".holder.json")
        fh = open(lpath, "a+", encoding="utf-8")  # noqa: SIM115 (held until _release_gpu_slot)
        while True:
            if stop_ev.is_set():
                fh.close()
                return None
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                time.sleep(self._lock_poll)
        _atomic_write_json(
            holder,
            {
                "slot": slot,
                "holder": agent,
                "pid": os.getpid(),
                "run_id": run_id,
                "kind": kind,
                "purpose": f"workbench {kind} {name}",
                "started": _utc_now(),
            },
        )
        self._append_bus(
            f"\n### {_utc_now()} · {agent} · CLAIM: GPU slot {slot}, workbench run {run_id} ({kind} {name})\n"
        )
        return fh, lpath, holder

    def _release_gpu_slot(
        self,
        handle: tuple[Any, Path, Path] | None,
        run_id: str,
        slot: int | None,
        agent: str,
        final_status: str,
    ) -> None:
        if handle is None:
            return
        fh, _lpath, holder = handle
        try:
            holder.unlink(missing_ok=True)
        finally:
            try:
                fcntl.flock(fh, fcntl.LOCK_UN)
            finally:
                fh.close()
        self._append_bus(
            f"\n### {_utc_now()} · {agent} · RELEASE: GPU slot {slot}, workbench run {run_id} (status={final_status})\n"
        )

    def _run_worker(self, run_id: str) -> None:
        with self._mu:
            run = dict(self._runs[run_id])
            stop_ev = self._stop_events[run_id]
        rdir = self._run_dir(run_id)
        gpu_handle: tuple[Any, Path, Path] | None = None
        final_status = "failed"
        try:
            if run["gpu"]:
                if not self._transition(run_id, "waiting_gpu", gpu_slot=run["gpu_slot"]):
                    return
                gpu_handle = self._acquire_gpu_slot(
                    run_id, run["gpu_slot"], run["agent"], run["kind"], run["name"], stop_ev
                )
                if gpu_handle is None:
                    self._transition(run_id, "cancelled", error="cancelled while waiting for GPU slot")
                    final_status = "cancelled"
                    return

            if stop_ev.is_set():
                self._transition(run_id, "cancelled", error="cancelled before start")
                final_status = "cancelled"
                return

            cmd = self._command_fn(run, rdir)
            with self._mu:
                self._runs[run_id]["command"] = list(cmd)
                _atomic_write_json(rdir / "run.json", self._runs[run_id])

            env = dict(os.environ)
            env["ROGUE_PLAY_WORKBENCH_RUN_ID"] = run_id
            env["ROGUE_PLAY_WORKBENCH_RUN_DIR"] = str(rdir)
            env["ROGUE_PLAY_AGENT"] = run["agent"]
            if run["gpu"] and run["gpu_slot"] is not None:
                env["ROGUE_PLAY_GPU_SLOT"] = str(run["gpu_slot"])
                env["ROGUE_PLAY_GPU_LOCK_HELD"] = "1"

            proc = subprocess.Popen(
                cmd,
                cwd=str(self._cwd),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            with self._mu:
                self._procs[run_id] = proc
            if not self._transition(run_id, "running", pid=proc.pid):
                proc.terminate()
                proc.wait(timeout=5)
                final_status = self.get(run_id)["status"]
                return

            assert proc.stdout is not None
            for raw_line in proc.stdout:
                self._record_log(run_id, "stdout", raw_line.rstrip("\r\n"))

            rc = proc.wait()
            self._scan_checkpoints(run_id)
            if stop_ev.is_set():
                self._transition(run_id, "cancelled", returncode=rc)
                final_status = "cancelled"
            elif rc == 0:
                self._transition(run_id, "done", returncode=0)
                final_status = "done"
                if run.get("dry_run"):
                    with self._mu:
                        current = dict(self._runs.get(run_id, run))
                    _publish_dry_run_viewers(current, rdir)
            else:
                self._transition(run_id, "failed", returncode=rc, error=f"exit code {rc}")
                final_status = "failed"
        except Exception as exc:  # noqa: BLE001
            self._record_log(run_id, "stderr", f"[workbench] launcher error: {exc}")
            self._transition(run_id, "failed", error=str(exc))
            final_status = "failed"
        finally:
            with self._mu:
                self._procs.pop(run_id, None)
            self._release_gpu_slot(gpu_handle, run_id, run.get("gpu_slot"), run["agent"], final_status)

    def submit(self, payload: dict[str, Any]) -> dict[str, Any]:
        req = normalize_run_request(payload)
        run_id = uuid.uuid4().hex[:16]
        rdir = self._run_dir(run_id)
        rdir.mkdir(parents=True, exist_ok=True)
        if req.get("spec") is not None:
            _atomic_write_json(rdir / "spec.json", req["spec"])

        now = _utc_now()
        run: dict[str, Any] = {
            "id": run_id,
            "kind": req["kind"],
            "name": req["name"],
            "agent": req["agent"],
            "status": None,
            "gpu": req["gpu"],
            "gpu_slot": req["gpu_slot"],
            "overrides": req["overrides"],
            "workflow": req["workflow"],
            "dry_run": req["dry_run"],
            "created_at": now,
            "updated_at": now,
            "started_at": None,
            "finished_at": None,
            "pid": None,
            "returncode": None,
            "error": None,
            "command": [],
            "latest_metrics": {},
            "latest_step": None,
            "checkpoint_count": 0,
            "run_dir": str(rdir),
        }
        with self._mu:
            self._runs[run_id] = run
            self._stop_events[run_id] = threading.Event()
            self._log_seqs[run_id] = 0
            self._metric_seqs[run_id] = 0
            self._ckpt_seqs[run_id] = 0

        self._transition(run_id, "queued", kind=req["kind"], name=req["name"])
        thread = threading.Thread(target=self._run_worker, args=(run_id,), daemon=True, name=f"wb-{run_id}")
        with self._mu:
            self._threads[run_id] = thread
        thread.start()
        return self.get(run_id)

    def stop(self, run_id: str) -> dict[str, Any]:
        if not _RUN_ID_RE.fullmatch(run_id):
            raise JobError("invalid run id", 400)
        with self._mu:
            run = self._runs.get(run_id)
            if run is None:
                raise JobError(f"unknown workbench run {run_id}", 404)
            stop_ev = self._stop_events.get(run_id)
            proc = self._procs.get(run_id)
            status = run["status"]
        if status in WORKBENCH_RUN_MACHINE.terminal:
            return self.get(run_id)
        if stop_ev is not None:
            stop_ev.set()
        if status in ("queued", "waiting_gpu"):
            self._transition(run_id, "cancelled", error="stopped by user")
        elif status == "running":
            self._transition(run_id, "stopping")
            if proc is not None and proc.poll() is None:
                try:
                    proc.send_signal(signal.SIGTERM)
                except OSError:
                    pass
        return self.get(run_id)

    def wait(self, run_id: str, timeout: float = 30.0) -> dict[str, Any]:
        with self._mu:
            thread = self._threads.get(run_id)
        if thread is not None:
            thread.join(timeout=timeout)
        return self.get(run_id)

    def _load_from_disk(self, run_id: str) -> dict[str, Any] | None:
        rfile = self._run_dir(run_id) / "run.json"
        if not rfile.is_file():
            return None
        try:
            data = json.loads(rfile.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None

    def get(
        self,
        run_id: str,
        *,
        since_log: int = 0,
        since_metric: int = 0,
        since_checkpoint: int = 0,
        log_limit: int = 200,
    ) -> dict[str, Any]:
        if not _RUN_ID_RE.fullmatch(run_id):
            raise JobError("invalid run id", 400)
        with self._mu:
            base = dict(self._runs[run_id]) if run_id in self._runs else None
        if base is None:
            base = self._load_from_disk(run_id)
        if base is None:
            raise JobError(f"unknown workbench run {run_id}", 404)
        rdir = self._run_dir(run_id)
        logs = _read_jsonl(rdir / "logs.jsonl", since=since_log, limit=log_limit)
        metrics = _read_jsonl(rdir / "metrics.jsonl", since=since_metric)
        checkpoints = _read_jsonl(rdir / "checkpoints.jsonl", since=since_checkpoint)
        base["logs"] = logs
        base["metrics"] = metrics
        base["checkpoints"] = checkpoints
        base["next_log_seq"] = logs[-1]["seq"] if logs else since_log
        base["next_metric_seq"] = metrics[-1]["seq"] if metrics else since_metric
        base["next_checkpoint_seq"] = checkpoints[-1]["seq"] if checkpoints else since_checkpoint
        return base

    def list_runs(self, *, kinds: set[str] | None = None, status: str = "") -> dict[str, Any]:
        seen: dict[str, dict[str, Any]] = {}
        if self.runs_dir.is_dir():
            for child in sorted(self.runs_dir.iterdir()):
                if child.is_dir() and _RUN_ID_RE.fullmatch(child.name):
                    disk = self._load_from_disk(child.name)
                    if disk is not None:
                        seen[child.name] = disk
        with self._mu:
            for rid, mem in self._runs.items():
                seen[rid] = dict(mem)
        rows = sorted(seen.values(), key=lambda r: str(r.get("created_at") or ""), reverse=True)
        if kinds:
            rows = [r for r in rows if r.get("kind") in kinds]
        if status:
            rows = [r for r in rows if r.get("status") == status]
        counts: dict[str, int] = {s: 0 for s in sorted(WORKBENCH_RUN_MACHINE.states)}
        for r in rows:
            st = str(r.get("status") or "")
            if st in counts:
                counts[st] += 1
        return {"runs": rows, "counts": counts, "kinds": list(RUN_KINDS)}

    def logs(self, run_id: str, *, since: int = 0, limit: int = 200) -> dict[str, Any]:
        if not _RUN_ID_RE.fullmatch(run_id):
            raise JobError("invalid run id", 400)
        rdir = self._run_dir(run_id)
        if not (rdir / "run.json").is_file() and run_id not in self._runs:
            raise JobError(f"unknown workbench run {run_id}", 404)
        lines = _read_jsonl(rdir / "logs.jsonl", since=since, limit=limit)
        return {"id": run_id, "lines": lines, "next_seq": lines[-1]["seq"] if lines else since}

    def metrics(self, run_id: str, *, since: int = 0, limit: int = 500) -> dict[str, Any]:
        if not _RUN_ID_RE.fullmatch(run_id):
            raise JobError("invalid run id", 400)
        rdir = self._run_dir(run_id)
        if not (rdir / "run.json").is_file() and run_id not in self._runs:
            raise JobError(f"unknown workbench run {run_id}", 404)
        items = _read_jsonl(rdir / "metrics.jsonl", since=since, limit=limit)
        return {"id": run_id, "metrics": items, "next_seq": items[-1]["seq"] if items else since}

    def checkpoints(self, run_id: str, *, since: int = 0) -> dict[str, Any]:
        if not _RUN_ID_RE.fullmatch(run_id):
            raise JobError("invalid run id", 400)
        rdir = self._run_dir(run_id)
        if not (rdir / "run.json").is_file() and run_id not in self._runs:
            raise JobError(f"unknown workbench run {run_id}", 404)
        items = _read_jsonl(rdir / "checkpoints.jsonl", since=since)
        return {"id": run_id, "checkpoints": items, "next_seq": items[-1]["seq"] if items else since}

    def transitions_summary(self, *, limit: int = 100) -> dict[str, Any]:
        tpath = self.transition_log.path
        ver = verify(tpath, machines={WORKBENCH_RUN_MACHINE.name: WORKBENCH_RUN_MACHINE})
        records = read_records(tpath)
        return {
            "ok": ver.ok,
            "count": ver.count,
            "head": ver.head,
            "records": records[-limit:] if limit > 0 else records,
        }


_DEFAULT_MANAGER = WorkbenchRunManager()


def default_manager() -> WorkbenchRunManager:
    return _DEFAULT_MANAGER


def _qint(query: dict[str, list[str]], key: str, default: int = 0) -> int:
    raw = (query.get(key) or [""])[0].strip()
    if not raw:
        return default
    try:
        return max(0, int(raw))
    except ValueError as exc:
        raise JobError(f"{key} must be a non-negative integer", 400) from exc


def claims(method: str, path: str) -> bool:
    if path == "/workbench/runs":
        return method in {"GET", "POST"}
    if path == "/workbench/runs/transitions":
        return method == "GET"
    match = _ROUTE_RUN.fullmatch(path)
    if match:
        action = match.group(2)
        if action == "stop":
            return method == "POST"
        return method == "GET"
    return False


def handle(
    method: str,
    path: str,
    query: dict[str, list[str]],
    body: dict[str, Any] | None,
    *,
    manager: WorkbenchRunManager | None = None,
):
    mgr = manager or _DEFAULT_MANAGER
    if path == "/workbench/runs":
        if method == "GET":
            raw_kind = (query.get("kind") or [""])[0].strip()
            kinds = {k.strip() for k in raw_kind.split(",") if k.strip()} if raw_kind else None
            status = (query.get("status") or [""])[0].strip()
            return 200, mgr.list_runs(kinds=kinds, status=status), JSON_CTYPE
        if method == "POST":
            return 201, mgr.submit(body or {}), JSON_CTYPE
    if path == "/workbench/runs/transitions" and method == "GET":
        return 200, mgr.transitions_summary(limit=_qint(query, "limit", 100)), JSON_CTYPE
    match = _ROUTE_RUN.fullmatch(path)
    if match:
        run_id, action = match.groups()
        if action is None and method == "GET":
            return (
                200,
                mgr.get(
                    run_id,
                    since_log=_qint(query, "since_log", 0),
                    since_metric=_qint(query, "since_metric", 0),
                    since_checkpoint=_qint(query, "since_checkpoint", 0),
                    log_limit=_qint(query, "log_limit", 200) or 200,
                ),
                JSON_CTYPE,
            )
        if action == "logs" and method == "GET":
            return 200, mgr.logs(run_id, since=_qint(query, "since", 0), limit=_qint(query, "limit", 200) or 200), JSON_CTYPE
        if action == "metrics" and method == "GET":
            return 200, mgr.metrics(run_id, since=_qint(query, "since", 0), limit=_qint(query, "limit", 500) or 500), JSON_CTYPE
        if action == "checkpoints" and method == "GET":
            return 200, mgr.checkpoints(run_id, since=_qint(query, "since", 0)), JSON_CTYPE
        if action == "stop" and method == "POST":
            return 200, mgr.stop(run_id), JSON_CTYPE
    return None
