"""GET /bus/claims: route table, report shape from a temp bus, and overseer-only over a real loopback server."""

from __future__ import annotations

import http.client
import json
from pathlib import Path

from rp_host import needs_host, package

pytest = package("pytest")
from src.dashboard import bus as agent_bus
from src.server import routes, serve
from src.server.accounts import bootstrap_overseer, save_account
from src.shared.errors import JobError

BUS = """# AGENT_BUS

### 2026-12-02 08:00 · rogueplay · CLAIM GPU slot 0
`_agent_x` run.
— Rogue Play Cross

### 2026-12-02 08:05 · claude · CLAIM: Lane 6 bus tooling
— Claude Cross

## main · Rogue Play Cross — 2026-12-02 08:30 — RELEASE: GPU slot 1, unrelated
— Rogue Play Cross
"""


@pytest.fixture()
def bus_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "AGENT_BUS.md"
    path.write_text(BUS, encoding="utf-8")
    monkeypatch.setenv("ROGUE_PLAY_BUS", str(path))
    return path


def test_route_is_claimed_only_for_get() -> None:
    assert routes.claims("GET", "/bus/claims") is True
    for method, path in (("POST", "/bus/claims"), ("PUT", "/bus/claims"), ("DELETE", "/bus/claims"),
                         ("GET", "/bus/other"), ("GET", "/bus/claims/x"), ("GET", "/bus")):
        assert routes.claims(method, path) is False, (method, path)


def test_report_shape_and_content(bus_file: Path) -> None:
    from datetime import datetime

    before = bus_file.read_bytes()
    report = agent_bus.claims_report(datetime(2026, 12, 2, 12, 0))
    assert set(report) >= {"open_claims", "gpu_slots", "stale", "bus_path_name"}
    assert report["bus_path_name"] == "AGENT_BUS.md"
    assert str(bus_file.parent) not in json.dumps(report)  # file name only, never the absolute path
    assert [c["agent"] for c in report["open_claims"]] == ["rogueplay", "claude"]
    assert len(report["stale"]) == 2  # both older than 2 h at noon
    slots = {s["slot"]: s for s in report["gpu_slots"]}
    assert slots[0]["state"] == "held" and slots[0]["holder"] == "rogueplay"
    assert slots[1]["state"] == "free"
    assert bus_file.read_bytes() == before  # read-only


def test_handle_returns_json_and_rejects_other_routes(bus_file: Path) -> None:
    status, payload, ctype = routes.handle("GET", "/bus/claims", {}, None, b"", None)
    assert (status, ctype) == (200, "application/json; charset=utf-8")
    assert len(payload["open_claims"]) == 2
    assert routes.handle("POST", "/bus/claims", {}, {}, b"", None) is None


def test_missing_bus_is_404(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ROGUE_PLAY_BUS", str(tmp_path / "nope.md"))
    with pytest.raises(JobError) as err:
        agent_bus.claims_report()
    assert err.value.status == 404


@needs_host()  # reads the host's real agent bus
def test_real_main_checkout_bus_parses_when_present(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ROGUE_PLAY_BUS", raising=False)
    try:
        report = agent_bus.claims_report()
    except JobError as exc:
        pytest.skip(f"no real bus: {exc}")
    assert report["posts"] > 0 and isinstance(report["gpu_slots"], list)


def _get(server, token: str | None) -> tuple[int, dict]:
    host, port = server.server_address[:2]
    headers = {"Authorization": "Bearer " + token} if token else {}
    conn = http.client.HTTPConnection(host, port, timeout=30)
    try:
        conn.request("GET", "/bus/claims", headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        return resp.status, json.loads(raw)
    finally:
        conn.close()


def test_overseer_only_over_loopback(tmp_path: Path, bus_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ROGUE_PLAY_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("ROGUE_PLAY_HOT", str(tmp_path / "hot"))
    overseer = bootstrap_overseer("boss")
    partner = save_account("pal", "partner")["token"]
    server = serve("127.0.0.1", 0)
    try:
        status, body = _get(server, overseer)
        assert status == 200 and len(body["open_claims"]) == 2
        assert _get(server, partner)[0] == 403
        assert _get(server, None)[0] == 401
    finally:
        server.shutdown()
        server.server_close()
