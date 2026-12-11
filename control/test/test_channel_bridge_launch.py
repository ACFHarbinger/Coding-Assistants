"""Which Claude Channel bridge ``.mcp.json`` launches (lane P8 part 3), and that the running
Python bridge is recognised as the bridge by the liveness check.

The Python bridge (``mcp/claude-channel``) runs here on a temp ``CA_HOME``; no Claude CLI,
terminal or Rust binary runs.
"""

from __future__ import annotations

import json
import os
import subprocess
import unittest
from pathlib import Path

from src.agents.claude_channel import terminal
from src.agents.claude_channel.workspaces import CHANNEL_SERVER_KEY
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

    def test_setup_writes_the_python_bridge_into_mcp_json(self) -> None:
        ch = make_channel(self, spawn=lambda argv, cwd, env: 7)
        workspace = temp_dir(self) / "repo"
        workspace.mkdir()
        with open_hub() as hub:
            terminal.launch_claude_channel_session(hub, ch, str(workspace))
        mcp = json.loads((workspace / ".mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(mcp["mcpServers"][CHANNEL_SERVER_KEY], {
            "command": str(terminal.PYTHON_BRIDGE), "args": ["--workspace", os.path.realpath(workspace)]})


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
