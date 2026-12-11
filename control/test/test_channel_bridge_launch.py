"""Which Claude Channel bridge ``.mcp.json`` launches (lane P8 part 3), and that the running
Python bridge is recognised as the bridge by the liveness check.

The Python bridge (``mcp/claude-channel``) runs here on a temp ``CA_HOME``; no Claude CLI,
terminal or Rust binary runs.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from src.agents.claude_channel import terminal
from src.agents.claude_channel.workspaces import CHANNEL_SERVER_KEY, workspace_servers_path
from src.agents.store import open_hub
from src.shared.errors import JobError

from support import TempHome
from test_capture_fakes import temp_dir
from test_channel_claude import make_channel


class BridgeChoiceTest(TempHome):
    def test_the_python_bridge_is_the_default(self) -> None:
        for env in ({}, {terminal.BRIDGE_CHOICE_ENV: ""}, {terminal.BRIDGE_CHOICE_ENV: " python "}):
            self.assertEqual(terminal.bridge_binary(make_channel(self, env=env)), str(terminal.PYTHON_BRIDGE))
        self.assertTrue(terminal.PYTHON_BRIDGE.is_file())
        self.assertTrue(os.access(terminal.PYTHON_BRIDGE, os.X_OK))
        self.assertEqual(terminal.PYTHON_BRIDGE.name, terminal.CHANNEL_BRIDGE_EXECUTABLE)

    def test_rust_is_still_selectable(self) -> None:
        bin_dir = temp_dir(self)
        rust = bin_dir / terminal.CHANNEL_BRIDGE_EXECUTABLE
        rust.write_text("", encoding="utf-8")  # never executed
        ch = make_channel(self, path_dirs=[bin_dir], env={terminal.BRIDGE_CHOICE_ENV: "rust"})
        self.assertEqual(terminal.bridge_binary(ch), str(rust))

    def test_an_unknown_choice_is_refused(self) -> None:
        with self.assertRaises(JobError) as caught:
            terminal.bridge_binary(make_channel(self, env={terminal.BRIDGE_CHOICE_ENV: "go"}))
        self.assertEqual((str(caught.exception), caught.exception.status),
                         ("CA_CLAUDE_CHANNEL_BRIDGE must be python or rust, not go", 400))

    def test_a_missing_python_bridge_is_refused(self) -> None:
        missing = temp_dir(self) / "gone" / terminal.CHANNEL_BRIDGE_EXECUTABLE
        with mock.patch.object(terminal, "PYTHON_BRIDGE", missing), self.assertRaises(JobError) as caught:
            terminal.bridge_binary(make_channel(self))
        self.assertEqual((str(caught.exception), caught.exception.status),
                         (f"Claude Channel bridge not found at {missing}", 400))

    def test_setup_writes_the_python_bridge_into_mcp_json(self) -> None:
        ch = make_channel(self, spawn=lambda argv, cwd, env: 7)
        workspace = temp_dir(self) / "repo"
        workspace.mkdir()
        with open_hub() as hub:
            terminal.launch_claude_channel_session(hub, ch, str(workspace))
        mcp = json.loads((workspace / ".mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(mcp["mcpServers"][CHANNEL_SERVER_KEY], {
            "command": str(terminal.PYTHON_BRIDGE), "args": ["--workspace", os.path.realpath(workspace)]})


def _python3_is_new_enough() -> bool:
    found = shutil.which("python3")
    if found is None:
        return False
    done = subprocess.run([found, "-c", "import sys; raise SystemExit(sys.version_info < (3, 12))"], check=False)
    return done.returncode == 0


class RetargetTest(TempHome):
    """A workspace set up before the Python bridge existed is moved to it on the next launch."""

    def setUp(self) -> None:
        super().setUp()
        self.workspace = temp_dir(self) / "repo"
        self.workspace.mkdir()
        self.ws = os.path.realpath(self.workspace)
        self.spawned = []
        self.rust_dir = temp_dir(self)
        self.rust = self.rust_dir / terminal.CHANNEL_BRIDGE_EXECUTABLE
        self.rust.write_text("", encoding="utf-8")  # never executed

    def channel(self, **env: str):  # noqa: ANN201
        return make_channel(self, spawn=lambda argv, cwd, e: self.spawned.append(argv) or 7,
                            path_dirs=[self.rust_dir], env=env)

    def write_setup(self, command: str, display_name: str = "My repo") -> Path:
        """``.mcp.json`` and the canonical config as an earlier setup (and a rename) left them."""
        (self.workspace / ".mcp.json").write_text(json.dumps({"mcpServers": {
            "mine": {"command": "keep"},
            CHANNEL_SERVER_KEY: {"command": command, "args": ["--workspace", self.ws]}}}), encoding="utf-8")
        with open_hub() as hub:
            canonical = Path(workspace_servers_path(hub, self.ws))
        canonical.parent.mkdir(parents=True, exist_ok=True)
        canonical.write_text(json.dumps({
            "mcpServers": {CHANNEL_SERVER_KEY: {"command": command, "args": ["--workspace", self.ws]}},
            "_workspace": self.ws, "_display_name": display_name}), encoding="utf-8")
        return canonical

    def launch(self, ch) -> None:  # noqa: ANN001
        with open_hub() as hub:
            terminal.launch_claude_channel_session(hub, ch, str(self.workspace))

    def read(self, path: Path) -> dict:
        return json.loads(path.read_text(encoding="utf-8"))

    def test_an_old_rust_entry_is_moved_to_the_python_bridge(self) -> None:
        """The verifier's repro: the Rust binary path in ``.mcp.json`` was kept forever."""
        canonical = self.write_setup(str(self.rust))
        self.launch(self.channel())
        mcp = self.read(self.workspace / ".mcp.json")
        self.assertEqual(mcp["mcpServers"], {
            "mine": {"command": "keep"},
            CHANNEL_SERVER_KEY: {"command": str(terminal.PYTHON_BRIDGE), "args": ["--workspace", self.ws]}})
        self.assertEqual(self.read(canonical), {
            "mcpServers": {CHANNEL_SERVER_KEY: {"command": str(terminal.PYTHON_BRIDGE),
                                                "args": ["--workspace", self.ws]}},
            "_workspace": self.ws, "_display_name": "My repo"})
        self.assertEqual(len(self.spawned), 1)
        before = ((self.workspace / ".mcp.json").stat().st_mtime_ns, canonical.stat().st_mtime_ns)
        self.launch(self.channel())  # a second launch writes nothing
        self.assertEqual(((self.workspace / ".mcp.json").stat().st_mtime_ns, canonical.stat().st_mtime_ns), before)

    def test_a_missing_bridge_file_is_replaced(self) -> None:
        gone = str(temp_dir(self) / "old-worktree" / "mcp" / "claude-channel" / "bin" /
                   terminal.CHANNEL_BRIDGE_EXECUTABLE)
        self.write_setup(gone)
        self.launch(self.channel())
        self.assertEqual(self.read(self.workspace / ".mcp.json")["mcpServers"][CHANNEL_SERVER_KEY]["command"],
                         str(terminal.PYTHON_BRIDGE))

    def test_a_working_python_bridge_from_another_checkout_stays(self) -> None:
        other = temp_dir(self) / "other" / "mcp" / "claude-channel" / "bin"
        other.mkdir(parents=True)
        (other / terminal.CHANNEL_BRIDGE_EXECUTABLE).write_text("", encoding="utf-8")
        canonical = self.write_setup(str(other / terminal.CHANNEL_BRIDGE_EXECUTABLE))
        before = (self.workspace / ".mcp.json").read_bytes(), canonical.read_bytes()
        self.launch(self.channel())
        self.assertEqual(((self.workspace / ".mcp.json").read_bytes(), canonical.read_bytes()), before)

    def test_rust_pinned_keeps_a_rust_entry_and_moves_a_python_one(self) -> None:
        canonical = self.write_setup(str(self.rust))
        before = (self.workspace / ".mcp.json").read_bytes(), canonical.read_bytes()
        self.launch(self.channel(**{terminal.BRIDGE_CHOICE_ENV: "rust"}))
        self.assertEqual(((self.workspace / ".mcp.json").read_bytes(), canonical.read_bytes()), before)
        self.write_setup(str(terminal.PYTHON_BRIDGE))
        self.launch(self.channel(**{terminal.BRIDGE_CHOICE_ENV: "rust"}))
        self.assertEqual(self.read(canonical)["mcpServers"][CHANNEL_SERVER_KEY]["command"], str(self.rust))

    def test_rust_pinned_without_the_rust_binary_keeps_a_working_python_entry(self) -> None:
        """Fix round 2: retargeting to a Rust binary not on PATH must not break a workspace that
        launched before; Rust's ensure_claude_channel_setup never looked for the binary then."""
        canonical = self.write_setup(str(terminal.PYTHON_BRIDGE))
        before = (self.workspace / ".mcp.json").read_bytes(), canonical.read_bytes()
        self.rust.unlink()
        self.launch(self.channel(**{terminal.BRIDGE_CHOICE_ENV: "rust"}))
        self.assertEqual(((self.workspace / ".mcp.json").read_bytes(), canonical.read_bytes()), before)
        self.assertEqual(len(self.spawned), 1)

    def test_a_dead_entry_with_no_bridge_to_move_to_is_refused(self) -> None:
        gone = str(temp_dir(self) / "old" / terminal.CHANNEL_BRIDGE_EXECUTABLE)
        self.write_setup(gone)
        self.rust.unlink()
        with self.assertRaises(JobError) as caught:
            self.launch(self.channel(**{terminal.BRIDGE_CHOICE_ENV: "rust"}))
        self.assertEqual(caught.exception.status, 400)
        self.assertEqual(self.spawned, [])

    def test_hand_written_and_empty_entries_are_left_alone(self) -> None:
        for entry in ({}, {"command": "/opt/my-wrapper", "args": []}, {"command": 7}):
            with self.subTest(entry=entry):
                text = json.dumps({"mcpServers": {CHANNEL_SERVER_KEY: entry}})
                (self.workspace / ".mcp.json").write_text(text, encoding="utf-8")
                self.launch(self.channel())
                self.assertEqual((self.workspace / ".mcp.json").read_text(encoding="utf-8"), text)


