"""Deliver a task into a managed Vibe, Qwen, Muse, Hermes or Kimi session (``deliver_<name>_task_with``
and ``run_<name>_worker`` of ``crates/hub/src/bridge/{vibe,qwen,muse,hermes,kimi}.rs``), and the Claude
delivery (``bridge/claude.rs``), lane WIRE-SEAMS.

The five bridges are one function with different spellings, so they share this one: run the CLI
headlessly against the registered managed session while holding its single-writer lease. A success
releases the lease to ``ready``, which arms the capture poller, and acks the message; a failure
releases it back to ``queued`` and the task stays queued. An observed external TUI stays
capture-only. Stdout is not kept: the CLI's own transcript is the capture source of truth, so
recording stdout would double-capture under other content hashes.

Hermes and Kimi differ in their error words (``<name> task worker exited with status exit status:
1``), and Kimi prefixes the body with its per-task ``/swarm`` or ``/goal`` mode. Claude never
delivers: it answers ``unavailable`` and says why.

``seam_wiring`` installs ``deliver_<name>_task`` behind ``bridges.deliver_*_task``; ``runner`` is the
injection point tests use to avoid a CLI.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass

from src.agents.harness import bridges, hermes_spawn, ids, kimi_spawn, processes, qwen_spawn, spawn, vibe_spawn
from src.agents.llm.stream import exit_status_text
from src.agents.providers.values import io_error_text
from src.agents.settings.text import rust_debug
from src.agents.store import harness_sessions as hs
from src.agents.store import messages
from src.agents.store.errors import StoreError, invalid
from src.agents.store.hub import Hub
from src.agents.store.text import is_absolute, trim

Runner = Callable[[str, str, str, "str | None", "str | None"], "int | None"]
HINT_CHARS = 240


class WorkerError(Exception):
    """``Err(String)`` of a Rust worker: the text becomes ``<Name> worker failed: <text>``."""


@dataclass(frozen=True)
class Spec:
    harness: str  # the program, too
    label: str
    disk_id: Callable[[str], "str | None"]
    args: Callable[[str, str, str, "str | None", "str | None"], list[str]]
    cannot: str  # what a registered id that is not a UUID cannot be used for
    hint: bool = False  # the worker keeps stderr and ends its error with its last line (Qwen)
    # Hermes and Kimi word their worker errors differently from the other three.
    plain: bool = False
    prompt: Callable[[dict], tuple[str, str]] | None = None  # the body to run, and a note for the detail


KIMI_MODES = {"swarm": "/swarm", "goal": "/goal"}


def apply_kimi_task_mode(mode: str | None, body: str) -> str:
    """``apply_kimi_task_mode``: ``/swarm <body>`` or ``/goal <body>``; a body that already starts
    with ``/`` and a missing mode pass through unchanged."""
    if mode is None or trim(body).startswith("/") or mode not in KIMI_MODES:
        return body
    return f"{KIMI_MODES[mode]} {trim(body)}"


def _kimi_prompt(request: dict) -> tuple[str, str]:
    mode = request.get("kimi_mode")
    prompt = apply_kimi_task_mode(mode, request["body"])
    note = f" ({KIMI_MODES[mode]} prefix applied)" if mode in KIMI_MODES and prompt != request["body"] else ""
    return prompt, note


SPECS = {
    "vibe": Spec("vibe", "Vibe", vibe_spawn.vibe_disk_session_id, vibe_spawn.vibe_managed_spawn_args,
                 "resumed with `vibe --resume`"),
    "qwen": Spec("qwen", "Qwen", qwen_spawn.qwen_disk_session_id, qwen_spawn.qwen_resume_spawn_args,
                 "passed to `qwen --session-id`", hint=True),
    "muse": Spec("muse", "Muse", spawn.muse_disk_session_id, spawn.muse_managed_spawn_args,
                 "resumed with `muse exec --session-id`"),
    "hermes": Spec("hermes", "Hermes", hermes_spawn.hermes_disk_session_id, hermes_spawn.hermes_managed_spawn_args,
                   "resumed", plain=True),
    "kimi": Spec("kimi", "Kimi", kimi_spawn.kimi_disk_session_id, kimi_spawn.kimi_managed_spawn_args,
                 "resumed", plain=True, prompt=_kimi_prompt),
}


def _code(returncode: int | None) -> str:
    """Rust's ``{:?}`` of ``ExitStatus::code()``: ``Some(n)``, or ``None`` when a signal ended it."""
    return f"Some({returncode})" if returncode is not None and returncode >= 0 else "None"


def run_worker(spec: Spec, workspace: str, prompt: str, disk_uuid: str, model: str | None,
               effort: str | None) -> int | None:
    """One headless turn, waited for; the worker's pid, or ``WorkerError``."""
    try:
        args = spec.args(workspace, prompt, disk_uuid, model, effort)
    except StoreError as err:
        raise WorkerError(str(err) if spec.plain else f"invalid {spec.label} spawn args: {err}") from None
    try:
        child = processes.spawn_explicit_owned(ids.spawn_program(spec.harness), workspace, args)
    except OSError as err:
        what = f"{spec.harness} worker" if spec.plain else spec.harness
        raise WorkerError(f"failed to spawn {what}: {io_error_text(err)}") from None
    code = child.wait_exit(None)  # type: ignore[arg-type]
    if code == 0:
        return child.pid
    if spec.plain:
        raise WorkerError(f"{spec.harness} task worker exited with status {exit_status_text(code)}")
    tail = ""
    if spec.hint:
        child._drainer.join(1.0)  # noqa: SLF001 — the stderr reader may lag the exit
        lines = [line for line in child.stderr.decode("utf-8", "replace").splitlines() if line.strip()]
        tail = f" ({(lines[-1] if lines else '')[:HINT_CHARS]})"
    raise WorkerError(f"{spec.harness} exited with code {_code(code)}{tail}")


