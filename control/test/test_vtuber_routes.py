"""Animated V-Tuber avatars (``src/agents/vtuber.py``, ``routes/vtuber.py``). Ported from the
tests in ``crates/hub/src/store/agents/vtuber.rs`` and ``src-tauri/src/commands/hub/vtuber.rs``,
named per test. The bridge is a scripted server on 127.0.0.1, port 0; no default-port probe.
"""

from __future__ import annotations

import json
import unittest

from golden_support import TempCaHome
from src.agents import events, routes, vtuber
from src.agents.routes import vtuber as vtuber_routes
from src.agents.store import agents, open_hub
from src.agents.store.audit import list_settings_audit_events, verify_audit_chain
from src.agents.store.errors import StoreError
from src.server import accounts
from src.shared.errors import JobError
from src.shared.request import Request
from support import ServerCase
from test_remote_support import ScriptedServer, closed_port


def call(fn, body: dict) -> dict:  # noqa: ANN001
    return fn(Request(args=(), query={}, json=body))


class StoreTest(TempCaHome, unittest.TestCase):
    def test_set_agent_animated_avatar_toggles_and_audits(self) -> None:
        # store/agents/vtuber.rs: set_agent_animated_avatar_toggles_and_audits
        with open_hub() as hub:
            updated = vtuber.set_agent_animated_avatar(hub, "claude", True, None)
            self.assertEqual((updated["id"], updated["animated_avatar"], updated["vtuber_character"]),
                             ("claude", True, None))
            self.assertTrue(agents.get_agent(hub, "claude")["animated_avatar"])
            events_ = list_settings_audit_events(hub.conn)
            self.assertTrue(any(e["path"] == "agent.claude.animated_avatar"
                                and "set_animated_avatar:false->true" in e["operation"] for e in events_))
            self.assertFalse(vtuber.set_agent_animated_avatar(hub, "claude", False, None)["animated_avatar"])

    def test_set_agent_animated_avatar_with_character(self) -> None:
        # store/agents/vtuber.rs: set_agent_animated_avatar_with_character
        with open_hub() as hub:
            updated = vtuber.set_agent_animated_avatar(hub, "gemini", True, "shizuku")
            self.assertEqual((updated["animated_avatar"], updated["vtuber_character"]), (True, "shizuku"))
            self.assertEqual(agents.get_agent(hub, "gemini")["vtuber_character"], "shizuku")

    def test_set_agent_animated_avatar_rejects_nonexistent_or_oversized(self) -> None:
        # store/agents/vtuber.rs: set_agent_animated_avatar_rejects_nonexistent_or_oversized
        with open_hub() as hub:
            with self.assertRaises(StoreError) as caught:
                vtuber.set_agent_animated_avatar(hub, "nonexistent_id", True, None)
            self.assertEqual((caught.exception.kind, str(caught.exception)), ("not_found", "not found: nonexistent_id"))
            with self.assertRaises(StoreError) as caught:
                vtuber.set_agent_animated_avatar(hub, "claude", True, "a" * 65)
            self.assertEqual(str(caught.exception),
                             "invalid argument: character name exceeds maximum length of 64 characters")

    def test_audit_action_text_and_no_row_when_nothing_changes(self) -> None:
        with open_hub() as hub:
            vtuber.set_agent_animated_avatar(hub, "grok", True, "  hiyori ")
            vtuber.set_agent_animated_avatar(hub, "grok", True, "hiyori")  # same values: no row
            vtuber.set_agent_animated_avatar(hub, "grok", True, "   ")  # blank clears the character
            vtuber.set_agent_animated_avatar(hub, "grok", True, "é" * 64)  # 64 chars, not bytes
            rows = [e for e in list_settings_audit_events(hub.conn) if e["path"] == "agent.grok.animated_avatar"]
            self.assertEqual([e["operation"] for e in rows], [
                "set_animated_avatar:false->true,character:hiyori",
                "set_animated_avatar:true->true,character:<none>",
                "set_animated_avatar:true->true,character:" + "é" * 64,
            ])
            self.assertEqual({e["status"] for e in rows}, {"approved"})
            self.assertEqual(json.loads(rows[0]["process_json"]), {"field": "agent.grok.animated_avatar",
                                                                   "scope": "grok"})
            verify_audit_chain(hub.conn)


