"""Scorecard probes, digest, reviewer signature and activity items the fixture replay never reaches.

The probe cases are ported from the Rust tests (``store/scorecard/probe_tests.rs``,
``probe_claimant_tests.rs``, ``review_tests.rs``) with the same inputs and expectations.
Rows are written straight into the hub, as the Rust helpers do.
"""

from __future__ import annotations

import json
from unittest import mock

from support import TempHome

from src.agents.routes import tasks as task_routes
from src.agents.store import open_hub
from src.agents.store import activity, scorecard
from src.agents.store.audit import record_audit_event
from src.agents.store.slice_stamp import apply as apply_stamp, registered as registered_stamp


class HubCase(TempHome):
    def setUp(self) -> None:
        super().setUp()
        self.hub = open_hub().__enter__()
        self.addCleanup(self.hub.__exit__, None, None, None)

    def audit(self, operation: str, process: dict, at: str) -> str:
        root = str(self.hub.data_dir)
        event = record_audit_event(self.hub, root, root, operation, json.dumps(process))
        self.hub.conn.execute("UPDATE audit_events SET observed_at = ? WHERE id = ?", (at, event["id"]))
        return event["id"]

    def snapshot(self, provider: str, balance: float, at: str) -> str:
        return self.audit("quota.snapshot", {"kind": "quota.snapshot", "provider": provider, "balance": balance}, at)

    def usage(self, provider: str, cost: float, at: str, task=None, session=None, agent="cursor") -> str:
        process = {
            "kind": "provider.usage", "provider": provider, "actor_agent": agent,
            "prompt_tokens": 1, "completion_tokens": 1, "cost": cost,
        }
        return self.audit("provider.usage", apply_stamp(registered_stamp(task, session, agent), process), at)

    def handoff(self, msg_id: str, to: str, task: str, at: str, kind: str = "handoff") -> None:
        self.hub.conn.execute(
            "INSERT INTO messages (id, from_agent, to_agent, task_id, kind, status, body, created_at)"
            " VALUES (?, 'human', ?, ?, ?, 'pending', 'work this slice', ?)",
            (msg_id, to, task, kind, at),
        )

    def session(self, session_id: str, members: list[str], at: str = "2026-10-19T09:00:00Z", workspace=None) -> None:
        self.hub.conn.execute(
            "INSERT INTO work_sessions (id, name, created_at, workspace_id) VALUES (?, 's', ?, ?)",
            (session_id, at, workspace),
        )
        for agent in members:
            self.hub.conn.execute(
                "INSERT INTO work_session_members (session_id, agent_id, created_at) VALUES (?, ?, ?)",
                (session_id, agent, at),
            )

    def probes(self, name: str) -> list[dict]:
        return [p for p in scorecard.compute_probe_candidates(self.hub) if p["probe"] == name]

    def disagreements(self) -> int:
        return self.hub.conn.execute(
            "SELECT COUNT(*) FROM audit_events WHERE operation = 'scorecard.disagreement'"
        ).fetchone()[0]


