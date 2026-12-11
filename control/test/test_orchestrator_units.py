"""Orchestrator building blocks, ported from the ``#[cfg(test)]`` modules of ``src-tauri/src/agent``:
``suborch.rs``, ``budget.rs``, ``task_state.rs``, ``memory_format.rs``, ``periodic_consolidation.rs``;
plus ``types.rs`` parsing, the memory recall block and the prompt builder."""

from __future__ import annotations

import contextlib
import io
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from src.agents.agent import memory_recall, periodic_consolidation, prompt_builder, suborch
from src.agents.agent.budget import BudgetContext, BudgetStop
from src.agents.agent.memory_format import RecallHit, fit_to_budget, format_prompt
from src.agents.agent.task_state import (
    ChannelClosed,
    InputChannel,
    TaskHandles,
    TaskRegistry,
    is_valid_task_id,
    next_task_id,
    remove_task_mcp_dir,
    task_mcp_file,
)
from src.agents.agent.types import ConfigError, RoleConfig, parse_agent_config, parse_model_config
from src.agents.file_tools import FileTools
from src.agents.memory.text import f32
from src.agents.store import open_hub
from src.agents.store.audit import verify_audit_chain
from src.agents.store.budgets import set_agent_budget, try_consume_budget
from src.agents.store.jsontext import to_compact
from support import TempHome
from test_orchestrator_support import ScriptedClient, model, published


def _role(name: str, provider: str) -> RoleConfig:
    return RoleConfig(name, model(provider))


def _audit_rows(home: Path) -> list[tuple]:
    with open_hub(home) as hub:
        return hub.conn.execute("SELECT operation, root_path, process_json FROM audit_events ORDER BY rowid").fetchall()


class SuborchRustTest(TempHome):
    def invoke(self, roles, invocation, client=None, fanout=None, work_dir=None):
        work_dir = work_dir or str(self.home)
        fanout = fanout if fanout is not None else suborch.Fanout()
        note = suborch.invoke(invocation, "Planner", "do work", roles, client or ScriptedClient(), work_dir,
                              threading.Event(), None, BudgetContext.open("c16"), fanout)
        return note, fanout

    def test_cli_provider_is_unavailable_without_spawning(self) -> None:
        # suborch.rs: cli_provider_is_unavailable_without_spawning
        client = ScriptedClient()
        note, fanout = self.invoke([_role("Router", "opencode")], suborch.SuborchInvocation("Router", "route"), client)
        self.assertIn("unavailable", note)
        self.assertIn("P4 direct-HTTP", note)
        self.assertEqual(fanout.count, 0)
        self.assertEqual(client.calls, [])

    def test_unknown_role_and_fanout_cap_are_notes(self) -> None:
        # suborch.rs: unknown_role_and_fanout_cap_are_notes
        roles = [_role("Router", "openai")]
        unknown, _ = self.invoke(roles, suborch.SuborchInvocation("Missing", "x"))
        self.assertIn("unknown sub-orchestrator", unknown)
        capped, _ = self.invoke(roles, suborch.SuborchInvocation("Router", "x"),
                                fanout=suborch.Fanout(suborch.MAX_FANOUT))
        self.assertIn("fan-out capped", capped)

    def test_success_note_event_and_audit(self) -> None:
        client = ScriptedClient(["bug"])
        note, fanout = self.invoke([_role("Router", "openai")], suborch.SuborchInvocation("router", "classify"), client)
        self.assertEqual(note, "\n\nAgent: do work\n\nSub-orchestrator Router: bug")
        self.assertEqual(fanout.count, 1)
        self.assertEqual(client.calls[0]["source"], "Router")
        self.assertTrue(client.calls[0]["prompt"].startswith("You are specialist Router.\n"))
        self.assertTrue(client.calls[0]["prompt"].endswith("Parent (Planner) said:\ndo work\n\nInstruction:\nclassify"))
        self.assertEqual(published("agent-event")[-1],
                         {"topic": "agent-event", "source": "Planner", "event_type": "thought",
                          "content": "Sub-orchestrator Router: classify"})
        rows = _audit_rows(self.home)
        self.assertEqual(rows[-1][0], "suborch.call")
        self.assertEqual(rows[-1][2], to_compact({"kind": "suborch", "model": "gpt-4o-mini", "parent": "Planner",
                                                  "provider": "openai", "role": "Router", "status": "ok"}))
        self.assertTrue(verify_audit_chain_ok(self.home))

    def test_every_refusal_is_audited_with_its_status(self) -> None:
        roles = [_role("Router", "openai"), _role("Cli", "opencode")]
        self.invoke(roles, suborch.SuborchInvocation("Nope", "x"))
        self.invoke(roles, suborch.SuborchInvocation("Cli", "x"))
        self.invoke(roles, suborch.SuborchInvocation("Router", "x"), fanout=suborch.Fanout(4))
        self.invoke(roles, suborch.SuborchInvocation("Router", "x"), ScriptedClient([RuntimeError("Service UNAVAILABLE")]))
        self.invoke(roles, suborch.SuborchInvocation("Router", "x"), ScriptedClient([RuntimeError("boom")]))
        statuses = [json.loads(row[2])["status"] for row in _audit_rows(self.home)]
        self.assertEqual(statuses, ["unknown_role", "unavailable", "capped", "unavailable", "error"])
        provider = [json.loads(row[2])["provider"] for row in _audit_rows(self.home)]
        self.assertEqual(provider, ["", "opencode", "", "openai", "openai"])

    def test_an_audit_failure_never_fails_the_call(self) -> None:
        # suborch.rs audit(): the store open and record_audit_event results are both ignored.
        for error in (sqlite3.OperationalError("database is locked"), OSError("disk full")):
            with mock.patch.object(suborch, "record_audit_event", side_effect=error):
                note, _ = self.invoke([_role("Router", "openai")], suborch.SuborchInvocation("Router", "x"),
                                      ScriptedClient(["bug"]))
            self.assertEqual(note, "\n\nAgent: do work\n\nSub-orchestrator Router: bug")

    def test_provider_error_note(self) -> None:
        note, fanout = self.invoke([_role("Router", "openai")], suborch.SuborchInvocation("Router", "x"),
                                   ScriptedClient([RuntimeError("boom")]))
        self.assertEqual(note, "\n\nSystem: sub-orchestrator Router error (boom)")
        self.assertEqual(fanout.count, 1)

    def test_budget_stop_is_a_note(self) -> None:
        with open_hub() as hub:
            set_agent_budget(hub, "Router", 1.0)
            try_consume_budget(hub, "Router", 1.0)
        note, fanout = self.invoke([_role("Router", "openai")], suborch.SuborchInvocation("Router", "x"))
        self.assertEqual(note, "\n\nSystem: agent Router is budget-paused (1/1 units); resume_agent required")
        self.assertEqual(fanout.count, 0)

    def test_role_match_is_ascii_case_insensitive_only(self) -> None:
        note, _ = self.invoke([_role("Ärger", "openai")], suborch.SuborchInvocation("äRGER", "x"))
        self.assertIn("unknown sub-orchestrator role äRGER. Available: Ärger.", note)


