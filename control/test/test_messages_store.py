"""Messaging store: the Rust unit tests for this lane's code (``store/tests/{core,integration,
workflows_c11}.rs``, ``roles/gate_tests.rs``, ``messages/{goal,read_markers}.rs``), plus the
``tagged.send`` audit row, the wake file, budget refusals and the sync lock."""

from __future__ import annotations

import json
import os
import unittest

import golden_support as g
from src.agents.store import StoreError, audit, channels, messages, open_hub, roles, sessions, tagged, team
from src.agents.store.agents import upsert_agent
from src.agents.store.jsontext import to_compact


class Base(g.TempCaHome, unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.hub = open_hub()
        self.addCleanup(self.hub.close)

    def enroll(self, *agents: str) -> None:
        for agent in agents:
            team.set_team_member(self.hub, agent, True)

    def send(self, to: list[str], is_task: bool, is_wake: bool, body: str = "hello", **kw) -> list[dict]:
        sender = kw.pop("sender", "human")
        return tagged.send_tagged_message(self.hub, sender, to, is_task, is_wake, body, **kw)

    def settings(self, auto_enrollment_allowed: bool) -> None:
        value = "true" if auto_enrollment_allowed else "false"
        (self.ca_home / "settings.toml").write_text(
            f"schema_version = 1\n\n[storage]\nbackup_retention = 10\n\n[orchestration]\n"
            f"auto_enrollment_allowed = {value}\n",
            encoding="utf-8",
        )

    def wakes(self, target: str) -> list[tuple]:
        return self.hub.conn.execute(
            "SELECT id, status, requires_human_gate FROM wake_requests WHERE target_agent = ?", (target,)
        ).fetchall()


class GoalBodyTest(unittest.TestCase):
    def test_goal_body_prefixes_once_and_keeps_a_wake_marker(self) -> None:  # goal.rs
        self.assertEqual(tagged.goal_delivery_body("ship the release"), "/goal [GOAL] ship the release")
        self.assertEqual(tagged.goal_delivery_body("/goal [GOAL] ship the release"), "/goal [GOAL] ship the release")
        self.assertEqual(tagged.goal_delivery_body("[WAKE] ship the release"), "/goal [GOAL] [WAKE] ship the release")
        self.assertEqual(tagged.goal_delivery_body("/goalie x"), "/goal [GOAL] /goalie x")
        self.assertEqual(tagged.goal_delivery_body("  [GOAL]  "), "/goal [GOAL]")


class TaggedSendTest(Base):
    def test_task_tag_rejects_an_absent_recipient_without_side_effects(self) -> None:
        self.enroll("grok")
        outcomes = self.send(["grok", "outsider"], True, False, "ship the release")
        grok, outsider = (next(o for o in outcomes if o["to_agent"] == a) for a in ("grok", "outsider"))
        self.assertTrue(grok["accepted"] and grok["message_id"])
        self.assertFalse(grok["enrolled"])
        self.assertEqual([m["body"] for m in messages.list_messages(self.hub, "grok")], ["/goal [GOAL] ship the release"])
        self.assertEqual(tagged.tagged_send_counts(self.hub), {"tasks": 1, "wakes": 0, "goals": 1})
        self.assertEqual(
            (outsider["accepted"], outsider["message_id"], outsider["policy_decision"]),
            (False, None, "task_refused_not_present"),
        )
        self.assertFalse(team.is_team_member(self.hub, "outsider"))
        self.assertEqual(messages.list_messages(self.hub, "outsider"), [])
        self.assertEqual(len(tagged.list_tagged_send_outcomes(self.hub, outcomes[0]["subject"])), 2)

    def test_wake_enrolls_a_new_identity_and_writes_its_wake_file(self) -> None:
        [outcome] = self.send(["newbie"], False, True, "join the session")
        self.assertEqual(
            (outcome["accepted"], outcome["enrolled"], outcome["wake_requested"], outcome["policy_decision"]),
            (True, True, True, "wake_enrolled"),
        )
        self.assertTrue(team.is_team_member(self.hub, "newbie"))
        [(wake_id, status, gate)] = self.wakes("newbie")
        self.assertEqual((status, gate), ("pending", 1))
        text = (self.ca_home / "wake" / f"{wake_id}.json").read_text(encoding="utf-8")
        payload = json.loads(text)
        self.assertEqual(text, g.to_fixture_text(payload)[:-1])  # serde_json::to_string_pretty
        self.assertEqual(
            (payload["target_agent"], payload["message_id"], payload["reason"], payload["requires_human_gate"]),
            ("newbie", outcome["message_id"], f"tagged send: {outcome['subject']}", True),
        )

    def test_wake_refuses_a_new_identity_when_auto_enrollment_is_disabled(self) -> None:
        self.settings(False)
        [outcome] = self.send(["newbie"], False, True)
        self.assertEqual(
            (outcome["accepted"], outcome["policy_decision"]), (False, "wake_refused_auto_enrollment_disabled")
        )
        self.assertFalse(team.is_team_member(self.hub, "newbie"))
        self.assertEqual(self.wakes("newbie"), [])

    def test_wake_adds_an_existing_member_to_a_session_when_auto_enrollment_is_disabled(self) -> None:
        self.settings(False)
        session = sessions.create_work_session(self.hub, "existing member session add")
        self.enroll("grok")
        [outcome] = self.send(["grok"], False, True, session_id=session["id"])
        self.assertTrue(outcome["accepted"] and outcome["enrolled"])
        self.assertTrue(sessions.is_session_member(self.hub, session["id"], "grok"))

    def test_task_and_wake_together_apply_both_rules_per_recipient(self) -> None:
        self.enroll("grok")
        session = sessions.create_work_session(self.hub, "Cloud sync design")
        outcomes = {o["to_agent"]: o for o in self.send(["grok", "fresh"], True, True, session_id=session["id"])}
        self.assertEqual((outcomes["grok"]["accepted"], outcomes["grok"]["policy_decision"]), (True, "accepted"))
        self.assertEqual(
            (outcomes["fresh"]["accepted"], outcomes["fresh"]["policy_decision"]), (False, "task_refused_not_present")
        )
        self.assertFalse(team.is_team_member(self.hub, "fresh"))

    def test_task_refuses_a_team_member_missing_from_the_session(self) -> None:
        self.enroll("claude")
        session = sessions.create_work_session(self.hub, "task presence")
        upsert_agent(self.hub, "later", "later")
        self.enroll("later")
        [outcome] = self.send(["later"], True, False, session_id=session["id"])
        self.assertEqual(outcome["policy_decision"], "task_refused_not_present")
        self.assertFalse(sessions.is_session_member(self.hub, session["id"], "later"))

    def test_unknown_session_fails_before_any_delivery(self) -> None:
        self.enroll("grok")
        with self.assertRaisesRegex(StoreError, "no-such-session"):
            self.send(["grok"], False, True, session_id="no-such-session")
        self.assertEqual(messages.list_messages(self.hub, "grok"), [])
        with self.assertRaises(StoreError):
            messages.send_session_message(self.hub, "human", "no-such-session", ["grok"], "also missing")

    def test_repeated_subjects_stay_distinct_fan_outs(self) -> None:  # integration.rs
        self.enroll("claude")
        first = self.send(["claude"], True, False, "first", subject="channel:general")
        second = self.send(["claude"], True, False, "second", subject="channel:general")
        self.assertEqual(first[0]["subject"], "channel:general")
        self.assertTrue(second[0]["subject"].startswith("channel:general:"))

    def test_a_subject_taken_at_insert_time_retries_with_a_suffix(self) -> None:  # integration.rs
        self.enroll("claude")
        self.hub.conn.execute(
            "CREATE TRIGGER race_base_subject BEFORE INSERT ON message_recipient_sets"
            " WHEN NEW.subject = 'channel:race' BEGIN SELECT RAISE(ABORT, 'raced'); END"
        )
        [outcome] = self.send(["claude"], True, False, "raced task", subject="channel:race")
        self.assertTrue(outcome["subject"].startswith("channel:race:"))
        recorded = self.hub.conn.execute(
            "SELECT recipient_ids_json FROM message_recipient_sets WHERE subject = ?", (outcome["subject"],)
        ).fetchone()[0]
        self.assertEqual(recorded, '["claude"]')

    def test_each_send_writes_one_tagged_send_audit_row(self) -> None:
        self.enroll("claude", "grok")
        session = sessions.create_work_session(self.hub, "Audit")
        outcomes = self.send(["claude", "grok"], True, False, task_id=" task-9 ", session_id=session["id"])
        self.send(["claude"], False, True, workspace_path="/work/alpha")
        rows = audit.list_audit_events(self.hub.conn)
        self.assertEqual([r["operation"] for r in rows], ["tagged.send", "tagged.send"])
        self.assertEqual(rows[0]["root_path"], str(self.ca_home))
        self.assertEqual(
            rows[0]["process_json"],
            to_compact({
                "agent": "human", "attribution": "registered", "from_agent": "human", "kind": "tagged.send",
                "recipient_count": 2, "session_id": session["id"], "subject": outcomes[0]["subject"],
                "task_id": "task-9", "work_session_id": session["id"],
            }),
        )
        self.assertEqual((rows[1]["root_path"], rows[1]["path"], rows[1]["status"]), ("/work/alpha", "/work/alpha", "pending"))
        self.assertEqual(audit.verify_audit_chain(self.hub.conn), 2)

    def test_a_budget_paused_target_is_a_denied_wake(self) -> None:
        self.enroll("claude")
        self.hub.conn.execute(
            "INSERT INTO agent_budgets(agent_id, limit_units, spent_units, paused, updated_at)"
            " VALUES ('claude', 10.0, 12.5, 1, '2026-01-01T00:00:00Z')"
        )
        [outcome] = self.send(["claude"], False, True)
        self.assertEqual(outcome["policy_decision"], "wake_denied_budget")
        self.assertEqual(
            outcome["reason"],
            "wake request denied: invalid argument: claude is budget-paused (12.5/10 units spent); "
            "resume_agent() required before new wakes are allowed",
        )
        self.assertTrue(outcome["accepted"] and outcome["message_id"])

    def test_a_held_sync_lock_refuses_the_send(self) -> None:
        lock = self.ca_home / "sync" / "lock"
        lock.parent.mkdir(parents=True)
        lock.write_text(json.dumps({"pid": os.getpid(), "started_at": "2026-01-01T00:00:00Z", "action": "push"}))
        with self.assertRaisesRegex(StoreError, "hub is locked for cloud sync"):
            messages.send_message(self.hub, "human", "claude", "message", "hi")
        self.enroll("claude")
        with self.assertRaisesRegex(StoreError, "hub is locked for cloud sync"):
            self.send(["claude"], True, False)
        self.assertEqual(messages.list_messages(self.hub), [])


class GateTest(Base):
    def role(self, role_id: str, quota: int | None, max_recipients: int | None) -> None:
        self.hub.conn.execute(
            "INSERT INTO roles(id, display_name, is_builtin, daily_ungated_quota, max_broadcast_recipients,"
            " can_archive_messages, can_update_agent_roles, can_allocate_tasks, responsibilities_json,"
            " created_at, updated_at) VALUES (?, ?, 0, ?, ?, 0, 0, 0, '[]', 'x', 'x')",
            (role_id, role_id, quota, max_recipients),
        )
        self.hub.conn.execute(
            "INSERT INTO agent_role_assignments(agent_id, role_id, assigned_at) VALUES ('grok', ?, 'x')", (role_id,)
        )

    def gated(self, to: list[str], body: str) -> list[dict]:
        return roles.send_tagged_message_gated(self.hub, "grok", to, False, True, body)

    def test_allowed_send_consumes_one_unit_of_quota(self) -> None:
        self.role("capped", 2, 10)
        self.enroll("claude")
        self.assertEqual(roles.gate_quota_used_today(self.hub, "grok"), 0)
        self.assertTrue(self.gated(["claude"], "hello")[0]["accepted"])
        self.assertEqual(roles.gate_quota_used_today(self.hub, "grok"), 1)

    def test_exhausted_quota_routes_to_pending_approval_instead_of_sending(self) -> None:
        self.role("capped", 1, 10)
        self.enroll("claude")
        self.gated(["claude"], "first")
        [outcome] = self.gated(["claude"], "second")
        self.assertEqual((outcome["accepted"], outcome["policy_decision"]), (False, "gate_pending_role_limit"))
        pending = self.hub.conn.execute("SELECT body, status FROM pending_gate_approvals").fetchall()
        self.assertEqual(pending, [("second", "pending")])
        self.assertEqual(roles.gate_quota_used_today(self.hub, "grok"), 1)

    def test_broadcast_recipient_limit_gates_oversized_sends(self) -> None:
        self.role("narrow", 10, 1)
        self.enroll("claude", "gemini")
        outcomes = self.gated(["gemini", "claude", "claude"], "broadcast")
        self.assertEqual([o["to_agent"] for o in outcomes], ["claude", "gemini"])
        self.assertTrue(all(not o["accepted"] for o in outcomes))
        self.assertEqual(outcomes[0]["reason"], "broadcast targets 2 agents, exceeding grok's role limit of 1")

    def test_the_starter_default_role_applies_without_an_assignment(self) -> None:
        # grok's starter default is lead-orchestrator: 20 a day, 10 recipients.
        self.assertEqual(self.limits("grok", None), (20, 10))
        self.assertEqual(self.limits("human", None), (None, None))
        self.assertEqual(self.limits("nobody", "/w"), (None, None))

    def limits(self, agent_id: str, workspace: str | None) -> tuple[int | None, int | None]:
        effective = roles.effective_agent_permissions(self.hub, agent_id, workspace)
        return effective["daily_ungated_quota"], effective["max_broadcast_recipients"]


class BroadcastTest(Base):
    def test_team_broadcast_uses_the_enrolled_roster_and_includes_human(self) -> None:  # core.rs
        self.enroll("claude", "chat", "gemini", "grok")
        upsert_agent(self.hub, "process:1", "Codex · PID 1")
        rows = messages.send_message_to_team(self.hub, "grok", "message", "roster", "channel:general")
        self.assertEqual(sorted(m["to_agent"] for m in rows), ["chat", "claude", "gemini", "human"])
        self.assertTrue(all(m["subject"] == "channel:general" for m in rows))

    def test_nobody_on_the_team_sends_to_team(self) -> None:
        team.set_team_member(self.hub, "human", False)
        [row] = messages.send_message_to_team(self.hub, "human", "message", "alone")
        self.assertEqual(row["to_agent"], "team")
        self.assertTrue(row["subject"].startswith("team:"))

    def test_edit_and_delete_a_team_broadcast_updates_every_copy(self) -> None:  # core.rs
        self.enroll("claude", "grok", "chat")
        posted = messages.send_message_to_team(
            self.hub, "human", "message", "hi", "channel:general:11111111-1111-1111-1111-111111111111"
        )
        edited = messages.update_broadcast(self.hub, posted[0]["id"], "hi (edited)")
        self.assertEqual(len(edited), len(posted))
        self.assertTrue(all(messages.get_message(self.hub, m["id"])["body"] == "hi (edited)" for m in posted))
        self.assertEqual(messages.delete_broadcast(self.hub, posted[1]["id"]), len(posted))
        self.assertTrue(all(messages.get_message(self.hub, m["id"])["status"] == "cancelled" for m in posted))

    def test_legacy_broadcast_groups_by_sender_body_and_second(self) -> None:  # core.rs
        a = messages.send_message(self.hub, "grok", "claude", "message", "legacy note", "channel:general")
        b = messages.send_message(self.hub, "grok", "chat", "message", "legacy note", "channel:general")
        other = messages.send_message(self.hub, "grok", "gemini", "message", "unrelated note", "channel:general")
        second = a["created_at"][:19]
        self.hub.conn.execute("UPDATE messages SET created_at = ? WHERE id = ?", (second + ".1+00:00", a["id"]))
        self.hub.conn.execute("UPDATE messages SET created_at = ? WHERE id = ?", (second + ".9+00:00", b["id"]))
        self.assertEqual(messages.delete_broadcast(self.hub, a["id"]), 2)
        self.assertEqual(messages.get_message(self.hub, other["id"])["status"], "pending")


class ReadMarkerTest(Base):
    def test_a_marker_never_regresses(self) -> None:  # read_markers.rs
        messages.mark_read(self.hub, "grok", "channel:general", "2026-01-05T00:00:00Z")
        later = messages.mark_read(self.hub, "grok", "channel:general", "2026-01-01T00:00:00Z")
        self.assertEqual(later["last_read_at"], "2026-01-05T00:00:00Z")
        self.assertEqual(
            messages.mark_read(self.hub, "grok", "channel:general", "2026-01-06T00:00:00Z")["last_read_at"],
            "2026-01-06T00:00:00Z",
        )

    def test_markers_are_scoped(self) -> None:
        messages.mark_read(self.hub, "grok", "channel:general", "2026-01-01T00:00:00Z")
        messages.mark_read(self.hub, "claude", "channel:general", "2026-01-02T00:00:00Z")
        messages.mark_read(self.hub, "claude", "channel:other", "2026-01-03T00:00:00Z")
        self.assertEqual([m["agent_id"] for m in messages.list_read_markers(self.hub, "channel:general")], ["claude", "grok"])
        self.assertEqual(len(messages.list_read_markers(self.hub, "channel:other")), 1)


class ChannelTest(Base):
    def test_channels_can_be_created_and_deleted_but_builtins_remain(self) -> None:  # integration.rs
        self.assertTrue(any(c["id"] == "general" and c["builtin"] for c in channels.list_channels(self.hub)))
        created = channels.create_channel(self.hub, "#Design Review", "UI and docs")
        self.assertEqual((created["id"], created["name"], created["builtin"]), ("design-review", "#design-review", False))
        with self.assertRaises(StoreError):
            channels.create_channel(self.hub, "design review")
        with self.assertRaises(StoreError):
            channels.delete_channel(self.hub, "general")
        channels.delete_channel(self.hub, "design-review")
        self.assertFalse(any(c["id"] == "design-review" for c in channels.list_channels(self.hub)))
        self.assertEqual(channels.create_channel(self.hub, "design-review", "again")["id"], "design-review")

    def test_slugs(self) -> None:
        cases = {"Ops Room": "ops-room", "##a__b": "a-b", "-x-": "x", "a!-b": "a-b", "a-!b": "a-b", "é1": "1"}
        for name, slug in cases.items():
            self.assertEqual(channels.slug_channel_id(name), slug, name)
        for bad in ("", "#", "  -  ", "a" * 41):
            with self.assertRaises(StoreError, msg=bad):
                channels.slug_channel_id(bad)


class MemoryReferenceTest(unittest.TestCase):
    def test_references_are_hex_ids_in_order_once(self) -> None:
        body = "[Memory #abc] [Memory #ABC-1] [Memory #abc] [Memory #xyz] [Memory #] [Memory #" + "a" * 37 + "] [Memory #d"
        self.assertEqual(messages.parse_memory_references(body), ["abc", "ABC-1"])


if __name__ == "__main__":
    unittest.main()
