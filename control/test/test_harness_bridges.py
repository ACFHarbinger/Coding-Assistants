"""The bridge functions this lane ports (``harness/discovery.py``) and the adapters that reach P8
part 2's Claude Channel and Grok leader ports and P16's process list.

``DiscoveryTest`` ports ``bridge/gemini_tests.rs`` (``latest_gemini_session_finds_an_interactive_tui_conversation_dir``)
and checks ``bridge/grok.rs`` ``default_leader_socket``. ``AdapterContractTest`` drives the
adapters against fake owner modules shaped like part 2's (``Channel``-first signatures,
dataclasses). ``RealOwnerTest`` runs the same paths against the real owners, and is skipped until
they are merged into this tree.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import types
import unittest
from dataclasses import dataclass, field
from unittest import mock

from src.agents.harness import bridges, discovery, managed, presence, relaunch, stop
from src.agents.store import harness_sessions as hs
from src.agents.store import open_hub
from src.shared.errors import JobError
from test_harness_processes import HarnessHome


def _present(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


HAVE_CHANNEL = _present("src.agents.claude_channel")
HAVE_PROCESS_LINES = _present("src.agents.workspace.processes")


class DiscoveryTest(HarnessHome):
    def test_default_leader_socket(self) -> None:  # bridge/grok.rs default_leader_socket, grok_home
        self.assertEqual(discovery.default_leader_socket(), str(self.user_home / ".grok" / "leader.sock"))
        with mock.patch.dict(os.environ, {"GROK_HOME": "  "}):
            self.assertEqual(discovery.default_leader_socket(), str(self.user_home / ".grok" / "leader.sock"))
        with mock.patch.dict(os.environ, {"GROK_HOME": "/g"}):
            self.assertEqual(discovery.default_leader_socket(), "/g/leader.sock")
        with mock.patch.dict(os.environ, {"GROK_HOME": "/g", "GROK_LEADER_SOCKET": " /run/l.sock "}):
            self.assertEqual(discovery.default_leader_socket(), " /run/l.sock ")  # Rust keeps it untrimmed
        with mock.patch.dict(os.environ, {"GROK_LEADER_SOCKET": "\t"}):
            self.assertEqual(discovery.default_leader_socket(), str(self.user_home / ".grok" / "leader.sock"))
        self.assertIs(bridges.default_leader_socket, discovery.default_leader_socket)

    def test_latest_gemini_session_finds_an_interactive_tui_conversation_dir(self) -> None:  # gemini_tests.rs
        conversation = self.user_home / ".gemini" / "antigravity-cli" / "brain" / "conv-tui-1" / "conversation"
        conversation.mkdir(parents=True)
        (conversation / "data.json").write_text("{}")
        self.assertEqual(discovery.latest_gemini_session_id("/unused"), "conv-tui-1")
        self.assertIs(bridges.latest_gemini_session_id, discovery.latest_gemini_session_id)

    def test_latest_gemini_session_picks_the_newest_marker(self) -> None:  # gemini.rs max_by_key(modified)
        self.assertIsNone(discovery.latest_gemini_session_id("/unused"))  # no brain dir
        brain = self.user_home / ".gemini" / "antigravity-cli" / "brain"
        brain.mkdir(parents=True)
        self.assertIsNone(discovery.latest_gemini_session_id("/unused"))
        (brain / "stray-file").write_text("x")
        (brain / "no-marker").mkdir()
        self.assertIsNone(discovery.latest_gemini_session_id("/unused"))
        managed_log = brain / "conv-managed" / ".system_generated" / "logs" / "transcript.jsonl"
        managed_log.parent.mkdir(parents=True)
        managed_log.write_text("{}\n")
        tui = brain / "conv-tui" / "conversation"
        tui.mkdir(parents=True)
        os.utime(managed_log, ns=(2_000_000_000_000_000_000, 2_000_000_000_000_000_000))
        os.utime(tui, ns=(1_000_000_000_000_000_000, 1_000_000_000_000_000_000))
        self.assertEqual(discovery.latest_gemini_session_id("/unused"), "conv-managed")
        os.utime(tui, ns=(3_000_000_000_000_000_000, 3_000_000_000_000_000_000))
        self.assertEqual(discovery.latest_gemini_session_id("/unused"), "conv-tui")


# --------------------------------------------------------------------------- fake owner modules

FAKE = "test_fake_bridge_owner"


@dataclass(frozen=True)
class FakeGrokSession:  # part 2's ActiveGrokSession
    session_id: str
    pid: int
    cwd: str
    opened_at: str | None = None


@dataclass(frozen=True)
class FakeClaudeSession:  # part 2's ClaudeAgentSession
    pid: int | None
    cwd: str
    kind: str
    session_id: str
    status: str | None


@dataclass(frozen=True)
class FakeSeams:
    list_process_lines: object = None


@dataclass(frozen=True)
class FakeCapture:
    seams: FakeSeams = field(default_factory=FakeSeams)
    deps: object = "deps"


@dataclass(frozen=True)
class FakeChannel:
    capture: FakeCapture = field(default_factory=FakeCapture)
    spawn: object = None

    @property
    def deps(self) -> object:
        return self.capture.deps

    @property
    def seams(self) -> FakeSeams:
        return self.capture.seams


class FakeOwners:
    """Modules shaped like part 2's ``claude_channel`` and P16's process list."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.grok_live: FakeGrokSession | None = None
        self.leader_live = False
        self.claude_sessions: list[FakeClaudeSession] = []
        self.process_lines: list[tuple[int, str]] = []
        self.modules = {name: types.ModuleType(f"{FAKE}.{name}") for name in
                        ("context", "grok", "sessions", "terminal", "capture_context", "capture_seams", "processes")}
        m = self.modules
        m["context"].Channel = FakeChannel
        m["capture_context"].Capture = FakeCapture
        m["capture_seams"].Seams = FakeSeams
        m["processes"].proc_process_lines = lambda: list(self.process_lines)
        m["grok"].active_grok_session_for = self.active_grok_session_for
        m["grok"].latest_grok_session_id = self.latest_grok_session_id
        m["grok"].grok_leader_status = self.grok_leader_status
        m["sessions"].list_active_claude_sessions = self.list_active_claude_sessions
        m["sessions"].find_active_claude_session = self.find_active_claude_session
        m["terminal"].channel_bridge_pids = self.channel_bridge_pids
        m["terminal"].is_channel_session_live = self.is_channel_session_live
        m["terminal"].launch_claude_channel_session = self.launch_claude_channel_session

    def _channel(self, ch: object) -> FakeChannel:
        assert isinstance(ch, FakeChannel), ch
        return ch

    def active_grok_session_for(self, ch: object, workspace: str) -> FakeGrokSession | None:
        self.calls.append(("active_grok_session_for", self._channel(ch), workspace))
        return self.grok_live

    def latest_grok_session_id(self, ch: object, workspace: str) -> str | None:
        self.calls.append(("latest_grok_session_id", self._channel(ch), workspace))
        return "g-latest"

    def grok_leader_status(self, ch: object, workspace: str | None) -> dict:
        self.calls.append(("grok_leader_status", self._channel(ch), workspace))
        live = self.grok_live
        return {"leader_socket": "/s", "leader_live": self.leader_live, "started_leader": False,
                "started_terminal": False, "session_id": None,
                "live_standalone": None if live is None else live.__dict__.copy(), "detail": "d"}

    def list_active_claude_sessions(self, deps: object) -> list[FakeClaudeSession]:
        self.calls.append(("list_active_claude_sessions", deps))
        return self.claude_sessions

    def find_active_claude_session(self, sessions: list, workspace: str) -> FakeClaudeSession | None:
        return next((s for s in sessions if s.cwd == workspace and s.pid is not None), None)

    def channel_bridge_pids(self, ch: object, workspace: str) -> list[int]:
        lines = self._channel(ch).seams.list_process_lines()  # part 2 reads the process list via its seam
        return [pid for pid, command in lines if command.endswith(f"--workspace {workspace}")]

    def is_channel_session_live(self, ch: object, workspace: str) -> bool:
        return bool(self.channel_bridge_pids(ch, workspace))

    def launch_claude_channel_session(self, hub: object, ch: object, workspace: str) -> int:
        self.calls.append(("launch_claude_channel_session", hub, self._channel(ch), workspace))
        return 777


