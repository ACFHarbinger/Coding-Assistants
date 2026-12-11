"""Guardrails and handoff filters on schedules.

Ports the schedule cases of ``crates/hub/src/store/tests/guardrails.rs`` and
``handoff_filter.rs``. Rules are inserted straight into ``guardrail_rules`` (rule writes belong
to the guardrails lane). Gate commands use ``FakeOsTool`` so nothing runs.
"""

from __future__ import annotations

import json
import uuid
from unittest import mock

from src.agents.store import StoreError, audit
from src.agents.store import schedule as store
from src.agents.store import schedule_gate as gate
from src.agents.store import schedule_handoff as handoff
from test_schedule_tick import AGENT, T0, TickCase, reply

TRUE_GATE = [{"kind": "command", "program": "true", "args": [], "check": "exit_code_zero"}]


def add_rule(hub, name: str, stage: str, spec: dict) -> None:
    hub.conn.execute(
        "INSERT INTO guardrail_rules(id, name, workspace_path, stage, mode, spec_json, enabled, created_at) "
        "VALUES (?, ?, NULL, ?, 'blocking', ?, 1, '2026-01-01T00:00:00Z')",
        (str(uuid.uuid4()), name, stage, json.dumps(spec)))


def passing_os_tool(hub, request: dict, metadata: dict) -> dict:
    return {"status": "ran", "exit_code": 0, "stdout": ""}


class GuardrailTest(TickCase):
    def setUp(self) -> None:
        super().setUp()
        patch = mock.patch.object(gate, "OS_TOOL_SUBMIT", passing_os_tool)
        patch.start()
        self.addCleanup(patch.stop)

    def ops(self) -> list[str]:
        return [e["operation"] for e in audit.list_audit_events(self.hub.conn)]

    def test_schedule_input_trip_fails_the_schedule_without_burning_an_attempt(self) -> None:
        add_rule(self.hub, "no-prod", "input",
                 {"kind": "deny_phrases", "phrases": ["deploy to prod"], "case_insensitive": True})
        task = self.task(name="g", instruction="deploy to prod now", criteria=TRUE_GATE, timeout=3600)
        outcome = self.tick("2020-01-01T00:00:01Z")[0]
        self.assertEqual(outcome["action"], "failed")
        self.assertIn("input guardrail 'no-prod' tripped", outcome["detail"])
        self.assertEqual((self.get(task)["status"], self.get(task)["attempts"]), ("failed", 0))
        self.assertEqual(self.sent(task), [])
        self.assertIn("guardrail.tripped", self.ops())
        self.assertNotIn("schedule.fired", self.ops())

    def test_schedule_output_trip_reprompts_without_gates_then_fails_on_final_attempt(self) -> None:
        add_rule(self.hub, "terse", "output", {"kind": "max_chars", "max": 8})
        task = self.task(name="g", instruction="work", criteria=TRUE_GATE, repeat=1, timeout=3600, max_attempts=2)
        self.tick("2020-01-01T00:00:01Z")
        reply(self.hub, "cursor", task, "a very long reply indeed")
        second = self.tick("2020-01-01T00:00:05Z")[0]
        self.assertEqual(second["action"], "dispatched")
        self.assertIn("output guardrail 'terse' tripped", second["detail"])
        self.assertIn("guardrail.tripped", self.ops())
        self.assertNotIn("schedule.gate_checked", self.ops())
        reply(self.hub, "cursor", task, "still far too long a reply")
        self.assertEqual(self.tick("2020-01-01T00:00:10Z")[0]["action"], "failed")
        self.assertEqual((self.get(task)["attempts"], self.get(task)["status"]), (2, "failed"))

    def test_schedule_output_passes_a_clean_reply_through_to_the_gate(self) -> None:
        add_rule(self.hub, "terse", "output", {"kind": "max_chars", "max": 8})
        task = self.task(name="g", instruction="work", criteria=TRUE_GATE, repeat=1, timeout=3600, max_attempts=2)
        self.tick("2020-01-01T00:00:01Z")
        reply(self.hub, "cursor", task, "done")
        self.assertEqual(self.tick("2020-01-01T00:00:05Z")[0]["action"], "completed")
        self.assertIn("schedule.gate_checked", self.ops())
        self.assertNotIn("guardrail.tripped", self.ops())

    def test_a_corrupt_rule_fails_the_read(self) -> None:
        add_rule(self.hub, "bad", "input", {"kind": "nope"})
        from src.agents.store import schedule_guardrails

        with self.assertRaisesRegex(StoreError, "Conversion error"):
            schedule_guardrails.list_guardrails(self.hub, None)

    def test_a_rule_serde_would_refuse_fails_the_read_and_the_tick(self) -> None:
        # GuardrailSpec deserializes every field: a missing or mistyped one is a conversion
        # error, never a silent default that fails open or trips everything.
        from src.agents.store import schedule_guardrails

        bad_specs = [
            {"kind": "deny_phrases"},
            {"kind": "require_phrases", "phrases": "x"},
            {"kind": "deny_phrases", "phrases": [1]},
            {"kind": "deny_phrases", "phrases": ["x"], "case_insensitive": None},
            {"kind": "max_chars"},
            {"kind": "max_chars", "max": "10"},
            {"kind": "max_chars", "max": -1},
            {"kind": "max_chars", "max": True},
            {"phrases": ["x"]},
            ["deny_phrases"],
        ]
        task = self.task(name="g", instruction="hello world", criteria=TRUE_GATE, timeout=3600)
        for spec in bad_specs:
            with self.subTest(spec=spec):
                self.hub.conn.execute("DELETE FROM guardrail_rules")
                add_rule(self.hub, "bad", "input", spec)
                with self.assertRaisesRegex(StoreError, "Conversion error from type Text at index: 5"):
                    schedule_guardrails.list_guardrails(self.hub, None)
                with self.assertRaises(StoreError):
                    self.tick("2020-01-01T00:00:01Z")
                self.assertEqual((self.get(task)["status"], self.get(task)["attempts"]), ("scheduled", 0))
        self.hub.conn.execute("DELETE FROM guardrail_rules")
        for good in ({"kind": "no_secrets", "extra": 1}, {"kind": "deny_phrases", "phrases": ["x"]},
                     {"kind": "max_chars", "max": 0}):
            with self.subTest(spec=good):
                add_rule(self.hub, "ok", "output", good)
        self.assertEqual(len(schedule_guardrails.list_guardrails(self.hub, None)), 3)

    def test_trip_detail_is_bounded_at_240_chars(self) -> None:
        phrases = [f"forbidden-phrase-number-{n:02d}" for n in range(30)]
        add_rule(self.hub, "wordy", "input", {"kind": "deny_phrases", "phrases": phrases})
        self.task(name="g", instruction=" ".join(phrases), criteria=TRUE_GATE, timeout=3600)
        outcome = self.tick("2020-01-01T00:00:01Z")[0]
        detail = outcome["detail"].split(" tripped: ", 1)[1]
        self.assertEqual(len(detail), 241)
        self.assertTrue(detail.endswith("…"))
        tripped = [e for e in audit.list_audit_events(self.hub.conn) if e["operation"] == "guardrail.tripped"]
        self.assertEqual(json.loads(tripped[0]["process_json"])["detail"], detail)