def _result(spec: Spec, status: str, detail: str, pid: int | None = None) -> dict:
    return {"harness": spec.harness, "pid": pid, "status": status, "detail": detail}


def deliver(spec: Spec, hub: Hub, request: dict, runner: Runner | None = None) -> dict:
    """``request`` is a ``HarnessInjectRequest`` (``workspace``, ``body``, ``message_id``, ``model``,
    ``effort``). ``request["session_id"]`` is the Hub work-session id, never the CLI's: it is not used."""
    label = spec.label
    if not trim(request["body"]):
        raise invalid("inject body must not be empty")
    if not is_absolute(request["workspace"]):
        raise invalid(f"{label} active-session delivery requires an absolute workspace")
    try:
        workspace = os.path.realpath(request["workspace"], strict=True)
    except (OSError, ValueError):
        workspace = request["workspace"]

    registration = hs.get_harness_session(hub, spec.harness, workspace)
    if registration is None or registration["mode"] != "managed":
        return _result(spec, "unavailable", f"{label} active-session delivery requires an app-owned managed "
                       "session. Register one with hub_register_managed_harness_session. Task stays queued.")
    registered = registration["disk_session_id"]
    disk_uuid = spec.disk_id(registered)
    if disk_uuid is None:
        why = "is invalid and cannot be resumed" if spec.plain else f"is not a UUID and cannot be {spec.cannot}"
        return _result(spec, "unavailable", f"registered {label} session id {rust_debug(registered)} {why}. "
                       "Task stays queued.")

    owner = f"{spec.harness}-worker:{request.get('message_id') or 'untracked'}"
    try:
        hs.acquire_harness_writer(hub, spec.harness, workspace, owner)
    except StoreError as err:
        return _result(spec, "queued", f"{label} managed worker in workspace {workspace} is busy; "
                       f"task stays queued for retry: {err}")

    prompt, note = spec.prompt(request) if spec.prompt is not None else (request["body"], "")
    run = runner or (lambda *a: run_worker(spec, *a))
    try:
        pid = run(workspace, prompt, disk_uuid, request.get("model"), request.get("effort"))
    except WorkerError as err:
        next_state, result = "queued", _result(spec, "errored", f"{label} worker failed: {err}")
    else:
        if request.get("message_id"):
            try:
                messages.set_message_status(hub, request["message_id"], "acked")
            except StoreError:
                pass  # `let _ =` in Rust
        next_state = "ready"
        result = _result(spec, "delivered", f"forwarded to managed {label} session {disk_uuid}{note}; the run's "
                         "transcript is captured on the next poll", pid)
    try:
        hs.release_harness_writer(hub, spec.harness, workspace, owner, next_state)
    except StoreError:
        pass  # `let _ =` in Rust
    return result


def deliver_vibe_task(hub: Hub, request: dict, runner: Runner | None = None) -> dict:
    return deliver(SPECS["vibe"], hub, request, runner)


def deliver_qwen_task(hub: Hub, request: dict, runner: Runner | None = None) -> dict:
    return deliver(SPECS["qwen"], hub, request, runner)


def deliver_muse_task(hub: Hub, request: dict, runner: Runner | None = None) -> dict:
    return deliver(SPECS["muse"], hub, request, runner)


def deliver_hermes_task(hub: Hub, request: dict, runner: Runner | None = None) -> dict:
    return deliver(SPECS["hermes"], hub, request, runner)


def deliver_kimi_task(hub: Hub, request: dict, runner: Runner | None = None) -> dict:
    return deliver(SPECS["kimi"], hub, request, runner)


def claude_control_socket_path(pid: int) -> str | None:
    """``$XDG_RUNTIME_DIR/cc-socks/<pid>.sock``, or None without a runtime directory."""
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
    return None if runtime_dir is None else os.path.join(runtime_dir, "cc-socks", f"{pid}.sock")


def deliver_claude_task(hub: Hub, request: dict) -> dict:
    """``deliver_claude_task``: never delivers. Claude's control socket speaks an undocumented
    protocol, so the task stays queued and the answer says whether a live session was found."""
    if not trim(request["body"]):
        raise invalid("inject body must not be empty")
    if not is_absolute(request["workspace"]):
        raise invalid("Claude active-session delivery requires an absolute workspace")
    try:
        workspace = os.path.realpath(request["workspace"], strict=True)
    except (OSError, ValueError):
        workspace = request["workspace"]

    def unavailable(detail: str) -> dict:
        return {"harness": "claude", "pid": None, "status": "unavailable", "detail": detail}

    registration = hs.get_harness_session(hub, "claude", workspace)
    live = bridges.fold("active_claude_session", None, workspace)  # `list_sessions().ok()`
    pid = None if live is None else live.get("pid")
    if pid is None:
        hint = " (a prior registration exists but no live session currently matches it)" if registration else ""
        return unavailable(f"no active Claude Code session found for {workspace} via `claude agents --json`"
                           f"{hint}. Task stays queued.")
    socket = claude_control_socket_path(pid)
    if socket is not None and os.path.exists(socket):
        return unavailable(f"registered Claude Code session (pid {pid}) has a live control socket at {socket} "
                           "\u2014 its wire protocol is undocumented Claude Code internals, so automated delivery is "
                           "not attempted. Task stays queued; deliver it in that session manually.")
    return unavailable(f"registered Claude Code session (pid {pid}) has no reachable control socket. "
                       "Task stays queued.")


NAMES = ("deliver_vibe_task", "deliver_qwen_task", "deliver_muse_task", "deliver_hermes_task",
         "deliver_kimi_task", "deliver_claude_task")
