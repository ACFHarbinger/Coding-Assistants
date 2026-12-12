"""Tests for sync_agent_config: every generated config parses and names every server."""

from __future__ import annotations

import json
import sys
import tomllib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sync_agent_config as sac  # noqa: E402


class GeneratedConfigTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not (sac.ROOT / "game" / "project.godot").is_file():
            raise unittest.SkipTest("generated configuration uses the Rogue Play host's .agent tree")
        cls.servers = sac.load_servers()
        cls.files = sac.generated_files()

    def test_json_configs_list_every_server(self) -> None:
        for rel in (
            ".mcp.json",
            ".cursor/mcp.json",
            ".gemini/settings.json",
            ".kimi-code/mcp.json",
            f"{sac.ANTIGRAVITY_PLUGIN_DIR}/mcp_config.json",
        ):
            data = json.loads(self.files[rel])
            self.assertEqual(set(data["mcpServers"]), set(self.servers), rel)

    def test_antigravity_plugin_manifest_and_relative_cwd(self) -> None:
        manifest = json.loads(self.files[f"{sac.ANTIGRAVITY_PLUGIN_DIR}/plugin.json"])
        self.assertEqual(manifest["name"], "rogue-play-mcp")
        self.assertTrue(manifest["description"])
        allowed_keys = {
            "name",
            "displayName",
            "description",
            "version",
            "author",
            "homepage",
            "repository",
            "logo",
            "suggestedPrompts",
            "disabled",
        }
        self.assertTrue(set(manifest) <= allowed_keys)

        mcp_cfg = json.loads(self.files[f"{sac.ANTIGRAVITY_PLUGIN_DIR}/mcp_config.json"])
        plugin_dir = sac.ROOT / sac.ANTIGRAVITY_PLUGIN_DIR
        for name, srv in self.servers.items():
            entry = mcp_cfg["mcpServers"][name]
            self.assertEqual(entry["command"], srv["command"])
            self.assertEqual(entry["args"], srv["args"])
            self.assertEqual(entry["cwd"], f"../../../{srv['dir']}")
            self.assertTrue((plugin_dir / entry["cwd"] / entry["args"][-1]).resolve().is_file(), name)

    def test_symlinks_cover_every_agent_and_never_link_bus_cache(self) -> None:
        link_map = dict(sac.SYMLINKS)
        for link, target in sac.SYMLINKS:
            self.assertNotIn("cache", target, link)
            self.assertNotIn("AGENT_BUS", target, link)
            resolved = (sac.ROOT / Path(link).parent / target).resolve()
            self.assertTrue(resolved.is_dir(), f"{link} -> {target}")
        for agent_dir in (".agents", ".claude", ".codex", ".cursor", ".vibe", ".gemini", ".kimi-code"):
            for sub in ("skills", "workflows", "prompts", "tools", "archive"):
                self.assertIn(f"{agent_dir}/{sub}", link_map)
            if agent_dir != ".cursor":
                self.assertIn(f"{agent_dir}/rules", link_map)

    def test_toml_configs_parse_and_list_every_server(self) -> None:
        codex = tomllib.loads(self.files[".codex/config.toml"])
        self.assertEqual(set(codex["mcp_servers"]), set(self.servers))
        vibe = tomllib.loads(self.files[".vibe/config.toml"])
        self.assertEqual({s["name"] for s in vibe["mcp_servers"]}, set(self.servers))
        for wf in Path(sac.SRC / "workflows").glob("*.md"):
            cmd = tomllib.loads(self.files[f".gemini/commands/{wf.stem}.toml"])
            self.assertEqual(cmd["prompt"].strip(), wf.read_text().strip())

    def test_server_dirs_and_entry_points_exist(self) -> None:
        for name, srv in self.servers.items():
            entry = sac.ROOT / srv["dir"] / srv["args"][-1]
            self.assertTrue(entry.is_file(), f"{name}: {entry}")

    def test_hand_written_cursor_rule_is_never_generated(self) -> None:
        self.assertNotIn(".cursor/rules/protected-filter-files.mdc", self.files)


class ServerCommandTest(unittest.TestCase):
    def test_git_root_command_enters_server_dir(self) -> None:
        cmd, args = sac.git_root_command({"dir": "mcp/x", "command": "uv", "args": ["run", "python", "a b.py"]})
        self.assertEqual(cmd, "sh")
        self.assertIn('/mcp/x" && exec uv run python \'a b.py\'', args[1])


if __name__ == "__main__":
    unittest.main()
