"""Roles and oversight store rules the golden fixtures do not show.

The replay compares command outputs only. These tests check the rows behind them: what an
approved or rejected gate approval sends, the allowed path of the gate, effective
permissions, and the oversight audit rows, sweep and refusals.
"""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

import golden_support as g
from src.agents.store import open_hub, oversight, roles
from src.agents.store import roles_borrowed as borrowed
from src.agents.store.agents import upsert_agent
from src.agents.store.audit import list_audit_events, verify_audit_chain
from src.agents.store.clock import now_ns, rfc3339
from src.agents.store.errors import StoreError

SETTINGS_HEAD = "schema_version = 1\n\n[storage]\nbackup_retention = 3\n\n"


def _rows(hub, sql: str, args: tuple = ()) -> list[dict]:
    cur = hub.conn.execute(sql, args)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


class RoleCase(g.TempCaHome, unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.hub = open_hub()
        self.addCleanup(self.hub.close)

    def role(self, role_id: str, quota: int | None = None, recipients: int | None = None, **flags) -> dict:
        return roles.upsert_role(
            self.hub, role_id, role_id.title(), quota, recipients,
            flags.get("archive", False), flags.get("update", False), flags.get("allocate", False),
            flags.get("resp", []),
        )

    def assertStoreError(self, text: str, fn, *args) -> None:  # noqa: N802
        with self.assertRaises(StoreError) as caught:
            fn(*args)
        self.assertEqual(str(caught.exception), text)


class GateTest(RoleCase):
    def _capped_grok(self) -> None:
        self.role("capped", 0, 10)
        roles.assign_agent_role(self.hub, "grok", "capped")
        borrowed._borrowed_set_team_member(self.hub, "claude", True)

    def test_queued_send_dedupes_and_sorts_recipients(self) -> None:
        self._capped_grok()
        outcomes = roles.send_tagged_message_gated(
            self.hub, "grok", ["mistral", "claude", "grok", "system", "claude"], False, True, "hello"
        )
        self.assertEqual([o["to_agent"] for o in outcomes], ["claude", "mistral"])
        self.assertTrue(all(o["policy_decision"] == "gate_pending_role_limit" and not o["accepted"] for o in outcomes))
        pending = roles.list_pending_gate_approvals(self.hub, "pending")
        self.assertEqual(pending[0]["to_agents"], ["claude", "mistral"])
        self.assertEqual(outcomes[0]["subject"], pending[0]["subject"])
        self.assertEqual(_rows(self.hub, "SELECT COUNT(*) AS n FROM messages")[0]["n"], 0)

    def test_approving_delivers_the_wake_send(self) -> None:
        self._capped_grok()
        roles.send_tagged_message_gated(self.hub, "grok", ["claude"], False, True, "needs approval")
        pending = roles.list_pending_gate_approvals(self.hub, "pending")[0]
        resolved = roles.resolve_gate_approval(self.hub, pending["id"], True)
        self.assertEqual(resolved["status"], "approved")

        subject = pending["subject"]
        message = _rows(self.hub, "SELECT * FROM messages")
        self.assertEqual(len(message), 1)
        self.assertEqual(
            {k: message[0][k] for k in ("from_agent", "to_agent", "kind", "status", "subject", "body", "acked_at")},
            {"from_agent": "grok", "to_agent": "claude", "kind": "wake", "status": "pending",
             "subject": subject, "body": "needs approval", "acked_at": None},
        )
        recipient_set = _rows(self.hub, "SELECT * FROM message_recipient_sets")
        self.assertEqual([(r["subject"], r["recipient_ids_json"]) for r in recipient_set], [(subject, '["claude"]')])
        wakes = _rows(self.hub, "SELECT * FROM wake_requests")
        self.assertEqual(len(wakes), 1)
        wake = wakes[0]
        self.assertEqual(
            (wake["target_agent"], wake["message_id"], wake["reason"], wake["status"], wake["requires_human_gate"]),
            ("claude", message[0]["id"], f"tagged send: {subject}", "pending", 1),
        )
        wake_file = Path(self.hub.data_dir) / "wake" / f"{wake['id']}.json"
        text = wake_file.read_text(encoding="utf-8")
        self.assertFalse(text.endswith("\n"))
        self.assertEqual(json.loads(text), {
            "id": wake["id"], "target_agent": "claude", "message_id": message[0]["id"],
            "reason": f"tagged send: {subject}", "requires_human_gate": True,
            "created_at": wake["created_at"], "status": "pending",
        })
        self.assertTrue(text.startswith('{\n  "created_at": '))  # serde's sorted, two-space layout
        outcome = _rows(self.hub, "SELECT * FROM tagged_send_outcomes")
        self.assertEqual(
            [(o["to_agent"], o["accepted"], o["enrolled"], o["wake_requested"], o["policy_decision"], o["message_id"])
             for o in outcome],
            [("claude", 1, 0, 1, "accepted", message[0]["id"])],
        )
        audit = [e for e in list_audit_events(self.hub.conn) if e["operation"] == "tagged.send"]
        self.assertEqual(len(audit), 1)
        self.assertEqual((audit[0]["root_path"], audit[0]["path"]), (str(self.hub.data_dir),) * 2)
        self.assertEqual(json.loads(audit[0]["process_json"]), {
            "kind": "tagged.send", "subject": subject, "from_agent": "grok", "recipient_count": 1,
            "agent": "grok", "attribution": "registered",
        })
        verify_audit_chain(self.hub.conn)
        # Approving uses no quota, as in Rust.
        self.assertEqual(roles.gate_quota_used_today(self.hub, "grok"), 0)

    def test_rejecting_notifies_the_sender_only(self) -> None:
        self._capped_grok()
        roles.send_tagged_message_gated(self.hub, "grok", ["claude", "gemini"], True, True, "do it")
        pending = roles.list_pending_gate_approvals(self.hub)[0]
        resolved = roles.resolve_gate_approval(self.hub, pending["id"], False)
        self.assertEqual(resolved["status"], "rejected")
        self.assertIsNotNone(resolved["resolved_at"])
        messages = _rows(self.hub, "SELECT from_agent, to_agent, kind, subject, body FROM messages")
        self.assertEqual(messages, [{
            "from_agent": "system", "to_agent": "grok", "kind": "message", "subject": None,
            "body": f'Your task+wake send (subject "{pending["subject"]}") to claude, gemini was rejected by the '
                    "human approval gate: grok's daily ungated task/wake quota (0) is exhausted for today",
        }])
        self.assertEqual(_rows(self.hub, "SELECT COUNT(*) AS n FROM wake_requests")[0]["n"], 0)
        self.assertStoreError(
            f"invalid argument: gate approval {pending['id']} was already rejected",
            roles.resolve_gate_approval, self.hub, pending["id"], True,
        )

    def test_allowed_sends_use_quota_until_it_runs_out(self) -> None:
        self.role("pair", 2, 1)
        roles.assign_agent_role(self.hub, "grok", "pair")
        borrowed._borrowed_set_team_member(self.hub, "claude", True)
        for n in (1, 2):
            outcomes = roles.send_tagged_message_gated(self.hub, "grok", ["claude"], True, False, "[GOAL] ship it")
            self.assertEqual([o["policy_decision"] for o in outcomes], ["accepted"])
            self.assertEqual(roles.gate_quota_used_today(self.hub, "grok"), n)
        bodies = [r["body"] for r in _rows(self.hub, "SELECT body FROM messages")]
        self.assertEqual(bodies, ["/goal [GOAL] ship it"] * 2)
        third = roles.send_tagged_message_gated(self.hub, "grok", ["claude"], True, False, "again")
        self.assertEqual(third[0]["reason"], "grok's daily ungated task/wake quota (2) is exhausted for today")
        wide = roles.send_tagged_message_gated(self.hub, "grok", ["claude", "gemini"], True, False, "all")
        self.assertEqual(wide[0]["reason"], "broadcast targets 2 agents, exceeding grok's role limit of 1")

    def test_an_unlimited_sender_records_no_quota(self) -> None:
        borrowed._borrowed_set_team_member(self.hub, "claude", True)
        upsert_agent(self.hub, "nobody", "nobody")
        roles.send_tagged_message_gated(self.hub, "nobody", ["claude"], True, False, "go")
        self.assertEqual(roles.gate_quota_used_today(self.hub, "nobody"), 0)

    def test_task_to_an_absent_agent_is_refused_per_recipient(self) -> None:
        outcomes = borrowed._borrowed_send_tagged_message(
            self.hub, "grok", ["claude"], True, False, "work", None, None, None, None
        )
        self.assertEqual(
            [(o["accepted"], o["reason"], o["policy_decision"]) for o in outcomes],
            [(False, "task target is not a current team/session member", "task_refused_not_present")],
        )
        self.assertEqual(_rows(self.hub, "SELECT COUNT(*) AS n FROM messages")[0]["n"], 0)

    def test_wake_enrolls_a_new_member_unless_settings_forbid_it(self) -> None:
        outcomes = borrowed._borrowed_send_tagged_message(
            self.hub, "grok", ["kimi"], False, True, "wake up", None, None, None, None
        )
        self.assertEqual([(o["enrolled"], o["policy_decision"]) for o in outcomes], [(True, "wake_enrolled")])
        self.assertTrue(_rows(self.hub, "SELECT team_member FROM agents WHERE id = 'kimi'")[0]["team_member"])

        (Path(self.hub.data_dir) / "settings.toml").write_text(
            SETTINGS_HEAD + "[orchestration]\nauto_enrollment_allowed = false\n", encoding="utf-8"
        )
        outcomes = borrowed._borrowed_send_tagged_message(
            self.hub, "grok", ["qwen"], False, True, "wake up", None, None, None, None
        )
        self.assertEqual(
            [(o["accepted"], o["policy_decision"]) for o in outcomes],
            [(False, "wake_refused_auto_enrollment_disabled")],
        )

    def test_wake_denials_keep_the_message(self) -> None:
        borrowed._borrowed_set_team_member(self.hub, "claude", True)
        self.hub.conn.execute(
            "INSERT INTO agent_budgets(agent_id, limit_units, spent_units, paused, updated_at) "
            "VALUES ('claude', 2.0, 2.5, 1, 'x')"
        )
        outcomes = borrowed._borrowed_send_tagged_message(
            self.hub, "grok", ["claude"], False, True, "wake", None, None, None, None
        )
        self.assertEqual(outcomes[0]["policy_decision"], "wake_denied_budget")
        self.assertEqual(
            outcomes[0]["reason"],
            "wake request denied: invalid argument: claude is budget-paused (2.5/2 units spent); "
            "resume_agent() required before new wakes are allowed",
        )
        self.assertTrue(outcomes[0]["accepted"])
        self.hub.conn.execute("DELETE FROM agent_budgets")
        self.hub.conn.execute(
            "INSERT INTO meta(key, value) VALUES ('wake_policy', "
            "'{\"default_requires_human_gate\":false,\"allow_auto_wake\":false}')"
        )
        outcomes = borrowed._borrowed_send_tagged_message(
            self.hub, "grok", ["claude"], False, True, "wake", None, None, None, None
        )
        self.assertEqual(
            (outcomes[0]["policy_decision"], outcomes[0]["reason"]),
            ("wake_denied_policy",
             "wake request denied: invalid argument: wake policy forbids auto-wake without human gate"),
        )
        self.assertEqual(_rows(self.hub, "SELECT COUNT(*) AS n FROM messages")[0]["n"], 2)

    def test_repeated_subject_gets_a_suffix(self) -> None:
        borrowed._borrowed_set_team_member(self.hub, "claude", True)
        send = borrowed._borrowed_send_tagged_message
        first = send(self.hub, "grok", ["claude"], True, False, "a", "s1", None, None, None)
        second = send(self.hub, "grok", ["claude"], True, False, "b", "s1", None, None, None)
        self.assertEqual(first[0]["subject"], "s1")
        self.assertRegex(second[0]["subject"], r"^s1:[0-9a-f-]{36}$")


class RolePermissionTest(RoleCase):
    def test_effective_permissions_union(self) -> None:
        self.role("a", 5, 3, archive=True, resp=["x", "y"])
        self.role("b", 9, None, allocate=True, resp=["y", "z"])
        roles.assign_agent_role(self.hub, "kimi", "a")
        roles.assign_agent_role(self.hub, "kimi", "b")
        got = roles.effective_agent_permissions(self.hub, "kimi", None)
        self.assertEqual(
            {k: got[k] for k in got if k != "roles"},
            {"agent_id": "kimi", "daily_ungated_quota": 9, "max_broadcast_recipients": None,
             "can_archive_messages": True, "can_update_agent_roles": False, "can_allocate_tasks": True,
             "responsibilities": ["x", "y", "z"]},
        )
        self.assertEqual([r["id"] for r in got["roles"]], ["a", "b"])

    def test_starter_default_applies_without_an_assignment(self) -> None:
        got = roles.effective_agent_permissions(self.hub, "grok", "")
        self.assertEqual([r["id"] for r in got["roles"]], ["lead-orchestrator"])
        self.assertEqual(got["daily_ungated_quota"], 20)

    def test_delete_refuses_assigned_roles_and_drops_defaults(self) -> None:
        self.role("temp")
        roles.assign_agent_role(self.hub, "grok", "temp")
        roles.assign_agent_role(self.hub, "kimi", "temp")
        self.assertStoreError(
            "invalid argument: role temp is still assigned to 2 agent(s); unassign first",
            roles.delete_role, self.hub, "temp",
        )
        for agent in ("grok", "kimi"):
            roles.unassign_agent_role(self.hub, agent, "temp")
        roles.set_role_provider_default(self.hub, "kimi", "/w", "temp")
        roles.delete_role(self.hub, "temp")
        self.assertNotIn("temp", [d["role_id"] for d in roles.list_role_provider_defaults(self.hub)])
        self.assertStoreError("not found: temp", roles.delete_role, self.hub, "temp")

    def test_builtin_roles_cannot_be_edited_and_ids_are_trimmed(self) -> None:
        self.hub.conn.execute(
            "INSERT INTO roles(id, display_name, is_builtin, created_at, updated_at) VALUES ('fixed', 'F', 1, 'x', 'x')"
        )
        self.assertStoreError("invalid argument: role fixed is builtin and cannot be edited", self.role, "fixed")
        made = roles.upsert_role(self.hub, "  spaced\n", " Spaced ", None, None, False, False, False, [])
        self.assertEqual((made["id"], made["display_name"]), ("spaced", "Spaced"))

    def test_bad_responsibilities_json_reads_as_empty(self) -> None:
        self.role("odd", resp=["a"])
        self.hub.conn.execute("UPDATE roles SET responsibilities_json = '[1]' WHERE id = 'odd'")
        self.assertEqual(roles.get_role(self.hub, "odd")["responsibilities"], [])


class OversightWriteTest(RoleCase):
    def setUp(self) -> None:
        super().setUp()
        for agent, role in (("gemini", "lead"), ("claude", "implementer")):
            oversight.set_oversight_role(self.hub, "human", agent, role)

    def _grant(self, **request) -> dict:
        body = {"agent_id": "claude", "to_role": "reviewer", "scope": {"issue": "#1"}, "expires_at": None,
                "reason": "cover"}
        body.update(request)
        return oversight.grant_oversight_exception(self.hub, "human", body)

    def test_set_role_audits_and_clears(self) -> None:
        events = [e for e in list_audit_events(self.hub.conn) if e["path"] == "agent.gemini.oversight_role"]
        self.assertEqual(len(events), 1)
        self.assertEqual((events[0]["root_path"], events[0]["operation"], events[0]["status"]),
                         ("settings", "set_oversight_role:<none>->lead", "approved"))
        self.assertEqual(json.loads(events[0]["process_json"]),
                         {"field": "agent.gemini.oversight_role", "scope": "gemini"})
        cleared = oversight.set_oversight_role(self.hub, "human", "gemini", "  ")
        self.assertIsNone(cleared["oversight_role"])
        self.assertEqual(list_audit_events(self.hub.conn)[-1]["operation"], "clear_oversight_role:lead")
        before = len(list_audit_events(self.hub.conn))
        oversight.set_oversight_role(self.hub, "human", "gemini", None)  # unchanged: no row
        self.assertEqual(len(list_audit_events(self.hub.conn)), before)
        self.assertStoreError(
            "invalid argument: only the owner can change this oversight setting; a lead cannot enable it",
            oversight.set_oversight_role, self.hub, "gemini", "claude", "lead",
        )
        self.assertStoreError("not found: ghost", oversight.set_oversight_role, self.hub, "human", "ghost", "lead")

    def test_authority_row_and_unknown_value(self) -> None:
        oversight.set_oversight_exception_authority(self.hub, "human", True)
        event = list_audit_events(self.hub.conn)[-1]
        self.assertEqual((event["root_path"], event["path"], event["operation"], event["status"]),
                         ("oversight", "exception_authority", "oversight.authority", "approved"))
        self.assertEqual(event["process_json"], '{"actor":"human","from":"owner","to":"delegated_lead"}')
        self.hub.conn.execute("UPDATE meta SET value = 'anyone' WHERE key = 'oversight_exception_authority'")
        self.assertStoreError(
            "invalid argument: unknown oversight exception authority: anyone",
            oversight.oversight_exception_authority, self.hub,
        )

    def test_sweep_expires_lapsed_grants(self) -> None:
        soon = rfc3339(now_ns() + 3_600 * 10**9)
        grant = self._grant(expires_at=soon)
        grant_id = json.loads(grant["process_json"])["grant_id"]
        self.assertEqual(oversight.effective_oversight_role(self.hub, "claude"), "reviewer")
        self.assertEqual(oversight.sweep_oversight_exceptions(self.hub), 0)
        written = oversight.sweep_oversight_exceptions_at(self.hub, now_ns() + 7_200 * 10**9)
        self.assertEqual(written, 1)
        expired = json.loads(list_audit_events(self.hub.conn)[-1]["process_json"])
        self.assertEqual((expired["action"], expired["grant_id"], expired["reason"], expired["granted_by"],
                          expired["actor"]), ("expire", grant_id, "deadline", "human", "human"))
        self.assertEqual(oversight.effective_oversight_role(self.hub, "claude"), "implementer")
        self.assertEqual(oversight.sweep_oversight_exceptions_at(self.hub, now_ns() + 7_200 * 10**9), 0)

    def test_completed_task_lapses_its_grant(self) -> None:
        self.hub.conn.execute(
            "INSERT INTO tasks(id, title, status, steps_json, created_at, updated_at) "
            "VALUES ('t1', 'T', 'pending', '[]', 'x', 'x')"
        )
        self._grant(scope={"task_id": "t1"})
        self.assertEqual(oversight.effective_oversight_role(self.hub, "claude"), "reviewer")
        self.hub.conn.execute("UPDATE tasks SET status = 'done' WHERE id = 't1'")
        self.assertEqual(oversight.effective_oversight_role(self.hub, "claude"), "implementer")
        self.assertEqual(oversight.sweep_oversight_exceptions(self.hub), 1)
        self.assertEqual(json.loads(list_audit_events(self.hub.conn)[-1]["process_json"])["reason"], "task completed")

    def test_grant_refusals(self) -> None:
        self.assertStoreError("invalid argument: an exception cannot assign the trial role",
                              lambda: self._grant(to_role="trial"))
        self.assertStoreError("invalid argument: oversight reason exceeds 500 characters",
                              lambda: self._grant(reason="x" * 501))
        self.assertStoreError("invalid argument: oversight scope branch exceeds 200 characters",
                              lambda: self._grant(scope={"branch": "b" * 201}))
        self.assertStoreError(
            "invalid argument: expires_at must be RFC3339: input contains invalid characters",
            lambda: self._grant(expires_at="tomorrow-ish-o-clock"),
        )
        self.assertStoreError("not found: ghost", lambda: self._grant(agent_id="ghost"))
        self.assertStoreError(
            "invalid argument: only the owner can grant oversight exceptions",
            oversight.revoke_oversight_exception, self.hub, "gemini", "x", "why",
        )

    def test_grant_from_none_and_graduate_row(self) -> None:
        upsert_agent(self.hub, "kimi", "Kimi")
        grant = self._grant(agent_id="kimi", expires_at="2099-06-01T12:00:00.5+02:00")
        fact = json.loads(grant["process_json"])
        self.assertEqual((fact["from"], fact["expires_at"]), ("<none>", "2099-06-01T10:00:00.500+00:00"))
        oversight.set_oversight_role(self.hub, "human", "kimi", "trial")
        self.assertStoreError(
            "invalid argument: graduation must assign a non-trial oversight role",
            oversight.graduate_trial, self.hub, "human", "kimi", "trial", "r",
        )
        record = oversight.graduate_trial(self.hub, "human", "kimi", " observer ", " done ")
        self.assertEqual(record["oversight_role"], "observer")
        event = list_audit_events(self.hub.conn)[-1]
        self.assertEqual((event["path"], event["operation"], event["process_json"]),
                         ("agent.kimi", "oversight.trial_graduated",
                          '{"agent":"kimi","granted_by":"human","reason":"done","to":"observer"}'))
        verify_audit_chain(self.hub.conn)

    def test_sync_lock_refuses_writes(self) -> None:
        lock = Path(self.hub.data_dir) / "sync" / "lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text(json.dumps({"pid": os.getpid(), "started_at": "now", "action": "push"}))
        for call in (
            lambda: oversight.set_oversight_role(self.hub, "human", "claude", "lead"),
            lambda: oversight.set_oversight_exception_authority(self.hub, "human", True),
            lambda: self._grant(),
        ):
            self.assertStoreError("invalid argument: hub is locked for cloud sync", call)


if __name__ == "__main__":
    unittest.main()
