"""Rogue Play's route table says what the server does: its role column, its rows and the ``routes`` verb.

Rogue Play's ``test_route_table.py``, kept under this name because CA has a test of its own with the
old one (the assembled ``/ca/`` table, ``test_route_table.py``).
"""

from __future__ import annotations

import collections
import contextlib
import http.client
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from src.main import main
from src.server import routes, serve

_SAMPLES = {
    "id32": "0" * 32, "item": "b" * 12, "workbench": "a" * 16, "sha": "c" * 12, "slug": "demo",
    "journal": "demo", "portrait": "demo", "study": "demo", "run": "demo_run",
    "style_run": "demo_run", "index_run": "demo_run", "worktree": "art-lab", "int": "1",
    "segment": "abc", "image_id": "abc", "rest": "index.html", "viz": "radar",
    "set_action": "move", "video": "mp4", "cast_get_other": "nothing",
    "cast_post_other": "nothing",
}


def _sample(row: routes.Route) -> str:
    return re.sub(r"\{(\w+)\}", lambda found: _SAMPLES[found[1]], row.path)


class RoleColumnTests(unittest.TestCase):
    def test_each_row_states_what_the_gate_enforces(self):
        for row in routes.ROUTES:
            if row.method == "*":
                continue  # the catch-all set rows span paths with different access
            with self.subTest(route=f"{row.method} {row.path}"):
                gate = (routes.overseer_route(row.method, _sample(row)),
                        routes.overseer_read(row.method, _sample(row)))
                self.assertEqual(gate, (row.role == routes.OVERSEER,
                                        row.role == routes.OVERSEER_READ))

    def test_an_overseer_row_is_gated_without_a_prefix_default(self):
        row = routes.Route("GET", "/somewhere/new", routes.OVERSEER, None)
        self.assertFalse(routes.overseer_route("GET", "/somewhere/new"))
        compiled = (*routes._COMPILED, (row, routes._compile(row.path)))
        with patch.object(routes, "_COMPILED", compiled):
            self.assertTrue(routes.overseer_route("GET", "/somewhere/new"))
            self.assertFalse(routes.overseer_route("POST", "/somewhere/new"))


class RowTests(unittest.TestCase):
    def test_each_row_finds_itself(self):
        for row in routes.ROUTES:
            if row.method == "*":
                continue
            with self.subTest(route=f"{row.method} {row.path}"):
                found = [r for r, _ in routes._matching(row.method, _sample(row))]
                self.assertIn(row, found)
                # Nothing but a catch-all or the server's twin of a claimed row overlaps.
                others = {r.path for r in found if r.method != "*"} - {row.path}
                self.assertEqual(others, set())

    def test_no_route_is_listed_twice(self):
        listed = collections.Counter(
            (row.method, row.path) for row in routes.ROUTES if not isinstance(row.call, str))
        listed_by_server = collections.Counter(
            (row.method, row.path) for row in routes.ROUTES if isinstance(row.call, str))
        self.assertEqual([k for k, n in (listed | listed_by_server).items() if n > 1], [])

    def test_the_golden_record_has_a_path_for_every_row(self):
        golden = json.loads(
            (Path(__file__).with_name("fixtures") / "route_golden.json").read_text("utf-8"))
        for row, pattern in routes._COMPILED:
            with self.subTest(route=f"{row.method} {row.path}"):
                self.assertTrue(any(pattern.fullmatch(path) for path in golden))

    def test_the_routes_verb_prints_every_row_and_the_defaults(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["routes"]), 0)
        lines = out.getvalue().splitlines()
        for row, line in zip(routes.ROUTES, lines[1:]):
            self.assertEqual(line.split()[:2], [row.method, row.path])
            self.assertIn(row.role, line)
        self.assertIn("overseer, writes:", out.getvalue())
        self.assertIn("/research/*", out.getvalue())


class ServerRowTests(unittest.TestCase):
    """A row that says the server answers it must not fall through to the plain 404."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {
            "ROGUE_PLAY_DATA": f"{tmp.name}/data", "CA_HOME": f"{tmp.name}/data/ca", "ROGUE_PLAY_HOT": f"{tmp.name}/hot",
            "ROGUE_PLAY_PLAYTESTS_DIR": f"{tmp.name}/playtests"})
        env.start()
        self.addCleanup(env.stop)
        bridge = MagicMock()
        bridge.call.return_value = {"hits": [], "total": 0}
        self.server = serve(port=0, catalog_bridge=bridge)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def _send(self, method: str, path: str) -> tuple[int, bytes]:
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        self.addCleanup(conn.close)
        conn.request(method, path, body=None if method == "GET" else b"{}")
        response = conn.getresponse()
        return response.status, response.read()

    def test_the_server_answers_each_of_its_rows(self):
        self.assertEqual(self._send("GET", "/no/such/route"), (404, b'{"error": "not found"}'))
        for row in routes.ROUTES:
            # HEAD shares its code with GET and has no body to tell the two 404s apart.
            if not isinstance(row.call, str) or row.method == "HEAD":
                continue
            with self.subTest(route=f"{row.method} {row.path}"):
                status, body = self._send(row.method, _sample(row))
                self.assertNotEqual((status, body), (404, b'{"error": "not found"}'))
                self.assertNotEqual(status, 500)


if __name__ == "__main__":
    unittest.main()
