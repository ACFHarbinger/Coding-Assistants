"""The health probe's redirects as tower-http 0.6.11 ``resolve_uri`` follows them
(P14-SERVER-FINISH 5): the ``Location`` bytes must be UTF-8, then ``Url::join`` (url 2.5.9)
resolves and percent-encodes them, and ``http::Uri`` drops the fragment. Nothing a server
sends can make ``check_endpoint_health`` raise.

The oracle is the url crate's parser (``parser.rs`` encode sets, the WHATWG path state) and
WHATWG URL examples; servers are scratch listeners on 127.0.0.1 port 0, and no test does a
DNS lookup.
"""

from __future__ import annotations

import queue
import unittest
from unittest import mock

from src.agents import endpoint_link as link
from test_endpoint_link_health import http_server, status_reply

BASE = "http://127.0.0.1:9/v1/models"


def redirect(location: bytes, status: int = 302) -> bytes:
    return b"HTTP/1.1 %d Found\r\nLocation: " % status + location + b"\r\nContent-Length: 0\r\n\r\n"


def header(text: str) -> str:
    """A Location as http.client hands it over: the UTF-8 bytes read as Latin-1."""
    return text.encode("utf-8").decode("latin-1")


class ResolveTest(unittest.TestCase):
    def test_non_ascii_spaces_and_quotes_are_percent_encoded(self) -> None:
        cases = {
            "/a b/c": "http://127.0.0.1:9/a%20b/c",
            "/café": "http://127.0.0.1:9/caf%C3%A9",
            "modèls": "http://127.0.0.1:9/v1/mod%C3%A8ls",
            '/p"<>`{}^': "http://127.0.0.1:9/p%22%3C%3E%60%7B%7D%5E",
            "/p?q=é x'y\"<>`{}": "http://127.0.0.1:9/p?q=%C3%A9%20x%27y%22%3C%3E`{}",
            "/keep/%41%zz|[]": "http://127.0.0.1:9/keep/%41%zz|[]",
            "/emoji/\U0001f600": "http://127.0.0.1:9/emoji/%F0%9F%98%80",
        }
        for location, want in cases.items():
            with self.subTest(location):
                self.assertEqual(link._resolve(BASE, header(location)), want)

    def test_whatwg_preprocessing_and_dot_segments(self) -> None:
        cases = {
            "  /x\t/y\n  ": "http://127.0.0.1:9/x/y",
            "\\x\\y?a\\b": "http://127.0.0.1:9/x/y?a\\b",  # a backslash is a slash before the query only
            "/a/./b/../c": "http://127.0.0.1:9/a/c",
            "/a/%2e%2E/b": "http://127.0.0.1:9/b",
            "/a/b/..": "http://127.0.0.1:9/a/",
            "../..": "http://127.0.0.1:9/",
            "?": "http://127.0.0.1:9/v1/models?",
            "#frag": "http://127.0.0.1:9/v1/models",
            "/p#a b": "http://127.0.0.1:9/p",
            "http://EXAMPLE.com:80/a": "http://example.com/a",
            "https://example.com:443": "https://example.com/",
            "https://example.com:8443/x": "https://example.com:8443/x",
            "//other:8080/x": "http://other:8080/x",
            "http://[::1]:80/a": "http://[::1]/a",
            "http://bücher.example/x": "http://xn--bcher-kva.example/x",
            "http://EX%41MPLE.com/": "http://example.com/",
        }
        for location, want in cases.items():
            with self.subTest(location):
                self.assertEqual(link._resolve(BASE, header(location)), want)

    def test_what_does_not_resolve_is_none(self) -> None:
        for location in ("http://", "http://:80/x", "http://a b/", "http://exa<mple.com/",
                         "http://" + "a" * 64 + "é.example/", "http://127.0.0.1:99999/",
                         "/" + "a" * 65534):  # past http::Uri's MAX_LEN for the path and query
            with self.subTest(location):
                self.assertIsNone(link._resolve(BASE, header(location)))

    def test_a_location_that_is_not_utf8_is_none(self) -> None:
        self.assertIsNone(link._resolve(BASE, b"/caf\xe9".decode("latin-1")))
        self.assertIsNone(link._resolve(BASE, b"/\xc3".decode("latin-1")))

    def test_other_schemes_are_left_for_the_scheme_check(self) -> None:
        self.assertEqual(link._resolve(BASE, "ftp://example.invalid/x"), "ftp://example.invalid/x")

    def test_models_url_puts_a_non_ascii_host_in_ascii(self) -> None:
        self.assertEqual(link.models_url("http://bücher.example/v1"), "http://xn--bcher-kva.example/v1/models")


class ProbeTest(unittest.TestCase):
    def follow(self, location: bytes) -> tuple[dict, list[str]]:
        url, seen, listener = http_server([redirect(location), status_reply(200)])
        self.addCleanup(listener.close)
        port = listener.getsockname()[1]
        health = link.check_endpoint_health(url, "connected")
        heads = [seen.get(timeout=2)]
        try:
            heads.append(seen.get(timeout=0.5))
        except queue.Empty:
            pass
        return health, [h.split("\r\n", 1)[0] for h in heads], port

    def test_a_location_with_a_space_is_followed_encoded(self) -> None:
        health, lines, _ = self.follow(b"/v1/mo dels")
        self.assertEqual(health["kind"], link.REACHABLE)
        self.assertEqual(lines, ["GET /v1/models HTTP/1.1", "GET /v1/mo%20dels HTTP/1.1"])

    def test_a_utf8_location_is_followed_encoded(self) -> None:
        health, lines, _ = self.follow("/v1/modèls?q=é".encode("utf-8"))
        self.assertEqual(health["kind"], link.REACHABLE)
        self.assertEqual(lines[1], "GET /v1/mod%C3%A8ls?q=%C3%A9 HTTP/1.1")

    def test_a_location_that_is_not_utf8_hands_back_the_redirect(self) -> None:
        health, lines, _ = self.follow(b"/v1/mod\xe8ls")
        self.assertEqual(health, link.health(link.UNEXPECTED, 302, "Reachable, but the server returned HTTP 302."))
        self.assertEqual(len(lines), 1)

    def test_a_host_idna_refuses_hands_back_the_redirect(self) -> None:
        health, lines, _ = self.follow(("http://" + "a" * 64 + "é.example/").encode("utf-8"))
        self.assertEqual((health["kind"], health["status"]), (link.UNEXPECTED, 302))
        self.assertEqual(len(lines), 1)

    def test_nothing_escapes_the_probe(self) -> None:
        for error in (UnicodeEncodeError("ascii", "é", 0, 1, "no"), ValueError("bad"), UnicodeError("idna")):
            with self.subTest(type(error).__name__):
                with mock.patch.object(link, "_get_status", side_effect=error):
                    self.assertEqual(link.check_endpoint_health("http://127.0.0.1:9/v1", "connected"),
                                     link.unreachable("could not reach the endpoint"))


if __name__ == "__main__":
    unittest.main()
