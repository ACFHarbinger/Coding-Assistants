"""Schedule tick, dispatch, pause and the in-app quota pause.

Ports ``crates/hub/src/store/tests/schedule_tick.rs``, ``schedule_pause.rs``, parts of
``schedule_tick_races.rs`` / ``schedule_delivery.rs`` / ``schedule_gate.rs``, the races in
``schedule/tick.rs`` and ``src-tauri/src/commands/tests/schedule_poller.rs``. A reply is a row
inserted straight into ``messages`` (``send_message`` belongs to the messages lane).
"""

from __future__ import annotations

import json
import unittest
import uuid
from unittest import mock

from src.agents.store import StoreError, audit, open_hub
from src.agents.store import agents as store_agents
from src.agents.store import schedule as store
from src.agents.store import schedule_gate as gate
from src.agents.store import schedule_tick as tick
from src.agents.store import team
from src.agents.store.clock import now_rfc3339
from test_schedule_store import AGENT, TEAM, StoreCase, make, record_metrics

T0 = "2020-01-01T00:00:00Z"


def reply(hub, from_agent: str, task: dict, body: str = "done") -> None:
    hub.conn.execute(
        "INSERT INTO messages(id, from_agent, to_agent, workspace_path, task_id, kind, status, subject, body, "
        "created_at, acked_at) VALUES (?, ?, 'system', ?, ?, 'message', 'pending', NULL, ?, ?, NULL)",
        (str(uuid.uuid4()), from_agent, task["workspace"], task["id"], body, now_rfc3339()))


def quota(status: str, remaining: int | None, detail: str | None = None):
    windows = [] if remaining is None else [{"label": "5h", "remaining_percent": remaining}]
    return lambda agent_id: {"agent_id": agent_id, "status": status, "detail": detail, "windows": windows}


class TickCase(StoreCase):
    def setUp(self) -> None:
        super().setUp()
        self.ws = self.tmp / "ws"
        self.ws.mkdir()
        publish = mock.patch("src.agents.events.publish", return_value=0)
        publish.start()
        self.addCleanup(publish.stop)

    def task(self, **kw) -> dict:
        kw.setdefault("instruction", "do the thing")
        kw.setdefault("target", AGENT)
        kw.setdefault("fire_at", T0)
        return make(self.hub, workspace=str(self.ws), **kw)

    def tick(self, now: str) -> list[dict]:
        return tick.tick_scheduled_tasks(self.hub, now)["outcomes"]

    def get(self, task: dict) -> dict:
        return store.get_scheduled_task(self.hub, task["id"])

    def sent(self, task: dict) -> list[tuple[str, str]]:
        return self.hub.conn.execute("SELECT to_agent, subject FROM messages WHERE task_id = ? AND from_agent = "
                                     "'system' ORDER BY created_at", (task["id"],)).fetchall()


