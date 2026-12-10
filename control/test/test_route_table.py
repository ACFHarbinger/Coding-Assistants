"""The assembled route table: every row valid, no duplicates, /ca/ paths."""

from __future__ import annotations

import unittest

from src.agents import routes as contract
from src.agents.routes import ANY, OPEN, OVERSEER, Route
from src.server import routes
from src.server.handler import ControlHandler


class RouteTableTest(unittest.TestCase):
    def test_every_row_is_a_valid_route(self) -> None:
        for row in contract.all_routes():
            with self.subTest(row=row[:3]):
                self.assertIsInstance(row, Route)
                self.assertIn(row.method, {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "*"})
                self.assertIn(row.role, {OPEN, ANY, OVERSEER})
                self.assertTrue(row.call is None or callable(row.call) or isinstance(row.call, str))
                if isinstance(row.call, str):
                    self.assertTrue(callable(getattr(ControlHandler, row.call, None)),
                                    f"ControlHandler has no {row.call}")
                if row.status is None or row.ctype is None:
                    self.assertTrue(callable(row.call), "only a function can return its status or type")

    def test_no_duplicate_method_and_path(self) -> None:
        keys = [(row.method, row.path) for row in contract.all_routes()]
        self.assertEqual(len(keys), len(set(keys)))

    def test_paths_start_with_ca_except_health(self) -> None:
        for row in contract.all_routes():
            if row.path != "/health":
                self.assertTrue(row.path.startswith("/ca/"), row.path)

    def test_only_health_is_open(self) -> None:
        self.assertEqual([row.path for row in contract.all_routes() if row.role == OPEN], ["/health"])

    def test_table_compiles(self) -> None:
        table = routes.table()
        self.assertEqual(table.find("GET", "/ca/events")[0].path, "/ca/events")
        self.assertIsNone(table.find("POST", "/ca/events"))
        self.assertEqual(table.methods("/ca/events"), ["GET"])

    def test_parameters_and_wildcard_method(self) -> None:
        table = routes.RouteTable(
            [Route("GET", "/ca/x/{id}", ANY, None), Route("*", "/ca/y/{int}", ANY, None)],
            contract.all_params())
        row, args = table.find("GET", "/ca/x/agent-1")
        self.assertEqual(args, ("agent-1",))
        self.assertIsNone(table.find("GET", "/ca/x/a/b"))
        self.assertEqual(table.find("DELETE", "/ca/y/7")[1], ("7",))
        self.assertIsNone(table.find("DELETE", "/ca/y/x"))

    def test_bad_tables_are_refused(self) -> None:
        params = contract.all_params()
        with self.assertRaisesRegex(ValueError, "listed twice"):
            routes.RouteTable([Route("GET", "/ca/a", ANY, None)] * 2, params)
        with self.assertRaisesRegex(ValueError, "unknown parameter kind"):
            routes.RouteTable([Route("GET", "/ca/{nope}", ANY, None)], params)
        with self.assertRaisesRegex(ValueError, "unknown role"):
            routes.RouteTable([Route("GET", "/ca/a", "root", None)], params)
        with self.assertRaisesRegex(ValueError, "not a Route"):
            routes.RouteTable([("GET", "/ca/a", ANY, None)], params)

    def test_format_table_lists_every_row(self) -> None:
        text = routes.format_table()
        self.assertTrue(text.splitlines()[0].startswith("METHOD"))
        for row in contract.all_routes():
            self.assertRegex(text, rf"{row.method}\s+{row.path}\s+{row.role}")


if __name__ == "__main__":
    unittest.main()
