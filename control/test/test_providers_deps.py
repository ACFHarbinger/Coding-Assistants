"""The real wiring behind ``Deps.live``: the process runner (with this Python as the child), the
HTTP transport (against a server on 127.0.0.1, port 0), the ``PATH`` and secret lookups, and the
metered-probe setting read from a temp ``CA_HOME``. Plus the schedule probe (ported Rust tests)."""

from __future__ import annotations

import http.server
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from src.agents.providers.deps import (
    HttpRequest, TransportError, _metered_from_settings, env_secret, http_transport, path_which,
    process_runner,
)
from src.agents.providers.quota.schedule_probe import (
    AVAILABLE, QuotaProbeState, classify_quota, target_quota_state,
)

PY = sys.executable


class RunnerTest(unittest.TestCase):
    def test_stdin_lines_and_stop(self) -> None:
        script = "import sys\nfor line in sys.stdin:\n    print('got ' + line.strip(), flush=True)\n"
        ran = process_runner([PY, "-c", script], stdin_lines=["a", "b", "c"], timeout=10,
                             stop=lambda line: line == "got b")
        self.assertEqual((ran.lines, ran.timed_out), (["got a", "got b"], False))

    def test_timeout_kills_the_child(self) -> None:
        started = time.monotonic()
        ran = process_runner([PY, "-c", "import time; print('x', flush=True); time.sleep(30)"], timeout=0.5)
        self.assertTrue(ran.timed_out)
        self.assertEqual(ran.lines, ["x"])
        self.assertLess(time.monotonic() - started, 10)

    def test_stderr_and_exit_code(self) -> None:
        ran = process_runner([PY, "-c", "import sys; print('out'); sys.stderr.write('bad\\n'); sys.exit(3)"],
                             timeout=10, capture_stderr=True)
        self.assertEqual((ran.lines, ran.returncode, ran.stderr, ran.timed_out), (["out"], 3, "bad\n", False))

    def test_a_child_that_closes_stdin_is_a_broken_pipe(self) -> None:
        with self.assertRaises(BrokenPipeError):
            process_runner([PY, "-c", "import os; os.close(0)"], stdin_lines=["x" * 1_000_000], timeout=10)

    def test_missing_binary(self) -> None:
        with self.assertRaises(FileNotFoundError):
            process_runner(["/nonexistent/definitely-not-here"], timeout=1)


class _Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/ok")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        status = 200 if self.path == "/ok" else 404
        body = f'{{"auth":"{self.headers.get("Authorization")}"}}'.encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:  # noqa: N802
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class TransportTest(unittest.TestCase):
    def setUp(self) -> None:
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def test_statuses_come_back_as_responses(self) -> None:
        ok = http_transport(HttpRequest("GET", f"{self.base}/ok", {"Authorization": "Bearer t"}, None, 5))
        self.assertEqual((ok.status, ok.ok, ok.json()), (200, True, {"auth": "Bearer t"}))
        missing = http_transport(HttpRequest("GET", f"{self.base}/nope", {}, None, 5))
        self.assertEqual((missing.status, missing.ok), (404, False))
        posted = http_transport(HttpRequest("POST", f"{self.base}/echo", {}, b'{"a":1}', 5))
        self.assertEqual(posted.json(), {"a": 1})

    def test_redirects_are_not_followed(self) -> None:
        moved = http_transport(HttpRequest("GET", f"{self.base}/redirect", {"Authorization": "Bearer t"}, None, 5))
        self.assertEqual(moved.status, 302)

    def test_refused_connection_raises(self) -> None:
        port = self.server.server_address[1]
        self.server.shutdown()
        self.server.server_close()
        with self.assertRaises(TransportError):
            http_transport(HttpRequest("GET", f"http://127.0.0.1:{port}/ok", {}, None, 2))


class LookupTest(unittest.TestCase):
    def test_path_which_and_env_secret(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "tool").write_text("")
            which = path_which({"PATH": f"/nonexistent{os.pathsep}{tmp}"})
            self.assertEqual(which("tool"), Path(tmp) / "tool")
            self.assertIsNone(which("other"))
        secret = env_secret({"A": "v", "B": "", "C": "  "})
        self.assertEqual(secret("A"), "v")
        self.assertIsNone(secret("B"))
        self.assertIsNone(secret("Z"))


class MeteredSettingTest(unittest.TestCase):
    def check(self, content: str | None) -> bool:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"CA_HOME": tmp}):
            if content is not None:
                Path(tmp, "settings.toml").write_text(content)
            return _metered_from_settings()

    def test_default_off_and_broken_file(self) -> None:
        self.assertTrue(self.check(None))
        self.assertFalse(self.check("schema_version = 1\n[storage]\nbackup_retention = 4\n[orchestration]\nallow_metered_quota_probes = false\n"))
        self.assertTrue(self.check("[orchestration\nnot toml"))


def _quota(status: str, remaining: list[int], detail: str | None = None) -> dict:
    return {"status": status, "detail": detail,
            "windows": [{"label": f"w{r}", "remaining_percent": r} for r in remaining]}


class ScheduleProbeTest(unittest.TestCase):
    def test_classify(self) -> None:
        self.assertEqual(classify_quota(_quota("ok", [40, 0])), QuotaProbeState("exhausted", "w0", 0))
        self.assertEqual(classify_quota(_quota("ok", [40, 70])), AVAILABLE)
        self.assertEqual(classify_quota(_quota("unavailable", [], "no surface")).reason, "no surface")
        self.assertEqual(classify_quota(_quota("weird", [])).reason, "quota status is weird")
        self.assertEqual(classify_quota(_quota("ok", [])).reason, "no session/weekly percent window to enforce")

    def test_target_state(self) -> None:
        exhausted = QuotaProbeState("exhausted", "7d", 0)
        unknown = QuotaProbeState("unavailable", reason="unknown")
        self.assertEqual(target_quota_state([unknown, AVAILABLE, exhausted]), exhausted)
        self.assertEqual(target_quota_state([unknown, AVAILABLE]), AVAILABLE)
        self.assertEqual(target_quota_state([unknown]).reason, "unknown")
        self.assertEqual(target_quota_state([]).reason, "no live quota measurement")


if __name__ == "__main__":
    unittest.main()
