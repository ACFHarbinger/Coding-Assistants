"""The A2A listener: card, bearer check, JSON-RPC and HTTP framing.

Ports ``src-tauri/src/server/a2a_tests.rs``; each test names its source. Sockets bind
127.0.0.1 port 0 only.
"""

from __future__ import annotations

import json
import os
import socket
import unittest
from unittest import mock

from src.agents.a2a import a2a_task_state
from src.agents.a2a import server as a2a
from src.agents.listeners import sockets
from src.agents.store import open_hub
from src.agents.store.agents import list_agents, upsert_agent, upsert_agent_card
from src.agents.store.jsontext import to_compact
from src.agents.store.team import set_team_member
from src.shared.errors import JobError
from support import TempHome


def seed_teamed_agent(hub, agent_id: str, description: str, tags: list[str]) -> None:
    upsert_agent(hub, agent_id, agent_id)
    upsert_agent_card(hub, agent_id, {"name": agent_id, "description": description, "specializations": tags,
                                      "input_schema": None, "output_format": None})
    set_team_member(hub, agent_id, True)


def send_result(hub) -> dict:
    return a2a.handle_rpc(hub, "message/send", {
        "message": {"role": "user", "parts": [{"type": "text", "text": "hello remote"}]},
        "metadata": {"ca_agent": "worker"},
    }, 1)


class Card(TempHome):
    def test_card_lists_only_teamed_agents_with_fixed_keys(self) -> None:
        # a2a_tests.rs card_lists_only_teamed_agents_with_fixed_keys
        with open_hub() as hub:
            seed_teamed_agent(hub, "dev", "Writes code", ["rust"])
            upsert_agent(hub, "ghost", "ghost")
            card = a2a.build_agent_card("1.0.0", list_agents(hub))
        self.assertEqual(card["name"], "Coding Assistants")
        skills = card["skills"]
        self.assertEqual(len(skills), 2)  # a fresh store seeds `human` on the team
        dev = next(s for s in skills if s["id"] == "dev")
        self.assertEqual(dev["description"], "Writes code")
        self.assertEqual(dev["tags"], ["rust"])
        self.assertTrue(all(s["id"] != "ghost" for s in skills))
        for key in ("name", "description", "version", "capabilities", "defaultInputModes", "defaultOutputModes",
                    "authentication", "skills"):
            self.assertIn(key, card)

    def test_card_carries_no_paths(self) -> None:
        # a2a_tests.rs card_carries_no_paths
        with open_hub() as hub:
            seed_teamed_agent(hub, "dev", "Writes code", ["rust"])
            raw = to_compact(a2a.build_agent_card("1.0.0", list_agents(hub))).lower()
        for needle in ("/home/", "/tmp/", "/root/", "c:\\", "work_dir", "workspace", "hostname"):
            self.assertNotIn(needle, raw)

    def test_blank_description_or_bad_card_falls_back_to_the_display_name(self) -> None:
        with open_hub() as hub:
            seed_teamed_agent(hub, "dev", "   ", [])
            hub.conn.execute("UPDATE agents SET card_json = '{bad' WHERE id = 'human'")
            card = a2a.build_agent_card("1.0.0", list_agents(hub))
        by_id = {s["id"]: s for s in card["skills"]}
        self.assertEqual(by_id["dev"]["description"], "dev")
        self.assertEqual(by_id["human"]["tags"], [])


class Bearer(unittest.TestCase):
    def test_bearer_check_fails_closed(self) -> None:
        # a2a_tests.rs bearer_check_fails_closed
        headers = {"authorization": "Bearer secret"}
        self.assertFalse(a2a.check_bearer(headers, None))
        self.assertFalse(a2a.check_bearer(headers, ""))
        self.assertFalse(a2a.check_bearer(headers, "other"))
        self.assertTrue(a2a.check_bearer(headers, "secret"))
        self.assertFalse(a2a.check_bearer({}, "secret"))
        self.assertTrue(a2a.check_bearer({"authorization": "bearer secret"}, "secret"))
        self.assertFalse(a2a.check_bearer({"authorization": "BEARER secret"}, "secret"))

    def test_task_states_map_to_a2a_states(self) -> None:
        # a2a_tests.rs task_states_map_to_a2a_states
        for hub_state, wire_state in (("pending", "submitted"), ("running", "working"), ("done", "completed"),
                                      ("cancelled", "canceled"), ("failed", "failed"),
                                      ("input_required", "input-required"), ("auth_required", "auth-required"),
                                      ("bogus", "failed")):
            self.assertEqual(a2a_task_state(hub_state), wire_state)


