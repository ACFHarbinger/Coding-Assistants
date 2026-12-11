"""Attached OpenAI-compatible endpoints: the link, the LLM client seam and the health probe.

Ports the tests of ``src-tauri/src/client/endpoint_link.rs`` and ``endpoint_health.rs`` (each
test names its source). Fake HTTP servers bind 127.0.0.1 port 0.
"""

from __future__ import annotations

import os
import queue
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from src.agents import endpoint_link as link
from src.agents.listeners import sockets
from src.agents.llm import llm
from src.agents.secret.endpoint_url import ENDPOINT_URL_ERROR
from src.shared.errors import JobError
from test_llm_support import LlmEnv, chunk, json_response, sse_response
from test_secret_support import SecretEnv, needs_worker

CONTROL = Path(__file__).resolve().parents[1]


def serve_replies(listener: socket.socket, replies: list[bytes], seen: queue.Queue) -> None:
    """Answer one connection per reply on a thread, recording each request head."""
    listener.settimeout(10)

    def run() -> None:
        for reply in replies:
            try:
                conn, _ = listener.accept()
            except OSError:
                return
            with conn:
                conn.settimeout(2)
                raw = b""
                while b"\r\n\r\n" not in raw:
                    chunk = conn.recv(1024)
                    if not chunk:
                        break
                    raw += chunk
                seen.put(raw.decode("utf-8", "replace"))
                conn.sendall(reply)

    threading.Thread(target=run, daemon=True).start()


def http_server(replies: list[bytes]) -> tuple[str, queue.Queue, socket.socket]:
    listener = sockets.listen("127.0.0.1", 0)
    seen: queue.Queue = queue.Queue()
    serve_replies(listener, replies, seen)
    return f"http://127.0.0.1:{listener.getsockname()[1]}/v1", seen, listener


def status_reply(status: int) -> bytes:
    return f"HTTP/1.1 {status} STATUS\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".encode()


def closed_port() -> int:
    sock = sockets.listen("127.0.0.1", 0)
    port = sock.getsockname()[1]
    sock.close()
    return port


class LinkTest(unittest.TestCase):
    def test_connect_allows_local_http_and_rejects_other_schemes(self) -> None:
        # endpoint_link.rs connect_allows_local_http_and_rejects_other_schemes
        connected = link.connect_endpoint("  http://127.0.0.1:1234/v1  ")
        self.assertEqual(connected, {"endpoint": "http://127.0.0.1:1234/v1", "state": "connected",
                                     "owns_process": False})
        link.connect_endpoint("http://[::1]:8080/v1")
        link.connect_endpoint("https://example.com/v1")
        for raw in ("file:///tmp/model", "javascript:alert(1)", "http://user:secret@127.0.0.1/v1", "http://", ""):
            with self.subTest(raw=raw):
                with self.assertRaises(JobError) as caught:
                    link.connect_endpoint(raw)
                self.assertEqual(str(caught.exception), ENDPOINT_URL_ERROR)
                self.assertNotIn("secret", str(caught.exception))

    def test_disconnect_keeps_the_endpoint_and_owns_no_process(self) -> None:
        # endpoint_link.rs disconnect_keeps_the_endpoint_and_owns_no_process
        self.assertEqual(link.disconnect_endpoint("  http://127.0.0.1:1234/v1 "),
                         {"endpoint": "http://127.0.0.1:1234/v1", "state": "disconnected", "owns_process": False})

    def test_route_uses_http_only_while_connected(self) -> None:
        # endpoint_link.rs route_uses_http_only_while_connected
        self.assertEqual(link.attached_endpoint(" http://127.0.0.1:9/v1 ", "connected"), "http://127.0.0.1:9/v1")
        with self.assertRaises(JobError) as caught:
            link.attached_endpoint("http://127.0.0.1:9/v1", "disconnected")
        self.assertEqual(str(caught.exception), link.DISCONNECTED_ENDPOINT)
        self.assertIsNone(link.attached_endpoint(None, "connected"))
        self.assertIsNone(link.attached_endpoint("   ", "disconnected"))
        with self.assertRaises(JobError) as caught:
            link.attached_endpoint("file:///tmp/x", "connected")
        self.assertEqual(str(caught.exception), ENDPOINT_URL_ERROR)


