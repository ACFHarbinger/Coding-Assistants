"""Mistral Vibe CLI argv (``crates/hub/src/harness/vibe_spawn.rs``).

``vibe -p <prompt> --workdir <abs> --trust --output streaming --auto-approve``, with
``--resume <uuid>`` first when continuing a session. ``--resume`` takes the ``meta.json``
``session_id`` UUID. The managed start is in ``managed.py``.
"""

from __future__ import annotations

from src.agents.harness.ids import is_uuid
from src.agents.harness.spawn import check_spawn
from src.agents.settings.text import rust_debug
from src.agents.store.errors import invalid
from src.agents.store.text import trim


def vibe_disk_session_id(session_id: str) -> str | None:
    """A bare UUID, or ``managed-<uuid>`` stripped; anything else is None."""
    trimmed = trim(session_id)
    if is_uuid(trimmed):
        return trimmed
    if trimmed.startswith("managed-") and is_uuid(trimmed[len("managed-"):]):
        return trimmed[len("managed-"):]
    return None


def vibe_spawn_args(workspace: str, prompt: str, model: str | None, effort: str | None) -> list[str]:
    return vibe_managed_spawn_args(workspace, prompt, None, model, effort)


def vibe_managed_spawn_args(workspace: str, prompt: str, session_id: str | None, model: str | None,
                            effort: str | None) -> list[str]:
    """Model and effort are not passed (Rust ignores them for Vibe)."""
    del model, effort
    check_spawn("Vibe", workspace, prompt)
    args: list[str] = []
    if session_id is not None and (sid := trim(session_id)):
        disk_id = vibe_disk_session_id(sid)
        if disk_id is None:
            raise invalid(f"Vibe session id {rust_debug(sid)} is not a UUID and cannot be passed to "
                          "`vibe --resume`")
        args += ["--resume", disk_id]
    return [*args, "-p", prompt, "--workdir", workspace, "--trust", "--output", "streaming", "--auto-approve"]
