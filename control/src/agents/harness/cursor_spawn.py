"""Cursor ``agent`` CLI argv (``crates/hub/src/harness/cursor_spawn.rs``).

The program is ``agent`` or ``cursor-agent``, resolved once per process
(``settings.harness_ids.cursor_executable``). The working directory is the child's cwd.
"""

from __future__ import annotations

from src.agents.harness.spawn import check_spawn
from src.agents.settings.harness_ids import cursor_executable
from src.agents.store.text import opt_trimmed, trim

__all__ = ["cursor_executable", "cursor_managed_spawn_args", "cursor_resume_session_id", "cursor_spawn_args"]


def cursor_resume_session_id(session_id: str | None) -> str | None:
    """A real Cursor chat id; ``managed-…`` placeholders, ``pending`` and blanks are not."""
    if session_id is None:
        return None
    ident = trim(session_id)
    if not ident or ident.startswith("managed-") or ident == "pending":
        return None
    return session_id  # Rust passes the untrimmed id through


def cursor_spawn_args(workspace: str, prompt: str, model: str | None, effort: str | None) -> list[str]:
    return cursor_managed_spawn_args(workspace, prompt, None, model, effort)


def cursor_managed_spawn_args(workspace: str, prompt: str, session_id: str | None, model: str | None,
                              effort: str | None) -> list[str]:
    """``[--resume <id>] [--model <m>] -p <prompt> --output-format stream-json``; never ``--trust``."""
    del effort
    check_spawn("Cursor", workspace, prompt)
    args: list[str] = []
    if (ident := cursor_resume_session_id(session_id)) is not None:
        args += ["--resume", ident]
    if (m := opt_trimmed(model)) is not None:
        args += ["--model", m]
    return [*args, "-p", prompt, "--output-format", "stream-json"]
