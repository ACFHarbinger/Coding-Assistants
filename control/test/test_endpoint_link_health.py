"""Attached OpenAI-compatible endpoints: the link, the LLM client seam and the health probe.

Ports the tests of ``src-tauri/src/client/endpoint_link.rs`` and ``endpoint_health.rs`` (each
test names its source). Fake HTTP servers bind 127.0.0.1 port 0.
"""

from __future__ import annotations

import queue
import socket
import threading
import time
import unittest
from unittest import mock

from src.agents import endpoint_link as link
from src.agents.listeners import sockets
from src.agents.llm import llm
from src.agents.secret.endpoint_url import ENDPOINT_URL_ERROR
from src.shared.errors import JobError
from test_secret_support import SecretEnv, needs_worker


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
