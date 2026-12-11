"""Live Claude Code sessions from ``claude agents --json`` (``bridge/claude.rs``).

Only discovery is ported: the list and the per-workspace match. Delivery into a live
session stays unavailable in Rust too.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.agents.harness.capture import files
from src.agents.providers import values as v
from src.agents.providers.deps import Deps
from src.shared.errors import JobError

AGENTS_TIMEOUT = 30.0


@dataclass(frozen=True)
class ClaudeAgentSession:
    pid: int | None
    cwd: str
    kind: str
    session_id: str
    status: str | None


def _required_str(row: dict, key: str) -> str:
    value = row.get(key)
    if not isinstance(value, str):
        raise ValueError(f"field {key}")
    return value


def parse_claude_agent_sessions(raw: str) -> list[ClaudeAgentSession]:
    """serde's typed parse: one malformed row fails the whole array (``ValueError``)."""
    rows = v.loads(raw)
    if not isinstance(rows, list):
        raise ValueError("expected an array")
    sessions = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("expected an object")
        pid = row.get("pid")
        if pid is not None and v.u32_of(pid) is None:
            raise ValueError("field pid")
        status = row.get("status")
        if status is not None and not isinstance(status, str):
            raise ValueError("field status")
        sessions.append(ClaudeAgentSession(pid, _required_str(row, "cwd"), _required_str(row, "kind"),
                                           _required_str(row, "sessionId"), status))
    return sessions


def list_active_claude_sessions(deps: Deps) -> list[ClaudeAgentSession]:
    try:
        ran = deps.run(["claude", "agents", "--json"], timeout=AGENTS_TIMEOUT, max_lines=10**9)
    except OSError as err:
        raise JobError(f"could not run `claude agents --json`: {v.io_error_text(err)}", 502) from err
    if ran.timed_out:
        raise JobError("`claude agents --json` timed out", 502)
    if ran.returncode != 0:
        raise JobError(f"`claude agents --json` exited with exit status: {ran.returncode}", 502)
    try:
        return parse_claude_agent_sessions("\n".join(ran.lines))
    except ValueError as err:
        raise JobError(f"unexpected `claude agents --json` output: {err}", 502) from err


def find_active_claude_session(sessions: list[ClaudeAgentSession], workspace: str) -> ClaudeAgentSession | None:
    """The first interactive session with a pid whose canonical cwd is the workspace's."""
    wanted = files.canonicalize(workspace)
    for session in sessions:
        if session.kind == "interactive" and session.pid is not None and files.canonicalize(session.cwd) == wanted:
            return session
    return None
