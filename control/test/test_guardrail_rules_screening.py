"""Rules written with ``add_guardrail`` / ``set_guardrail_enabled`` screen dispatches, replies and schedules.

Ports the Rust tests that create their rules through ``HubStore::add_guardrail``:
``crates/hub/src/store/tests/guardrails.rs`` (dispatch, parallel and schedule trips) and
``crates/hub/src/store/tests/guardrails_review.rs``. Each test names its source.
"""

from __future__ import annotations

import os
import unittest
from datetime import datetime, timedelta
from unittest import mock

import golden_support as g
from src.agents.store import audit, open_hub, tasks
from src.agents.store import guardrails as gr
from src.agents.store import schedule as schedule_store
from src.agents.store import schedule_gate as gate
from src.agents.store.errors import StoreError
from src.agents.store.messages import get_message, poll_messages, send_message
from src.agents.store.scorecard import is_security_class_op
from src.agents.store.tasks_steps import parse_step
from src.agents.store.wakes import list_wakes, set_wake_policy
from test_schedule_tick import TickCase

TRUE_GATE = [{"kind": "command", "program": "true", "args": [], "check": "exit_code_zero"}]


def deny(*phrases: str) -> dict:
    return {"kind": "deny_phrases", "phrases": list(phrases), "case_insensitive": True}


def step(agent: str, instruction: str) -> dict:
    return parse_step({"agent": agent, "instruction": instruction})


def grouped(agent: str, instruction: str) -> dict:
    return parse_step({"agent": agent, "instruction": instruction, "parallel_group": "g"})


class ScreeningCase(g.TempCaHome, unittest.TestCase):
    """Rust's ``open()``: a fresh hub with ungated wakes and a real workspace dir."""

    def setUp(self) -> None:
        super().setUp()
        publish = mock.patch("src.agents.events.publish", return_value=0)
        publish.start()
        self.addCleanup(publish.stop)
        self.hub = open_hub().__enter__()
        self.addCleanup(self.hub.__exit__, None, None, None)
        set_wake_policy(self.hub, {"default_requires_human_gate": False, "allow_auto_wake": True})
        ws = self.tmp / "ws"
        ws.mkdir()
        self.ws = str(ws)

    def refused(self, work, *args) -> str:
        with self.assertRaises(StoreError) as caught:
            work(self.hub, *args)
        return str(caught.exception)

    def ops(self) -> list[str]:
        return [e["operation"] for e in audit.list_audit_events(self.hub.conn)]

    def say(self, sender: str, text: str, task_id: str) -> dict:
        return send_message(self.hub, sender, "human", "message", text, None, self.ws, task_id)

    def set_created_at(self, message_id: str, created_at: str) -> None:
        """``set_message_created_at`` (a Rust test helper)."""
        self.hub.conn.execute("UPDATE messages SET created_at = ? WHERE id = ?", (created_at, message_id))