class AdapterContractTest(HarnessHome):
    def setUp(self) -> None:
        super().setUp()
        self.owners = FakeOwners()
        modules = {f"{FAKE}.{k}": v for k, v in self.owners.modules.items()}
        modules[FAKE] = types.ModuleType(FAKE)
        patcher = mock.patch.dict(sys.modules, modules)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.point_at_fakes()

    def point_at_fakes(self, **missing: str) -> None:
        names = {"CHANNEL_CONTEXT": "context", "CHANNEL_GROK": "grok", "CHANNEL_SESSIONS": "sessions",
                 "CHANNEL_TERMINAL": "terminal", "CAPTURE_CONTEXT": "capture_context",
                 "CAPTURE_SEAMS": "capture_seams"}
        values: dict[str, object] = {k: missing.get(k, f"{FAKE}.{v}") for k, v in names.items()}
        values["PROCESS_LINES"] = (missing.get("PROCESS_LINES", f"{FAKE}.processes"), "proc_process_lines")
        patcher = mock.patch.multiple(bridges, **values)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_grok_adapters_take_the_workspace_and_return_dicts(self) -> None:
        self.owners.grok_live = FakeGrokSession("g-1", 42, "/abs/repo", None)
        self.assertEqual(bridges.active_grok_session_for("/abs/repo"),
                         {"session_id": "g-1", "pid": 42, "cwd": "/abs/repo", "opened_at": None})
        self.assertEqual(bridges.latest_grok_session_id("/abs/repo"), "g-latest")
        status = bridges.grok_leader_status("/abs/repo")
        self.assertEqual(status["live_standalone"]["pid"], 42)
        channel = self.owners.calls[0][1]
        # A fresh Channel per call, with P16's process list and a tracked spawn wired in.
        self.assertIsNot(channel, self.owners.calls[1][1])
        self.assertIs(channel.seams.list_process_lines, bridges.list_process_lines)
        self.assertIs(channel.spawn, bridges._tracked_spawn)
        bridges.require("active_grok_session_for", "latest_grok_session_id", "grok_leader_status")

    def test_grok_stop_kills_the_live_standalone_from_a_dataclass_port(self) -> None:  # stop.rs
        row_pid, live = self.sleeper(), self.sleeper()
        self.owners.grok_live = FakeGrokSession("g-1", live.pid, "/abs/repo", "2026-12-11T00:00:00Z")
        with open_hub() as hub:
            hs.register_managed_harness_session(hub, "grok", "/abs/repo", "g-1", row_pid.pid)
            outcome = stop.stop_managed_harness(hub, "grok", "/abs/repo")
            self.assertEqual(outcome["killed_pids"], [row_pid.pid, live.pid])
            self.assertEqual(hs.get_harness_session(hub, "grok", "/abs/repo")["state"], "stopped")
        self.assertIsNotNone(live.wait(5))

    def test_grok_stop_refuses_before_any_kill_when_the_owner_is_missing(self) -> None:
        self.point_at_fakes(CHANNEL_GROK=f"{FAKE}_gone.grok")
        sleeper = self.sleeper()
        with open_hub() as hub:
            hs.register_managed_harness_session(hub, "grok", "/abs/repo", "g", sleeper.pid)
            with self.assertRaises(JobError) as caught:
                stop.stop_managed_harness(hub, "grok", "/abs/repo")
        self.assertEqual((str(caught.exception), caught.exception.status),
                         ("not ported yet: active_grok_session_for", 501))
        self.assertIsNone(sleeper.poll())

    def test_presence_through_the_adapters(self) -> None:  # presence.rs
        ws = "/abs/repo"
        self.owners.process_lines = [(9, f"coding-assistants-claude-channel --workspace {ws}")]
        self.owners.grok_live = FakeGrokSession("g-1", 42, ws)
        self.owners.leader_live = True
        with open_hub() as hub:
            out = presence.workspace_agent_presence(hub, ws)
        self.assertEqual({k for k, v in out.items() if v}, {"claude", "grok"})

    def test_claude_adapters(self) -> None:
        ws = "/abs/repo"
        self.owners.claude_sessions = [FakeClaudeSession(55, ws, "interactive", "c-1", None)]
        self.assertEqual(bridges.active_claude_session(ws), {"session_id": "c-1", "pid": 55})
        self.assertEqual(self.owners.calls[-1], ("list_active_claude_sessions", "deps"))
        self.assertIsNone(bridges.active_claude_session("/abs/other"))
        self.owners.process_lines = [(9, f"x --workspace {ws}"), (10, "x --workspace /abs/other")]
        self.assertEqual(bridges.channel_bridge_pids(ws), [9])
        self.assertTrue(bridges.is_channel_session_live(ws))
        with open_hub() as hub:
            self.assertEqual(bridges.launch_claude_channel_session(hub, ws), 777)
            self.assertIs(self.owners.calls[-1][1], hub)

    def test_claude_stop_needs_the_process_list_owner_before_any_kill(self) -> None:  # stop.rs
        self.point_at_fakes(PROCESS_LINES=f"{FAKE}_gone.processes")
        session = self.sleeper()
        self.owners.claude_sessions = [FakeClaudeSession(session.pid, "/abs/repo", "interactive", "c-1", None)]
        with open_hub() as hub, self.assertRaises(JobError) as caught:
            stop.stop_managed_harness(hub, "claude", "/abs/repo")
        self.assertEqual((str(caught.exception), caught.exception.status),
                         ("not ported yet: list_process_lines", 501))
        self.assertIsNone(session.poll())

    def test_fold_never_folds_a_501_from_the_owners_own_seam(self) -> None:
        def unported_seam(*args: object) -> object:
            raise JobError("not ported yet: list_process_lines", 501)  # part 2's own not_ported

        self.owners.modules["terminal"].is_channel_session_live = unported_seam
        with self.assertRaises(JobError) as caught:
            bridges.fold("is_channel_session_live", False, "/abs/repo")
        self.assertEqual(caught.exception.status, 501)
        with open_hub() as hub, self.assertRaises(JobError):
            presence.workspace_agent_presence(hub, "/abs/repo")

    def test_a_broken_import_inside_an_owner_is_not_a_501(self) -> None:
        def broken(name: str, *args: object, **kwargs: object) -> object:
            raise ModuleNotFoundError("No module named 'src.agents.harness.capture'",
                                      name="src.agents.harness.capture")

        with mock.patch.object(bridges.importlib, "import_module", broken), \
                self.assertRaises(ModuleNotFoundError):
            bridges.grok_leader_status("/abs/repo")

    def test_claude_channel_start_hands_the_hub_to_the_launch(self) -> None:  # relaunch_claude.rs
        with open_hub() as hub:
            started, registration = managed.start_managed_claude_channel(hub, "/abs/repo")
            launch = [c for c in self.owners.calls if c[0] == "launch_claude_channel_session"]
            self.assertEqual(len(launch), 1)
            self.assertIs(launch[0][1], hub)
        self.assertEqual((started["status"], registration["managed_pid"]), ("queued", 777))

    def test_tracked_spawn_is_stopped_with_the_server(self) -> None:
        # A daemon (the Grok leader's argv) is a background process: stopped with the server.
        self.fake("grok")
        pid = bridges._tracked_spawn([str(self.bin / "grok"), "--leader-daemon"], None,
                                     {**os.environ, "FAKE_SLEEP": "30"})
        from src.agents.harness import processes

        self.assertIn(pid, [c.pid for c in processes.children()])
        processes.stop_all(1.0)
        self.assertNotIn(pid, [c.pid for c in processes.children()])

    def test_tracked_terminal_window_is_left_open_at_shutdown(self) -> None:
        # Cross, 2026-12-11: the Claude Channel terminal is a user-facing window.
        self.fake("x-terminal-emulator")
        pid = bridges._tracked_spawn([str(self.bin / "x-terminal-emulator"), "-e", "claude"], str(self.ws),
                                     {**os.environ, "FAKE_SLEEP": "30"})
        from src.agents.harness import processes

        child = next(c for c in processes.children() if c.pid == pid)
        self.assertEqual((child.label, child.keep), ("terminal", True))
        processes.stop_all(1.0)
        self.assertTrue(processes.is_pid_running(pid))
        self.assertIsNone(child.wait_exit(0.1))
        processes.stop_all(1.0, kept=True)
        self.assertIsNotNone(child.wait_exit(5))

    def test_terminal_names_match_the_channel_terminal_list(self) -> None:
        if not HAVE_CHANNEL:
            self.skipTest("P8 part 2 (src.agents.claude_channel) is not merged into this tree")
        from src.agents.claude_channel import terminal

        self.assertEqual(relaunch.TERMINAL_CANDIDATES, terminal.TERMINAL_CANDIDATES)
        for name in terminal.TERMINAL_CANDIDATES:
            self.assertTrue(bridges.is_terminal_window([f"/usr/bin/{name}", "-e", "claude"]), name)
        for argv in (["grok", "--leader-daemon"], [], ["/usr/bin/sh", "-c", "x-terminal-emulator"]):
            self.assertFalse(bridges.is_terminal_window(argv), argv)


