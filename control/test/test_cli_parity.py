"""Rust ``ca`` parity: clap's short-flag rule, non-UTF-8 argv, a literal ``--home``, and the
hub open error.

Expected text was read from the Rust ``ca`` (clap 4.6.6) and, for the open error's last line,
libsqlite3-sys 0.39.1's ``sqlite3_errstr`` wording.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.agents.cli import clap
from src.agents.cli.command.harness import codex_transcript_metadata, recent_json_lines
from src.agents.cli.helpers import path_join
from src.agents.cli.main import HomePath, main, tree
from src.agents.cli.output import lossy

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


APPEND_USAGE = "Usage: ca journal append [OPTIONS] --agent <AGENT> <ENTRY>"
TRY_HELP = "\n\nFor more information, try '--help'.\n"


class NonUtf8ArgvTest(unittest.TestCase):
    """clap reads argv as ``OsString``: a ``String`` value that is not UTF-8 is refused
    (``Error::invalid_utf8``) when its arg resolves; anything echoed back prints lossily.
    Python holds the bytes as ``surrogateescape`` (``\\xff`` is ``\\udcff``)."""

    def ca(self, *argv: str) -> tuple[int, str, str]:
        with tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
            out, err = io.StringIO(), io.StringIO()
            code = main(["--home", f"{tmp}/h", *argv], stdout=out, stderr=err,
                        env={"HOME": tmp, "PATH": "/usr/bin:/bin"}, cwd=Path(tmp))
            return code, out.getvalue().replace(tmp, "<T>"), err.getvalue().replace(tmp, "<T>")

    def refused(self, usage: str) -> tuple[int, str, str]:
        return 2, "", f"error: invalid UTF-8 was detected in one or more arguments\n\n{usage}{TRY_HELP}"

    def test_string_values_are_refused_with_the_command_usage(self) -> None:
        cases = [
            (["journal", "append", "--agent", "a", "[\udcff]"], APPEND_USAGE),  # was a traceback
            (["journal", "append", "--agent", "\udcff", "x"], APPEND_USAGE),
            (["journal", "append", "--agent=\udcff", "x"], APPEND_USAGE),
            (["journal", "append", "--agent", "a", "--shared", "--topic", "\udcff", "x"], APPEND_USAGE),
            # Resolved at the end of the parse, before the missing-argument check.
            (["journal", "append", "--agent", "\udcff"], APPEND_USAGE),
            (["journal", "append", "\udcff"], APPEND_USAGE),
            # --help resolves the pending value first.
            (["journal", "append", "--agent", "\udcff", "--help"], APPEND_USAGE),
            (["task", "create", "--title", "t", "--steps", "[\udcff]"],
             "Usage: ca task create [OPTIONS] --title <TITLE> --steps <STEPS>"),
            (["tool", "run", "echo", "\udcff"], "Usage: ca tool run [OPTIONS] <PROGRAM> [ARGS]..."),
            (["journal", "list", "--limit", "\udcff"], "Usage: ca journal list [OPTIONS]"),
            (["review", "finding", "--reviewer", "r", "--severity", "\udcff", "--origin", "clarification"],
             "Usage: ca review finding [OPTIONS] --reviewer <REVIEWER> --severity <SEVERITY> --origin <ORIGIN>"),
        ]
        for argv, usage in cases:
            with self.subTest(argv=argv):
                self.assertEqual(self.ca(*argv), self.refused(usage))

    def test_echoed_arguments_print_lossily(self) -> None:
        self.assertEqual(self.ca("\udcff"), (2, "", "error: unrecognized subcommand '\ufffd'\n\n"
                                                    "Usage: ca [OPTIONS] <COMMAND>" + TRY_HELP))
        self.assertEqual(self.ca("journal", "append", "-\udcff", "x"), (
            2, "", "error: unexpected argument '-\ufffd' found\n\n  tip: to pass '-\ufffd' as a value, "
                   "use '-- -\ufffd'\n\n" + APPEND_USAGE + TRY_HELP))
        # A truncated sequence is one replacement character, as from_utf8_lossy.
        self.assertEqual(self.ca("journal", "append", "--agent", "a", "x", "\udce2\udc82"), (
            2, "", "error: unexpected argument '\ufffd' found\n\n" + APPEND_USAGE + TRY_HELP))

    def test_a_swallowed_value_error_still_counts_as_used(self) -> None:
        """``start_custom_arg`` marks the arg before its value parses: the usage is the smart one."""
        for argv in (["journal", "append", "\udcff", "--bogus"],
                     ["journal", "append", "--agent", "\udcff", "--bogus", "x"]):
            with self.subTest(argv=argv):
                self.assertEqual(self.ca(*argv), (
                    2, "", "error: unexpected argument '--bogus' found\n\n  tip: to pass '--bogus' as a value, "
                           "use '-- --bogus'\n\nUsage: ca journal append --agent <AGENT> <ENTRY>" + TRY_HELP))

    def test_path_values_are_kept_and_display_lossily(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
            out, err = io.StringIO(), io.StringIO()
            code = main(["--home", f"{tmp}/h\udcff", "init"], stdout=out, stderr=err,
                        env={"HOME": tmp, "PATH": "/usr/bin:/bin"}, cwd=Path(tmp))
            self.assertEqual((code, out.getvalue(), err.getvalue()), (0, f"initialized hub at {tmp}/h\ufffd\n", ""))
            self.assertTrue(os.path.isfile(os.path.join(os.fsencode(tmp), b"h\xff", b"hub.db")))

    def test_bool_values_compare_bytes(self) -> None:
        """``BoolValueParser`` matches the ``OsStr``: an invalid value, shown lossily."""
        self.assertEqual(self.ca("wake", "policy", "--set-default-gate", "\udcff"), (
            2, "", "error: invalid value '\ufffd' for '--set-default-gate <SET_DEFAULT_GATE>'\n"
                   "  [possible values: true, false]\n\nFor more information, try '--help'.\n"))

    def test_a_non_utf8_home_is_stored_lossily(self) -> None:
        """record_audit_event stores ``to_string_lossy()``; the files stay under the real bytes."""
        with tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
            env = {"HOME": tmp, "PATH": "/usr/bin:/bin"}
            home = f"{tmp}/h\udcff"
            self.assertEqual(main(["--home", home, "agent", "register", "rev", "--name", "Rev"], stdout=io.StringIO(),
                                  stderr=io.StringIO(), env=env, cwd=Path(tmp)), 0)
            out, err = io.StringIO(), io.StringIO()
            code = main(["--home", home, "review", "finding", "--reviewer", "rev", "--severity", "note",
                         "--origin", "clarification"], stdout=out, stderr=err, env=env, cwd=Path(tmp))
            self.assertEqual((code, err.getvalue()), (0, ""))
            row = json.loads(out.getvalue())
            self.assertEqual((row["root_path"], row["path"]), (f"{tmp}/h\ufffd", f"{tmp}/h\ufffd"))
            self.assertTrue(os.path.isfile(os.path.join(os.fsencode(tmp), b"h\xff", b"hub.db")))

    def test_tool_request_paths_are_lossy(self) -> None:
        """``cwd.to_string_lossy()``: the request names a directory that does not exist, so the
        spawn fails as in Rust (not a traceback)."""
        with tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
            os.mkdir(os.path.join(os.fsencode(tmp), b"d\xff"))
            out, err = io.StringIO(), io.StringIO()
            code = main(["--home", f"{tmp}/h", "tool", "run", "--cwd", f"{tmp}/d\udcff", "echo", "hi"], stdout=out,
                        stderr=err, env={"HOME": tmp, "PATH": "/usr/bin:/bin"}, cwd=Path(tmp))
            self.assertEqual((code, out.getvalue(), err.getvalue()),
                             (1, "", "Error: failed to spawn `echo`: No such file or directory (os error 2)\n"))

    def test_lossy(self) -> None:
        self.assertEqual(lossy("plain"), "plain")
        self.assertEqual(lossy("a\udcff\udcfeb"), "a\ufffd\ufffdb")
        self.assertEqual(lossy("\udce2\udc82!"), "\ufffd!")
        self.assertEqual(lossy("\ud800"), "\ufffd\ufffd\ufffd")  # not an escaped byte: no traceback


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

    def test_paths_under_the_home_keep_its_text(self) -> None:
        """``data_dir.join(..)`` on the PathBuf as given (Rust ``ca`` output for each form)."""
        for home in ("./h/", "h//", "h/./x"):
            with self.subTest(home=home), tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
                cwd = Path(tmp)
                done = self.ca(cwd, "--home", home, "journal", "append", "--agent", "a", "entry")
                self.assertEqual((done.returncode, done.stdout, done.stderr),
                                 (0, f"appended to {path_join(home, 'journals')}/a/journal.md\n", ""))
                done = self.ca(cwd, "--home", home, "export-markdown")
                self.assertEqual(done.stdout, f"exported to {path_join(home, 'markdown')}/shared_memory.md\n")
                done = self.ca(cwd, "--home", home, "export-markdown", "--out", "./o/")
                self.assertEqual(done.stdout, "exported to ./o/shared_memory.md\n")
                self.assertTrue((cwd / "o" / "shared_memory.md").is_file())

    def test_review_rows_store_the_home_as_given(self) -> None:
        """record_review_finding(_corrected) pass self.data_dir: root_path and path are './h/'."""
        with tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
            cwd = Path(tmp)
            self.assertEqual(self.ca(cwd, "--home", "./h/", "agent", "register", "rev", "--name", "Rev").returncode, 0)
            done = self.ca(cwd, "--home", "./h/", "review", "finding", "--reviewer", "rev", "--severity", "note",
                           "--origin", "clarification")
            self.assertEqual(done.returncode, 0, done.stderr)
            finding = json.loads(done.stdout)
            self.assertEqual((finding["root_path"], finding["path"]), ("./h/", "./h/"))
            done = self.ca(cwd, "--home", "./h/", "review", "correct", "--finding-id", finding["id"], "--reason", "y")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual((json.loads(done.stdout)["root_path"], json.loads(done.stdout)["path"]), ("./h/", "./h/"))
            done = self.ca(cwd, "--home", "h//", "audit", "list")
            rows = [(e["operation"], e["root_path"]) for e in json.loads(done.stdout)
                    if e["operation"].startswith("review.")]
            self.assertEqual(sorted(rows), [("review.finding", "./h/"), ("review.finding_corrected", "./h/")])

    def test_tool_cwd_not_found_names_the_joined_text(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
            done = self.ca(Path(tmp), "--home", "./h/", "tool", "run", "--cwd", "./nope/", "echo", "hi")
            self.assertEqual((done.returncode, done.stdout), (1, ""))
            real = os.path.realpath(tmp)
            self.assertTrue(done.stderr.startswith(f"Error: directory not found: {real}/./nope/\n"), done.stderr)


class PaddedHomeDataRootTest(unittest.TestCase):
    """``paths.data_root()`` strips ``CA_HOME``; while a command runs it must still name the hub
    directory for a home with outer whitespace (Rust keeps every file under the store's dir)."""

    HOMES = (" ", " x ", "\tx", "x ", "h", "./h/")

    def test_ca_home_value_survives_the_strip(self) -> None:
        from src.agents.cli.command import ca_home_value
        self.assertEqual(ca_home_value(HomePath.literal(" ")), "./ /")
        self.assertEqual(ca_home_value(HomePath.literal(" x ")), "./ x /")
        self.assertEqual(ca_home_value(HomePath.literal("/abs ")), "/abs /")
        self.assertEqual(ca_home_value(HomePath.literal("./h/")), "./h/")  # unchanged when nothing strips

    def test_data_root_is_the_hub_dir_while_dispatching(self) -> None:
        from unittest import mock
        from src.agents import paths
        from src.agents.cli import command

        seen: list[Path] = []
        with tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
            env = {"HOME": f"{tmp}/home", "ROGUE_PLAY_DATA": f"{tmp}/rp"}
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                with mock.patch.dict(os.environ, env), \
                        mock.patch.object(command, "_dispatch", lambda *a: seen.append(paths.data_root())):
                    for home in (*self.HOMES, f"{tmp}/abs "):
                        with self.subTest(home=home):
                            seen.clear()
                            code = main(["--home", home, "agents"], stdout=io.StringIO(), stderr=io.StringIO(),
                                        env=env, cwd=Path(tmp))
                            self.assertEqual(code, 0)
                            self.assertTrue(os.path.samefile(seen[0], home), (seen, home))
            finally:
                os.chdir(cwd)
            self.assertFalse(Path(tmp, "rp").exists())
            self.assertFalse(Path(tmp, "home").exists())

    def test_worker_log_stays_under_a_padded_home(self) -> None:
        """``memory write`` starts the memory worker, whose log goes under ``data_root()``."""
        for argv, ca_home, hub_dir in (([], " ", " "), (["--home", " x "], None, " x ")):
            with self.subTest(hub_dir=hub_dir), tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
                env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": f"{tmp}/home",
                       "PYTHONPATH": str(CONTROL), "HF_HUB_OFFLINE": "1", "HF_ENDPOINT": "http://127.0.0.1:1"}
                if os.environ.get("CA_WORKER_PYTHON"):
                    env["CA_WORKER_PYTHON"] = os.environ["CA_WORKER_PYTHON"]
                if ca_home is not None:
                    env["CA_HOME"] = ca_home
                run = Path(tmp, "cwd")
                run.mkdir()
                subprocess.run([sys.executable, "-m", "src.agents.cli", *argv, "memory", "write", "--tier",
                                "semantic", "hello"], cwd=run, env=env, capture_output=True, text=True, timeout=300)
                made = sorted(str(p.relative_to(tmp)) for p in Path(tmp).rglob("*") if p.is_file())
                self.assertTrue(made, "the command wrote nothing")
                self.assertEqual([m for m in made if not m.startswith(f"cwd/{hub_dir}/")], [], made)
                self.assertTrue(Path(run, hub_dir, "control", "workers", "memory.log").is_file(), made)


