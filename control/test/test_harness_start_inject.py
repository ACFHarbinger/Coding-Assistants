"""One-shot start and inject. Inject cases ported from ``crates/hub/src/harness/inject_tests.rs``;
the provider bridges they reached are fakes here (``agents.harness.bridges``)."""

from __future__ import annotations

import os
from unittest import mock

from src.agents.harness import bridges, inject, start
from src.agents.store import StoreError, budgets, open_hub
from src.shared.errors import JobError
from test_harness_processes import HarnessHome


def _req(harness: str, workspace: str, body: str = "wake up", is_task: bool = False, is_wake: bool = True,
         **extra) -> dict:
    return {"harness": harness, "workspace": workspace, "session_id": None, "message_id": None, "body": body,
            "is_task": is_task, "is_wake": is_wake, "model": None, "effort": None, "kimi_mode": None, **extra}


def _unavailable(_hub, request):
    return {"harness": request["harness"], "pid": None, "status": "unavailable", "detail": "no live session"}


class StartTest(HarnessHome):
    def test_start_spawns_the_explicit_argv_in_the_workspace(self) -> None:
        self.fake("grok")
        ws = str(self.ws)
        result = start.start_harness({"harness": "grok", "workspace": ws, "prompt": "review", "model": "grok-4.6",
                                      "effort": None})
        self.assertEqual((result["harness"], result["status"]), ("grok", "started"))
        call = self.wait_calls(1)[0]
        self.assertEqual(call["argv"][1:], ["--cwd", ws, "--model", "grok-4.6", "review"])
        self.assertEqual(call["cwd"], ws)

    def test_start_reports_a_missing_cli_as_unavailable(self) -> None:
        result = start.start_harness({"harness": "chat", "workspace": str(self.ws), "prompt": "x"})
        self.assertEqual(result, {"harness": "codex", "pid": None, "status": "unavailable",
                                  "detail": "codex unavailable: No such file or directory (os error 2)"})
        with self.assertRaises(StoreError) as caught:
            start.start_harness_owned({"harness": "chat", "workspace": str(self.ws), "prompt": "x"})
        self.assertEqual(str(caught.exception),
                         "invalid argument: codex unavailable: No such file or directory (os error 2)")

    def test_harness_command_per_harness(self) -> None:
        ws = str(self.ws)
        base = {"workspace": ws, "prompt": "p", "session_id": "managed-123e4567-e89b-42d3-a456-426614174000"}
        self.assertEqual(start.harness_command({**base, "harness": "deepseek"}),
                         ["run", "p", "--model", "deepseek/deepseek-v4-flash", "--dir", ws])
        self.assertEqual(start.harness_command({**base, "harness": "opencode"})[3], "opencode-go/glm-5.3")
        self.assertEqual(start.harness_command({**base, "harness": "gemini"})[:4],
                         ["--output-format", "stream-json", "--conversation", base["session_id"]])
        self.assertEqual(start.harness_command({**base, "harness": "muse"})[1:3],
                         ["--session-id", "123e4567-e89b-42d3-a456-426614174000"])
        self.assertEqual(start.harness_command({**base, "harness": "claude"}), ["-p", "p"])
        with self.assertRaisesRegex(StoreError, "unknown harness: nope"):
            start.harness_command({**base, "harness": "nope"})

    def test_cursor_and_kimi_run_the_resolved_program(self) -> None:
        self.fake("cursor-agent", "kimi")
        ws = str(self.ws)
        self.assertEqual(start.start_harness({"harness": "cursor", "workspace": ws, "prompt": "x"})["harness"],
                         "cursor-agent")
        self.assertEqual(start.start_harness({"harness": "kimi", "workspace": ws, "prompt": "x"})["harness"], "kimi")


