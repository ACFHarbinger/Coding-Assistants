"""The multi-role task loop (``agent/orchestrator.rs``).

Each role in turn gets a prompt (``prompt_builder``), runs an interactive completion, and its
output is saved as ``<role>.md`` in the workspace. The interactive completion applies write
markers (``write_bridge``), then the turn markers in their fixed order (``turn_markers``):
ASK_USER waits for input, SUBORCH calls a specialist, ASK_AGENT asks another role after the
user authorises it. After the last role a summary call writes ``.agent/project_memory.md``.

Not like Rust: a cancel wakes a task that waits for input (ASK_USER, or the ASK_AGENT
authorization), which then fails at once with ``Task cancelled``. Rust only looked at the token
around LLM calls, so a cancelled task stayed parked, and ``POST /ca/run`` held, until the next
input arrived.

Events go to ``src.agents.events`` with the Tauri topics: ``agent-event`` and
``agent-memory-recall``. A failure is ``TaskFailed`` with Rust's error string.
"""

from __future__ import annotations

import sys
import threading

from src.agents import events, paths
from src.agents.agent import llm_seam, suborch, turn_markers, write_bridge
from src.agents.agent.budget import BudgetContext, BudgetStop
from src.agents.agent.memory_recall import recall_event
from src.agents.agent.periodic_consolidation import maybe_consolidate
from src.agents.agent.prompt_builder import PromptError, construct_prompt
from src.agents.agent.task_state import InputChannel, task_mcp_file
from src.agents.agent.types import AgentConfig, agent_event
from src.agents.file_tools import FileToolError, FileTools
from src.agents.memory.lowercase import to_lowercase
from src.agents.store import open_hub
from src.agents.store.jsontext import to_compact
from src.agents.store.metrics import record_agent_metrics
from src.agents.store.text import rust_lines, split_whitespace

CANCELLED = "Task cancelled"
INPUT_CLOSED = "User input channel closed"
TOPIC_AGENT_EVENT = "agent-event"
TOPIC_AGENT_MEMORY_RECALL = "agent-memory-recall"


class TaskFailed(Exception):
    """The task's ``Err(String)``."""


def emit_agent(source: str, event_type: str, content: str) -> None:
    events.publish(TOPIC_AGENT_EVENT, agent_event(source, event_type, content))


def _record_bridge_turn(history: list[str], response: str, observation: str) -> None:
    history.append(f"\n\nAgent: {response}\n\nSystem: {observation}")


