"""The CLI (``python3 -m src.main``) and the refusal to start on a non-loopback host."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path
from unittest import mock

from src import main as cli
from src.server import accounts, serving

from support import TempHome

CONTROL = Path(__file__).resolve().parents[1]


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CliTest(TempHome):
    def test_routes(self) -> None:
        code, out, _ = run("routes")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"GET\s+/ca/events\s+any")
        self.assertRegex(out, r"GET\s+/health\s+open")

    def test_accounts(self) -> None:
        code, token, _ = run("accounts", "bootstrap", "cross")
        self.assertEqual(code, 0)
        self.assertEqual(accounts.authenticate(f"Bearer {token.strip()}")["name"], "cross")
        code, _, err = run("accounts", "bootstrap", "again")
        self.assertEqual(code, 1)
        self.assertIn("already initialized", err)
        code, token, _ = run("accounts", "add", "pat")
        self.assertEqual(accounts.authenticate(f"Bearer {token.strip()}")["role"], "partner")
        self.assertEqual(run("accounts", "disable", "pat")[:2], (0, "disabled pat\n"))
        code, out, _ = run("accounts", "list")
        self.assertEqual(json.loads(out)["accounts"][1], {"name": "pat", "role": "partner", "enabled": False})
        code, token, _ = run("accounts", "enable", "pat")
        self.assertEqual(accounts.authenticate(f"Bearer {token.strip()}")["name"], "pat")
        self.assertEqual(run("accounts", "disable", "cross")[0], 1)

    def test_add_existing_keeps_its_role(self) -> None:
        old = accounts.bootstrap_overseer("cross")
        code, token, _ = run("accounts", "add", "cross")
        self.assertEqual(code, 0)
        self.assertNotEqual(token.strip(), old)
        self.assertEqual(accounts.authenticate(f"Bearer {token.strip()}")["role"], "overseer")
        run("accounts", "add", "pat")
        run("accounts", "add", "pat", "--role", "overseer")
        self.assertEqual(accounts.role_of("pat"), "overseer")
        self.assertIsNone(accounts.role_of("nobody"))


class StartTest(TempHome):
    def test_non_loopback_refused_without_accounts(self) -> None:
        with mock.patch.object(serving, "ControlHTTPServer") as server:
            for host in ("0.0.0.0", "192.168.1.5", "::"):
                with self.assertRaises(SystemExit) as refused:
                    serving.serve(host, 0)
                self.assertIn("accounts bootstrap", str(refused.exception.code))
                with self.assertRaises(SystemExit):
                    run("serve", "--host", host, "--port", "0")
            server.assert_not_called()  # refused before any bind

    def test_non_loopback_allowed_once_an_account_exists(self) -> None:
        accounts.bootstrap_overseer("cross")
        serving.check_start("192.168.1.5")  # no SystemExit; nothing is bound here
        serving.check_start("127.0.0.1")

    def test_server_module_entry_point(self) -> None:
        env = {**os.environ, "PYTHONPATH": str(CONTROL), "CA_HOME": str(self.home)}
        done = subprocess.run([sys.executable, "-m", "src.server", "--help"], cwd=CONTROL, env=env,
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("--allow-host", done.stdout)

    def test_serve_command_as_the_dashboard_launches_it(self) -> None:
        env = {**os.environ, "PYTHONPATH": str(CONTROL), "CA_HOME": str(self.home)}
        process = subprocess.Popen(
            [sys.executable, "-m", "src.main", "serve", "--host", "127.0.0.1", "--port", "0"],
            cwd=CONTROL, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            line = process.stdout.readline().strip()
            self.assertRegex(line, r"\Aca control http://127\.0\.0\.1:\d+/\Z")
            with urllib.request.urlopen(line.split()[-1] + "health", timeout=5) as response:
                body = json.load(response)
            self.assertEqual((body["service"], body["pid"]), ("ca-control", process.pid))
        finally:
            process.terminate()
            process.wait(5)
            process.stdout.close()
            process.stderr.close()