class TickTest(TickCase):
    def test_one_shot_task_fires_once_and_completes(self) -> None:
        task = self.task(timeout=3600)
        outcomes = self.tick(now_rfc3339())
        self.assertEqual([o["action"] for o in outcomes], ["completed"])
        self.assertEqual((self.get(task)["status"], self.get(task)["attempts"]), ("completed", 1))
        self.assertEqual(self.sent(task), [("cursor", "[schedule] n#1")])
        wakes = self.hub.conn.execute("SELECT target_agent, status FROM wake_requests").fetchall()
        self.assertEqual(wakes, [("cursor", "pending")])
        self.assertTrue(list((self.ca_home / "wake").glob("*.json")))
        operations = [e["operation"] for e in audit.list_audit_events(self.hub.conn)]
        self.assertIn("schedule.fired", operations)
        self.assertIn("schedule.completed", operations)

    def test_active_task_waits_when_no_response_and_not_timed_out(self) -> None:
        task = self.task(repeat=900, timeout=3600, max_attempts=5)
        self.assertEqual(self.tick("2020-01-01T00:00:01Z")[0]["action"], "dispatched")
        self.assertEqual(self.tick("2020-01-01T00:10:00Z")[0]["action"], "waiting")
        self.assertEqual((self.get(task)["status"], self.get(task)["attempts"]), ("active", 1))

    def test_active_task_re_prompts_after_response_timeout_elapses(self) -> None:
        task = self.task(repeat=60, timeout=120, max_attempts=5)
        self.tick("2020-01-01T00:00:01Z")
        self.assertEqual(self.tick("2020-01-01T00:03:21Z")[0]["action"], "dispatched")
        self.assertEqual(self.get(task)["attempts"], 2)
        self.assertEqual([s for _, s in self.sent(task)], ["[schedule] n#1", "[schedule] n#2"])

    def test_active_task_completes_once_target_responds_and_gate_passes(self) -> None:
        task = self.task(repeat=60, timeout=3600, max_attempts=5)
        self.tick("2020-01-01T00:00:01Z")
        reply(self.hub, "cursor", task)
        self.assertEqual(self.tick("2020-01-01T00:00:05Z")[0]["action"], "completed")
        self.assertEqual(self.get(task)["status"], "completed")

    def test_max_attempts_reached_marks_task_failed(self) -> None:
        task = self.task(repeat=1, timeout=1, max_attempts=2)
        self.tick("2020-01-01T00:00:01Z")
        self.tick("2020-01-01T00:00:03Z")
        outcome = self.tick("2020-01-01T00:00:05Z")[0]
        self.assertEqual(outcome["action"], "failed")
        self.assertEqual(self.get(task)["status"], "failed")
        self.assertGreaterEqual(self.get(task)["attempts"], 2)

    def test_deadline_reached_marks_task_failed_before_any_other_check(self) -> None:
        task = self.task(target=TEAM, repeat=60, timeout=3600, max_attempts=100, deadline=T0)
        self.assertEqual(self.tick("2020-01-01T00:00:01Z")[0]["action"], "failed")
        self.assertEqual(self.get(task)["status"], "failed")

    def test_credit_allowance_exhausted_pauses_rather_than_fails(self) -> None:
        task = self.task(target=TEAM, repeat=60, timeout=3600, max_attempts=5,
                         budget={"credit_allowance": 1.0, "credit_spent": 1.0, "stop_on_quota_exhausted": False})
        self.assertEqual(self.tick("2020-01-01T00:00:01Z")[0]["action"], "paused")
        self.assertEqual(self.get(task)["status"], "paused")

    def test_team_target_requires_all_roster_members_to_respond(self) -> None:
        for agent_id, name in (("grok", "Grok"), ("cursor", "Cursor")):
            store_agents.upsert_agent(self.hub, agent_id, name)
            team.set_team_member(self.hub, agent_id, True)
        task = self.task(target=TEAM, repeat=1, timeout=3600, max_attempts=5)
        self.tick("2020-01-01T00:00:01Z")
        self.assertEqual(sorted(to for to, _ in self.sent(task)), ["cursor", "grok"])
        reply(self.hub, "grok", task)
        self.assertEqual(self.tick("2020-01-01T00:00:05Z")[0]["action"], "waiting")
        reply(self.hub, "cursor", task)
        self.assertEqual(self.tick("2020-01-01T00:00:06Z")[0]["action"], "completed")

    def test_final_in_flight_attempt_can_succeed_when_max_attempts_is_one(self) -> None:
        task = self.task(repeat=60, timeout=3600, max_attempts=1)
        self.tick("2020-01-01T00:00:01Z")
        reply(self.hub, "cursor", task)
        self.assertEqual(self.tick("2020-01-01T00:00:05Z")[0]["action"], "completed")
        self.assertEqual((self.get(task)["status"], self.get(task)["attempts"]), ("completed", 1))

    def test_max_attempts_one_waits_then_times_out_without_another_dispatch(self) -> None:
        task = self.task(repeat=60, timeout=30, max_attempts=1)
        self.assertEqual(self.tick("2020-01-01T00:00:01Z")[0]["action"], "dispatched")
        self.assertEqual(self.tick("2020-01-01T00:00:20Z")[0]["action"], "waiting")
        self.assertEqual((self.get(task)["status"], self.get(task)["attempts"]), ("active", 1))
        outcome = self.tick("2020-01-01T00:00:40Z")[0]
        self.assertEqual(outcome["action"], "failed")
        self.assertIn("max_attempts", outcome["detail"])
        self.assertEqual((self.get(task)["status"], self.get(task)["attempts"]), ("failed", 1))

    def test_timeout_shorter_than_repeat_interval_does_not_dispatch_early(self) -> None:
        task = self.task(repeat=300, timeout=30, max_attempts=5)
        self.tick("2020-01-01T00:00:01Z")
        outcome = self.tick("2020-01-01T00:01:01Z")[0]
        self.assertEqual(outcome["action"], "waiting")
        self.assertIn("repeat interval", outcome["detail"])
        self.assertEqual(self.get(task)["attempts"], 1)

    def test_tick_rejects_invalid_now_timestamp(self) -> None:
        self.task(target=TEAM)
        with self.assertRaisesRegex(StoreError, "^invalid argument: now must be an RFC3339 timestamp$"):
            self.tick("not-a-timestamp")


