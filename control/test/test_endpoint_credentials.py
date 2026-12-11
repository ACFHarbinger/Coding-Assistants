"""Endpoint API keys (``src-tauri/src/client/endpoint_auth.rs``) and their routes.

The address validator belongs to the endpoint-link lane; these tests install a stand-in that
keeps the parts of ``validate_openai_compatible_endpoint`` the cases need (trim, http/https,
a host, no user info).
"""

from __future__ import annotations

import os
from urllib.parse import urlsplit

from src.agents import routes, secret
from src.agents.routes import endpoint as family
from src.agents.secret import endpoint
from src.shared.errors import JobError
from src.shared.request import Request
from test_secret_support import SecretEnv, needs_worker

URL_ERROR = ("OpenAI-compatible endpoint must be an http or https URL with a host and no username or "
             "password.")


def fake_validator(raw: str) -> str:
    text = raw.strip()
    parts = urlsplit(text)
    if parts.scheme not in ("http", "https") or not parts.hostname or "@" in parts.netloc:
        raise JobError(URL_ERROR)
    return text


def _row(method: str, path: str):
    return next(r for r in family.ROUTES if (r.method, r.path) == (method, path))


class EndpointSeamTest(SecretEnv):
    def test_rows_are_overseer(self) -> None:
        self.assertEqual([(r.method, r.path, r.role) for r in family.ROUTES], [
            ("GET", "/ca/endpoint/credential", routes.OVERSEER),
            ("POST", "/ca/endpoint/credential/set", routes.OVERSEER),
            ("POST", "/ca/endpoint/credential/clear", routes.OVERSEER),
        ])
        self.assertTrue(set(family.ROUTES) <= set(routes.all_routes()))

    def test_without_the_validator_every_row_is_501(self) -> None:
        for method, path, request in (
            ("GET", "/ca/endpoint/credential", Request(args=(), query={"endpoint": ["http://127.0.0.1:9/v1"]})),
            ("POST", "/ca/endpoint/credential/set",
             Request(args=(), query={}, json={"endpoint": "http://127.0.0.1:9/v1", "api_key": "synthetic"})),
            ("POST", "/ca/endpoint/credential/clear",
             Request(args=(), query={}, json={"endpoint": "http://127.0.0.1:9/v1"})),
        ):
            with self.assertRaises(JobError) as ctx:
                _row(method, path).call(request)
            self.assertEqual((ctx.exception.status, str(ctx.exception)),
                             (501, "not ported yet: validate_openai_compatible_endpoint"))
        self.assertIsNone(endpoint.http_api_key(False, "http://127.0.0.1:9/v1"))


@needs_worker
class EndpointCredentialTest(SecretEnv):
    def setUp(self) -> None:
        super().setUp()
        previous = endpoint.set_endpoint_validator(fake_validator)
        self.addCleanup(endpoint.set_endpoint_validator, previous)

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
        os.environ["CA_SECRET_BACKEND"] = "keychain"
        os.environ["CA_FAKE_KEYRING_LOCKED"] = "1"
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