class DispatchScreeningTest(ScreeningCase):
    def test_input_guardrail_blocks_task_dispatch_without_sending_or_advancing(self) -> None:
        """tests/guardrails.rs input_guardrail_blocks_task_dispatch_without_sending_or_advancing."""
        gr.add_guardrail(self.hub, "no-destructive", self.ws, gr.INPUT, gr.BLOCKING, deny("rm -rf"))
        task = tasks.create_task(self.hub, "risky", self.ws, [step("dev", "please rm -rf the build dir")], 4, False)
        err = self.refused(tasks.advance_task, task["id"], None, None)
        self.assertIn("input guardrail 'no-destructive' tripped", err)
        after = tasks.get_task(self.hub, task["id"])
        self.assertEqual(after["status"], "pending")
        self.assertIsNone(after["last_message_id"])
        self.assertEqual(poll_messages(self.hub, "dev", False), [])
        self.assertEqual(list_wakes(self.hub, None, False), [])
        self.assertEqual(self.ops().count("guardrail.tripped"), 1)

        other = tasks.create_task(self.hub, "fine", "/other/ws", [step("dev", "please rm -rf the build dir")], 4, False)
        self.assertEqual(tasks.advance_task(self.hub, other["id"], None, None)["status"], "running")

    def test_output_guardrail_blocks_stage_advance_until_the_reply_is_acceptable(self) -> None:
        """tests/guardrails.rs output_guardrail_blocks_stage_advance_until_the_reply_is_acceptable."""
        gr.add_guardrail(self.hub, "must-report", None, gr.OUTPUT, gr.BLOCKING,
                         {"kind": "require_phrases", "phrases": ["tests pass"], "case_insensitive": True})
        task = tasks.create_task(self.hub, "flow", self.ws, [step("dev", "implement"), step("reviewer", "review")],
                                 4, False)
        tasks.advance_task(self.hub, task["id"], None, None)
        self.say("dev", "shipped it, didn't run anything", task["id"])
        self.assertIn("output guardrail 'must-report' tripped", self.refused(tasks.advance_task, task["id"], "dev", None))
        self.assertEqual(tasks.get_task(self.hub, task["id"])["step_index"], 0)
        self.assertEqual(poll_messages(self.hub, "reviewer", False), [])

        self.assertIn("must-report", self.refused(tasks.advance_task, task["id"], "dev", "done"))
        self.say("dev", "Tests pass: 12/12", task["id"])
        self.refused(tasks.advance_task, task["id"], "dev", None)  # the earlier reply still trips
        gr.set_guardrail_enabled(self.hub, gr.list_guardrails(self.hub, None)[0]["id"], False)
        self.assertEqual(tasks.advance_task(self.hub, task["id"], "dev", None)["step_index"], 1)

    def test_output_guardrail_screens_parallel_members_on_completion(self) -> None:
        """tests/guardrails.rs output_guardrail_screens_parallel_members_on_completion."""
        gr.add_guardrail(self.hub, "no-secrets", None, gr.OUTPUT, gr.PARALLEL, {"kind": "no_secrets"})
        task = tasks.create_task(self.hub, "par", self.ws, [grouped("dev_a", "a"), grouped("dev_b", "b")], 4, False)
        tasks.advance_task(self.hub, task["id"], None, None)
        self.say("dev_a", "token is ghp_abcdefghijklmnopqrstuvwxyz0123456789", task["id"])
        err = self.refused(tasks.complete_parallel_member, task["id"], "dev_a", None)
        self.assertIn("credential-shaped", err)
        self.assertNotIn("abcdefghij", err)
        done = tasks.complete_parallel_member(self.hub, task["id"], "dev_b", "clean")
        self.assertEqual(done["open_agents"], ["dev_a"])

    def test_tripped_rows_count_as_security_class_audit_events(self) -> None:
        """tests/guardrails.rs tripped_rows_count_as_security_class_audit_events."""
        self.assertTrue(is_security_class_op("guardrail.tripped"))


