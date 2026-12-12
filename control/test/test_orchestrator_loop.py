"""The task loop (``agent/orchestrator.py`` and ``agent/commands.py``) against a scripted LLM.

``orchestrator.rs`` has no Rust tests; these cases follow its source: event order, the
write-bridge step limit, ASK_USER, ASK_AGENT approve / deny / unknown / malformed, SUBORCH,
cancel, budget pause and the task-scoped MCP config.
"""

from __future__ import annotations

import json
import os
import threading
import unittest
from pathlib import Path
from unittest import mock

from src.agents.agent import commands, memory_recall, periodic_consolidation
from src.agents.agent.types import parse_agent_config
from src.agents.store import open_hub
from src.agents.store.budgets import set_agent_budget
from src.agents.store.metrics import list_agent_metrics
from support import TempHome
from test_orchestrator_support import ScriptedClient, config_json, published, wait_for


class LoopCase(TempHome):
    def setUp(self) -> None:
        super().setUp()
        self.ws = self.home / "ws"
        self.ws.mkdir()
        quiet = mock.patch.object(memory_recall, "RECALL", lambda hub, q, limit, ws: [])
        quiet.start()
        self.addCleanup(quiet.stop)
        periodic_consolidation.reset()
        self.addCleanup(periodic_consolidation.reset)

    def config(self, *roles: str, **extra):
        return parse_agent_config(config_json(str(self.ws), *roles, **extra))

    def run_task(self, client, *roles: str, task: str = "Build it", task_id: str | None = None, **extra) -> dict:
        return commands.run_agent_task(self.config(*roles, **extra), task, task_id, client=client)

    def failure(self, client, *roles: str, **extra) -> str:
        with self.assertRaises(commands.RunError) as caught:
            self.run_task(client, *roles, **extra)
        return str(caught.exception)

    def start_thread(self, client, *roles: str, task_id: str = "t1", **extra):
        out: dict = {}

        def body() -> None:
            try:
                out["result"] = self.run_task(client, *roles, task_id=task_id, **extra)
            except commands.RunError as err:
                out["error"] = str(err)

        thread = threading.Thread(target=body, daemon=True)
        thread.start()
        self.addCleanup(lambda: (commands.cancel_task(task_id), thread.join(5)))
        return thread, out

    def agent_events(self) -> list[tuple[str, str, str]]:
        return [(e["source"], e["event_type"], e["content"]) for e in published("agent-event")]

    def lifecycle(self) -> list[tuple]:
        return [(e["task_id"], e["status"], e["detail"]) for e in published("task-lifecycle")]


class OneRoleTest(LoopCase):
    def test_plain_reply_writes_report_summary_and_events(self) -> None:
        client = ScriptedClient(["All done.\nTwo lines", "Summary text"])
        result = self.run_task(client, "Dev Lead", task_id="t-1")
        self.assertEqual(result, {"task_id": "t-1", "result": "## Dev Lead Output\nAll done.\nTwo lines\n\n"})
        self.assertEqual(client.sources(), ["Dev Lead", "System"])
        self.assertEqual((self.ws / "dev_lead.md").read_text(), "All done.\nTwo lines")
        self.assertEqual((self.ws / ".agent" / "project_memory.md").read_text(), "Summary text")
        summary_prompt = client.calls[1]["prompt"]
        self.assertTrue(summary_prompt.startswith("You are a project manager. Summarize the progress made in this "
                                                  "session based on the following outputs. Focus on key decisions"))
        self.assertTrue(summary_prompt.endswith("Outputs:\n\n--- dev_lead.md ---\nAll done.\nTwo lines\n"))
        self.assertEqual(self.lifecycle(), [("t-1", "started", None), ("t-1", "finished", None)])
        thought = self.agent_events()
        self.assertEqual(len(thought), 1)
        self.assertEqual(thought[0][:2], ("Dev Lead", "thought"))
        self.assertTrue(thought[0][2].startswith("You are an expert Dev Lead. Work with your team to complete the "
                                                 "task. \nReview the previous outputs"))
        self.assertTrue(thought[0][2].endswith("Task: Build it\n"))
        self.assertEqual(client.calls[0]["prompt"], thought[0][2])
        self.assertEqual(client.calls[0]["work_dir"], str(self.ws))
        with open_hub() as hub:
            metrics = list_agent_metrics(hub)
        self.assertEqual([(m["agent_id"], m["lines_written"], m["tokens_used"], m["output_chars"], m["provider_calls"])
                          for m in metrics], [("Dev Lead", 2, 4, 19, 1)])

    def test_generated_task_id(self) -> None:
        result = self.run_task(ScriptedClient(["x", "s"]), "Dev", task_id="  ")
        self.assertRegex(result["task_id"], r"^task-\d+-\d+$")

    def test_role_report_name_uses_unicode_lowercase(self) -> None:
        self.run_task(ScriptedClient(["x", "s"]), "ÄRGER Σ")
        self.assertTrue((self.ws / "ärger_σ.md").exists())

    def test_empty_output_still_finishes(self) -> None:
        self.assertEqual(self.run_task(ScriptedClient(["", "s"]), "Dev")["result"], "## Dev Output\n\n\n")


