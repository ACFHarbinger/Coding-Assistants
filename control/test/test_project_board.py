"""GET /board/project and POST /board/project/move: GitHub Project mirror plus bus cards.

Every test runs against the in-memory ``FakeGh`` from ``test_board``: no network, no real gh.
"""

from __future__ import annotations

import http.client
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from rp_host import package

pytest = package("pytest")
from src.board.client import BoardClient, BoardConfig, GhResult
from src.dashboard import project_board
from src.dashboard.project_board import CACHE_FILE, MOVE_REFUSED, ProjectBoard
from src.server import routes, serve
from src.server.accounts import bootstrap_overseer, save_account
from src.shared.errors import JobError

from test_board import FakeGh

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "ci" / "agent"))
import bus_log

GITHUB_ORDER = ["Backlog", "Ready", "Claimed", "In progress", "Blocked",
                "Needs ACFHarbinger", "Review", "Done", "Rejected"]


class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


class Failing:
    """Wraps a FakeGh; fails every call while ``down`` is set."""

    def __init__(self, gh: FakeGh) -> None:
        self.gh = gh
        self.down = False
        self.calls = 0

    def __call__(self, args: list[str], input_text: str | None = None) -> GhResult:
        self.calls += 1
        if self.down:
            return GhResult(1, "", "could not resolve host: api.github.com\nsecond line")
        return self.gh(args, input_text)


@pytest.fixture(autouse=True)
def _no_shared_board():
    project_board.use(None)
    yield
    project_board.use(None)


