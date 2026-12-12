"""A role's prompt (``agent/prompt_builder.rs``)."""

from __future__ import annotations

from src.agents.agent import write_bridge
from src.agents.agent.memory_recall import append_recalled_memories
from src.agents.file_tools import FileToolError, FileTools


class PromptError(Exception):
    """A configured prompt file could not be read; ``str()`` is Rust's message."""


def _read(tools: FileTools, path: str) -> str:
    try:
        return tools.read_file(path)
    except FileToolError as err:
        raise PromptError(f"Failed to read file {path}: {err}") from err


def construct_prompt(
    tools: FileTools,
    config: dict,
    task: str,
    context: str,
    default_system: str,
    roles: list[str],
    workspace: str,
) -> tuple[str, tuple[int, list[dict]] | None]:
    """The prompt and, when memories were recalled, ``(limit, memories)``."""
    prompt: list[str] = []
    for label, key in (("Workflow", "workflow_file"), ("Rules", "rule_file"), ("Skill", "skill_file")):
        path = config.get(key)
        if path is not None:
            prompt.append(f"{label}:\n{_read(tools, path)}\n\n")
    try:
        memory = _read(tools, ".agent/project_memory.md")
    except PromptError:
        memory = ""
    if memory:
        prompt.append(f"Project Memory (Past Tasks and Context):\n{memory}\n\n")
    recalled = append_recalled_memories(prompt, task, workspace)
    prompt_file = config.get("prompt_file")
    system_prompt = _read(tools, prompt_file) if prompt_file is not None else default_system
    prompt.append(f"{system_prompt}\n\n")
    prompt.append("IMPORTANT: If you need clarification from the user, output `[[ASK_USER]]` followed by your "
                  "question on a new line. Stops speaking. Wait for the user's response.\n")
    first = roles[0] if roles else "Developer"
    prompt.append(f"IMPORTANT: If you need to ask another agent ({', '.join(roles)}), output `[[ASK_AGENT:Role]]` "
                  f"followed by your question. e.g. `[[ASK_AGENT:{first}]]. How do I implement X?`\n")
    prompt.append("IMPORTANT: To call a cheap in-process specialist (P4 direct HTTP role only), output "
                  "`[[SUBORCH:Role]]` followed by a short instruction. Do not use SUBORCH for CLI harnesses.\n")
    prompt.append(write_bridge.instructions())
    prompt.append(context)
    return "".join(prompt), recalled
