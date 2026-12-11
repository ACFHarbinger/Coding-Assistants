"""The server reads a JSON body on DELETE as it does on POST, PUT and PATCH (B2-FIX-CONTROL fix
round 2): ``DELETE /ca/harness/sessions/embedded`` takes ``{id}`` in its body. A DELETE with no
body still reaches its route with ``{}``."""

from __future__ import annotations

from src.agents.routes import ANY, Route

from support import ServerCase

ROWS = (Route("DELETE", "/ca/test/gone", ANY, lambda r: {"body": r.body}),)


class DeleteBodyTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.start(rows=ROWS)

    def test_a_json_body_reaches_the_route(self) -> None:
        status, _, out = self.call("DELETE", "/ca/test/gone", {"id": "x"})
        self.assertEqual((status, out), (200, {"body": {"id": "x"}}))

    def test_no_body_reads_as_an_empty_object(self) -> None:
        status, _, out = self.call("DELETE", "/ca/test/gone")
        self.assertEqual((status, out), (200, {"body": {}}))

    def test_bad_and_oversized_bodies_are_refused_as_on_post(self) -> None:
        for raw in (b"not json", b"[1, 2]", b"\xff"):
            with self.subTest(raw=raw):
                self.assertEqual(self.call("DELETE", "/ca/test/gone", raw)[0], 400)
        status, _, out = self.call("DELETE", "/ca/test/gone", b"{}", headers={"Content-Length": "70000"})
        self.assertEqual((status, out), (413, {"error": "body is too large"}))


if __name__ == "__main__":
    import unittest

    unittest.main()