class RaceAndDeliveryTest(TickCase):
    def test_stale_tick_waits_for_one_shot_delivery_even_after_response_timeout(self) -> None:
        task = self.task(timeout=1)
        self.assertEqual(tick.claim_schedule_dispatch(self.hub, task, "2020-01-01T00:00:01.000Z", "work"), 1)
        active = self.get(task)
        self.assertEqual(tick._tick_one(self.hub, active, "2020-01-01T00:00:03.000Z")["action"], "waiting")
        self.assertEqual((self.get(task)["attempts"], self.get(task)["status"]), (1, "active"))

    def test_stale_finish_does_not_complete_a_newer_attempt(self) -> None:
        task = self.task(repeat=60, timeout=3600)
        tick.claim_schedule_dispatch(self.hub, task, "2020-01-01T00:00:01.000Z", "work")
        self.assertEqual(tick._finish(self.hub, task, "completed", "old gate result")["action"], "noop")
        self.assertEqual(self.get(task)["status"], "active")

    def test_a_stale_snapshot_cannot_claim_twice(self) -> None:
        task = self.task(repeat=60, timeout=3600)
        self.assertEqual(tick.claim_schedule_dispatch(self.hub, task, "2020-01-01T00:00:01.000Z", "work"), 1)
        self.assertIsNone(tick.claim_schedule_dispatch(self.hub, task, "2020-01-01T00:00:01.000Z", "work"))

    def test_undelivered_outbox_retries_without_consuming_another_attempt(self) -> None:
        task = self.task(repeat=60, timeout=3600)
        tick.claim_schedule_dispatch(self.hub, task, "2020-01-01T00:00:01.000Z", "work")
        self.assertEqual(self.sent(task), [])
        self.tick("2020-01-01T00:00:02Z")
        self.assertEqual(self.sent(task), [("cursor", "[schedule] n#1")])
        self.assertEqual(self.get(task)["attempts"], 1)
        self.tick("2020-01-01T00:00:03Z")
        self.assertEqual(len(self.sent(task)), 1)

    def test_cancel_before_outbox_drain_does_not_send(self) -> None:
        task = self.task(repeat=60, timeout=3600)
        tick.claim_schedule_dispatch(self.hub, task, "2020-01-01T00:00:01.000Z", "work")
        store.cancel_scheduled_task(self.hub, task["id"])
        self.tick("2020-01-01T00:00:02Z")
        self.assertEqual(self.sent(task), [])

    def test_corrupt_target_json_is_quarantined_and_never_dispatched(self) -> None:
        task = self.task(repeat=60)
        self.hub.conn.execute("UPDATE scheduled_tasks SET target_json = '{' WHERE id = ?", (task["id"],))
        self.tick("2020-01-01T00:00:01Z")
        self.assertEqual(self.sent(task), [])
        status = self.hub.conn.execute("SELECT status FROM scheduled_tasks WHERE id = ?", (task["id"],)).fetchone()
        self.assertEqual(status[0], "failed")

    def test_recovered_outbox_obeys_deadline_before_sending(self) -> None:
        task = self.task(repeat=60, deadline="2020-01-01T00:00:02Z")
        tick.claim_schedule_dispatch(self.hub, task, "2020-01-01T00:00:01.000Z", "work")
        self.tick("2020-01-01T00:00:03Z")
        self.assertEqual(self.sent(task), [])
        self.assertEqual(self.get(task)["status"], "failed")