class SeamTest(unittest.TestCase):
    def setUp(self) -> None:
        self.previous = llm.set_attached_endpoint(None)
        self.addCleanup(llm.set_attached_endpoint, self.previous)

    def test_install_wires_the_llm_client_and_returns_the_old_seam(self) -> None:
        old = link.install()
        self.assertIs(llm._attached_endpoint, link.attached_endpoint)
        self.assertIsNot(old, link.attached_endpoint)
        llm.set_attached_endpoint(old)

    def test_disconnected_role_errors_before_any_provider_spawn(self) -> None:
        # endpoint_link.rs disconnected_role_errors_before_any_provider_spawn: the seam the LLM
        # client consults refuses a disconnected or invalid endpoint with Rust's texts.
        link.install()
        for state, endpoint, text in (("disconnected", "http://127.0.0.1:9/v1", link.DISCONNECTED_ENDPOINT),
                                      ("connected", "ftp://x/v1", ENDPOINT_URL_ERROR)):
            with self.assertRaises(JobError) as caught:
                llm._attached_endpoint(endpoint, state)
            self.assertEqual(str(caught.exception), text)


class ClientThroughSeamTest(LlmEnv):
    """``LLMClient.chat_completion`` with the real seam installed (P11's tests use a double)."""

    def setUp(self) -> None:
        super().setUp()
        previous = link.install()
        self.addCleanup(llm.set_attached_endpoint, previous)
        self.client = llm.LLMClient.new()
        self.work = self.root / "work"
        self.work.mkdir()

    def chat(self, provider: str, endpoint: str | None, state: str = "connected") -> str:
        cfg = llm.ModelConfig(provider=provider, model="m", endpoint=endpoint, endpoint_state=state)
        return self.client.chat_completion(cfg, "hello", str(self.work), self.publish, "Developer", None, None)

    def test_disconnected_role_errors_before_any_provider_spawn(self) -> None:
        # endpoint_link.rs disconnected_role_errors_before_any_provider_spawn
        marker = self.root / "spawned"
        self.fake_cli("ollama", f": > {marker}\n")
        with self.assertRaises(JobError) as caught:
            self.chat("ollama", "http://127.0.0.1:9/v1", "disconnected")
        self.assertEqual(str(caught.exception), link.DISCONNECTED_ENDPOINT)
        self.assertFalse(marker.exists())

    def test_disconnected_openrouter_and_grok_bot_do_not_dispatch(self) -> None:
        # endpoint_link.rs disconnected_openrouter_and_grok_bot_do_not_dispatch
        os.environ.update({"OPENROUTER_API_KEY": "k", "GROK_BOT_API_KEY": "k"})
        server = self.serve([json_response("200 OK", {})])
        for provider in ("openrouter", "grok-bot", "grok_bot"):
            with self.subTest(provider=provider):
                with self.assertRaises(JobError) as caught:
                    self.chat(provider, server.base, "disconnected")
                self.assertEqual(str(caught.exception), link.DISCONNECTED_ENDPOINT)
                with self.assertRaises(JobError) as caught:
                    self.chat(provider, "file:///tmp/model")
                self.assertEqual(str(caught.exception), ENDPOINT_URL_ERROR)
        self.assertFalse(server.accepted.is_set())

    def test_missing_state_stays_connected_for_saved_roles(self) -> None:
        # endpoint_link.rs missing_state_stays_connected_for_saved_roles: a saved role with no
        # endpoint_state sends its call to the endpoint.
        server = self.serve([sse_response([chunk("o"), chunk("k"), "[DONE]"])])
        cfg = llm.ModelConfig.from_json({"provider": "ollama", "model": "llama3", "endpoint": server.base})
        self.assertEqual(cfg.endpoint_state, "connected")
        text = self.client.chat_completion(cfg, "hello", str(self.work), self.publish, "Developer", None, None)
        self.assertEqual(text, "ok")
        self.assertTrue(server.accepted.is_set())


