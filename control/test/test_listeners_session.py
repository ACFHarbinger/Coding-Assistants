"""Replay ``fixtures/golden/wire/tcp-session.json`` against the port 5555 listener on 127.0.0.1:0.

The recorder (``src-tauri/src/golden_rec/wire.rs`` ``tcp_session``) seeded two human-gated wakes,
a teamed ``dev`` with a card, a workspace with ``.agent`` resources and the default workspace
setting, then ran six scripted sessions. Each one is sent here line by line, as the recorder
built it (wake ids from this run's seed), and every reply line is compared byte for byte after
the recorder's ``normalize_line``. The audit rows and the wake statuses afterwards are compared
too.
"""

from __future__ import annotations

import json
import os
import socket
import tempfile
import unittest
from pathlib import Path

from golden_support import Normalizer, load_fixture
from src.agents.listeners import tcp_server, wire
from src.agents.settings import SettingsStore
from src.agents.store import open_hub
from src.agents.store.agents import upsert_agent, upsert_agent_card
from src.agents.store.audit import list_audit_events
from src.agents.store.jsontext import string_text, to_compact
from src.agents.store.team import set_team_member
from src.agents.store.wakes import list_wakes, request_wake
from test_secret_support import SecretEnv

TOKEN = "golden-test-pairing-token"
TOKEN_ENV = "CA_TCP_AUTH_TOKEN"


def _changed(raw: object, norm: object, out: list[tuple[str, str]]) -> None:
    """The recorder's ``changed_strings`` (serde maps iterate in key order)."""
    if isinstance(raw, str) and isinstance(norm, str):
        if raw != norm:
            out.append((raw, norm))
    elif isinstance(raw, list) and isinstance(norm, list):
        for a, b in zip(raw, norm):
            _changed(a, b, out)
    elif isinstance(raw, dict) and isinstance(norm, dict):
        for a, b in zip((raw[k] for k in sorted(raw)), norm.values()):
            _changed(a, b, out)


def normalize_line(n: Normalizer, line: str) -> tuple[str, object]:
    """The recorder's ``normalize_line``: normalise the value, swap changed strings in the text."""
    raw = json.loads(line)
    norm = n.normalize(raw)
    pairs: list[tuple[str, str]] = []
    _changed(raw, norm, pairs)
    text = line
    for old, new in pairs:
        text = text.replace(string_text(old), string_text(new))
    return text, norm


def is_json(text: str) -> bool:
    try:
        json.loads(text)
    except ValueError:
        return False
    return True


class Session:
    """A client of the listener (the recorder's ``run_session``)."""

    def __init__(self, address: tuple[str, int], n: Normalizer) -> None:
        self.sock = socket.create_connection(address, timeout=10)
        self.reader = self.sock.makefile("rb")
        self.n = n
        host, port = self.sock.getsockname()[:2]
        n.add_path(f"{host}:{port}", "<peer>")

    def run(self, name: str, lines: list[str]) -> dict:
        exchanges = []
        closed = False
        for request in lines:
            self.sock.sendall((request + "\n").encode("utf-8"))
            shown = normalize_line(self.n, request)[0] if is_json(request) else request
            if not request.strip():
                exchanges.append({"request": shown, "responses": []})
                continue
            reply = self.reader.readline()
            assert reply, f"server closed before replying to {request}"
            line, value = normalize_line(self.n, reply.decode("utf-8").rstrip("\n"))
            exchanges.append({"request": shown, "responses": [line], "response_values": [value]})
            if isinstance(value, dict) and value.get("message") == "authentication required":
                closed = self.reader.readline() == b""
                break
        self.sock.shutdown(socket.SHUT_RDWR)
        self.sock.close()
        return {"name": name, "exchanges": exchanges, "closed_by_server": closed}


class TcpSessionGolden(SecretEnv):
    def setUp(self) -> None:
        super().setUp()
        os.environ[TOKEN_ENV] = TOKEN
        work = tempfile.TemporaryDirectory(prefix="ca-p14-workspace-")
        self.addCleanup(work.cleanup)
        self.workspace = Path(work.name)
        with open_hub() as hub:
            upsert_agent(hub, "dev", "Dev")
            upsert_agent_card(hub, "dev", {"name": "dev", "description": "Writes code", "specializations": ["rust"],
                                           "input_schema": None, "output_format": None})
            set_team_member(hub, "dev", True)
            self.approve = request_wake(hub, "dev", "review requested", None, True)["id"]
            self.deny = request_wake(hub, "reviewer", "second opinion", None, True)["id"]
        for folder, name in (("prompts", "dev.md"), ("prompts", "planner.md"), ("rules", "style.md"),
                             ("skills", "review.md")):
            path = self.workspace / ".agent" / folder
            path.mkdir(parents=True, exist_ok=True)
            (path / name).write_text("synthetic\n", encoding="utf-8")
        settings = SettingsStore.open()
        settings.set_default_workspace(str(self.workspace))
        settings.save()
        self.server = tcp_server.TcpServer("127.0.0.1", 0, ip=lambda: "127.0.0.1")
        self.server.start()
        self.addCleanup(self.server.stop)

    def test_sessions_audit_and_wakes_match_the_recording(self) -> None:
        fixture = load_fixture("wire", "tcp-session.json")
        self.assertEqual(fixture["pairing_token"], TOKEN)
        n = Normalizer.new()
        n.add_path(str(self.home), "<ca_home>")
        n.add_path(str(self.workspace), "<workspace>")

        def auth(token: str) -> str:
            return wire.request_line({"type": "Authenticate", "token": token})

        def resolve(wake_id: str, approve: bool) -> str:
            return wire.request_line({"type": "ResolveWake", "wake_id": wake_id, "approve": approve})

        def get(variant: str) -> str:
            return wire.request_line({"type": variant})

        scripts = [
            [get("GetStatus")],
            ["{not json"],
            [auth("wrong-token")],
            [auth("")],
            [auth(TOKEN), get("GetStatus"), "", get("GetPendingWakes"), resolve(self.approve, True),
             resolve(self.deny, False), resolve(self.approve, True),
             resolve("00000000-0000-4000-8000-000000000000", True), get("GetPendingWakes"),
             get("GetAgentCards"), get("GetAgentResources"), "{not json", '{"type":"Bogus"}', auth(TOKEN),
             '  {"type":"GetStatus"}  '],
            [auth(TOKEN)],
        ]
        address = self.server.bound
        assert address is not None
        sessions = []
        for recorded, lines in zip(fixture["sessions"], scripts, strict=True):
            if recorded["name"].startswith("no server token"):
                del os.environ[TOKEN_ENV]
            sessions.append(Session(address, n).run(recorded["name"], lines))
            os.environ[TOKEN_ENV] = TOKEN
        for got, recorded in zip(sessions, fixture["sessions"]):
            with self.subTest(recorded["name"]):
                self.assertEqual(to_compact(got), to_compact(recorded))

        with open_hub() as hub:
            audit = [
                n.normalize({"operation": e["operation"], "path": e["path"],
                             "process": json.loads(e["process_json"]), "status": e["status"]})
                for e in list_audit_events(hub.conn)
                if e["operation"] in ("tcp.auth_rejected", "wake.resolved")
            ]
            wakes = [n.normalize({"id": w["id"], "status": w["status"]}) for w in list_wakes(hub, None, False)]
        self.assertEqual(to_compact(audit), to_compact(fixture["audit_rows"]))
        self.assertEqual(to_compact(wakes), to_compact(fixture["wake_statuses_after"]))


if __name__ == "__main__":
    unittest.main()