class PauseTest(TickCase):
    def due(self, stop_on_quota: bool = True) -> dict:
        return self.task(repeat=60, timeout=3600, max_attempts=5,
                         budget={"credit_allowance": None, "credit_spent": 0.0,
                                 "stop_on_quota_exhausted": stop_on_quota})

    def test_pause_marks_paused_and_drops_it_from_due(self) -> None:
        task = self.due()
        outcome = tick.pause_scheduled_task(self.hub, task["id"], "live quota exhausted (5h remaining 0%)")
        self.assertEqual(outcome["action"], "paused")
        self.assertEqual(self.get(task)["status"], "paused")
        self.assertEqual(store.due_scheduled_tasks(self.hub, "2020-01-01T00:00:01Z"), [])

    def test_cancel_still_wins_after_a_quota_pause(self) -> None:
        task = self.due()
        tick.pause_scheduled_task(self.hub, task["id"], "quota")
        self.assertEqual(store.cancel_scheduled_task(self.hub, task["id"])["status"], "cancelled")

    def test_pause_is_a_noop_on_an_already_cancelled_row(self) -> None:
        task = self.due()
        store.cancel_scheduled_task(self.hub, task["id"])
        self.assertEqual(tick.pause_scheduled_task(self.hub, task["id"], "quota")["action"], "noop")
        self.assertEqual(self.get(task)["status"], "cancelled")

    def test_stale_tick_cannot_resurrect_a_quota_paused_row(self) -> None:
        task = self.due()
        tick.pause_scheduled_task(self.hub, task["id"], "quota")
        self.assertFalse(store.transition_live_schedule(self.hub, task["id"], "active", "2020-01-01T00:00:01Z",
                                                        task["attempts"]))
        self.assertEqual(self.get(task)["status"], "paused")

    def test_pending_outbox_is_not_sent_after_quota_pause(self) -> None:
        task = self.due()
        tick.claim_schedule_dispatch(self.hub, task, "2020-01-01T00:00:01.000Z", task["instruction"])
        tick.pause_scheduled_task(self.hub, task["id"], "quota")
        self.tick("2020-01-01T00:00:02Z")
        self.assertEqual(self.sent(task), [])
        self.assertEqual(self.get(task)["status"], "paused")

    def test_exhausted_quota_pauses_and_does_not_dispatch(self) -> None:
        task = self.due()
        outcomes = tick.tick_in_app(self.hub, "2020-01-01T00:00:01Z", quota("ok", 0))["outcomes"]
        self.assertEqual(outcomes[0]["detail"], "live quota exhausted (5h remaining 0%)")
        self.assertNotIn("dispatched", [o["action"] for o in outcomes])
        self.assertEqual((self.get(task)["status"], self.get(task)["attempts"]), ("paused", 0))

    def test_available_quota_still_uses_shared_tick(self) -> None:
        task = self.due()
        outcomes = tick.tick_in_app(self.hub, "2020-01-01T00:00:01Z", quota("ok", 42))["outcomes"]
        self.assertIn("dispatched", [o["action"] for o in outcomes])
        self.assertEqual((self.get(task)["status"], self.get(task)["attempts"]), ("active", 1))

    def test_unavailable_quota_does_not_invent_a_stop(self) -> None:
        task = self.due()
        probe = quota("unavailable", None, "no machine-readable usage surface")
        outcomes = tick.tick_in_app(self.hub, "2020-01-01T00:00:01Z", probe)["outcomes"]
        self.assertEqual([o["action"] for o in outcomes], ["dispatched"])
        self.assertEqual(self.get(task)["attempts"], 1)
        # The default probe (lane P9 not ported yet) never pauses either.
        self.assertEqual(tick.classify_quota(tick.unported_quota_probe("cursor"))["state"], "unavailable")

    def test_exhausted_wins_over_unavailable_and_available(self) -> None:
        states = [{"state": "unavailable", "reason": "unknown"}, {"state": "available"},
                  {"state": "exhausted", "window_label": "7d", "remaining_percent": 0}]
        self.assertEqual(tick.target_quota_state(states),
                         {"state": "exhausted", "window_label": "7d", "remaining_percent": 0})
        self.assertEqual(tick.target_quota_state(states[:2]), {"state": "available"})
        self.assertEqual(tick.target_quota_state(states[:1]), {"state": "unavailable", "reason": "unknown"})
        self.assertEqual(tick.target_quota_state([]),
                         {"state": "unavailable", "reason": "no live quota measurement"})

    def test_classify_quota_keeps_an_empty_detail_as_rust_does(self) -> None:
        self.assertEqual(tick.classify_quota({"status": "error", "detail": "", "windows": []}),
                         {"state": "unavailable", "reason": ""})
        self.assertEqual(tick.classify_quota({"status": "ok", "detail": "", "windows": []}),
                         {"state": "unavailable", "reason": ""})
        self.assertEqual(tick.classify_quota({"status": "error", "detail": None, "windows": []})["reason"],
                         "quota status is error")

    def test_stop_on_quota_exhausted_false_ignores_an_empty_window(self) -> None:
        task = self.due(stop_on_quota=False)
        outcomes = tick.tick_in_app(self.hub, "2020-01-01T00:00:01Z", quota("ok", 0))["outcomes"]
        self.assertEqual([o["action"] for o in outcomes], ["dispatched"])
        self.assertEqual(self.get(task)["status"], "active")


