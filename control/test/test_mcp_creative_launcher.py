"""Creative tools after lane R2: the Python-ported bridges resolve to ``mcp/bin/coding-assistants-mcp``.

The Rust ``coding-assistants-mcp`` bundle was deleted in R2. Without it on ``PATH`` the nine editor
bridges with a Python server in ``mcp/`` must still be found and written (lane X2 ported the last
four), and so must the four headless Rogue Play servers (inkscape, media, colab, comfyui).
``PATH`` is a temp dir (``McpEnv``); the launcher runs against a fake
``uv`` and never starts a real server.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path
from unittest import mock

from src.agents.mcp_client import invoke
from src.agents.mcp_config import creative
from src.agents.routes import mcp as family
from src.agents.mcp_config import registry
from src.agents.store import open_hub
from src.shared.request import Request
from test_mcp_support import McpEnv

REPO = Path(__file__).resolve().parents[2]
EDITOR_BRIDGES = {"ableton", "aseprite", "blender", "clipstudio", "godot", "krita", "opentoonz", "unity", "unreal"}
ART_SERVERS = {"colab", "comfyui", "inkscape", "media"}
PORTED = EDITOR_BRIDGES | ART_SERVERS


def _post(path: str, body: dict) -> object:
    row = next(r for r in family.ROUTES if (r.method, r.path) == ("POST", path))
    return row.call(Request(args=(), query={}, json=body))


class CreativeResolveTest(McpEnv):
    def test_launcher_is_the_checked_in_executable(self) -> None:
        self.assertEqual(creative.LAUNCHER, REPO / "mcp" / "bin" / "coding-assistants-mcp")
        self.assertTrue(creative.LAUNCHER.is_file())
        self.assertTrue(os.access(creative.LAUNCHER, os.X_OK))
        self.assertEqual(creative.EDITOR_BRIDGES, EDITOR_BRIDGES)
        self.assertEqual(creative.ART_SERVERS, ART_SERVERS)
        self.assertEqual(creative.PYTHON_PORTS, PORTED)
        for name in PORTED:
            self.assertTrue((REPO / "mcp" / name / "src" / "server.py").is_file(), name)

    def test_without_path_binary_ported_tools_use_the_launcher(self) -> None:
        # The verifier's repro: on a clean PATH every tool reported binaryFound=false.
        rows = {t["key"].removeprefix("coding-assistants-mcp-"): t
                for t in creative.build_status(self.ws, [], [])["tools"]}
        self.assertEqual({k for k, t in rows.items() if t["binaryFound"]}, PORTED)
        for name in PORTED:
            self.assertEqual(rows[name]["binaryPath"], str(creative.LAUNCHER))
        entries = creative.resolved_entries(creative.owned_keys())
        self.assertEqual({e.args[0] for e in entries}, PORTED)
        self.assertTrue(all(e.command == str(creative.LAUNCHER) for e in entries))

    def test_art_servers_are_headless_catalog_rows(self) -> None:
        # Same row shape as the nine editor bridges; no port, no gated flag, no app to detect.
        rows = {t["key"]: t for t in creative.build_status(self.ws, [], [])["tools"]}
        self.assertEqual(list(rows)[:9], [f"coding-assistants-mcp-{n}" for n in
                                          ("blender", "krita", "godot", "aseprite", "unreal", "unity", "opentoonz",
                                           "ableton", "clipstudio")])
        names = {"inkscape": "Inkscape", "media": "FFmpeg media tools", "colab": "Google Colab",
                 "comfyui": "ComfyUI node and build tools"}
        self.assertEqual(list(rows)[9:], [f"coding-assistants-mcp-{n}" for n in names])
        for name, display in names.items():
            row = rows[f"coding-assistants-mcp-{name}"]
            self.assertEqual((row["displayName"], row["transport"], row["port"], row["gatedFlag"], row["appRunning"],
                              row["binaryFound"], row["enabled"]),
                             (display, "subprocess", None, None, False, True, False), name)
            self.assertEqual(list(row), ["key", "displayName", "transport", "port", "gatedFlag", "binaryFound",
                                         "binaryPath", "appRunning", "enabled"])

    def test_art_server_set_enabled_writes_the_launcher_entry_and_disables_cleanly(self) -> None:
        for name in sorted(ART_SERVERS):
            key = f"coding-assistants-mcp-{name}"
            status = _post("/ca/mcp/creative/set-enabled", {"workspace": self.ws, "key": key, "enabled": True})
            self.assertEqual(len(status["writtenConfigs"]), 3, name)
            written = json.loads((self.workspace / ".mcp.json").read_text(encoding="utf-8"))
            self.assertEqual(written["mcpServers"][key],
                             {"command": str(creative.LAUNCHER), "args": [name, "--workspace", self.ws]})
        snippet = creative.codex_snippet(self.ws)
        for name in sorted(ART_SERVERS):
            self.assertIn(f'[mcp_servers.coding-assistants-mcp-{name}]\ncommand = "{creative.LAUNCHER}"\n'
                          f'args = ["{name}"]\n', snippet)
        status = _post("/ca/mcp/creative/set-enabled",
                       {"workspace": self.ws, "key": "coding-assistants-mcp-media", "enabled": False})
        written = json.loads((self.workspace / ".mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(written["mcpServers"]),
                         [f"coding-assistants-mcp-{n}" for n in ("colab", "comfyui", "inkscape")])
        self.assertEqual({t["key"] for t in status["tools"] if t["enabled"]},
                         {f"coding-assistants-mcp-{n}" for n in ("colab", "comfyui", "inkscape")})

    def test_invoke_lists_an_art_server_through_the_launcher(self) -> None:
        with open_hub() as hub:
            registry.set_enabled_keys(hub, self.ws, creative.SUFFIX, {"coding-assistants-mcp-inkscape"})
        self.assertEqual(invoke.servers(self.ws),
                         [{"key": "coding-assistants-mcp-inkscape", "displayName": "Inkscape", "kind": "creative",
                           "command": str(creative.LAUNCHER), "args": ["inkscape"]}])

    def test_set_enabled_writes_the_launcher_entry(self) -> None:
        status = _post("/ca/mcp/creative/set-enabled",
                       {"workspace": self.ws, "key": "coding-assistants-mcp-aseprite", "enabled": True})
        self.assertEqual(len(status["writtenConfigs"]), 3)
        written = json.loads((self.workspace / ".mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(written["mcpServers"]["coding-assistants-mcp-aseprite"],
                         {"command": str(creative.LAUNCHER), "args": ["aseprite", "--workspace", self.ws]})

    def test_tool_without_a_launcher_is_not_written(self) -> None:
        with mock.patch.object(creative, "LAUNCHER", self.root / "gone" / "coding-assistants-mcp"):
            status = _post("/ca/mcp/creative/set-enabled",
                           {"workspace": self.ws, "key": "coding-assistants-mcp-godot", "enabled": True})
        self.assertEqual(status["writtenConfigs"], [])
        self.assertFalse((self.workspace / ".mcp.json").exists())

    def test_path_binary_wins_over_the_launcher(self) -> None:
        binary = self.placeholder("coding-assistants-mcp")
        spec = creative.tool("coding-assistants-mcp-unity")
        assert spec is not None
        self.assertEqual(creative.resolve(spec), binary)
        krita = creative.tool("coding-assistants-mcp-krita")
        assert krita is not None
        self.assertEqual(creative.resolve(krita), binary)

    def test_missing_launcher_finds_nothing(self) -> None:
        with mock.patch.object(creative, "LAUNCHER", self.root / "gone" / "coding-assistants-mcp"):
            self.assertEqual(creative.resolved_entries(creative.owned_keys()), [])

    def test_invoke_lists_every_tool_through_the_launcher(self) -> None:
        with open_hub() as hub:
            registry.set_enabled_keys(hub, self.ws, creative.SUFFIX,
                                      {"coding-assistants-mcp-ableton", "coding-assistants-mcp-blender"})
        rows = invoke.servers(self.ws)
        self.assertEqual(rows, [{"key": "coding-assistants-mcp-ableton", "displayName": "Ableton Live",
                                 "kind": "creative", "command": str(creative.LAUNCHER),
                                 "args": ["ableton", "--port", "9770"]},
                                {"key": "coding-assistants-mcp-blender", "displayName": "Blender",
                                 "kind": "creative", "command": str(creative.LAUNCHER),
                                 "args": ["blender", "--port", "9765"]}])


class LauncherTest(McpEnv):
    """``mcp/bin/coding-assistants-mcp`` keeps the Rust bundle's command line (the deleted ``crates/mcp/bundle``)."""

    def run_launcher(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(creative.LAUNCHER), *args], capture_output=True, text=True,
                              env={"PATH": str(self.bin)}, cwd=self.ws, timeout=30, check=False)

    def fake_uv(self) -> None:
        # Prints its working directory, then one argument per line.
        uv = self.bin / "uv"
        uv.write_text("#!/bin/sh\npwd\nfor a in \"$@\"; do printf '%s\\n' \"$a\"; done\n", encoding="utf-8")
        uv.chmod(0o755)

    def test_ported_tool_runs_its_python_server_through_uv(self) -> None:
        # The caller's working directory is kept (Rust ran in it), so relative sprite and config
        # paths still resolve where the client meant them.
        self.fake_uv()
        done = self.run_launcher("ableton", "--port", "9770", "--workspace", self.ws)
        self.assertEqual(done.returncode, 0, done.stderr)
        project = REPO / "mcp" / "ableton"
        self.assertEqual(done.stdout.splitlines(),
                         [os.path.realpath(self.ws), "run", "--project", str(project), "python",
                          str(project / "src" / "server.py"), "--port", "9770", "--workspace", self.ws])

    def test_godot_runs_the_godot_project(self) -> None:
        # CA's port lives in mcp/godot (a different server from Rogue Play's mcp/godot).
        self.fake_uv()
        done = self.run_launcher("godot", "--port", "9767")
        self.assertEqual(done.returncode, 0, done.stderr)
        project = REPO / "mcp" / "godot"
        self.assertEqual(done.stdout.splitlines()[1:], ["run", "--project", str(project), "python",
                                                       str(project / "src" / "server.py"), "--port", "9767"])

    def test_every_catalog_tool_has_a_server(self) -> None:
        self.fake_uv()
        for name in sorted(PORTED):
            done = self.run_launcher(name)
            self.assertEqual(done.returncode, 0, (name, done.stderr))
        self.assertEqual({t.default_args[0] for t in creative.CATALOG}, PORTED)

    def test_art_server_runs_its_python_server_through_uv(self) -> None:
        self.fake_uv()
        done = self.run_launcher("media", "--workspace", self.ws)
        self.assertEqual(done.returncode, 0, done.stderr)
        project = REPO / "mcp" / "media"
        self.assertEqual(done.stdout.splitlines(),
                         [os.path.realpath(self.ws), "run", "--project", str(project), "python",
                          str(project / "src" / "server.py"), "--workspace", self.ws])

    def test_usage_and_unknown_tool(self) -> None:
        # bundle/src/main.rs: no argument is usage + exit 1, --help/-h/help is usage + exit 0,
        # an unknown tool is "unknown MCP tool: <name>" + usage + exit 1.
        self.assertEqual(self.run_launcher().returncode, 1)
        for flag in ("--help", "-h", "help"):
            done = self.run_launcher(flag)
            self.assertEqual(done.returncode, 0)
            self.assertTrue(done.stderr.startswith("Usage: coding-assistants-mcp <tool> [args...]"))
        done = self.run_launcher("nope")
        self.assertEqual(done.returncode, 1)
        self.assertTrue(done.stderr.startswith("unknown MCP tool: nope\n\nUsage:"))

    def test_missing_uv_exits_1(self) -> None:
        done = self.run_launcher("unity")
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stderr, "coding-assistants-mcp: uv not found on PATH\n")

    def test_launcher_lists_the_same_ports_as_control(self) -> None:
        loader = SourceFileLoader("ca_mcp_launcher", str(creative.LAUNCHER))
        spec = importlib.util.spec_from_loader("ca_mcp_launcher", loader)
        assert spec is not None
        module = importlib.util.module_from_spec(spec)
        with mock.patch.object(sys, "dont_write_bytecode", True):
            loader.exec_module(module)
        self.assertEqual(set(module.PORTED), creative.EDITOR_BRIDGES)
        self.assertEqual(set(module.ART_SERVERS), creative.ART_SERVERS)
        self.assertEqual(set(module.PORTED) | set(module.ART_SERVERS), creative.PYTHON_PORTS)
        self.assertFalse(hasattr(module, "NOT_PORTED"))
        self.assertEqual(module.DIRS, {})
        for name in PORTED:
            self.assertTrue((REPO / "mcp" / module.DIRS.get(name, name) / "src" / "server.py").is_file(), name)
