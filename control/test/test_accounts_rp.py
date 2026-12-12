"""Rogue Play's account permissions, HTTP authorization, and audit boundaries.

Rogue Play's ``test_accounts.py``, kept under this name because CA has a test of its own with the
old one (the account store and CLI, ``test_accounts.py``). ``/health`` is the one place where the
merged server follows CA, not Rogue Play: it is open on a loopback session (see
``ControlHandler._health``), so the two assertions about it below are CA's.
"""

import json
import os
import stat
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.server import serve
from src.server.accounts import (
    accounts_path,
    authenticate,
    bootstrap_overseer,
    list_accounts,
    save_account,
)
from src.shared.errors import JobError

from common.paths import repo_root  # isort: skip  (``src`` puts the repo root on sys.path)


def _host_has(*parts: str) -> bool:
    """Rogue Play's data lives in the host repository; a checkout hosted by anything else lacks it."""
    return repo_root().joinpath(*parts).exists()


class UninitializedStoreTests(unittest.TestCase):
    """Before the first overseer exists the loopback dashboard is the implicit local overseer."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": self.tmp.name,
                                      "CA_HOME": str(Path(self.tmp.name) / "ca"),
                                      "ROGUE_PLAY_HOT": str(Path(self.tmp.name) / "hot")})
        env.start()
        self.addCleanup(env.stop)
        self.server = serve(port=0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def get(self, path, token=None):
        headers = {"Authorization": "Bearer " + token} if token else {}
        req = urllib.request.Request(self.base + path, headers=headers)
        try:
            response = urllib.request.urlopen(req)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            return response.status, json.loads(response.read() or b"{}")

    def test_unauthenticated_loopback_is_local_overseer_until_bootstrap(self):
        status, body = self.get("/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["session"], {"kind": "loopback",
                                           "account": {"name": "local", "role": "overseer"},
                                           "accounts_initialized": False})
        # CA's /health answers anyone it can: a token that means nothing yet is not an error there.
        self.assertEqual(self.get("/health", "some-token")[0], 200)
        self.assertEqual(self.get("/accounts", "some-token")[0], 401)
        self.assertEqual(self.get("/accounts")[0], 200)
        bootstrap_overseer("overseer")
        self.assertEqual(self.get("/health")[0], 200)  # loopback: open (ssh-forwarded and network need a token)
        self.assertEqual(self.get("/accounts")[0], 401)
        audit = (Path(self.tmp.name) / "hot" / "audit.jsonl").read_text()
        self.assertIn('"who": "local"', audit)


class AccountTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict(os.environ, {
            "ROGUE_PLAY_DATA": self.tmp.name,
            "CA_HOME": str(Path(self.tmp.name) / "ca"),
            "ROGUE_PLAY_HOT": str(Path(self.tmp.name) / "hot"),
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.overseer = bootstrap_overseer("overseer")
        self.partner = save_account("partner", "partner")["token"]
        self.server = serve(port=0, session_kind="ssh-forwarded")
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def call(self, path, token=None, method="GET", payload=None, headers=None):
        headers = dict(headers or {})
        if token:
            headers["Authorization"] = "Bearer " + token
        raw = None if payload is None else json.dumps(payload).encode()
        req = urllib.request.Request(self.base + path, data=raw, headers=headers, method=method)
        try:
            response = urllib.request.urlopen(req)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            return response.status, response.headers, response.read()

    def test_secure_store_rotation_disable_and_last_overseer(self):
        self.assertEqual(stat.S_IMODE(accounts_path().stat().st_mode), 0o600)
        self.assertNotIn("token", json.dumps(list_accounts()))
        rotated = save_account("partner", "partner")["token"]
        with self.assertRaises(JobError):
            authenticate("Bearer " + self.partner)
        self.assertEqual(authenticate("Bearer " + rotated)["name"], "partner")
        save_account("partner", "partner", False)
        with self.assertRaises(JobError):
            authenticate("Bearer " + rotated)
        with self.assertRaises(JobError):
            save_account("overseer", "partner")
        with self.assertRaises(JobError):
            bootstrap_overseer("other")
        for role in ["admin", "", None]:
            with self.assertRaises(JobError):
                save_account("other", role)
        accounts_path().chmod(0o644)
        with self.assertRaises(JobError):
            authenticate("Bearer " + self.overseer)

    def test_auth_required_and_transport_not_trusted_from_client(self):
        for path in ["/health", "/overview", "/jobs", "/gallery/image?path=x"]:
            self.assertEqual(self.call(path)[0], 401)
            self.assertEqual(self.call(path, "wrong")[0], 401)
        status, _, raw = self.call("/health", self.partner,
                                   headers={"X-Forwarded-For": "remote"})
        self.assertEqual(status, 200)
        session = json.loads(raw)["session"]
        self.assertEqual(session, {"kind": "ssh-forwarded",
                                   "account": {"name": "partner", "role": "partner"},
                                   "accounts_initialized": True})
        if not _host_has("pipeline", "data", "generation", "models-ledger.csv"):
            self.skipTest("/overview reads the host repository's model ledger (Rogue Play's)")
        status, _, raw = self.call("/overview", self.partner)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["session"], session)

    def test_overseer_routes_deny_before_dispatch_and_audit_no_secrets(self):
        for path in ["/filters/tag-filter", "/filters/artist-block", "/filters/character-block",
                     "/sources/danbooru/paid_tier", "/settings/cloud", "/accounts",
                     "/training/runs", "/sets/example/promote"]:
            status, _, _ = self.call(path, self.partner, "POST", {"token": "never-log-this"})
            self.assertEqual(status, 403, path)
        status, _, raw = self.call("/accounts", self.overseer, "POST",
                                   {"name": "new", "role": "partner"})
        self.assertEqual(status, 200)
        token = json.loads(raw)["token"]
        self.assertEqual(authenticate("Bearer " + token)["role"], "partner")
        status, _, raw = self.call("/accounts", self.overseer)
        self.assertEqual(status, 200)
        self.assertNotIn(token, raw.decode())
        self.assertEqual(self.call("/accounts", self.partner)[0], 403)
        self.assertEqual(self.call("/filters/character-block", self.overseer, "PUT", {})[0], 501)
        self.assertEqual(self.call("/filters/metrics", self.partner)[0], 404)
        audit_path = Path(self.tmp.name) / "hot" / "audit.jsonl"
        before = audit_path.read_bytes()
        self.call("/accounts", self.overseer)
        self.assertTrue(audit_path.read_bytes().startswith(before))
        text = audit_path.read_text()
        for secret in [self.overseer, self.partner, token, "never-log-this"]:
            self.assertNotIn(secret, text)
        records = [json.loads(line) for line in text.splitlines()]
        self.assertTrue(any(row["outcome"] == "403" for row in records))
        self.assertTrue(any(row["outcome"] == "attempt" for row in records))
        self.assertTrue(all(set(row) == {"who", "when", "what", "outcome"} for row in records))

    def test_cloud_settings_are_overseer_only_for_reads_and_writes(self):
        # RP-15F: GET and PUT /settings/cloud both require the overseer role.
        self.assertEqual(self.call("/settings/cloud", self.partner)[0], 403)
        status, _, raw = self.call("/settings/cloud", self.overseer)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["cloud"],
                         {"wandb": False, "huggingface_public": False})
        status, _, raw = self.call("/settings/cloud", self.overseer, "PUT",
                                   {"cloud": {"wandb": True}})
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(raw)["cloud"]["wandb"])
        # Reads stay overseer-only after the flip, and attempts are audited.
        self.assertEqual(self.call("/settings/cloud", self.partner)[0], 403)
        status, _, raw = self.call("/settings/cloud", self.overseer)
        self.assertTrue(json.loads(raw)["cloud"]["wandb"])
        text = (Path(self.tmp.name) / "hot" / "audit.jsonl").read_text()
        self.assertIn('"what": "GET /settings/cloud"', text)

    def test_partner_curates_and_image_is_not_cached(self):
        if not _host_has("pipeline", "data", "comfyui", "workflows"):
            self.skipTest("creating a job needs the host repository's pinned workflows (Rogue Play's)")
        status, _, raw = self.call("/jobs", self.partner, "POST", {
            "workflow": "card_art", "prompt": "wooden dummy", "seed": 4,
        })
        self.assertEqual(status, 201)
        job = json.loads(raw)["id"]
        with patch("src.server.handler.image_bytes", return_value=b"png"):
            status, headers, raw = self.call(f"/jobs/{job}/image", self.partner)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(raw, b"png")

    def test_cli_forwards_session_kind(self):
        from src.main import main

        with patch("src.server.main") as serve_main:
            self.assertEqual(main(["serve", "--session-kind", "ssh-forwarded"]), 0)
        self.assertEqual(serve_main.call_args.args[0][-2:],
                         ["--session-kind", "ssh-forwarded"])

    def test_preflight_allows_authorization(self):
        # CORS is granted only to origins listed in allowed_origins (control/config/default.yaml).
        with patch.object(self.server, "allowed_origins", frozenset({"http://localhost:5177"})):
            status, headers, _ = self.call("/accounts", method="OPTIONS", headers={
                "Origin": "http://localhost:5177",
            })
        self.assertEqual(status, 204)
        self.assertIn("authorization", headers["Access-Control-Allow-Headers"])
        status, headers, _ = self.call("/accounts", method="OPTIONS", headers={
            "Origin": "http://localhost:5177",
        })
        self.assertEqual(status, 204)
        self.assertNotIn("Access-Control-Allow-Origin", headers)


if __name__ == "__main__":
    unittest.main()


class LegacyStoreMigrationTests(unittest.TestCase):
    """Rogue Play's accounts file is copied once into CA's store, never read in place."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        env = {k: v for k, v in os.environ.items() if k not in ("CA_HOME", "ROGUE_PLAY_DATA")}
        env.update(HOME=str(root / "home"), ROGUE_PLAY_DATA=str(root / "rp"))
        patcher = patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        (root / "home").mkdir()
        self.legacy = root / "rp" / "accounts" / "accounts.json"
        self.legacy.parent.mkdir(parents=True)

    def _legacy(self, mode=0o600, text='{"old": {"role": "overseer", "enabled": true}}'):
        self.legacy.write_text(text)
        self.legacy.chmod(mode)

    def test_the_store_is_copied_once_and_the_original_is_left_alone(self):
        from src.server import accounts

        self._legacy()
        own = accounts.accounts_path()
        self.assertNotEqual(own, self.legacy)
        self.assertEqual(own.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(own.read_text()), {"old": {"role": "overseer", "enabled": True}})
        self.assertTrue(accounts.accounts_initialized())
        self.legacy.write_text('{"changed": {}}')  # later edits to the old file do not leak in
        self.legacy.chmod(0o600)
        self.assertEqual(json.loads(accounts.accounts_path().read_text()), {"old": {"role": "overseer", "enabled": True}})
        self.assertEqual(json.loads(self.legacy.read_text()), {"changed": {}})

    def test_new_accounts_go_to_the_ca_store_not_the_legacy_file(self):
        from src.server import accounts

        self._legacy()
        accounts.save_account("partner", "partner")
        self.assertEqual(json.loads(self.legacy.read_text()), {"old": {"role": "overseer", "enabled": True}})
        self.assertIn("partner", json.loads(accounts.accounts_path().read_text()))

    def test_a_legacy_file_with_the_wrong_mode_or_bad_json_is_refused(self):
        from src.server import accounts
        from src.shared.errors import JobError

        self._legacy(mode=0o644)
        with self.assertRaises(JobError) as caught:
            accounts.accounts_path()
        self.assertEqual(caught.exception.status, 503)
        self._legacy(text="{not json")
        with self.assertRaises(JobError):
            accounts.accounts_path()

    def test_a_ca_home_names_its_own_store_and_nothing_is_copied(self):
        from src.server import accounts

        self._legacy()
        os.environ["CA_HOME"] = str(Path(self.tmp.name) / "ca")
        own = accounts.accounts_path()
        self.assertFalse(own.exists())
        self.assertFalse(accounts.accounts_initialized())