class AgentSystem:
    """One task's roles, workspace and LLM client."""

    def __init__(self, config: AgentConfig, client: llm_seam.Client | None = None) -> None:
        self.config = config
        self.client = client if client is not None else llm_seam.client()
        self.file_tools = FileTools(config.work_dir)

    # -- the LLM ------------------------------------------------------------------------

    def _complete(self, config: dict, prompt: str, source: str, mcp: str | None, token: threading.Event) -> str:
        try:
            return self.client.chat_completion(config, prompt, self.config.work_dir, source, mcp, token)
        except Exception as err:  # noqa: BLE001 — a provider error is the task's Err(String)
            raise TaskFailed(llm_seam.error_text(err)) from err

    # -- the task -----------------------------------------------------------------------

    def run_task(self, task_id: str, task: str, token: threading.Event, inputs: InputChannel) -> str:
        """Run every role; the joined role outputs, or ``TaskFailed``."""
        try:
            return self._execute_phases(task_id, task, token, inputs)
        except BudgetStop as stop:
            raise TaskFailed(str(stop)) from stop
        except PromptError as err:
            raise TaskFailed(str(err)) from err

    def _write_mcp_config(self, task_id: str) -> str | None:
        """Task-scoped MCP config, ``<data root>/mcp-tasks/<task_id>/mcp.json``."""
        if not self.config.mcp_config:
            return None
        path = task_mcp_file(paths.data_root(), task_id)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as err:
            print(f"Failed to create config directory {path}: {err}", file=sys.stderr)
            return None
        try:
            path.write_bytes(self.config.mcp_config.encode("utf-8"))
        except (OSError, UnicodeEncodeError) as err:
            print(f"Failed to write mcp.json to {path}: {err}", file=sys.stderr)
            return None
        return str(path)

    def _execute_phases(self, task_id: str, task: str, token: threading.Event, inputs: InputChannel) -> str:
        mcp = self._write_mcp_config(task_id)
        previous_outputs = f"Task: {task}\n"
        final_result: list[str] = []
        budget = BudgetContext.open(task)
        file_vector: list[str] = []
        roles = self.config.roles
        role_names = [role.name for role in roles]
        for idx, role in enumerate(roles):
            if token.is_set():
                budget.shutdown(role.name, CANCELLED)
                raise TaskFailed(CANCELLED)
            name = role.name
            default_system = (f"You are an expert {name}. Work with your team to complete the task. \n"
                              "Review the previous outputs and contribute your expertise. \n"
                              "Focus on quality and follow best practices for the technology stack.")
            prompt, recalled = construct_prompt(self.file_tools, role.config, task, previous_outputs,
                                                default_system, role_names, self.config.work_dir)
            if recalled is not None:
                events.publish(TOPIC_AGENT_MEMORY_RECALL,
                               recall_event(name, self.config.work_dir, recalled[0], recalled[1]))
            emit_agent(name, "thought", prompt)

            try:
                output = self._interactive_completion(role.config, prompt, name, token, inputs, mcp, budget)
            except (TaskFailed, BudgetStop) as err:
                budget.shutdown_if_cancelled(name, token, str(err))
                raise

            self._record_metrics(name, output)
            filename = f"{to_lowercase(name).replace(' ', '_')}.md"
            try:
                self.file_tools.write_file(filename, output)
            except FileToolError as err:
                print(f"Failed to write {filename}: {err}", file=sys.stderr)
            file_vector.append(filename)

            previous_outputs += f"\nOutput from {name}:\n{output}\n"
            final_result.append(f"## {name} Output\n{output}\n\n")
            if idx == len(roles) - 1 and not budget.is_paused(name):
                budget.deny_unless_allowed(name)
                self._summarize(role, name, file_vector, mcp, token, budget)

            completed = ("Provider call completed without output." if not output else
                         "Provider call completed and its output was captured in the task transcript.")
            budget.handoff_if_paused(name, completed)
        return "".join(final_result)

    def _record_metrics(self, name: str, output: str) -> None:
        """Local, provider-neutral counters; a store failure is ignored."""
        try:
            with open_hub() as hub:
                record_agent_metrics(hub, name, len(rust_lines(output)), len(split_whitespace(output)), 0,
                                     len(output))
        except Exception:  # noqa: BLE001 — `if let Ok(store)` / `let _ =` in Rust
            pass

    def _summarize(self, role, name: str, file_vector: list[str], mcp: str | None, token: threading.Event,
                   budget: BudgetContext) -> None:
        contents: list[str] = []
        for path in file_vector:
            try:
                contents.append(f"\n--- {path} ---\n{self.file_tools.read_file(path)}\n")
            except FileToolError:
                pass
        summary_prompt = (
            "You are a project manager. Summarize the progress made in this session based on the following outputs. "
            "Focus on key decisions, implementations, and next steps. "
            "Save this as a concise project memory for future reference.\n\n"
            f"Outputs:\n{''.join(contents)}"
        )
        try:
            summary = self._complete(role.config, summary_prompt, "System", mcp, token)
        except TaskFailed as err:
            budget.shutdown_if_cancelled(name, token, str(err))
            raise
        try:
            self.file_tools.write_file(".agent/project_memory.md", summary)
        except FileToolError as err:
            print(f"Failed to write project memory: {err}", file=sys.stderr)
        maybe_consolidate(role.config, self.config.work_dir, self.config.auto_consolidate_memories,
                          self.config.auto_consolidation_min_clusters,
                          self.config.auto_consolidation_cooldown_minutes)

    # -- one role's turns ---------------------------------------------------------------

    def _interactive_completion(self, config: dict, initial_prompt: str, source: str, token: threading.Event,
                                inputs: InputChannel, mcp: str | None, budget: BudgetContext) -> str:
        history = [initial_prompt]
        fanout = suborch.Fanout()
        bridge_steps = 0
        while True:
            budget.deny_unless_allowed(source)
            response = self._complete(config, "".join(history), source, mcp, token)
            if budget.is_paused(source):
                return response

            parsed = write_bridge.parse(response)
            if isinstance(parsed, write_bridge.WriteAction):
                if token.is_set():
                    raise TaskFailed(CANCELLED)
                if bridge_steps >= write_bridge.MAX_STEPS:
                    return (f"{response}\n\nSystem: Write-bridge step limit ({write_bridge.MAX_STEPS}) reached. "
                            "This action was not applied.")
                bridge_steps += 1
                observation = write_bridge.apply(self.file_tools, parsed)
                _record_bridge_turn(history, response, observation)
                emit_agent(source, "thought", observation)
                continue
            if isinstance(parsed, write_bridge.Malformed):
                if bridge_steps >= write_bridge.MAX_STEPS:
                    return (f"{response}\n\nSystem: Write-bridge step limit ({write_bridge.MAX_STEPS}) reached. "
                            f"{parsed.error}")
                bridge_steps += 1
                observation = f"Observed write-bridge: refused ({parsed.error}). No file was changed."
                _record_bridge_turn(history, response, observation)
                emit_agent(source, "thought", observation)
                continue

            hit = suborch.parse(response)
            turn = turn_markers.continuation(response, hit is not None)
            if isinstance(turn, turn_markers.AskUser):
                emit_agent(source, "question", turn.question or "Agent requesting input...")
                user_input = inputs.recv()
                if token.is_set():
                    raise TaskFailed(CANCELLED)
                if user_input is None:
                    raise TaskFailed(INPUT_CLOSED)
                emit_agent("User", "input", user_input)
                history.append(f"\n\nAgent: {response}\n\nUser: {user_input}")
            elif isinstance(turn, turn_markers.Suborch):
                assert hit is not None
                history.append(suborch.invoke(hit, source, response, self.config.roles, self.client,
                                              self.config.work_dir, token, mcp, budget, fanout))
            elif isinstance(turn, turn_markers.AskAgentCall):
                self._ask_agent(turn, source, response, history, token, inputs, mcp, budget)
            elif isinstance(turn, turn_markers.AskAgentMalformed):
                history.append("\n\nSystem: Malformed ASK_AGENT command.")
            else:
                return response

    def _ask_agent(self, turn: turn_markers.AskAgentCall, source: str, response: str, history: list[str],
                   token: threading.Event, inputs: InputChannel, mcp: str | None, budget: BudgetContext) -> None:
        target_name = turn.role
        question = turn.question or "Can you help me with this?"
        wanted = to_lowercase(target_name)
        target = next((role for role in self.config.roles if to_lowercase(role.name) == wanted), None)
        if target is None:
            names = ", ".join(role.name for role in self.config.roles)
            history.append(f"\n\nSystem: Unknown agent role. Available roles: {names}.")
            return

        emit_agent("System", "authorization", to_compact({"role": target_name, "question": question}))
        answer_in = inputs.recv()
        if token.is_set():
            raise TaskFailed(CANCELLED)
        if answer_in is None:
            raise TaskFailed(INPUT_CLOSED)
        if answer_in != "APPROVED":
            emit_agent("System", "thought", f"Authorization DENIED for asking {target_name}")
            history.append(f"\n\nSystem: User DENIED the request to ask {target_name}.")
            return

        emit_agent(source, "thought", f"Asking {target_name}: {question}")
        target_context = f"Context from {source}:\n{''.join(history)}\n\nQuestion: {question}"
        target_system = f"System: You are expert {target_name}.\nUser: Answer the question from {source}."
        target_prompt = f"{target_system}\n\n{target_context}"
        try:
            budget.deny_unless_allowed(target_name)
        except BudgetStop as stop:
            history.append(f"\n\nSystem: {stop}")
            return
        answer = self._complete(target.config, target_prompt, target_name, mcp, token)
        budget.write_exhaustion_handoff(target_name, "Answered a peer ASK_AGENT turn.")
        history.append(f"\n\nAgent: {response}\n\nAgent {target_name}: {answer}")