class TwoRolesTest(LoopCase):
    def test_previous_outputs_flow_and_only_the_last_role_summarises(self) -> None:
        client = ScriptedClient(["plan A", "built A", "summary"])
        result = self.run_task(client, "Planner", "Dev")
        self.assertEqual(client.sources(), ["Planner", "Dev", "System"])
        self.assertTrue(client.calls[1]["prompt"].endswith("Task: Build it\n\nOutput from Planner:\nplan A\n"))
        self.assertEqual(result["result"], "## Planner Output\nplan A\n\n## Dev Output\nbuilt A\n\n")
        self.assertIn("\n--- planner.md ---\nplan A\n\n--- dev.md ---\nbuilt A\n", client.calls[2]["prompt"])
        self.assertIn("another agent (Planner, Dev)", client.calls[0]["prompt"])

    def test_project_memory_feeds_the_next_task(self) -> None:
        self.run_task(ScriptedClient(["x", "remember this"]), "Dev")
        client = ScriptedClient(["y", "s"])
        self.run_task(client, "Dev")
        self.assertIn("Project Memory (Past Tasks and Context):\nremember this\n\n", client.calls[0]["prompt"])


class WriteBridgeLoopTest(LoopCase):
    def test_write_then_finish(self) -> None:
        client = ScriptedClient(["[[WRITE: src/a.txt]]\nhello\n[[/WRITE]]", "done", "s"])
        self.run_task(client, "Dev")
        self.assertEqual((self.ws / "src" / "a.txt").read_text(), "hello\n")
        observation = ("Observed WRITE src/a.txt: file now has 1 lines and 6 bytes.\n"
                       "--- file ---\n1|hello\n--- end ---\n")
        self.assertIn(("Dev", "thought", observation), self.agent_events())
        self.assertTrue(client.calls[1]["prompt"].endswith(
            "\n\nAgent: [[WRITE: src/a.txt]]\nhello\n[[/WRITE]]\n\nSystem: " + observation))
        self.assertEqual((self.ws / "dev.md").read_text(), "done")

    def test_step_limit(self) -> None:
        writes = [f"[[APPEND: log.txt]]\n{i}\n[[/APPEND]]" for i in range(9)]
        client = ScriptedClient([*writes, "s"])
        result = self.run_task(client, "Dev")
        self.assertEqual((self.ws / "log.txt").read_text(), "01234567")
        self.assertEqual(result["result"], f"## Dev Output\n{writes[8]}\n\nSystem: Write-bridge step limit (8) "
                                           "reached. This action was not applied.\n\n")

    def test_malformed_is_an_observation_and_counts_as_a_step(self) -> None:
        client = ScriptedClient(["[[WRITE: a]]\nno closer", "fine", "s"])
        self.run_task(client, "Dev")
        note = "Observed write-bridge: refused (missing [[/WRITE]] for a). No file was changed."
        self.assertIn(("Dev", "thought", note), self.agent_events())
        self.assertTrue(client.calls[1]["prompt"].endswith(f"\n\nSystem: {note}"))
        malformed_limit = ScriptedClient(["[[WRITE: a]]\nx"] * 9 + ["s"])
        result = self.run_task(malformed_limit, "Dev")
        self.assertTrue(result["result"].endswith("System: Write-bridge step limit (8) reached. "
                                                  "missing [[/WRITE]] for a\n\n"))

    def test_escape_is_refused_in_the_loop(self) -> None:
        client = ScriptedClient(["[[WRITE: ../out.txt]]\nx\n[[/WRITE]]", "ok", "s"])
        self.run_task(client, "Dev")
        self.assertFalse((self.home / "out.txt").exists())
        self.assertIn("refused (path escapes the workspace)", client.calls[1]["prompt"])


