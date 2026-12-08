"""Bounded subprocess scheduler with persistent jobs and process-group cancellation."""

from __future__ import annotations

import fcntl
import json
import logging
import math
import os
import secrets
import signal
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from common.paths import repo_root

from src.shared.errors import JobError
from src.supervise.broker import BrokerError, GpuBroker, pipeline_command, worker_environment
from src.supervise.store import (
    DRY_RUN_KINDS,
    KIND_ALIASES,
    KINDS,
    TERMINAL,
    JobStore,
    hash_job_token,
    timestamp,
    token_matches,
)

_LOG = logging.getLogger(__name__)


def _process_info(pid: int) -> tuple[str, int, str] | None:
    try:
        # comm can contain spaces and parentheses. Fields after its final ')' are stable.
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return fields[0], int(fields[2]), fields[19]  # state, process group, start time
    except (FileNotFoundError, ProcessLookupError):
        return None


def _group_alive(pgid: int) -> bool:
    # Zombies no longer hold a GPU and cannot respond to signals. A reaped worker
    # can leave descendants in its session; don't release just because it exited.
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            info = _process_info(int(entry.name))
            if info and info[1] == pgid and info[0] not in {"Z", "X"}:
                return True
    return False


def _signal_group(pgid: int, sig: int) -> None:
    try:
        os.killpg(pgid, sig)
    except ProcessLookupError:
        pass


STDOUT_KEEP = 64 * 1024
RESULT_LINE_MAX = 16 * 1024 * 1024  # longest single stdout line parsed as a result
STDERR_KEEP = 8 * 1024
ERROR_KEEP = 2000


class _Drain:
    """Drains a worker's stdout/stderr in threads so a chatty worker cannot block.

    Only the tails are kept; the last progress line is tracked for the job row.
    """

    def __init__(self, process: subprocess.Popen):
        self.out = bytearray()
        self.err = bytearray()
        self.progress: tuple[float, str | None] | None = None
        # Last COMPLETE JSON object lines seen on stdout (independent of the
        # truncated ``out`` tail, so a result larger than STDOUT_KEEP survives).
        self._last_result: dict | None = None
        self._last_other: dict | None = None
        self._skipping = False
        self._threads = []
        for stream, buf, keep, watch in ((process.stdout, self.out, STDOUT_KEEP, True),
                                         (process.stderr, self.err, STDERR_KEEP, False)):
            if stream is not None:
                thread = threading.Thread(target=self._pump, args=(stream, buf, keep, watch), daemon=True)
                thread.start()
                self._threads.append(thread)

    def _pump(self, stream, buf: bytearray, keep: int, watch: bool) -> None:
        pending = b""
        try:
            for chunk in iter(lambda: stream.read1(65536) if hasattr(stream, "read1") else stream.read(65536), b""):
                buf += chunk
                if len(buf) > keep:
                    del buf[:len(buf) - keep]
                if watch:
                    lines = (pending + chunk).split(b"\n")
                    pending = lines.pop()
                    for line in lines:
                        if self._skipping:
                            self._skipping = False  # tail of an oversized line
                            continue
                        self._note(line)
                    if len(pending) > RESULT_LINE_MAX:
                        pending = b""
                        self._skipping = True
        except (OSError, ValueError):
            pass
        finally:
            try:
                stream.close()
            except OSError:
                pass

    def _note(self, line: bytes) -> None:
        line = line.strip()
        if not line.startswith(b"{"):
            return
        data = _parse_json_object(line)
        if data is None:
            return
        value = data.get("progress")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            status = data.get("status")
            self.progress = (float(value), status if isinstance(status, str) else None)
        if "ok" in data or "result" in data:
            self._last_result = data
        elif "progress" not in data:
            self._last_other = data  # error / stub lines; never a progress line

    def finish(self, timeout: float = 2.0) -> None:
        for thread in self._threads:
            thread.join(timeout)

    def result_line(self) -> dict | None:
        """The last complete result (or error/stub) object; never a progress line."""
        return self._last_result or self._last_other

    def stderr_tail(self) -> str:
        return bytes(self.err).decode("utf-8", "replace").strip()[-ERROR_KEEP:]


