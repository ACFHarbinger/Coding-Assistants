"""The roles and oversight routes over HTTP: roles, bodies, queries and refusals."""

from __future__ import annotations

import unittest

from src.agents import routes
from src.agents.routes import oversight as oversight_routes
from src.agents.routes import roles as roles_routes
from src.server import accounts
from support import ServerCase

WRITE_BODIES = {
    ("POST", "/ca/roles"): {"args": {
        "id": "reviewer", "displayName": "Reviewer", "dailyUngatedQuota": 3, "maxBroadcastRecipients": None,
        "canArchiveMessages": False, "canUpdateAgentRoles": False, "canAllocateTasks": False,
        "responsibilities": ["reviewer"],
    }},
    ("DELETE", "/ca/roles?id=reviewer"): None,
    ("POST", "/ca/roles/assign"): {"agent_id": "cross/claude", "role_id": "reviewer"},
    ("POST", "/ca/roles/unassign"): {"agent_id": "cross/claude", "role_id": "reviewer"},
    ("POST", "/ca/roles/provider-defaults"): {"provider": "grok", "workspace": None, "role_id": "reviewer"},
    ("POST", "/ca/roles/gate-approvals/resolve"): {"id": "missing", "approve": True},
    ("PATCH", "/ca/oversight/role"): {"agent_id": "claude", "role": "lead"},
    ("PATCH", "/ca/oversight/authority"): {"delegated_lead": True},
    ("POST", "/ca/oversight/exceptions"): {"granted_by": "human", "request": {
        "agent_id": "claude", "to_role": "reviewer", "scope": {"issue": "#1"}, "expires_at": None, "reason": "r",
    }},
    ("POST", "/ca/oversight/exceptions/revoke"): {"actor": "human", "grant_id": "x", "reason": "r"},
    ("POST", "/ca/oversight/graduate"): {"actor": "human", "agent_id": "claude", "to_role": "lead", "reason": "r"},
}
READS = (
    "/ca/roles", "/ca/roles/role?id=cto", "/ca/roles/agent?agent_id=human",
    "/ca/roles/effective?agent_id=grok", "/ca/roles/quota-used?agent_id=grok",
    "/ca/roles/provider-defaults", "/ca/roles/gate-approvals",
)


class RouteTableTest(unittest.TestCase):
    def test_writes_are_overseer_and_reads_any(self) -> None:
        rows = roles_routes.ROUTES + oversight_routes.ROUTES
        self.assertEqual(len(roles_routes.ROUTES), 13)
        self.assertEqual(len(oversight_routes.ROUTES), 5)
        for row in rows:
            with self.subTest(row=row[:2]):
                expected = routes.ANY if row.method == "GET" else routes.OVERSEER
                self.assertEqual(row.role, expected)
                self.assertNotIn("{", row.path)  # ids travel in the body or the query
        self.assertEqual({(m, p.split("?")[0]) for m, p in WRITE_BODIES},
                         {(r.method, r.path) for r in rows if r.method != "GET"})