@unittest.skipUnless(HAVE_CHANNEL, "P8 part 2 (src.agents.claude_channel) is not merged into this tree")
class RealOwnerTest(HarnessHome):
    """The adapters against part 2's real modules, with a temp HOME and GROK_HOME."""

    def setUp(self) -> None:
        super().setUp()
        self.use_real_owners()
        self.grok_home = self.tmp / "grok"
        self.grok_home.mkdir()
        patcher = mock.patch.dict(os.environ, {"GROK_HOME": str(self.grok_home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def active_sessions(self, *rows: dict) -> None:
        (self.grok_home / "active_sessions.json").write_text(json.dumps(list(rows)))

    def test_grok_status_and_discovery(self) -> None:
        ws = str(self.ws)
        status = bridges.grok_leader_status(ws)
        self.assertEqual((status["leader_live"], status["live_standalone"]), (False, None))
        self.assertEqual(status["leader_socket"], bridges.default_leader_socket())
        self.assertIsNone(bridges.active_grok_session_for(ws))
        self.active_sessions({"session_id": "g-1", "pid": 4242, "cwd": ws})
        self.assertEqual(bridges.active_grok_session_for(ws),
                         {"session_id": "g-1", "pid": 4242, "cwd": ws, "opened_at": None})
        self.assertEqual(bridges.latest_grok_session_id(ws), "g-1")

    def test_grok_stop_with_the_real_port(self) -> None:
        row_pid, live = self.sleeper(), self.sleeper()
        ws = str(self.ws)
        self.active_sessions({"session_id": "g-1", "pid": live.pid, "cwd": ws})
        with open_hub() as hub:
            hs.register_managed_harness_session(hub, "grok", ws, "g-1", row_pid.pid)
            self.assertEqual(stop.stop_managed_harness(hub, "grok", ws)["killed_pids"], [row_pid.pid, live.pid])

    @unittest.skipUnless(HAVE_PROCESS_LINES, "P16 (src.agents.workspace.processes) is not merged into this tree")
    def test_presence_with_the_real_ports(self) -> None:
        with open_hub() as hub:
            out = presence.workspace_agent_presence(hub, str(self.ws))
        self.assertEqual(out, dict.fromkeys(presence.FIELDS, False))


if __name__ == "__main__":
    unittest.main()
