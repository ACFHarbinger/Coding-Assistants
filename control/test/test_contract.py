"""The route contract and the data root."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest import mock

from src.agents import paths, routes


class RouteContractTest(unittest.TestCase):
    def test_every_row_is_a_route_with_a_known_role(self) -> None:
        for row in routes.all_routes():
            self.assertIsInstance(row, routes.Route)
            self.assertIn(row.role, {routes.OPEN, routes.ANY, routes.OVERSEER}, row)

    def test_params_merge(self) -> None:
        self.assertEqual(routes.all_params()["id"], routes.PARAMS["id"])


class DataRootTest(unittest.TestCase):
    def test_ca_home_wins(self) -> None:
        with mock.patch.dict(os.environ, {"CA_HOME": "/x/ca-home", "ROGUE_PLAY_DATA": "/y"}):
            self.assertEqual(paths.data_root(), Path("/x/ca-home"))

    def test_blank_ca_home_falls_back_to_rogue_play_data(self) -> None:
        with mock.patch.dict(os.environ, {"CA_HOME": "   ", "ROGUE_PLAY_DATA": "/y"}):
            self.assertEqual(paths.data_root(), Path("/y/ca"))

    def test_default_root(self) -> None:
        env = {k: v for k, v in os.environ.items() if k not in {"CA_HOME", "ROGUE_PLAY_DATA"}}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(paths.data_root(), Path.home() / "RoguePlay-Data" / "ca")


if __name__ == "__main__":
    unittest.main()