class AskUserTest(LoopCase):
    def test_question_waits_for_input(self) -> None:
        client = ScriptedClient(["thinking\n[[ASK_USER]]\nWhich file?", "used main.rs", "s"])
        thread, out = self.start_thread(client, "Dev", task_id="ask-1")
        self.assertTrue(wait_for(lambda: ("Dev", "question", "Which file?") in self.agent_events()))
        commands.submit_user_input("ask-1", "main.rs")
        thread.join(5)
        self.assertEqual(out["result"]["result"], "## Dev Output\nused main.rs\n\n")
        self.assertIn(("User", "input", "main.rs"), self.agent_events())
        self.assertTrue(client.calls[1]["prompt"].endswith(
            "\n\nAgent: thinking\n[[ASK_USER]]\nWhich file?\n\nUser: main.rs"))

    def test_empty_question_has_a_default(self) -> None:
        client = ScriptedClient(["[[ASK_USER]]", "ok", "s"])
        thread, out = self.start_thread(client, "Dev", task_id="ask-2")
        self.assertTrue(wait_for(lambda: ("Dev", "question", "Agent requesting input...") in self.agent_events()))
        commands.submit_user_input("ask-2", "x")
        thread.join(5)
        self.assertIn("result", out)

    def test_input_for_an_unknown_or_finished_task(self) -> None:
        with self.assertRaises(commands.RunError) as caught:
            commands.submit_user_input("nope", "x")
        self.assertEqual(str(caught.exception), "No active task 'nope' waiting for input (it may have finished)")


class AskAgentTest(LoopCase):
    def test_approved_question_goes_to_the_role(self) -> None:
        client = ScriptedClient(["[[ASK_AGENT:dev]]  how to X?", "do Y", "planned with Y", "built", "s"])
        thread, out = self.start_thread(client, "Planner", "Dev", task_id="aa-1")
        auth = ("System", "authorization", '{"question":"how to X?","role":"dev"}')
        self.assertTrue(wait_for(lambda: auth in self.agent_events()))
        commands.submit_user_input("aa-1", "APPROVED")
        thread.join(5)
        self.assertIn("result", out)
        self.assertEqual(client.sources(), ["Planner", "dev", "Planner", "Dev", "System"])
        asked = client.calls[1]["prompt"]
        self.assertTrue(asked.startswith("System: You are expert dev.\nUser: Answer the question from Planner.\n\n"
                                         "Context from Planner:\n"))
        self.assertTrue(asked.endswith("\n\nQuestion: how to X?"))
        self.assertIn(("Planner", "thought", "Asking dev: how to X?"), self.agent_events())
        self.assertTrue(client.calls[2]["prompt"].endswith(
            "\n\nAgent: [[ASK_AGENT:dev]]  how to X?\n\nAgent dev: do Y"))

    def test_denied(self) -> None:
        client = ScriptedClient(["[[ASK_AGENT:Dev]]", "alone", "s"])
        thread, out = self.start_thread(client, "Planner", "Dev", task_id="aa-2")
        auth = ("System", "authorization", '{"question":"Can you help me with this?","role":"Dev"}')
        self.assertTrue(wait_for(lambda: auth in self.agent_events()))
        commands.submit_user_input("aa-2", "approved")  # only the exact word approves
        self.assertTrue(wait_for(lambda: len(client.calls) >= 2))
        self.assertIn(("System", "thought", "Authorization DENIED for asking Dev"), self.agent_events())
        self.assertTrue(client.calls[1]["prompt"].endswith("\n\nSystem: User DENIED the request to ask Dev."))
        client.replies.extend(["dev work", "s"])
        thread.join(5)

    def test_unknown_and_malformed(self) -> None:
        client = ScriptedClient(["[[ASK_AGENT:Ghost]] hi", "[[ASK_AGENT:Dev] oops", "fine", "s"])
        self.run_task(client, "Dev")
        self.assertTrue(client.calls[1]["prompt"].endswith("\n\nSystem: Unknown agent role. Available roles: Dev."))
        self.assertTrue(client.calls[2]["prompt"].endswith(
            "Available roles: Dev.\n\nSystem: Malformed ASK_AGENT command."))