def verify_audit_chain_ok(home: Path) -> bool:
    with open_hub(home) as hub:
        return verify_audit_chain(hub.conn) > 0


class BudgetRustTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_deny_unless_allowed_stops_when_paused(self) -> None:
        # budget.rs: deny_unless_allowed_stops_when_paused
        with open_hub(self.dir) as hub:
            set_agent_budget(hub, "planner", 1.0)
            try_consume_budget(hub, "planner", 1.0)
        budget = BudgetContext("p10", home=self.dir)
        with self.assertRaises(BudgetStop) as caught:
            budget.deny_unless_allowed("planner")
        self.assertTrue("budget-paused" in str(caught.exception) or "reached its budget" in str(caught.exception))

    def test_gate_fails_closed_when_the_hub_path_is_not_a_directory(self) -> None:
        # budget.rs: gate_fails_closed_when_the_hub_path_is_not_a_directory
        file_path = self.dir / "not-a-hub-directory"
        file_path.write_text("not a directory")
        with self.assertRaises(BudgetStop) as caught:
            BudgetContext("p10", home=file_path).deny_unless_allowed("planner")
        self.assertTrue(str(caught.exception).startswith("budget gate could not open HubStore: io: "))

    def test_unmetered_reserved_then_handoff(self) -> None:
        budget = BudgetContext("p10", home=self.dir)
        budget.deny_unless_allowed("free")  # no budget: unmetered
        with open_hub(self.dir) as hub:
            set_agent_budget(hub, "dev", 1.0)
        budget.deny_unless_allowed("dev")  # reserves the last unit and pauses
        self.assertTrue(budget.is_paused("dev"))
        with self.assertRaises(BudgetStop) as caught:
            budget.handoff_if_paused("dev", "done")
        self.assertEqual(str(caught.exception), "agent dev reached its budget (1/1 units); handoff written")
        handoffs = list((self.dir / "markdown" / "handoffs").glob("*.md"))
        self.assertEqual(len(handoffs), 1)
        self.assertIn("## Completed\n\ndone\n", handoffs[0].read_text())

    def test_over_limit_reservation_writes_the_handoff_in_the_gate(self) -> None:
        with open_hub(self.dir) as hub:
            set_agent_budget(hub, "dev", 0.5)
        with self.assertRaises(BudgetStop) as caught:
            BudgetContext("p10", home=self.dir).deny_unless_allowed("dev")
        self.assertEqual(str(caught.exception), "agent dev reached its budget (0/0.5 units); handoff written")

    def test_shutdown_writes_a_shutdown_handoff_only_when_cancelled(self) -> None:
        budget = BudgetContext("objective", home=self.dir)
        token = threading.Event()
        budget.shutdown_if_cancelled("dev", token, "boom")
        self.assertFalse((self.dir / "markdown" / "handoffs").exists() and
                         any((self.dir / "markdown" / "handoffs").iterdir()))
        token.set()
        budget.shutdown_if_cancelled("dev", token, "Task cancelled")
        files = list((self.dir / "markdown" / "handoffs").glob("*-shutdown.md"))
        self.assertEqual(len(files), 1)
        self.assertIn("- reason: Task cancelled", files[0].read_text())


