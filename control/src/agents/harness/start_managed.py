"""Start a managed Hermes or Kimi session (``start_hermes_managed_harness`` and
``start_kimi_managed_harness`` of ``crates/hub/src/bridge/{hermes,kimi}.rs``, lane WIRE-SEAMS).

Both CLIs make their own session id, so the start runs one headless turn, waits for it, reads the
id back (Hermes from the newest ``--usage-file`` report written after the start, Kimi from the
newest session of the workspace) and registers it ``ready`` with no pid: the one-shot has exited,
and a dead pid would grey the presence dot. A prior managed pid for the workspace is killed first.
Errors are ``JobError`` with Rust's ``String`` texts. ``runner`` is the injection point tests use
to avoid a CLI. ``seam_wiring`` installs the two functions behind ``bridges``.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable

from src.agents.harness import deliver_managed, hermes_spawn, managed, session_discovery
from src.agents.harness.deliver_managed import WorkerError
from src.agents.serde_json import loads_bytes
from src.agents.store import harness_sessions as hs
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub
from src.agents.store.text import is_absolute
from src.shared.errors import JobError

Runner = Callable[[str, str], "int | None"]


def latest_usage_session_id(since_ns: int) -> str | None:
    """``session_id`` of the newest ``--usage-file`` report modified at or after ``since_ns``."""
    directory = hermes_spawn.hermes_usage_dir()
    try:
        entries = list(os.scandir(directory))
    except OSError:
        return None
    newest: tuple[int, str] | None = None
    for entry in entries:
        if not entry.name.endswith(".json") or entry.name == ".json":
            continue
        try:
            modified = entry.stat().st_mtime_ns
        except OSError:
            return None  # `.ok()?` in Rust
        if modified < since_ns:
            continue
        if newest is None or modified > newest[0]:
            newest = (modified, entry.path)
    if newest is None:
        return None
    try:
        with open(newest[1], "rb") as handle:
            report = loads_bytes(handle.read())
    except (OSError, ValueError):
        return None
    ident = report.get("session_id") if isinstance(report, dict) else None
    return hermes_spawn.hermes_disk_session_id(ident) if isinstance(ident, str) else None


def run_start_worker(harness: str, workspace: str, prompt: str) -> int | None:
    """One fresh turn (no session id), waited for; the worker's pid."""
    return deliver_managed.run_worker(deliver_managed.SPECS[harness], workspace, prompt, None, None, None)  # type: ignore[arg-type]


def _start(hub: Hub, harness: str, workspace: str, prompt: str, runner: Runner | None,
           find: Callable[[str, int], str | None], missing: str, detail: str) -> tuple[dict, dict]:
    if not is_absolute(workspace):
        raise JobError("workspace must be an absolute path")
    workspace = managed.canonical(workspace)
    managed.kill_prior_managed_pid(hub, harness, workspace)
    started_ns = time.time_ns()
    try:
        pid = (runner or (lambda ws, text: run_start_worker(harness, ws, text)))(workspace, prompt)
    except WorkerError as err:
        raise JobError(str(err)) from None
    disk_id = find(workspace, started_ns)
    if disk_id is None:
        raise JobError(missing)
    try:
        registration = hs.register_managed_harness_session_with_state(hub, harness, workspace, disk_id, None, "ready")
    except StoreError as err:
        raise managed._fail(err) from None  # noqa: SLF001
    return {"harness": harness, "pid": pid if harness == "kimi" else None, "status": "started",
            "detail": detail.format(id=disk_id)}, registration


def start_hermes_managed_harness(hub: Hub, workspace: str, prompt: str, runner: Runner | None = None) -> tuple[dict, dict]:
    return _start(hub, "hermes", workspace, prompt, runner, lambda _ws, since: latest_usage_session_id(since),
                  "hermes started but no usage report was found; managed session not registered",
                  "managed Hermes session {id} ready")


def start_kimi_managed_harness(hub: Hub, workspace: str, prompt: str, runner: Runner | None = None) -> tuple[dict, dict]:
    return _start(hub, "kimi", workspace, prompt, runner, lambda ws, _since: session_discovery.latest_kimi_session_id(ws),
                  "kimi started but no matching session was found; managed session not registered",
                  "Kimi managed session started (session {id})")


NAMES = ("start_hermes_managed_harness", "start_kimi_managed_harness")
