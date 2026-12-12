"""``ca`` behaviour no golden fixture records: clap's ``help`` subcommand chain, ``anyhow``'s
``Caused by:`` block for store errors, and which home the TUI and the bot tokens see.

Expected bytes were captured from the Rust ``ca`` (clap 4.6) with a temp ``HOME`` and ``CA_HOME``.
"""

from __future__ import annotations

import io
import os
import sqlite3
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from src.agents import workers
from src.agents.cli.command import tui_command
from src.agents.cli.errors import CliError, report, sqlite_errstr
from src.agents.cli.main import main
from src.agents.store.errors import StoreError


class Sandbox(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="ca-cli-chains-")
        self.addCleanup(tmp.cleanup)
        self.addCleanup(workers.stop_all)
        self.root = Path(tmp.name)
        self.hub_home = self.root / "hub"
        self.env = {"PATH": "/usr/bin:/bin", "HOME": str(self.root), "CA_HOME": str(self.hub_home),
                    "CA_SECRET_BACKEND": "file", "ROGUE_PLAY_DATA": str(self.root / "rp-data")}
        patcher = mock.patch.dict(os.environ, self.env)
        patcher.start()
        self.addCleanup(patcher.stop)

    def ca(self, *argv: str, env: dict | None = None) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = main(list(argv), stdin=io.StringIO(), stdout=out, stderr=err,
                    env=self.env if env is None else env, cwd=self.root)
        return code, out.getvalue(), err.getvalue()


HELP_PAGE = ("Print this message or the help of the given subcommand(s)\n\n"
             "Usage: {path} [COMMAND]...\n\n"
             "Arguments:\n  [COMMAND]...  Print help for the subcommand(s)\n")


class HelpSubcommandTests(Sandbox):
    """``Parser::parse_help_subcommand``: ``help`` is itself a step on the walk."""

    def test_help_of_help_prints_the_help_subcommands_page(self) -> None:
        for argv, path in ((("help", "help"), "ca help"),
                           (("memory", "help", "help"), "ca memory help"),
                           (("msg", "help", "help"), "ca msg help"),
                           (("help", "msg", "help"), "ca msg help"),
                           (("help", "memory", "help"), "ca memory help")):
            with self.subTest(argv=argv):
                self.assertEqual(self.ca(*argv), (0, HELP_PAGE.format(path=path), ""))

    def test_a_name_after_help_is_refused_with_its_usage_and_no_try_help(self) -> None:
        self.assertEqual(self.ca("help", "help", "memory"),
                         (2, "", "error: unrecognized subcommand 'memory'\n\nUsage: ca help [COMMAND]...\n"))
        self.assertEqual(self.ca("help", "msg", "help", "send"),
                         (2, "", "error: unrecognized subcommand 'send'\n\nUsage: ca msg help [COMMAND]...\n"))
        self.assertEqual(self.ca("help", "help", "help"),
                         (2, "", "error: unrecognized subcommand 'help'\n\nUsage: ca help [COMMAND]...\n"))

    def test_a_name_under_a_leaf_keeps_the_leaf_usage_and_try_help(self) -> None:
        self.assertEqual(self.ca("msg", "help", "send", "help"), (2, "", (
            "error: unrecognized subcommand 'help'\n\n"
            "Usage: ca msg send [OPTIONS] --from <FROM> --to <TO> <BODY>\n\n"
            "For more information, try '--help'.\n")))

    def test_ordinary_help_walks_still_print_the_target_page(self) -> None:
        code, out, err = self.ca("help", "msg", "send")
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.startswith("Usage: ca msg send [OPTIONS] --from <FROM> --to <TO> <BODY>\n"), out)
        self.assertEqual(self.ca("help")[1], self.ca("--help")[1])