class QuotaProbeTest(HubCase):
    def test_unknown_until_snapshots_exist(self) -> None:
        quota = self.probes("quota_vs_cost")
        self.assertEqual([(p["subject"], p["state"]) for p in quota], [("global", "unknown")])
        self.assertEqual(self.probes("git_scope_vs_touch_set")[0]["state"], "unknown")
        self.assertEqual(self.probes("network_vs_provider_log")[0]["state"], "unknown")

    def test_ok_when_usage_matches_balance_drop(self) -> None:
        first = self.snapshot("deepseek", 12.34, "2026-10-19T10:00:00Z")
        self.usage("deepseek", 1.50, "2026-10-19T11:00:00Z")
        second = self.snapshot("deepseek", 10.34, "2026-10-19T12:00:00Z")
        [quota] = self.probes("quota_vs_cost")
        self.assertEqual(quota["state"], "ok", quota["reason"])
        self.assertIn(first, quota["source_event_ids"])
        self.assertIn(second, quota["source_event_ids"])

    def test_disagrees_both_ways(self) -> None:
        self.snapshot("deepseek", 12.34, "2026-10-19T10:00:00Z")
        self.usage("deepseek", 5.00, "2026-10-19T11:00:00Z")
        self.snapshot("deepseek", 12.00, "2026-10-19T12:00:00Z")
        [quota] = self.probes("quota_vs_cost")
        self.assertEqual(quota["state"], "disagreement")
        self.assertEqual(
            quota["reason"],
            "measured usage spend 5.0000 and balance decrease 0.3400 diverge by more than 2x"
            " within the declared coverage model",
        )
        self.assertEqual(len(quota["source_event_ids"]), 3)

    def test_balance_drop_without_usage(self) -> None:
        self.snapshot("deepseek", 12.34, "2026-10-19T10:00:00Z")
        self.snapshot("deepseek", 10.34, "2026-10-19T12:00:00Z")
        [quota] = self.probes("quota_vs_cost")
        self.assertEqual(quota["state"], "disagreement")
        self.assertIn("no measured usage", quota["reason"])
        self.assertIn("out-of-band", quota["reason"])

    def test_top_up_windows_are_unknown(self) -> None:
        first = self.snapshot("deepseek", 12.34, "2026-10-19T10:00:00Z")
        self.usage("deepseek", 99.00, "2026-10-19T11:00:00Z")
        second = self.snapshot("deepseek", 20.00, "2026-10-19T12:00:00Z")
        [quota] = self.probes("quota_vs_cost")
        self.assertEqual(quota["state"], "unknown")
        self.assertIn("top-up", quota["reason"])
        self.assertEqual(quota["source_event_ids"], [first, second])

    def test_windows_merge_and_one_row_persists_per_subject(self) -> None:
        self.snapshot("deepseek", 12.34, "2026-10-19T10:00:00Z")
        self.usage("deepseek", 5.00, "2026-10-19T11:00:00Z")
        self.snapshot("deepseek", 12.00, "2026-10-19T12:00:00Z")
        self.usage("deepseek", 3.00, "2026-10-19T13:00:00Z")
        self.snapshot("deepseek", 11.90, "2026-10-19T14:00:00Z")
        probes = scorecard.compute_probe_candidates(self.hub)
        [quota] = [p for p in probes if p["probe"] == "quota_vs_cost"]
        self.assertEqual(quota["state"], "disagreement")
        self.assertTrue(quota["reason"].endswith("(1 more window(s) evaluated)"), quota["reason"])
        scorecard.persist_probe_disagreements(self.hub, probes)
        self.assertEqual(self.disagreements(), 1)
        scorecard.persist_probe_disagreements(self.hub, probes)
        self.assertEqual(self.disagreements(), 1, "second read dedupes")