class ReviewScreeningTest(ScreeningCase):
    def test_unscoped_task_inherits_only_hub_wide_rules(self) -> None:
        """tests/guardrails_review.rs unscoped_task_inherits_only_hub_wide_rules."""
        gr.add_guardrail(self.hub, "ws-only", self.ws, gr.INPUT, gr.BLOCKING, deny("rm -rf"))
        self.assertEqual(len(gr.list_guardrails(self.hub, None)), 1)
        self.assertEqual(gr.effective_guardrails(self.hub, gr.INPUT, None), [])
        task = tasks.create_task(self.hub, "unscoped", None, [step("dev", "please rm -rf /")], 4, False)
        self.assertEqual(tasks.advance_task(self.hub, task["id"], None, None)["status"], "running")

        gr.add_guardrail(self.hub, "hub-wide", None, gr.INPUT, gr.BLOCKING, deny("force-push"))
        blocked = tasks.create_task(self.hub, "hub", None, [step("dev", "force-push the branch")])
        self.assertIn("hub-wide", self.refused(tasks.advance_task, blocked["id"], None, None))

    def test_queued_parallel_dispatch_does_not_hide_earlier_member_output(self) -> None:
        """tests/guardrails_review.rs queued_parallel_dispatch_does_not_hide_earlier_member_output."""
        gr.add_guardrail(self.hub, "no-secret", None, gr.OUTPUT, gr.BLOCKING, deny("secret"))
        members = [grouped("dev_a", "a"), grouped("dev_b", "b"), grouped("dev_c", "c")]
        task = tasks.create_task(self.hub, "par", self.ws, members, 2, False)
        started = tasks.advance_task(self.hub, task["id"], None, None)
        self.assertEqual(started["open_agents"], ["dev_a", "dev_b"])
        self.assertEqual(started["pending_agents"], ["dev_c"])

        self.say("dev_b", "leaked a secret in the log", task["id"])
        self.say("dev_a", "clean", task["id"])
        after_a = tasks.complete_parallel_member(self.hub, task["id"], "dev_a", None)
        self.assertIn("dev_c", after_a["open_agents"])
        self.assertEqual(after_a["output_watermark_id"], started["output_watermark_id"])
        self.assertNotEqual(after_a["last_message_id"], started["output_watermark_id"])
        self.assertIn("no-secret", self.refused(tasks.complete_parallel_member, task["id"], "dev_b", None))

    def test_parallel_activation_preflights_input_guardrails_before_any_dispatch(self) -> None:
        """tests/guardrails_review.rs parallel_activation_preflights_input_guardrails_before_any_dispatch."""
        gr.add_guardrail(self.hub, "no-destructive", self.ws, gr.INPUT, gr.BLOCKING, deny("rm -rf"))
        task = tasks.create_task(self.hub, "par", self.ws,
                                 [grouped("dev_a", "safe work"), grouped("dev_b", "please rm -rf /tmp")])
        self.assertIn("no-destructive", self.refused(tasks.advance_task, task["id"], None, None))
        after = tasks.get_task(self.hub, task["id"])
        self.assertEqual(after["status"], "pending")
        self.assertIsNone(after["last_message_id"])
        self.assertEqual(poll_messages(self.hub, "dev_a", False), [])
        self.assertEqual(poll_messages(self.hub, "dev_b", False), [])
        self.assertEqual(list_wakes(self.hub, None, False), [])

    def test_parallel_output_watermark_is_stamped_before_member_dispatches(self) -> None:
        """tests/guardrails_review.rs parallel_output_watermark_is_stamped_before_member_dispatches."""
        gr.add_guardrail(self.hub, "no-secret", None, gr.OUTPUT, gr.BLOCKING, deny("secret"))
        task = tasks.create_task(self.hub, "par", self.ws, [grouped("dev_a", "a"), grouped("dev_b", "b")], 4, False)
        started = tasks.advance_task(self.hub, task["id"], None, None)
        watermark = get_message(self.hub, started["output_watermark_id"])
        self.assertEqual((watermark["kind"], watermark["from_agent"]), ("system", "system"))
        self.assertEqual(get_message(self.hub, started["last_message_id"])["kind"], "handoff")
        self.assertNotEqual(started["last_message_id"], started["output_watermark_id"])

        handoff_a = poll_messages(self.hub, "dev_a", False)
        handoff_b = poll_messages(self.hub, "dev_b", False)
        self.assertEqual((len(handoff_a), len(handoff_b)), (1, 1))
        origin = datetime.fromisoformat(watermark["created_at"])

        def at(ms: int) -> str:
            return (origin + timedelta(milliseconds=ms)).isoformat()

        self.set_created_at(handoff_a[0]["id"], at(1))
        self.set_created_at(handoff_b[0]["id"], at(3))
        reply = self.say("dev_a", "leaked a secret while B was still dispatching", task["id"])
        self.set_created_at(reply["id"], at(2))
        self.assertIn("no-secret", self.refused(tasks.complete_parallel_member, task["id"], "dev_a", None))


def passing_os_tool(hub, request: dict, metadata: dict) -> dict:
    return {"status": "ran", "exit_code": 0, "stdout": ""}


