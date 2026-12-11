"""Rust ``ca`` parity: clap's short-flag rule, a literal ``--home``, and the hub open error.

Expected text was read from the Rust ``ca`` (clap 4.6.6) and, for the open error's last line,
libsqlite3-sys 0.39.1's ``sqlite3_errstr`` wording.
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.agents.cli import clap
from src.agents.cli.main import main, tree

CONTROL = Path(__file__).resolve().parents[1]


class ShortFlagsTest(unittest.TestCase):
    """``Parser::parse_short_arg``: a hyphen-accepting positional takes ``-x`` only when some
    character of it is not a known short flag."""

    def parse(self, *argv: str) -> clap.Matches:
        return clap.parse(tree(), list(argv), env={})

    def help_text(self, *argv: str) -> str:
        with self.assertRaises(clap.ClapError) as caught:
            self.parse(*argv)
        self.assertTrue(caught.exception.to_stdout)
        return caught.exception.text

    def run_args(self, *argv: str) -> list[str]:
        sub = self.parse(*argv).subcommand[1].subcommand[1]
        return [sub.get("program"), *(sub.get("args") or [])]

    def test_known_short_flags_win_over_a_hyphen_positional(self) -> None:
        for argv in (("tool", "run", "echo", "-h"), ("tool", "run", "echo", "-hh"), ("tool", "run", "-h")):
            with self.subTest(argv=argv):
                self.assertTrue(self.help_text(*argv).startswith("Run a PATH program with explicit argv"))

    def test_unknown_characters_make_a_value(self) -> None:
        self.assertEqual(self.run_args("tool", "run", "echo", "-hx"), ["echo", "-hx"])
        self.assertEqual(self.run_args("tool", "run", "echo", "-h=1"), ["echo", "-h=1"])
        self.assertEqual(self.run_args("tool", "run", "echo", "x", "-h"), ["echo", "x", "-h"])
        self.assertEqual(self.run_args("tool", "run", "echo", "--", "-h"), ["echo", "-h"])


class LiteralHomeTest(unittest.TestCase):
    """``--home`` / ``CA_HOME`` are a ``PathBuf`` used as given: no strip, no normalising."""

    def ca(self, cwd: Path, *argv: str, ca_home: str | None = None) -> subprocess.CompletedProcess:
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(cwd), "PYTHONPATH": str(CONTROL)}
        if ca_home is not None:
            env["CA_HOME"] = ca_home
        return subprocess.run([sys.executable, "-m", "src.agents.cli", *argv], cwd=cwd, env=env,
                              capture_output=True, text=True, timeout=120)

    def test_blank_ca_home_is_a_directory_name(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
            done = self.ca(Path(tmp), "init", ca_home=" ")
            self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "initialized hub at  \n", ""))
            self.assertTrue((Path(tmp) / " " / "hub.db").is_file())

    def test_home_prints_as_typed(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
            done = self.ca(Path(tmp), "--home", "./h/", "init", ca_home=str(Path(tmp) / "unused"))
            self.assertEqual((done.returncode, done.stdout), (0, "initialized hub at ./h/\n"))
            self.assertTrue((Path(tmp) / "h" / "hub.db").is_file())


class OpenErrorTest(unittest.TestCase):
    def test_cantopen_names_the_database_path(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
            home = Path(tmp) / "H"
            (home / "hub.db").mkdir(parents=True)
            out, err = io.StringIO(), io.StringIO()
            code = main(["--home", str(home), "agents"], stdout=out, stderr=err,
                        env={"HOME": tmp, "PATH": "/usr/bin:/bin"}, cwd=Path(tmp))
            db = f"{home}/hub.db"
            self.assertEqual(code, 1)
            self.assertEqual(out.getvalue(), "")
            self.assertEqual(err.getvalue(),
                             f"Error: sqlite: unable to open database file: {db}\n\nCaused by:\n"
                             f"    0: unable to open database file: {db}\n"
                             "    1: Error code 14: unable to open database file\n")


if __name__ == "__main__":
    unittest.main()