def fake_wc(hub, request: dict, metadata: dict) -> dict:
    """An ``os_tool`` stand-in that answers ``wc -l <file>`` the way coreutils does."""
    assert request["program"] == "wc", request
    path = request["args"][1]
    with open(path, "rb") as handle:
        count = handle.read().count(b"\n")
    return {"status": "ran", "exit_code": 0, "stdout": f"{count} {path}\n"}


class FakeOsTool:
    """Stands in for the unported ``os_tool``: every submit becomes an ``os_tool.proposed`` row
    (pending), and ``approve`` records the ``os_tool.ran`` row the gate reads back."""

    def __init__(self) -> None:
        self.submits = 0

    def __call__(self, hub, request: dict, metadata: dict) -> dict:
        self.submits += 1
        event = audit.record_audit_event(hub, request["workspace"], request["workspace"], "os_tool.proposed",
                                         json.dumps({"program": request["program"], "args": request["args"],
                                                     **metadata}))
        return {"status": "needs_approval", "reason": "awaiting approval", "audit_id": event["id"]}

    @staticmethod
    def approve(hub, proposal_id: str, exit_code: int, stdout: str = "") -> None:
        audit.set_audit_status(hub.conn, proposal_id, "approved")
        audit.record_audit_event(hub, "/", "/", "os_tool.ran", json.dumps(
            {"proposed_id": proposal_id, "exit_code": exit_code, "timed_out": False, "stdout_preview": stdout}))


def proposals(hub) -> list[dict]:
    return [e for e in audit.list_audit_events(hub.conn) if e["operation"] == "os_tool.proposed"]


