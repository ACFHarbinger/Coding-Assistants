"""Explicit per-harness argv (``crates/hub/src/harness/spawn.rs``): Grok, Codex, Claude, Gemini
(``agy``), OpenCode and Muse. DeepSeek is ``deepseek_spawn``; Cursor, Qwen, Vibe, Kimi and Hermes
have their own modules.

Every builder returns a list of separate arguments, never a shell string, so a prompt with shell
metacharacters stays one literal argument. Each refuses a blank prompt and a relative workspace
with ``StoreError`` (``invalid argument: …``).
"""

from __future__ import annotations

import unicodedata

from src.agents.harness.ids import DEFAULT_DEEPSEEK_MODEL, DEFAULT_OPENCODE_MODEL, is_uuid
from src.agents.settings.text import rust_debug
from src.agents.store.errors import invalid
from src.agents.store.text import is_absolute, opt_trimmed, trim

__all__ = ["DEFAULT_DEEPSEEK_MODEL", "DEFAULT_OPENCODE_MODEL"]


def check_spawn(name: str, workspace: str, prompt: str) -> None:
    """The two refusals every builder shares, worded with the harness's display ``name``."""
    if not trim(prompt):
        raise invalid(f"{name} spawn requires a prompt")
    if not is_absolute(workspace):
        raise invalid(f"{name} spawn workspace must be an absolute path")


def codex_config_string(key: str, value: str) -> str:
    """One ``-c key="value"`` TOML setting; control characters are refused, quotes escaped."""
    if any(unicodedata.category(ch) == "Cc" for ch in value):
        raise invalid(f"Codex {key} must not contain control characters")
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'{key}="{escaped}"'


def grok_spawn_args(workspace: str, prompt: str, model: str | None, effort: str | None) -> list[str]:
    check_spawn("Grok", workspace, prompt)
    args = ["--cwd", workspace]
    if (m := opt_trimmed(model)) is not None:
        args += ["--model", m]
    if (e := opt_trimmed(effort)) is not None:
        args += ["--reasoning-effort", e]
    return [*args, prompt]


def codex_spawn_args(workspace: str, prompt: str, model: str | None, effort: str | None) -> list[str]:
    """``codex exec --cd <workspace>``: Codex has no ``--cwd``."""
    check_spawn("Codex", workspace, prompt)
    args = ["exec", "--cd", workspace]
    if (m := opt_trimmed(model)) is not None:
        args += ["--model", m]
    if (e := opt_trimmed(effort)) is not None:
        args += ["-c", codex_config_string("model_reasoning_effort", e)]
    return [*args, prompt]


def claude_spawn_args(workspace: str, prompt: str, model: str | None, effort: str | None) -> list[str]:
    check_spawn("Claude", workspace, prompt)
    args: list[str] = []
    if (m := opt_trimmed(model)) is not None:
        args += ["--model", m]
    if (e := opt_trimmed(effort)) is not None:
        args += ["--effort", e]
    return [*args, "-p", prompt]


def gemini_spawn_args(workspace: str, prompt: str, model: str | None, effort: str | None) -> list[str]:
    """``agy`` works in the process cwd; a wake never guesses a conversation."""
    return gemini_managed_spawn_args(workspace, prompt, None, model, effort)


def gemini_managed_spawn_args(workspace: str, prompt: str, conversation_id: str | None, model: str | None,
                              effort: str | None) -> list[str]:
    check_spawn("Gemini", workspace, prompt)
    args = ["--output-format", "stream-json"]
    if conversation_id is not None and (conv := trim(conversation_id)):
        args += ["--conversation", conv]
    if (m := opt_trimmed(model)) is not None:
        args += ["--model", m]
    if (e := opt_trimmed(effort)) is not None:
        args += ["--effort", e]
    return [*args, "--print", prompt]


def opencode_spawn_args(workspace: str, prompt: str, model: str | None, effort: str | None) -> list[str]:
    """OpenCode. ``model`` is not trimmed here; None means the OpenCode default."""
    check_spawn("OpenCode", workspace, prompt)
    args = ["run", prompt, "--model", DEFAULT_OPENCODE_MODEL if model is None else model]
    if (e := opt_trimmed(effort)) is not None:
        args += ["--variant", e]
    return [*args, "--dir", workspace]


def muse_disk_session_id(session_id: str) -> str | None:
    """The UUID ``muse exec --session-id`` accepts: a bare UUID, or ``managed-<uuid>`` stripped."""
    trimmed = trim(session_id)
    if is_uuid(trimmed):
        return trimmed
    if trimmed.startswith("managed-") and is_uuid(trimmed[len("managed-"):]):
        return trimmed[len("managed-"):]
    return None


def muse_spawn_args(workspace: str, prompt: str, model: str | None, effort: str | None) -> list[str]:
    return muse_managed_spawn_args(workspace, prompt, None, model, effort)


def muse_managed_spawn_args(workspace: str, prompt: str, session_id: str | None, model: str | None,
                            effort: str | None) -> list[str]:
    """``muse exec [--model] [--reasoning-effort] [--session-id <uuid>] --workspace <abs> <prompt>``.
    A present id that is not a UUID is an error, never a silent fresh session."""
    check_spawn("Muse", workspace, prompt)
    args = ["exec"]
    if (m := opt_trimmed(model)) is not None:
        args += ["--model", m]
    if (e := opt_trimmed(effort)) is not None:
        args += ["--reasoning-effort", e]
    if session_id is not None and (sid := trim(session_id)):
        disk_id = muse_disk_session_id(sid)
        if disk_id is None:
            raise invalid(f"Muse session id {rust_debug(sid)} is not a UUID and cannot be passed to "
                          "`muse exec --session-id`")
        args += ["--session-id", disk_id]
    return [*args, "--workspace", workspace, prompt]
