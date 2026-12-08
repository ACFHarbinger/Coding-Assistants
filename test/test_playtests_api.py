"""Playtests route table and dispatch (api.claims / api.handle), no HTTP."""

from __future__ import annotations

from pathlib import Path

import pytest
from src.dashboard import api
from src.dashboard.playtests import routes as playtests
from src.shared.errors import JobError

S = "a" * 32
M = "b" * 12


@pytest.fixture(autouse=True)
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ROGUE_PLAY_PLAYTESTS_DIR", str(tmp_path / "pt"))
    monkeypatch.setenv("ROGUE_PLAY_TELEMETRY_DIR", str(tmp_path / "tele"))


CLAIMED = [
    ("GET", "/playtests/sessions"), ("POST", "/playtests/sessions"),
    ("GET", f"/playtests/sessions/{S}"), ("PATCH", f"/playtests/sessions/{S}"), ("DELETE", f"/playtests/sessions/{S}"),
    ("PATCH", f"/playtests/sessions/{S}/media/{M}"), ("DELETE", f"/playtests/sessions/{S}/media/{M}"),
    ("POST", f"/playtests/sessions/{S}/telemetry"), ("GET", f"/playtests/sessions/{S}/telemetry/{M}/summary"),
    ("DELETE", f"/playtests/sessions/{S}/telemetry/{M}"), ("GET", "/playtests/telemetry/candidates"),
    ("GET", "/playtests/compare"), ("POST", "/playtests/reindex"),
]
NOT_CLAIMED = [
    ("PUT", "/playtests/sessions"), ("DELETE", "/playtests/sessions"), ("POST", "/playtests/compare"),
    ("GET", "/playtests/reindex"), ("GET", f"/playtests/sessions/{S}/media/{M}"),  # ranged file: server-owned
    ("POST", f"/playtests/sessions/{S}/media"), ("GET", "/playtests/nope"), ("GET", "/playtests/sessions/xyz"),
    ("GET", f"/playtests/sessions/{S.upper()}"), ("GET", f"/playtests/sessions/{S}x"),
    ("GET", f"/playtests/sessions/{S}/media/{M}x"),
]


@pytest.mark.parametrize(("method", "path"), CLAIMED)
def test_claimed(method: str, path: str) -> None:
    assert api.claims(method, path) is True


@pytest.mark.parametrize(("method", "path"), NOT_CLAIMED)
def test_not_claimed(method: str, path: str) -> None:
    assert api.claims(method, path) is False


def test_is_playtests_prefix() -> None:
    assert playtests.is_playtests("/playtests") and playtests.is_playtests("/playtests/x")
    assert not playtests.is_playtests("/playtestsx") and not playtests.is_playtests("/tasks")


def test_upload_and_media_matchers() -> None:
    assert playtests.match_upload("POST", f"/playtests/sessions/{S}/media") == ("media", S)
    assert playtests.match_upload("POST", f"/playtests/sessions/{S}/telemetry") == ("telemetry", S)
    assert playtests.match_upload("GET", f"/playtests/sessions/{S}/media") is None
    assert playtests.match_upload("POST", f"/playtests/sessions/{S}/media/{M}") is None
    assert playtests.media_match("GET", f"/playtests/sessions/{S}/media/{M}") == (S, M)
    assert playtests.media_match("HEAD", f"/playtests/sessions/{S}/media/{M}") == (S, M)
    assert playtests.media_match("POST", f"/playtests/sessions/{S}/media/{M}") is None
    assert playtests.upload_limit("media") == 200 * 1024 * 1024
    assert playtests.upload_limit("telemetry") == 20 * 1024 * 1024


def test_handle_round_trip_through_api() -> None:
    status, created, ctype = api.handle("POST", "/playtests/sessions", {}, {"tester": "t1", "scores": {"fun": 6}}, b"", None)
    assert status == 201 and ctype.startswith("application/json")
    sid = created["id"]
    assert api.handle("GET", "/playtests/sessions", {"tester": ["t1"]}, None, b"", None)[1]["total"] == 1
    assert api.handle("PATCH", f"/playtests/sessions/{sid}", {}, {"notes": "n"}, b"", None)[1]["notes"] == "n"
    assert api.handle("GET", "/playtests/compare", {"group": ["prototype"], "metric": ["fun"]}, None, b"", None)[1]["group"] == "prototype"
    assert api.handle("GET", "/playtests/compare", {}, None, b"", None)[1]["group"] == "build"  # defaults
    assert api.handle("GET", "/playtests/telemetry/candidates", {}, None, b"", None)[1]["runs"] == []
    assert api.handle("POST", "/playtests/reindex", {}, None, b"", None)[1] == {"sessions": 1}
    assert api.handle("DELETE", f"/playtests/sessions/{sid}", {}, None, b"", None)[1] == {"deleted": True}


def test_handle_errors() -> None:
    sid = api.handle("POST", "/playtests/sessions", {}, {}, b"", None)[1]["id"]
    with pytest.raises(JobError) as exc:
        api.handle("POST", f"/playtests/sessions/{sid}/telemetry", {}, {}, b"", None)
    assert exc.value.status == 400
    with pytest.raises(JobError) as exc:
        api.handle("GET", f"/playtests/sessions/{S}", {}, None, b"", None)
    assert exc.value.status == 404
    with pytest.raises(JobError) as exc:
        api.handle("GET", "/playtests/compare", {"metric": ["zzz"]}, None, b"", None)
    assert exc.value.status == 400
    assert api.handle("GET", "/playtests/unknown", {}, None, b"", None) is None


def test_other_routes_unaffected() -> None:
    assert not playtests.claims("GET", "/tasks")
