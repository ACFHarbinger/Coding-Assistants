"""Accounts: bootstrap, roles, enable/disable, tokens and the access log."""

from __future__ import annotations

import json

from src.server import accounts
from src.shared.errors import JobError

from support import TempHome


class AccountsTest(TempHome):
    def test_store_lives_under_the_data_root(self) -> None:
        self.assertEqual(accounts.accounts_path(), self.home / "control" / "accounts.json")
        self.assertEqual(accounts.access_log_path(), self.home / "control" / "access.jsonl")

    def test_first_account_bootstrap(self) -> None:
        self.assertFalse(accounts.accounts_initialized())
        self.assertEqual(accounts.authenticate(""), {"name": "local", "role": "overseer"})
        token = accounts.bootstrap_overseer("cross")
        self.assertTrue(accounts.accounts_initialized())
        self.assertEqual(accounts.accounts_path().stat().st_mode & 0o777, 0o600)
        self.assertEqual(accounts.authenticate(f"Bearer {token}"), {"name": "cross", "role": "overseer"})
        with self.assertRaises(JobError) as again:
            accounts.bootstrap_overseer("other")
        self.assertEqual(again.exception.status, 409)
        with self.assertRaises(JobError) as anonymous:
            accounts.authenticate("")
        self.assertEqual(anonymous.exception.status, 401)
        log = [json.loads(line) for line in accounts.access_log_path().read_text().splitlines()]
        self.assertEqual([(r["who"], r["what"], r["outcome"]) for r in log],
                         [("local-bootstrap", "bootstrap-overseer", "attempt"),
                          ("cross", "bootstrap-overseer", "created")])

    def test_roles_and_enable(self) -> None:
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")
        self.assertEqual(accounts.authenticate(f"Bearer {partner['token']}")["role"], "partner")
        with self.assertRaises(JobError) as denied:
            accounts.require_role({"name": "pat", "role": "partner"})
        self.assertEqual(denied.exception.status, 403)
        accounts.set_enabled("pat", False)
        with self.assertRaises(JobError):
            accounts.authenticate(f"Bearer {partner['token']}")
        again = accounts.set_enabled("pat", True)
        self.assertNotEqual(again["token"], partner["token"])  # every save rotates the token
        self.assertEqual(accounts.list_accounts(), [
            {"name": "cross", "role": "overseer", "enabled": True},
            {"name": "pat", "role": "partner", "enabled": True}])
        self.assertNotIn("token", json.dumps(accounts.list_accounts()))

    def test_last_overseer_stays(self) -> None:
        accounts.bootstrap_overseer("cross")
        for call in (lambda: accounts.set_enabled("cross", False),
                     lambda: accounts.save_account("cross", "partner")):
            with self.assertRaises(JobError) as refused:
                call()
            self.assertEqual(refused.exception.status, 409)
        with self.assertRaises(JobError) as missing:
            accounts.set_enabled("nobody", True)
        self.assertEqual(missing.exception.status, 404)

    def test_bad_input(self) -> None:
        for name, role in (("bad name", "overseer"), ("x" * 65, "overseer"), ("ok", "root"), (3, "overseer")):
            with self.assertRaises(JobError):
                accounts.save_account(name, role)

    def test_loose_file_mode_is_refused(self) -> None:
        accounts.bootstrap_overseer("cross")
        accounts.accounts_path().chmod(0o644)
        with self.assertRaises(JobError) as refused:
            accounts.authenticate("Bearer x")
        self.assertEqual(refused.exception.status, 503)
