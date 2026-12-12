"""Workspace file tools (``src/agents/file_tools.py``), ported from the ``#[cfg(test)]`` module of
``src-tauri/src/core/file_tools.rs`` plus the resolver rules those tests do not reach."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from src.agents.file_tools import (
    MAX_WRITE_BYTES,
    FileToolError,
    FileTools,
    resolve_workspace_path,
    split_lines,
)


class FileToolsCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.tools = FileTools(str(self.dir))

    def error(self, call, *args) -> str:
        with self.assertRaises(FileToolError) as caught:
            call(*args)
        return str(caught.exception)


class FileToolsRustTest(FileToolsCase):
    def test_write_read_and_nested_create_stay_in_the_workspace(self) -> None:
        # file_tools.rs: write_read_and_nested_create_stay_in_the_workspace
        self.tools.write_file("./.agent/project_memory.md", "memory\n")
        self.assertEqual(self.tools.read_file(".agent/project_memory.md"), "memory\n")

    def test_append_adds_exact_bytes(self) -> None:
        # file_tools.rs: append_adds_exact_bytes
        self.tools.write_file("notes.txt", "hello")
        self.tools.append_file("notes.txt", "\nthere")
        self.assertEqual(self.tools.read_file("notes.txt"), "hello\nthere")

    def test_edit_replaces_a_line_and_preserves_the_trailing_newline(self) -> None:
        # file_tools.rs: edit_replaces_a_line_and_preserves_the_trailing_newline
        self.tools.write_file("src.txt", "one\ntwo\nthree\n")
        self.tools.edit_lines("src.txt", 2, 2, "TWO")
        self.assertEqual(self.tools.read_file("src.txt"), "one\nTWO\nthree\n")

    def test_edit_range_can_delete_lines(self) -> None:
        # file_tools.rs: edit_range_can_delete_lines
        self.tools.write_file("src.txt", "one\ntwo\nthree\n")
        self.tools.edit_lines("src.txt", 2, 3, "")
        self.assertEqual(self.tools.read_file("src.txt"), "one\n")

    def test_edit_out_of_range_leaves_the_file_unchanged(self) -> None:
        # file_tools.rs: edit_out_of_range_leaves_the_file_unchanged
        self.tools.write_file("src.txt", "one\n")
        self.assertIn("1 lines", self.error(self.tools.edit_lines, "src.txt", 4, 4, "nope"))
        self.assertEqual(self.tools.read_file("src.txt"), "one\n")

    def test_parent_dir_and_absolute_paths_are_refused(self) -> None:
        # file_tools.rs: parent_dir_and_absolute_paths_are_refused
        self.assertIn("escapes", self.error(self.tools.write_file, "../escape.txt", "x"))
        self.assertIn("absolute", self.error(self.tools.write_file, "/tmp/escape.txt", "x"))
        self.assertFalse((self.dir / "escape.txt").exists())

    def test_symlink_escape_is_refused(self) -> None:
        # file_tools.rs: symlink_escape_is_refused
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        out = Path(outside.name)
        os.symlink(out / "secret.txt", self.dir / "link.txt")
        self.assertIn("symlink", self.error(self.tools.write_file, "link.txt", "nope"))
        self.assertFalse((out / "secret.txt").exists())
        os.symlink(out, self.dir / "sub")
        self.assertIn("symlink", self.error(self.tools.write_file, "sub/file.txt", "nope"))
        self.assertFalse((out / "file.txt").exists())


class ResolverRulesTest(FileToolsCase):
    def test_refusal_texts(self) -> None:
        resolve = lambda rel: self.error(resolve_workspace_path, self.dir, rel)  # noqa: E731
        self.assertEqual(resolve(""), "path is empty")
        self.assertEqual(resolve(" 　 "), "path is empty")
        self.assertEqual(resolve("a\0b"), "path contains NUL")
        self.assertEqual(resolve("/etc/passwd"), "absolute paths are not allowed")
        self.assertEqual(resolve("."), "path escapes the workspace")
        self.assertEqual(resolve("./"), "path escapes the workspace")
        self.assertEqual(resolve("a/../../b"), "path escapes the workspace")
        self.assertEqual(resolve("missing/../x"), "path escapes the workspace")
        (self.dir / "d").mkdir()
        self.assertEqual(resolve("d"), "path is a directory")
        self.assertEqual(resolve("d/"), "path is a directory")
        (self.dir / "f").write_text("x")
        self.assertEqual(resolve("f/x"), "path passes through a non-directory")
        os.mkfifo(self.dir / "pipe")
        self.assertEqual(resolve("pipe"), "path is not a regular file")

    def test_workspace_must_exist(self) -> None:
        self.assertEqual(self.error(resolve_workspace_path, self.dir / "nope", "a"),
                         "workspace is not accessible: No such file or directory (os error 2)")

    def test_empty_workspace_is_not_the_process_cwd(self) -> None:
        # Rust: PathBuf::from("").canonicalize() is Err(NotFound), so every op is refused.
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(self.dir)
        tools = FileTools("")
        text = "workspace is not accessible: No such file or directory (os error 2)"
        self.assertEqual(self.error(tools.write_file, "coder.md", "x"), text)
        self.assertEqual(self.error(tools.append_file, ".agent/project_memory.md", "x"), text)
        self.assertEqual(self.error(tools.read_file, "coder.md"), text)
        self.assertEqual(self.error(tools.edit_lines, "coder.md", 1, 1, "x"), text)
        self.assertEqual(self.error(resolve_workspace_path, "", "a"), text)
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_paths_are_trimmed_and_normalised(self) -> None:
        root = Path(os.path.realpath(self.dir))
        self.assertEqual(resolve_workspace_path(self.dir, "  a//./b/  "), root / "a" / "b")
        self.assertEqual(resolve_workspace_path(self.dir, "./x"), root / "x")

    def test_workspace_symlink_itself_is_followed(self) -> None:
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        link = Path(other.name) / "ws"
        os.symlink(self.dir, link)
        FileTools(str(link)).write_file("in.txt", "x")
        self.assertEqual((self.dir / "in.txt").read_text(), "x")


class ReadWriteRulesTest(FileToolsCase):
    def test_no_newline_translation_and_utf8(self) -> None:
        self.tools.write_file("crlf.txt", "a\r\nb\r")
        self.assertEqual((self.dir / "crlf.txt").read_bytes(), b"a\r\nb\r")
        self.assertEqual(self.tools.read_file("crlf.txt"), "a\r\nb\r")
        (self.dir / "bad.bin").write_bytes(b"\xff")
        self.assertEqual(self.error(self.tools.read_file, "bad.bin"), "stream did not contain valid UTF-8")
        self.assertEqual(self.error(self.tools.read_file, "missing.txt"), "No such file or directory (os error 2)")

    def test_write_leaves_no_temp_file(self) -> None:
        self.tools.write_file("a/b.txt", "x")
        self.tools.write_file("a/b.txt", "y")
        self.assertEqual(sorted(p.name for p in (self.dir / "a").iterdir()), ["b.txt"])

    def test_append_creates_and_is_bounded(self) -> None:
        self.tools.append_file("new.txt", "x")
        self.assertEqual(self.tools.read_file("new.txt"), "x")
        too_big = f"content is {MAX_WRITE_BYTES + 1} bytes; the limit is {MAX_WRITE_BYTES}"
        self.assertEqual(self.error(self.tools.append_file, "new.txt", "y" * MAX_WRITE_BYTES), too_big)
        self.assertEqual(self.tools.read_file("new.txt"), "x")

    def test_edit_rules(self) -> None:
        self.tools.write_file("s.txt", "a\nb")
        self.assertEqual(self.error(self.tools.edit_lines, "s.txt", 0, 1, "x"), "line numbers start at 1")
        self.assertEqual(self.error(self.tools.edit_lines, "s.txt", 2, 1, "x"), "line numbers start at 1")
        self.tools.edit_lines("s.txt", 2, 2, "B\nC")
        self.assertEqual(self.tools.read_file("s.txt"), "a\nB\nC")  # no trailing newline to keep
        self.tools.write_file("one.txt", "only\n")
        self.tools.edit_lines("one.txt", 1, 1, "")
        self.assertEqual(self.tools.read_file("one.txt"), "")
        self.assertEqual(self.error(self.tools.edit_lines, "missing.txt", 1, 1, "x"),
                         "No such file or directory (os error 2)")

    def test_split_lines(self) -> None:
        self.assertEqual(split_lines(""), [])
        self.assertEqual(split_lines("a"), ["a"])
        self.assertEqual(split_lines("a\n"), ["a"])
        self.assertEqual(split_lines("a\n\n"), ["a", ""])
        self.assertEqual(split_lines("a\r\nb"), ["a\r", "b"])


if __name__ == "__main__":
    unittest.main()