class SuborchLoopTest(LoopCase):
    def test_suborch_note_joins_the_history(self) -> None:
        client = ScriptedClient(["[[SUBORCH:router]] classify it", "bug", "fixed", "routed", "s"])
        self.run_task(client, "Dev", "Router")
        self.assertEqual(client.sources(), ["Dev", "Router", "Dev", "Router", "System"])
        self.assertTrue(client.calls[2]["prompt"].endswith(
            "\n\nAgent: [[SUBORCH:router]] classify it\n\nSub-orchestrator Router: bug"))


class CancelTest(LoopCase):
    def test_cancel_during_a_call_stops_before_a_write(self) -> None:
        started, release = threading.Event(), threading.Event()

        def slow(call):
            started.set()
            release.wait(5)
            return "[[WRITE: a.txt]]\nx\n[[/WRITE]]"

        thread, out = self.start_thread(ScriptedClient([slow]), "Dev", task_id="c-1")
        self.assertTrue(started.wait(5))
        commands.cancel_task("c-1")
        release.set()
        thread.join(5)
        self.assertEqual(out["error"], "Task cancelled")
        self.assertFalse((self.ws / "a.txt").exists())
        self.assertEqual(self.lifecycle(), [("c-1", "started", None), ("c-1", "cancelled", None),
                                            ("c-1", "failed", "Task cancelled")])
        handoffs = list((self.home / "markdown" / "handoffs").glob("*-shutdown.md"))
        self.assertEqual(len(handoffs), 1)
        self.assertIn("- reason: Task cancelled", handoffs[0].read_text())

    def test_cancel_between_roles(self) -> None:
        def first(call):
            commands.cancel_task("c-2")
            return "planned"

        self.assertEqual(self.failure(ScriptedClient([first]), "Planner", "Dev", task_id="c-2"), "Task cancelled")
        self.assertEqual(self.lifecycle()[-1], ("c-2", "failed", "Task cancelled"))

    def test_cancel_is_idempotent_and_the_token_reaches_the_client(self) -> None:
        commands.cancel_task("never-started")
        self.assertEqual(self.lifecycle(), [])
        client = ScriptedClient(["x", "s"])
        self.run_task(client, "Dev")
        self.assertIsInstance(client.calls[0]["token"], threading.Event)


class CancelWakesInputWaitTest(LoopCase):
    """Not in Rust (B2-FIX-CONTROL 2): a cancel wakes a task parked on ASK_USER or on the
    ASK_AGENT authorization, so the run ends at once as cancelled."""

    def assert_cancelled_promptly(self, thread, out, task_id: str) -> None:
        commands.cancel_task(task_id)
        thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(out["error"], "Task cancelled")
        self.assertEqual(self.lifecycle(), [(task_id, "started", None), (task_id, "cancelled", None),
                                            (task_id, "failed", "Task cancelled")])
        handoffs = list((self.home / "markdown" / "handoffs").glob("*-shutdown.md"))
        self.assertEqual(len(handoffs), 1)
        self.assertIn("- reason: Task cancelled", handoffs[0].read_text())
        self.assertIsNone(commands.TASKS.get(task_id))

    def test_cancel_wakes_ask_user(self) -> None:
        client = ScriptedClient(["[[ASK_USER]] which?", "never", "s"])
        thread, out = self.start_thread(client, "Dev", task_id="w-1")
        self.assertTrue(wait_for(lambda: ("Dev", "question", "which?") in self.agent_events()))
        self.assert_cancelled_promptly(thread, out, "w-1")
        self.assertEqual(len(client.calls), 1)
        self.assertNotIn("User", [source for source, _kind, _text in self.agent_events()])

    def test_cancel_wakes_the_ask_agent_authorization(self) -> None:
        client = ScriptedClient(["[[ASK_AGENT:Dev]] help?", "never", "s"])
        thread, out = self.start_thread(client, "Planner", "Dev", task_id="w-2")
        auth = ("System", "authorization", '{"question":"help?","role":"Dev"}')
        self.assertTrue(wait_for(lambda: auth in self.agent_events()))
        self.assert_cancelled_promptly(thread, out, "w-2")
        self.assertEqual(client.sources(), ["Planner"])

    def test_cancel_before_the_wait_is_not_lost(self) -> None:
        # The cancel lands while the call that asks the question is still running.
        def ask(call):
            commands.cancel_task("w-3")
            return "[[ASK_USER]] late?"

        self.assertEqual(self.failure(ScriptedClient([ask]), "Dev", task_id="w-3"), "Task cancelled")
        self.assertEqual(self.lifecycle()[-1], ("w-3", "failed", "Task cancelled"))

    def test_input_and_cancel_together_cancel_wins(self) -> None:
        release = threading.Event()

        def ask(call):
            release.wait(5)
            return "[[ASK_USER]] q?"

        client = ScriptedClient([ask, "never", "s"])
        thread, out = self.start_thread(client, "Dev", task_id="w-4")
        self.assertTrue(wait_for(lambda: len(client.calls) == 1))
        commands.submit_user_input("w-4", "queued answer")
        commands.cancel_task("w-4")
        release.set()
        thread.join(3)
        self.assertEqual(out["error"], "Task cancelled")
        self.assertEqual(len(client.calls), 1)