class ClaimantProbeTest(HubCase):
    def test_single_actor_without_assignment_is_unknown(self) -> None:
        self.usage("openai", 0.01, "2026-10-19T11:00:00Z", task="task-x", agent="grok")
        [claim] = self.probes("claimant_consistency")
        self.assertEqual((claim["subject"], claim["state"]), ("task:task-x", "unknown"))
        self.assertEqual(claim["linked_agents"], ["grok"])
        self.assertIn("time-valid", claim["reason"])

    def test_ok_when_handoffs_predate_the_actions(self) -> None:
        self.handoff("msg-c", "cursor", "task-x", "2026-10-19T10:00:00Z")
        self.handoff("msg-g", "grok", "task-x", "2026-10-19T10:30:00Z")
        self.usage("openai", 0.01, "2026-10-19T11:00:00Z", task="task-x")
        self.usage("openai", 0.01, "2026-10-19T11:05:00Z", task="task-x", agent="grok")
        [claim] = self.probes("claimant_consistency")
        self.assertEqual(claim["state"], "ok", claim["reason"])
        self.assertEqual(claim["linked_agents"], ["cursor", "grok"])

    def test_chat_and_late_handoffs_do_not_authorize(self) -> None:
        self.handoff("msg-c", "cursor", "task-x", "2026-10-19T10:00:00Z", kind="message")
        self.handoff("msg-g", "grok", "task-x", "2026-10-19T12:00:00Z")
        self.usage("openai", 0.01, "2026-10-19T11:00:00Z", task="task-x")
        self.usage("openai", 0.01, "2026-10-19T11:05:00Z", task="task-x", agent="grok")
        [claim] = self.probes("claimant_consistency")
        self.assertEqual(claim["state"], "unknown")
        self.assertEqual(claim["linked_agents"], ["cursor", "grok"])

    def test_session_namespace_uses_membership(self) -> None:
        self.usage("openai", 0.01, "2026-10-19T11:00:00Z", session="shared-id")
        self.usage("openai", 0.01, "2026-10-19T11:05:00Z", session="shared-id", agent="grok")
        [claim] = self.probes("claimant_consistency")
        self.assertEqual((claim["subject"], claim["state"]), ("session:shared-id", "unknown"))
        self.session("shared-id", ["cursor", "grok"])
        [claim] = self.probes("claimant_consistency")
        self.assertEqual((claim["subject"], claim["state"]), ("session:shared-id", "ok"))


class ScorecardViewTest(HubCase):
    def test_usage_rows_reviewers_and_digest(self) -> None:
        self.usage("openai", 2.0, "2026-10-19T11:00:00Z", agent="cursor")
        self.usage("openai", 0.5, "2026-10-19T11:01:00Z", agent="grok")
        self.audit("os_tool.denied", {"agent": "zed"}, "2026-10-19T11:02:00Z")
        for task in ("t1", "t1", None):
            process = {"kind": "review.finding", "reviewer": "chat", "severity": "minor", "origin": "clarification"}
            if task:
                process["task_id"] = task
            finding = self.audit("review.finding", process, "2026-10-19T11:03:00Z")
        for _ in range(2):
            self.audit("review.finding_corrected", {"finding_id": finding}, "2026-10-19T11:04:00Z")
        self.hub.conn.execute(
            "INSERT INTO pending_gate_approvals (id, subject, from_agent, to_agents_json, body, reason, created_at,"
            " session_id) VALUES ('g1', 'deploy?', 'cursor', '[\"human\"]', 'b', 'r', '2026-10-19T08:00:00Z', 's1')"
        )
        self.hub.conn.execute(
            "INSERT INTO wake_requests (id, target_agent, reason, status, requires_human_gate, created_at)"
            " VALUES ('w1', 'grok', NULL, 'pending', 1, '2026-10-19T07:00:00Z')"
        )
        self.session("s1", ["cursor"])

        view = scorecard.get_scorecard(self.hub, None, scorecard.OWNER_ONLY)

        ids = [row["agent_id"] for row in view["agents"]]
        self.assertEqual(ids[:3], ["zed", "cursor", "grok"])  # open security, pending decision, measured cost
        cursor = view["agents"][1]
        self.assertEqual(cursor["oldest_pending_human_decision"], "2026-10-19T08:00:00Z")
        self.assertEqual((cursor["provenance"], cursor["measured_cost_units"]), ("measured", 2.0))
        self.assertEqual(cursor["tokens"]["value"], 2.0)
        [provider] = view["providers"]
        self.assertEqual((provider["provider"], provider["request_count"]["value"]), ("openai", 2.0))
        self.assertEqual(provider["cost"]["value"], 2.5)

        [reviewer] = [r for r in view["reviewers"] if r["reviewer_id"] == "chat"]
        self.assertEqual(reviewer["findings_recorded"]["value"], 3.0)
        self.assertEqual(reviewer["findings_per_task"]["value"], 2.0)
        self.assertEqual(reviewer["findings_corrected_by_owner"]["value"], 1.0)
        self.assertAlmostEqual(reviewer["owner_override_reversal_rate"]["value"], 1 / 3)

        digest = view["digest"]
        self.assertEqual(digest["summary"]["pending_count"], 2)
        self.assertEqual(digest["summary"]["oldest_pending_at"], "2026-10-19T07:00:00Z")
        self.assertEqual(digest["summary"]["unresolved_findings"], 1)
        self.assertEqual([g["work_session_id"] for g in digest["groups"]], [None, "s1"])
        self.assertEqual(digest["groups"][1]["pending"][0]["kind"], "gate_approval")
        self.assertEqual(digest["groups"][0]["pending"][0]["subject"], "wake")

    def test_agent_views_follow_visibility(self) -> None:
        self.usage("openai", 2.0, "2026-10-19T11:00:00Z", agent="cursor")
        own = scorecard.get_scorecard(self.hub, "cursor", scorecard.AGENTS_OWN_CARD)
        self.assertEqual([r["agent_id"] for r in own["agents"]], ["cursor"])
        self.assertEqual((own["providers"], own["probes"], own["reviewers"], own["digest"]), ([], [], [], None))
        everyone = scorecard.get_scorecard(self.hub, "cursor", scorecard.ALL_AGENTS)
        self.assertGreater(len(everyone["agents"]), 1)
        self.assertEqual(len(everyone["providers"]), 1)
        self.assertEqual(everyone["probes"], [])