class GateApprovalTest(TickCase):
    """Ports ``schedule_gate.rs`` (approval cases) and ``schedule_gate_resume.rs``."""

    def setUp(self) -> None:
        super().setUp()
        self.os_tool = FakeOsTool()
        patch = mock.patch.object(gate, "OS_TOOL_SUBMIT", self.os_tool)
        patch.start()
        self.addCleanup(patch.stop)

    def command_task(self, **kw) -> dict:
        kw.setdefault("target", TEAM)
        kw.setdefault("fire_at", "2026-10-20T00:00:00Z")
        return self.task(criteria=[{"kind": "command", "program": "cargo", "args": ["--version"],
                                    "check": "exit_code_zero"}], **kw)

    def test_pending_gate_proposal_is_reused_then_its_approved_run_is_consumed(self) -> None:
        task = self.command_task()
        first = gate.evaluate_gate_criteria(self.hub, task, [])
        self.assertEqual((first["passed"], first["pending"]), (False, True))
        audit_id = first["outcomes"][0]["audit_id"]
        second = gate.evaluate_gate_criteria(self.hub, task, [])
        self.assertEqual((second["pending"], second["outcomes"][0]["audit_id"]), (True, audit_id))
        self.assertEqual((len(proposals(self.hub)), self.os_tool.submits), (1, 1))
        FakeOsTool.approve(self.hub, audit_id, 0, "cargo 1.0")
        third = gate.evaluate_gate_criteria(self.hub, task, [])
        self.assertEqual((third["passed"], third["pending"]), (True, False))
        self.assertIn("approved", third["outcomes"][0]["detail"])
        self.assertEqual(len(proposals(self.hub)), 1)

    def test_quarantined_gate_proposal_fails_closed_without_resubmitting(self) -> None:
        task = self.command_task()
        audit_id = gate.evaluate_gate_criteria(self.hub, task, [])["outcomes"][0]["audit_id"]
        audit.set_audit_status(self.hub.conn, audit_id, "quarantined")
        denied = gate.evaluate_gate_criteria(self.hub, task, [])
        self.assertEqual((denied["passed"], denied["pending"]), (False, False))
        self.assertIn("denied", denied["outcomes"][0]["detail"])
        self.assertEqual(len(proposals(self.hub)), 1)

    def test_approved_but_failed_run_is_reported_as_failure_not_pending(self) -> None:
        task = self.command_task()
        audit_id = gate.evaluate_gate_criteria(self.hub, task, [])["outcomes"][0]["audit_id"]
        FakeOsTool.approve(self.hub, audit_id, 101)
        failed = gate.evaluate_gate_criteria(self.hub, task, [])
        self.assertEqual((failed["passed"], failed["pending"]), (False, False))
        self.assertIn("approved exit=Some(101)", failed["outcomes"][0]["detail"])
        self.assertEqual(len(proposals(self.hub)), 1)

    def test_final_attempt_pending_gate_waits_without_consuming_attempts_or_resubmitting(self) -> None:
        task = self.command_task(target=AGENT, fire_at=T0, repeat=1, timeout=3600, max_attempts=1)
        self.tick("2020-01-01T00:00:01Z")
        reply(self.hub, "cursor", task)
        first = self.tick("2020-01-01T00:00:05Z")[0]
        self.assertEqual(first["action"], "waiting")
        self.assertIn("awaiting approval", first["detail"])
        self.assertEqual(self.tick("2020-01-01T00:00:06Z")[0]["action"], "waiting")
        self.assertEqual((self.get(task)["attempts"], self.get(task)["status"]), (1, "active"))
        found = proposals(self.hub)
        self.assertEqual(len(found), 1)
        FakeOsTool.approve(self.hub, found[0]["id"], 0)
        self.assertEqual(self.tick("2020-01-01T00:00:07Z")[0]["action"], "completed")
        self.assertEqual((self.get(task)["status"], self.get(task)["attempts"]), ("completed", 1))