class FailureTest(LoopCase):
    def test_provider_error_fails_the_task(self) -> None:
        self.assertEqual(self.failure(ScriptedClient([RuntimeError("Failed to spawn ollama: nope")]), "Dev",
                                      task_id="f-1"), "Failed to spawn ollama: nope")
        self.assertEqual(self.lifecycle()[-1], ("f-1", "failed", "Failed to spawn ollama: nope"))
        self.assertEqual(list((self.home / "markdown" / "handoffs").glob("*")), [])  # not cancelled: no shutdown

    def test_unported_client_is_a_501_text(self) -> None:
        from src.agents.agent import llm_seam

        with mock.patch.object(llm_seam.importlib.util, "find_spec", return_value=None):
            with self.assertRaises(commands.RunError) as caught:
                self.run_task(llm_seam.PortedClient(), "Dev")
        self.assertEqual((str(caught.exception), caught.exception.status), ("not ported yet: chat_completion", 501))

    def test_a_provider_error_has_no_status(self) -> None:
        from src.shared.errors import JobError

        with self.assertRaises(commands.RunError) as caught:
            self.run_task(ScriptedClient([JobError("Ollama failed with status: exit status: 1.", 502)]), "Dev")
        self.assertIsNone(caught.exception.status)

    def test_empty_work_dir_writes_nothing_into_the_process_cwd(self) -> None:
        """``FileTools::new("")`` refuses every op (``"".canonicalize()`` is NotFound), so the
        role file, the project memory and a model WRITE never land in control's cwd."""
        cwd_dir = self.home / "cwd"
        cwd_dir.mkdir()
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(cwd_dir)
        config = parse_agent_config(config_json("", "Dev"))
        client = ScriptedClient(["[[WRITE:x.md]]\nhello\n[[/WRITE]]", "done", "summary"])
        outcome = commands.run_agent_task(config, "Build it", "e-1", client=client)
        self.assertEqual(outcome["task_id"], "e-1")
        self.assertEqual(list(cwd_dir.iterdir()), [])
        self.assertIn("workspace is not accessible", client.calls[1]["prompt"])

    def test_refused_starts(self) -> None:
        self.assertEqual(self.failure(ScriptedClient(), "Dev", task_id="../x"), "task_id must match [A-Za-z0-9_-]+")
        (self.home / "sync").mkdir()
        (self.home / "sync" / "lock").write_text(json.dumps({"pid": os.getpid(), "started_at": "now", "action": "push"}))
        self.assertEqual(self.failure(ScriptedClient(), "Dev"), "hub is locked for cloud sync")
        (self.home / "sync" / "lock").unlink()
        self.assertEqual(self.lifecycle(), [])

    def test_duplicate_active_id(self) -> None:
        started, release = threading.Event(), threading.Event()

        def slow(call):
            started.set()
            release.wait(5)
            return "x"

        thread, _out = self.start_thread(ScriptedClient([slow, "s"]), "Dev", task_id="dup")
        self.assertTrue(started.wait(5))
        self.assertEqual(self.failure(ScriptedClient(), "Dev", task_id="dup"), "task_id 'dup' is already active")
        release.set()
        thread.join(5)
        self.run_task(ScriptedClient(["y", "s"]), "Dev", task_id="dup")  # free again once it ended

    def test_missing_prompt_file_fails_without_a_call(self) -> None:
        cfg = config_json(str(self.ws), "Dev")
        cfg["roles"][0]["config"]["prompt_file"] = "missing.md"
        client = ScriptedClient()
        with self.assertRaises(commands.RunError) as caught:
            commands.run_agent_task(parse_agent_config(cfg), "t", None, client=client)
        self.assertEqual(str(caught.exception), "Failed to read file missing.md: No such file or directory (os error 2)")
        self.assertEqual(client.calls, [])


