"""Workbench run manager and its HTTP handlers.

Part of :mod:`src.dashboard.bridge.jobs` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import fcntl
import json
import os
import signal
import subprocess
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from common.paths import repo_root

from src.core.fsm import (
    WORKBENCH_RUN_MACHINE,
    IllegalTransition,
    TransitionLog,
    TransitionRecord,
    read_records,
    verify,
)
from src.shared.errors import JobError

from .requests import (
    _ROUTE_RUN,
    _RUN_ID_RE,
    JSON_CTYPE,
    RUN_KINDS,
    _atomic_write_json,
    _read_jsonl,
    _utc_now,
    default_bus_path,
    default_command,
    default_gpu_lock_path,
    default_workbench_root,
    normalize_run_request,
)
from .worker import _RunWorkerMixin


class WorkbenchRunManager(_RunWorkerMixin):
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
