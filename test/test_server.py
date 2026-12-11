"""Dashboard routes and the bind-host policy."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stderr
from unittest.mock import patch

from src.artlab.png_edit import encode_png
from src.server import bind_warnings, client_url_host, is_loopback, main, serve
from src.server.accounts import bootstrap_overseer


class ServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        env = patch.dict(os.environ, {"ROGUE_PLAY_HOT": self._tmp.name + "/hot"})
        env.start()
        self.addCleanup(env.stop)
        self._old = os.environ.get("ROGUE_PLAY_DATA")
        os.environ["ROGUE_PLAY_DATA"] = self._tmp.name
        self.token = bootstrap_overseer("test-overseer")
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        host, port = self.server.server_address[:2]
        self.base = f"http://{host}:{port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        if self._old is None:
            os.environ.pop("ROGUE_PLAY_DATA", None)
        else:
            os.environ["ROGUE_PLAY_DATA"] = self._old
        self._tmp.cleanup()

    def _json(self, method: str, path: str, payload: dict | None = None, body: bytes | None = None, content_type: str = "application/json") -> tuple[int, dict]:
        data = body if body is not None else (None if payload is None else json.dumps(payload).encode())
        request = urllib.request.Request(self.base + path, data=data, method=method)
        request.add_header("Authorization", "Bearer " + self.token)
        if data is not None:
            request.add_header("Content-Type", content_type)
        try:
            with urllib.request.urlopen(request) as response:
                raw = response.read()
                return response.status, json.loads(raw.decode()) if raw.startswith((b"{", b"[")) else {"raw": raw}
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode())
            finally:
                exc.close()

    def test_queue_upload_and_page(self) -> None:
        with urllib.request.urlopen(self.base + "/studio") as response:
            page = response.read().decode()
        self.assertIn("Rogue Play art dashboard", page)
        self.assertNotIn("observatory", page.lower())
        status, health = self._json("GET", "/health")
        self.assertEqual(status, 200)
        self.assertTrue(health["ok"])
        status, created = self._json(
            "POST",
            "/jobs",
            {"workflow": "card_art", "prompt": "warm wooden dummy", "seed": 4, "asset_id": "card.advance.art"},
        )
        self.assertEqual(status, 201)
        png = encode_png(1, 1, 3, [bytearray((9, 8, 7))])
        status, attached = self._json("POST", f"/jobs/{created['id']}/image", body=png, content_type="image/png")
        self.assertEqual(status, 200)
        self.assertTrue(attached["has_image"])
        with urllib.request.urlopen(urllib.request.Request(
            self.base + f"/jobs/{created['id']}/image",
            headers={"Authorization": "Bearer " + self.token},
        )) as response:
            self.assertEqual(response.headers.get("Content-Type"), "image/png")
            self.assertTrue(response.read().startswith(b"\x89PNG"))
        status, missing = self._json("GET", "/jobs/../../etc/passwd")
        self.assertEqual(status, 404)
        self.assertIn("error", missing)



class _NoBind(Exception):
    """Stands in for binding: the open-host tests never open a non-loopback socket."""


class BindHostTests(unittest.TestCase):
    """Loopback is the default; another host is allowed with a startup warning (Cross D5/Q6)."""

    def test_default_host_is_loopback(self) -> None:
        from src.config import host
        self.assertTrue(is_loopback(host()))
        self.assertEqual(bind_warnings("127.0.0.1", accounts_ready=False), [])
        self.assertEqual(bind_warnings("localhost", accounts_ready=False), [])
        self.assertEqual(bind_warnings("::1", accounts_ready=False), [])

    def test_open_host_warns_about_plain_http(self) -> None:
        lines = bind_warnings("0.0.0.0", accounts_ready=True)
        self.assertEqual(len(lines), 1)
        self.assertIn("not loopback", lines[0])
        self.assertIn("plain HTTP", lines[0])
        lines = bind_warnings("192.168.1.20", accounts_ready=False)
        self.assertEqual(len(lines), 2)
        self.assertIn("local overseer", lines[1])

    def test_client_url_host_dials_wildcards_on_loopback(self) -> None:
        self.assertEqual(client_url_host("0.0.0.0"), "127.0.0.1")
        self.assertEqual(client_url_host("::"), "[::1]")
        self.assertEqual(client_url_host("::1"), "[::1]")
        self.assertEqual(client_url_host("10.0.0.5"), "10.0.0.5")
        self.assertEqual(client_url_host("127.0.0.1"), "127.0.0.1")

    def test_main_accepts_open_host_and_warns(self) -> None:
        err = io.StringIO()
        with patch("src.server.serving.DashboardHTTPServer", side_effect=_NoBind) as fake, \
                patch("src.server.serving.accounts_initialized", return_value=True), \
                redirect_stderr(err):
            with self.assertRaises(_NoBind):
                main(["--host", "0.0.0.0", "--port", "0"])
        self.assertEqual(fake.call_args.args[0], ("0.0.0.0", 0))
        self.assertIn("not loopback", err.getvalue())

    def test_serve_accepts_open_host_and_warns(self) -> None:
        err = io.StringIO()
        with patch("src.server.serving.DashboardHTTPServer", side_effect=_NoBind) as fake, \
                patch("src.server.serving.accounts_initialized", return_value=False), \
                redirect_stderr(err):
            with self.assertRaises(_NoBind):
                serve("0.0.0.0", 0)
        self.assertEqual(fake.call_args.args[0], ("0.0.0.0", 0))
        self.assertIn("local overseer", err.getvalue())

    def test_loopback_main_prints_no_warning(self) -> None:
        err = io.StringIO()
        with patch("src.server.serving.DashboardHTTPServer", side_effect=_NoBind), \
                redirect_stderr(err):
            with self.assertRaises(_NoBind):
                main(["--host", "127.0.0.1", "--port", "0"])
        self.assertEqual(err.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
