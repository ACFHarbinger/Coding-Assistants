"""Phase 2 control API tests for JSONL-backed /bus/claims, /bus/feed, /bus/board, /bus/questions, and POST /bus/answer."""

from __future__ import annotations

import http.client
import json
import sys
from pathlib import Path

from rp_host import package

pytest = package("pytest")
from src.dashboard import bus as agent_bus
from src.server import routes, serve
from src.server.accounts import bootstrap_overseer, save_account

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "ci" / "agent"))
import bus_log


@pytest.fixture()
def jsonl_bus(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, str]:
    log_path = tmp_path / "events.jsonl"
    bus_log.append_event(
        log_path,
        bus_log.make_event(
            sender="rogueplay",
            ev_type="task",
            to=["gemini-1"],
            task="T-0412",
            title="App-backed bus",
            status="open",
            body="Replace markdown bus",
        ),
    )
    bus_log.append_event(
        log_path,
        bus_log.make_event(
            sender="gemini-1",
            ev_type="claim",
            task="T-0412",
            title="Phase 1+2",
            refs={"files": ["ci/agent/bus_log.py"], "gpu_slot": 1},
            body="Building core",
        ),
    )
    q = bus_log.append_event(
        log_path,
        bus_log.make_event(
            sender="gemini-1",
            ev_type="question",
            to=["overseer"],
            task="T-0412",
            title="ROADMAP §13?",
            options=["a:Generate from log", "b:Drop board"],
            body="Which option?",
        ),
    )
    monkeypatch.setenv("ROGUE_PLAY_BUS_LOG", str(log_path))
    monkeypatch.delenv("ROGUE_PLAY_BUS", raising=False)
    return log_path, q["id"]


def test_new_bus_routes_claimed() -> None:
    assert routes.claims("GET", "/bus/board") is True
    assert routes.claims("GET", "/bus/questions") is True
    assert routes.claims("POST", "/bus/answer") is True
    assert routes.claims("GET", "/bus/answer") is False
    assert routes.claims("POST", "/bus/board") is False


def test_jsonl_claims_feed_board_and_questions(jsonl_bus: tuple[Path, str]) -> None:
    log_path, q_id = jsonl_bus
    claims = agent_bus.claims_report()
    assert claims["bus_path_name"] == "events.jsonl"
    assert str(log_path.parent) not in json.dumps(claims)
    assert len(claims["open_claims"]) == 1
    assert claims["gpu_slots"][1]["state"] == "held"

    feed = agent_bus.feed()
    assert len(feed["events"]) == 3
    assert feed["events"][-1]["id"] == q_id

    board = agent_bus.board_report()
    assert len(board["board"]) == 1
    assert board["board"][0]["task"] == "T-0412"
    assert board["board"][0]["status"] == "in_progress"

    qs = agent_bus.questions_report()
    assert qs["waiting_count"] == 1
    assert qs["questions"][0]["id"] == q_id


def _req(server, method: str, path: str, token: str | None, body: dict | None = None) -> tuple[int, dict]:
    host, port = server.server_address[:2]
    headers = {}
    if token:
        headers["Authorization"] = "Bearer " + token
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


def test_overseer_only_board_questions_and_answer_over_loopback(
    tmp_path: Path, jsonl_bus: tuple[Path, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, q_id = jsonl_bus
    monkeypatch.setenv("ROGUE_PLAY_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("ROGUE_PLAY_HOT", str(tmp_path / "hot"))
    overseer = bootstrap_overseer("boss")
    partner = save_account("pal", "partner")["token"]
    server = serve("127.0.0.1", 0)
    try:
        # Partner & unauthenticated blocked on board, questions, answer
        for method, path, payload in (
            ("GET", "/bus/board", None),
            ("GET", "/bus/questions", None),
            ("POST", "/bus/answer", {"reply_to": q_id, "option": "a"}),
        ):
            assert _req(server, method, path, partner, payload)[0] == 403
            assert _req(server, method, path, None, payload)[0] == 401

        # Overseer can read board & questions
        st, board = _req(server, "GET", "/bus/board", overseer)
        assert st == 200 and board["board"][0]["task"] == "T-0412"

        # Invalid option -> 400; unknown question -> 404
        assert _req(server, "POST", "/bus/answer", overseer, {"reply_to": q_id, "option": "z"})[0] == 400
        assert _req(server, "POST", "/bus/answer", overseer, {"reply_to": "ev-missing", "body": "ok"})[0] == 404

        # Valid overseer answer -> 201 and removes question from waiting list
        st, created = _req(
            server, "POST", "/bus/answer", overseer, {"reply_to": q_id, "option": "a", "body": "Ship it"}
        )
        assert st == 201
        assert created["event"]["type"] == "answer"
        assert "(a) Generate from log" in created["event"]["body"]

        st, waiting = _req(server, "GET", "/bus/questions", overseer)
        assert st == 200 and waiting["waiting_count"] == 0 and waiting["questions"] == []
        st, all_qs = _req(server, "GET", "/bus/questions?all=1", overseer)
        assert st == 200 and len(all_qs["questions"]) == 1 and all_qs["questions"][0]["answered"] is True

        # POST /bus/task is OVERSEER-only (401 unauth, 403 partner, 400 missing title, 201 creates board item)
        task_payload = {"task": "Q99", "title": "Android follow-up", "to": ["gemini-3"], "body": "Ship it."}
        assert _req(server, "POST", "/bus/task", None, task_payload)[0] == 401
        assert _req(server, "POST", "/bus/task", partner, task_payload)[0] == 403
        assert _req(server, "POST", "/bus/task", overseer, {"body": "no title"})[0] == 400

        st, posted = _req(server, "POST", "/bus/task", overseer, task_payload)
        assert st == 201
        assert posted["task"] == "Q99"
        assert posted["event"]["type"] == "task"
        assert posted["event"]["to"] == ["gemini-3"]

        st, board_after = _req(server, "GET", "/bus/board", overseer)
        assert st == 200
        assert any(row["task"] == "Q99" and row["assignee"] == "gemini-3" for row in board_after["board"])
    finally:
        server.shutdown()
        server.server_close()
