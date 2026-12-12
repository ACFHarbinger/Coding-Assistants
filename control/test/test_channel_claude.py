"""Claude Channel workspaces, liveness and connect (lane P8 part 2), ported from Rust.

Each test names its source test. Processes are scripted: ``spawn`` records argv, ``ps`` and
``claude agents --json`` are fakes. No terminal, CLI or bridge binary runs.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from unittest import mock

from src.agents.claude_channel import sessions, terminal, workspaces
from src.agents.claude_channel.context import Channel
from src.agents.claude_channel.workspaces import CHANNEL_SERVER_KEY
from src.agents.harness.capture.context import Capture
from src.agents.harness.capture.seams import Seams
from src.agents.providers.deps import Deps, Ran
from src.agents.routes import ANY, OVERSEER, all_routes
from src.agents.routes import channel as channel_routes
from src.agents.store import open_hub
from src.agents.store.errors import StoreError
from src.server import accounts
from src.shared.errors import JobError

from support import ServerCase, TempHome
from test_capture_fakes import fake_seams, get_harness_session, temp_dir


def make_channel(case, *, processes=None, run=None, spawn=None, path_dirs=(), env=None) -> Channel:  # noqa: ANN001
    home = temp_dir(case)
    env = {"PATH": os.pathsep.join(str(d) for d in path_dirs), **(env or {})}
    deps = Deps.offline(home, env=env, **({"run": run} if run is not None else {}))
    kwargs = {"spawn": spawn} if spawn is not None else {}
    return Channel(capture=Capture(deps=deps, seams=fake_seams(processes)), own_pid=lambda: 4242, **kwargs)


class WorkspacesTest(TempHome):
    """``bridge/channels/claude/workspaces.rs`` tests."""

    def setUp(self) -> None:
        super().setUp()
        self.ch = make_channel(self)
        self.dir = temp_dir(self)
        self.workspace = str(self.dir / "repo")
        os.makedirs(self.workspace)

    def test_setup_registers_a_managed_session_and_returns_mcp_config(self) -> None:
        bridge = "/usr/local/bin/claude-channel"
        with open_hub() as hub:
            config = workspaces.setup_claude_channel(hub, self.ch, self.workspace, bridge)
            self.assertEqual(config["mcpServers"][CHANNEL_SERVER_KEY]["command"], bridge)
            registration = get_harness_session(hub, "claude", self.workspace)
        self.assertEqual((registration["mode"], registration["managed_pid"]), ("managed", 4242))
        self.assertTrue(registration["disk_session_id"].startswith("channel:"))

    def test_setup_rejects_a_relative_workspace(self) -> None:
        with open_hub() as hub, self.assertRaises(StoreError) as caught:
            workspaces.setup_claude_channel(hub, self.ch, "relative/path", "claude-channel")
        self.assertEqual(str(caught.exception), "invalid argument: Claude Channel setup requires an absolute workspace")

    def test_setup_writes_a_canonical_copy_and_an_empty_global_base(self) -> None:
        bridge = "/usr/local/bin/coding-assistants-claude-channel"
        with open_hub() as hub:
            workspaces.setup_claude_channel(hub, self.ch, self.workspace, bridge)
            global_path = workspaces.global_servers_path(hub)
            canonical_path = workspaces.workspace_servers_path(hub, self.workspace)
        self.assertEqual(Path(global_path).read_text(encoding="utf-8"), '{\n  "mcpServers": {}\n}\n')
        canonical = workspaces.read_mcp_config(canonical_path)
        self.assertEqual(canonical["_workspace"], self.workspace)
        self.assertEqual(canonical["_display_name"], "repo")
        self.assertEqual(canonical["mcpServers"][CHANNEL_SERVER_KEY],
                         {"command": bridge, "args": ["--workspace", self.workspace]})

    def test_setup_merges_the_global_base_layer_into_the_effective_config(self) -> None:
        with open_hub() as hub:
            os.makedirs(workspaces.servers_dir(hub))
            Path(workspaces.global_servers_path(hub)).write_text(
                '{"mcpServers":{"shared-tool":{"command":"shared"}}}', encoding="utf-8")
            effective = workspaces.setup_claude_channel(hub, self.ch, self.workspace, "bridge")
        self.assertEqual(effective["mcpServers"]["shared-tool"]["command"], "shared")
        self.assertEqual(effective["mcpServers"][CHANNEL_SERVER_KEY]["command"], "bridge")
        self.assertNotIn("_workspace", effective)

    def test_distinct_workspaces_sharing_a_directory_name_do_not_collide(self) -> None:
        a, b = str(self.dir / "a" / "repo"), str(self.dir / "b" / "repo")
        with open_hub() as hub:
            workspaces.setup_claude_channel(hub, self.ch, a, "bridge")
            workspaces.setup_claude_channel(hub, self.ch, b, "bridge")
            self.assertNotEqual(workspaces.workspace_servers_path(hub, a), workspaces.workspace_servers_path(hub, b))
            self.assertEqual(len(workspaces.list_channel_workspaces(hub)), 2)

    def test_list_rename_and_delete_manage_the_registry(self) -> None:
        with open_hub() as hub:
            workspaces.setup_claude_channel(hub, self.ch, self.workspace, "bridge")
            self.assertEqual(workspaces.list_channel_workspaces(hub),
                             [{"workspace": self.workspace, "display_name": "repo"}])
            workspaces.rename_channel_workspace(hub, self.workspace, "My Repo")
            self.assertEqual(workspaces.list_channel_workspaces(hub)[0]["display_name"], "My Repo")
            workspaces.delete_channel_workspace(hub, self.ch, self.workspace)
            self.assertEqual(workspaces.list_channel_workspaces(hub), [])
            self.assertEqual(get_harness_session(hub, "claude", self.workspace)["mode"], "observed")

    def test_rename_rejects_an_empty_name_and_an_unconfigured_workspace(self) -> None:
        with open_hub() as hub:
            workspaces.setup_claude_channel(hub, self.ch, self.workspace, "bridge")
            with self.assertRaises(StoreError) as caught:
                workspaces.rename_channel_workspace(hub, self.workspace, "   ")
            self.assertEqual(str(caught.exception), "invalid argument: Channel workspace display name must not be empty")
            with self.assertRaises(StoreError) as caught:
                workspaces.rename_channel_workspace(hub, "/never/configured", "x")
            self.assertEqual(str(caught.exception), "not found: no Channel configuration for /never/configured")

    def test_list_channel_workspaces_is_empty_before_any_setup(self) -> None:
        with open_hub() as hub:
            self.assertEqual(workspaces.list_channel_workspaces(hub), [])

    def test_workspace_server_name_is_dir_name_and_sha256_prefix(self) -> None:
        """Not a Rust test: the exact name, ``<dir name>-<first 4 sha256 bytes in hex>``."""
        import hashlib

        self.assertEqual(workspaces.workspace_server_name("/abs/repo"),
                         "repo-" + hashlib.sha256(b"/abs/repo").hexdigest()[:8])
        self.assertTrue(workspaces.workspace_server_name("/").startswith("workspace-"))


class UnportedSeamTest(TempHome):
    def test_delete_keeps_the_config_when_the_downgrade_is_unported(self) -> None:
        """Not in Rust: with the shipped seams and a registration, 501 comes before the delete."""
        fake = make_channel(self)
        shipped = Channel(capture=Capture(deps=fake.deps, seams=Seams()), own_pid=lambda: 1)
        workspace = str(temp_dir(self))
        with open_hub() as hub:
            workspaces.setup_claude_channel(hub, fake, workspace, "bridge")
            with self.assertRaises(JobError) as caught:
                workspaces.delete_channel_workspace(hub, shipped, workspace)
            self.assertEqual(caught.exception.status, 501)
            self.assertEqual(len(workspaces.list_channel_workspaces(hub)), 1)


class MergeMcpConfigTest(TempHome):
    """``crates/claude/src/main/cli.rs`` tests."""

    def test_merge_mcp_config_creates_a_fresh_file_when_none_exists(self) -> None:
        addition = {"mcpServers": {CHANNEL_SERVER_KEY: {"command": "x"}}}
        merged = workspaces.merge_workspace_mcp_config(str(temp_dir(self) / ".mcp.json"), addition)
        self.assertEqual(merged["mcpServers"][CHANNEL_SERVER_KEY]["command"], "x")

    def test_merge_mcp_config_preserves_other_servers(self) -> None:
        path = temp_dir(self) / ".mcp.json"
        path.write_text('{"mcpServers":{"other-server":{"command":"y"}}}', encoding="utf-8")
        merged = workspaces.merge_workspace_mcp_config(str(path), {"mcpServers": {CHANNEL_SERVER_KEY: {"command": "x"}}})
        self.assertEqual(merged["mcpServers"]["other-server"]["command"], "y")
        self.assertEqual(merged["mcpServers"][CHANNEL_SERVER_KEY]["command"], "x")


class TerminalTest(TempHome):
    """``bridge/channels/claude/terminal.rs`` tests."""

    def test_workspace_mcp_json_has_channel_server(self) -> None:
        directory = temp_dir(self)
        self.assertFalse(terminal.workspace_mcp_json_has_channel_server(str(directory)))  # ..._when_the_file_is_missing
        (directory / ".mcp.json").write_text('{"mcpServers":{"filesystem":{"command":"npx"}}}', encoding="utf-8")
        self.assertFalse(terminal.workspace_mcp_json_has_channel_server(str(directory)))  # ..._for_unrelated_servers
        (directory / ".mcp.json").write_text('{"mcpServers":{"coding-assistants-channel":{"command":"/b"}}}',
                                             encoding="utf-8")
        self.assertTrue(terminal.workspace_mcp_json_has_channel_server(str(directory)))  # ..._once_setup_has_written_it

    def test_command_is_channel_bridge_for(self) -> None:
        ws = "/home/u/Repos/Coding-Assistants"
        # command_is_channel_bridge_for_matches_the_bridge_and_exact_workspace
        self.assertTrue(terminal.command_is_channel_bridge_for(
            f"{ws}/target/debug/coding-assistants-claude-channel --workspace {ws}", ws))
        # ..._rejects_other_executables
        self.assertFalse(terminal.command_is_channel_bridge_for("/usr/bin/claude --workspace /repo", "/repo"))
        # ..._rejects_a_workspace_that_is_only_a_prefix
        self.assertFalse(terminal.command_is_channel_bridge_for(
            "/x/coding-assistants-claude-channel --workspace /repo-other", "/repo"))
        # ..._rejects_a_different_workspace
        self.assertFalse(terminal.command_is_channel_bridge_for(
            "/x/coding-assistants-claude-channel --workspace /repo-b", "/repo-a"))

    def test_terminal_exec_prefix_uses_the_flag_each_emulator_actually_accepts(self) -> None:
        """Also ``terminal_prefix_matches_each_emulator`` (``channels/grok/leader.rs``), same table."""
        self.assertEqual(terminal.terminal_exec_prefix("gnome-terminal"), ("--",))
        for name in ("konsole", "xterm", "x-terminal-emulator"):
            self.assertEqual(terminal.terminal_exec_prefix(name), ("-e",))

    def test_launch_sets_up_then_opens_the_first_terminal_that_starts(self) -> None:
        """Not a Rust test: setup in-process, then a terminal (the first one fails to start)."""
        bin_dir = temp_dir(self)
        (bin_dir / terminal.CHANNEL_BRIDGE_EXECUTABLE).write_text("", encoding="utf-8")  # never executed
        spawned = []

        def spawn(argv, cwd, env):  # noqa: ANN001, ANN202
            spawned.append((list(argv), cwd))
            if argv[0] == "x-terminal-emulator":
                raise FileNotFoundError(2, "No such file or directory")
            return 99

        ch = make_channel(self, spawn=spawn, path_dirs=[bin_dir], env={terminal.BRIDGE_CHOICE_ENV: "rust"})
        workspace = temp_dir(self) / "repo"
        workspace.mkdir()
        (workspace / ".mcp.json").write_text('{"mcpServers":{"mine":{"command":"keep"}}}', encoding="utf-8")
        with open_hub() as hub:
            pid = terminal.launch_claude_channel_session(hub, ch, str(workspace))
        self.assertEqual(pid, 99)
        self.assertEqual([argv[0] for argv, _ in spawned], ["x-terminal-emulator", "konsole"])
        argv, cwd = spawned[-1]
        self.assertEqual(cwd, str(workspace))
        self.assertEqual(argv[1:5], ["-e", "sh", "-c", terminal.HOLD_OPEN_SCRIPT])
        self.assertEqual(argv[5:], ["claude", "--dangerously-skip-permissions",
                                    "--dangerously-load-development-channels", "server:coding-assistants-channel"])
        mcp = json.loads((workspace / ".mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(mcp["mcpServers"]["mine"]["command"], "keep")
        self.assertEqual(mcp["mcpServers"][CHANNEL_SERVER_KEY],
                         {"command": str(bin_dir / terminal.CHANNEL_BRIDGE_EXECUTABLE),
                          "args": ["--workspace", os.path.realpath(workspace)]})

    def test_launch_without_a_bridge_binary_or_a_terminal_fails_with_rust_texts(self) -> None:
        workspace = temp_dir(self)
        ch = make_channel(self, spawn=lambda *a: (_ for _ in ()).throw(PermissionError(13, "Permission denied")),
                          env={terminal.BRIDGE_CHOICE_ENV: "rust"})
        with open_hub() as hub, self.assertRaises(JobError) as caught:
            terminal.launch_claude_channel_session(hub, ch, str(workspace))
        self.assertIn("coding-assistants-claude-channel not found on PATH", str(caught.exception))
        (workspace / ".mcp.json").write_text('{"mcpServers":{"coding-assistants-channel":{}}}', encoding="utf-8")
        with open_hub() as hub, self.assertRaises(JobError) as caught:
            terminal.launch_claude_channel_session(hub, ch, str(workspace))
        self.assertEqual(str(caught.exception),
                         "could not find a terminal emulator to launch (tried x-terminal-emulator, konsole, "
                         "gnome-terminal, xterm): x-terminal-emulator: Permission denied (os error 13); "
                         "konsole: Permission denied (os error 13); gnome-terminal: Permission denied (os error 13); "
                         "xterm: Permission denied (os error 13)")

    def test_liveness_needs_a_bridge_process_and_an_interactive_session(self) -> None:
        """Not a Rust test: ``is_channel_session_live`` with a scripted ``ps`` and ``claude``."""
        workspace = str(temp_dir(self))
        roster = json.dumps([{"pid": 7, "cwd": workspace, "kind": "interactive", "sessionId": "s"}])
        calls = []

        def run(argv, **kwargs):  # noqa: ANN001, ANN003, ANN202
            calls.append(argv)
            return Ran([roster], 0)

        bridge = f"/x/coding-assistants-claude-channel --workspace {workspace}"
        self.assertFalse(terminal.is_channel_session_live(make_channel(self, processes=[], run=run), workspace))
        self.assertEqual(calls, [])  # no bridge process: `claude agents` is never run
        self.assertTrue(terminal.is_channel_session_live(make_channel(self, processes=[(5, bridge)], run=run), workspace))
        self.assertEqual(calls, [["claude", "agents", "--json"]])
        failing = make_channel(self, processes=[(5, bridge)], run=lambda argv, **kw: Ran([], 2))
        with self.assertRaises(JobError) as caught:
            terminal.is_channel_session_live(failing, workspace)
        self.assertEqual(str(caught.exception), "`claude agents --json` exited with exit status: 2")


class ClaudeSessionsTest(TempHome):
    """``bridge/claude.rs`` tests."""

    def _session(self, pid, cwd, kind="interactive"):  # noqa: ANN001, ANN202
        return sessions.ClaudeAgentSession(pid, cwd, kind, "s", None)

    def test_find_active_claude_session_matches_by_exact_cwd(self) -> None:
        rows = [self._session(12345, "/tmp/ca-claude-bridge")]
        self.assertEqual(sessions.find_active_claude_session(rows, "/tmp/ca-claude-bridge").pid, 12345)
        self.assertIsNone(sessions.find_active_claude_session(rows, "/tmp/other"))

    def test_find_active_claude_session_matches_a_canonically_equivalent_cwd(self) -> None:
        directory = temp_dir(self)
        rows = [self._session(777, str(directory))]
        self.assertEqual(sessions.find_active_claude_session(rows, str(directory / ".")).pid, 777)
        self.assertIsNone(sessions.find_active_claude_session(rows, str(directory / "nope")))

    def test_a_background_session_with_no_pid_is_never_matched_as_live(self) -> None:
        rows = [self._session(None, "/tmp/ca-claude-bridge", "background")]
        self.assertIsNone(sessions.find_active_claude_session(rows, "/tmp/ca-claude-bridge"))

    def test_a_mixed_roster_with_a_pidless_background_entry_still_parses(self) -> None:
        raw = '''[
            {"id":"65bc2579","cwd":"/tmp/other","kind":"background","sessionId":"bg-1","state":"blocked"},
            {"pid":516405,"cwd":"/tmp/ca-claude-bridge","kind":"interactive","sessionId":"int-1","status":"busy"}
        ]'''
        rows = sessions.parse_claude_agent_sessions(raw)
        self.assertEqual(len(rows), 2)
        self.assertEqual(sessions.find_active_claude_session(rows, "/tmp/ca-claude-bridge").pid, 516405)

    def test_one_malformed_row_fails_the_whole_roster(self) -> None:
        """Not a Rust test: serde's typed parse refuses the array."""
        for raw in ('[{"cwd":"/a","kind":"interactive"}]', '[{"pid":-1,"cwd":"/a","kind":"i","sessionId":"s"}]', "{}"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                sessions.parse_claude_agent_sessions(raw)


class ChannelRouteTest(ServerCase):
    """The Tauri test ``claude_channel_workspace_commands_list_rename_and_delete`` over HTTP."""

    def setUp(self) -> None:
        super().setUp()
        self.ch = make_channel(self)
        patcher = mock.patch.object(channel_routes, "channel_context", lambda: self.ch)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_rows_and_roles(self) -> None:
        rows = [r for r in all_routes() if getattr(r.call, "__module__", "").endswith(".routes.channel")]
        self.assertEqual(len(rows), 8)  # one row per Tauri command of the family
        any_rows = {(r.method, r.path) for r in rows if r.role == ANY}
        self.assertEqual(any_rows, {("GET", "/ca/harness/claude-channel/workspaces")})
        self.assertTrue(all(r.role in (ANY, OVERSEER) for r in rows))

    def test_partner_is_refused_every_overseer_row(self) -> None:
        self.start()
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        rows = [r for r in all_routes() if getattr(r.call, "__module__", "").endswith(".routes.channel")]
        for row in rows:
            with self.subTest(path=row.path, method=row.method):
                status = self.call(row.method, row.path, {} if row.method in ("POST", "PATCH") else None,
                                   token=partner)[0]
                self.assertEqual(status, 200 if row.role == ANY else 403)

    def test_claude_channel_workspace_commands_list_rename_and_delete(self) -> None:
        self.start()
        workspace = str(temp_dir(self) / "repo")
        os.makedirs(workspace)
        with open_hub() as hub:
            workspaces.setup_claude_channel(hub, self.ch, workspace, "bridge")
        path = "/ca/harness/claude-channel/workspaces"
        status, _, listed = self.call("GET", path)
        self.assertEqual((status, listed), (200, [{"workspace": workspace, "display_name": "repo"}]))
        self.assertEqual(self.call("PATCH", path, {"workspace": workspace, "name": "My Repo"})[0], 200)
        self.assertEqual(self.call("GET", path)[2][0]["display_name"], "My Repo")
        status, _, out = self.call("PATCH", path, {"workspace": "/nope", "name": "x"})
        self.assertEqual((status, out), (404, {"error": "not found: no Channel configuration for /nope"}))
        from urllib.parse import quote

        self.assertEqual(self.call("DELETE", f"{path}?workspace={quote(workspace)}")[0], 200)
        self.assertEqual(self.call("GET", path)[2], [])
        self.assertEqual(self.call("DELETE", path)[0], 400)  # the workspace query is required
