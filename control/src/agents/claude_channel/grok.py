"""Grok leader status and connect (``bridge/grok.rs``, ``bridge/channels/grok/leader.rs``).

Hub delivery into Grok needs its leader socket (``$GROK_LEADER_SOCKET`` or
``<grok home>/leader.sock``). Connect starts ``grok agent leader`` when the socket is missing,
opens a ``grok --leader`` TUI in a terminal when needed, and registers the session.
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass

from src.agents.claude_channel.context import Channel
from src.agents.claude_channel.terminal import launch_in_terminal
from src.agents.harness.capture import files
from src.agents.harness.capture.dirnames import grok_dir_name
from src.agents.harness.capture.seams import require
from src.agents.providers import values as v
from src.agents.store.errors import invalid
from src.agents.store.hub import Hub
from src.shared.errors import JobError

LEADER_WAIT = 8.0
LEADER_POLL = 0.1
SESSION_WAIT = 3.0
SESSION_POLL = 0.2


@dataclass(frozen=True)
class ActiveGrokSession:
    session_id: str
    pid: int
    cwd: str
    opened_at: str | None = None


def parse_active_grok_sessions(raw: str) -> list[ActiveGrokSession]:
    """``active_sessions.json``: a typed array; anything malformed means no sessions."""
    try:
        rows = v.loads(raw)
    except ValueError:
        return []
    if not isinstance(rows, list):
        return []
    sessions = []
    for row in rows:
        if not isinstance(row, dict):
            return []
        session_id, cwd, opened_at = row.get("session_id"), row.get("cwd"), row.get("opened_at")
        pid = v.u32_of(row.get("pid")) if v.is_int(row.get("pid")) else None
        if not isinstance(session_id, str) or not isinstance(cwd, str) or pid is None:
            return []
        if opened_at is not None and not isinstance(opened_at, str):
            return []
        sessions.append(ActiveGrokSession(session_id, pid, cwd, opened_at))
    return sessions


def list_active_grok_sessions(ch: Channel) -> list[ActiveGrokSession]:
    try:
        with open(os.path.join(ch.capture.grok_home(), "active_sessions.json"), "rb") as handle:
            raw = handle.read().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    return parse_active_grok_sessions(raw)


def active_grok_session_for(ch: Channel, workspace: str) -> ActiveGrokSession | None:
    wanted = files.canonicalize(workspace)
    for row in list_active_grok_sessions(ch):
        if row.cwd == wanted or (_canonical_or_none(row.cwd) == wanted):
            return row
    return None


def _canonical_or_none(path: str) -> str | None:
    try:
        return os.path.realpath(path, strict=True) if path else None
    except (OSError, ValueError):
        return None


def latest_grok_session_id(ch: Channel, workspace: str) -> str | None:
    """The live session for the workspace, else its newest ``chat_history.jsonl`` directory."""
    active = active_grok_session_for(ch, workspace)
    if active is not None:
        return active.session_id
    root = os.path.join(ch.capture.grok_home(), "sessions", grok_dir_name(workspace))

    def candidates():
        for directory in files.entries(root):
            if not files.is_dir(directory):
                continue
            stamp = files.mtime(os.path.join(directory, "chat_history.jsonl"))
            name = files.file_name(directory)
            if stamp is not None and name is not None:
                yield stamp, files.lossy(name)

    return files.newest(candidates())


def grok_leader_daemon_args(socket: str) -> list[str]:
    return ["agent", "leader", "--no-exit-on-disconnect", "--relay-on-demand", "--leader-socket", socket]


def grok_leader_tui_args(ch: Channel, workspace: str, resume_id: str | None) -> list[str]:
    args = ["--leader", "--no-alt-screen", "--minimal", "--cwd", workspace,
            "--leader-socket", ch.capture.grok_leader_socket()]
    if resume_id is not None:
        args += ["--resume", resume_id]
    return args


def missing_leader_detail(socket: str) -> str:
    return (f"no leader socket at {socket} — start Grok with --leader (or [cli] use_leader = true) "
            "to enable Hub delivery. Task stays queued.")


def _result(socket: str, live: bool, started_leader: bool, started_terminal: bool, session_id: str | None,
            standalone: ActiveGrokSession | None, detail: str) -> dict:
    return {"leader_socket": socket, "leader_live": live, "started_leader": started_leader,
            "started_terminal": started_terminal, "session_id": session_id,
            "live_standalone": asdict(standalone) if standalone is not None else None, "detail": detail}


def grok_leader_status(ch: Channel, workspace: str | None) -> dict:
    socket = ch.capture.grok_leader_socket()
    live = active_grok_session_for(ch, workspace) if workspace is not None else None
    session_id = latest_grok_session_id(ch, workspace) if workspace is not None else None
    live_now = os.path.exists(socket)
    detail = f"leader socket ready at {socket}" if live_now else missing_leader_detail(socket)
    return _result(socket, live_now, False, False, session_id, live, detail)


def _wait_until(ch: Channel, timeout: float, step: float, probe):  # noqa: ANN001, ANN202
    deadline = ch.monotonic() + timeout
    while True:
        found = probe()
        if found:
            return found
        if ch.monotonic() >= deadline:
            return None
        ch.sleep(step)


def connect_grok_leader_session(hub: Hub, ch: Channel, workspace: str, resume: bool) -> dict:
    if not workspace.startswith("/"):
        raise invalid("Grok leader connect requires an absolute workspace")
    # Not in Rust: refuse before starting a daemon or a terminal we could not register.
    require(ch.seams, "register_harness_session", "register_managed_harness_session")
    workspace = files.canonicalize(workspace)
    socket = ch.capture.grok_leader_socket()
    live = active_grok_session_for(ch, workspace)
    started_leader = started_terminal = False
    leader_pid = live.pid if live is not None else None

    if not os.path.exists(socket):
        try:
            pid = ch.spawn(["grok", *grok_leader_daemon_args(socket)], None, ch.deps.env)
        except OSError as err:
            raise invalid(f"could not start `grok agent leader`: {v.io_error_text(err)}") from err
        if not _wait_until(ch, LEADER_WAIT, LEADER_POLL, lambda: os.path.exists(socket)):
            raise invalid(missing_leader_detail(socket))
        started_leader, leader_pid = True, pid

    resume_id = None
    if resume:
        resume_id = live.session_id if live is not None else latest_grok_session_id(ch, workspace)

    if started_leader or live is None:
        try:
            launch_in_terminal(ch, workspace, ["grok", *grok_leader_tui_args(ch, workspace, resume_id)])
        except JobError as err:  # Rust: `.map_err(HubError::Invalid)`
            raise invalid(str(err)) from err
        started_terminal = True

    session_id = resume_id
    if session_id is None:
        session_id = _wait_until(ch, SESSION_WAIT, SESSION_POLL, lambda: latest_grok_session_id(ch, workspace))

    key = files.lossy(workspace)
    if session_id is not None and leader_pid is not None:
        ch.seams.register_managed_harness_session(hub, "grok", key, session_id, leader_pid)
    elif session_id is not None:
        ch.seams.register_harness_session(hub, "grok", key, session_id, socket)

    if not os.path.exists(socket):
        detail = missing_leader_detail(socket)
    elif started_terminal and resume_id is not None:
        detail = (f"Leader is up at {socket}. Opened a --leader TUI resuming {resume_id}. Close any standalone "
                  "Grok window for this workspace so only the leader-mode session is live.")
    elif started_terminal:
        detail = f"Leader is up at {socket}. Opened a new `grok --leader` TUI in this workspace."
    else:
        detail = (f"Leader socket already live at {socket}. Hub will inject into session "
                  f"{session_id if session_id is not None else '(pending)'}.")
    return _result(socket, os.path.exists(socket), started_leader, started_terminal, session_id, live, detail)
