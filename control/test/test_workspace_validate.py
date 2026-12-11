"""Workspace checks and bootstrap (``workspace/validate.py``) and the Rust path rules
(``workspace/rustpath.py``). Ported from the ``core/workspace.rs`` tests, named per test.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents.routes.workspaces import expand_tilde
from src.agents.workspace import rustpath, validate
from src.shared.errors import JobError


class TempDir(unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-ws-validate-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def bootstrap_error(self, path: str, create_dir: bool | None) -> str:
        with self.assertRaises(JobError) as caught:
            validate.bootstrap_workspace(path, create_dir)
        return str(caught.exception)


class ValidateTest(TempDir):
    def test_validate_workspace_empty_and_relative(self) -> None:
        # workspace.rs: test_validate_workspace_empty_and_relative
        v1 = validate.validate_workspace("")
        self.assertFalse(v1["valid"])
        self.assertEqual(v1["error"], "Workspace path cannot be empty")
        v2 = validate.validate_workspace("relative/path/to/repo")
        self.assertFalse(v2["valid"])
        self.assertEqual(v2["error"], "Workspace root must be an absolute path")
        self.assertEqual(list(v2), ["path", "valid", "exists", "is_dir", "is_bootstrapped", "parent_exists",
                                    "is_system_dir", "error"])

    def test_validate_workspace_system_directory(self) -> None:
        # workspace.rs: test_validate_workspace_system_directory
        v = validate.validate_workspace("/etc")
        self.assertFalse(v["valid"])
        self.assertTrue(v["is_system_dir"])
        self.assertIn("system directory", v["error"])
        self.assertTrue(validate.is_system_directory("/etc/new-workspace"))
        self.assertTrue(validate.is_system_directory("/"))
        self.assertTrue(validate.is_system_directory("/usr/"))
        self.assertTrue(validate.is_system_directory("//etc"))
        self.assertFalse(validate.is_system_directory("/etcetera-not-a-system-dir"))

    def test_validate_workspace_nonexistent_and_parent(self) -> None:
        # workspace.rs: test_validate_workspace_nonexistent_and_parent
        temp = self.root / "test-ws-val"
        v = validate.validate_workspace(str(temp))
        self.assertFalse(v["valid"])
        self.assertFalse(v["exists"])
        self.assertTrue(v["parent_exists"])
        self.assertFalse(v["is_bootstrapped"])
        self.assertIn("does not exist", v["error"])
        v_deep = validate.validate_workspace(str(temp / "a" / "b" / "c"))
        self.assertFalse(v_deep["valid"])
        self.assertFalse(v_deep["parent_exists"])

    def test_valid_file_and_bootstrapped(self) -> None:
        (self.root / "f.txt").write_text("x")
        v = validate.validate_workspace(f"  {self.root / 'f.txt'}  ")
        self.assertEqual((v["path"], v["valid"], v["is_dir"], v["error"]),
                         (str(self.root / "f.txt"), False, False, f"Workspace path '{self.root / 'f.txt'}' is a file, not a directory"))
        (self.root / ".agent").mkdir()
        v = validate.validate_workspace(str(self.root))
        self.assertEqual(v, {"path": str(self.root), "valid": True, "exists": True, "is_dir": True,
                             "is_bootstrapped": True, "parent_exists": True, "is_system_dir": False, "error": None})

    def test_symlink_into_a_system_directory_counts(self) -> None:
        link = self.root / "sneaky"
        os.symlink("/usr", link)
        self.assertTrue(validate.is_system_directory(str(link / "new-workspace")))
        self.assertTrue(validate.validate_workspace(str(link))["is_system_dir"])

    def test_nul_in_path_is_not_an_error(self) -> None:
        v = validate.validate_workspace(f"{self.root}/a\0b")
        self.assertEqual((v["exists"], v["valid"]), (False, False))


class BootstrapTest(TempDir):
    def test_bootstrap_workspace_guardrails(self) -> None:
        # workspace.rs: test_bootstrap_workspace_guardrails
        target = self.root / "new_workspace"
        self.assertIn("does not exist", self.bootstrap_error(str(target), None))
        deep = self.root / "missing_parent" / "deep_target"
        self.assertIn("parent directory", self.bootstrap_error(str(deep), True))
        self.assertIn("system directory", self.bootstrap_error("/bin", True))
        validate.bootstrap_workspace(str(target), True)
        self.assertTrue((target / ".agent" / "rules").is_dir())
        self.assertTrue((target / ".agent" / "mcp_config.json").is_file())
        self.assertTrue((target / ".agent" / "AGENTS.md").is_file())
        self.assertIn("already bootstrapped", self.bootstrap_error(str(target), None))

    def test_bootstrap_writes_rusts_files(self) -> None:
        validate.bootstrap_workspace(str(self.root), None)
        base = self.root / ".agent"
        self.assertEqual(sorted(p.name for p in base.iterdir()),
                         ["AGENTS.md", "mcp_config.json", "prompts", "rules", "workflows"])
        config = (base / "mcp_config.json").read_text()
        self.assertEqual(json.loads(config)["mcpServers"]["filesystem"]["command"], "npx")
        self.assertFalse(config.endswith("\n"))
        self.assertTrue((base / "AGENTS.md").read_text().startswith("# AGENTS.md\n\nSee [.agent/AGENTS.md]"))

    def test_bootstrap_refusals_keep_rusts_text(self) -> None:
        self.assertEqual(self.bootstrap_error("", True), "Workspace path cannot be empty")
        self.assertEqual(self.bootstrap_error("rel", True), "Workspace root must be an absolute path")
        (self.root / "file").write_text("x")
        self.assertEqual(self.bootstrap_error(str(self.root / "file"), True),
                         f"Workspace path '{self.root / 'file'}' is not a directory")
        self.assertEqual(self.bootstrap_error("/etc/x", True), "Cannot bootstrap workspace in system directory '/etc/x'")

    def test_bootstrap_missing_parent_keeps_the_callers_spelling(self) -> None:
        # Rust prints Path::parent().display(), a slice of the text: "//" stays.
        work_dir = f"{self.root}//gone/new"
        self.assertEqual(self.bootstrap_error(work_dir, True),
                         f"Cannot create workspace: parent directory '{self.root}//gone' does not exist")

    def test_expand_tilde(self) -> None:
        # workspace.rs: test_expand_tilde (the helper the routes share)
        with mock.patch.dict(os.environ, {"HOME": str(self.root)}):
            self.assertEqual(expand_tilde("~/test/path"), str(self.root / "test/path"))
            self.assertEqual(expand_tilde("~"), str(self.root))
            self.assertEqual(expand_tilde("~other/x"), "~other/x")
        self.assertEqual(expand_tilde("/var/log"), "/var/log")


class RustPathTest(unittest.TestCase):
    def test_components_drop_repeated_slashes_and_inner_dots(self) -> None:
        self.assertEqual(rustpath.components("//a/./b//"), rustpath.Parts(True, ("a", "b")))
        self.assertEqual(rustpath.components("./a/../b"), rustpath.Parts(False, (".", "a", "..", "b")))
        self.assertTrue(rustpath.starts_with("/etc//x", "/etc"))
        self.assertFalse(rustpath.starts_with("/etcetera", "/etc"))
        self.assertTrue(rustpath.same("/a/b/", "/a/./b"))

    def test_file_name_parent_and_extension(self) -> None:
        self.assertEqual(rustpath.file_name("/usr/bin/"), "bin")
        self.assertIsNone(rustpath.file_name("/a/.."))
        self.assertIsNone(rustpath.file_name("/"))
        self.assertEqual(rustpath.parent("/a"), "/")
        self.assertIsNone(rustpath.parent("/"))
        self.assertEqual(rustpath.ancestors("/a/b"), ["/a/b", "/a", "/"])
        self.assertEqual((rustpath.file_stem("/x/.json"), rustpath.extension("/x/.json")), (".json", None))
        self.assertEqual((rustpath.file_stem("/x/a.b.c"), rustpath.extension("/x/a.b.c")), ("a.b", "c"))
        self.assertEqual(rustpath.with_extension("/x/my.layout", "json"), "/x/my.json")
        self.assertEqual(rustpath.with_extension("/x/a.", "json"), "/x/a.json")
        self.assertEqual(rustpath.with_extension("/x/dir/", "json"), "/x/dir.json")
        self.assertEqual(rustpath.with_extension("/", "json"), "/")

    def test_parent_and_with_extension_slice_the_text(self) -> None:
        # Path::parent / PathBuf::set_extension keep the original bytes before the last name
        # and trim only trailing "/" and "." (Components::as_path).
        self.assertEqual(rustpath.parent("/tmp//a/new"), "/tmp//a")
        self.assertEqual(rustpath.parent("/a/./b/."), "/a")
        self.assertEqual(rustpath.parent("/a/.//b"), "/a")
        self.assertEqual(rustpath.parent("//a"), "/")
        self.assertEqual(rustpath.parent("/x/.."), "/x")
        self.assertEqual(rustpath.parent("./a"), ".")
        self.assertEqual(rustpath.parent("x"), "")
        self.assertIsNone(rustpath.parent(""))
        self.assertEqual(rustpath.ancestors("/t//a/b"), ["/t//a/b", "/t//a", "/t", "/"])
        self.assertEqual(rustpath.with_extension("/x//my.layout", "json"), "/x//my.json")
        self.assertEqual(rustpath.with_extension("/x//a/.", "json"), "/x//a.json")
        self.assertEqual(rustpath.with_extension("/x/a.b", ""), "/x/a")
        self.assertEqual(rustpath.with_extension("/x/..", "json"), "/x/..")


if __name__ == "__main__":
    unittest.main()
