"""Replays the ``roles`` and ``oversight`` families of ``store_work/_script.json``.

Every case these families record for the 18 role and oversight commands is produced by
Python through the routes and compared with the fixture byte for byte. The oversight
family's two ``hub_list_agents`` cases (steps 17 and 26), which P4's replay skipped, are
replayed here through P4's route.

The oversight family's ``hub_create_task`` (step 3) belongs to the workflow lane. It is run
through ``_borrowed_create_task`` below, a minimal insert whose output carries the same
id and timestamps, so the task id binds and the placeholder numbering matches. Its case
is not compared.
"""

from __future__ import annotations

import os
import unittest
import uuid
from unittest import mock

import golden_support as g
from src.agents import routes
from src.agents.store import agents as store_agents
from src.agents.store import open_hub, roles, roles_borrowed
from src.agents.store.clock import now_rfc3339
from src.agents.store.jsontext import to_compact
from src.shared.errors import JobError
from src.shared.request import Request

# Tauri command -> (method, route path); GET and DELETE take the input as the query.
COMMANDS = {
    "hub_list_roles": ("GET", "/ca/roles"),
    "hub_get_role": ("GET", "/ca/roles/role"),
    "hub_upsert_role": ("POST", "/ca/roles"),
    "hub_delete_role": ("DELETE", "/ca/roles"),
    "hub_assign_agent_role": ("POST", "/ca/roles/assign"),
    "hub_unassign_agent_role": ("POST", "/ca/roles/unassign"),
    "hub_list_agent_roles": ("GET", "/ca/roles/agent"),
    "hub_effective_agent_permissions": ("GET", "/ca/roles/effective"),
    "hub_gate_quota_used_today": ("GET", "/ca/roles/quota-used"),
    "hub_list_pending_gate_approvals": ("GET", "/ca/roles/gate-approvals"),
    "hub_resolve_gate_approval": ("POST", "/ca/roles/gate-approvals/resolve"),
    "hub_list_role_provider_defaults": ("GET", "/ca/roles/provider-defaults"),
    "hub_set_role_provider_default": ("POST", "/ca/roles/provider-defaults"),
    "hub_set_oversight_role": ("PATCH", "/ca/oversight/role"),
    "hub_set_oversight_exception_authority": ("PATCH", "/ca/oversight/authority"),
    "hub_grant_oversight_exception": ("POST", "/ca/oversight/exceptions"),
    "hub_revoke_oversight_exception": ("POST", "/ca/oversight/exceptions/revoke"),
    "hub_graduate_trial": ("POST", "/ca/oversight/graduate"),
    "hub_list_agents": ("GET", "/ca/agents"),
}
NOT_COMPARED = {"hub_create_task"}


def route(method: str, path: str) -> routes.Route:
    found = [r for r in routes.all_routes() if r.method == method and r.path == path]
    if len(found) != 1:
        raise LookupError(f"{method} {path}: {len(found)} rows")
    return found[0]


def _borrowed_create_task(payload: dict) -> dict:
    """``create_task`` for the replay only (workflow lane): the row grant scopes check."""
    args = payload["args"]
    task_id, now = str(uuid.uuid4()), now_rfc3339()
    with open_hub() as hub:
        for step in args["steps"]:
            store_agents.upsert_agent(hub, step["agent"], step["agent"])
        hub.conn.execute(
            "INSERT INTO tasks(id, title, workspace_path, status, step_index, steps_json, created_at,"
            " updated_at, last_message_id, output_watermark_id, attempts_json, open_agents_json,"
            " pending_agents_json, max_parallel, require_human_approval)"
            " VALUES (?, ?, ?, 'pending', 0, ?, ?, ?, NULL, NULL, '{}', '[]', '[]', ?, ?)",
            (task_id, args["title"], args["workspace"], to_compact(args["steps"]), now, now,
             args["max_parallel"] or 4, int(args["require_human_approval"])),
        )
    # Sorted-key order puts created_at, id, then updated_at, as in the full TaskRecord.
    return {"created_at": now, "id": task_id, "status": "pending", "title": args["title"], "updated_at": now}