class CausedByTests(Sandbox):
    """``HubError::{Sqlite, Io}`` wrap their library error (``#[from]``), so ``anyhow`` prints a chain."""

    def test_a_hub_db_that_is_not_a_database(self) -> None:
        # libsqlite3-sys 0.39 (Cargo.lock): ``code_to_str`` is ``sqlite3_errstr``. The ca built before
        # that bump (2026-11-29) printed the older table's "File opened that is not a database file".
        self.hub_home.mkdir()
        (self.hub_home / "hub.db").write_bytes(b"\x8f garbage " * 400)
        self.assertEqual(self.ca("agents"), (1, "", (
            "Error: sqlite: file is not a database\n\nCaused by:\n"
            "    0: file is not a database\n"
            "    1: Error code 26: file is not a database\n")))

    def test_a_home_that_is_a_regular_file(self) -> None:
        blocker = self.root / "a-file"
        blocker.write_text("x")
        self.assertEqual(self.ca("--home", str(blocker), "agents"), (1, "", (
            "Error: io: File exists (os error 17)\n\nCaused by:\n    File exists (os error 17)\n")))

    def test_invalid_and_not_found_have_no_source(self) -> None:
        self.assertEqual(report(StoreError("invalid", "x")), "Error: invalid argument: x\n")
        self.assertEqual(report(StoreError("not_found", "y")), "Error: not found: y\n")

    def test_a_sqlite_error_without_an_ffi_code_has_one_cause(self) -> None:
        self.assertEqual(report(StoreError("sqlite", "Query returned no rows")),
                         "Error: sqlite: Query returned no rows\n\nCaused by:\n    Query returned no rows\n")

    def test_a_wrapped_constraint_error_names_the_extended_code(self) -> None:
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)  # an unclosed connection warns inside whichever test the GC hits next
        conn.execute("CREATE TABLE t (id TEXT PRIMARY KEY)")
        conn.execute("INSERT INTO t VALUES ('a')")
        try:
            try:
                conn.execute("INSERT INTO t VALUES ('a')")
            except sqlite3.Error as exc:
                raise StoreError("sqlite", str(exc)) from exc
        except StoreError as err:
            text = report(err)
        self.assertEqual(text, "Error: sqlite: UNIQUE constraint failed: t.id\n\nCaused by:\n"
                               "    0: UNIQUE constraint failed: t.id\n"
                               "    1: Error code 1555: constraint failed\n")

    def test_cli_context_keeps_its_single_cause(self) -> None:
        self.assertEqual(report(CliError("a", "b")), "Error: a\n\nCaused by:\n    b\n")

    def test_sqlite_errstr_table(self) -> None:
        self.assertEqual(sqlite_errstr(26), "file is not a database")
        self.assertEqual(sqlite_errstr(2067), "constraint failed")
        self.assertEqual(sqlite_errstr(516), "abort due to ROLLBACK")
        self.assertEqual(sqlite_errstr(2), "unknown error")
        self.assertEqual(sqlite_errstr(5), "database is locked")


class HomeTests(Sandbox):
    def test_tui_gets_the_resolved_home_when_neither_flag_nor_env_names_one(self) -> None:
        """With no ``--home`` and no ``CA_HOME`` the CLI's hub is ``$ROGUE_PLAY_DATA/ca``; the TUI must
        be told, or it would fall back to its own default and open another hub."""
        fake = self.root / "ca-tui"
        fake.write_text("#!/bin/sh\nexit 0\n")
        fake.chmod(0o755)
        env = {k: v for k, v in self.env.items() if k != "CA_HOME"}
        env["CA_TUI_BIN"] = str(fake)
        os.environ.pop("CA_HOME")
        calls = []
        with mock.patch.object(tui_command.os, "execv", lambda path, argv: calls.append(argv)):
            code, _, err = self.ca("tui", env=env)
        self.assertEqual(code, 0, err)
        home = self.root / "rp-data" / "ca"
        self.assertEqual(calls, [[str(fake), f"--home={home}"]])
        self.assertTrue((home / "hub.db").is_file())

    def test_bot_token_reads_secrets_under_the_callers_ca_home_not_home_flag(self) -> None:
        """``secret/file_backend.rs`` roots the vault at ``default_hub_home()`` (``CA_HOME``)."""
        seen: dict[str, object] = {}

        class Bindings:
            @classmethod
            def open(cls, data_dir):
                seen["bindings"] = Path(data_dir)
                return cls()

            def bound_users(self):
                return []

        def resolve_bot_token():
            seen["token_ca_home"] = os.environ.get("CA_HOME")
            return None

        remote = types.ModuleType("src.agents.remote")
        remote.BindingStore = Bindings
        remote.resolve_bot_token = resolve_bot_token
        other = self.root / "other-hub"
        with mock.patch.dict("sys.modules", {"src.agents.remote": remote}):
            self.assertEqual(self.ca("--home", str(other), "telegram", "status"),
                             (0, "token: missing\nbound: none\n", ""))
        self.assertEqual(seen, {"bindings": other, "token_ca_home": str(self.hub_home)})
        self.assertEqual(os.environ.get("CA_HOME"), str(self.hub_home))


if __name__ == "__main__":
    unittest.main()
