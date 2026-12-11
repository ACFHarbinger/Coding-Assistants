"""Agents store and routes: the Rust unit tests' cases, the audit rows, events and the sync lock."""

from __future__ import annotations

import json
import os
import unittest
from unittest import mock

import golden_support as g
from src.agents.routes import agents as agent_routes
from src.agents.store import StoreError, agents, audit, open_hub, oversight, sync_lock
from src.agents.store.jsontext import to_compact
from src.shared.errors import JobError
from src.shared.request import Request


def find(hub, agent_id: str) -> dict:
    return next(a for a in agents.list_agents(hub) if a["id"] == agent_id)


def settings_ops(hub) -> list[tuple[str, str]]:
    return [
        (e["path"], e["operation"])
        for e in audit.list_audit_events(hub.conn)
        if e["root_path"] == audit.SETTINGS_AUDIT_ROOT
    ]


class StoreCase(g.TempCaHome, unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.hub = open_hub()
        self.addCleanup(self.hub.close)

    def assertStoreError(self, kind: str, text: str | None = None):  # noqa: N802
        test = self

        class _Ctx:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                test.assertIsInstance(exc, StoreError)
                test.assertEqual(exc.kind, kind, str(exc))
                if text is not None:
                    test.assertEqual(str(exc), text)
                return True

        return _Ctx()


class SeedTest(StoreCase):
    def test_fresh_hub_roster(self) -> None:
        listed = agents.list_agents(self.hub)
        self.assertEqual([a["id"] for a in listed], sorted(a for a, _ in __import__("src.agents.store.seed", fromlist=["x"]).WELL_KNOWN_AGENTS))
        self.assertEqual([a["id"] for a in listed if a["team_member"]], ["human"])
        self.assertEqual(find(self.hub, "claude")["display_name"], "Claude Code")
        self.assertEqual(
            list(find(self.hub, "human")),
            [
                "id", "display_name", "created_at", "card_json", "team_member", "avatar_attachment_id",
                "role", "oversight_role", "effective_oversight_role", "custom_display_name",
                "animated_avatar", "vtuber_character",
            ],
        )

    def test_rename_survives_upserts(self) -> None:  # profile.rs
        agents.set_agent_display_name(self.hub, "claude", "Claude Architect")
        for name in ("claude", "Claude Code"):
            agents.upsert_agent(self.hub, "claude", name)
            self.assertEqual(find(self.hub, "claude")["display_name"], "Claude Architect")
        agents.upsert_agent(self.hub, "grok", "grok")
        self.assertEqual(find(self.hub, "grok")["display_name"], "Grok Build")
        agents.upsert_agent(self.hub, "newbie", "newbie")
        agents.upsert_agent(self.hub, "newbie", "Newbie Agent")
        self.assertEqual(find(self.hub, "newbie")["display_name"], "Newbie Agent")


class DisplayNameTest(StoreCase):
    def test_rename_records_audit(self) -> None:
        human = agents.set_agent_display_name(self.hub, "human", "Alice Dev")
        self.assertEqual((human["display_name"], human["custom_display_name"]), ("Alice Dev", True))
        agents.set_agent_display_name(self.hub, "claude", "  Claude Architect ")
        self.assertEqual(
            settings_ops(self.hub),
            [
                ("agent.human.display_name", "rename:Human->Alice Dev"),
                ("agent.claude.display_name", "rename:Claude Code->Claude Architect"),
            ],
        )
        events = audit.list_audit_events(self.hub.conn)
        self.assertEqual({e["status"] for e in events}, {"approved"})
        self.assertEqual(json.loads(events[0]["process_json"]), {"field": "agent.human.display_name", "scope": "human"})
        self.assertEqual(events[0]["process_json"], '{"field":"agent.human.display_name","scope":"human"}')
        self.assertEqual(audit.verify_audit_chain(self.hub.conn), 2)

    def test_rejections(self) -> None:
        with self.assertStoreError("invalid", "invalid argument: display name cannot be empty"):
            agents.set_agent_display_name(self.hub, "human", "   ")
        with self.assertStoreError("invalid", "invalid argument: display name exceeds maximum length of 64 characters"):
            agents.set_agent_display_name(self.hub, "human", "a" * 65)
        agents.set_agent_display_name(self.hub, "human", "é" * 64)  # 64 characters, 128 bytes: fine
        with self.assertStoreError(
            "invalid", "invalid argument: display name 'claude code' is already in use by agent 'claude'"
        ):
            agents.set_agent_display_name(self.hub, "grok", "claude code")
        with self.assertStoreError("not_found", "not found: nonexistent"):
            agents.set_agent_display_name(self.hub, "nonexistent", "Ghost")

    def test_case_folding_is_ascii_only(self) -> None:
        agents.set_agent_display_name(self.hub, "human", "Éva")
        agents.set_agent_display_name(self.hub, "grok", "éva")  # differs outside ASCII
        self.assertEqual(find(self.hub, "grok")["display_name"], "éva")

    def test_same_name_is_a_no_op(self) -> None:
        self.assertEqual(agents.set_agent_display_name(self.hub, "human", "Human")["display_name"], "Human")
        self.assertEqual(settings_ops(self.hub), [])
        self.assertFalse(find(self.hub, "human")["custom_display_name"])


class RoleTest(StoreCase):
    def test_assign_clear_and_audit(self) -> None:  # role.rs
        self.assertEqual(agents.set_agent_role(self.hub, "gemini", " reviewer ")["role"], "reviewer")
        self.assertIsNone(agents.set_agent_role(self.hub, "gemini", None)["role"])
        agents.set_agent_role(self.hub, "gemini", "implementer")
        self.assertIsNone(agents.set_agent_role(self.hub, "gemini", "   ")["role"])
        agents.set_agent_role(self.hub, "human", "Lead Architect")
        agents.set_agent_role(self.hub, "human", "Lead Architect")  # unchanged: no audit row
        self.assertEqual(
            settings_ops(self.hub),
            [
                ("agent.gemini.role", "set_role:<none>->reviewer"),
                ("agent.gemini.role", "clear_role:reviewer"),
                ("agent.gemini.role", "set_role:<none>->implementer"),
                ("agent.gemini.role", "clear_role:implementer"),
                ("agent.human.role", "set_role:<none>->Lead Architect"),
            ],
        )

    def test_rejections(self) -> None:
        with self.assertStoreError("invalid", "invalid argument: team role exceeds maximum length of 64 characters"):
            agents.set_agent_role(self.hub, "claude", "a" * 65)
        with self.assertStoreError("not_found", "not found: does_not_exist"):
            agents.set_agent_role(self.hub, "does_not_exist", "lead")


class CardTest(StoreCase):
    def test_card_json_keeps_struct_order(self) -> None:
        card = {"output_format": None, "input_schema": {"z": 1, "a": [2.5]}, "description": "d", "name": "Gemini"}
        agents.upsert_agent_card(self.hub, "gemini", card)
        got = find(self.hub, "gemini")
        self.assertEqual(
            got["card_json"],
            '{"name":"Gemini","description":"d","specializations":[],"input_schema":{"a":[2.5],"z":1},"output_format":null}',
        )
        self.assertEqual(got["display_name"], "Gemini")
        agents.set_agent_display_name(self.hub, "gemini", "Gemini Pro")
        agents.upsert_agent_card(self.hub, "gemini", {**card, "name": "Other"})
        self.assertEqual(find(self.hub, "gemini")["display_name"], "Gemini Pro")
        agents.upsert_agent_card(self.hub, "fresh", {"name": "Fresh", "description": "new"})
        self.assertEqual(find(self.hub, "fresh")["display_name"], "Fresh")

    def test_card_shape_is_checked(self) -> None:
        for bad in (None, {"name": "x"}, {"name": 1, "description": ""}, {"name": "x", "description": "", "specializations": [1]}):
            with self.assertStoreError("invalid"):
                agents.agent_card(bad)


class RegisterTest(StoreCase):
    def test_register(self) -> None:  # register.rs
        record = agents.register_agent(self.hub, "cross/claude", "Claude Cross")
        self.assertTrue(record["custom_display_name"])
        self.assertEqual(agents.register_agent(self.hub, "cross/claude", " Claude Cross ")["created_at"], record["created_at"])
        with self.assertStoreError("invalid", "invalid argument: agent 'cross/claude' is already registered as 'Claude Cross'"):
            agents.register_agent(self.hub, "cross/claude", "Other Name")
        with self.assertStoreError("invalid"):
            agents.register_agent(self.hub, "ggwall/claude", "claude cross")
        for bad in ("", "Cross/Claude", "a/b/c", "cross/", "/claude", "cross claude", "x" * 65):
            with self.assertStoreError("invalid"):
                agents.register_agent(self.hub, bad, "X")
        self.assertIn(("agent.cross/claude.register", "register:Claude Cross"), settings_ops(self.hub))


class SyncLockTest(StoreCase):
    def _lock(self, body: object) -> None:
        path = sync_lock.lock_path(self.hub.data_dir)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(body))

    def test_live_lock_refuses_audited_writes(self) -> None:
        self._lock({"pid": os.getpid(), "started_at": "now", "action": "up"})
        with self.assertStoreError("invalid", "invalid argument: hub is locked for cloud sync"):
            agents.set_agent_role(self.hub, "claude", "lead")
        # As in Rust the role row was written before the audit write refused.
        self.assertEqual(find(self.hub, "claude")["role"], "lead")
        self.assertEqual(settings_ops(self.hub), [])
        self.assertTrue(agents.list_agents(self.hub))

    def test_stale_or_malformed_lock_is_ignored(self) -> None:
        for body in ({"pid": 0, "started_at": "x", "action": "up"}, {"pid": os.getpid(), "started_at": "x", "action": " "}, "junk"):
            self._lock(body)
            self.assertFalse(sync_lock.is_held(self.hub.data_dir), body)