class SanitizeTest(unittest.TestCase):
    def test_sanitize_endpoint_defaults_and_validates(self) -> None:
        # commands/hub/vtuber.rs: sanitize_endpoint_defaults_and_validates
        self.assertEqual(vtuber.sanitize_endpoint(None).text, "http://127.0.0.1:12393")
        self.assertEqual(vtuber.sanitize_endpoint("").text, "http://127.0.0.1:12393")
        self.assertEqual(vtuber.sanitize_endpoint("http://localhost:8000/").text, "http://localhost:8000")
        for bad in ("ftp://bad", "https://example.com"):
            with self.subTest(url=bad), self.assertRaises(JobError):
                vtuber.sanitize_endpoint(bad)

    def test_refusal_texts_and_loopback_forms(self) -> None:
        cases = {
            "ftp://bad": vtuber.SCHEME_ERROR,
            "localhost:8000": vtuber.SCHEME_ERROR,
            "https://example.com": vtuber.LOOPBACK_ERROR,
            "http://10.0.0.1": vtuber.LOOPBACK_ERROR,
            "http://[::1]:8000": vtuber.LOOPBACK_ERROR,  # Rust: "[::1]" is not an IpAddr
            "http://localhost.:8000": vtuber.LOOPBACK_ERROR,
            "127.0.0.1:8000": vtuber.PARSE_ERROR,
            "not a url": vtuber.PARSE_ERROR,
            "http://": vtuber.PARSE_ERROR,
            "http://localhost:99999": vtuber.PARSE_ERROR,
            "http://256.0.0.1": vtuber.PARSE_ERROR,
            "http://[::1": vtuber.PARSE_ERROR,
        }
        for url, text in cases.items():
            with self.subTest(url=url), self.assertRaises(JobError) as caught:
                vtuber.sanitize_endpoint(url)
            self.assertEqual((str(caught.exception), caught.exception.status), (text, 400))
        for url, host, port in (("  HTTP://LOCALHOST:9/x/ ", "localhost", 9), ("http://127.1", "127.0.0.1", 80),
                                ("https://0x7f.0.0.1/", "127.0.0.1", 443), ("http://127.255.255.254:1", "127.255.255.254", 1),
                                ("http://2130706433", "127.0.0.1", 80)):
            with self.subTest(url=url):
                endpoint = vtuber.sanitize_endpoint(url)
                self.assertEqual((endpoint.host, endpoint.port), (host, port))
        self.assertEqual(vtuber.sanitize_endpoint("  HTTP://LOCALHOST:9/x/ ").text, "HTTP://LOCALHOST:9/x")
        self.assertEqual(vtuber.sanitize_endpoint("http://localhost:9/a b").target("/speak"), "/a%20b/speak")
        self.assertEqual(vtuber.sanitize_endpoint("http://localhost:9").target("/"), "/")


class BridgeTest(unittest.TestCase):
    def serve(self, script: list) -> ScriptedServer:
        server = ScriptedServer(script)
        self.addCleanup(server.close)
        return server

    def test_probe_counts_success_or_404_and_tries_each_path(self) -> None:
        server = self.serve([(500, ""), (404, "")])
        status = vtuber.test_vtuber_bridge(f"{server.base}/")
        self.assertEqual(status, {"available": True, "endpoint": server.base,
                                  "message": f"Connected to Open-LLM-VTuber at {server.base}"})
        self.assertEqual([r["path"] for r in server.requests], ["/health", "/"])
        server = self.serve([(503, "")])
        self.assertFalse(vtuber.test_vtuber_bridge(server.base)["available"])
        self.assertEqual([r["path"] for r in server.requests], ["/health", "/", "/web-tool"])

    def test_probe_of_an_offline_bridge(self) -> None:
        base = f"http://127.0.0.1:{closed_port()}"
        self.assertEqual(vtuber.test_vtuber_bridge(base), {
            "available": False, "endpoint": base,
            "message": f"Could not reach Open-LLM-VTuber at {base} (server offline)"})

    def test_forward_posts_the_payload_and_stops_at_the_first_success(self) -> None:
        server = self.serve([(404, ""), (200, "{}")])
        result = vtuber.forward_vtuber_speech("claude", "héllo", None, server.base)
        self.assertEqual(result, {"forwarded": True, "error": None})
        self.assertEqual([(r["method"], r["path"]) for r in server.requests], [("POST", "/speak"), ("POST", "/tts")])
        self.assertEqual(server.requests[0]["body"], '{"agent_id":"claude","character":null,"text":"héllo"}'.encode())
        self.assertEqual(server.requests[0]["headers"]["content-type"], "application/json")

    def test_forward_fails_closed(self) -> None:
        server = self.serve([(500, "")])
        result = vtuber.forward_vtuber_speech("claude", "x", "hiyori", server.base)
        self.assertEqual(result, {"forwarded": False,
                                  "error": f"Open-LLM-VTuber at {server.base} unreachable; static avatar active"})
        self.assertEqual([r["path"] for r in server.requests], ["/speak", "/tts", "/web-tool/speak"])
        self.assertEqual(json.loads(server.requests[0]["body"])["character"], "hiyori")

    def test_redirects_are_not_followed(self) -> None:
        server = self.serve([(302, "")])
        self.assertFalse(vtuber.forward_vtuber_speech("a", "b", None, server.base)["forwarded"])
        self.assertEqual(len(server.requests), 3)