class BudgetLoopTest(LoopCase):
    def test_last_unit_stops_the_task_with_a_handoff(self) -> None:
        with open_hub() as hub:
            set_agent_budget(hub, "Dev", 1.0)
        client = ScriptedClient(["[[WRITE: a.txt]]\nx\n[[/WRITE]]"])
        error = self.failure(client, "Dev")
        self.assertEqual(error, "agent Dev reached its budget (1/1 units); handoff written")
        self.assertFalse((self.ws / "a.txt").exists())  # a paused role's reply is not applied
        self.assertEqual(client.sources(), ["Dev"])  # no summary call
        self.assertEqual((self.ws / "dev.md").read_text(), "[[WRITE: a.txt]]\nx\n[[/WRITE]]")

    def test_paused_agent_never_calls(self) -> None:
        with open_hub() as hub:
            set_agent_budget(hub, "Dev", 1.0)
            hub.conn.execute("UPDATE agent_budgets SET paused = 1, spent_units = 1")
        client = ScriptedClient()
        self.assertEqual(self.failure(client, "Dev"),
                         "agent Dev is budget-paused (1/1 units); resume_agent required")
        self.assertEqual(client.calls, [])


class McpConfigTest(LoopCase):
    def test_task_scoped_file_is_passed_and_removed(self) -> None:
        seen = {}

        def look(call):
            seen["path"] = call["mcp"]
            seen["text"] = Path(call["mcp"]).read_text(encoding="utf-8")
            return "x"

        self.run_task(ScriptedClient([look, "s"]), "Dev", task_id="m-1", mcp_config='{"mcpServers":{}}')
        self.assertEqual(seen["path"], str(self.home / "mcp-tasks" / "m-1" / "mcp.json"))
        self.assertEqual(seen["text"], '{"mcpServers":{}}')
        self.assertFalse((self.home / "mcp-tasks" / "m-1").exists())

    def test_no_config_no_file(self) -> None:
        client = ScriptedClient(["x", "s"])
        self.run_task(client, "Dev", task_id="m-2")
        self.assertIsNone(client.calls[0]["mcp"])


class RecallLoopTest(LoopCase):
    def test_recall_event_and_prompt(self) -> None:
        record = {"id": "m1", "title": "Style", "body": "use tabs", "scope": "workspace", "tier": "semantic"}
        with mock.patch.object(memory_recall, "RECALL", lambda hub, q, limit, ws: [(record, 0.5)]):
            client = ScriptedClient(["x", "s"])
            self.run_task(client, "Dev")
        recall = published("agent-memory-recall")
        self.assertEqual(recall, [{"topic": "agent-memory-recall", "role": "Dev", "workspace": str(self.ws),
                                   "limit": 5, "memories": [{"id": "m1", "title": "Style", "body": "use tabs",
                                                             "scope": "workspace", "tier": "semantic", "score": 0.5}]}])
        self.assertIn("1. [workspace / semantic, score 0.500] Style\nuse tabs\n\n", client.calls[0]["prompt"])


class ConsolidationLoopTest(LoopCase):
    def test_end_of_task_calls_maybe_consolidate_with_the_last_role(self) -> None:
        calls = []
        with mock.patch("src.agents.agent.orchestrator.maybe_consolidate",
                        lambda *args: calls.append(args)):
            self.run_task(ScriptedClient(["a", "b", "s"]), "Planner", "Dev", auto_consolidate_memories=True,
                          auto_consolidation_min_clusters=3, auto_consolidation_cooldown_minutes=5)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1:], (str(self.ws), True, 3, 5))
        self.assertEqual(calls[0][0]["provider"], "openai")


if __name__ == "__main__":
    unittest.main()