class InjectTest(HarnessHome):
    def test_task_injection_queues_without_spawning_a_new_harness(self) -> None:  # inject_tests.rs
        result = inject.inject_harness(_req("grok", "/tmp/workspace-for-task-queue", "review this", True, False,
                                            session_id="session-1", message_id="message-1"))
        self.assertEqual((result["status"], result["pid"]), ("queued", None))
        self.assertEqual(self.calls(), [])

    def test_a_chat_task_goes_to_the_codex_bridge_and_its_answer_is_returned(self) -> None:
        # Routing only: inject hands a Chat task to deliver_codex_task and returns its answer unchanged.
        # The Rust case (inject_tests.rs: chat_task_without_a_persisted_thread_is_unavailable_not_spawned)
        # exercises the real Codex delivery, which belongs to the lane that ports that bridge.
        with open_hub() as hub, mock.patch.object(bridges, "deliver_codex_task", _unavailable):
            result = inject.inject_harness_with_store(hub, _req("chat", "/tmp/w", "review this", True, False))
        self.assertEqual(result, {"harness": "chat", "pid": None, "status": "unavailable", "detail": "no live session"})
        self.assertEqual(self.calls(), [])

    def test_an_unported_delivery_bridge_answers_501(self) -> None:
        with open_hub() as hub, self.assertRaises(JobError) as caught:
            inject.inject_harness_with_store(hub, _req("chat", "/tmp/w", "review this", True, False))
        self.assertEqual((str(caught.exception), caught.exception.status), ("not ported yet: deliver_codex_task", 501))

    def test_the_delivery_bridge_gets_the_goal_wrapped_body(self) -> None:
        seen = []
        with open_hub() as hub, mock.patch.object(bridges, "deliver_qwen_task",
                                                  lambda h, r: seen.append(r) or _unavailable(h, r)):
            inject.inject_harness_with_store(hub, _req("qwen", "/tmp/w", "map it", True, False))
        self.assertEqual(seen[0]["body"], "/goal [GOAL] map it")

    def test_opencode_tasks_stay_queued_in_the_inbox(self) -> None:
        with open_hub() as hub:
            result = inject.inject_harness_with_store(hub, _req("deepseek", "/tmp/w", "x", True, False))
        self.assertEqual(result, {"harness": "deepseek", "pid": None, "status": "queued",
                                  "detail": inject.QUEUED_DETAIL})

    def test_a_live_claude_channel_picks_the_task_up_itself(self) -> None:
        with open_hub() as hub, mock.patch.object(bridges, "is_channel_session_live", lambda ws: True):
            result = inject.inject_harness_with_store(hub, _req("claude", "/tmp/w", "x", True, False))
        self.assertEqual((result["status"], result["detail"]), ("queued", inject.CHANNEL_DETAIL))

    def test_claude_wake_spawn_stops_before_the_call_when_the_budget_would_be_exceeded(self) -> None:  # inject_tests
        self.fake("claude")
        with open_hub() as hub:
            budgets.set_agent_budget(hub, "claude", 0.5)
            result = inject.inject_harness_with_store(hub, _req("claude", "/tmp/workspace-claude-budget"))
            self.assertEqual((result["status"], result["pid"]), ("stopped", None))
            self.assertIn("handoff", result["detail"])
            self.assertTrue(budgets.get_budget(hub, "claude")["paused"])
        self.assertEqual(self.calls(), [])

    def test_spawn_gates_allow_an_unmetered_agent(self) -> None:  # claude_/codex_spawn_gate_allows_...
        with open_hub() as hub:
            self.assertIsNone(inject.one_shot_spawn_gate(hub, "claude"))
            self.assertIsNone(inject.one_shot_spawn_gate(hub, "chat"))

    def test_codex_wake_spawn_stops_before_the_call_when_the_budget_would_be_exceeded(self) -> None:  # inject_tests
        with open_hub() as hub:
            budgets.set_agent_budget(hub, "codex", 0.5)
            result = inject.inject_harness_with_store(hub, _req("chat", "/tmp/workspace-codex-budget"))
            self.assertEqual((result["harness"], result["status"], result["pid"]), ("chat", "stopped", None))
            self.assertEqual(result["detail"], "Codex reached its budget (0/0.5 units); handoff written; "
                             "no process was spawned")
            self.assertTrue(budgets.get_budget(hub, "codex")["paused"])

    def test_task_delivery_is_not_spawn_gated(self) -> None:  # codex_/grok_task_delivery_is_not_spawn_gated
        for harness, agent, bridge in (("chat", "codex", "deliver_codex_task"), ("grok", "grok", "deliver_grok_task")):
            with self.subTest(harness=harness), open_hub() as hub, mock.patch.object(bridges, bridge, _unavailable):
                budgets.set_agent_budget(hub, agent, 0.5)
                result = inject.inject_harness_with_store(hub, _req(harness, str(self.ws), "review this", True, False))
                self.assertEqual((result["status"], result["pid"]), ("unavailable", None))
                status = budgets.get_budget(hub, agent)
                self.assertEqual((status["paused"], status["spent_units"]), (False, 0.0))

    def test_one_shot_wakes_stop_before_spawn_when_that_agents_budget_is_stopped(self) -> None:  # inject_tests.rs
        for harness in ("grok", "gemini", "opencode", "deepseek", "vibe", "muse", "cursor", "qwen", "kimi", "hermes"):
            agent = "mistral" if harness == "vibe" else harness
            with self.subTest(harness=harness), open_hub(self.tmp / f"hub-{harness}") as hub:
                budgets.set_agent_budget(hub, agent, 0.5)
                request = _req(harness, f"/tmp/workspace-{harness}-budget")
                stopped = inject.inject_harness_with_store(hub, request)
                self.assertEqual((stopped["harness"], stopped["status"], stopped["pid"]), (harness, "stopped", None))
                self.assertIn(harness, stopped["detail"])
                self.assertIn("handoff", stopped["detail"])
                self.assertTrue(budgets.get_budget(hub, agent)["paused"])
                paused = inject.inject_harness_with_store(hub, request)
                self.assertEqual((paused["status"], paused["pid"]), ("stopped", None))
                self.assertIn("budget-paused", paused["detail"])
        self.assertEqual(self.calls(), [])

    def test_vibe_spawn_checks_the_mistral_roster_budget(self) -> None:  # inject_tests.rs
        with open_hub() as hub:
            budgets.set_agent_budget(hub, "mistral", 0.5)
            stopped = inject.one_shot_spawn_gate(hub, "vibe")
            self.assertEqual((stopped["harness"], stopped["status"]), ("vibe", "stopped"))
            self.assertTrue(budgets.get_budget(hub, "mistral")["paused"])
            self.assertIsNone(budgets.get_budget(hub, "vibe"))

    def test_kimi_task_slash_bodies_skip_the_hub_goal_wrapper(self) -> None:  # inject_tests.rs (body half)
        swarm = _req("kimi", "/w", "map the repo", True, False, kimi_mode="swarm")
        self.assertEqual(inject.task_delivery_body("kimi", swarm), "map the repo")
        self.assertEqual(inject.task_delivery_body("kimi", {**swarm, "body": "/goal status"}), "/goal status")
        self.assertEqual(inject.task_delivery_body("kimi", {**swarm, "kimi_mode": None}), "/goal [GOAL] map the repo")
        self.assertEqual(inject.task_delivery_body("grok", swarm), "/goal [GOAL] map the repo")
        self.assertEqual(inject.task_delivery_body("kimi", {**swarm, "is_wake": True}), "/goal [GOAL] map the repo")

    def test_a_wake_spawns_the_cli_with_a_wake_prompt(self) -> None:
        self.fake("muse")
        ws = str(self.ws)
        with open_hub() as hub:
            result = inject.inject_harness_with_store(hub, _req("muse", ws, "check CI", model="m1"))
        self.assertEqual(result["status"], "spawned")
        self.assertEqual(result["harness"], "muse")
        self.assertEqual(self.wait_calls(1)[0]["argv"][1:], ["exec", "--model", "m1", "--workspace", ws,
                                                             "[WAKE] check CI"])

    def test_a_task_wake_spawns_with_the_goal_body_and_no_wake_tag(self) -> None:
        self.fake("kimi")
        ws = str(self.ws)
        with open_hub() as hub:
            inject.inject_harness_with_store(hub, _req("kimi", ws, "fix it", True, True, session_id="managed-s1"))
        self.assertEqual(self.wait_calls(1)[0]["argv"][1:], ["--session", "s1", "-p", "/goal [GOAL] fix it",
                                                             "--output-format", "stream-json"])

    def test_refusals(self) -> None:
        with self.assertRaisesRegex(StoreError, "^invalid argument: inject body must not be empty$"):
            inject.inject_harness(_req("grok", "/w", "  "))
        with self.assertRaisesRegex(StoreError, "^invalid argument: workspace path must be absolute$"):
            inject.inject_harness(_req("grok", "rel", "x"))
        with self.assertRaisesRegex(StoreError, "unknown harness: nope"):
            inject.inject_harness(_req("nope", "rel", "  "))

    def test_a_missing_cli_wake_is_unavailable(self) -> None:
        self.assertNotIn("grok", os.listdir(self.bin))
        result = inject.inject_harness(_req("grok", str(self.ws)))
        self.assertEqual((result["status"], result["pid"]), ("unavailable", None))


if __name__ == "__main__":
    import unittest

    unittest.main()
