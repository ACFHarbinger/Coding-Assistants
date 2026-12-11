"""Moonshot Kimi Code CLI argv (``crates/hub/src/harness/kimi_spawn.rs``).

Headless runs: ``[--session <id>] [-m <model>] -p <prompt> --output-format stream-json``. The
program comes from ``settings.harness_ids.kimi_executable`` (``$KIMI_CODE_HOME/bin/kimi``, then
``kimi`` on PATH, then ``~/.kimi-code/bin/kimi``), Rust's ``resolve_kimi_path``.
"""

from __future__ import annotations

from src.agents.harness.spawn import check_spawn
from src.agents.settings.harness_ids import kimi_executable
from src.agents.store.text import opt_trimmed, trim

__all__ = ["kimi_disk_session_id", "kimi_executable", "kimi_managed_spawn_args", "kimi_spawn_args"]


def kimi_disk_session_id(session_id: str) -> str | None:
    """The id Kimi's session directory uses: ``managed-`` stripped; blank and ``pending`` are None."""
    trimmed = trim(session_id)
    if not trimmed or trimmed == "pending":
        return None
    ident = trimmed.removeprefix("managed-")
    return ident or None


def kimi_spawn_args(workspace: str, prompt: str, model: str | None, effort: str | None) -> list[str]:
    return kimi_managed_spawn_args(workspace, prompt, None, model, effort)


def kimi_managed_spawn_args(workspace: str, prompt: str, session_id: str | None, model: str | None,
                            effort: str | None) -> list[str]:
    """Never ``--auto``, ``--yolo`` or ``-y``."""
    del effort
    check_spawn("Kimi", workspace, prompt)
    args: list[str] = []
    if session_id is not None and (ident := kimi_disk_session_id(session_id)) is not None:
        args += ["--session", ident]
    if (m := opt_trimmed(model)) is not None:
        args += ["-m", m]
    return [*args, "-p", prompt, "--output-format", "stream-json"]
