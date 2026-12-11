"""Seam to the provider bridges (``crates/hub/src/bridge/<harness>.rs`` and ``bridge/channels/*``).

The harness core (start, inject, relaunch, stop, presence) calls these per-harness functions. Three
kinds sit here:

- Ported in this lane (``discovery``): ``default_leader_socket``, ``latest_gemini_session_id``.
- Adapters to P8 part 2 (``src.agents.claude_channel``): the Claude Channel and Grok leader
  functions. Each imports its owner when called, builds a ``Channel`` per call (so the environment
  of the moment applies) with ``list_process_lines`` wired to P16's ``proc_process_lines`` and its
  spawn tracked by ``processes`` (a terminal window is kept open at shutdown, a daemon stopped), and turns the owner's shapes into the ones below
  (``(ch, ws)`` to ``(ws)``, dataclasses to dicts). An owner module that is not there yet answers
  ``NotPorted``.
- Stubs: the rest. They answer ``JobError("not ported yet: <rust name>", 501)`` until a lane
  ports them; a lane wires its port by assigning it here
  (``bridges.latest_kimi_session_id = kimi.latest_session_id``). Tests patch them with
  ``mock.patch.object``.

Callers look the functions up on this module at call time. The core never turns a 501 into a
"not live" or "no session" answer.

Errors. ``require`` runs before the first kill and raises ``NotPorted`` for a stub, and for an
adapter whose owner (or a seam the owner needs) is missing, so a 501 never follows a kill. A wired
bridge raises its own errors: the core folds them where Rust does (``unwrap_or(false)``,
``.ok()?``, ``if let Ok``) through ``fold``, and lets them through where Rust uses ``?``. ``fold``
never folds a 501 (``NotPorted``, or another lane's plain ``JobError`` 501 for its own unported
seam). Functions marked "never fails" cannot fail in Rust (they return a value or an Option), so
a port should not raise; if one does, the error is the answer.

| Function | Returns | An error is |
| --- | --- | --- |
| ``active_claude_session(ws)`` | ``{"session_id", "pid"}`` of the live interactive Claude in ``ws``, or None | folded to None |
| ``is_channel_session_live(ws)`` | bool | folded to False |
| ``channel_bridge_pids(ws)`` | list of pids | folded to no pids |
| ``launch_claude_channel_session(hub, ws)`` | the terminal pid | the answer (Rust ``?``) |
| ``grok_leader_status(ws)`` | ``GrokConnectResult`` dict (``leader_live``, ``live_standalone``, ...) | never fails |
| ``active_grok_session_for(ws)`` | ``{"session_id", "pid", "cwd", "opened_at"}`` or None | never fails |
| ``default_leader_socket()`` | path string | never fails |
| ``kill_managed_agy_process(pid)`` | bool | never fails |
| ``latest_<harness>_session_id(ws)`` | id or None | never fails |
| ``latest_vibe_session_id_from(root, ws, limit)``, ``vibe_logs_root()`` | id or None; a path | never fails |
| ``deliver_<harness>_task(hub, request)`` | ``HarnessInjectResult`` dict | the answer |
| ``start_<harness>_managed_harness(hub, ws, prompt)`` | ``(HarnessStartResult, registration)`` | the answer |
"""

from __future__ import annotations

import importlib
import os
import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, is_dataclass
from types import ModuleType

from src.agents.harness import discovery, processes
from src.shared.errors import JobError


class NotPorted(JobError):
    """A bridge function no lane has ported yet: 501 ``not ported yet: <rust name>``."""

    def __init__(self, name: str) -> None:
        super().__init__(f"not ported yet: {name}", 501)


def is_not_ported(err: BaseException) -> bool:
    """A 501 from any lane's unported seam (``NotPorted`` or a plain ``JobError`` 501)."""
    return isinstance(err, JobError) and err.status == 501


# Each stub, kept alive here, to the Rust name it stands for. Keyed by the object, not its id: a
# stub replaced by a port is freed otherwise, and a new function could reuse its id.
_STUBS: dict[Callable[..., object], str] = {}
# Each adapter to its probe: raises ``NotPorted`` when the owner, or a seam it needs, is missing.
_ADAPTERS: dict[Callable[..., object], Callable[[], object]] = {}


def _not_ported(name: str) -> Callable[..., object]:
    def missing(*args: object, **kwargs: object) -> object:
        raise NotPorted(name)

    missing.__name__ = name
    missing.__qualname__ = name
    _STUBS[missing] = name
    return missing


# ------------------------------------------------------------------ adapters to other lanes' ports

CHANNEL_CONTEXT = "src.agents.claude_channel.context"
CHANNEL_GROK = "src.agents.claude_channel.grok"
CHANNEL_SESSIONS = "src.agents.claude_channel.sessions"
CHANNEL_TERMINAL = "src.agents.claude_channel.terminal"
CAPTURE_CONTEXT = "src.agents.harness.capture.context"
CAPTURE_SEAMS = "src.agents.harness.capture.seams"
PROCESS_LINES = ("src.agents.workspace.processes", "proc_process_lines")  # lane P16


