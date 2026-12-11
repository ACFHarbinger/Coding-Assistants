"""The health probe's redirects as tower-http 0.6.11 ``resolve_uri`` follows them
(P14-SERVER-FINISH 5): the ``Location`` bytes must be UTF-8, then ``Url::join`` (url 2.5.9)
resolves and percent-encodes them, and ``http::Uri`` drops the fragment. Nothing a server
sends can make ``check_endpoint_health`` raise.

No Rust golden exists for redirects: the oracle is the crate sources (url 2.5.9 ``parser.rs``
and ``host.rs``, http 1.5.0 ``uri/mod.rs`` and ``uri/authority.rs``) and WHATWG URL examples.
Servers are scratch listeners on 127.0.0.1 port 0, and no test does a DNS lookup. Tests that
reach ``check_endpoint_health`` run in ``SecretEnv`` (a temp CA_HOME and the file backend), as
the probe looks up a key saved for the address.
"""

from __future__ import annotations

import queue
import unittest
from unittest import mock

from src.agents import endpoint_link as link
from src.agents import url_join
from src.agents.listeners import sockets
from src.agents.secret.endpoint_url import ENDPOINT_URL_ERROR, validate_openai_compatible_endpoint
from src.shared.errors import JobError
from test_endpoint_link_health import http_server, serve_replies, status_reply
from test_secret_support import SecretEnv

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
                         "http://a\u200eb.example/", "http://127.0.0.1:99999/", "http://h:8x/",
                         "http://u@/x",
                         # url 2.5.9 differs from WHATWG here: tests/expected_failures.txt lists
                         # "///test" against an http base (EmptyHost, not http://test/).
                         "///foo/x", "////foo/x"):
            with self.subTest(location):
                self.assertIsNone(link._resolve(BASE, header(location)))

    def test_a_special_scheme_takes_url_joins_authority_path(self) -> None:
        # parser.rs parse_with_scheme: another scheme, or two or more slashes, goes to
        # after_double_slash with every leading slash skipped; parse_relative hands on what
        # follows a literal "//" (so "///x" has an empty host) but skips any other mix.
        cases = {
            "https:foo": "https://foo/",
            "https:/foo": "https://foo/",
            "http:///foo/x": "http://foo/x",
            "http:\\\\foo/x": "http://foo/x",
            "http:foo": "http://127.0.0.1:9/v1/foo",
            "http:/foo": "http://127.0.0.1:9/foo",
            "http:": "http://127.0.0.1:9/v1/models",
            "/\\/foo/x": "http://foo/x",
            "\\\\foo/x": "http://foo/x",
            "//foo/x": "http://foo/x",
            "ws://h:80/x": "ws://h/x",
        }
        for location, want in cases.items():
            with self.subTest(location):
                self.assertEqual(link._resolve(BASE, header(location)), want)

    def test_hosts_parse_as_url_host_rs_does(self) -> None:
        # host.rs parse_cow: a host that ends in a number is IPv4 or nothing; brackets hold
        # an IPv6 address written back compressed, never a zone or an IPvFuture.
        cases = {
            "http://0x7f.1/x": "http://127.0.0.1/x",
            "http://2130706433/": "http://127.0.0.1/",
            "http://0177.0.0.01/": "http://127.0.0.1/",
            "http://127.1./": "http://127.0.0.1/",
            "http://[0:0:0:0:0:0:0:1]/": "http://[::1]/",
            "http://[1:0:0:2:0:0:0:3]/": "http://[1:0:0:2::3]/",
            "http://[1:0:2:3:4:5:6:7]/": "http://[1:0:2:3:4:5:6:7]/",
            "http://[::ffff:1.2.3.4]/": "http://[::ffff:102:304]/",
            "http://[ABCD::]/": "http://[abcd::]/",
            "http://example.1a/": "http://example.1a/",
        }
        for location, want in cases.items():
            with self.subTest(location):
                self.assertEqual(link._resolve(BASE, header(location)), want)
        for location in ("http://256.1.1.1/", "http://1.2.3.4.5/", "http://1.2.3.0x100/",
                         "http://4294967296/", "http://example.0x/", "http://[v1.x]/",
                         "http://[::1%25eth0]/", "http://[::1]x/", "http://[1::2::3]/",
                         "http://[::1.2.3.04]/", "http://[::1/"):
            with self.subTest(location):
                self.assertIsNone(link._resolve(BASE, header(location)))

    def test_idna_has_no_label_length_limit(self) -> None:
        # idna 1.1.0 domain_to_ascii_from_cow: DnsLength::Ignore, so a 64-byte label is kept.
        label = "a" * 64 + "é"
        want = "http://xn--" + (label.encode("punycode").decode("ascii")) + ".example/"
        self.assertEqual(link._resolve(BASE, header(f"http://{label}.example/")), want)

    def test_uri_length_counts_the_whole_url_and_its_fragment(self) -> None:
        # http 1.5.0 Uri::from_shared: TooLong past MAX_LEN (65534) for the whole text, before
        # the fragment is dropped. "http://127.0.0.1:9" is 18 bytes.
        room = url_join.URI_MAX_LEN - len("http://127.0.0.1:9")
        self.assertIsNotNone(link._resolve(BASE, "/" + "a" * (room - 1)))
        self.assertIsNone(link._resolve(BASE, "/" + "a" * room))
        self.assertIsNone(link._resolve(BASE, "/" + "a" * 65520))
        self.assertEqual(link._resolve(BASE, "/p#" + "a" * (room - 3)), "http://127.0.0.1:9/p")
        self.assertIsNone(link._resolve(BASE, "/p#" + "a" * (room - 2)))
        self.assertIsNone(link._resolve(BASE, "/p#" + "a" * 70000))
        # A fragment counts as url writes it: each é is %C3%A9 (6 bytes).
        self.assertIsNone(link._resolve(BASE, header("/p#" + "é" * (room // 6 + 1))))
        self.assertIsNotNone(link._resolve(BASE, header("/p#" + "é" * ((room - 3) // 6))))

    def test_a_host_http_uri_refuses_is_none(self) -> None:
        # url keeps '"', '`', '{' and '}' in a domain; http's authority (URI_CHARS) does not.
        for location in ('http://a"b/', "http://a`b/", "http://a{b}.com/"):
            with self.subTest(location):
                self.assertIsNone(link._resolve(BASE, header(location)))

    def test_userinfo_is_written_as_url_writes_it(self) -> None:
        cases = {
            "http://@h/x": "http://h/x",
            "http://u:@h/x": "http://u@h/x",
            "http://:p@h/x": "http://:p@h/x",
            "http://a b:c:d@h/": "http://a%20b:c%3Ad@h/",
        }
        for location, want in cases.items():
            with self.subTest(location):
                self.assertEqual(link._resolve(BASE, header(location)), want)

    def test_host_parser_agrees_with_the_endpoint_validator(self) -> None:
        # The two ports of Host::parse must accept the same hosts.
        hosts = ["example.com", "EXAMPLE.com", "0x7f.1", "256.1.1.1", "1.2.3.4.5", "127.1",
                 "[::1]", "[v1.x]", "[::1%25eth0]", "[1::2::3]", "[::ffff:1.2.3.4]", "[::1.2.3.04]",
                 "bücher.example", "a\u200eb", "a%20b", "a%41b", "%ff", "xn--", "xn--a-", "xn--bcher-kva",
                 "a{b}", "example.0x", "0x", "4294967295", "4294967296", "1.2.3.0x100", ".", "a..b"]
        for host in hosts:
            with self.subTest(host):
                try:
                    validate_openai_compatible_endpoint(f"http://{host}/")
                    valid = True
                except JobError:
                    valid = False
                self.assertEqual(url_join.parse(f"http://{host}/") is not None, valid)

    def test_a_location_that_is_not_utf8_is_none(self) -> None:
        self.assertIsNone(link._resolve(BASE, b"/caf\xe9".decode("latin-1")))
        self.assertIsNone(link._resolve(BASE, b"/\xc3".decode("latin-1")))

    def test_other_schemes_are_left_for_the_scheme_check(self) -> None:
        self.assertEqual(link._resolve(BASE, "ftp://example.invalid/x"), "ftp://example.invalid/x")
        self.assertEqual(link._resolve(BASE, "mailto:a@b"), "mailto:a@b")

    def test_models_url_puts_a_non_ascii_host_in_ascii(self) -> None:
        self.assertEqual(link.models_url("http://bücher.example/v1"), "http://xn--bcher-kva.example/v1/models")

    def test_models_url_parses_the_host_as_a_redirect_does(self) -> None:
        # Url::parse in endpoint_health.rs models_url: the same host serialisation, so the
        # bearer hop key of the first request matches a redirect's.
        self.assertEqual(link.models_url("http://0x7f.1:80/v1/"), "http://127.0.0.1/v1/models")
        self.assertEqual(link.models_url("http://[0::1]:8080/v1"), "http://[::1]:8080/v1/models")
        self.assertIsNone(link.models_url("http://256.1.1.1/v1"))


class ProbeTest(SecretEnv):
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
        health, lines, _ = self.follow("http://a\u200eb.example/".encode("utf-8"))
        self.assertEqual((health["kind"], health["status"]), (link.UNEXPECTED, 302))
        self.assertEqual(len(lines), 1)

    def test_nothing_escapes_the_probe(self) -> None:
        for error in (UnicodeEncodeError("ascii", "é", 0, 1, "no"), ValueError("bad"), UnicodeError("idna")):
            with self.subTest(type(error).__name__):
                with mock.patch.object(link, "_get_status", side_effect=error):
                    self.assertEqual(link.check_endpoint_health("http://127.0.0.1:9/v1", "connected"),
                                     link.unreachable("could not reach the endpoint"))

    def test_an_address_that_is_not_utf8_text_is_not_probed(self) -> None:
        # A lone surrogate cannot be in a Rust &str; nothing is mocked here.
        for endpoint in ("http://127.0.0.1:9/\udcff", "http://127.0.0.1:9/v1?\udcff", "http://\udcff/v1"):
            with self.subTest(repr(endpoint)):
                self.assertEqual(link.check_endpoint_health(endpoint, "connected"),
                                 link.not_probed(ENDPOINT_URL_ERROR))

    def test_a_long_redirect_hands_back_the_3xx(self) -> None:
        # Past 65534 bytes with the fragment for any port; the header line stays under 64 KiB.
        room = url_join.URI_MAX_LEN - len("http://127.0.0.1:1")
        health, lines, _ = self.follow(b"/p#" + b"a" * (room - 2))
        self.assertEqual((health["kind"], health["status"]), (link.UNEXPECTED, 302))
        self.assertEqual(len(lines), 1)

    def test_an_authority_only_redirect_is_followed(self) -> None:
        # "http:\\\\host:port/path": after_double_slash skips every leading slash.
        listener = sockets.listen("127.0.0.1", 0)
        self.addCleanup(listener.close)
        port = listener.getsockname()[1]
        seen: queue.Queue = queue.Queue()
        serve_replies(listener, [redirect(b"http:\\\\127.0.0.1:%d/v1/next" % port), status_reply(200)], seen)
        health = link.check_endpoint_health(f"http://127.0.0.1:{port}/v1", "connected")
        self.assertEqual(health["kind"], link.REACHABLE)
        seen.get(timeout=2)
        self.assertEqual(seen.get(timeout=2).split("\r\n", 1)[0], "GET /v1/next HTTP/1.1")

if __name__ == "__main__":
    unittest.main()