class CreateHomeTest(unittest.TestCase):
    """``HubStore::open`` runs ``fs::create_dir_all`` on the ``--home`` text; ``Path::parent``
    drops trailing ``.`` components, so ``h/.`` fails when ``h`` is new. Each expected result
    was read from the Rust ``ca`` in a fresh directory."""

    IO_ENOENT = ("Error: io: No such file or directory (os error 2)\n\nCaused by:\n"
                 "    No such file or directory (os error 2)\n")

    def test_parent_follows_rust_path_parent(self) -> None:
        from src.agents.cli.dirs import parent
        cases = {b"h/.": b"", b"./h/.": b".", b"h//x/.": b"h", b"h/./x": b"h", b"h/x/./.": b"h",
                 b"h//": b"", b"/h": b"/", b"/": None, b"": None, b".": b"", b"./.": b"", b"h/..": b"h",
                 b"/a/b/": b"/a", b"a/b//c": b"a/b"}
        for raw, want in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(parent(raw), want)

    def ca(self, cwd: Path, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        before = os.getcwd()
        os.chdir(cwd)
        try:
            code = main(list(argv), stdout=out, stderr=err, env={"HOME": str(cwd), "PATH": "/usr/bin:/bin"}, cwd=cwd)
        finally:
            os.chdir(before)
        return code, out.getvalue(), err.getvalue()

    def tree(self, cwd: Path) -> list[str]:
        return sorted(str(p.relative_to(cwd)) for p in cwd.rglob("*"))

    def test_trailing_dot_homes_fail_as_rust(self) -> None:
        cases = [("h/.", "init", []), ("./h/.", "init", []), ("h//x/.", "agents", ["h"]), ("h/x/./.", "init", ["h"])]
        for home, cmd, made in cases:
            with self.subTest(home=home), tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
                self.assertEqual(self.ca(Path(tmp), "--home", home, cmd), (1, "", self.IO_ENOENT))
                self.assertEqual(self.tree(Path(tmp)), made)

    def test_other_dot_forms_open(self) -> None:
        for home, hub in (("h/./x", "h/x"), ("h/../y", "y"), (".", "."), ("./.", "."), ("h/..", ".")):
            with self.subTest(home=home), tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
                self.assertEqual(self.ca(Path(tmp), "--home", home, "init"), (0, f"initialized hub at {home}\n", ""))
                self.assertTrue((Path(tmp) / hub / "hub.db").is_file())
        with tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:  # h/. once h exists
            (Path(tmp) / "h").mkdir()
            self.assertEqual(self.ca(Path(tmp), "--home", "h/.", "init")[0], 0)

    def test_not_a_directory(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
            (Path(tmp) / "f").write_text("x")
            self.assertEqual(self.ca(Path(tmp), "--home", "f/x", "init"),
                             (1, "", "Error: io: Not a directory (os error 20)\n\nCaused by:\n"
                                     "    Not a directory (os error 20)\n"))


class JournalIdDivergenceTest(unittest.TestCase):
    """A documented divergence, not parity: store/journal.py (not this lane's file) refuses an
    agent id that is not a plain relative name. The Rust ``ca`` appends for every one of these
    (``''`` -> h/journals/journal.md, ``..`` -> h/journal.md, ``a//b`` -> h/journals/a/b/...).
    This pins the Python refusal so a fix in the store shows up here and in test_cli_golden."""

    def test_refused_ids(self) -> None:
        for agent in ("", ".", "..", "./a", "a//b", "../escape", "/abs"):
            with self.subTest(agent=agent), tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:
                out, err = io.StringIO(), io.StringIO()
                code = main(["--home", f"{tmp}/h", "journal", "append", "--agent", agent, "x"], stdout=out,
                            stderr=err, env={"HOME": tmp, "PATH": "/usr/bin:/bin"}, cwd=Path(tmp))
                self.assertEqual((code, out.getvalue(), err.getvalue()),
                                 (1, "", f"Error: invalid argument: journal agent id is not a plain relative name: "
                                         f"{agent}\n"))
                self.assertEqual(list(Path(tmp).rglob("*.md")), [])
        with tempfile.TemporaryDirectory(prefix="ca-home-") as tmp:  # a nested relative id is fine in both
            code = main(["--home", f"{tmp}/h", "journal", "append", "--agent", "a/b", "x"], stdout=io.StringIO(),
                        stderr=io.StringIO(), env={"HOME": tmp, "PATH": "/usr/bin:/bin"}, cwd=Path(tmp))
            self.assertEqual(code, 0)
            self.assertTrue(Path(tmp, "h", "journals", "a", "b", "journal.md").is_file())


class HomePathTest(unittest.TestCase):
    def test_prints_as_given_and_compares_normalised(self) -> None:
        home = HomePath.literal("./h/")
        self.assertEqual((str(home), os.fspath(home)), ("./h/", "./h/"))
        self.assertEqual(home, Path("h"))
        self.assertEqual(Path("h"), home)
        self.assertEqual(home, HomePath.literal("h//"))
        self.assertNotEqual(home, Path("x"))
        self.assertEqual(hash(home), hash(Path("h")))
        self.assertEqual({home: 1}.get(Path("h")), 1)
        self.assertLess(home, Path("i"))
        self.assertEqual(str(home / "journals"), "h/journals")
        raw = HomePath.literal("h\udcff/")
        self.assertEqual((str(raw), os.fspath(raw), os.fspath(Path(raw))), ("h\ufffd/", "h\udcff/", "h\udcff"))

    def test_path_join(self) -> None:
        """``Path::push``: a separator only when the text does not end in one; absolute replaces."""
        self.assertEqual(path_join("./h/", "a", "b"), "./h/a/b")
        self.assertEqual(path_join("h//", "a"), "h//a")
        self.assertEqual(path_join("h/./x", "a"), "h/./x/a")
        self.assertEqual(path_join("h", "/abs", "a"), "/abs/a")
        self.assertEqual(path_join("", "a"), "a")
        self.assertEqual(path_join(" ", "a"), " /a")


class HarnessJsonLinesTest(unittest.TestCase):
    """``serde_json::from_str::<Value>`` on each line (``harness/mod.rs``)."""

    def write(self, text: str) -> Path:
        tmp = tempfile.TemporaryDirectory(prefix="ca-harness-")
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "t.jsonl"
        path.write_text(text, encoding="utf-8")
        return path

    def test_recent_json_lines_trims_as_rust_and_skips_what_serde_refuses(self) -> None:
        path = self.write('{"a":1}\n'
                          '\x1c{"b":2}\n'  # not Unicode White_Space: str::trim keeps it, serde refuses
                          '\u00a0{"c":3}\u3000\n'  # White_Space: trimmed
                          '{"d":"\\ud800"}\n'  # lone surrogate: serde error, skipped
                          '  {"e":"\\ud83d\\ude00"}\r\n'
                          '{"f":1,}\n')
        self.assertEqual(recent_json_lines(path, 10), [{"a": 1}, {"c": 3}, {"e": "\U0001f600"}])
        self.assertEqual(recent_json_lines(path, 2), [{"e": "\U0001f600"}])

    def test_codex_metadata_reads_lines_untrimmed(self) -> None:
        meta = '{"type":"session_meta","payload":{"cwd":"/w\\ud83d\\ude00","session_id":"s"}}'
        path = self.write("\u00a0" + meta.replace('"s"', '"skip"') + "\n"  # serde's whitespace is ASCII only
                          + '{"type":"session_meta","payload":{"cwd":"\\udc00","session_id":"x"}}\n'
                          + " " + meta + "\n")
        self.assertEqual(codex_transcript_metadata(path), ("/w\U0001f600", "s"))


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
