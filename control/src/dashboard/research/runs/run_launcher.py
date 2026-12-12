"""Run launcher state machine, process control and CLI.

Part of :mod:`src.dashboard.research.runs` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import argparse
import collections
import json
import logging
import os
import queue
import re
import signal
import subprocess
import sys
import threading
import time
import uuid
from collections.abc import Callable

from common import gpu_lock
from common.paths import repo_root

from src.core.fsm import IllegalTransition, Machine, TransitionLog, TransitionRecord
from src.shared.errors import JobError

from .lab import comfy_up, default_command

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


def _pool_env(pool: list[dict]) -> str:
    """The pool as ``ROGUE_PLAY_GPU_POOL`` for a child, so that it reads the same devices."""
    if any(x.get("remote") for x in pool):  # only the JSON form keeps a remote slot remote
        keys = ("url", "cuda", "remote", "name", "host", "ready_path")
        return json.dumps([{k: x.get(k) for k in keys} for x in pool])
    return ",".join(f"{x['url']}={x['device']}" for x in pool)


class RunLauncher:
    """Up to one job per GPU slot at a time; a job holds its slot's lock from start to end.

    ``slots`` returns the pool (default: ``pool_slots``); one worker thread per slot takes
    jobs off one queue, and each job takes the first free slot through
    ``lab_paths.acquire_slot``. ``slot_up`` tells whether a slot's ComfyUI answers; slots that
    do not are skipped (default: checked for the pool, not for an explicit ``slots``).
    ``interrupt`` stops the prompt a cancelled job left running on its slot's ComfyUI (default
    for the pool: ``POST <url>/interrupt``; none for an explicit ``slots``).

    Status changes are checked against ``LAUNCHER_FSM`` and appended to ``transition_log``
    (a path or a ``TransitionLog``; default ``transition_log_path()``, read when the first
    job is queued). An illegal change (e.g. a worker reaching ``waiting_gpu`` after a
    queued job was cancelled) is refused: the job keeps its state and fields, the refusal
    goes in the log and the job's log tail, and the worker thread carries on. A log write
    that fails never blocks or fails the job; it is reported in the job's log tail."""

    def __init__(self, *, command: Callable[[dict], list[str]] = default_command,
                 health: Callable[[], bool] = comfy_up,
                 slots: Callable[[], list[dict]] | None = None,
                 slot_up: Callable[[dict], bool] | None = None,
                 interrupt: Callable[[dict], None] | None = None,
                 tail: int = 60, lock_poll: float = 0.5,
                 transition_log: str | os.PathLike | TransitionLog | None = None) -> None:
        self._command = command
        self._fsm = LAUNCHER_FSM
        self._transition_log = transition_log
        self._health = health
        if slots is None:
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
        self._require_budget(request)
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
    def _require_budget(self, request: dict) -> None:
        """Refuse a benchmark job that could be given a remote (paid) slot while this server
        has no budget (``bench_launch.require_budget``). Before the health probe and the
        queue: no request goes out, no job is recorded and no slot is locked. An ``exp.py``
        job is not asked here: it takes its slot through ``gpu_slot()``, which asks."""
        if request.get("kind") != "benchmark":
            return
        from src.dashboard.bench import launch as bench_launch
        try:
            pool = list(self._slots())
        except ValueError as exc:  # unreadable pool: nobody can say the job stays on a local card
            raise JobError(f"bad GPU pool: {exc}", 500) from exc
        bench_launch.require_budget(pool)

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
            from src.dashboard.bench import launch as bench_launch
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
        request = self._jobs[jid]["request"]
        hold, slot = lab_paths().acquire_slot(poll=self._lock_poll, announce=lambda message: None,
                                              cancelled=lambda: self._cancelled(jid), slots=slots,
                                              purpose=f"research run {request['run']}",
                                              holder=request.get("agent"))
        if hold is None:
            self._set(jid, status="cancelled", ended=time.time())
            return
        with hold:
            self._set(jid, slot=_slot_view(slot))
            self._run_locked(jid, slot, pool, hold)

    def _run_locked(self, jid: str, slot: dict, pool: list[dict], hold: gpu_lock.Hold) -> None:
        with self._mutex:
            job = self._jobs[jid]
            request = dict(job["request"])
        cmd = self._command({"id": jid, "request": request, "slot": _slot_view(slot)})
        # The child gets the launcher's pool and the index of the slot it holds, so exp.py
        # renders and scores on that slot (ComfyUI URL + CUDA device) and records it.
        # The lock is lent: exp.py releases it once its renders are done, because scoring is
        # mostly CPU and must not block the slot. The scorers then take the slot themselves.
        env = hold.child_env(lab_paths().slot_env(slot), child_may_release=True)
        env.update({"BASE": request["base"], "AGENT": request["agent"],
                    "ROGUE_PLAY_GPU_SLOT": str(pool.index(slot)),
                    "ROGUE_PLAY_GPU_POOL": _pool_env(pool),
                    "ROGUE_PLAY_RESEARCH_RUNS": str(runs_root()), "ROGUE_PLAY_REF_FRAMES": str(ref_root()),
                    "ROGUE_PLAY_STYLE_PYTHON": style_python(), "PYTHONUNBUFFERED": "1"})
        released = False
        self._set(jid, status="running")
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                env=env, cwd=str(repo_root()), text=True, errors="replace",
                                start_new_session=True,
                                # The experiment inherits the lock's descriptor: it runs in its own
                                # session, so if this server dies it keeps rendering, and the flock
                                # must stay held until it exits, not until we do.
                                pass_fds=hold.filenos())
        with self._mutex:
            self._procs[jid] = proc
            cancel_now = jid in self._cancel
        try:
            if cancel_now:
                _terminate(proc)
            assert proc.stdout is not None
            with proc.stdout as lines:
                for raw in lines:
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
        finally:
            if proc.poll() is None:
                _terminate(proc)
                proc.wait()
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
                from src.dashboard.bench import runs as bench_runs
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
    parser = argparse.ArgumentParser(prog="python -m src.dashboard.research.runs")
    sub = parser.add_subparsers(dest="command", required=True)
    add_cli_parser(sub)
    return run_cli(parser.parse_args(["research-runs", *(argv if argv is not None else sys.argv[1:])]))


# Sibling imports come last so the modules can import each other in any order.
from .lab import comfy_interrupt, lab_paths, pool_slots
from .paths import (
    _AGENT,
    _EXP_NAME,
    _SHOT,
    DEFAULT_BASE,
    SWEEP_MAX,
    _load_json,
    _score_pair,
    comfy_url,
    ref_root,
    run_dir,
    runs_root,
    style_python,
    transition_log_path,
)
from .runs import get_run, list_runs
