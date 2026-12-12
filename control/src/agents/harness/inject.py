"""Task and wake injection (``crates/hub/src/harness/inject.rs``).

A task-only send (``is_task`` and not ``is_wake``) never spawns: with a store it goes to the
harness's provider bridge (``bridges.deliver_<harness>_task``), otherwise it stays queued in the
inbox. Wakes and plain sends spawn a one-shot CLI, after the same budget gate the in-process path
takes: a stopped budget answers ``status: stopped`` and starts nothing.

``request`` is ``HarnessInjectRequest``: ``harness``, ``workspace``, ``session_id``,
``message_id``, ``body``, ``is_task``, ``is_wake``, ``model``, ``effort``, ``kimi_mode``.
"""

from __future__ import annotations

from src.agents.harness import bridges, ids, processes
from src.agents.harness.cursor_spawn import cursor_spawn_args
from src.agents.harness.deepseek_spawn import child_env as deepseek_child_env
from src.agents.harness.deepseek_spawn import deepseek_headless_spawn_args, dsh_command
from src.agents.harness.hermes_spawn import hermes_managed_spawn_args
from src.agents.harness.kimi_spawn import kimi_managed_spawn_args
from src.agents.harness.qwen_spawn import qwen_spawn_args
from src.agents.harness.spawn import (
    claude_spawn_args,
    codex_spawn_args,
    gemini_spawn_args,
    grok_spawn_args,
    muse_spawn_args,
    opencode_spawn_args,
)
from src.agents.harness.start import default_model
from src.agents.harness.vibe_spawn import vibe_managed_spawn_args
from src.agents.store import budgets, slice_stamp
from src.agents.store.errors import invalid
from src.agents.store.hub import Hub
from src.agents.store.jsontext import f64_display
from src.agents.store.tagged import goal_delivery_body
from src.agents.store.text import is_absolute, trim

QUEUED_DETAIL = "task is recorded in the session inbox; it awaits the target's active harness adapter"
CHANNEL_DETAIL = ("A connected Claude Code Channel session for this workspace will pick this up from its Hub inbox "
                  "on its next poll; no manual delivery needed")

_WAKE_BUILDERS = {
    "grok": grok_spawn_args, "chat": codex_spawn_args, "claude": claude_spawn_args, "gemini": gemini_spawn_args,
    "opencode": opencode_spawn_args, "muse": muse_spawn_args, "cursor": cursor_spawn_args, "qwen": qwen_spawn_args,
}
_WAKE_SESSION_BUILDERS = {
    "vibe": vibe_managed_spawn_args, "kimi": kimi_managed_spawn_args, "hermes": hermes_managed_spawn_args,
}


def one_shot_budget_names(harness: str) -> tuple[str, str, str]:
    """``(budget agent id, stopped-detail subject, handoff prose name)``: Chat is ``codex``, Vibe ``mistral``."""
    return {"claude": ("claude", "claude", "Claude"), "chat": ("codex", "Codex", "Codex"),
            "vibe": ("mistral", "vibe", "Vibe")}.get(harness, (harness, harness, harness))


def one_shot_spawn_gate(hub: Hub, harness: str) -> dict | None:
    """The pre-call budget decision for a one-shot spawn: None to go ahead (unmetered, or one unit
    reserved), else the ``stopped`` result with no pid."""
    agent_id, shown, prose = one_shot_budget_names(harness)
    gate = budgets.gate_provider_call(
        hub, agent_id, budgets.DEFAULT_PROVIDER_CALL_UNITS, slice_stamp.registered(None, None, agent_id),
        f"{prose} one-shot harness run", f"{prose} one-shot harness runs completed so far.",
        f"Further {prose} one-shot runs.", None,
    )
    if gate["decision"] != "stopped":
        return None
    spent, limit = f64_display(gate["status"]["spent_units"]), f64_display(gate["status"]["limit_units"])
    if gate.get("handoff") is not None:
        detail = f"{shown} reached its budget ({spent}/{limit} units); handoff written; no process was spawned"
    else:
        detail = f"{shown} is budget-paused ({spent}/{limit} units); resume_agent required; no process was spawned"
    return {"harness": harness, "pid": None, "status": "stopped", "detail": detail}


def task_delivery_body(harness: str, request: dict) -> str:
    """``/goal [GOAL] …``, except a Kimi task with a mode or a slash body, which stays as written."""
    body = request["body"]
    kimi_command = (harness == "kimi" and not request.get("is_wake")
                    and (request.get("kimi_mode") is not None or trim(body).startswith("/")))
    return body if kimi_command else goal_delivery_body(body)


def inject_harness(request: dict) -> dict:
    """Without a store: tasks stay queued, wakes spawn ungated."""
    return _inject(None, request)


def inject_harness_with_store(hub: Hub, request: dict) -> dict:
    return _inject(hub, request)


def _inject(hub: Hub | None, request: dict) -> dict:
    harness = ids.parse(request["harness"])
    if not trim(request["body"]):
        raise invalid("inject body must not be empty")
    if request.get("is_task"):
        request = {**request, "body": task_delivery_body(harness, request)}
    if not is_absolute(request["workspace"]):
        raise invalid("workspace path must be absolute")

    if request.get("is_task") and not request.get("is_wake"):
        if hub is not None and harness in bridges.DELIVER_TASK:
            if harness == "claude" and bridges.fold("is_channel_session_live", False, request["workspace"]):
                return {"harness": harness, "pid": None, "status": "queued", "detail": CHANNEL_DETAIL}
            return bridges.call(bridges.DELIVER_TASK[harness], hub, request)  # type: ignore[return-value]
        return {"harness": harness, "pid": None, "status": "queued", "detail": QUEUED_DETAIL}

    if hub is not None and (stopped := one_shot_spawn_gate(hub, harness)) is not None:
        return stopped
    body = request["body"]
    prompt = f"[WAKE] {body}" if request.get("is_wake") and not request.get("is_task") else body
    model = default_model(harness, request.get("model"))
    effort = request.get("effort")
    workspace = request["workspace"]
    extra = None
    if harness in _WAKE_SESSION_BUILDERS:
        args = _WAKE_SESSION_BUILDERS[harness](workspace, prompt, request.get("session_id"), model, effort)
    elif harness == "deepseek":
        _, prefix = dsh_command()
        args = [*prefix, *deepseek_headless_spawn_args(workspace, prompt, request.get("session_id"))]
        extra = deepseek_child_env()
    else:
        args = _WAKE_BUILDERS[harness](workspace, prompt, model, effort)
    started = processes.spawn_explicit(ids.spawn_program(harness), workspace, args, extra_env=extra)
    status = "spawned" if started["status"] == "started" else started["status"]
    return {"harness": started["harness"], "pid": started["pid"], "status": status, "detail": started["detail"]}