class RouteTest(TempCaHome, unittest.TestCase):
    def test_hub_set_agent_animated_avatar_blocking_fails_on_nonexistent(self) -> None:
        # commands/hub/vtuber.rs: hub_set_agent_animated_avatar_blocking_fails_on_nonexistent
        with self.assertRaises(JobError) as caught:
            call(vtuber_routes.hub_set_agent_animated_avatar,
                 {"agent_id": "nonexistent_agent_xyz", "enabled": True, "character": None})
        self.assertEqual((str(caught.exception), caught.exception.status), ("not found: nonexistent_agent_xyz", 404))

    def test_set_publishes_agents_changed_and_checks_the_body(self) -> None:
        log = events.reset()
        updated = call(vtuber_routes.hub_set_agent_animated_avatar,
                       {"agent_id": "claude", "enabled": True, "character": "hiyori"})
        self.assertEqual((updated["animated_avatar"], updated["vtuber_character"]), (True, "hiyori"))
        self.assertEqual([(e["topic"], e["payload"]) for e in log.since(0)], [("hub:agents-changed", None)])
        for body, text in (({"agent_id": "claude"}, "enabled must be a boolean"),
                           ({"agent_id": "claude", "enabled": 1}, "enabled must be a boolean"),
                           ({"enabled": True}, "agent_id must be a string"),
                           ({"agent_id": "claude", "enabled": True, "character": 3}, "character must be a string or null")):
            with self.subTest(body=body), self.assertRaises(JobError) as caught:
                call(vtuber_routes.hub_set_agent_animated_avatar, body)
            self.assertEqual(str(caught.exception), text)
        self.assertEqual(len(log.since(0)), 1)

    def test_bridge_routes(self) -> None:
        with self.assertRaises(JobError) as caught:
            call(vtuber_routes.hub_test_vtuber_bridge, {"base_url": "https://example.com"})
        self.assertEqual(str(caught.exception), "V-Tuber bridge must use a loopback host")
        server = ScriptedServer([(200, "")])
        self.addCleanup(server.close)
        self.assertTrue(call(vtuber_routes.hub_test_vtuber_bridge, {"base_url": server.base})["available"])
        self.assertTrue(call(vtuber_routes.hub_forward_vtuber_speech,
                             {"agent_id": "claude", "text": "hi", "base_url": server.base})["forwarded"])
        with self.assertRaises(JobError) as caught:
            call(vtuber_routes.hub_forward_vtuber_speech, {"agent_id": "claude"})
        self.assertEqual(str(caught.exception), "text must be a string")


class VtuberOverHttpTest(ServerCase):
    def test_all_three_need_the_overseer(self) -> None:
        self.assertEqual({r.role for r in vtuber_routes.ROUTES}, {routes.OVERSEER})
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.start()
        for row in vtuber_routes.ROUTES:
            with self.subTest(path=row.path):
                self.assertEqual(self.call(row.method, row.path, {}, token=partner)[::2],
                                 (403, {"error": "overseer role required"}))

    def test_slash_ids_travel_in_the_body(self) -> None:
        self.start()
        with open_hub() as hub:
            agents.upsert_agent(hub, "cross/claude", "Claude")
        status, _, updated = self.call("PATCH", "/ca/agents/avatar/animated",
                                       {"agent_id": "cross/claude", "enabled": True, "character": None})
        self.assertEqual((status, updated["id"], updated["animated_avatar"]), (200, "cross/claude", True))
        status, _, payload = self.call("POST", "/ca/vtuber/test", {"base_url": "ftp://x"})
        self.assertEqual((status, payload), (400, {"error": "Bridge URL must begin with http:// or https://"}))


if __name__ == "__main__":
    unittest.main()
