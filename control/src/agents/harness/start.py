"""The generic one-shot start (``crates/hub/src/harness/start.rs``): pick the argv for a harness and
spawn its CLI on plain pipes.

``request`` is ``HarnessStartRequest``: ``harness``, ``workspace``, ``session_id``, ``prompt``,
``model``, ``effort``. A start answers ``HarnessStartResult`` (``harness`` is the program run,
``pid``, ``status``, ``detail``).
"""

from __future__ import annotations

from src.agents.harness import ids, processes
from src.agents.harness.cursor_spawn import cursor_managed_spawn_args
from src.agents.harness.hermes_spawn import hermes_managed_spawn_args
from src.agents.harness.kimi_spawn import kimi_managed_spawn_args
from src.agents.harness.qwen_spawn import qwen_managed_spawn_args
from src.agents.harness.spawn import (
    claude_spawn_args,
    codex_spawn_args,
    gemini_managed_spawn_args,
    grok_spawn_args,
    muse_managed_spawn_args,
    opencode_spawn_args,
)
from src.agents.harness.vibe_spawn import vibe_managed_spawn_args
from src.agents.providers.values import io_error_text
from src.agents.store.errors import invalid

# Builders that take the request's session id (the managed variants).
_SESSION_BUILDERS = {
    "gemini": gemini_managed_spawn_args, "vibe": vibe_managed_spawn_args, "muse": muse_managed_spawn_args,
    "cursor": cursor_managed_spawn_args, "qwen": qwen_managed_spawn_args, "kimi": kimi_managed_spawn_args,
    "hermes": hermes_managed_spawn_args,
}
_PLAIN_BUILDERS = {"grok": grok_spawn_args, "chat": codex_spawn_args, "claude": claude_spawn_args}


def default_model(harness: str, model: str | None) -> str | None:
    """The request's model, else OpenCode's or DeepSeek's default (an empty string is kept)."""
    if model is not None:
        return model
    return {"opencode": ids.DEFAULT_OPENCODE_MODEL, "deepseek": ids.DEFAULT_DEEPSEEK_MODEL}.get(harness)


def harness_command(request: dict) -> list[str]:
    """The argv (without the program) for ``request``; refusals are ``StoreError``."""
    harness = ids.parse(request["harness"])
    model = default_model(harness, request.get("model"))
    effort = request.get("effort")
    workspace, prompt = request["workspace"], request["prompt"]
    if harness in _PLAIN_BUILDERS:
        return _PLAIN_BUILDERS[harness](workspace, prompt, model, effort)
    if harness in ("opencode", "deepseek"):
        return opencode_spawn_args(workspace, prompt, model, effort)
    return _SESSION_BUILDERS[harness](workspace, prompt, request.get("session_id"), model, effort)


def start_harness_owned(request: dict) -> tuple[dict, processes.Child]:
    """Spawn and keep the child. A program that cannot start is ``invalid argument: <program>
    unavailable: …``."""
    args = harness_command(request)
    program = ids.spawn_program(ids.parse(request["harness"]))
    try:
        child = processes.spawn_explicit_owned(program, request["workspace"], args)
    except OSError as err:
        raise invalid(f"{program} unavailable: {io_error_text(err)}") from None
    return {"harness": program, "pid": child.pid, "status": "started",
            "detail": f"spawned {program} pid {child.pid}"}, child


def start_harness(request: dict) -> dict:
    """``start_harness``: a fire-and-forget spawn; a program that cannot start is ``unavailable``."""
    harness = ids.parse(request["harness"])
    args = harness_command(request)
    return processes.spawn_explicit(ids.spawn_program(harness), request["workspace"], args)
