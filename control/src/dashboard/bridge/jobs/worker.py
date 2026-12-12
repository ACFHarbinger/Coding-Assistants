"""Run worker thread: log and checkpoint recording, GPU slot handling and the process loop.

Mixed into :class:`WorkbenchRunManager` (split out of ``manager.py``)."""

from __future__ import annotations

import os
import subprocess
import threading
import time
from typing import Any

from common import gpu_lock

from src.shared.errors import JobError

from .requests import (
    CHECKPOINT_SUFFIXES,
    _append_jsonl,
    _atomic_write_json,
    _publish_dry_run_viewers,
    _read_jsonl,
    _utc_now,
    parse_checkpoint_line,
    parse_metric_line,
)


def slot_device(slot: int) -> str:
    """The card behind the render pool's slot ``slot``; a number past the pool is the card
    itself (a machine with no pool file still has every card)."""
    from src.dashboard.research.runs import pool_slots

    pool = pool_slots()
    if slot >= len(pool):
        return str(slot)
    if pool[slot].get("remote"):
        raise JobError(f"GPU slot {slot} is a remote ComfyUI; a workbench run is local", 400)
    return pool[slot]["device"]


class _RunWorkerMixin:
    """Run worker thread: log and checkpoint recording, GPU slot handling and the process loop."""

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
    ) -> gpu_lock.Hold | None:
        """Lock the card of ``slot`` (``common.gpu_lock``); None when stopped while waiting."""
        try:
            hold = gpu_lock.acquire(
                slot_device(slot),
                purpose=f"workbench {kind} {name}",
                holder=agent,
                info={"slot": slot, "run_id": run_id, "kind": kind},
                cancelled=stop_ev.is_set,
                poll=self._lock_poll,
                announce=lambda message: self._record_log(run_id, "stdout", f"[workbench] {message}"),
            )
        except gpu_lock.LockCancelled:
            return None
        self._append_bus(
            f"\n### {_utc_now()} · {agent} · CLAIM: GPU slot {slot}, workbench run {run_id} ({kind} {name})\n"
        )
        return hold

    def _release_gpu_slot(
        self,
        hold: gpu_lock.Hold | None,
        run_id: str,
        slot: int | None,
        agent: str,
        final_status: str,
    ) -> None:
        if hold is None:
            return
        hold.release()
        self._append_bus(
            f"\n### {_utc_now()} · {agent} · RELEASE: GPU slot {slot}, workbench run {run_id} (status={final_status})\n"
        )

    def _run_worker(self, run_id: str) -> None:
        with self._mu:
            run = dict(self._runs[run_id])
            stop_ev = self._stop_events[run_id]
        rdir = self._run_dir(run_id)
        gpu_hold: gpu_lock.Hold | None = None
        final_status = "failed"
        proc: subprocess.Popen[str] | None = None
        try:
            if run["gpu"]:
                if not self._transition(run_id, "waiting_gpu", gpu_slot=run["gpu_slot"]):
                    return
                gpu_hold = self._acquire_gpu_slot(
                    run_id, run["gpu_slot"], run["agent"], run["kind"], run["name"], stop_ev
                )
                if gpu_hold is None:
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

            # A GPU run gets the claim and CUDA_VISIBLE_DEVICES for the card just locked.
            env = dict(os.environ) if gpu_hold is None else gpu_hold.child_env()
            env["ROGUE_PLAY_WORKBENCH_RUN_ID"] = run_id
            env["ROGUE_PLAY_WORKBENCH_RUN_DIR"] = str(rdir)
            env["ROGUE_PLAY_AGENT"] = run["agent"]
            if run["gpu"] and run["gpu_slot"] is not None:
                env["ROGUE_PLAY_GPU_SLOT"] = str(run["gpu_slot"])

            proc = subprocess.Popen(
                cmd,
                cwd=str(self._cwd),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                # The run keeps the card locked if this server dies before it does.
                pass_fds=() if gpu_hold is None else gpu_hold.filenos(),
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
            if proc is not None:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                assert proc.stdout is not None
                proc.stdout.close()
            with self._mu:
                self._procs.pop(run_id, None)
            self._release_gpu_slot(gpu_hold, run_id, run.get("gpu_slot"), run["agent"], final_status)