def dispatch(_cx: g.ReplayContext, cmd: str, payload: dict) -> object:
    if cmd == "setup.upsert_agent":
        with open_hub() as hub:
            store_agents.upsert_agent(hub, payload["id"], payload["display_name"])
        return None
    if cmd == "setup.set_team_member":
        with open_hub() as hub:
            roles_borrowed._borrowed_set_team_member(hub, payload["id"], payload["enrolled"])
        return None
    if cmd == "setup.send_tagged_message_gated":
        with open_hub() as hub:
            return roles.send_tagged_message_gated(
                hub, payload["from"], payload["to"], payload["is_task"], payload["is_wake"], payload["body"]
            )
    if cmd == "hub_create_task":
        return _borrowed_create_task(payload)
    if cmd not in COMMANDS:
        raise g.NotPorted(cmd)
    method, path = COMMANDS[cmd]
    if method in ("GET", "DELETE"):
        request = Request(args=(), query={k: [v] for k, v in payload.items() if v is not None})
    else:
        request = Request(args=(), query={}, json=payload)
    try:
        return route(method, path).call(request)
    except JobError as err:
        raise g.CommandError(str(err)) from err


class RolesAndOversightReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.published: list[tuple[str, object]] = []
        publish = mock.patch("src.agents.events.publish", side_effect=lambda t, p: self.published.append((t, p)) or 0)
        publish.start()
        self.addCleanup(publish.stop)

    def _set_home(self, cx: g.ReplayContext) -> None:
        os.environ["CA_HOME"] = str(cx.home)

    def _check_family(self, family: str, expected_commands: set[str], expected_steps: int) -> None:
        result = g.StoreWorkReplay(dispatch).run(family, prepare=self._set_home)
        self.assertEqual(result.skipped, [])
        self.assertEqual(set(result.replayed) - NOT_COMPARED, expected_commands)
        compared = 0
        for cmd, cases in result.replayed.items():
            if cmd in NOT_COMPARED:
                continue
            stored_text = g.fixture_text(g.STORE_WORK, f"{cmd}.json")
            stored = g.load_fixture(g.STORE_WORK, f"{cmd}.json")
            mine = {(c["family"], c["step"]): c for c in cases}
            recorded = [c for c in stored["cases"] if c["family"] == family]
            self.assertEqual(len(mine), len(recorded), cmd)
            for case in recorded:
                key = (case["family"], case["step"])
                self.assertIn(key, mine, f"{cmd} {key} not replayed")
                self.assertEqual(g.to_fixture_text(mine[key]), g.to_fixture_text(case), f"{cmd} {key}")
                compared += 1
            # The whole file, with other families' cases taken from the fixture.
            rebuilt = {"command": cmd, "cases": [mine.get((c["family"], c["step"]), c) for c in stored["cases"]]}
            self.assertEqual(g.to_fixture_text(rebuilt), stored_text, cmd)
        self.assertEqual(compared, expected_steps)
        # The Tauri role and oversight commands take no AppHandle: they emitted nothing.
        self.assertEqual(self.published, [])

    def test_roles_family_matches_fixtures_byte_for_byte(self) -> None:
        commands = {c for c, (_m, p) in COMMANDS.items() if p.startswith("/ca/roles")}
        self.assertEqual(len(commands), 13)
        # 40 steps less 5 setup steps.
        self._check_family("roles", commands, 35)

    def test_oversight_family_matches_fixtures_byte_for_byte(self) -> None:
        commands = {c for c, (_m, p) in COMMANDS.items() if p.startswith("/ca/oversight")} | {"hub_list_agents"}
        self.assertEqual(len(commands), 6)
        # 21 oversight-command steps plus hub_list_agents at steps 17 and 26.
        self._check_family("oversight", commands, 23)


if __name__ == "__main__":
    unittest.main()
