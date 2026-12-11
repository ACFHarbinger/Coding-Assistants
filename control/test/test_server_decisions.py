"""Server rules Cross decided on 2026-12-11: /health on a network bind, per-row body limits."""

from __future__ import annotations

import json
import unittest

from src.agents import routes as contract
from src.agents.routes import ANY, Route
from src.server import accounts
from src.server.routes import RouteTable
from support import ServerCase


def _echo(request):
    return {"size": len(json.dumps(request.body))}


ROWS = (
    Route("POST", "/ca/test/small", ANY, _echo),
    Route("POST", "/ca/test/big", ANY, _echo),
)


class NetworkHealthTest(ServerCase):
    """A network bind is simulated by marking the session; binding off loopback is not allowed here."""

    def test_loopback_health_stays_open(self) -> None:
        accounts.bootstrap_overseer("cross")
        self.start()
        self.assertEqual(self.call("GET", "/health")[0], 200)

    def test_network_health_needs_a_token_once_accounts_exist(self) -> None:
        token = accounts.bootstrap_overseer("cross")
        self.start().session_kind = "network"
        self.assertEqual(self.call("GET", "/health")[0], 401)
        self.assertEqual(self.call("GET", "/health", token="wrong")[0], 401)
        status, _, body = self.call("GET", "/health", token=token)
        self.assertEqual((status, body["service"]), (200, "ca-control"))


class BodyLimitTest(ServerCase):
    def test_a_row_can_raise_its_limit(self) -> None:
        server = self.start(rows=ROWS)
        server.table = RouteTable(ROWS, contract.all_params(), {("POST", "/ca/test/big"): 200_000})
        payload = {"data": "x" * 100_000}
        self.assertEqual(self.call("POST", "/ca/test/small", body=payload)[0], 413)
        status, _, body = self.call("POST", "/ca/test/big", body=payload)
        self.assertEqual(status, 200)
        self.assertGreater(body["size"], 100_000)
        self.assertEqual(self.call("POST", "/ca/test/big", body={"data": "x" * 300_000})[0], 413)

    def test_a_limit_for_a_missing_row_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            RouteTable(ROWS, contract.all_params(), {("POST", "/ca/nowhere"): 10})

    def test_default_limit(self) -> None:
        table = RouteTable(ROWS, contract.all_params())
        self.assertEqual(table.body_limit(ROWS[0]), contract.DEFAULT_BODY_LIMIT)


if __name__ == "__main__":
    unittest.main()
