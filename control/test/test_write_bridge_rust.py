"""The write bridge (``agent/write_bridge.py``), ported from ``src-tauri/src/agent/write_bridge_tests.rs``
plus the parser rules those tests do not reach."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.agents.agent import write_bridge as wb
from src.agents.agent.write_bridge import APPEND, EDIT, WRITE, Malformed, WriteAction
from src.agents.file_tools import MAX_WRITE_BYTES, FileTools


def action(response: str) -> WriteAction:
    parsed = wb.parse(response)
    if not isinstance(parsed, WriteAction):
        raise AssertionError(f"expected an action, got {parsed!r}")
    return parsed


def malformed(response: str) -> str:
    parsed = wb.parse(response)
    if not isinstance(parsed, Malformed):
        raise AssertionError(f"expected malformed, got {parsed!r}")
    return parsed.error


class ParseRustTest(unittest.TestCase):
    def test_bracket_write_takes_the_interior_and_ignores_the_closer(self) -> None:
        # write_bridge_tests.rs: bracket_write_takes_the_interior_and_ignores_the_closer
        self.assertEqual(action("note\n[[WRITE: notes/hello.txt]]\nhello\nworld\n[[/WRITE]]\n"),
                         WriteAction(WRITE, "notes/hello.txt", "hello\nworld"))

    def test_colon_write_requires_a_closer(self) -> None:
        # write_bridge_tests.rs: colon_write_requires_a_closer
        self.assertIsNone(wb.parse("WRITE: filename.ext means overwrite\n"))
        self.assertEqual(action("WRITE: notes/hello.txt\nhello\n[[/WRITE]]"),
                         WriteAction(WRITE, "notes/hello.txt", "hello"))

    def test_unclosed_bracket_is_malformed_and_does_not_write(self) -> None:
        # write_bridge_tests.rs: unclosed_bracket_is_malformed_and_does_not_write
        self.assertIn("[[/WRITE]]", malformed("[[WRITE: a.txt]]\nhello\n"))

    def test_edit_line_and_range_and_colon_form(self) -> None:
        # write_bridge_tests.rs: edit_line_and_range_and_colon_form
        self.assertEqual(action("[[EDIT: src/app.rs | line 3]]\nlet x = 1;\n[[/EDIT]]"),
                         WriteAction(EDIT, "src/app.rs", "let x = 1;", 3, 3))
        self.assertEqual(action("[[EDIT: src/app.rs | lines 3-5]]\nreplacement\n[[/EDIT]]"),
                         WriteAction(EDIT, "src/app.rs", "replacement", 3, 5))
        self.assertEqual(action("EDIT: src/app.rs [line 3]\nlet x = 1;\n[[/EDIT]]"),
                         WriteAction(EDIT, "src/app.rs", "let x = 1;", 3, 3))

    def test_append_keeps_a_leading_blank_line(self) -> None:
        # write_bridge_tests.rs: append_keeps_a_leading_blank_line
        self.assertEqual(action("[[APPEND: a.txt]]\n\nx\n[[/APPEND]]"), WriteAction(APPEND, "a.txt", "\nx"))

    def test_first_block_wins(self) -> None:
        # write_bridge_tests.rs: first_block_wins
        self.assertEqual(action("[[WRITE: first.txt]]\none\n[[/WRITE]]\n[[WRITE: second.txt]]\ntwo\n[[/WRITE]]"),
                         WriteAction(WRITE, "first.txt", "one"))

    def test_bad_edit_spec_is_malformed(self) -> None:
        # write_bridge_tests.rs: bad_edit_spec_is_malformed
        self.assertIn("line", malformed("[[EDIT: file | lines 5-2]]\nx\n[[/EDIT]]"))


class ParseRulesTest(unittest.TestCase):
    """The rest of ``write_bridge.rs``'s parser, read off the source."""

    def test_no_marker_is_none(self) -> None:
        self.assertIsNone(wb.parse("plain prose"))
        self.assertIsNone(wb.parse(""))

    def test_crlf_and_cr_are_newlines(self) -> None:
        self.assertEqual(action("[[WRITE: a]]\r\none\rtwo\r\n[[/WRITE]]"), WriteAction(WRITE, "a", "one\ntwo"))

    def test_tags_and_closers_are_trimmed(self) -> None:
        self.assertEqual(action("  [[WRITE:   a b.txt  ]]  \nx\n\t[[/WRITE]] "), WriteAction(WRITE, "a b.txt", "x"))
        # U+3000 is Rust whitespace, so it trims too
        self.assertEqual(action("　[[WRITE: a]]\nx\n[[/WRITE]]　"), WriteAction(WRITE, "a", "x"))

    def test_empty_bracket_path_is_malformed(self) -> None:
        self.assertEqual(malformed("[[WRITE:  ]]\nx\n[[/WRITE]]"), "write tag is missing a path")
        self.assertEqual(malformed("[[APPEND:]]\n[[/APPEND]]"), "write tag is missing a path")

    def test_edit_inner_errors(self) -> None:
        self.assertEqual(malformed("[[EDIT: file]]\nx\n[[/EDIT]]"), "EDIT tag needs a path and a line range")
        self.assertEqual(malformed("[[EDIT:  | line 1]]\nx\n[[/EDIT]]"), "EDIT tag is missing a path")
        for spec in ("line 0", "line x", "lines 2", "lines 0-1", "row 1", "line -1", "line 1_0"):
            with self.subTest(spec=spec):
                self.assertEqual(malformed(f"[[EDIT: f | {spec}]]\nx\n[[/EDIT]]"),
                                 "EDIT tag needs `line N` or `lines N-M`")

    def test_edit_spec_brackets_and_plus_sign(self) -> None:
        self.assertEqual(action("[[EDIT: f | [line 2]]]\nx\n[[/EDIT]]"), WriteAction(EDIT, "f", "x", 2, 2))
        self.assertEqual(action("[[EDIT: f | line +2]]\nx\n[[/EDIT]]"), WriteAction(EDIT, "f", "x", 2, 2))
        self.assertEqual(action("[[EDIT: f | lines 2 - 4]]\nx\n[[/EDIT]]"), WriteAction(EDIT, "f", "x", 2, 4))
        # the path ends at the first `|`
        self.assertEqual(malformed("[[EDIT: a|b | line 1]]\nx\n[[/EDIT]]"), "EDIT tag needs `line N` or `lines N-M`")

    def test_colon_forms_are_ignored_when_incomplete(self) -> None:
        self.assertIsNone(wb.parse("WRITE:\nx\n[[/WRITE]]"))
        self.assertIsNone(wb.parse("WRITE: a [[b]]\nx\n[[/WRITE]]"))
        self.assertIsNone(wb.parse("EDIT: f line 3\nx\n[[/EDIT]]"))
        self.assertIsNone(wb.parse("EDIT: [line 3]\nx\n[[/EDIT]]"))
        self.assertIsNone(wb.parse("EDIT: f [line 0]\nx\n[[/EDIT]]"))

    def test_colon_opener_without_closer_lets_a_later_block_win(self) -> None:
        self.assertEqual(action("WRITE: prose.txt\nmore prose\n[[WRITE: real.txt]]\nbody\n[[/WRITE]]"),
                         WriteAction(WRITE, "real.txt", "body"))

    def test_nested_tags(self) -> None:
        self.assertEqual(malformed("[[WRITE: a]]\n[[APPEND: b]]\n[[/WRITE]]"), "nested write tag before [[/WRITE]]")
        # a colon opener with a nested tag is skipped, and the nested block is then parsed
        self.assertEqual(action("WRITE: a\n[[APPEND: b]]\nx\n[[/APPEND]]\n[[/WRITE]]"),
                         WriteAction(APPEND, "b", "x"))

    def test_a_malformed_line_wins_before_any_later_block(self) -> None:
        self.assertEqual(malformed("[[EDIT: x]]\n[[WRITE: a]]\nb\n[[/WRITE]]"), "EDIT tag needs a path and a line range")

    def test_closer_of_another_kind_does_not_close(self) -> None:
        self.assertIn("[[/APPEND]]", malformed("[[APPEND: a]]\nx\n[[/WRITE]]"))

    def test_oversize_body_is_malformed(self) -> None:
        body = "é" * (MAX_WRITE_BYTES // 2 + 1)  # under the limit in chars, over it in bytes
        self.assertEqual(malformed(f"[[WRITE: a]]\n{body}\n[[/WRITE]]"),
                         f"content is {MAX_WRITE_BYTES + 2} bytes; the limit is {MAX_WRITE_BYTES}")

    def test_empty_body(self) -> None:
        self.assertEqual(action("[[WRITE: a]]\n[[/WRITE]]"), WriteAction(WRITE, "a", ""))

    def test_instructions_text(self) -> None:
        text = wb.instructions()
        self.assertTrue(text.startswith("IMPORTANT: To change a file inside the workspace, emit one action block"))
        self.assertIn("[[EDIT: relative/path | line N]]\nreplacement for that 1-based line\n[[/EDIT]]\n", text)
        self.assertTrue(text.endswith("file you intend to write.\n\n"))


class ApplyTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.tools = FileTools(str(self.dir))

    def test_apply_writes_observes_and_refuses_escape(self) -> None:
        # write_bridge_tests.rs: apply_writes_observes_and_refuses_escape
        wrote = wb.apply(self.tools, WriteAction(WRITE, "out/hello.txt", "hello"))
        self.assertIn("Observed WRITE out/hello.txt", wrote)
        self.assertIn("1|hello", wrote)
        self.assertEqual((self.dir / "out/hello.txt").read_text(), "hello\n")

        self.tools.write_file("src.txt", "one\ntwo\nthree\n")
        edited = wb.apply(self.tools, WriteAction(EDIT, "src.txt", "TWO", 2, 2))
        self.assertIn("2|TWO", edited)
        self.assertEqual((self.dir / "src.txt").read_text(), "one\nTWO\nthree\n")

        refused = wb.apply(self.tools, WriteAction(WRITE, "../escape.txt", "nope"))
        self.assertIn("refused", refused)
        self.assertIn("No file was changed", refused)

    def test_observation_text_exactly(self) -> None:
        self.assertEqual(wb.apply(self.tools, WriteAction(WRITE, "a.txt", "héllo")),
                         "Observed WRITE a.txt: file now has 1 lines and 7 bytes.\n--- file ---\n1|héllo\n--- end ---\n")
        self.assertEqual(wb.apply(self.tools, WriteAction(APPEND, "a.txt", "x")),
                         "Observed APPEND a.txt: file now has 2 lines and 8 bytes.\n--- file ---\n1|héllo\n2|x\n--- end ---\n")
        self.assertEqual(wb.apply(self.tools, WriteAction(WRITE, "../a", "x")),
                         "Observed WRITE ../a: refused (path escapes the workspace). No file was changed.")

    def test_empty_write_stays_empty(self) -> None:
        self.assertEqual(wb.apply(self.tools, WriteAction(WRITE, "e.txt", "")),
                         "Observed WRITE e.txt: file now has 0 lines and 0 bytes.\n--- file ---\n--- end ---\n")

    def test_edit_focus_window(self) -> None:
        self.tools.write_file("n.txt", "".join(f"{i}\n" for i in range(1, 11)))
        out = wb.apply(self.tools, WriteAction(EDIT, "n.txt", "A\nB", 5, 5))
        self.assertEqual(out.split("\n", 1)[1],
                         "--- file ---\n3|3\n4|4\n5|A\n6|B\n7|6\n8|7\n--- end ---\n")
        deleted = wb.apply(self.tools, WriteAction(EDIT, "n.txt", "", 1, 2))
        self.assertTrue(deleted.endswith("--- file ---\n1|3\n2|4\n3|A\n--- end ---\n"), deleted)

    def test_edit_out_of_range_is_refused(self) -> None:
        self.tools.write_file("n.txt", "one\n")
        self.assertEqual(wb.apply(self.tools, WriteAction(EDIT, "n.txt", "x", 4, 4)),
                         "Observed EDIT n.txt: refused (file has 1 lines; cannot edit 4-4). No file was changed.")

    def test_oversize_write_after_newline_is_refused(self) -> None:
        body = "x" * MAX_WRITE_BYTES
        self.assertEqual(wb.apply(self.tools, WriteAction(WRITE, "big", body)),
                         f"Observed WRITE big: refused (content is {MAX_WRITE_BYTES + 1} bytes; "
                         f"the limit is {MAX_WRITE_BYTES}). No file was changed.")
        self.assertFalse((self.dir / "big").exists())

    def test_excerpt_truncates_after_4000_bytes(self) -> None:
        lines = [f"line {i:04d} " + "y" * 90 for i in range(100)]
        text = wb.excerpt(lines, None)
        self.assertTrue(text.endswith("--- excerpt truncated ---\n"))
        kept = text[:-len("--- excerpt truncated ---\n")]
        last_row = kept.split("\n")[-2] + "\n"
        self.assertGreater(len(kept.encode()), 4000)
        self.assertLessEqual(len(kept.encode()) - len(last_row.encode()), 4000)


if __name__ == "__main__":
    unittest.main()