@pytest.fixture()
def bus(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An events.jsonl with one task per bus status and one stale claim."""
    log = tmp_path / "events.jsonl"
    now = datetime.now(UTC)
    old = now - timedelta(hours=5)

    def add(**kw: Any) -> None:
        bus_log.append_event(log, bus_log.make_event(body="x", **kw))

    add(sender="rogueplay", ev_type="task", to=["gemini-1"], task="T-1", title="Open one",
        status="open", now=now)
    add(sender="claude", ev_type="claim", task="T-2", title="Working", now=now,
        refs={"files": ["a.py"]})
    add(sender="kimi", ev_type="task", task="T-3", title="Stuck", status="blocked", now=now)
    add(sender="codex", ev_type="task", task="T-4", title="Look", status="review", now=now)
    add(sender="mistral", ev_type="task", task="T-5", title="Shipped", status="done", now=now)
    add(sender="cursor", ev_type="claim", task="T-6", title="Old claim", now=old,
        refs={"files": ["b.py"]})
    monkeypatch.setenv("ROGUE_PLAY_BUS_LOG", str(log))
    monkeypatch.delenv("ROGUE_PLAY_BUS", raising=False)
    return log


def _gh() -> FakeGh:
    gh = FakeGh()
    gh.add_item(101, title="First", status="Ready", agent="claude")["labels"] = ["ui", "needs review"]
    gh.item_times["PVTI_101"] = "2026-12-10T02:03:04Z"
    gh.add_item(102, title="Second", status="review", agent="")
    gh.add_item(103, title="Parked one", status="Parked", agent="Gemini-2")
    gh.add_item(104, title="No status", status="", agent="grok")
    return gh


def _board(tmp_path: Path, runner, clock: Clock | None = None) -> ProjectBoard:
    cfg = BoardConfig(data_dir=tmp_path / "data", max_retries=0)
    client = BoardClient(cfg, runner=runner, sleep_fn=lambda _s: None)
    return ProjectBoard(client, clock=clock or Clock(),
                        now_fn=lambda: datetime(2026, 12, 11, 3, 40, tzinfo=UTC))


def _columns(body: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    return {col["name"]: col["cards"] for col in body["columns"]}


def _card(body: dict[str, Any], card_id: str) -> dict[str, Any]:
    return next(c for col in body["columns"] for c in col["cards"] if c["id"] == card_id)


def test_columns_follow_github_order_with_unknown_and_empty_statuses(tmp_path, bus) -> None:
    # A schema cache on disk is written sorted; the board must still use GitHub's order.
    _board(tmp_path, _gh()).report()
    body = _board(tmp_path, _gh()).report()
    names = [col["name"] for col in body["columns"]]
    assert names == [*GITHUB_ORDER, "Parked"]
    cols = _columns(body)
    assert [c["id"] for c in cols["Parked"]] == ["PVTI_103"]
    assert "PVTI_104" in [c["id"] for c in cols["Backlog"]]  # empty status: first column
    second = _card(body, "PVTI_102")
    assert second["status"] == "Review" and second in cols["Review"]
    assert body["source"] == "live" and body["notice"] is None
    assert body["fetched_at"] == "2026-12-11T03:40:00Z"
    assert body["project"] == {"owner": "ACFHarbinger", "number": 34}


def test_github_cards_shape_and_agent_normalization(tmp_path, bus) -> None:
    body = _board(tmp_path, _gh()).report()
    first = _card(body, "PVTI_101")
    assert first == {
        "id": "PVTI_101", "kind": "github", "title": "First", "status": "Ready",
        "issue_number": 101,
        "url": "https://github.com/ACFHarbinger/Project-Rogue-Play/issues/101",
        "labels": ["ui", "needs review"], "agent": "Claude", "lane": "L1 Tooling and judge", "priority": None,
        "size": None, "updated_at": "2026-12-10T02:03:04Z", "stale": False, "movable": True,
    }
    assert _card(body, "PVTI_102")["labels"] == []
    assert _card(body, "PVTI_102")["updated_at"] is None
    assert _card(body, "PVTI_102")["agent"] is None
    assert _card(body, "PVTI_103")["agent"] == "Gemini 2"
    assert _card(body, "PVTI_104")["agent"] == "Grok Bot"


def test_bus_cards_status_map_stale_and_agent(tmp_path, bus) -> None:
    body = _board(tmp_path, _gh()).report()
    where = {c["id"]: name for name, cards in _columns(body).items() for c in cards}
    assert where["bus:T-1"] == "Ready"
    assert where["bus:T-2"] == "In progress"
    assert where["bus:T-3"] == "Blocked"
    assert where["bus:T-4"] == "Review"
    assert where["bus:T-5"] == "Done"
    one = _card(body, "bus:T-1")
    assert one["kind"] == "bus" and one["movable"] is False and one["agent"] == "Gemini 1"
    assert one["issue_number"] is None and one["url"] is None and one["updated_at"]
    assert _card(body, "bus:T-2")["agent"] == "Claude"
    assert _card(body, "bus:T-2")["stale"] is False
    assert _card(body, "bus:T-6")["stale"] is True
    assert _card(body, "bus:T-6")["agent"] == "cursor"


def test_bus_status_without_a_project_column_goes_first(tmp_path, bus) -> None:
    gh = _gh()
    status = gh.fields_payload["fields"][0]
    status["options"] = [o for o in status["options"] if o["name"] not in ("Blocked", "Done")]
    cols = _columns(_board(tmp_path, gh).report())
    assert "Blocked" not in cols and "Done" not in cols
    first = [c["id"] for c in cols["Backlog"]]
    assert "bus:T-3" in first and "bus:T-5" in first


def test_cache_window_reads_github_once(tmp_path, bus) -> None:
    runner, clock = Failing(_gh()), Clock()
    board = _board(tmp_path, runner, clock)
    board.report()
    calls = runner.calls
    assert calls > 0
    clock.t += 29
    assert board.report()["source"] == "live"
    assert runner.calls == calls
    clock.t += 1
    board.report()
    assert runner.calls > calls


def test_gh_failure_serves_last_good_board(tmp_path, bus) -> None:
    runner, clock = Failing(_gh()), Clock()
    board = _board(tmp_path, runner, clock)
    board.report()
    runner.down = True
    clock.t += 30
    body = board.report()
    assert body["source"] == "cache"
    assert body["notice"] == "GitHub unreachable: could not resolve host: api.github.com"
    assert body["fetched_at"] == "2026-12-11T03:40:00Z"
    assert _card(body, "PVTI_101")["title"] == "First"
    assert _card(body, "bus:T-1")["kind"] == "bus"
    calls = runner.calls
    clock.t += 10
    assert board.report()["source"] == "cache"
    assert runner.calls == calls  # a failure also waits out the window


def test_restart_serves_the_disk_cache(tmp_path, bus) -> None:
    _board(tmp_path, _gh()).report()
    assert (tmp_path / "data" / "dashboard" / CACHE_FILE).is_file()
    runner = Failing(_gh())
    runner.down = True
    body = _board(tmp_path, runner).report()
    assert body["source"] == "cache"
    assert body["notice"].startswith("GitHub unreachable: ")
    assert [col["name"] for col in body["columns"]] == [*GITHUB_ORDER, "Parked"]
    assert _card(body, "PVTI_103")["status"] == "Parked"


def test_never_fetched_serves_bus_cards_in_default_columns(tmp_path, bus) -> None:
    runner = Failing(_gh())
    runner.down = True
    body = _board(tmp_path, runner).report()
    assert body["source"] == "none" and body["fetched_at"] is None
    assert body["notice"].startswith("GitHub unreachable: ")
    assert [col["name"] for col in body["columns"]] == [
        "Backlog", "Ready", "In progress", "Blocked", "Review", "Done"]
    assert all(c["kind"] == "bus" for col in body["columns"] for c in col["cards"])
    assert _card(body, "bus:T-3")["status"] == "Blocked"


def test_move_sets_status_and_drops_the_cache(tmp_path, bus) -> None:
    gh, clock = _gh(), Clock()
    board = _board(tmp_path, gh, clock)
    board.report()
    before = len(gh.calls)
    out = board.move({"id": "PVTI_101", "status": "Done"})
    assert out["ok"] is True
    mutation, = [call for call in gh.graphql_calls if "mutation" in call["query"]]
    assert "updateProjectV2ItemFieldValue" in mutation["query"]
    assert mutation["variables"]["itemId"] == "PVTI_101"
    assert mutation["variables"]["f0"] == "PVTSSF_status"
    assert mutation["variables"]["v0"] == "opt_done"
    # The cache was dropped: the returned board was read again, inside the old window.
    assert any(c[0][:2] == ["project", "item-list"] for c in gh.calls[before:])
    assert _card(out["board"], "PVTI_101")["status"] == "Done"
    assert out["board"]["source"] == "live"


def test_move_refusals(tmp_path, bus) -> None:
    gh = _gh()
    board = _board(tmp_path, gh)
    board.report()
    for body in ({"id": "bus:T-1", "status": "Done"}, {"id": "PVTI_999", "status": "Done"}):
        with pytest.raises(JobError) as err:
            board.move(body)
        assert (err.value.status, str(err.value)) == (400, MOVE_REFUSED)
    with pytest.raises(JobError) as err:
        board.move({"id": "PVTI_101", "status": "Parked"})
    assert (err.value.status, str(err.value)) == (400, "unknown status: Parked")
    assert not any("mutation" in call["query"] for call in gh.graphql_calls)


def test_move_gh_failure_is_502(tmp_path, bus) -> None:
    runner = Failing(_gh())
    board = _board(tmp_path, runner)
    board.report()
    runner.down = True
    with pytest.raises(JobError) as err:
        board.move({"id": "PVTI_101", "status": "Done"})
    assert err.value.status == 502
    assert str(err.value) == "GitHub: could not resolve host: api.github.com"


def test_routes_are_claimed_and_overseer_only() -> None:
    assert routes.claims("GET", "/board/project") is True
    assert routes.claims("POST", "/board/project/move") is True
    assert routes.claims("POST", "/board/project") is False
    for method, path in (("GET", "/board/project"), ("POST", "/board/project/move")):
        assert routes.overseer_route(method, path) is True


def _req(server, method: str, path: str, token: str | None,
         body: dict | None = None) -> tuple[int, dict]:
    host, port = server.server_address[:2]
    headers = {"Authorization": "Bearer " + token} if token else {}
    raw = b""
    if body is not None:
        raw = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    conn = http.client.HTTPConnection(host, port, timeout=30)
    try:
        conn.request(method, path, body=raw, headers=headers)
        resp = conn.getresponse()
        return resp.status, json.loads(resp.read())
    finally:
        conn.close()


def test_routes_over_loopback(tmp_path, bus, monkeypatch) -> None:
    monkeypatch.setenv("ROGUE_PLAY_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("ROGUE_PLAY_HOT", str(tmp_path / "hot"))
    project_board.use(_board(tmp_path, _gh()))
    overseer = bootstrap_overseer("boss")
    partner = save_account("pal", "partner")["token"]
    server = serve("127.0.0.1", 0)
    try:
        for method, path, payload in (
            ("GET", "/board/project", None),
            ("POST", "/board/project/move", {"id": "PVTI_101", "status": "Done"}),
        ):
            assert _req(server, method, path, partner, payload)[0] == 403
            assert _req(server, method, path, None, payload)[0] == 401
        status, body = _req(server, "GET", "/board/project", overseer)
        assert status == 200 and body["source"] == "live"
        assert _card(body, "PVTI_101")["status"] == "Ready"
        status, err = _req(server, "POST", "/board/project/move", overseer,
                           {"id": "bus:T-1", "status": "Done"})
        assert (status, err) == (400, {"error": MOVE_REFUSED})
        status, moved = _req(server, "POST", "/board/project/move", overseer,
                             {"id": "PVTI_101", "status": "Done"})
        assert status == 200 and moved["ok"] is True
        assert _card(moved["board"], "PVTI_101")["status"] == "Done"
    finally:
        server.shutdown()
        server.server_close()
