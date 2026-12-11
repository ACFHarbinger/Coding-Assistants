"""Schedule store: create/get/list/cancel/due and the time helpers.

Ports ``crates/hub/src/store/tests/schedule.rs``, ``schedule/time.rs``, ``schedule/globset.rs``,
``schedule/gate.rs`` and ``schedule/gate_proposal.rs``. Agent metrics are written straight
into ``agent_metrics`` (``record_agent_metrics`` belongs to another lane).
"""

from __future__ import annotations

import json
import os
import unittest

import golden_support as g
from src.agents.store import StoreError, open_hub
from src.agents.store import agents as store_agents
from src.agents.store import audit
from src.agents.store import schedule as store
from src.agents.store import schedule_gate as gate
from src.agents.store import team

AGENT = {"kind": "agent", "agent_id": "cursor"}
TEAM = {"kind": "team"}
NO_BUDGET = {"credit_allowance": None, "credit_spent": 0.0, "stop_on_quota_exhausted": False}


def make(hub, *, name="n", instruction="i", target=TEAM, workspace="/tmp/ws", fire_at="2026-10-20T00:00:00Z",
         repeat=None, timeout=60, criteria=(), combinator="all", budget=None, max_attempts=3, deadline=None,
         **extra) -> dict:
    return store.create_scheduled_task(
        hub, name, instruction, target, workspace, fire_at, repeat, timeout, list(criteria), combinator,
        dict(budget or NO_BUDGET), max_attempts, deadline, "owner", **extra)


def record_metrics(hub, agent_id: str, tokens: int) -> None:
    hub.conn.execute(
        "INSERT INTO agent_metrics(agent_id, lines_written, tokens_used, tokens_cached, provider_calls, "
        "output_chars, updated_at) VALUES (?, 0, ?, 0, 0, 0, '2026-01-01T00:00:00Z')", (agent_id, tokens))


