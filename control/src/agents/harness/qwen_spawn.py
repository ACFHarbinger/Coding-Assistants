"""Qwen Code CLI argv (``crates/hub/src/harness/qwen_spawn.rs``).

Headless runs: positional prompt, ``--output-format stream-json``, ``--chat-recording`` (without
it ``-c``/``-r`` do nothing) and ``-y`` so a worker with stdin closed cannot hang on an approval
prompt. ``--session-id <uuid>`` pins a new transcript; a follow-up turn uses ``--resume <uuid>``.
"""

from __future__ import annotations

from src.agents.harness.ids import is_uuid
from src.agents.harness.spawn import check_spawn
from src.agents.settings.text import rust_debug
from src.agents.store.errors import invalid
from src.agents.store.text import opt_trimmed, trim


def qwen_disk_session_id(session_id: str) -> str | None:
    """A bare UUID, or ``managed-<uuid>`` stripped; anything else is None."""
    trimmed = trim(session_id)
    if is_uuid(trimmed):
        return trimmed
    if trimmed.startswith("managed-") and is_uuid(trimmed[len("managed-"):]):
        return trimmed[len("managed-"):]
    return None


def qwen_spawn_args(workspace: str, prompt: str, model: str | None, effort: str | None) -> list[str]:
    return qwen_managed_spawn_args(workspace, prompt, None, model, effort)


def qwen_managed_spawn_args(workspace: str, prompt: str, session_id: str | None, model: str | None,
                            effort: str | None) -> list[str]:
    del effort
    check_spawn("Qwen", workspace, prompt)
    args = ["--output-format", "stream-json", "--chat-recording", "-y"]
    if session_id is not None and (sid := trim(session_id)):
        disk_id = qwen_disk_session_id(sid)
        if disk_id is None:
            raise invalid(f"Qwen session id {rust_debug(sid)} is not a UUID and cannot be passed to "
                          "`qwen --session-id`")
        args += ["--session-id", disk_id]
    if (m := opt_trimmed(model)) is not None:
        args += ["--model", m]
    return [*args, prompt]


def qwen_resume_spawn_args(workspace: str, prompt: str, session_id: str, model: str | None,
                           effort: str | None) -> list[str]:
    """A follow-up turn: ``--resume <uuid>`` after ``-y`` (a second ``--session-id`` is refused by qwen)."""
    args = qwen_managed_spawn_args(workspace, prompt, None, model, effort)
    disk_id = qwen_disk_session_id(session_id)
    if disk_id is None:
        raise invalid(f"Qwen session id {rust_debug(session_id)} is not a UUID and cannot be passed to "
                      "`qwen --resume`")
    at = args.index("-y") + 1 if "-y" in args else max(len(args) - 1, 0)
    return [*args[:at], "--resume", disk_id, *args[at:]]