class FreshControlTest(unittest.TestCase):
    """What a fresh ``serve`` leaves in the LLM client's attached-endpoint seam, run once in a
    child process with a temp CA home."""

    done: subprocess.CompletedProcess | None = None

    @classmethod
    def fresh_serve(cls) -> subprocess.CompletedProcess:
        if cls.done is None:
            script = ("from src.agents.llm import llm\n"
                      "print(llm._attached_endpoint.__name__)\n"
                      "from src.server.serving import serve\n"
                      "server = serve('127.0.0.1', 0)\n"
                      "print(llm._attached_endpoint.__name__)\n"
                      "server.shutdown(); server.server_close()\n")
            with tempfile.TemporaryDirectory(prefix="ca-p14-test-") as tmp:
                env = {"PATH": "/usr/bin:/bin", "PYTHONPATH": str(CONTROL), "CA_HOME": str(Path(tmp) / "ca"),
                       "HOME": tmp, "XDG_CONFIG_HOME": str(Path(tmp) / "xdg"), "CA_SECRET_BACKEND": "file"}
                cls.done = subprocess.run([sys.executable, "-c", script], cwd=CONTROL, env=env,
                                          capture_output=True, text=True, timeout=60)
        return cls.done

    def test_a_fresh_serve_starts_and_leaves_a_known_seam(self) -> None:
        done = self.fresh_serve()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stderr, "")

    def test_a_fresh_serve_wires_the_attached_endpoint_seam(self) -> None:
        # P14-SERVER-FINISH: endpoint_link.install is a lifecycle start hook, so a role with a
        # saved connected endpoint works after a restart without a /ca/endpoint call first.
        self.assertEqual(self.fresh_serve().stdout.split(),
                         ["_attached_endpoint_not_ported", "attached_endpoint"])

    def test_a_saved_connected_role_chats_after_a_fresh_serve(self) -> None:
        # The whole path, not the seam by hand: a role saved with a connected endpoint and no
        # /ca/endpoint call sends its chat completion to that endpoint once control serves.
        script = ("import json\n"
                  "from src.agents.llm import llm\n"
                  "from src.server.serving import serve\n"
                  "from test_llm_support import ScriptedServer, chunk, sse_response\n"
                  "fake = ScriptedServer([sse_response([chunk('o'), chunk('k'), '[DONE]'])])\n"
                  "cfg = llm.ModelConfig.from_json({'provider': 'ollama', 'model': 'm', 'endpoint': fake.base})\n"
                  "server = serve('127.0.0.1', 0)\n"
                  "try:\n"
                  "    text = llm.LLMClient.new().chat_completion(cfg, 'hello', None, lambda t, p: None,\n"
                  "                                               'Developer', None, None)\n"
                  "finally:\n"
                  "    server.shutdown(); server.server_close(); fake.close()\n"
                  "print(json.dumps([text, len(fake.requests)]))\n")
        with tempfile.TemporaryDirectory(prefix="ca-p14-test-") as tmp:
            env = {"PATH": str(Path(tmp) / "bin"), "PYTHONPATH": f"{CONTROL}:{CONTROL / 'test'}",
                   "CA_HOME": str(Path(tmp) / "ca"), "HOME": tmp, "XDG_CONFIG_HOME": str(Path(tmp) / "xdg"),
                   "CA_SECRET_BACKEND": "file"}
            done = subprocess.run([sys.executable, "-c", script], cwd=CONTROL, env=env,
                                  capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.strip(), '["ok", 1]')