class OversightReadTest(StoreCase):
    def _fact(self, action: str, grant: str, to: str = "reviewer", **extra: object) -> None:
        body = {
            "action": action, "grant_id": grant, "agent": "claude", "from": "implementer", "to": to,
            "scope": {"task_id": extra.pop("task_id", None), "issue": "#1", "branch": None},
            "granted_by": "human", "started_at": "2026-01-01T00:00:00Z",
            "expires_at": extra.pop("expires_at", None), "reason": "r", **extra,
        }
        audit.record_audit_event(self.hub, oversight.OVERSIGHT_ROOT, "agent.claude", oversight.OP_EXCEPTION, to_compact(body))

    def test_effective_role(self) -> None:
        self.hub.conn.execute("UPDATE agents SET oversight_role = 'implementer' WHERE id = 'claude'")
        self.assertEqual(find(self.hub, "claude")["effective_oversight_role"], "implementer")
        self._fact("grant", "g1")
        self._fact("grant", "g2", to="lead", expires_at="2099-01-01T00:00:00Z")
        self.assertEqual(find(self.hub, "claude")["effective_oversight_role"], "lead")  # newest active wins
        self._fact("revoke", "g2")
        self.assertEqual(find(self.hub, "claude")["effective_oversight_role"], "reviewer")
        self._fact("grant", "g3", to="observer", expires_at="2000-01-01T00:00:00Z")  # already lapsed
        self.hub.conn.execute(
            "INSERT INTO tasks(id, title, status, steps_json, created_at, updated_at) VALUES ('t1', 't', 'done', '[]', 'x', 'x')"
        )
        self._fact("grant", "g4", to="observer", task_id="t1")  # its task is done
        self.assertEqual(find(self.hub, "claude")["effective_oversight_role"], "reviewer")
        self.assertIsNone(find(self.hub, "gemini")["effective_oversight_role"])

    def test_bad_stored_expiry_fails_the_list(self) -> None:
        self._fact("grant", "g1", expires_at="tomorrow at noon UTC")
        with self.assertStoreError("invalid", "invalid argument: stored expires_at is invalid: input contains invalid characters"):
            agents.list_agents(self.hub)