class ActivityItemsTest(HubCase):
    def test_session_and_workspace_items(self) -> None:
        self.hub.conn.execute(
            "INSERT INTO workspaces (id, name, path, created_at) VALUES ('ws1', 'app', '/repo/app', '2026-10-19T09:00:00Z')"
        )
        self.session("s1", ["cursor"], workspace="ws1")
        self.hub.conn.execute(
            "INSERT INTO harness_captures (id, harness, agent_id, session_id, content_hash, body, created_at)"
            " VALUES ('c1', 'claude', 'claude', 's1', 'h', '$ cargo test\n> git status\n> ls', '2026-10-19T10:00:00Z')"
        )
        root = "/repo/app/src"
        event = record_audit_event(self.hub, root, root + "/a.rs", "file.write", json.dumps({"agent": "claude"}))
        self.hub.conn.execute("UPDATE audit_events SET observed_at = '2026-10-19T09:30:00Z' WHERE id = ?", (event["id"],))
        other = record_audit_event(
            self.hub, "/elsewhere", "/elsewhere/x", "os_tool.ran", json.dumps({"cmdline": "make  all", "agent": "kimi"})
        )

        items = activity.get_activity_view(self.hub, {"kind": None})
        by_kind = {item["kind"]: item for item in items}
        session = by_kind["work_session"]
        self.assertEqual(session["agents"], ["claude", "cursor"])
        self.assertEqual([c["raw"] for c in session["commands"]], ["cargo test", "git status"])
        self.assertEqual([f["path"] for f in session["files"]], [root + "/a.rs"])
        self.assertEqual((session["workspace_path"], session["updated_at"]), ("/repo/app", "2026-10-19T10:00:00Z"))
        workspace = by_kind["workspace"]
        self.assertEqual(workspace["id"], "workspace:/elsewhere")
        self.assertEqual(workspace["title"], "Direct Workspace Activity (elsewhere)")
        self.assertEqual(workspace["commands"][0]["cmdline"], ["make", "all"])
        self.assertEqual(workspace["started_at"], other["observed_at"])
        self.assertEqual(activity.get_activity_view(self.hub, {"agent": "KIMI"}), [workspace])


class LifecycleEventTest(TempHome):
    def test_payload_matches_task_lifecycle_event(self) -> None:
        with mock.patch("src.agents.events.publish", return_value=7) as publish:
            self.assertEqual(task_routes.lifecycle_event("t-1", "failed", "boom"), 7)
        publish.assert_called_once_with("task-lifecycle", {"task_id": "t-1", "status": "failed", "detail": "boom"})
