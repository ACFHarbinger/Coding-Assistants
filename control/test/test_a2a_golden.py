"""Replay ``fixtures/golden/wire/a2a.json`` against the A2A listener on 127.0.0.1 port 0.

The recorder (``src-tauri/src/golden_rec/wire.rs`` ``a2a``) seeded ``dev`` (with a card, on the
team) and ``ghost`` (off the team), started the real ``A2aServer`` and sent one request per
connection. Each request here is the recorded body with its placeholders mapped back to this
run's values, sent as serde_json would (sorted keys, compact); each reply is compared byte for
byte with the recorded body re-serialised, after the same normalisation.
"""

from __future__ import annotations

import os
import socket
import unittest

from golden_support import Normalizer, load_fixture
from src.agents.a2a import server as a2a_server
from src.agents.serde_json import loads
from src.agents.store import open_hub
from src.agents.store.agents import upsert_agent, upsert_agent_card
from src.agents.store.jsontext import to_compact
from src.agents.store.team import set_team_member
from test_secret_support import SecretEnv, needs_worker

TOKEN_ENV = "CA_TCP_AUTH_TOKEN"


def exchange(address: str, method: str, path: str, headers: list[tuple[str, str]], body: str) -> str:
    """The recorder's ``http_exchange``: one request, read to EOF."""
    raw = f"{method} {path} HTTP/1.1\r\nHost: {address}\r\n"
    raw += "".join(f"{k}: {v}\r\n" for k, v in headers)
    data = body.encode("utf-8")
    raw_bytes = (raw + f"Content-Length: {len(data)}\r\nConnection: close\r\n\r\n").encode("utf-8") + data
    host, port = address.rsplit(":", 1)
    with socket.create_connection((host, int(port)), timeout=10) as sock:
        sock.sendall(raw_bytes)
        chunks = []
        while chunk := sock.recv(65536):
            chunks.append(chunk)
    return b"".join(chunks).decode("utf-8")


def parse_reply(raw: str) -> tuple[str, list[tuple[str, str]], str]:
    head, body = raw.split("\r\n\r\n", 1)
    lines = head.split("\r\n")
    headers = []
    for line in lines[1:]:
        name, colon, value = line.partition(":")
        if colon:
            headers.append((name.strip(), value.strip()))
    return lines[0], headers, body


def reply_json(n: Normalizer, raw: str) -> dict:
    """The recorder's ``reply_json``."""
    from src.agents.serde_json import loads

    status_line, headers, body_text = parse_reply(raw)
    out_headers: dict[str, str] = {}
    length_ok = None
    for name, value in headers:
        if name.lower() == "content-length":
            length_ok = value.isdigit() and int(value) == len(body_text.encode("utf-8"))
        else:
            out_headers[name] = value
    try:
        body = loads(body_text)
    except ValueError:
        body = {"raw": body_text}
    body = n.normalize(body)
    if isinstance(body, dict) and "version" in body and "skills" in body:
        body["version"] = "<pkg_version>"
    return {"status_line": status_line, "headers": out_headers, "content_length_matches_body": length_ok,
            "body": body}


def denormalize(value: object, n: Normalizer) -> object:
    """Recorded placeholders back to this run's raw values."""
    reverse = {label: raw for raw, label in n.uuids.items()}
    reverse.update({label: raw for raw, label in n.timestamps.items()})
    reverse.update({label: raw for raw, label in n.paths})

    def walk(item: object) -> object:
        if isinstance(item, str):
            for label, raw in sorted(reverse.items(), key=lambda pair: -len(pair[0])):
                item = item.replace(label, raw)
            return item
        if isinstance(item, list):
            return [walk(x) for x in item]
        if isinstance(item, dict):
            return {walk(k): walk(v) for k, v in item.items()}
        return item

    return walk(value)


@needs_worker  # the webhook credential goes to the file vault, which the keyring worker encrypts
class A2aGoldenReplay(SecretEnv):
    def setUp(self) -> None:
        super().setUp()
        os.environ[TOKEN_ENV] = "golden-test-pairing-token"
        self.fixture = load_fixture("wire", "a2a.json")
        with open_hub() as hub:
            upsert_agent(hub, "dev", "dev")
            upsert_agent_card(hub, "dev", {"name": "dev", "description": "Writes code", "specializations": ["rust"],
                                           "input_schema": None, "output_format": None})
            set_team_member(hub, "dev", True)
            upsert_agent(hub, "ghost", "ghost")

    def test_exchanges_replay_byte_for_byte(self) -> None:
        self.assertEqual(self.fixture["pairing_token"], "golden-test-pairing-token")
        self.assertEqual(self.fixture["card_path"], a2a_server.CARD_PATH)
        server = a2a_server.A2aServer.start("127.0.0.1", 0, notify_poll=None)
        self.addCleanup(server.stop)
        n = Normalizer.new()
        n.add_path(str(self.home), "<ca_home>")
        n.add_path(server.address, "<addr>")
        for case in self.fixture["exchanges"]:
            with self.subTest(case["name"]):
                request = case["request"]
                headers = [(k, v) for k, v in request["headers"]
                           if k not in ("Host", "Content-Length", "Connection")]
                recorded_body = request["body"]
                if set(recorded_body) == {"raw"} and isinstance(recorded_body.get("raw"), str):
                    body = recorded_body["raw"]
                else:
                    body = to_compact(denormalize(recorded_body, n))
                raw = exchange(server.address, request["method"], request["path"], headers, body)
                # The recorder normalised the request body first, then the reply.
                if not (set(recorded_body) == {"raw"}):
                    self.assertEqual(to_compact(n.normalize(denormalize(recorded_body, n))),
                                     to_compact(recorded_body))
                got = reply_json(n, raw)
                self.assertEqual(to_compact(got), to_compact(case["response"]))
                status_line, reply_headers, body_text = parse_reply(raw)
                self.assertEqual([k for k, _ in reply_headers], ["Content-Type", "Content-Length", "Connection"])
                # The bytes themselves are serde_json's: sorted keys, compact.
                self.assertEqual(body_text, to_compact(loads(body_text)))
                # And they are the recorded body with this run's ids, times and address put back.
                recorded = case["response"]["body"]
                if isinstance(recorded, dict) and recorded.get("version") == "<pkg_version>":
                    recorded = {**recorded, "version": loads(body_text)["version"]}
                if set(recorded) == {"raw"}:
                    self.assertEqual(body_text, recorded["raw"])
                else:
                    self.assertEqual(body_text, to_compact(denormalize(recorded, n)))
                if request["path"] == a2a_server.CARD_PATH and request["method"] == "GET":
                    self.assertEqual(loads(body_text)["version"], "1.0.0")  # src-tauri/Cargo.toml

    def test_no_server_token_fails_closed(self) -> None:
        case = self.fixture["no_server_token"]
        request = a2a_server.parse_http_request(
            "POST / HTTP/1.1\r\nAuthorization: Bearer golden-test-pairing-token\r\nContent-Length: 2", "{}")
        with open_hub() as hub:
            raw = a2a_server.route_request(hub, request, None).decode("utf-8")
        self.assertEqual(to_compact(reply_json(Normalizer.new(), raw)), to_compact(case["response"]))


if __name__ == "__main__":
    unittest.main()
