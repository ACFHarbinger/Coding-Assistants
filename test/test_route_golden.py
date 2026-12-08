"""Golden record of who may call what: ``claims()``, the overseer rule and the server's gate.

``fixtures/route_golden.json`` was recorded from the hand-written ``if`` chains before
step 1.9 of the architecture rework replaced them with a route table. It lists known routes,
near misses and unknown paths, and for each path:

* ``claims``: the methods the dashboard API claims,
* ``overseer``: the methods the overseer rule matches (role check plus audit),
* ``gate``: what ``ArtLabHandler._dispatch`` does before it reaches any route, one word per
  method of ``GATE_METHODS``: ``-`` no role check, ``r`` role check, ``ra`` role check and
  audit, ``static`` / ``heartbeat`` answered before authentication.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.dashboard.api import claims
from src.server import ArtLabHandler

overseer_route = ArtLabHandler._overseer_route

METHODS = ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "TRACE")
GATE_METHODS = ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE")  # the ones that reach _dispatch
FIXTURE = Path(__file__).with_name("fixtures") / "route_golden.json"


def _gate(method: str, path: str) -> str:
    """Run the real ``_dispatch`` up to the first route, with the account checks recorded."""
    seen: list[str] = []
    handler = ArtLabHandler.__new__(ArtLabHandler)
    handler.path = path
    handler.headers = {}
    handler.server = SimpleNamespace(server_address=("127.0.0.1", 1))
    handler._send = lambda status, *_: seen.append("static" if status == 200 else str(status))
    handler._pipeline_heartbeat = lambda _job: seen.append("heartbeat")
    handler._admin = lambda *_: True  # the first route: _dispatch returns here
    with (
        patch("src.server.handler.authenticate", return_value={"name": "probe", "role": "x"}),
        patch("src.server.handler.require_role", lambda *_: seen.append("r")),
        patch("src.server.handler.audit", lambda *_: seen.append("a")),
    ):
        handler._dispatch(method)
    return "".join(seen) or "-"


def record(path: str) -> list[str]:
    """``[claims, overseer, gate]`` for one path, as the fixture stores it."""
    return [
        " ".join(m for m in METHODS if claims(m, path)),
        " ".join(m for m in METHODS if overseer_route(m, path)),
        " ".join(_gate(m, path) for m in GATE_METHODS) if path.startswith("/") else "",
    ]


def _golden() -> dict[str, list[str]]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _differences(column: int) -> list[str]:
    out = []
    for path, expected in _golden().items():
        got = record(path)[column]
        if got != expected[column]:
            out.append(f"{path!r}: expected {expected[column]!r}, got {got!r}")
    return out


def test_claims_match_the_golden_record() -> None:
    assert _differences(0) == []


def test_overseer_rule_matches_the_golden_record() -> None:
    assert _differences(1) == []


def test_server_gate_matches_the_golden_record() -> None:
    assert _differences(2) == []


def test_golden_record_covers_unknown_paths() -> None:
    golden = _golden()
    assert golden["/no/such/route"][:2] == ["", ""]
    # Writes nobody has defined yet are still overseer-only under these prefixes.
    for prefix in ("/filters", "/settings", "/sources", "/training", "/comfy", "/tasks", "/research"):
        assert golden[f"{prefix}/unknown"][:2] == ["", "POST PUT PATCH DELETE"], prefix
    for prefix in ("/accounts", "/playtests", "/blind4", "/research/bench", "/research/viz"):
        assert golden[f"{prefix}/unknown"][1] == " ".join(METHODS), prefix
