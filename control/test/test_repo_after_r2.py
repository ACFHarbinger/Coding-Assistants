"""Checked-in files that must not point at what lane R2 deleted.

R2 removed the Tauri app, the React UI, ``crates/hub``, ``crates/cli``, ``crates/claude`` and the
Rust MCP servers that have a Python port. The Rust servers with no Python port are held as source
in ``crates/mcp`` (outside the Cargo workspace). These checks read files only.
"""

from __future__ import annotations

import re
import tomllib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PORTED = ("ableton", "aseprite", "clipstudio", "unity", "unreal")
HELD = ("blender", "godot", "krita", "opentoonz", "core", "bundle")


class CargoWorkspaceTest(unittest.TestCase):
    def test_members_exist_and_held_crates_are_excluded(self) -> None:
        workspace = tomllib.loads((REPO / "Cargo.toml").read_text(encoding="utf-8"))["workspace"]
        self.assertEqual(workspace["members"], ["crates/tui"])
        self.assertEqual(workspace["exclude"], ["crates/mcp"])
        for name in HELD:
            self.assertTrue((REPO / "crates" / "mcp" / name / "Cargo.toml").is_file(), name)
        for name in PORTED:
            self.assertFalse((REPO / "crates" / "mcp" / name).exists(), name)
        for gone in ("src-tauri", "src", "crates/hub", "crates/cli", "crates/claude", "package.json"):
            self.assertFalse((REPO / gone).exists(), gone)


class LiveDocsTest(unittest.TestCase):
    def test_plugin_readmes_do_not_send_people_to_deleted_rust(self) -> None:
        for readme in sorted((REPO / "plugins").glob("*/README.md")):
            text = readme.read_text(encoding="utf-8")
            with self.subTest(readme=readme.parent.name):
                self.assertNotIn("cargo test", text)
                self.assertNotIn("hub::mcp", text)
                if readme.parent.name in PORTED:
                    self.assertNotIn('"command": "/path/to/coding-assistants-mcp"', text)
                    self.assertIn("mcp/bin/coding-assistants-mcp", text)
                    self.assertNotIn("Lane R2 deleted the Rust MCP half", text)

    def test_dependency_policy_names_only_the_audits_ci_runs(self) -> None:
        text = (REPO / "docs" / "DEPENDENCY_POLICY.md").read_text(encoding="utf-8")
        self.assertNotIn("npm audit", text)
        workflow = (REPO / ".github" / "workflows" / "security.yml").read_text(encoding="utf-8")
        for audit in ("cargo audit", "pip-audit"):
            self.assertIn(audit, text)
            self.assertIn(audit, workflow)

    def test_codex_config_launches_no_rust_build_output(self) -> None:
        text = (REPO / ".codex" / "config.toml").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"target/(debug|release)|crates/", text))
        self.assertIn("mcp/claude-channel/bin/coding-assistants-claude-channel", text)


class DevcontainerTest(unittest.TestCase):
    def test_tools_are_installed_for_the_user_that_runs_post_create(self) -> None:
        dockerfile = (REPO / ".devcontainer" / "Dockerfile").read_text(encoding="utf-8")
        self.assertNotIn("/root/", dockerfile)
        user_at = dockerfile.index("USER vscode")
        for install in ("astral.sh/uv/install.sh", "uv tool install pre-commit", "sh.rustup.rs"):
            self.assertGreater(dockerfile.index(install), user_at, install)
        self.assertIn("/home/vscode/.local/bin", dockerfile)


if __name__ == "__main__":
    unittest.main()
