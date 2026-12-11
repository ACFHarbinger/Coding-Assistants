"""Every DELETE route takes its arguments in the query or in a JSON body (P14-SERVER-FINISH 6).
The dashboard's DELETE carries no body, so ``?id=`` must work; a client that sends ``{id}``
must work too. The server gives each side the other's string values it lacks. Routes whose id
is a path segment take it from the path.

Runs against the real route table with a temp CA_HOME, on 127.0.0.1 port 0.
"""

from __future__ import annotations

from urllib.parse import urlencode

from src.agents import routes
from src.agents.routes import ANY, Route
from src.server.handler import _delete_request
from support import ServerCase

# Each query-argument DELETE row, with arguments naming nothing that exists.
QUERY_DELETES = {
    "/ca/agents/avatar": {"agent_id": "nobody"},
    "/ca/harness/claude-channel/workspaces": {"workspace": "/nowhere"},
    "/ca/channels": {"id": "no-channel"},
    "/ca/harness/sessions/embedded": {"id": "no-session"},
    "/ca/roles": {"id": "no-role"},
    "/ca/settings/profiles": {"name": "no-profile"},
    "/ca/settings/workspace-default-profile": {"workspace": "/w", "harness": "codex"},
    "/ca/settings/harness-models/workspace-model": {"workspace": "/w", "harness": "codex"},
    "/ca/settings/harness-models/workspace-effort": {"workspace": "/w", "harness": "codex"},
    "/ca/terminal-layouts/layout": {"name": "no-layout"},
}
# The DELETE rows whose id is a path segment: (row path, a request path naming nothing).
PATH_DELETES = {
    "/ca/memory/links/{id}": "/ca/memory/links/nope",
    "/ca/memory/{id}": "/ca/memory/nope",
    "/ca/messages/{id}": "/ca/messages/nope",
    "/ca/workspaces/{id}": "/ca/workspaces/nope",
}


class EveryDeleteRouteTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.start()

    def test_the_lists_cover_every_delete_row(self) -> None:
        rows = {r.path for r in routes.all_routes() if r.method == "DELETE"}
        self.assertEqual(rows, set(QUERY_DELETES) | set(PATH_DELETES))

    def test_query_and_body_reach_the_route_alike(self) -> None:
        for path, args in QUERY_DELETES.items():
            with self.subTest(path):
                none = self.call("DELETE", path)[::2]
                by_query = self.call("DELETE", f"{path}?{urlencode(args)}")[::2]
                by_body = self.call("DELETE", path, args)[::2]
                self.assertEqual(by_query, by_body)
                self.assertNotEqual(by_query, none)  # the argument was read
                self.assertEqual(none[0], 400 if path != "/ca/agents/avatar" else 404)

    def test_path_ids_need_no_body(self) -> None:
        for row, path in PATH_DELETES.items():
            with self.subTest(row):
                status, out = self.call("DELETE", path)[::2]
                # The route ran and looked the id up (the table's own miss is a bare "not found").
                self.assertEqual(status, 404)
                self.assertTrue(out["error"].endswith(": nope"), out)

    def test_a_query_only_delete_removes_what_it_names(self) -> None:
        for how in ("query", "body"):
            with self.subTest(how):
                status, _, channel = self.call("POST", "/ca/channels", {"name": f"gone-{how}"})
                self.assertEqual(status, 200)
                if how == "query":
                    result = self.call("DELETE", f"/ca/channels?id={channel['id']}")
                else:
                    result = self.call("DELETE", "/ca/channels", {"id": channel["id"]})
                self.assertEqual(result[::2], (200, None))
                names = [c["name"] for c in self.call("GET", "/ca/channels")[2]]
                self.assertNotIn(f"gone-{how}", names)

    def test_the_query_wins_when_both_name_an_id(self) -> None:
        # As test_harness_embedded's test_a_query_id_wins_over_a_body_id pins for its route.
        self.assertEqual(self.call("DELETE", "/ca/channels?id=a", {"id": "b"})[::2],
                         (404, {"error": "not found: a"}))


class MergeTest(ServerCase):
    """The merge itself, on a test row that echoes what it was given."""

    ROWS = (Route("DELETE", "/ca/test/gone", ANY, lambda r: {"query": r.query, "body": r.body}),)

    def setUp(self) -> None:
        super().setUp()
        self.start(rows=self.ROWS)

    def test_each_side_gets_the_others_strings(self) -> None:
        status, _, out = self.call("DELETE", "/ca/test/gone?id=x&tag=t", {"name": "n", "count": 3})
        self.assertEqual(status, 200)
        self.assertEqual(out["query"], {"id": ["x"], "tag": ["t"], "name": ["n"]})
        self.assertEqual(out["body"], {"name": "n", "count": 3, "id": "x", "tag": "t"})

    def test_no_query_and_no_body_is_still_empty(self) -> None:
        self.assertEqual(self.call("DELETE", "/ca/test/gone")[::2], (200, {"query": {}, "body": {}}))

    def test_a_key_on_both_sides_keeps_each_value(self) -> None:
        self.assertEqual(_delete_request({"id": ["q"], "n": ["3"]}, {"id": "b", "n": 3}),
                         ({"id": ["q"], "n": ["3"]}, {"id": "b", "n": 3}))


if __name__ == "__main__":
    import unittest

    unittest.main()
