"""C16 sub-orchestrator calls (``agent/suborch.rs``).

A parent role calls a P4 direct-HTTP specialist in-process with ``[[SUBORCH:Role]]``,
budget-gated and audited (``suborch.call``). Never spawns a CLI; errors become a system note.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass

from src.agents import events
from src.agents.agent import llm_seam
from src.agents.agent.budget import BudgetContext, BudgetStop
from src.agents.agent.types import RoleConfig, agent_event
from src.agents.store import open_hub
from src.agents.store.audit import record_audit_event
from src.agents.store.jsontext import to_compact
from src.agents.store.text import eq_ignore_ascii_case, trim

MAX_FANOUT = 4
MARKER = "[[SUBORCH:"
DEFAULT_INSTRUCTION = "Classify or route the current work in one short answer."


@dataclass(frozen=True)
class SuborchInvocation:
    role: str
    instruction: str


@dataclass
class Fanout:
    """The per-turn call count (``&mut u8``)."""

    count: int = 0


def parse(response: str) -> SuborchInvocation | None:
    pos = response.find(MARKER)
    if pos < 0:
        return None
    rest = response[pos + len(MARKER):]
    end = rest.find("]]")
    if end < 0:
        return None
    role = trim(rest[:end])
    if not role:
        return None
    instruction = trim(rest[end + 2:])
    return SuborchInvocation(role, instruction or DEFAULT_INSTRUCTION)


def _audit(work_dir: str, parent: str, role: str, config: dict | None, status: str) -> None:
    process = to_compact({
        "kind": "suborch",
        "parent": parent,
        "role": role,
        "provider": config["provider"] if config is not None else "",
        "model": config["model"] if config is not None else "",
        "status": status,
    })
    try:
        with open_hub() as hub:
            record_audit_event(hub, work_dir, work_dir, "suborch.call", process, None)
    except Exception:  # noqa: BLE001 — Rust: `let Ok(store) = ... else { return }` and `let _ =`
        pass


def _ascii_lower(text: str) -> str:
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in text)


def _note(text: str) -> str:
    return f"\n\nSystem: {text}"


def invoke(
    invocation: SuborchInvocation,
    parent: str,
    parent_response: str,
    roles: list[RoleConfig],
    client: llm_seam.Client,
    work_dir: str,
    token: threading.Event,
    mcp_config_path: str | None,
    budget: BudgetContext,
    fanout: Fanout,
) -> str:
    """Run one SUBORCH call and return the note for the parent's history."""
    if fanout.count >= MAX_FANOUT:
        _audit(work_dir, parent, invocation.role, None, "capped")
        return _note(f"sub-orchestrator fan-out capped at {MAX_FANOUT} calls this turn.")
    target = next((role for role in roles if eq_ignore_ascii_case(role.name, invocation.role)), None)
    if target is None:
        _audit(work_dir, parent, invocation.role, None, "unknown_role")
        names = ", ".join(role.name for role in roles)
        return _note(f"unknown sub-orchestrator role {invocation.role}. Available: {names}.")
    if not client.is_direct_http_provider(target.config["provider"], target.config.get("endpoint")):
        _audit(work_dir, parent, target.name, target.config, "unavailable")
        return _note(f"sub-orchestrator {target.name} unavailable: provider `{target.config['provider']}` "
                     "is not a P4 direct-HTTP model.")
    try:
        budget.deny_unless_allowed(target.name)
    except BudgetStop as stop:
        _audit(work_dir, parent, target.name, target.config, "budget_stopped")
        return _note(str(stop))
    fanout.count = min(fanout.count + 1, 255)
    events.publish("agent-event", agent_event(parent, "thought",
                                              f"Sub-orchestrator {target.name}: {invocation.instruction}"))
    prompt = (f"You are specialist {target.name}.\nAnswer in a short classification or routing note. "
              "Do not emit ASK_USER, ASK_AGENT, SUBORCH, WRITE, APPEND, or EDIT markers.\n\n"
              f"Parent ({parent}) said:\n{parent_response}\n\nInstruction:\n{invocation.instruction}")
    try:
        answer = client.chat_completion(target.config, prompt, work_dir, target.name, mcp_config_path, token)
    except Exception as err:  # noqa: BLE001 — every provider error becomes a note
        error = llm_seam.error_text(err)
        status = "unavailable" if "unavailable" in _ascii_lower(error) else "error"
        _audit(work_dir, parent, target.name, target.config, status)
        return _note(f"sub-orchestrator {target.name} {status} ({error})")
    _audit(work_dir, parent, target.name, target.config, "ok")
    budget.write_exhaustion_handoff(target.name, "Completed a SUBORCH specialist call.")
    return f"\n\nAgent: {parent_response}\n\nSub-orchestrator {target.name}: {answer}"
