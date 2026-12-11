"""Messaging routes over HTTP on 127.0.0.1 port 0: the table order, bodies, query ids,
errors, the raised body limit, and that no event is published."""

from __future__ import annotations

import unittest
from urllib.parse import quote

from src.agents import events
from src.agents.routes import DEFAULT_BODY_LIMIT, messages as message_routes
from src.server import routes as server_routes
from support import ServerCase


class RouteTableTest(unittest.TestCase):
    def test_literal_rows_answer_before_the_id_rows(self) -> None:
        table = server_routes.table()
        for method, path, expected in (
            ("GET", "/ca/messages/counts", "/ca/messages/counts"),
            ("POST", "/ca/messages/poll", "/ca/messages/poll"),
            ("GET", "/ca/messages/tagged", "/ca/messages/tagged"),
            ("PATCH", "/ca/messages/5f0c", "/ca/messages/{id}"),
            ("PATCH", "/ca/messages/5f0c/status", "/ca/messages/{id}/status"),
            ("GET", "/ca/messages/5f0c/memories", "/ca/messages/{id}/memories"),
            ("POST", "/ca/sessions/messages", "/ca/sessions/messages"),
        ):
            self.assertEqual(table.find(method, path)[0].path, expected, (method, path))
        self.assertEqual(table.methods("/ca/team"), ["GET", "PATCH"])
        self.assertEqual(table.methods("/ca/channels"), ["DELETE", "GET", "POST"])

    def test_sends_take_a_larger_body(self) -> None:
        table = server_routes.table()
        send = table.find("POST", "/ca/messages")[0]
        self.assertEqual(table.body_limit(send), message_routes.SEND_BODY_LIMIT)
        self.assertEqual(table.body_limit(table.find("POST", "/ca/messages/read")[0]), DEFAULT_BODY_LIMIT)


class MessagingHttpTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.start()

    def ok(self, method: str, path: str, body=None):
        status, _response, payload = self.call(method, path, body)
        self.assertEqual(status, 200, payload)
        return payload

    def test_send_list_poll_and_edit(self) -> None:
        self.ok("PATCH", "/ca/team", {"id": "claude", "enrolled": True})
        sent = self.ok("POST", "/ca/messages", {"from": "human", "to": "claude", "subject": "channel:general", "body": "hi"})
        self.assertEqual((sent["to_agent"], sent["kind"], sent["status"]), ("claude", "message", "pending"))
        self.assertEqual([m["id"] for m in self.ok("GET", "/ca/messages?to=claude")], [sent["id"]])
        self.assertEqual(self.ok("GET", "/ca/channels/messages?channel=general&limit=5")[0]["id"], sent["id"])
        polled = self.ok("POST", "/ca/messages/poll", {"to": "claude"})
        self.assertEqual(polled[0]["status"], "acked")
        edited = self.ok("PATCH", f"/ca/messages/{sent['id']}", {"body": "hello"})
        self.assertEqual(edited[0]["body"], "hello")
        self.assertEqual(self.ok("PATCH", f"/ca/messages/{sent['id']}/status", {"status": "done"})["status"], "done")
        self.assertEqual(self.ok("DELETE", f"/ca/messages/{sent['id']}"), 1)
        self.assertEqual(self.ok("GET", f"/ca/messages/{sent['id']}/memories"), [])
        self.assertEqual(self.ok("GET", "/ca/messages?status=cancelled")[0]["id"], sent["id"])
        self.assertEqual(events.log().latest(), 0)  # Rust published nothing for these commands

    def test_tagged_send_outcomes_and_counts(self) -> None:
        self.ok("PATCH", "/ca/team", {"id": "claude", "enrolled": True})
        outcomes = self.ok("POST", "/ca/messages/tagged", {
            "from": "human", "to": ["claude"], "is_task": True, "is_wake": False, "body": "ship it",
        })
        self.assertEqual(outcomes[0]["policy_decision"], "accepted")
        subject = quote(outcomes[0]["subject"], safe="")
        self.assertEqual(len(self.ok("GET", f"/ca/messages/tagged?subject={subject}")), 1)
        self.assertEqual(self.ok("GET", "/ca/messages/counts"), {"tasks": 1, "wakes": 0, "goals": 1})

    def test_sessions_read_markers_and_channels(self) -> None:
        session = self.ok("POST", "/ca/sessions", {"name": "Release", "member_ids": ["claude"]})
        self.ok("POST", "/ca/sessions/members", {"session_id": session["id"], "agent_id": "grok"})
        self.assertEqual(self.ok("GET", "/ca/sessions")[0]["member_ids"], ["claude", "grok"])
        posted = self.ok("POST", "/ca/sessions/messages", {
            "from": "claude", "session_id": session["id"], "to": ["grok"], "body": "notes",
        })
        self.assertTrue(posted[0]["subject"].startswith(f"channel:session:{session['id']}:"))
        marker = self.ok("POST", "/ca/messages/read", {"agent": "grok", "scope": "dm-claude"})
        self.assertEqual(self.ok("GET", "/ca/messages/read?scope=dm-claude"), [marker])
        self.ok("POST", "/ca/channels", {"name": "Design Review", "topic": None})
        self.assertIsNone(self.ok("DELETE", "/ca/channels?id=" + quote("#Design Review")))
        self.assertNotIn("design-review", [c["id"] for c in self.ok("GET", "/ca/channels")])
        self.assertIn("human", [a["id"] for a in self.ok("GET", "/ca/team")])

    def test_refusals(self) -> None:
        sent = self.ok("POST", "/ca/messages", {"from": "grok", "to": "claude", "body": "x"})
        for method, path, body, expected, error in (
            ("POST", "/ca/messages", {"from": "human", "to": "claude"}, 400, "body must be a string"),
            ("POST", "/ca/messages", {"from": "human", "to": "claude", "kind": "wake", "body": "x"}, 400,
             "wake messages must use hub_send_tagged_message so enrollment and policy are recorded"),
            ("POST", "/ca/messages", {"from": "human", "to": "claude", "body": " "}, 400,
             "invalid argument: message body must not be empty"),
            ("PATCH", f"/ca/messages/{sent['id']}", {"body": "y"}, 403, "only Harbinger may edit or delete a chat message"),
            ("DELETE", "/ca/messages/missing", None, 404, "message not found: missing"),
            ("PATCH", "/ca/messages/missing/status", {"status": "done"}, 404, "not found: missing"),
            ("GET", "/ca/messages?status=bogus", None, 400, "invalid argument: unknown status: bogus"),
            ("GET", "/ca/messages/read", None, 400, "scope is required"),
            ("GET", "/ca/channels/messages?channel=general&limit=-1", None, 400, "limit must be a whole number"),
            ("GET", "/ca/channels/messages?channel=general&limit=" + "9" * 5000, None, 400,
             "limit must be a whole number"),
            ("GET", f"/ca/channels/messages?channel=general&limit={2**64}", None, 400, "limit must be a whole number"),
            ("POST", "/ca/messages/tagged", {"from": "human", "to": "claude", "is_task": True, "is_wake": False,
                                             "body": "x"}, 400, "to must be a list of strings"),
            ("PATCH", "/ca/team", {"id": "nobody", "enrolled": True}, 404, "not found: nobody"),
            ("POST", "/ca/sessions", {"name": "x", "member_ids": ["nobody"]}, 404, "not found: nobody"),
        ):
            status, _response, payload = self.call(method, path, body)
            self.assertEqual((status, payload), (expected, {"error": error}), (method, path))

    def test_a_send_over_64_kib_fits_under_the_raised_limit(self) -> None:
        big = "x" * (DEFAULT_BODY_LIMIT + 1)
        sent = self.ok("POST", "/ca/messages", {"from": "human", "to": "claude", "body": big})
        self.assertEqual(len(sent["body"]), len(big))
        status, _response, _payload = self.call("POST", "/ca/messages/read", {"agent": big, "scope": "x"})
        self.assertEqual(status, 413)


if __name__ == "__main__":
    unittest.main()
