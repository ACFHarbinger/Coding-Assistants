"""``.agent`` listings and file reads (``workspace/files.py``).

Ported from ``core/agent_resources.rs`` and ``core/hidden_path.rs`` tests (named per test),
plus the Rust error texts of ``get_resource_content`` and ``read_file_absolute``.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents.workspace import files
from src.shared.errors import JobError


class TempDir(unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-ws-files-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, rel: str, text: str | bytes = "x") -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            path.write_bytes(text)
        else:
            path.write_text(text, encoding="utf-8")
        return path

    def refusal(self, call, *args) -> JobError:
        with self.assertRaises(JobError) as caught:
            call(*args)
        return caught.exception


class AgentResourcesTest(TempDir):
    def test_list_agent_resources_reads_four_kinds_and_ignores_missing_dirs(self) -> None:
        # agent_resources.rs: list_agent_resources_reads_four_kinds_and_ignores_missing_dirs
        self.write(".agent/prompts/planner.md", "p")
        self.write(".agent/rules/rust.md", "r")
        self.write(".agent/workflows/gui_dev.md", "w")
        self.write(".agent/skills/debug.md", "s")
        (self.root / ".agent/prompts/nested").mkdir()
        self.assertEqual(files.list_agent_resources(str(self.root)), {
            "prompts": [".agent/prompts/planner.md"],
            "rules": [".agent/rules/rust.md"],
            "workflows": [".agent/workflows/gui_dev.md"],
            "skills": [".agent/skills/debug.md"],
        })
        empty = {"prompts": [], "rules": [], "workflows": [], "skills": []}
        self.assertEqual(files.list_agent_resources("/no/such/coding-assistants-workspace"), empty)

    def test_sorted_bytewise_and_symlinked_files_count(self) -> None:
        self.write(".agent/rules/b.md")
        self.write(".agent/rules/B.md")
        self.write(".agent/rules/a.md")
        os.symlink(self.root / ".agent/rules/a.md", self.root / ".agent/rules/link.md")
        os.symlink(self.root / "missing", self.root / ".agent/rules/dangling.md")
        self.assertEqual(files.list_agent_resources(str(self.root))["rules"],
                         [".agent/rules/B.md", ".agent/rules/a.md", ".agent/rules/b.md", ".agent/rules/link.md"])


class HiddenPathTest(TempDir):
    def test_lists_json_under_dot_agent_including_hidden_names(self) -> None:
        # hidden_path.rs: lists_json_under_dot_agent_including_hidden_names
        root = self.root / ".hidden-ws"
        for rel in (".agent/mcp_config.valid.json", ".agent/.secret.json", ".agent/notes.txt",
                    ".agent/prompts/nested.json"):
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}")
        (root / ".agent/folder.json").mkdir()
        (root / ".agent/UPPER.JSON").write_text("{}")
        self.assertEqual(files.list_agent_config_files(str(root)),
                         [".agent/.secret.json", ".agent/UPPER.JSON", ".agent/mcp_config.valid.json"])

    def test_missing_agent_dir_is_empty_and_bad_paths_error(self) -> None:
        # hidden_path.rs: missing_agent_dir_is_empty_and_bad_paths_error
        self.assertEqual(files.list_agent_config_files(str(self.root)), [])
        self.assertEqual(str(self.refusal(files.list_agent_config_files, "")), "Workspace path cannot be empty")
        self.assertEqual(str(self.refusal(files.list_agent_config_files, "  ")), "Workspace path cannot be empty")
        self.assertEqual(str(self.refusal(files.list_agent_config_files, "relative/ws")),
                         "Workspace root must be an absolute path")

    def test_agent_path_that_is_a_file_errors(self) -> None:
        # hidden_path.rs: agent_path_that_is_a_file_errors
        self.write(".agent", "not a directory")
        self.assertEqual(str(self.refusal(files.list_agent_config_files, str(self.root))),
                         ".agent exists but is not a directory")

    def test_work_dir_is_trimmed(self) -> None:
        self.write(".agent/a.json", "{}")
        self.assertEqual(files.list_agent_config_files(f"  {self.root}\n"), [".agent/a.json"])


class ReadTest(TempDir):
    def test_resource_must_start_with_dot_agent(self) -> None:
        self.write(".agent/prompts/test_planner.md", "plan\n")
        self.assertEqual(files.get_resource_content(str(self.root), ".agent/prompts/test_planner.md"), "plan\n")
        err = self.refusal(files.get_resource_content, str(self.root), "notes.md")
        self.assertEqual((str(err), err.status), ("Invalid path: must be within .agent directory", 400))
        # A text prefix, as in Rust: ".agentx/..." passes the check and is read if it exists.
        self.write(".agentx/a.md", "a")
        self.assertEqual(files.get_resource_content(str(self.root), ".agentx/a.md"), "a")

    def test_read_errors_keep_rusts_io_text(self) -> None:
        err = self.refusal(files.read_file_absolute, str(self.root / "missing.txt"))
        self.assertEqual((str(err), err.status), ("No such file or directory (os error 2)", 404))
        err = self.refusal(files.read_file_absolute, str(self.root))
        self.assertEqual(str(err), "Is a directory (os error 21)")
        self.write("bad.bin", b"\xff\xfe")
        self.assertEqual(str(self.refusal(files.read_file_absolute, str(self.root / "bad.bin"))),
                         "stream did not contain valid UTF-8")
        self.assertEqual(str(self.refusal(files.read_file_absolute, "/tmp/a\0b")),
                         "file name contained an unexpected NUL byte")

    def test_read_file_absolute_expands_tilde_and_reads_hidden_files(self) -> None:
        self.write(".config/tool/.settings.json", '{"ok": true}')
        with mock.patch.dict(os.environ, {"HOME": str(self.root)}):
            self.assertEqual(files.read_file_absolute("~/.config/tool/.settings.json"), '{"ok": true}')
        self.write("~literal", "kept")
        self.assertEqual(files.read_file_absolute(str(self.root / "~literal")), "kept")


if __name__ == "__main__":
    unittest.main()
