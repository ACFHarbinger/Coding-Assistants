"""``llm._wire`` against things reqwest handles for the Rust code: IPv6 literal hosts with no port,
the TLS context ``HTTPSConnection`` is given (Python 3.11 reads it), and a whole TLS session with
a trusted and an untrusted certificate. Name lookups are redirected to 127.0.0.1; nothing leaves
loopback."""

from __future__ import annotations

import http.client
import shutil
import socket
import ssl
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents.llm import _wire, muse_http
from src.agents.llm.http.complete import chat, chat_stream
from src.agents.llm.http.error import DirectHttpError
from src.agents.llm.http.gateway import chat_with_fallback
from src.shared.errors import JobError
from test_llm_support import LlmEnv, ScriptedServer, json_response, read_request, sse_response, chunk

KEY = "presence-flag-not-a-secret"
OK_JSON = ('{"id":"chatcmpl-1","object":"chat.completion","created":1,"model":"gpt-4o","choices":'
           '[{"index":0,"message":{"role":"assistant","content":"over tls"},"finish_reason":"stop"}]}')


class Ipv6Test(LlmEnv):
    """An IPv6 literal with no port goes to port 80/443 of that address, as reqwest does, and a
    last group that is not decimal (``::a``) is not taken for a port."""

    def redirect(self, port: int) -> list[tuple[str, int]]:
        """Record each lookup and answer it with 127.0.0.1:``port``."""
        real = socket.getaddrinfo
        seen: list[tuple[str, int]] = []

        def lookup(host, wanted, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
            seen.append((host, wanted))
            return real("127.0.0.1", port, *args, **kwargs)

        patcher = mock.patch("socket.getaddrinfo", side_effect=lookup)
        patcher.start()
        self.addCleanup(patcher.stop)
        return seen

    def test_loopback_literal_without_a_port_uses_port_80_and_a_bracketed_host(self) -> None:
        server = self.serve([json_response("200 OK", OK_JSON)])
        seen = self.redirect(server.port)
        result = chat("http://[::1]/v1", KEY, "m", "hi", 5)
        self.assertEqual(result.text, "over tls")
        self.assertEqual(seen, [("::1", 80)])
        head = server.requests[0].head.split("\r\n")
        self.assertEqual(head[0], "POST /v1/chat/completions HTTP/1.1")
        self.assertIn("Host: [::1]", head)

    def test_explicit_port_is_kept(self) -> None:
        server = self.serve([json_response("200 OK", OK_JSON)])
        seen = self.redirect(server.port)
        chat("http://[::1]:8099/v1", KEY, "m", "hi", 5)
        self.assertEqual(seen, [("::1", 8099)])
        self.assertIn("Host: [::1]:8099", server.requests[0].head.split("\r\n"))

    def test_non_decimal_last_group_is_an_address_on_every_entry_point(self) -> None:
        seen = self.redirect(1)  # refused at once
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream("http://[2001:db8::a]/v1", KEY, "m", "hi", 5, None, lambda _d: None)
        self.assertEqual(ctx.exception.code(), "transport")
        self.assertEqual(seen[0], ("2001:db8::a", 80))
        seen.clear()
        with self.assertRaises(DirectHttpError) as ctx:
            chat_with_fallback("https://[fe80::abcd]/api/v1", KEY, ["m"], "hi", 5, None)
        self.assertEqual(ctx.exception.code(), "transport")
        self.assertEqual(seen[0], ("fe80::abcd", 443))
        seen.clear()
        with self.assertRaises(JobError) as ctx:
            muse_http.muse_chat_request_to("http://[::a]/v1/chat/completions", KEY, "m", "hi", 5, None)
        self.assertEqual(ctx.exception.status, 503)
        self.assertEqual(seen[0], ("::a", 80))


class BadNameTest(LlmEnv):
    def test_a_name_getaddrinfo_cannot_encode_is_a_transport_error(self) -> None:
        # An empty or overlong label makes getaddrinfo raise UnicodeError, not OSError; for
        # reqwest it is a failed lookup (a connect error), never an escape from the client.
        for url in ("http://a..b/v1", "http://" + "x" * 70 + ".invalid/v1"):
            with self.assertRaises(DirectHttpError) as ctx:
                chat(url, KEY, "m", "hi", 5)
            self.assertEqual(ctx.exception.code(), "transport")
            with self.assertRaises(DirectHttpError) as ctx:
                chat_stream(url, KEY, "m", "hi", 5, None, lambda _d: None)
            self.assertEqual(ctx.exception.code(), "transport")
            with self.assertRaises(DirectHttpError) as ctx:
                chat_with_fallback(url, KEY, ["m"], "hi", 5, None)
            self.assertEqual(ctx.exception.code(), "transport")
            with self.assertRaises(JobError) as ctx:
                muse_http.muse_chat_request_to(url, KEY, "m", "hi", 5, None)
            self.assertEqual(ctx.exception.status, 503)


class HandshakeContextTest(unittest.TestCase):
    def test_wrapper_answers_what_httpsconnection_reads(self) -> None:
        # Python 3.11's HTTPSConnection reads verify_mode and check_hostname off the context.
        context = ssl.create_default_context()
        wrapper = _wire._Handshake(None, context)  # type: ignore[arg-type]
        self.assertEqual(wrapper.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(wrapper.check_hostname)
        conn = http.client.HTTPSConnection("127.0.0.1", 443, context=wrapper)  # type: ignore[arg-type]
        conn.close()


def _make_cert(directory: Path) -> tuple[Path, Path] | None:
    """A self-signed certificate for IP 127.0.0.1, or None when openssl is missing."""
    openssl = shutil.which("openssl", path="/usr/bin:/bin:/usr/local/bin")
    if openssl is None:
        return None
    cert, key = directory / "cert.pem", directory / "key.pem"
    done = subprocess.run(
        [openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
         "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
         "-keyout", str(key), "-out", str(cert)],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    return (cert, key) if done.returncode == 0 else None


class TlsSessionTest(LlmEnv):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls._dir = tempfile.TemporaryDirectory(prefix="ca-p11-tls-")
        cls.pair = _make_cert(Path(cls._dir.name))

    @classmethod
    def tearDownClass(cls) -> None:
        cls._dir.cleanup()
        super().tearDownClass()

    def setUp(self) -> None:
        super().setUp()
        if self.pair is None:
            self.skipTest("openssl is not installed")

    def tls_reply(self, payload: bytes):  # noqa: ANN201
        cert, key = self.pair
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)

        def reply(conn: socket.socket, server: ScriptedServer) -> None:
            conn.settimeout(10)
            with context.wrap_socket(conn, server_side=True) as tls:
                seen = read_request(tls)
                if seen is not None:
                    server.requests.append(seen)
                tls.sendall(payload)
        return reply

    def trust_test_cert(self) -> None:
        real = ssl.create_default_context
        cafile = str(self.pair[0])
        patcher = mock.patch("ssl.create_default_context", side_effect=lambda *a, **k: real(cafile=cafile))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_trusted_certificate_completes_chat_and_stream(self) -> None:
        self.trust_test_cert()
        server = self.serve([self.tls_reply(json_response("200 OK", OK_JSON)),
                             self.tls_reply(sse_response([chunk("a"), chunk("b"), "[DONE]"]))])
        url = f"https://127.0.0.1:{server.port}/v1"
        self.assertEqual(chat(url, KEY, "m", "hi", 5).text, "over tls")
        deltas: list[str] = []
        self.assertEqual(chat_stream(url, KEY, "m", "hi", 5, None, deltas.append).text, "ab")
        self.assertEqual(deltas, ["a", "b"])
        self.assertIn(f"Authorization: Bearer {KEY}", server.requests[0].head.split("\r\n"))

    def test_untrusted_certificate_is_a_transport_error(self) -> None:
        # Not trusted by the default context; a TLS failure is a connect error, retried 3 times.
        server = self.serve([self.tls_reply(b"") for _ in range(4)])
        with self.assertRaises(DirectHttpError) as ctx:
            chat(f"https://127.0.0.1:{server.port}/v1", KEY, "m", "hi", 5)
        self.assertEqual(ctx.exception.code(), "transport")
        self.assertEqual(server.requests, [])


if __name__ == "__main__":
    unittest.main()