class ScheduleScreeningTest(TickCase):
    """The schedule trips of tests/guardrails.rs, with rules from ``add_guardrail``."""

    def setUp(self) -> None:
        super().setUp()
        patch = mock.patch.object(gate, "OS_TOOL_SUBMIT", passing_os_tool)
        patch.start()
        self.addCleanup(patch.stop)

    def ops(self) -> list[str]:
        return [e["operation"] for e in audit.list_audit_events(self.hub.conn)]

    def say(self, task: dict, body: str) -> None:
        send_message(self.hub, "cursor", "system", "message", body, None, task["workspace"], task["id"])

    def test_schedule_input_trip_fails_the_schedule_without_burning_an_attempt(self) -> None:
        """tests/guardrails.rs schedule_input_trip_fails_the_schedule_without_burning_an_attempt."""
        gr.add_guardrail(self.hub, "no-prod", None, gr.INPUT, gr.BLOCKING, deny("deploy to prod"))
        task = self.task(name="g", instruction="deploy to prod now", criteria=TRUE_GATE, timeout=3600, max_attempts=3)
        outcome = self.tick("2020-01-01T00:00:01Z")[0]
        self.assertEqual(outcome["action"], "failed")
        self.assertIn("input guardrail 'no-prod' tripped", outcome["detail"])
        fetched = schedule_store.get_scheduled_task(self.hub, task["id"])
        self.assertEqual((fetched["status"], fetched["attempts"]), ("failed", 0))
        self.assertEqual(poll_messages(self.hub, "cursor", False), [])
        self.assertIn("guardrail.tripped", self.ops())
        self.assertNotIn("schedule.fired", self.ops())

    def test_schedule_output_trip_reprompts_without_evaluating_gates_then_fails_on_final_attempt(self) -> None:
        """tests/guardrails.rs schedule_output_trip_reprompts_without_evaluating_gates_then_fails_on_final_attempt."""
        gr.add_guardrail(self.hub, "terse", None, gr.OUTPUT, gr.BLOCKING, {"kind": "max_chars", "max": 8})
        task = self.task(name="g", instruction="work", criteria=TRUE_GATE, repeat=1, timeout=3600, max_attempts=2)
        self.tick("2020-01-01T00:00:01Z")
        self.say(task, "a very long reply indeed")
        second = self.tick("2020-01-01T00:00:05Z")[0]
        self.assertEqual(second["action"], "dispatched", second)
        self.assertIn("output guardrail 'terse' tripped", second["detail"])
        self.assertIn("guardrail.tripped", self.ops())
        self.assertNotIn("schedule.gate_checked", self.ops())
        self.say(task, "still far too long a reply")
        self.assertEqual(self.tick("2020-01-01T00:00:10Z")[0]["action"], "failed")
        fetched = schedule_store.get_scheduled_task(self.hub, task["id"])
        self.assertEqual((fetched["attempts"], fetched["status"]), (2, "failed"))

    def test_schedule_output_passes_a_clean_reply_through_to_the_gate(self) -> None:
        """tests/guardrails.rs schedule_output_passes_a_clean_reply_through_to_the_gate."""
        gr.add_guardrail(self.hub, "terse", None, gr.OUTPUT, gr.BLOCKING, {"kind": "max_chars", "max": 8})
        task = self.task(name="g", instruction="work", criteria=TRUE_GATE, repeat=1, timeout=3600, max_attempts=2)
        self.tick("2020-01-01T00:00:01Z")
        self.say(task, "done")
        self.assertEqual(self.tick("2020-01-01T00:00:05Z")[0]["action"], "completed")
        self.assertIn("schedule.gate_checked", self.ops())
        self.assertNotIn("guardrail.tripped", self.ops())

    def test_a_disabled_rule_lets_the_schedule_fire(self) -> None:
        """set_guardrail_enabled(false) takes the rule out of the input screen (store/guardrails.rs)."""
        rule = gr.add_guardrail(self.hub, "no-prod", None, gr.INPUT, gr.BLOCKING, deny("deploy to prod"))
        gr.set_guardrail_enabled(self.hub, rule["id"], False)
        self.task(name="g", instruction="deploy to prod now", criteria=TRUE_GATE, timeout=3600)
        self.assertNotEqual(self.tick("2020-01-01T00:00:01Z")[0]["action"], "failed")
        self.assertIn("schedule.fired", self.ops())
        self.assertNotIn("guardrail.tripped", self.ops())


if __name__ == "__main__":
    unittest.main()
