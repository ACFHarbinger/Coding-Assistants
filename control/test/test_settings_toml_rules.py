"""toml_edit's refusals that tomllib lacks: i64 range, nesting limit, table rules.

Every expected text here comes from reading toml_edit 0.22.27 and winnow 0.7.15, not
from a cargo run; fixtures/golden has no such case.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from src.agents.routes import settings as family
from src.agents.settings import SettingsStore, toml_read, toml_rules
from src.shared.request import Request

HEAD = "schema_version = 1\n\n[storage]\nbackup_retention = 3\n\n"
FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "golden" / "keyring_settings"


def _frame(line: int, column: int, content: str, message: str) -> str:
    """toml_edit's frame, as tests write it; ``column`` is one-based."""
    pad = " " * (len(str(line)) + 1)
    return (
        f"invalid settings: TOML parse error at line {line}, column {column}\n"
        f"{pad}|\n{line} | {content}\n{pad}|{' ' * column}^\n{message}\n"
    )


class TempHome(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)
        env = mock.patch.dict(os.environ, {"CA_HOME": str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(self._tmp.cleanup)

    def open(self, text: str) -> SettingsStore:
        (self.home / "settings.toml").write_text(text, encoding="utf-8")
        return SettingsStore.open()

    def invalid(self, text: str) -> str:
        """Open ``text``: it must be invalid and answer with the defaults."""
        store = self.open(text)
        self.assertEqual(store.load.status, "invalid", text[:80])
        self.assertEqual(store.document, {})
        defaults = SettingsStore.open(self.home / "none.toml").effective()
        self.assertEqual(store.effective(), defaults)
        return store.load.reason or ""

    def loaded(self, text: str) -> SettingsStore:
        store = self.open(text)
        self.assertEqual(store.load.status, "loaded", store.load.reason)
        return store


class NeverRaisesTest(TempHome):
    """tomllib raises ValueError / RecursionError here; Rust reports invalid."""

    def test_integer_over_4300_digits(self) -> None:
        reason = self.invalid(HEAD + "x = " + "1" * 5000)
        self.assertTrue(reason.startswith("invalid settings: TOML parse error at line 6, column 5\n"))
        self.assertTrue(reason.endswith("\n  |     ^\nnumber too large to fit in target type\n"))
        # The same message as an integer that is merely past i64.
        short = self.invalid(HEAD + "x = " + "1" * 20)
        self.assertEqual(short, _frame(6, 5, "x = " + "1" * 20, toml_rules.TOO_LARGE))

    def test_deep_arrays_and_inline_tables(self) -> None:
        for text in (
            HEAD + "x = " + "[" * 1000 + "]" * 1000,
            HEAD + "x = " + "{a=" * 1000 + "1" + "}" * 1000,
        ):
            with self.subTest(text[len(HEAD) : len(HEAD) + 8]):
                reason = self.invalid(text)
                self.assertTrue(reason.endswith("^\nrecursion limit exceeded\n"), reason[-80:])
        reason = self.invalid(HEAD + "x = " + "[" * 1000 + "]" * 1000)
        # The 80th bracket: "x = " is four columns, then 79 brackets.
        self.assertIn("TOML parse error at line 6, column 84\n", reason)

    def test_under_a_low_recursion_limit(self) -> None:
        # tomllib's RecursionError depends on the caller's stack; the answer must not.
        old = sys.getrecursionlimit()
        sys.setrecursionlimit(300)
        try:
            with self.assertRaises(toml_read.TomlSyntaxError) as caught:
                toml_read.loads(HEAD + "x = " + "[" * 150 + "]" * 150)
        finally:
            sys.setrecursionlimit(old)
        self.assertTrue(str(caught.exception).endswith("^\nrecursion limit exceeded\n"))

    def test_routes_answer_with_defaults(self) -> None:
        (self.home / "settings.toml").write_text(HEAD + "x = " + "1" * 5000, encoding="utf-8")
        for path in ("/ca/settings/effective", "/ca/settings/load-status",
                     "/ca/settings/profiles", "/ca/settings/harnesses"):
            row = next(r for r in family.ROUTES if r.path == path)
            json.dumps(row.call(Request(args=(), query={})))
        row = next(r for r in family.ROUTES if r.path == "/ca/settings/load-status")
        status = row.call(Request(args=(), query={}))
        self.assertEqual(status["status"], "invalid")
        self.assertTrue(status["reason"].endswith("number too large to fit in target type\n"))
        row = next(r for r in family.ROUTES if r.path == "/ca/settings/effective")
        self.assertEqual(row.call(Request(args=(), query={}))["backup_retention"], 3)


class IntegerRangeTest(TempHome):
    def test_i64_bounds_load(self) -> None:
        self.loaded(HEAD + "future = 9223372036854775807\n")
        self.loaded(HEAD + "future = -9223372036854775808\n")
        self.loaded(HEAD + "future = 0x7FFF_FFFF_FFFF_FFFF\nsmall = 0x0000000000000000001\n")

    def test_past_i64_on_any_key(self) -> None:
        cases = [
            ("future = 9223372036854775808", 6, 10, toml_rules.TOO_LARGE),
            ("future = -9223372036854775809", 6, 10, toml_rules.TOO_SMALL),
            ("future = 0xFFFFFFFFFFFFFFFFFF", 6, 10, toml_rules.TOO_LARGE),
            ("future = 0x8000_0000_0000_0000", 6, 10, toml_rules.TOO_LARGE),
            ("future = [1, { a = 1_000_000_000_000_000_000_000 }]", 6, 20, toml_rules.TOO_LARGE),
        ]
        for line, row, column, message in cases:
            with self.subTest(line):
                self.assertEqual(self.invalid(HEAD + line + "\n"), _frame(row, column, line, message))
        # A key Rust ignores for its type still fails the whole file.
        text = HEAD + "[general]\ndefault_session = 99999999999999999999\n"
        self.assertEqual(
            self.invalid(text),
            _frame(7, 19, "default_session = 99999999999999999999", toml_rules.TOO_LARGE),
        )

    def test_infinite_float(self) -> None:
        self.assertEqual(
            self.invalid(HEAD + "f = 1e999\n"), _frame(6, 5, "f = 1e999", "invalid floating-point number")
        )
        # toml_edit only refuses +inf from a literal; -1e999 and inf are fine.
        self.loaded(HEAD + "f = -1e999\ng = inf\nh = -inf\n")

    def test_earlier_overflow_beats_a_later_syntax_error(self) -> None:
        reason = self.invalid(HEAD + "x = 99999999999999999999\n[broken\n")
        self.assertTrue(reason.endswith("number too large to fit in target type\n"), reason)


class DepthTest(TempHome):
    def test_79_levels_load_and_80_do_not(self) -> None:
        self.loaded(HEAD + "a = " + "[" * 79 + "]" * 79 + "\n")
        reason = self.invalid(HEAD + "a = " + "[" * 80 + "]" * 80 + "\n")
        self.assertIn("TOML parse error at line 6, column 84\n", reason)
        self.assertTrue(reason.endswith("^\nrecursion limit exceeded\n"))
        reason = self.invalid(HEAD + "a = " + "[" * 200 + "]" * 200 + "\n")
        self.assertTrue(reason.endswith("^\nrecursion limit exceeded\n"))

    def test_arrays_and_inline_tables_share_the_count(self) -> None:
        self.loaded(HEAD + "a = " + "[{b = " * 39 + "[1]" + "}]" * 39 + "\n")  # 79
        reason = self.invalid(HEAD + "a = " + "[{b = " * 40 + "1" + "}]" * 40 + "\n")  # 80
        self.assertTrue(reason.endswith("^\nrecursion limit exceeded\n"))

    def test_dotted_keys_of_80_parts(self) -> None:
        key79, key80 = "a" + ".a" * 78, "a" + ".a" * 79
        self.loaded(HEAD + key79 + " = 1\n")
        self.assertEqual(
            self.invalid(HEAD + key80 + " = 1\n"),
            _frame(6, 1, key80 + " = 1", "recursion limit exceeded"),
        )
        self.loaded(HEAD + "[" + key79 + "]\n")
        # The header key's own check: the caret stands just after "[".
        self.assertEqual(
            self.invalid(HEAD + "[" + key80 + "]\n"),
            _frame(6, 2, "[" + key80 + "]", "invalid table header\nrecursion limit exceeded"),
        )
        line = "x = { b = 1, " + key80 + " = 1 }"
        self.assertEqual(
            self.invalid(HEAD + line + "\n"),
            _frame(6, 12, line, "invalid inline table\nexpected `}`"),
        )


class TableRulesTest(TempHome):
    def test_dotted_key_into_a_header_super_table(self) -> None:
        self.assertEqual(
            self.invalid(HEAD + "[a.b.c]\n[a]\nb.d = 1\n"), _frame(8, 1, "b.d = 1", "duplicate key `d`")
        )
        # Through a header's own table, or a dotted table, it is fine.
        self.loaded(HEAD + "[a.b.c]\n[a]\ne.f = 1\n")
        self.loaded(HEAD + "[a]\nb.d = 1\nb.e = 2\n")

    def test_extending_a_value(self) -> None:
        self.assertEqual(
            self.invalid("a = 1\na.b = 2\n").removeprefix("invalid settings: "),
            _frame(2, 1, "a.b = 2", "dotted key `a` attempted to extend non-table type (integer)")
            .removeprefix("invalid settings: "),
        )
        self.assertEqual(
            self.invalid(HEAD + "[a]\nb = 1\n[a.b.c]\n"),
            _frame(
                8, 1, "[a.b.c]",
                "invalid table header\ndotted key `a.b` attempted to extend non-table type (integer)",
            ),
        )
        self.assertTrue(
            self.invalid(HEAD + 'x = { a = "s", a.c = 2 }\n').endswith(
                "\ndotted key `a` attempted to extend non-table type (string)\n"
            )
        )

    def test_inline_duplicates(self) -> None:
        # The caret stands just past "{"; there is no table name.
        for line in ("x = { a = 1, a = 2 }", "x = { a = { b = 1 }, a.c = 2 }", "x = { a.b = 1, a = 2 }"):
            with self.subTest(line):
                self.assertEqual(self.invalid(HEAD + line + "\n"), _frame(6, 6, line, "duplicate key `a`"))

    def test_duplicate_texts(self) -> None:
        self.assertEqual(
            self.invalid(HEAD + '"a b" = 1\n"a b" = 2\n'),
            _frame(7, 1, '"a b" = 2', "duplicate key `a b` in table `storage`"),
        )
        # A repeated header prints the key as toml_edit would write it.
        self.assertEqual(
            self.invalid(HEAD + '["a b"]\n["a b"]\n'),
            _frame(7, 1, '["a b"]', 'invalid table header\nduplicate key `"a b"` in document root'),
        )
        self.assertEqual(
            self.invalid(HEAD + "['a\"b']\n['a\"b']\n"),
            _frame(7, 1, "['a\"b']", "invalid table header\nduplicate key `'a\"b'` in document root"),
        )
        self.assertEqual(
            self.invalid(HEAD + "[a]\nb.d = 1\n[a.b]\n"),
            _frame(8, 1, "[a.b]", "invalid table header\nduplicate key `b` in table `a`"),
        )
        self.assertEqual(
            self.invalid(HEAD + "[a]\n[[a]]\n"),
            _frame(7, 1, "[[a]]", "invalid table header\nduplicate key `a` in document root"),
        )

    def test_syntax_error_in_the_same_statement_wins(self) -> None:
        # toml_edit reads the whole value before it checks the key.
        reason = self.invalid("a = 1\na = [1, 2\n")
        self.assertNotIn("duplicate", reason)

    def test_valid_shapes_still_load(self) -> None:
        self.loaded(
            HEAD
            + "[x.y.z]\n[x.y]\nw = 1\n[x]\nv = 2\n"
            + "[[arr]]\nk = 1\n[arr.sub]\nm = 1\n[[arr]]\nk = 2\n[[arr.list]]\nn = 1\n"
            + 'd = 1979-05-27 07:32:00Z\nt = 07:32:00\nf = [1.5, -0.0, 6.626e-34, nan, +inf]\n'
            + 'q = { "a.b" = 1, c.d = 2, c.e = [3] }\n'
        )


VALID = HEAD + r'''[fruit]
apple.color = "red"
apple.taste.sweet = true
[fruit.apple.texture]
smooth = true
[[fruits]]
name = "apple"
[fruits.physical]
color = "red"
[[fruits.varieties]]
name = "red"
[[fruits]]
[[fruits.varieties]]
name = "plantain"
[strings]
a = """
Roses \
  x"""
b = """a""""" # five quotes close it
''' + r"""c = '''
raw [ { '''
""" + r'''d = "tab\tq\"" # c
e = {}
f = []
g = [ ]
h = [
]
i = [ # c
  1, # c
  [2, 3], { a = "]" },
]
"k.l" = 'v'
n = [+99, -17, 0, 1_000, 0xDEAD_BEEF, 0o755, 0b1101, 5e+22, -2E-2, -nan, +0.0, -inf]
t = [1979-05-27T07:32:00-08:00, 1979-05-27 07:32:00, 1979-05-27, 00:32:00.999]
'''


class ScanReadsEverythingTest(unittest.TestCase):
    def test_valid_toml(self) -> None:
        for text in (VALID, VALID.replace("\n", "\r\n")):
            toml_read.loads(text)
            toml_rules._Scan(text).document(None)  # raises Unreadable if it cannot read

    def test_every_fixture(self) -> None:
        texts = [path.read_text(encoding="utf-8") for path in sorted(FIXTURES.glob("*.toml"))]
        self.assertGreater(len(texts), 10)
        for text in texts:
            with self.subTest(text[:40]):
                toml_rules._Scan(text).document(None)  # raises Unreadable if it cannot read
                self.assertIsNone(toml_rules.check(text))


def _finishes(call, seconds: float = 5.0) -> bool:
    """Whether ``call()`` returns (or raises) within ``seconds``; a hang fails the test."""
    done = threading.Event()

    def run() -> None:
        try:
            call()
        except Exception:
            pass
        finally:
            done.set()

    threading.Thread(target=run, daemon=True).start()
    return done.wait(seconds)


class UnclosedStringTest(TempHome):
    """The scan used to loop for ever on an unclosed ``'''`` string (found by fuzzing)."""

    CASES = (
        "a = 1\n'''b = 2\n",
        "a = '''1\n",
        "'''\n",
        "a = '''x''",
        'a = """x\n',
        "a = 'x",
        'a = "x\\',
        HEAD + "[general]\ndefault_session = '''s\n",
    )

    def test_scan_gives_up_on_an_unclosed_string(self) -> None:
        for text in self.CASES:
            with self.subTest(text=text):
                self.assertTrue(_finishes(lambda: toml_rules.check(text)))
                self.assertIsNone(toml_rules.check(text))
                with self.assertRaises(toml_rules.Unreadable):
                    toml_rules.skip_string(text, _quote(text))

    def test_open_says_invalid(self) -> None:
        for text in self.CASES:
            with self.subTest(text=text):
                result: list[str] = []
                self.assertTrue(_finishes(lambda: result.append(self.invalid(text))))
                self.assertEqual(len(result), 1)
                self.assertIn("TOML parse error", result[0])


def _quote(text: str) -> int:
    """Offset of the quote that opens the unclosed string in ``text``."""
    for i, char in enumerate(text):
        if char in "\"'" and (i == 0 or text[i - 1] in " =\n"):
            return i
    raise AssertionError(text)


if __name__ == "__main__":
    unittest.main()