class Rpc(TempHome):
    def test_message_send_creates_and_advances_a_task(self) -> None:
        # a2a_tests.rs message_send_creates_and_advances_a_task
        with open_hub() as hub:
            response = send_result(hub)
            self.assertNotIn("error", response)
            result = response["result"]
            self.assertEqual(result["status"]["state"], "input-required")
            self.assertEqual(result["contextId"], result["id"])
            fetched = a2a.handle_rpc(hub, "tasks/get", {"id": result["id"]}, 2)
            self.assertEqual(fetched["result"]["status"]["state"], "input-required")
            cancelled = a2a.handle_rpc(hub, "tasks/cancel", {"id": result["id"]}, 3)
            self.assertEqual(cancelled["result"]["status"]["state"], "canceled")

    def test_message_send_rejects_missing_agent_and_text(self) -> None:
        # a2a_tests.rs message_send_rejects_missing_agent_and_text
        with open_hub() as hub:
            no_agent = a2a.handle_rpc(hub, "message/send",
                                      {"message": {"role": "user", "parts": [{"type": "text", "text": "hi"}]}}, 1)
            self.assertEqual(no_agent["error"]["code"], -32602)
            no_text = a2a.handle_rpc(hub, "message/send",
                                     {"message": {"role": "user", "parts": []}, "metadata": {"ca_agent": "w"}}, 1)
            self.assertEqual(no_text["error"]["code"], -32602)
            self.assertEqual(a2a.handle_rpc(hub, "tasks/get", {"id": "nope"}, 1)["error"]["code"], -32001)
            self.assertEqual(a2a.handle_rpc(hub, "tasks/boo", {}, 1)["error"]["code"], -32601)

    def test_non_object_params_read_as_missing(self) -> None:
        # serde_json's Value::get on a non-object is None, never an error.
        with open_hub() as hub:
            for params in (None, [], "x", 5):
                self.assertEqual(a2a.handle_rpc(hub, "tasks/get", params, 1)["error"]["message"],
                                 "tasks/get needs params.id")
                self.assertEqual(a2a.handle_rpc(hub, "message/send", params, 1)["error"]["code"], -32602)
                self.assertEqual(a2a.handle_rpc(hub, "tasks/pushNotificationConfig/set", params, 1)["error"]["code"],
                                 -32602)

    def test_title_is_the_first_line_cut_to_80_characters(self) -> None:
        from src.agents.store.tasks import get_task

        with open_hub() as hub:
            text = "\u00e9" * 100 + "\nsecond"
            response = a2a.handle_rpc(hub, "message/send", {
                "message": {"parts": [{"type": "text", "text": text}]}, "metadata": {"ca_agent": "  worker  "}}, 1)
            task = get_task(hub, response["result"]["id"])
        self.assertEqual(task["title"], "\u00e9" * 80)