class MergedServerBehaviourTests(unittest.TestCase):
    """Two decisions of the merge, pinned so a later change is deliberate."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": self.tmp.name,
                                      "CA_HOME": str(Path(self.tmp.name) / "ca"),
                                      "ROGUE_PLAY_HOT": str(Path(self.tmp.name) / "hot")})
        env.start()
        self.addCleanup(env.stop)
        self.server = serve(port=0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def request(self, path, method="GET", payload=None, token=None):
        headers = {"Authorization": "Bearer " + token} if token else {}
        raw = None if payload is None else json.dumps(payload).encode()
        req = urllib.request.Request(self.base + path, data=raw, headers=headers, method=method)
        try:
            response = urllib.request.urlopen(req)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            return response.status

    def test_health_ignores_a_bad_token_on_loopback_as_ca_does(self):
        # Rogue Play's /health answered 401 to a bad bearer; the merged server keeps CA's open /health.
        bootstrap_overseer("overseer")
        self.assertEqual(self.request("/health", token="not-a-token"), 200)

    def test_a_bad_export_job_body_does_not_start_the_pipeline_supervisor(self):
        self.assertIsNone(self.server._supervisor)
        self.assertEqual(self.request("/extract/export-job", "POST", {}), 400)
        self.assertIsNone(self.server._supervisor)

