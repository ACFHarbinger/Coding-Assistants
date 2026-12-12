"""``crates/claude/src/main/cli.rs``: ``--setup`` / ``--list`` / ``--rename`` / ``--delete``.

``--setup`` runs in-process with a fake ``register_managed_harness_session`` (lane P8 part 1
has not ported it); the others run the launcher as a subprocess on a temp hub.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys

from channel_support import LAUNCHER, TempHub

import cli
from src.agents.claude_channel.context import Channel
from src.agents.harness.capture.context import Capture
from src.agents.harness.capture.seams import Seams
from src.agents.providers.deps import Deps


class CliTest(TempHub):
    def run_cli(self, *args: str) -> tuple[int, str, str]:
        env = {k: v for k, v in os.environ.items()}
        done = subprocess.run([sys.executable, str(LAUNCHER), *args], capture_output=True, text=True, env=env,
                              cwd=str(self.home), timeout=60)
        return done.returncode, done.stdout, done.stderr

    def channel(self, registered: list) -> Channel:  # noqa: ANN001
        def register(hub, harness, workspace, disk_session_id, managed_pid):  # noqa: ANN001, ANN202
            registered.append((harness, workspace, disk_session_id.startswith("channel:"), managed_pid))
            return {}

        deps = Deps.offline(self.home)
        seams = Seams(register_managed_harness_session=register)
        return Channel(capture=Capture(deps=deps, seams=seams), own_pid=lambda: 4242)

    def setup(self, workspace: str) -> tuple[int, str, str, list]:
        registered: list = []
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.run_setup(["--workspace", workspace], self.channel(registered))
        return code, out.getvalue(), err.getvalue(), registered

    def test_workspace_arg_reads_the_flag(self) -> None:
        self.assertEqual(cli.workspace_arg(["--workspace", "/abs/repo"]), "/abs/repo")

    def test_workspace_arg_falls_back_to_cwd_when_absent(self) -> None:
        self.assertEqual(cli.workspace_arg([]), os.getcwd())

    def test_setup_writes_the_workspace_mcp_json_and_keeps_other_servers(self) -> None:
        """merge_mcp_config_preserves_other_servers, merge_mcp_config_overwrites_only_its_own_entry."""
        workspace = self.home / "repo"
        workspace.mkdir()
        (workspace / ".mcp.json").write_text(json.dumps({"mcpServers": {
            "other-server": {"command": "y"}, "coding-assistants-channel": {"command": "stale"}}}), encoding="utf-8")
        code, out, err, registered = self.setup(str(workspace))
        self.assertEqual((code, err), (0, ""))
        real = os.path.realpath(workspace)
        self.assertEqual(registered, [("claude", real, True, 4242)])
        self.assertEqual(out.splitlines(), [
            f"Claude Channel configured for {real}.",
            f"Wrote {real}/.mcp.json.",
            "Start Claude Code in this workspace with: claude --channels",
            "(research preview; requires Claude Code 2.1.231+, Anthropic authentication, and "
            "--dangerously-load-development-channels until this bridge is allowlisted)",
        ])
        written = (workspace / ".mcp.json").read_text(encoding="utf-8")
        self.assertTrue(written.endswith("}\n"))
        servers = json.loads(written)["mcpServers"]
        self.assertEqual(servers["other-server"], {"command": "y"})
        self.assertEqual(servers["coding-assistants-channel"],
                         {"command": str(cli.LAUNCHER), "args": ["--workspace", real]})

    def test_setup_creates_a_fresh_mcp_json(self) -> None:
        """merge_mcp_config_creates_a_fresh_file_when_none_exists."""
        workspace = self.home / "fresh"
        workspace.mkdir()
        code, _out, _err, _ = self.setup(str(workspace))
        self.assertEqual(code, 0)
        servers = json.loads((workspace / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(list(servers), ["coding-assistants-channel"])

    def test_setup_refusals_use_rust_text(self) -> None:
        code, out, err, _ = self.setup("relative/path")
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(err, "Claude Channel setup failed: invalid argument: "
                              "Claude Channel setup requires an absolute workspace\n")

    def test_list_rename_and_delete(self) -> None:
        self.assertEqual(self.run_cli("--list"),
                         (0, "No workspaces configured yet. Run --setup --workspace <abs path> first.\n", ""))
        workspace = self.home / "repo"
        workspace.mkdir()
        real = os.path.realpath(workspace)
        self.assertEqual(self.setup(str(workspace))[0], 0)
        self.assertEqual(self.run_cli("--list"), (0, f"repo\t{real}\n", ""))
        self.assertEqual(self.run_cli("--rename", "--workspace", str(workspace), "--name", "  Mine "),
                         (0, f'Renamed {real} to "  Mine ".\n', ""))
        self.assertEqual(self.run_cli("--list"), (0, f"Mine\t{real}\n", ""))
        self.assertEqual(self.run_cli("--rename", "--workspace", str(workspace)),
                         (1, "", "--rename requires --workspace <abs path> --name <new display name>\n"))
        self.assertEqual(self.run_cli("--rename", "--workspace", str(workspace), "--name", " "),
                         (1, "", "failed to rename: invalid argument: Channel workspace display name must not be "
                                 "empty\n"))
        self.assertEqual(self.run_cli("--delete", "--workspace", str(workspace)), (0, (
            f"Removed the Channel configuration for {real}. Its own .mcp.json is untouched — remove the "
            "\"coding-assistants-channel\" entry there yourself if you no longer want it.\n"), ""))
        self.assertEqual(self.run_cli("--list")[1],
                         "No workspaces configured yet. Run --setup --workspace <abs path> first.\n")
        code, _out, err = self.run_cli("--rename", "--workspace", str(workspace), "--name", "x")
        self.assertEqual((code, err), (1, f"failed to rename: not found: no Channel configuration for {real}\n"))