class RolesOverHttpTest(ServerCase):
    def test_partner_is_refused_every_write_and_may_read(self) -> None:
        overseer = accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.start()
        for (method, path), body in WRITE_BODIES.items():
            with self.subTest(path=path):
                status, _, payload = self.call(method, path, body, token=partner)
                self.assertEqual((status, payload), (403, {"error": "overseer role required"}))
        for path in READS:
            with self.subTest(path=path):
                self.assertEqual(self.call("GET", path, token=partner)[0], 200)
        # Nothing the partner sent changed the store.
        self.assertIsNone(self.call("GET", "/ca/roles/role?id=reviewer", token=overseer)[2])

    def test_overseer_round_trip_with_slash_ids(self) -> None:
        self.start()  # no accounts yet: the caller is the local overseer
        status, _, role = self.call("POST", "/ca/roles", WRITE_BODIES[("POST", "/ca/roles")])
        self.assertEqual((status, role["id"], role["daily_ungated_quota"]), (200, "reviewer", 3))
        self.assertEqual(self.call("POST", "/ca/roles/assign", {"agent_id": "cross/claude", "role_id": "reviewer"})[:1],
                         (200,))
        status, _, assigned = self.call("GET", "/ca/roles/agent?agent_id=cross%2Fclaude")
        self.assertEqual((status, [r["id"] for r in assigned]), (200, ["reviewer"]))
        status, _, effective = self.call("GET", "/ca/roles/effective?agent_id=cross/claude&workspace=")
        self.assertEqual((status, effective["daily_ungated_quota"]), (200, 3))
        status, _, payload = self.call("DELETE", "/ca/roles?id=reviewer")
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"],
                         "invalid argument: role reviewer is still assigned to 1 agent(s); unassign first")
        self.call("POST", "/ca/roles/unassign", {"agent_id": "cross/claude", "role_id": "reviewer"})
        self.assertEqual(self.call("DELETE", "/ca/roles?id=reviewer")[::2], (200, None))
        self.assertEqual(self.call("GET", "/ca/roles/role?id=reviewer")[::2], (200, None))

    def test_store_errors_and_bad_bodies(self) -> None:
        self.start()
        cases = (
            ("POST", "/ca/roles/gate-approvals/resolve", {"id": "nope", "approve": True}, 404, "not found: nope"),
            ("POST", "/ca/roles/gate-approvals/resolve", {"id": "nope", "approve": "yes"}, 400,
             "approve must be true or false"),
            ("POST", "/ca/roles", {"args": {"id": "r"}}, 400, "args.responsibilities must be a list of strings"),
            ("POST", "/ca/roles", {"args": {**WRITE_BODIES[("POST", "/ca/roles")]["args"], "dailyUngatedQuota": 1.5}},
             400, "args.dailyUngatedQuota must be an integer or null"),
            ("GET", "/ca/roles/role", None, 400, "query parameter id is required"),
            ("PATCH", "/ca/oversight/role", {"agent_id": "claude", "role": "wizard"}, 400,
             "invalid argument: oversight role must be implementer, reviewer, lead, observer, or trial (got wizard)"),
            ("PATCH", "/ca/oversight/authority", {"delegated_lead": 1}, 400, "delegated_lead must be true or false"),
            ("POST", "/ca/oversight/exceptions", {"granted_by": "human", "request": {"agent_id": "claude"}}, 400,
             "scope must be an object"),
            ("POST", "/ca/oversight/exceptions/revoke", {"actor": "human", "grant_id": "g", "reason": "r"}, 404,
             "not found: oversight exception g"),
        )
        for method, path, body, status, error in cases:
            with self.subTest(path=path, body=body):
                got_status, _, payload = self.call(method, path, body)
                self.assertEqual((got_status, payload), (status, {"error": error}))

    def test_oversight_routes_act_as_the_owner(self) -> None:
        self.start()
        # A body actor is ignored: the setters always act as human.
        body = {"agent_id": "gemini", "role": "lead", "actor": "x"}
        status, _, record = self.call("PATCH", "/ca/oversight/role", body)
        self.assertEqual((status, record["oversight_role"], record["effective_oversight_role"]), (200, "lead", "lead"))
        self.assertEqual(self.call("PATCH", "/ca/oversight/authority", {"delegated_lead": True})[::2], (200, None))
        grant = WRITE_BODIES[("POST", "/ca/oversight/exceptions")] | {"granted_by": "gemini"}
        status, _, event = self.call("POST", "/ca/oversight/exceptions", grant)
        self.assertEqual((status, event["operation"], event["status"]), (200, "oversight.exception", "approved"))
        status, _, agents = self.call("GET", "/ca/agents")
        claude = next(a for a in agents if a["id"] == "claude")
        self.assertEqual(claude["effective_oversight_role"], "reviewer")


if __name__ == "__main__":
    unittest.main()
