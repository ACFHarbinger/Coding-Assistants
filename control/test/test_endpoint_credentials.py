"""Endpoint API keys (``src-tauri/src/client/endpoint_auth.rs``), their routes, and the address
check ``validate_openai_compatible_endpoint`` (``src-tauri/src/client/endpoint_link.rs``).
"""

from __future__ import annotations

import os

from src.agents import routes, secret
from src.agents.routes import endpoint as family
from src.agents.secret import endpoint
from src.agents.secret.endpoint_url import ENDPOINT_URL_ERROR, validate_openai_compatible_endpoint
from src.shared.errors import JobError
from src.shared.request import Request
from test_secret_support import SecretEnv, needs_worker

URL_ERROR = ("OpenAI-compatible endpoint must be an http or https URL with a host and no username or "
             "password.")


def _row(method: str, path: str):
    return next(r for r in family.ROUTES if (r.method, r.path) == (method, path))


class EndpointSeamTest(SecretEnv):
    def test_rows_are_overseer(self) -> None:
        self.assertEqual([(r.method, r.path, r.role) for r in family.ROUTES], [
            ("GET", "/ca/endpoint/credential", routes.OVERSEER),
            ("POST", "/ca/endpoint/credential/set", routes.OVERSEER),
            ("POST", "/ca/endpoint/credential/clear", routes.OVERSEER),
            # The link rows, folded in from routes/endpoint_link.py (P14-SERVER-FINISH).
            ("POST", "/ca/endpoint/connect", routes.OVERSEER),
            ("POST", "/ca/endpoint/disconnect", routes.OVERSEER),
            ("GET", "/ca/endpoint/health", routes.OVERSEER),
        ])
        self.assertTrue(set(family.ROUTES) <= set(routes.all_routes()))

    def test_the_validator_is_ported_and_the_seam_still_swaps_it(self) -> None:
        # Fix round 1: the rows answered 501 because no lane ported the validator.
        self.assertIsNone(endpoint.http_api_key(False, "file:///tmp/model"))
        previous = endpoint.set_endpoint_validator(lambda raw: raw.upper())
        try:
            self.assertEqual(endpoint.endpoint_secret_key("http://h"), endpoint.endpoint_secret_key("HTTP://H"))
        finally:
            endpoint.set_endpoint_validator(previous)
        endpoint.set_endpoint_validator(None)
        self.assertIs(endpoint.set_endpoint_validator(None), validate_openai_compatible_endpoint)


class EndpointUrlTest(SecretEnv):
    """``validate_openai_compatible_endpoint`` against the ``url`` crate's rules."""

    def assert_rejected(self, raw: str) -> None:
        with self.assertRaises(JobError, msg=repr(raw)) as ctx:
            validate_openai_compatible_endpoint(raw)
        self.assertEqual((str(ctx.exception), ctx.exception.status), (URL_ERROR, 400))

    def test_connect_allows_local_http_and_rejects_other_schemes(self) -> None:
        # endpoint_link.rs connect_allows_local_http_and_rejects_other_schemes
        self.assertEqual(ENDPOINT_URL_ERROR, URL_ERROR)
        self.assertEqual(validate_openai_compatible_endpoint("  http://127.0.0.1:1234/v1  "), "http://127.0.0.1:1234/v1")
        validate_openai_compatible_endpoint("http://[::1]:8080/v1")
        validate_openai_compatible_endpoint("https://example.com/v1")
        for raw in ("file:///tmp/model", "javascript:alert(1)", "http://user:secret@127.0.0.1/v1", "http://",
                    "not a url", ""):
            self.assert_rejected(raw)
            with self.assertRaises(JobError) as ctx:
                validate_openai_compatible_endpoint(raw)
            self.assertFalse("secret" in str(ctx.exception))
            if raw:
                self.assertFalse(raw in str(ctx.exception))

    def test_route_uses_http_only_while_connected(self) -> None:
        # endpoint_link.rs route_uses_http_only_while_connected (the address part)
        validate_openai_compatible_endpoint("http://127.0.0.1:9/v1")
        for raw in ("   ", "file:///tmp/x"):
            self.assert_rejected(raw)

    def test_whatwg_cases_the_url_crate_accepts(self) -> None:
        for raw in ("HTTP://EXAMPLE.COM", "http:example.com", "http:\\\\example.com\\v1", "https:///h/v1",
                    "http://@host/v1", "http://:@host", "http://h:/v1", "http://h:65535", "http://h:80\\x",
                    "http://0x7f.1/", "http://127.1", "http://4294967295", "http://1.2.3.4.", "http://a.b.c.d.e",
                    "http://foo.0x1g", "http://exa%41mple.com", "http://under_score.test", "http://a..b",
                    "http://[::ffff:1.2.3.4]/v1", "http://[1:2:3:4:5:6:7:8]", "http://[::]",
                    "http://b\u00fccher.de/v1", "http://xn--bcher-kva.de", "http://\uff21\uff22.com",
                    "http://h/a b?c d#e f", "http://h?x@y", "http://h#@", "http://" + "a" * 2030):
            with self.subTest(raw=raw):
                self.assertEqual(validate_openai_compatible_endpoint(raw), raw)
        # str::trim takes Unicode white space, U+0085 included, before the control check.
        self.assertEqual(validate_openai_compatible_endpoint("\u3000http://h\u0085"), "http://h")

    def test_whatwg_cases_the_url_crate_rejects(self) -> None:
        for raw in ("ws://h", "1http://h", "http//h", "http", "http://u@h", "http://:p@h", "http://a@b@h",
                    "http://@/v1", "http://@", "http://h:65536", "http://h:8a", "http://:80", "http://[::1",
                    "http://[::1]x", "http://[1:2:3:4:5:6:7:8:9]", "http://[1:2:3]", "http://[::1%25eth0]",
                    "http://[::01.2.3.4]", "http://[::1.2.3.04]", "http://1.2.3.256", "http://256.1.1.1",
                    "http://4294967296", "http://1.2.3.4.5", "http://foo.09",
                    "http://a b", "http://exa^mple", "http://a|b", "http://a<b", "http://ex%2Fample",
                    "http://%zz", "http://%ff", "http://h\x7f", "http://h\u0085/v1", "http://h\t/v1", "http://foo.0x",
                    "http://xn--", "http://xn--a-", "http://\uff0f", "http://" + "a" * 2042):
            with self.subTest(raw=raw):
                self.assert_rejected(raw)