class StoreCase(g.TempCaHome, unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.hub = open_hub()
        self.addCleanup(self.hub.close)


class ScheduleCrudTest(StoreCase):
    def test_create_round_trips_and_defaults_status_to_scheduled(self) -> None:
        task = make(self.hub, name="nightly LoC sweep", instruction="Keep files under 500 lines", target=AGENT,
                    repeat=3600, timeout=1800, max_attempts=5)
        self.assertEqual((task["status"], task["max_attempts"]), ("scheduled", 5))
        self.assertEqual(task["next_fire_at"], "2026-10-20T00:00:00.000Z")
        fetched = store.get_scheduled_task(self.hub, task["id"])
        self.assertEqual(fetched, task)
        self.assertEqual(fetched["target"], AGENT)
        created = [e for e in audit.list_audit_events(self.hub.conn) if e["operation"] == "schedule.created"]
        self.assertEqual(len(created), 1)

    def test_rejects_empty_name_instruction_and_zero_attempts(self) -> None:
        with self.assertRaisesRegex(StoreError, "^invalid argument: schedule name must not be empty$"):
            make(self.hub, name="")
        with self.assertRaisesRegex(StoreError, "schedule instruction must not be empty"):
            make(self.hub, instruction=" ")
        with self.assertRaisesRegex(StoreError, "max_attempts must be at least 1 — it is a mandatory"):
            make(self.hub, max_attempts=0)

    def test_rejects_relative_workspace_bad_timestamps_and_intervals(self) -> None:
        with self.assertRaisesRegex(StoreError, "absolute path"):
            make(self.hub, workspace="relative/path")
        with self.assertRaisesRegex(StoreError, "^invalid argument: fire_at must be an RFC3339 timestamp$"):
            make(self.hub, fire_at="not-a-timestamp")
        for repeat in (0, -30):
            with self.assertRaisesRegex(StoreError, "repeat_interval_secs must be positive when set"):
                make(self.hub, repeat=repeat)
        self.assertEqual(make(self.hub, repeat=1)["repeat_interval_secs"], 1)
        with self.assertRaisesRegex(StoreError, "response_timeout_secs must be positive"):
            make(self.hub, timeout=0)
        with self.assertRaisesRegex(StoreError, "gate command program must not be empty"):
            make(self.hub, criteria=[{"kind": "command", "program": " ", "args": [], "check": "exit_code_zero"}])

    def test_list_orders_newest_first_and_due_filters(self) -> None:
        first = make(self.hub, name="a", fire_at="2026-10-20T00:00:00Z")
        second = make(self.hub, name="b", fire_at="2030-01-01T00:00:00Z")
        self.hub.conn.execute("UPDATE scheduled_tasks SET created_at = '2000-01-01T00:00:00.000Z' WHERE id = ?",
                              (first["id"],))
        self.assertEqual([t["id"] for t in store.list_scheduled_tasks(self.hub)], [second["id"], first["id"]])
        due = [t["id"] for t in store.due_scheduled_tasks(self.hub, "2026-10-20T00:00:00Z")]
        self.assertEqual(due, [first["id"]])
        store.cancel_scheduled_task(self.hub, first["id"])
        self.assertEqual(store.due_scheduled_tasks(self.hub, "2031-01-01T00:00:00Z")[0]["id"], second["id"])
        self.assertEqual(len(store.due_scheduled_tasks(self.hub, "2031-01-01T00:00:00Z")), 1)

    def test_cancel_is_terminal_and_idempotent(self) -> None:
        task = make(self.hub)
        cancelled = store.cancel_scheduled_task(self.hub, task["id"])
        self.assertEqual((cancelled["status"], cancelled["next_fire_at"]), ("cancelled", None))
        self.assertEqual(store.cancel_scheduled_task(self.hub, task["id"])["status"], "cancelled")
        with self.assertRaisesRegex(StoreError, "^not found: missing$"):
            store.cancel_scheduled_task(self.hub, "missing")
        self.assertIsNone(store.get_scheduled_task(self.hub, "missing"))

    def test_snapshots_token_baseline_for_target(self) -> None:
        record_metrics(self.hub, "cursor", 4242)
        self.assertEqual(make(self.hub, target=AGENT)["token_baseline"], {"cursor": 4242})

    def test_team_token_baseline_omits_human_system_and_missing_metrics(self) -> None:
        for agent_id, name in (("human", "Human"), ("cursor", "Cursor"), ("grok", "Grok")):
            store_agents.upsert_agent(self.hub, agent_id, name)
            team.set_team_member(self.hub, agent_id, True)
        record_metrics(self.hub, "cursor", 50)
        self.assertEqual(make(self.hub)["token_baseline"], {"cursor": 50})

    def test_gate_criteria_and_budget_round_trip_through_json_columns(self) -> None:
        criteria = [
            {"kind": "command", "program": "wc", "args": ["-l"], "check": {"at_most": {"max": 500}}},
            {"kind": "max_lines_per_file", "max_lines": 500, "globs": ["**/*.rs"]},
            {"kind": "min_tokens_written", "min_tokens": 100_000},
        ]
        budget = {"credit_allowance": 5.0, "credit_spent": 0.0, "stop_on_quota_exhausted": True}
        task = make(self.hub, repeat=900, criteria=criteria, combinator="any", budget=budget)
        fetched = store.get_scheduled_task(self.hub, task["id"])
        self.assertEqual((fetched["gate_criteria"], fetched["gate_combinator"], fetched["budget"]),
                         (criteria, "any", budget))

    def test_normalizes_offset_fire_at_to_utc(self) -> None:
        task = make(self.hub, fire_at="2026-10-20T10:00:00+02:00")
        self.assertEqual(task["fire_at"], "2026-10-20T08:00:00.000Z")
        self.assertIn(task["id"], [t["id"] for t in store.due_scheduled_tasks(self.hub, "2026-10-20T08:00:00Z")])

    def test_non_finite_or_out_of_range_budget_numbers_are_refused(self) -> None:
        # serde_json has no NaN/Infinity and refuses a literal past f64 ("number out of range").
        for key in ("credit_allowance", "credit_spent"):
            for value in (float("nan"), float("inf"), float("-inf"), json.loads("1e999"), 10**400):
                with self.subTest(key=key, value=repr(value)[:12]):
                    with self.assertRaisesRegex(StoreError, f"budget.{key} must be a finite number"):
                        store.budget_from_json(dict(NO_BUDGET, **{key: value}))
        self.assertEqual(store.budget_from_json(dict(NO_BUDGET, credit_allowance=10**300))["credit_allowance"],
                         1e300)

    def test_corrupt_gates_and_budget_json_are_not_decoded_as_defaults(self) -> None:
        task = make(self.hub, target=AGENT, criteria=[{"kind": "min_tokens_written", "min_tokens": 9}])
        self.hub.conn.execute("UPDATE scheduled_tasks SET gate_criteria_json = '{' WHERE id = ?", (task["id"],))
        with self.assertRaises(StoreError):
            store.get_scheduled_task(self.hub, task["id"])
        self.hub.conn.execute("UPDATE scheduled_tasks SET gate_criteria_json = '[]', budget_json = 'nope' "
                              "WHERE id = ?", (task["id"],))
        with self.assertRaises(StoreError):
            store.get_scheduled_task(self.hub, task["id"])

    def test_create_args_from_json_applies_serde_defaults(self) -> None:
        args = store.create_args_from_json({"name": "n", "instruction": "i", "target": TEAM, "workspace": "/w",
                                            "fire_at": "2026-01-01T00:00:00Z", "max_attempts": 2})
        self.assertEqual(args["response_timeout_secs"], store.DEFAULT_RESPONSE_TIMEOUT_SECS)
        self.assertEqual((args["gate_criteria"], args["gate_combinator"], args["repeat_interval_secs"]),
                         ([], "all", None))
        with self.assertRaises(StoreError):
            store.create_args_from_json({"name": "n"})

    def test_create_args_from_json_refuses_null_for_defaulted_non_option_fields(self) -> None:
        # serde's #[serde(default)] covers an absent field; an explicit null is still a type error.
        base = {"name": "n", "instruction": "i", "target": TEAM, "workspace": "/w",
                "fire_at": "2026-01-01T00:00:00Z", "max_attempts": 2}
        for key in ("response_timeout_secs", "gate_criteria", "gate_combinator", "budget", "max_attempts"):
            with self.subTest(key=key), self.assertRaisesRegex(StoreError, f"args.{key}"):
                store.create_args_from_json({**base, key: None})
        args = store.create_args_from_json({**base, "repeat_interval_secs": None, "deadline": None,
                                            "handoff_metadata": None, "context_filter": None})
        self.assertEqual((args["repeat_interval_secs"], args["deadline"], args["handoff_metadata"]), (None, None, None))

    def test_corrupt_row_is_quarantined_with_the_first_field_rust_decodes(self) -> None:
        # crud.rs decodes target, then gate_criteria, then gate_combinator, then budget.
        first = make(self.hub)
        second = make(self.hub)
        self.hub.conn.execute("UPDATE scheduled_tasks SET target_json = '{', gate_combinator = 'some' WHERE id = ?",
                              (first["id"],))
        self.hub.conn.execute("UPDATE scheduled_tasks SET gate_criteria_json = '{', gate_combinator = 'some' "
                              "WHERE id = ?", (second["id"],))
        for task, label in ((first, "target"), (second, "gate_criteria")):
            with self.subTest(label=label):
                with self.assertRaisesRegex(StoreError, f"scheduled task {label} is corrupt"):
                    store.get_scheduled_task(self.hub, task["id"])
        reasons = [json.loads(e["process_json"])["reason"] for e in audit.list_audit_events(self.hub.conn)
                   if e["operation"] == "schedule.quarantined"]
        self.assertEqual(len(reasons), 2)
        self.assertIn("scheduled task target is corrupt", reasons[0])
        self.assertIn("scheduled task gate_criteria is corrupt", reasons[1])


class TimeTest(unittest.TestCase):
    def test_normalizes_offsets_to_utc_millis_so_lexical_order_matches_time(self) -> None:
        stamp = store.normalize_rfc3339("fire_at", "2026-01-02T03:04:05.678+01:00")
        self.assertEqual(stamp, "2026-01-02T02:04:05.678Z")
        earlier = store.normalize_rfc3339("fire_at", "2026-01-02T02:04:05.677Z")
        self.assertLess(earlier, stamp)
        self.assertTrue(store.instant_le(earlier, stamp))
        self.assertFalse(store.instant_le(stamp, earlier))

    def test_add_and_between_count_seconds_including_backwards(self) -> None:
        start = "2026-01-02T02:04:05.000Z"
        later = store.add_seconds(start, 90)
        self.assertEqual(later, "2026-01-02T02:05:35.000Z")
        self.assertEqual(store.seconds_between(start, later), 90)
        self.assertEqual(store.seconds_between(later, start), -90)

    def test_rejects_a_value_that_is_not_rfc3339(self) -> None:
        with self.assertRaisesRegex(StoreError, "fire_at.*RFC3339"):
            store.parse_utc("fire_at", "tomorrow")


class GlobAndWalkTest(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile

        self.root = tempfile.TemporaryDirectory(prefix="ca-walk-")
        self.outside = tempfile.TemporaryDirectory(prefix="ca-walk-out-")
        self.addCleanup(self.root.cleanup)
        self.addCleanup(self.outside.cleanup)

    def test_workspace_walk_does_not_follow_symlinks(self) -> None:
        from pathlib import Path

        root, outside = Path(self.root.name), Path(self.outside.name)
        (root / "local.rs").write_text("local")
        (outside / "external.rs").write_text("outside")
        os.symlink(root, root / "cycle")
        os.symlink(outside, root / "outside")
        os.mkfifo(root / "pipe")
        self.assertEqual(gate.walk_workspace_files(root), [root / "local.rs"])

    def test_missing_workspace_is_an_error(self) -> None:
        from pathlib import Path

        with self.assertRaises(OSError):
            gate.walk_workspace_files(Path(self.root.name) / "missing")

    def test_glob_match(self) -> None:
        self.assertTrue(gate.glob_match("**/*.rs", "crates/hub/src/lib.rs"))
        self.assertTrue(gate.glob_match("**/*.rs", "lib.rs"))
        self.assertFalse(gate.glob_match("**/*.rs", "crates/hub/src/lib.ts"))
        self.assertTrue(gate.glob_match("src/*.rs", "src/lib.rs"))
        self.assertFalse(gate.glob_match("src/*.rs", "src/sub/lib.rs"))
        self.assertTrue(gate.glob_match("a?c", "abc"))
        self.assertFalse(gate.glob_match("a?c", "ac"))
        self.assertFalse(gate.glob_match("a?c", "abbc"))

    def test_failed_or_timed_out_commands_cannot_pass_a_numeric_gate(self) -> None:
        check = {"at_most": {"max": 500}}
        self.assertFalse(gate.command_passes(check, 1, "0"))
        self.assertFalse(gate.command_passes(check, None, "0"))
        self.assertTrue(gate.command_passes(check, 0, "0"))
        self.assertFalse(gate.command_passes(check, 0, "501"))

    def test_proposal_lookup_includes_stage_identity(self) -> None:
        import json

        def event(process: dict) -> dict:
            return {"id": "e", "operation": "os_tool.proposed", "process_json": json.dumps(process),
                    "status": "pending"}

        staged = [event(gate.proposal_metadata("task", 0, "command:0", 1, 0))]
        self.assertIsNotNone(gate.proposal(staged, "task", "command:0", 1, 0))
        self.assertIsNone(gate.proposal(staged, "task", "command:0", 1, 1))
        self.assertIsNone(gate.proposal(staged, "task", "command:0", 1, None))
        legacy = [event({gate.GATE_FIELD: {"task_id": "sched", "criterion_index": 0, "criterion_key": "command:0",
                                           "attempt": 2}})]
        self.assertIsNotNone(gate.proposal(legacy, "sched", "command:0", 2, None))
        self.assertIsNone(gate.proposal(legacy, "sched", "command:0", 2, 0))


if __name__ == "__main__":
    unittest.main()