def _module(path: str, name: str) -> ModuleType:
    """Import an owner's module, or ``NotPorted(name)`` when it is not there. A missing module
    inside an owner that is there is a real error and is raised as is."""
    try:
        return importlib.import_module(path)
    except ModuleNotFoundError as err:
        if err.name is None or not (path == err.name or path.startswith(f"{err.name}.")):
            raise
        raise NotPorted(name) from None


def _attr(path: str, attr: str, name: str) -> Callable[..., object]:
    func = getattr(_module(path, name), attr, None)
    if func is None:
        raise NotPorted(name)
    return func


def list_process_lines() -> list[tuple[int, str]]:
    """``hub::proc::list_process_lines``, through its owner (P16)."""
    return _attr(*PROCESS_LINES, "list_process_lines")()  # type: ignore[return-value]


def is_terminal_window(argv: Sequence[str]) -> bool:
    """True when ``argv`` opens a terminal emulator (the Claude Channel terminal), not a daemon
    (the Grok leader). Part 2 has one ``spawn`` for both, so the program name tells them apart."""
    from src.agents.harness.relaunch import TERMINAL_CANDIDATES  # relaunch imports this module

    return bool(argv) and os.path.basename(argv[0]) in TERMINAL_CANDIDATES


def _tracked_spawn(argv: Sequence[str], cwd: str | None, env: Mapping[str, str]) -> int:
    """Part 2's detached spawn, tracked by ``processes``. A daemon is stopped with the server, as
    every background process control starts is; a terminal window is kept open (Cross,
    2026-12-11)."""
    popen = subprocess.Popen(list(argv), cwd=cwd, env=dict(env), stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    terminal = is_terminal_window(argv)
    processes.track(popen, "terminal" if terminal else "daemon", keep=terminal)
    return popen.pid


def channel(name: str) -> object:
    """A fresh part 2 ``Channel`` with this lane's wiring, or ``NotPorted(name)``."""
    context = _module(CHANNEL_CONTEXT, name)
    capture = _module(CAPTURE_CONTEXT, name)
    seams = _module(CAPTURE_SEAMS, name)
    wired = seams.Seams(list_process_lines=list_process_lines)
    return context.Channel(capture=capture.Capture(seams=wired), spawn=_tracked_spawn)


def _plain(value: object) -> object:
    """A part 2 dataclass as the dict this seam returns."""
    return asdict(value) if is_dataclass(value) and not isinstance(value, type) else value


def _adapter(probe: Callable[[], object]) -> Callable[[Callable[..., object]], Callable[..., object]]:
    def register(func: Callable[..., object]) -> Callable[..., object]:
        _ADAPTERS[func] = probe
        return func

    return register


def _needs(name: str, *modules: str, process_lines: bool = False) -> Callable[[], object]:
    """A probe for the owner modules named by these constants, read when it runs."""

    def probe() -> None:
        for constant in modules:
            _module(globals()[constant], name)
        channel(name)
        if process_lines:
            _attr(*PROCESS_LINES, "list_process_lines")

    return probe


# Claude (bridge/claude.rs, bridge/channels/claude/terminal.rs)
@_adapter(_needs("list_active_claude_sessions", "CHANNEL_SESSIONS"))
def active_claude_session(workspace: str) -> dict | None:
    sessions = _module(CHANNEL_SESSIONS, "list_active_claude_sessions")
    ch = channel("list_active_claude_sessions")
    found = sessions.find_active_claude_session(sessions.list_active_claude_sessions(ch.deps), workspace)
    return None if found is None else {"session_id": found.session_id, "pid": found.pid}


@_adapter(_needs("is_channel_session_live", "CHANNEL_TERMINAL", process_lines=True))
def is_channel_session_live(workspace: str) -> bool:
    terminal = _module(CHANNEL_TERMINAL, "is_channel_session_live")
    return bool(terminal.is_channel_session_live(channel("is_channel_session_live"), workspace))


@_adapter(_needs("channel_bridge_pids", "CHANNEL_TERMINAL", process_lines=True))
def channel_bridge_pids(workspace: str) -> list[int]:
    terminal = _module(CHANNEL_TERMINAL, "channel_bridge_pids")
    return list(terminal.channel_bridge_pids(channel("channel_bridge_pids"), workspace))


@_adapter(_needs("launch_claude_channel_session", "CHANNEL_TERMINAL"))
def launch_claude_channel_session(hub: object, workspace: str) -> int:
    terminal = _module(CHANNEL_TERMINAL, "launch_claude_channel_session")
    return terminal.launch_claude_channel_session(hub, channel("launch_claude_channel_session"), workspace)


# Grok (bridge/grok.rs, bridge/channels/grok/leader.rs)
@_adapter(_needs("grok_leader_status", "CHANNEL_GROK"))
def grok_leader_status(workspace: str | None) -> dict:
    grok = _module(CHANNEL_GROK, "grok_leader_status")
    status = dict(grok.grok_leader_status(channel("grok_leader_status"), workspace))
    status["live_standalone"] = _plain(status.get("live_standalone"))
    return status


@_adapter(_needs("active_grok_session_for", "CHANNEL_GROK"))
def active_grok_session_for(workspace: str) -> dict | None:
    grok = _module(CHANNEL_GROK, "active_grok_session_for")
    return _plain(grok.active_grok_session_for(channel("active_grok_session_for"), workspace))  # type: ignore[return-value]


@_adapter(_needs("latest_grok_session_id", "CHANNEL_GROK"))
def latest_grok_session_id(workspace: str) -> str | None:
    grok = _module(CHANNEL_GROK, "latest_grok_session_id")
    return grok.latest_grok_session_id(channel("latest_grok_session_id"), workspace)


default_leader_socket = discovery.default_leader_socket

# Gemini (bridge/channels/gemini/relaunch.rs)
kill_managed_agy_process = _not_ported("kill_managed_agy_process")

# Session discovery, one per harness (relaunch::latest_session_id's branches)
latest_codex_thread_id = _not_ported("latest_codex_thread_id")
latest_gemini_session_id = discovery.latest_gemini_session_id
latest_muse_session_id = _not_ported("latest_muse_session_id")
latest_cursor_session_id = _not_ported("latest_cursor_session_id")
latest_vibe_session_id = _not_ported("latest_vibe_session_id")
latest_qwen_session_id = _not_ported("latest_qwen_session_id")
latest_kimi_session_id = _not_ported("latest_kimi_session_id")
latest_hermes_session_id = _not_ported("latest_hermes_session_id")
latest_vibe_session_id_from = _not_ported("latest_vibe_session_id_from")
vibe_logs_root = _not_ported("vibe_logs_root")

# Task delivery to a live session (inject with is_task and not is_wake)
deliver_grok_task = _not_ported("deliver_grok_task")
deliver_muse_task = _not_ported("deliver_muse_task")
deliver_gemini_task = _not_ported("deliver_gemini_task")
deliver_claude_task = _not_ported("deliver_claude_task")
deliver_codex_task = _not_ported("deliver_codex_task")
deliver_cursor_task = _not_ported("deliver_cursor_task")
deliver_vibe_task = _not_ported("deliver_vibe_task")
deliver_qwen_task = _not_ported("deliver_qwen_task")
deliver_kimi_task = _not_ported("deliver_kimi_task")
deliver_hermes_task = _not_ported("deliver_hermes_task")

# Managed starts with a provider-assigned session id
start_cursor_managed_harness = _not_ported("start_cursor_managed_harness")
start_gemini_managed_harness = _not_ported("start_gemini_managed_harness")
start_kimi_managed_harness = _not_ported("start_kimi_managed_harness")
start_hermes_managed_harness = _not_ported("start_hermes_managed_harness")

# Harness id -> the name of its discovery or delivery function above.
LATEST_SESSION = {
    "grok": "latest_grok_session_id", "chat": "latest_codex_thread_id", "gemini": "latest_gemini_session_id",
    "muse": "latest_muse_session_id", "cursor": "latest_cursor_session_id", "vibe": "latest_vibe_session_id",
    "qwen": "latest_qwen_session_id", "kimi": "latest_kimi_session_id", "hermes": "latest_hermes_session_id",
}
DELIVER_TASK = {
    "grok": "deliver_grok_task", "muse": "deliver_muse_task", "gemini": "deliver_gemini_task",
    "claude": "deliver_claude_task", "chat": "deliver_codex_task", "cursor": "deliver_cursor_task",
    "vibe": "deliver_vibe_task", "qwen": "deliver_qwen_task", "kimi": "deliver_kimi_task",
    "hermes": "deliver_hermes_task",
}
START_MANAGED = {
    "cursor": "start_cursor_managed_harness", "gemini": "start_gemini_managed_harness",
    "kimi": "start_kimi_managed_harness", "hermes": "start_hermes_managed_harness",
}


def call(name: str, *args: object) -> object:
    """Call the bridge function ``name`` as currently wired."""
    return globals()[name](*args)


def require(*names: str) -> None:
    """Raise ``NotPorted`` if any of these functions is still unported, or is an adapter whose
    owner is missing. Callers run it before the first kill, so an unported bridge refuses the
    request without side effects."""
    for name in names:
        func = globals()[name]
        rust_name = _STUBS.get(func)
        if rust_name is not None:
            raise NotPorted(rust_name)
        probe = _ADAPTERS.get(func)
        if probe is not None:
            probe()


def fold(name: str, default: object, *args: object) -> object:
    """Rust's ``unwrap_or(default)`` / ``.ok()?`` / ``if let Ok``: any error becomes ``default``,
    except a 501 for an unported function (here or in the owner's own seams), which still answers."""
    try:
        return globals()[name](*args)
    except Exception as err:  # noqa: BLE001  (Rust folds every error here)
        if is_not_ported(err):
            raise
        return default