@needs_worker
class EndpointCredentialTest(SecretEnv):
    def test_the_same_address_shares_one_slot_and_another_address_does_not(self) -> None:
        # endpoint_auth.rs the_same_address_shares_one_slot_and_another_address_does_not
        first, second = "http://127.0.0.1:1234/v1", "http://127.0.0.1:1235/v1"
        self.assertNotEqual(endpoint.endpoint_secret_key(first), endpoint.endpoint_secret_key(second))
        self.assertEqual(endpoint.endpoint_secret_key(first),
                         endpoint.endpoint_secret_key("  http://127.0.0.1:1234/v1  "))
        self.assertRegex(endpoint.endpoint_secret_key(first), r"\Aendpoint\.[0-9a-f]{16}\Z")
        self.assertFalse(endpoint.endpoint_credential_state(first)["is_set"])
        self.assertEqual(endpoint.save_endpoint_api_key(first, "  role-a-key  "), {"is_set": True})
        self.assertTrue(endpoint.endpoint_credential_state(first)["is_set"])
        self.assertFalse(endpoint.endpoint_credential_state(second)["is_set"])
        resolved = endpoint.http_api_key(False, first)
        self.assertEqual(resolved.expose(), "role-a-key")
        self.assertIsNone(endpoint.http_api_key(False, second))
        os.environ["OPENAI_API_KEY"] = "hosted-secret"
        self.assertEqual(endpoint.http_api_key(True, first).expose(), "hosted-secret")
        self.assertEqual(endpoint.clear_endpoint_api_key(first), {"is_set": False})
        self.assertIsNone(endpoint.http_api_key(False, first))

    def test_rejected_keys_and_urls_do_not_echo_the_secret(self) -> None:
        # endpoint_auth.rs rejected_keys_and_urls_do_not_echo_the_secret
        value = "super-secret-value"
        with self.assertRaises(JobError) as ctx:
            endpoint.save_endpoint_api_key("http://127.0.0.1:9/v1", f"bad\n{value}")
        self.assertNotIn(value, str(ctx.exception))
        self.assertNotIn("\n", str(ctx.exception))
        self.assertEqual(ctx.exception.status, 400)
        with self.assertRaises(JobError) as ctx:
            endpoint.save_endpoint_api_key("http://user:secret@127.0.0.1/v1", value)
        self.assertEqual(str(ctx.exception), URL_ERROR)
        for bad in ("   ", "x" * 4097, "a\0b", "a\rb"):
            with self.assertRaises(JobError):
                endpoint.save_endpoint_api_key("http://127.0.0.1:9/v1", bad)
        endpoint.save_endpoint_api_key("http://127.0.0.1:9/v1", "y" * 4096)
        self.assertTrue(endpoint.endpoint_credential_state("http://127.0.0.1:9/v1")["is_set"])

    def test_a_store_failure_has_a_fixed_message(self) -> None:
        self.use_keychain(locked=True)
        with self.assertRaises(JobError) as ctx:
            endpoint.save_endpoint_api_key("http://127.0.0.1:9/v1", "synthetic-endpoint-key")
        self.assertEqual((str(ctx.exception), ctx.exception.status), ("Could not save the API key.", 500))

    def test_routes(self) -> None:
        url = "http://127.0.0.1:7/v1"
        status = _row("GET", "/ca/endpoint/credential")
        self.assertEqual(status.call(Request(args=(), query={"endpoint": [url]})), {"is_set": False})
        saved = _row("POST", "/ca/endpoint/credential/set").call(
            Request(args=(), query={}, json={"endpoint": url, "api_key": "synthetic-route-key"}))
        self.assertEqual(saved, {"is_set": True})
        self.assertEqual(secret.resolve(endpoint.endpoint_secret_key(url)).expose(), "synthetic-route-key")
        cleared = _row("POST", "/ca/endpoint/credential/clear").call(Request(args=(), query={}, json={"endpoint": url}))
        self.assertEqual(cleared, {"is_set": False})
        with self.assertRaises(JobError) as ctx:
            _row("POST", "/ca/endpoint/credential/set").call(Request(args=(), query={}, json={"endpoint": url}))
        self.assertEqual((str(ctx.exception), ctx.exception.status), ("api_key must be a string", 400))
        with self.assertRaises(JobError):
            status.call(Request(args=(), query={}))