class HandoffTest(TickCase):
    def test_bad_handoff_options_are_rejected_before_the_row_exists(self) -> None:
        with self.assertRaises(StoreError):
            self.task(handoff_metadata={"agent": "root"}, context_filter="drop_all")
        with self.assertRaises(StoreError):
            self.task(context_filter="drop_all")
        self.assertEqual(store.list_scheduled_tasks(self.hub), [])
        for bad in ("cap:0", "cap:x", "strip_tools,nope"):
            with self.subTest(spec=bad), self.assertRaises(StoreError):
                handoff.validate_context_filter(bad)

    def test_create_commits_handoff_options_with_the_row(self) -> None:
        created = self.task(name="due", instruction="INSTR-SCHED", max_attempts=1,
                            handoff_metadata={"reason": "REASON-SCHED", "priority": 1}, context_filter="strip_tools")
        stored = self.get(created)
        self.assertEqual(stored["context_filter"], "strip_tools")
        self.assertEqual(stored["handoff_metadata"]["reason"], "REASON-SCHED")

    def test_filter_is_opt_in_and_metadata_does_not_change_the_target(self) -> None:
        plain = self.task(name="plain", instruction="INSTR-SCHED", max_attempts=1)
        raw = f"{plain['instruction']}\n\n---\nalpha\nbeta"
        self.assertEqual(handoff.schedule_handoff_body(self.hub, plain, raw), raw)
        filtered = self.task(name="f", instruction="INSTR-SCHED", max_attempts=1,
                             handoff_metadata={"reason": "REASON-SCHED", "priority": "high"}, context_filter="cap:1")
        seeded = handoff.schedule_handoff_body(self.hub, filtered, raw)
        self.assertTrue(seeded.startswith("INSTR-SCHED\n\n---\nPrior context:\n"), seeded)
        self.assertTrue(seeded.endswith("beta"))
        self.assertNotIn("alpha", seeded)
        self.assertNotIn("REASON-SCHED", seeded)
        store.cancel_scheduled_task(self.hub, plain["id"])
        self.tick("2020-01-01T00:00:01Z")
        sent = self.hub.conn.execute("SELECT to_agent, body FROM messages WHERE task_id = ? AND kind = 'handoff'",
                                     (filtered["id"],)).fetchall()
        self.assertEqual(sent, [("cursor", "INSTR-SCHED")])
        meta = [e for e in audit.list_audit_events(self.hub.conn) if e["operation"] == "handoff.metadata"]
        self.assertEqual(len(meta), 1)
        self.assertIn("REASON-SCHED", meta[0]["process_json"])
        self.assertIn("cursor", meta[0]["process_json"])
        self.assertNotIn("INSTR-SCHED", meta[0]["process_json"])

    def test_repeated_schedule_attempts_do_not_reseed_nested_history(self) -> None:
        task = self.task(name="linear schedule", instruction="instruction", target=AGENT, fire_at=T0, repeat=60,
                         timeout=1, max_attempts=32, context_filter="strip_tools")
        for minute in range(16):
            self.tick(f"2020-01-01T00:{minute:02}:01Z")
        bodies = [row[0] for row in self.hub.conn.execute(
            "SELECT body FROM messages WHERE task_id = ? AND kind = 'handoff'", (task["id"],)).fetchall()]
        self.assertEqual(len(bodies), 16)
        for body in bodies:
            self.assertLessEqual(body.count("Prior context:"), 1)
            self.assertLess(len(body), 200 * 16)