class HealthTest(SecretEnv):
    def test_models_url_appends_models_and_drops_query_secrets(self) -> None:
        # endpoint_health.rs models_url_appends_models_and_drops_query_secrets
        self.assertEqual(link.models_url("http://127.0.0.1:1234/v1"), "http://127.0.0.1:1234/v1/models")
        self.assertEqual(link.models_url("http://127.0.0.1:1234/v1/"), "http://127.0.0.1:1234/v1/models")
        stripped = link.models_url("http://127.0.0.1:1234/v1?api_key=sekret")
        self.assertEqual(stripped, "http://127.0.0.1:1234/v1/models")
        self.assertEqual(link.models_url("https://u:p@Example.com:443/#frag"), "https://example.com/models")
        self.assertEqual(link.models_url("http://[::1]:80/a b"), "http://[::1]/a%20b/models")

    def test_status_classifier_separates_success_auth_and_unexpected(self) -> None:
        # endpoint_health.rs status_classifier_separates_success_auth_and_unexpected
        self.assertEqual(link.classify_status(200)["kind"], link.REACHABLE)
        self.assertEqual(link.classify_status(204)["kind"], link.REACHABLE)
        self.assertEqual(link.classify_status(401)["kind"], link.AUTHENTICATION_REQUIRED)
        self.assertEqual(link.classify_status(403)["kind"], link.AUTHENTICATION_REQUIRED)
        self.assertEqual(link.classify_status(503), {"kind": "unexpected", "status": 503,
                                                     "message": "Reachable, but the server returned HTTP 503."})

    def test_transport_classifier_uses_static_phrases_only(self) -> None:
        # endpoint_health.rs transport_classifier_uses_static_phrases_only
        refused = link.classify_transport_detail(False, "connection refused (os error 111)")
        self.assertEqual(refused, {"kind": "unreachable", "status": None, "message": "Unreachable. connection refused."})
        self.assertIn("timed out", link.classify_transport_detail(True, "http://secret.example/v1")["message"])
        self.assertIn("DNS lookup failed",
                      link.classify_transport_detail(False, "dns lookup failed: no such host")["message"])
        leaked = link.classify_transport_detail(
            False, "error for url (http://user:secret@127.0.0.1/v1?api_key=sekret): connection refused")["message"]
        for word in ("secret", "sekret", "http"):
            self.assertNotIn(word, leaked)

    def test_disconnected_or_invalid_does_not_open_a_socket(self) -> None:
        # endpoint_health.rs disconnected_or_invalid_does_not_open_a_socket
        listener = sockets.listen("127.0.0.1", 0)
        self.addCleanup(listener.close)
        listener.setblocking(False)
        url = f"http://127.0.0.1:{listener.getsockname()[1]}/v1"
        started = time.monotonic()
        disconnected = link.check_endpoint_health(url, "disconnected")
        self.assertLess(time.monotonic() - started, 0.5)
        self.assertEqual(disconnected["kind"], link.NOT_PROBED)
        self.assertIn("Disconnected", disconnected["message"])
        invalid = link.check_endpoint_health("file:///tmp/model", "connected")
        self.assertEqual((invalid["kind"], invalid["message"]), (link.NOT_PROBED, ENDPOINT_URL_ERROR))
        self.assertEqual(link.check_endpoint_health("  ", "connected")["kind"], link.NOT_PROBED)
        with self.assertRaises(BlockingIOError):
            listener.accept()

    def test_loopback_classifies_success_auth_and_unexpected(self) -> None:
        # endpoint_health.rs loopback_classifies_success_auth_and_unexpected
        for status, kind in ((200, link.REACHABLE), (401, link.AUTHENTICATION_REQUIRED),
                             (403, link.AUTHENTICATION_REQUIRED), (404, link.UNEXPECTED)):
            with self.subTest(status=status):
                url, seen, listener = http_server([status_reply(status)])
                self.addCleanup(listener.close)
                health = link.check_endpoint_health(url, "connected")
                self.assertEqual((health["kind"], health["status"]), (kind, status))
                request = seen.get(timeout=2).lower()
                self.assertTrue(request.startswith("get /v1/models http/1.1"), request)
                for word in ("authorization", "api-key", "bearer"):
                    self.assertNotIn(word, request)
                if kind == link.UNEXPECTED:
                    self.assertIn(str(status), health["message"])

    def test_connection_refused_is_unreachable(self) -> None:
        # endpoint_health.rs connection_refused_is_unreachable
        url = f"http://127.0.0.1:{closed_port()}/v1"
        health = link.check_endpoint_health(url, "connected")
        self.assertEqual(health["kind"], link.UNREACHABLE)
        self.assertIn("connection refused", health["message"])
        self.assertNotIn(url, health["message"])

    def test_stalled_peer_times_out(self) -> None:
        # endpoint_health.rs stalled_peer_times_out
        listener = sockets.listen("127.0.0.1", 0)
        self.addCleanup(listener.close)
        url = f"http://127.0.0.1:{listener.getsockname()[1]}/v1"
        started = time.monotonic()
        health = link.check_endpoint_health(url, "connected", timeout=0.2)
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(health["kind"], link.UNREACHABLE)
        self.assertIn("timed out", health["message"])

    def test_redirects_are_followed_twice_and_the_key_stays_home(self) -> None:
        # reqwest's Policy::limited(2), and it drops Authorization when the host changes.
        other_url, other_seen, other = http_server([status_reply(200)])
        self.addCleanup(other.close)
        hop = f"HTTP/1.1 302 Found\r\nLocation: {other_url}/models\r\nContent-Length: 0\r\n\r\n".encode()
        url, seen, listener = http_server([hop])
        self.addCleanup(listener.close)
        with mock.patch.object(link, "http_api_key", lambda _flag, _endpoint: _Secret("k-123")):
            health = link.check_endpoint_health(url.replace("127.0.0.1", "localhost"), "connected")
        self.assertEqual(health["kind"], link.REACHABLE)
        self.assertIn("authorization: bearer k-123", seen.get(timeout=2).lower())
        self.assertNotIn("authorization", other_seen.get(timeout=2).lower())

    def test_hop_key_is_reqwests_scheme_host_and_known_default_port(self) -> None:
        # reqwest 0.13 redirect.rs remove_sensitive_headers: host_str, port_or_known_default
        # and scheme (test_remove_sensitive_headers_on_scheme_downgrade_same_host_port).
        from urllib.parse import urlsplit

        key = lambda url: link._hop_key(urlsplit(url))  # noqa: E731
        self.assertEqual(key("http://h:80/v1"), key("http://H/models"))
        self.assertEqual(key("https://h/v1"), key("https://h:443/x"))
        self.assertNotEqual(key("https://h:8443/a"), key("http://h:8443/a"))
        self.assertNotEqual(key("http://h/a"), key("http://h:8080/a"))
        self.assertNotEqual(key("http://localhost/a"), key("http://127.0.0.1/a"))

    def test_the_key_follows_a_same_host_hop_and_stays_dropped_after_a_cross_host_one(self) -> None:
        # reqwest keeps Authorization across a hop to the same host and port (whatever the case
        # of the host), and removes it from the request for good once a hop leaves.
        home = sockets.listen("127.0.0.1", 0)
        self.addCleanup(home.close)
        port = home.getsockname()[1]
        same = f"HTTP/1.1 302 Found\r\nLocation: http://LOCALHOST:{port}/v1/models\r\nContent-Length: 0\r\n\r\n"
        home_seen: queue.Queue = queue.Queue()
        serve_replies(home, [same.encode(), status_reply(200)], home_seen)
        with mock.patch.object(link, "http_api_key", lambda _flag, _endpoint: _Secret("k-123")):
            health = link.check_endpoint_health(f"http://localhost:{port}/v1", "connected")
        self.assertEqual(health["kind"], link.REACHABLE)
        for _ in range(2):
            self.assertIn("authorization: bearer k-123", home_seen.get(timeout=2).lower())

        back = sockets.listen("127.0.0.1", 0)
        self.addCleanup(back.close)
        back_port = back.getsockname()[1]
        away = sockets.listen("127.0.0.1", 0)
        self.addCleanup(away.close)
        away_port = away.getsockname()[1]
        to_away = f"HTTP/1.1 302 Found\r\nLocation: http://127.0.0.1:{away_port}/x\r\nContent-Length: 0\r\n\r\n"
        to_home = f"HTTP/1.1 302 Found\r\nLocation: http://localhost:{back_port}/y\r\nContent-Length: 0\r\n\r\n"
        back_seen: queue.Queue = queue.Queue()
        away_seen: queue.Queue = queue.Queue()
        serve_replies(back, [to_away.encode(), status_reply(200)], back_seen)
        serve_replies(away, [to_home.encode()], away_seen)
        with mock.patch.object(link, "http_api_key", lambda _flag, _endpoint: _Secret("k-123")):
            health = link.check_endpoint_health(f"http://localhost:{back_port}/v1", "connected")
        self.assertEqual(health["kind"], link.REACHABLE)
        self.assertIn("authorization: bearer k-123", back_seen.get(timeout=2).lower())
        self.assertNotIn("authorization", away_seen.get(timeout=2).lower())
        self.assertNotIn("authorization", back_seen.get(timeout=2).lower())  # back home: still dropped

    def test_a_third_redirect_is_reported_as_a_redirect(self) -> None:
        listener = sockets.listen("127.0.0.1", 0)
        self.addCleanup(listener.close)
        port = listener.getsockname()[1]
        url = f"http://127.0.0.1:{port}/v1"
        hop = f"HTTP/1.1 302 Found\r\nLocation: {url}/models\r\nContent-Length: 0\r\n\r\n".encode()
        serve_replies(listener, [hop] * 3, queue.Queue())
        self.assertEqual(link.check_endpoint_health(url, "connected"), link.REDIRECT_HEALTH)
        self.assertEqual(link.REDIRECT_HEALTH["message"], "Reachable, but the server returned an HTTP redirect.")


    def test_an_unusable_location_is_answered_as_the_redirect_status(self) -> None:
        hop = b"HTTP/1.1 302 Found\r\nLocation: http://127.0.0.1:99999/x\r\nContent-Length: 0\r\n\r\n"
        url, _seen, listener = http_server([hop])
        self.addCleanup(listener.close)
        health = link.check_endpoint_health(url, "connected")
        self.assertEqual((health["kind"], health["status"]), (link.UNEXPECTED, 302))

    def test_a_location_without_a_host_is_answered_as_the_redirect_status(self) -> None:
        # Fix round 2. tower-http 0.6.11 resolve_uri uses Url::join, which refuses an http URL
        # with an empty host, so the 302 comes back; urljoin kept the base and fetched it again.
        for location in ("http://", "https://", "http://:80/x"):
            with self.subTest(location):
                hop = f"HTTP/1.1 302 Found\r\nLocation: {location}\r\nContent-Length: 0\r\n\r\n".encode()
                url, seen, listener = http_server([hop, status_reply(200)])
                self.addCleanup(listener.close)
                health = link.check_endpoint_health(url, "connected")
                self.assertEqual(health, link.health(link.UNEXPECTED, 302, "Reachable, but the server returned HTTP 302."))
                seen.get(timeout=2)
                self.assertTrue(seen.empty())  # exactly one request

    def test_an_unresolvable_location_on_the_last_hop_is_the_status_not_a_redirect(self) -> None:
        # tower-http resolves Location before the policy counts the redirect.
        listener = sockets.listen("127.0.0.1", 0)
        self.addCleanup(listener.close)
        url = f"http://127.0.0.1:{listener.getsockname()[1]}/v1"
        hop = f"HTTP/1.1 302 Found\r\nLocation: {url}/models\r\nContent-Length: 0\r\n\r\n".encode()
        last = b"HTTP/1.1 307 Temporary Redirect\r\nLocation: http://\r\nContent-Length: 0\r\n\r\n"
        serve_replies(listener, [hop, hop, last], queue.Queue())
        health = link.check_endpoint_health(url, "connected")
        self.assertEqual((health["kind"], health["status"]), (link.UNEXPECTED, 307))

    def test_a_redirect_to_another_scheme_is_a_builder_error(self) -> None:
        # Fix round 2. reqwest 0.13.4 redirect.rs TowerRedirectPolicy: a non-http(s) next URL is
        # error::url_bad_scheme (Kind::Builder), so not is_redirect(): classify_transport_detail
        # searches "builder error for url (<next>) URL scheme is not allowed".
        cases = {
            "ftp://example.invalid/x": "Unreachable. could not reach the endpoint.",
            "mailto:a@b": "Unreachable. could not reach the endpoint.",
            "ftp://dns.example.invalid/x": "Unreachable. DNS lookup failed.",
        }
        for location, message in cases.items():
            with self.subTest(location):
                hop = f"HTTP/1.1 302 Found\r\nLocation: {location}\r\nContent-Length: 0\r\n\r\n".encode()
                url, seen, listener = http_server([hop])
                self.addCleanup(listener.close)
                self.assertEqual(link.check_endpoint_health(url, "connected"), link.health(link.UNREACHABLE, None, message))
                seen.get(timeout=2)

    def test_a_third_redirect_to_another_scheme_is_still_a_redirect(self) -> None:
        # The policy counts before it checks the scheme.
        listener = sockets.listen("127.0.0.1", 0)
        self.addCleanup(listener.close)
        url = f"http://127.0.0.1:{listener.getsockname()[1]}/v1"
        hop = f"HTTP/1.1 302 Found\r\nLocation: {url}/models\r\nContent-Length: 0\r\n\r\n".encode()
        last = b"HTTP/1.1 302 Found\r\nLocation: ftp://example.invalid/x\r\nContent-Length: 0\r\n\r\n"
        serve_replies(listener, [hop, hop, last], queue.Queue())
        self.assertEqual(link.check_endpoint_health(url, "connected"), link.REDIRECT_HEALTH)


class _Secret:
    def __init__(self, value: str) -> None:
        self._value = value

    def expose(self) -> str:
        return self._value


@needs_worker  # the saved key goes to the file vault, which the keyring worker encrypts
class SavedKeyTest(SecretEnv):
    def test_saved_key_is_sent_as_bearer_and_omitted_from_the_result(self) -> None:
        # endpoint_health.rs saved_key_is_sent_as_bearer_and_omitted_from_the_result
        from src.agents.secret import endpoint

        url, seen, listener = http_server([status_reply(200)])
        self.addCleanup(listener.close)
        key = "endpoint-bearer-token"
        endpoint.save_endpoint_api_key(url, key)
        health = link.check_endpoint_health(url, "connected")
        self.assertIn("authorization: bearer endpoint-bearer-token", seen.get(timeout=2).lower())
        self.assertEqual(health["kind"], link.REACHABLE)
        self.assertNotIn(key, health["message"])


if __name__ == "__main__":
    unittest.main()