class TaskStateRustTest(unittest.TestCase):
    def test_task_ids_are_unique(self) -> None:
        # task_state.rs: task_ids_are_unique
        self.assertNotEqual(next_task_id(), next_task_id())
        self.assertRegex(next_task_id(), r"^task-\d+-\d+$")

    def test_task_id_validation_rejects_path_traversal(self) -> None:
        # task_state.rs: task_id_validation_rejects_path_traversal
        self.assertTrue(is_valid_task_id("task-1_2"))
        for bad in ("", "../evil", "a/b", "a b", "é", "a\n", "١٢"):
            self.assertFalse(is_valid_task_id(bad), bad)

    def test_mcp_files_are_scoped_per_task(self) -> None:
        # task_state.rs: mcp_files_are_scoped_per_task
        home = Path("/tmp/ca-home")
        first, second = task_mcp_file(home, "task-a"), task_mcp_file(home, "task-b")
        self.assertNotEqual(first, second)
        self.assertEqual(first, home / "mcp-tasks" / "task-a" / "mcp.json")

    def test_remove_task_mcp_dir_is_best_effort(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = task_mcp_file(Path(tmp), "t")
            path.parent.mkdir(parents=True)
            path.write_text("{}")
            remove_task_mcp_dir(Path(tmp), "t")
            self.assertFalse(path.parent.exists())
            remove_task_mcp_dir(Path(tmp), "t")  # already gone: no error

    def test_cancelling_one_task_leaves_the_other_armed(self) -> None:
        # task_state.rs: cancelling_one_task_leaves_the_other_armed
        registry = TaskRegistry()
        self.assertTrue(registry.register("task-a", TaskHandles()))
        self.assertTrue(registry.register("task-b", TaskHandles()))
        registry.get("task-a").cancellation.set()
        self.assertTrue(registry.get("task-a").cancellation.is_set())
        self.assertFalse(registry.get("task-b").cancellation.is_set())
        self.assertIsNone(registry.get("task-unknown"))
        registry.remove("task-a")
        self.assertEqual(len(registry), 1)

    def test_input_routes_to_the_addressed_task_only(self) -> None:
        # task_state.rs: input_routes_to_the_addressed_task_only
        registry = TaskRegistry()
        registry.register("task-a", TaskHandles())
        registry.register("task-b", TaskHandles())
        registry.get("task-b").inputs.send("hello-b")
        self.assertEqual(registry.get("task-b").inputs.recv(), "hello-b")
        self.assertIsNone(registry.get("task-a").inputs.try_recv())

    def test_duplicate_task_id_does_not_replace_live_handles(self) -> None:
        # task_state.rs: duplicate_task_id_does_not_replace_live_handles
        registry = TaskRegistry()
        first = TaskHandles()
        self.assertTrue(registry.register("task-a", first))
        self.assertFalse(registry.register("task-a", TaskHandles()))
        self.assertIs(registry.get("task-a").cancellation, first.cancellation)

    def test_channel_capacity_one_and_close(self) -> None:
        channel = InputChannel()
        channel.send("one")
        blocked = threading.Event()
        failed: list[BaseException] = []

        def second() -> None:
            blocked.set()
            try:
                channel.send("two")
            except ChannelClosed as err:
                failed.append(err)

        sender = threading.Thread(target=second)
        sender.start()
        blocked.wait(1)
        sender.join(0.1)
        self.assertTrue(sender.is_alive())  # waits for room, as mpsc::Sender::send does
        channel.close()
        sender.join(2)
        self.assertFalse(sender.is_alive())
        self.assertEqual(str(failed[0]), "channel closed")
        self.assertIsNone(channel.recv())
        with self.assertRaises(ChannelClosed):
            channel.send("late")


    def test_channel_cancel_wakes_recv_and_sticks(self) -> None:
        # Not in Rust (B2-FIX-CONTROL 2): cancel wakes a waiting recv and every later one.
        channel = InputChannel()
        got: list[object] = []
        waiter = threading.Thread(target=lambda: got.append(channel.recv()))
        waiter.start()
        waiter.join(0.1)
        self.assertTrue(waiter.is_alive())
        channel.cancel()
        waiter.join(2)
        self.assertEqual(got, [None])
        self.assertIsNone(channel.recv())  # no wait after a cancel
        channel.send("queued")  # the sender side still works until close
        self.assertEqual(channel.recv(), "queued")

class MemoryFormatRustTest(unittest.TestCase):
    @staticmethod
    def hit(title, body):
        return RecallHit("m1", title, body, "workspace", "episodic", 0.5)

    def test_drops_a_hit_that_does_not_fit_and_everything_after_it(self) -> None:
        # memory_format.rs: drops_a_hit_that_does_not_fit_and_everything_after_it
        fitted = fit_to_budget([self.hit(None, "hi"), self.hit("second", "more")], 100)
        self.assertEqual(len(fitted), 1)
        self.assertEqual(fitted[0].body, "hi")

    def test_an_empty_budget_keeps_nothing(self) -> None:
        # memory_format.rs: an_empty_budget_keeps_nothing
        self.assertEqual(fit_to_budget([self.hit(None, "hi")], 80), [])

    def test_truncates_on_char_boundaries_and_marks_the_cut(self) -> None:
        # memory_format.rs: truncates_on_char_boundaries_and_marks_the_cut
        self.assertEqual(fit_to_budget([self.hit(None, "héllo-world")], 84)[0].body, "héll…")

    def test_prompt_uses_untitled_and_three_decimal_scores(self) -> None:
        # memory_format.rs: prompt_uses_untitled_and_three_decimal_scores
        self.assertEqual(format_prompt([self.hit(None, "body")]),
                         "1. [workspace / episodic, score 0.500] Untitled memory\nbody")

    def test_scores_round_as_rust_formats_f32(self) -> None:
        # `{:.3}` of these f32 values, printed by rustc 2026-12: 0.062 0.001 0.002 0.123 0.999
        for value, text in ((0.0625, "0.062"), (0.0005, "0.001"), (0.0015, "0.002"), (0.1235, "0.123"),
                            (0.9995, "0.999")):
            line = format_prompt([RecallHit("m", "t", "b", "global", "semantic", f32(value))])
            self.assertIn(f"score {text}]", line)

    def test_a_wide_float_score_is_rounded_to_f32_first(self) -> None:
        # 0.0025 as f64 prints 0.003, but `0.0025_f32` is 0.0024999999 and `{:.3}` gives 0.002.
        line = format_prompt([RecallHit("m", "t", "b", "global", "semantic", 0.0025)])
        self.assertIn("score 0.002]", line)

    def test_titles_count_in_the_overhead_and_the_budget_shrinks(self) -> None:
        fitted = fit_to_budget([self.hit("abc", "x" * 10), self.hit(None, "y" * 100)], 200)
        self.assertEqual([h.body for h in fitted], ["x" * 10, "y" * 27 + "…"])


class ConsolidationGateRustTest(unittest.TestCase):
    def test_gate_requires_opt_in_and_enough_clusters(self) -> None:
        # periodic_consolidation.rs: gate_requires_opt_in_and_enough_clusters
        gate = periodic_consolidation.gate_allows_attempt
        self.assertFalse(gate(False, 2, 2, None, 60, 1000))
        self.assertFalse(gate(True, 0, 3, None, 60, 1000))
        self.assertFalse(gate(True, 2, 1, None, 60, 1000))
        self.assertTrue(gate(True, 2, 2, None, 60, 1000))

    def test_gate_respects_per_workspace_cooldown(self) -> None:
        # periodic_consolidation.rs: gate_respects_per_workspace_cooldown
        gate = periodic_consolidation.gate_allows_attempt
        self.assertFalse(gate(True, 2, 2, 1000.0, 60, 1000.0))
        self.assertTrue(gate(True, 2, 2, 940.0, 60, 1000.0))


class MaybeConsolidateTest(TempHome):
    def setUp(self) -> None:
        super().setUp()
        periodic_consolidation.reset()
        self.addCleanup(periodic_consolidation.reset)
        self.now = [1000.0]
        patcher = mock.patch.object(periodic_consolidation, "CLOCK", lambda: self.now[0])
        patcher.start()
        self.addCleanup(patcher.stop)
        self.calls: list[tuple] = []
        consolidate = mock.patch.object(periodic_consolidation.consolidation, "consolidate",
                                        lambda cfg, ws, summarizer=None: self.calls.append((cfg, ws, summarizer)))
        consolidate.start()
        self.addCleanup(consolidate.stop)

    def _clusters(self, count: int):
        return mock.patch.object(periodic_consolidation, "_cluster_count", lambda: count)

    def test_opt_in_clusters_and_cooldown(self) -> None:
        maybe = periodic_consolidation.maybe_consolidate
        with self._clusters(2):
            maybe(model(), "/ws", False, 2, 60)
            maybe(model(), "/ws", True, 0, 60)
            self.assertEqual(self.calls, [])
            maybe(model(), "/ws", True, 2, 1)
            self.assertEqual(len(self.calls), 1)
            self.assertEqual(self.calls[0][1], "/ws")
            self.now[0] += 59
            maybe(model(), "/ws", True, 2, 1)
            maybe(model(), "/other", True, 2, 1)  # cooldown is per workspace
            self.assertEqual([c[1] for c in self.calls], ["/ws", "/other"])
            self.now[0] += 1
            maybe(model(), "/ws", True, 2, 1)
            self.assertEqual(len(self.calls), 3)
        with self._clusters(1):
            self.now[0] += 3600
            maybe(model(), "/ws", True, 2, 1)
            self.assertEqual(len(self.calls), 3)

    def test_summarizer_goes_through_the_seam(self) -> None:
        with self._clusters(5):
            periodic_consolidation.maybe_consolidate(model(), "/ws", True, 2, 60)
        from src.agents.agent import llm_seam

        self.assertIs(self.calls[0][2], llm_seam.summarizer)

    def test_failures_never_escape(self) -> None:
        with self._clusters(5), mock.patch.object(periodic_consolidation.consolidation, "consolidate",
                                                  side_effect=RuntimeError("x")):
            periodic_consolidation.maybe_consolidate(model(), "/ws", True, 2, 60)

    def test_cluster_count_reads_the_store(self) -> None:
        self.assertEqual(periodic_consolidation._cluster_count(), 0)


class TypesTest(unittest.TestCase):
    def test_defaults(self) -> None:
        config = parse_agent_config({"roles": [{"name": "Dev", "config": {"provider": "openai", "model": "m"}}],
                                     "work_dir": "/w", "mcp_config": ""})
        self.assertEqual((config.auto_consolidate_memories, config.auto_consolidation_min_clusters,
                          config.auto_consolidation_cooldown_minutes), (False, 2, 60))
        self.assertEqual(config.roles[0].config,
                         {"provider": "openai", "model": "m", "endpoint": None, "endpoint_state": "connected",
                          "prompt_file": None, "rule_file": None, "workflow_file": None, "skill_file": None})

    def test_refusals(self) -> None:
        good = {"roles": [], "work_dir": "/w", "mcp_config": ""}
        for bad, text in (
            (None, "config must be an object"),
            ({**good, "roles": None}, "config.roles must be an array"),
            ({**good, "roles": [1]}, "config.roles[0] must be an object"),
            ({**good, "roles": [{"name": "D", "config": {"provider": "x"}}]}, "config.roles[0].config.model must be a string"),
            ({**good, "work_dir": 3}, "config.work_dir must be a string"),
            ({**good, "mcp_config": None}, "config.mcp_config must be a string"),
            ({**good, "auto_consolidate_memories": 1}, "config.auto_consolidate_memories must be a boolean"),
            ({**good, "auto_consolidation_min_clusters": -1},
             "config.auto_consolidation_min_clusters must be an integer from 0 to 18446744073709551615"),
        ):
            with self.subTest(text=text):
                with self.assertRaises(ConfigError) as caught:
                    parse_agent_config(bad)
                self.assertEqual(str(caught.exception), text)
        with self.assertRaises(ConfigError):
            parse_model_config({"provider": "p", "model": "m", "endpoint_state": "open"})


class RecallAndPromptTest(TempHome):
    def setUp(self) -> None:
        super().setUp()
        quiet = mock.patch.object(memory_recall, "RECALL", lambda hub, q, limit, ws: [])
        quiet.start()
        self.addCleanup(quiet.stop)
        self.ws = self.home / "ws"
        self.ws.mkdir()
        self.tools = FileTools(str(self.ws))

    def _recall(self, hits):
        return mock.patch.object(memory_recall, "RECALL", lambda hub, q, limit, ws: hits[:limit])

    def test_unported_recall_is_skipped(self) -> None:
        prompt: list[str] = []
        err = io.StringIO()
        with contextlib.redirect_stderr(err), mock.patch.object(memory_recall, "RECALL", memory_recall.unported_recall):
            self.assertIsNone(memory_recall.append_recalled_memories(prompt, "task", str(self.ws)))
        self.assertEqual(prompt, [])
        self.assertEqual(err.getvalue(), "Memory recall skipped: not ported yet: search_memories_for_workspace_recall\n")

    def test_recall_block_and_event_payload(self) -> None:
        record = {"id": "m1", "title": None, "body": "use tabs", "scope": "global", "tier": "semantic"}
        with self._recall([(record, f32(0.6651396751403809))]):
            prompt: list[str] = []
            found = memory_recall.append_recalled_memories(prompt, "task", str(self.ws))
        self.assertEqual("".join(prompt), "Recalled Shared Memory (workspace and global; relevance-ranked):\n"
                                          "1. [global / semantic, score 0.665] Untitled memory\nuse tabs\n\n")
        self.assertEqual(found, (5, [{"id": "m1", "title": None, "body": "use tabs", "scope": "global",
                                      "tier": "semantic", "score": 0.6651397}]))

    def test_recall_off_in_settings(self) -> None:
        (self.home / "settings.toml").write_text("schema_version = 1\n\n[storage]\nbackup_retention = 3\n\n"
                                                "[orchestration]\nmemory_recall_enabled = false\n")
        with self._recall([({"id": "m", "title": None, "body": "b", "scope": "global", "tier": "semantic"}, 1.0)]):
            self.assertIsNone(memory_recall.append_recalled_memories([], "task", str(self.ws)))

    def test_prompt_layout(self) -> None:
        (self.ws / "wf.md").write_text("WF")
        (self.ws / ".agent").mkdir()
        (self.ws / ".agent" / "project_memory.md").write_text("PM")
        prompt, recalled = prompt_builder.construct_prompt(
            self.tools, model(workflow_file="wf.md"), "task", "Task: task\n", "SYS", ["Planner", "Dev"], str(self.ws))
        self.assertIsNone(recalled)
        self.assertTrue(prompt.startswith("Workflow:\nWF\n\nProject Memory (Past Tasks and Context):\nPM\n\nSYS\n\n"
                                          "IMPORTANT: If you need clarification from the user"))
        self.assertIn("IMPORTANT: If you need to ask another agent (Planner, Dev), output `[[ASK_AGENT:Role]]` "
                      "followed by your question. e.g. `[[ASK_AGENT:Planner]]. How do I implement X?`\n", prompt)
        self.assertTrue(prompt.endswith("file you intend to write.\n\nTask: task\n"))

    def test_missing_prompt_file_fails(self) -> None:
        with self.assertRaises(prompt_builder.PromptError) as caught:
            prompt_builder.construct_prompt(self.tools, model(prompt_file="nope.md"), "t", "", "S", [], str(self.ws))
        self.assertEqual(str(caught.exception), "Failed to read file nope.md: No such file or directory (os error 2)")

    def test_no_roles_falls_back_to_developer(self) -> None:
        prompt, _ = prompt_builder.construct_prompt(self.tools, model(), "t", "", "S", [], str(self.ws))
        self.assertIn("another agent (), output `[[ASK_AGENT:Role]]` followed by your question. "
                      "e.g. `[[ASK_AGENT:Developer]]", prompt)


if __name__ == "__main__":
    unittest.main()