class BridgeDetectionTest(TempHome):
    def test_the_python_launcher_counts_as_the_bridge(self) -> None:
        ws = "/repo"
        for command in (f"python3 /x/coding-assistants-claude-channel --workspace {ws}",
                        f"/usr/bin/python3.12 /x/coding-assistants-claude-channel --workspace {ws}",
                        f"python /x/coding-assistants-claude-channel --x --workspace {ws}"):
            self.assertTrue(terminal.command_is_channel_bridge_for(command, ws), command)
        for command in (f"python3 /x/server.py --workspace {ws}",
                        f"python3 /x/coding-assistants-claude-channel --workspace {ws}-other",
                        "python3", f"python3 -m coding-assistants-claude-channel --workspace {ws}",
                        f"pythonista /x/coding-assistants-claude-channel --workspace {ws}"):
            self.assertFalse(terminal.command_is_channel_bridge_for(command, ws), command)

    @unittest.skipUnless(os.path.isdir("/proc/self"), "needs /proc")
    @unittest.skipUnless(_python3_is_new_enough(), "the launcher's #!/usr/bin/env python3 needs Python 3.12+")
    def test_a_running_python_bridge_is_detected_from_its_command_line(self) -> None:
        """Runs the launcher through its shebang, answers ``initialize``, and reads its argv as
        ``ps -eo args=`` would."""
        workspace = str(temp_dir(self))
        env = {**os.environ, "CA_HOME": str(self.home), "HOME": str(self.home)}
        proc = subprocess.Popen([str(terminal.PYTHON_BRIDGE), "--workspace", workspace], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.addCleanup(proc.wait, 10)
        self.addCleanup(lambda: proc.poll() is None and proc.kill())
        proc.stdin.write(b'{"jsonrpc":"2.0","id":1,"method":"initialize"}\n')
        proc.stdin.flush()
        line = json.loads(proc.stdout.readline())
        self.assertEqual(line["result"]["serverInfo"]["name"], "coding-assistants-channel")
        command = " ".join(Path(f"/proc/{proc.pid}/cmdline").read_bytes().decode().split("\0")).strip()
        self.assertTrue(terminal.command_is_channel_bridge_for(command, workspace), command)
        proc.stdin.close()
        self.assertEqual(proc.wait(10), 0)
        proc.stdout.close()
        proc.stderr.close()