class AuditChainFixtureTest(unittest.TestCase):
    def test_hash_matches_every_rust_event(self) -> None:
        chain = g.load_fixture("audit", "chain.json")
        for event in chain["events"]:
            columns = event["columns"]
            self.assertEqual(to_compact({k: columns[k] for k in chain["canonical_keys_in_order"]}), event["event_hash_input_utf8"])
            self.assertEqual(audit.event_hash(columns), columns["event_hash"], columns["id"])


class RouteTest(g.TempCaHome, unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.published: list[tuple[str, object]] = []
        patcher = mock.patch("src.agents.events.publish", side_effect=lambda t, p: self.published.append((t, p)) or 0)
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def call(fn, body: dict | None = None):
        return fn(Request(args=(), query={}, json=body))

    def test_init_and_data_dir_use_ca_home(self) -> None:
        self.assertEqual(self.call(agent_routes.hub_init), str(self.ca_home))
        self.assertEqual(self.call(agent_routes.hub_get_data_dir), str(self.ca_home))
        self.assertTrue((self.ca_home / "hub.db").is_file())

    def test_events_only_after_success(self) -> None:
        self.call(agent_routes.hub_set_agent_role, {"agent_id": "claude", "role": "lead"})
        self.call(agent_routes.hub_set_agent_role, {"agent_id": "claude", "role": "lead"})  # no-op still emits
        with self.assertRaises(JobError) as ctx:
            self.call(agent_routes.hub_set_agent_display_name, {"agent_id": "nobody", "display_name": "X"})
        self.assertEqual((str(ctx.exception), ctx.exception.status), ("not found: nobody", 404))
        self.assertIsNone(self.call(agent_routes.hub_upsert_agent_card, {"agent": "kimi", "card": {"name": "K", "description": ""}}))
        self.assertEqual(self.published, [("hub:agents-changed", None)] * 2)

    def test_body_types(self) -> None:
        for fn, body in (
            (agent_routes.hub_set_agent_display_name, {"agent_id": "claude"}),
            (agent_routes.hub_set_agent_role, {"agent_id": 3, "role": None}),
            (agent_routes.hub_set_agent_role, {"agent_id": "claude", "role": 3}),
            (agent_routes.hub_upsert_agent_card, {"agent": "kimi", "card": {"name": "K"}}),
            (agent_routes.hub_set_agent_role, ["claude"]),
            (agent_routes.hub_upsert_agent_card, "kimi"),
        ):
            with self.assertRaises(JobError) as ctx:
                self.call(fn, body)
            self.assertEqual(ctx.exception.status, 400, body)

    def test_unopenable_hub_db_is_a_store_error(self) -> None:
        self.ca_home.mkdir(parents=True)
        (self.ca_home / "hub.db").write_bytes(b"not a database, just some bytes" * 64)
        with self.assertRaises(JobError) as ctx:
            self.call(agent_routes.hub_list_agents)
        self.assertEqual((str(ctx.exception), ctx.exception.status), ("sqlite: file is not a database", 500))
        blocked = self.tmp / "blocked"
        blocked.write_text("a file where the data dir should be")
        with mock.patch.dict(os.environ, {"CA_HOME": str(blocked)}), self.assertRaises(JobError) as ctx:
            self.call(agent_routes.hub_get_data_dir)
        self.assertTrue(str(ctx.exception).startswith("io: "), str(ctx.exception))
        self.assertEqual(ctx.exception.status, 500)

    def test_newer_hub_db_is_refused_with_500(self) -> None:
        self.call(agent_routes.hub_init)
        import sqlite3
        from contextlib import closing

        with closing(sqlite3.connect(self.ca_home / "hub.db", isolation_level=None)) as raw:
            raw.execute("UPDATE meta SET value = '4' WHERE key = 'schema_version'")
        with self.assertRaises(JobError) as ctx:
            self.call(agent_routes.hub_list_agents)
        self.assertEqual(ctx.exception.status, 500)
        self.assertTrue(str(ctx.exception).startswith("unsupported hub.db: schema_version 4 is newer"))


if __name__ == "__main__":
    unittest.main()