def _parse_json_object(line: bytes) -> dict | None:
    try:
        data = json.loads(line)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


@dataclass
class Running:
    process: subprocess.Popen
    lease: dict | None
    cancel_at: float | None = None
    drain: _Drain | None = None
    progress: tuple[float, str | None] | None = None


class Supervisor:
    """One scheduler per database; workers and GPU pool remain separate processes.

    ``tick`` and ``worker_factory`` make scheduling testable without live models.
    All requests and ticks use one lock, including the GPU broker protocol.
    """

    def __init__(self, store: JobStore | None = None, *, cpu_job_cap: int = 2,
                 worker_factory=None, broker=None, cancel_grace: float = 1.0):
        if isinstance(cpu_job_cap, bool) or not isinstance(cpu_job_cap, int) or cpu_job_cap < 1:
            raise ValueError("cpu_job_cap must be a positive integer")
        self.store = store or JobStore()
        self.cpu_job_cap = cpu_job_cap
        self.cancel_grace = cancel_grace
        self.worker_factory = worker_factory or self._spawn
        self.broker = broker or GpuBroker(self.store.path)
        self.control_url = os.environ.get("ROGUE_PLAY_CONTROL_URL")
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread = None
        self._running: dict[str, Running] = {}
        self._orphans: dict[str, tuple[int, float]] = {}
        self._closed = False
        self._closing = False
        self._file_lock = self.store.path.with_suffix(".supervisor.lock").open("a")
        try:
            fcntl.flock(self._file_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            self._file_lock.close()
            raise JobError("pipeline supervisor already running", 409) from exc
        self._recover()

    def _recover(self) -> None:
        with self.store.connect() as db:
            db.execute("UPDATE jobs SET state='interrupted', finished=?, error=? "
                       "WHERE state IN ('running', 'cancelling')",
                       (timestamp(), "supervisor restarted; job was interrupted"))
            old = list(db.execute("SELECT * FROM worker_processes"))
        for row in old:
            info = _process_info(row["pid"])
            # Don't signal a reused PID. Missing leaders may still have live workers.
            if info is not None and info[2] != row["identity"]:
                self._forget(row["job_id"])
            elif _group_alive(row["pid"]):
                self._orphans[row["job_id"]] = (row["pid"], time.monotonic())
                _signal_group(row["pid"], signal.SIGTERM)
            else:
                self._forget(row["job_id"])

    def _forget(self, job_id: str) -> None:
        with self.store.connect() as db:
            db.execute("DELETE FROM worker_processes WHERE job_id=?", (job_id,))

    def enqueue(self, kind, payload=None, *, priority=0, gpu_request=None) -> dict:
        if not isinstance(kind, str) or kind not in KINDS:
            raise JobError("invalid pipeline job kind")
        # #202: "frames" is kept as an alias for the "extract" job kind.
        kind = KIND_ALIASES.get(kind, kind)
        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            raise JobError("payload must be an object")
        payload = dict(payload)
        if kind in DRY_RUN_KINDS:
            payload.setdefault("dry_run", True)
            if not isinstance(payload["dry_run"], bool):
                raise JobError(f"{kind} dry_run must be true or false")
        if (isinstance(priority, bool) or not isinstance(priority, int)
                or not -(2 ** 63) <= priority < 2 ** 63):
            raise JobError("priority must be a signed 64-bit integer")
        self._validate_gpu(gpu_request)
        try:
            json_safe = json.dumps(payload, allow_nan=False)
            payload = json.loads(json_safe)
        except (ValueError, TypeError) as exc:
            raise JobError("payload must be valid JSON") from exc
        with self._lock:
            if self._closed or self._closing or self._stop.is_set():
                raise JobError("supervisor is stopped", 503)
            return self.store.create(kind, payload, priority, gpu_request)

    @staticmethod
    def _validate_gpu(request) -> None:
        if request is None:
            return
        if not isinstance(request, dict) or not request.keys() <= {
            "count", "vram_gb", "prefer", "exclusive", "allow_mixed"
        }:
            raise JobError("invalid gpu_request")
        count = request.get("count")
        memory = request.get("vram_gb")
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise JobError("gpu_request.count must be a positive integer")
        if (isinstance(memory, bool) or not isinstance(memory, (int, float))
                or not math.isfinite(memory) or memory <= 0):
            raise JobError("gpu_request.vram_gb must be a positive finite number")
        prefer = request.get("prefer", "any")
        if not isinstance(prefer, str) or prefer not in {"any", "homogeneous", "ti", "3090-ti", "3090"}:
            raise JobError("invalid gpu_request.prefer")
        for flag in ("exclusive", "allow_mixed"):
            if flag in request and not isinstance(request[flag], bool):
                raise JobError(f"gpu_request.{flag} must be true or false")

    def _spawn(self, row: dict, env: dict) -> subprocess.Popen:
        return subprocess.Popen(
            [*pipeline_command(), row["kind"], "--job", row["id"]],
            env=env, cwd=repo_root() / "pipeline", start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )

    def start(self) -> None:
        with self._lock:
            if self._thread is None:
                self._thread = threading.Thread(target=self._loop, name="pipeline-jobs", daemon=True)
                self._thread.start()

    def _loop(self) -> None:
        while not self._stop.wait(0.1):
            try:
                self.tick()
            except Exception:  # noqa: BLE001 — fail closed; refuse new jobs after a scheduler fault
                self._stop.set()
                _LOG.exception("Pipeline scheduler stopped; restart after checking its workers")
                return

    def tick(self) -> None:
        with self._lock:
            if self._closed:
                return
            for job_id, (pgid, since) in list(self._orphans.items()):
                if not _group_alive(pgid):
                    self._forget(job_id)
                    del self._orphans[job_id]
                elif time.monotonic() - since >= self.cancel_grace:
                    _signal_group(pgid, signal.SIGKILL)
            for job_id, running in list(self._running.items()):
                code = running.process.poll()
                if running.cancel_at is not None and time.monotonic() - running.cancel_at >= self.cancel_grace:
                    _signal_group(running.process.pid, signal.SIGKILL)
                if running.drain is not None and running.drain.progress != running.progress:
                    running.progress = running.drain.progress
                    self.store.update(job_id, progress=running.progress[0], status_text=running.progress[1])
                if code is None or _group_alive(running.process.pid):
                    continue
                error = None if code == 0 else f"worker exited with status {code}"
                result = None
                if running.drain is not None:
                    running.drain.finish()
                    line = running.drain.result_line()
                    if code == 0 and line is not None:
                        result = line["result"] if "result" in line else line
                    elif code != 0:
                        detail = line.get("error") if line else None
                        detail = detail if isinstance(detail, str) and detail else running.drain.stderr_tail()
                        if detail:
                            error = detail[-ERROR_KEEP:]
                if running.lease:
                    try:
                        self.broker.call("process_exited", lease_id=running.lease["lease_id"])
                        self.broker.call("release", lease_id=running.lease["lease_id"])
                    except BrokerError as exc:
                        error = str(exc)
                state = "cancelled" if running.cancel_at is not None else ("failed" if error else "succeeded")
                fields = {"result": result} if result is not None and state == "succeeded" else {}
                if state == "succeeded":
                    fields["progress"] = 1.0
                self.store.update(job_id, state=state, finished=timestamp(), error=error, **fields)
                self._forget(job_id)
                del self._running[job_id]
            stale_cards = self._mark_stale_leases()
            if self._closing:
                return
            cpu_running = sum(r.lease is None for r in self._running.values())
            for row in self.store.list("queued", limit=None):
                request = row["gpu_request"]
                if (request is None and cpu_running >= self.cpu_job_cap) or self._orphans:
                    continue
                lease = None
                if request is not None:
                    try:
                        lease = self.broker.call("request", spec={**request, "job_id": row["id"]})
                    except BrokerError as exc:
                        # The job stays queued; record why once, not on every tick.
                        if row["error"] != str(exc):
                            self.store.update(row["id"], error=str(exc))
                        continue
                    held = set(lease.get("device_ids") or ())
                    if held & stale_cards:
                        try:
                            self.broker.call("process_exited", lease_id=lease["lease_id"])
                            self.broker.call("release", lease_id=lease["lease_id"])
                        except BrokerError:
                            pass
                        error = "stale lease still holds cards"
                        if row["error"] != error:
                            self.store.update(row["id"], error=error)
                        continue
                token = secrets.token_urlsafe(32)
                env = worker_environment(
                    self.store.path, job_token=token, control_url=self.control_url,
                )
                # CPU workers cannot silently allocate a GPU outside the pool.
                env["CUDA_VISIBLE_DEVICES"] = lease["cuda_visible_devices"] if lease else ""
                self.store.update(row["id"], state="running", started=timestamp(), error=None,
                                  gpu_lease=lease)
                token_hash = hash_job_token(token)
                with self.store.connect() as db:
                    db.execute(
                        "INSERT OR REPLACE INTO worker_processes "
                        "(job_id, pid, identity, token_hash) VALUES (?, 0, NULL, ?)",
                        (row["id"], token_hash),
                    )
                try:
                    process = self.worker_factory(self.store.get(row["id"]), env)
                except OSError:
                    error = "worker could not be started"
                    if lease:
                        try:
                            self.broker.call("process_exited", lease_id=lease["lease_id"])
                            self.broker.call("release", lease_id=lease["lease_id"])
                        except BrokerError:
                            error += "; GPU lease release unavailable"
                    self.store.update(row["id"], state="failed", finished=timestamp(), error=error)
                    self._forget(row["id"])
                    continue
                self._running[row["id"]] = Running(
                    process, lease,
                    drain=_Drain(process) if getattr(process, "stdout", None) or getattr(process, "stderr", None) else None,
                )
                info = _process_info(process.pid)
                with self.store.connect() as db:
                    db.execute(
                        "UPDATE worker_processes SET pid=?, identity=? WHERE job_id=?",
                        (process.pid, info[2] if info else None, row["id"]),
                    )
                if lease is None:
                    cpu_running += 1

    def _mark_stale_leases(self) -> set[str]:
        if not any(running.lease for running in self._running.values()):
            return set()
        try:
            snapshot = self.broker.call("snapshot")
        except BrokerError:
            return set()
        cards: set[str] = set()
        for lease in snapshot.get("leases") or ():
            if lease.get("state") != "stale":
                continue
            cards.update(lease.get("device_ids") or ())
            job_id = lease.get("job_id")
            if not job_id:
                continue
            try:
                row = self.store.get(job_id)
            except JobError:
                continue
            if not row["suspect"]:
                self.store.update(job_id, suspect=True)
        return cards

    def check_job_token(self, job_id: str, token: str) -> bool:
        return token_matches(token, self.store.worker_token_hash(job_id))

    def heartbeat(self, job_id: str) -> dict:
        """Forward a worker heartbeat; process existence alone is not a heartbeat."""
        with self._lock:
            running = self._running.get(job_id)
            if running is None:
                raise JobError("job is not running", 409)
            if running.lease is None:
                return {"ok": True, "lease": None}
            result = self.broker.call("heartbeat", lease_id=running.lease["lease_id"])
            if self.store.get(job_id)["suspect"]:
                self.store.update(job_id, suspect=False)
            return result

    def cancel(self, job_id: str) -> dict:
        with self._lock:
            row = self.store.get(job_id)
            if row["state"] in TERMINAL:
                return row
            running = self._running.get(job_id)
            if running is None:
                self.store.update(job_id, state="cancelled", finished=timestamp())
            elif running.cancel_at is None:
                running.cancel_at = time.monotonic()
                self.store.update(job_id, state="cancelling")
                _signal_group(running.process.pid, signal.SIGTERM)
            return self.store.get(job_id)

    def close(self) -> None:
        with self._lock:
            self._closing = True
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
        with self._lock:
            if self._closed:
                return
            self._closing = True
            for job_id in list(self._running):
                self.cancel(job_id)
            deadline = time.monotonic() + self.cancel_grace + 2
            while (self._running or self._orphans) and time.monotonic() < deadline:
                self.tick()
                time.sleep(0.02)
            # Unreaped groups keep their worker_processes rows for restart recovery.
            self.broker.close()
            self._closed = True
            self._file_lock.close()