class Http(TempHome):
    def test_http_request_parses_method_path_headers_body(self) -> None:
        # a2a_tests.rs http_request_parses_method_path_headers_body
        request = a2a.parse_http_request(
            "POST / HTTP/1.1\r\nContent-Type: application/json\r\nAuthorization: Bearer s3cret\r\nContent-Length: 2",
            "{}")
        self.assertEqual(request.method, "POST")
        self.assertEqual(request.path, "/")
        self.assertEqual(request.headers["authorization"], "Bearer s3cret")
        self.assertEqual(request.body, "{}")
        with self.assertRaises(a2a.BadRequest):
            a2a.parse_http_request("GARBAGE", "")
        with self.assertRaisesRegex(a2a.BadRequest, "bad header line"):
            a2a.parse_http_request("GET / HTTP/1.1\r\nno colon here", "")

    def test_routes_reject_unauthenticated_rpc_but_serve_the_card(self) -> None:
        # a2a_tests.rs routes_reject_unauthenticated_rpc_but_serve_the_card
        with open_hub() as hub:
            card = a2a.parse_http_request(f"GET {a2a.CARD_PATH} HTTP/1.1\r\nHost: x", "")
            reply = a2a.route_request(hub, card, "secret").decode()
            self.assertTrue(reply.startswith("HTTP/1.1 200 OK"))
            self.assertIn('"skills"', reply)
            rpc = a2a.parse_http_request("POST / HTTP/1.1\r\nContent-Length: 2", "{}")
            denied = a2a.route_request(hub, rpc, "secret").decode()
            self.assertTrue(denied.startswith("HTTP/1.1 401 Unauthorized"))

    def test_content_length_counts_bytes(self) -> None:
        reply = a2a.http_reply(200, "OK", "application/json", '{"x":"\u00e9"}')
        self.assertIn(b"Content-Length: 10\r\n", reply)

    def test_loopback_serves_the_card_over_a_live_socket(self) -> None:
        # a2a_tests.rs loopback_serves_the_card_over_a_live_socket
        server = a2a.A2aServer.start("127.0.0.1", 0, notify_poll=None, token=lambda: None)
        self.addCleanup(server.stop)
        host, port = server.address.rsplit(":", 1)
        self.assertEqual(host, "127.0.0.1")
        with socket.create_connection((host, int(port)), timeout=10) as sock:
            sock.sendall(f"GET {a2a.CARD_PATH} HTTP/1.1\r\nHost: {server.address}\r\nConnection: close\r\n\r\n".encode())
            raw = b""
            while chunk := sock.recv(65536):
                raw += chunk
        text = raw.decode()
        self.assertTrue(text.startswith("HTTP/1.1 200 OK"), text)
        card = json.loads(text.split("\r\n\r\n", 1)[1])
        self.assertEqual(card["name"], "Coding Assistants")
        self.assertIsInstance(card["skills"], list)

    def _raw(self, server: a2a.A2aServer, data: bytes, close_write: bool = True) -> str:
        host, port = server.address.rsplit(":", 1)
        with socket.create_connection((host, int(port)), timeout=15) as sock:
            sock.sendall(data)
            if close_write:
                sock.shutdown(socket.SHUT_WR)
            raw = b""
            while chunk := sock.recv(65536):
                raw += chunk
        return raw.decode()

    def test_unreadable_requests_get_a_400_with_rusts_text(self) -> None:
        server = a2a.A2aServer.start("127.0.0.1", 0, notify_poll=None, token=lambda: "t")
        self.addCleanup(server.stop)
        short = self._raw(server, b"POST / HTTP/1.1\r\nContent-Length: 10\r\n\r\n{}")
        self.assertTrue(short.startswith("HTTP/1.1 400 Bad Request"), short)
        self.assertTrue(short.endswith('{"error":"failed to fill whole buffer"}'), short)
        bad_utf8 = self._raw(server, b"POST / HTTP/1.1\r\nContent-Length: 1\r\n\r\n\xff")
        self.assertTrue(bad_utf8.endswith('{"error":"body is not UTF-8"}'), bad_utf8)
        bad_head = self._raw(server, b"GET /\xff HTTP/1.1\r\n\r\n")
        self.assertTrue(bad_head.endswith('{"error":"request head is not UTF-8"}'), bad_head)
        # Exactly one byte over the limit, so the server has read everything sent (no reset).
        start = b"GET / HTTP/1.1\r\nX: "
        huge = self._raw(server, start + b"a" * (a2a.MAX_HEAD + 1 - len(start)))
        self.assertTrue(huge.endswith('{"error":"request head too large"}'), huge)

    def test_bind_failure_names_the_address(self) -> None:
        holder = sockets.listen("127.0.0.1", 0)
        self.addCleanup(holder.close)
        port = holder.getsockname()[1]
        with self.assertRaises(JobError) as caught:
            a2a.A2aServer.start("127.0.0.1", port, notify_poll=None, token=lambda: None)
        self.assertTrue(str(caught.exception).startswith(f"cannot bind A2A listener on 127.0.0.1:{port}: "),
                        str(caught.exception))
        self.assertIn("(os error", str(caught.exception))

    def test_token_is_resolved_once_at_start(self) -> None:
        # Fix round 2: patch.dict restores values the caller already had (pop dropped them).
        patcher = mock.patch.dict(os.environ, {"CA_TCP_AUTH_TOKEN": "first", "CA_SECRET_BACKEND": "file"})
        patcher.start()
        self.addCleanup(patcher.stop)
        server = a2a.A2aServer.start("127.0.0.1", 0, notify_poll=None)
        self.addCleanup(server.stop)
        os.environ["CA_TCP_AUTH_TOKEN"] = "second"
        body = b'{"jsonrpc":"2.0","id":1,"method":"tasks/boo"}'

        def post(token: str) -> str:
            head = f"POST / HTTP/1.1\r\nAuthorization: Bearer {token}\r\nContent-Length: {len(body)}\r\n\r\n"
            return self._raw(server, head.encode() + body)

        self.assertTrue(post("first").endswith('"method not found"},"id":1,"jsonrpc":"2.0"}'))
        self.assertTrue(post("second").startswith("HTTP/1.1 401"))


class VersionTest(unittest.TestCase):
    def test_card_version_is_the_release_version(self) -> None:
        # Rust's card reported src-tauri's CARGO_PKG_VERSION ("1.0.0" at fd1d01ee). src-tauri was
        # deleted in lane R2; `just release::bump` sets the Android releaseVersionName and a2a.VERSION
        # together, so this test fails if only one of them is committed.
        import re
        from pathlib import Path

        gradle = Path(__file__).resolve().parents[2] / "android" / "app" / "build.gradle.kts"
        found = re.search(r'^val releaseVersionName = "([^"]+)"$', gradle.read_text(encoding="utf-8"), re.M)
        assert found is not None
        self.assertEqual(a2a.VERSION, found.group(1))

    def test_release_recipe_tells_you_to_add_every_file_bump_rewrites(self) -> None:
        # `just release::bump` rewrites the Android version and a2a.VERSION; the printed `git add`
        # must name both, or the tagged commit fails test_card_version_is_the_release_version.
        from pathlib import Path

        text = (Path(__file__).resolve().parents[2] / "tools" / "release" / "justfile").read_text(encoding="utf-8")
        adds = [line for line in text.splitlines() if "git add " in line]
        self.assertEqual(len(adds), 1, adds)
        for path in ("android/app/build.gradle.kts", "control/src/agents/a2a/server.py"):
            self.assertIn(path, adds[0])


if __name__ == "__main__":
    unittest.main()