class GateTest(TickCase):
    """Gate criteria. ``os_tool`` is not ported: command checks (``max_lines_per_file`` runs ``wc``
    through it too) wait as pending unless ``OS_TOOL_SUBMIT`` is set."""

    def with_wc(self):
        return mock.patch.object(gate, "OS_TOOL_SUBMIT", fake_wc)

    def test_empty_gate_criteria_always_passes(self) -> None:
        task = self.task()
        self.assertTrue(gate.evaluate_gate_criteria(self.hub, task, ["cursor"])["passed"])

    def test_max_lines_per_file_flags_only_the_file_over_the_cap(self) -> None:
        (self.ws / "big.rs").write_text("x\n" * 5)
        (self.ws / "small.rs").write_text("x\n")
        (self.ws / "skip.ts").write_text("x\n" * 9)
        task = self.task(criteria=[{"kind": "max_lines_per_file", "max_lines": 3, "globs": ["**/*.rs"]}])
        pending = gate.evaluate_gate_criteria(self.hub, task, ["cursor"])
        self.assertEqual((pending["passed"], pending["pending"]), (False, True))
        with self.with_wc():
            result = gate.evaluate_gate_criteria(self.hub, task, ["cursor"])
            self.assertFalse(result["passed"])
            self.assertIn("big.rs", result["outcomes"][0]["detail"])
            self.assertNotIn("small.rs", result["outcomes"][0]["detail"])
            (self.ws / "big.rs").write_text("x\n")
            self.assertTrue(gate.evaluate_gate_criteria(self.hub, task, ["cursor"])["passed"])

    def test_min_tokens_written_measures_delta_from_baseline(self) -> None:
        record_metrics(self.hub, "cursor", 100)
        task = self.task(criteria=[{"kind": "min_tokens_written", "min_tokens": 50}])
        self.assertFalse(gate.evaluate_gate_criteria(self.hub, task, ["cursor"])["passed"])
        self.hub.conn.execute("UPDATE agent_metrics SET tokens_used = 160 WHERE agent_id = 'cursor'")
        self.assertTrue(gate.evaluate_gate_criteria(self.hub, task, ["cursor"])["passed"])

    def test_empty_token_baseline_fails_closed(self) -> None:
        task = self.task(criteria=[{"kind": "min_tokens_written", "min_tokens": 1}])
        self.assertFalse(gate.evaluate_gate_criteria(self.hub, task, ["cursor"])["passed"])

    def test_any_combinator_passes_when_one_criterion_passes(self) -> None:
        (self.ws / "a.rs").write_text("x\n")
        task = self.task(combinator="any", criteria=[
            {"kind": "min_tokens_written", "min_tokens": 1},
            {"kind": "max_lines_per_file", "max_lines": 5, "globs": ["**/*.rs"]}])
        with self.with_wc():
            self.assertTrue(gate.evaluate_gate_criteria(self.hub, task, ["cursor"])["passed"])

    def test_missing_workspace_fails_the_gate_instead_of_erroring_or_passing(self) -> None:
        task = self.task(criteria=[{"kind": "max_lines_per_file", "max_lines": 5, "globs": ["**/*.rs"]}])
        self.ws.rmdir()
        self.assertFalse(gate.evaluate_gate_criteria(self.hub, task, ["cursor"])["passed"])

    def test_command_gate_waits_while_os_tool_is_not_ported(self) -> None:
        task = self.task(repeat=1, timeout=3600, max_attempts=5,
                         criteria=[{"kind": "command", "program": "false", "args": [], "check": "exit_code_zero"}])
        self.assertIsNone(gate.OS_TOOL_SUBMIT)
        self.tick("2020-01-01T00:00:01Z")
        reply(self.hub, "cursor", task)
        outcome = self.tick("2020-01-01T00:00:05Z")[0]
        self.assertEqual(outcome["action"], "waiting")
        self.assertEqual(self.get(task)["attempts"], 1)  # a pending gate never consumes an attempt

    def test_command_gate_uses_the_submit_hook(self) -> None:
        task = self.task(repeat=1, timeout=3600, max_attempts=5,
                         criteria=[{"kind": "command", "program": "false", "args": [], "check": "exit_code_zero"}])
        result = {"status": "ran", "exit_code": 1, "stdout": ""}
        with mock.patch.object(gate, "OS_TOOL_SUBMIT", lambda hub, request, metadata: result):
            self.tick("2020-01-01T00:00:01Z")
            reply(self.hub, "cursor", task)
            outcome = self.tick("2020-01-01T00:00:05Z")[0]
        self.assertEqual(outcome["action"], "dispatched")
        self.assertIn("false", outcome["detail"])
        self.assertEqual((self.get(task)["attempts"], self.get(task)["status"]), (2, "active"))


if __name__ == "__main__":
    unittest.main()
