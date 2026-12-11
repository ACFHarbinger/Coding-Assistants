"""Grok leader status, live sessions and connect (lane P8 part 2), ported from Rust.

``spawn`` is scripted (a fake daemon creates the socket file), and the clock and sleep are
fakes, so no ``grok``, terminal or wait ever runs for real.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from unittest import mock

from src.agents.claude_channel import grok
from src.agents.claude_channel.context import Channel
from src.agents.harness.capture.context import Capture
from src.agents.harness.capture.dirnames import grok_dir_name
from src.agents.providers.deps import Deps
from src.agents.routes import channel as channel_routes
from src.agents.store import open_hub
from src.agents.store.errors import StoreError
from src.agents.harness.capture.seams import Seams
from src.shared.errors import JobError

from support import ServerCase, TempHome
from test_capture_fakes import fake_seams, get_harness_session, temp_dir


class FakeClock:
    """Counts whole nanoseconds, like Rust's ``Instant``, so 80 sleeps of 0.1 s are exactly 8 s."""

    def __init__(self) -> None:
        self.now_ns = 0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now_ns / 1e9

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now_ns += round(seconds * 1e9)


class GrokCase(TempHome):
    def setUp(self) -> None:
        super().setUp()
        self.home = temp_dir(self)
        self.grok_home = self.home / ".grok"
        self.grok_home.mkdir()
        self.socket = self.grok_home / "leader.sock"
        self.clock = FakeClock()
        self.spawned: list[list[str]] = []
        self.workspace = os.path.realpath(temp_dir(self))

    def channel(self, spawn=None) -> Channel:  # noqa: ANN001
        def default_spawn(argv, cwd, env):  # noqa: ANN001, ANN202
            self.spawned.append(list(argv))
            if argv[:3] == ["grok", "agent", "leader"]:
                self.socket.write_text("", encoding="utf-8")  # the daemon opens its socket
            return 500 + len(self.spawned)

        return Channel(capture=Capture(deps=Deps.offline(self.home), seams=fake_seams()),
                       spawn=spawn or default_spawn, sleep=self.clock.sleep, monotonic=self.clock.monotonic)

    def write_history(self, session_id: str, mtime: int) -> None:
        history = self.grok_home / "sessions" / grok_dir_name(self.workspace) / session_id / "chat_history.jsonl"
        history.parent.mkdir(parents=True, exist_ok=True)
        history.write_text("", encoding="utf-8")
        os.utime(history, (mtime, mtime))

    def write_active(self, rows: list[dict]) -> None:
        (self.grok_home / "active_sessions.json").write_text(json.dumps(rows), encoding="utf-8")


class LeaderArgsTest(GrokCase):
    """``bridge/channels/grok/leader.rs`` tests."""

    def test_daemon_argv_is_documented_leader(self) -> None:
        args = grok.grok_leader_daemon_args("/tmp/leader.sock")
        self.assertEqual(args[:2], ["agent", "leader"])
        self.assertIn("--no-exit-on-disconnect", args)
        self.assertIn("--leader-socket", args)

    def test_tui_argv_uses_leader_and_optional_resume(self) -> None:
        ch = self.channel()
        fresh = grok.grok_leader_tui_args(ch, "/abs/repo", None)
        self.assertEqual(fresh[0], "--leader")
        for flag in ("--cwd", "--no-alt-screen", "--minimal"):
            self.assertIn(flag, fresh)
        self.assertNotIn("--resume", fresh)
        resume = grok.grok_leader_tui_args(ch, "/abs/repo", "sess-1")
        self.assertEqual(resume[-2:], ["--resume", "sess-1"])

    def test_connect_rejects_a_relative_workspace(self) -> None:
        with open_hub() as hub, self.assertRaises(StoreError) as caught:
            grok.connect_grok_leader_session(hub, self.channel(), "relative/repo", False)
        self.assertIn("absolute", str(caught.exception))


class DiscoveryTest(GrokCase):
    """Not Rust tests: ``active_sessions.json`` and the newest chat history."""

    def test_active_sessions_parse_typed_rows_or_nothing(self) -> None:
        self.write_active([{"session_id": "a", "pid": 12, "cwd": self.workspace}])
        self.assertEqual(grok.list_active_grok_sessions(self.channel()),
                         [grok.ActiveGrokSession("a", 12, self.workspace, None)])
        self.write_active([{"session_id": "a", "pid": 12, "cwd": "/x"}, {"session_id": "b", "pid": "13", "cwd": "/y"}])
        self.assertEqual(grok.list_active_grok_sessions(self.channel()), [])

    def test_latest_session_prefers_the_live_one_then_the_newest_history(self) -> None:
        self.write_history("old", 1_000)
        self.write_history("new", 2_000)
        ch = self.channel()
        self.assertEqual(grok.latest_grok_session_id(ch, self.workspace), "new")
        self.write_active([{"session_id": "live", "pid": 3, "cwd": self.workspace, "opened_at": "t"}])
        self.assertEqual(grok.latest_grok_session_id(ch, self.workspace), "live")

    def test_grok_home_follows_the_environment(self) -> None:
        other = temp_dir(self)
        (other / "active_sessions.json").write_text(json.dumps([{"session_id": "g", "pid": 1, "cwd": "/w"}]),
                                                    encoding="utf-8")
        ch = Channel(capture=Capture(deps=Deps.offline(self.home, env={"GROK_HOME": str(other)}), seams=fake_seams()))
        self.assertEqual([r.session_id for r in grok.list_active_grok_sessions(ch)], ["g"])
        self.assertEqual(grok.grok_leader_status(ch, None)["leader_socket"], str(other / "leader.sock"))


class StatusTest(GrokCase):
    def test_status_without_and_with_a_socket(self) -> None:
        ch = self.channel()
        status = grok.grok_leader_status(ch, self.workspace)
        self.assertEqual(status, {
            "leader_socket": str(self.socket), "leader_live": False, "started_leader": False,
            "started_terminal": False, "session_id": None, "live_standalone": None,
            "detail": f"no leader socket at {self.socket} — start Grok with --leader (or [cli] use_leader = true) "
                      "to enable Hub delivery. Task stays queued."})
        self.socket.write_text("", encoding="utf-8")
        self.write_history("s-1", 1_000)
        status = grok.grok_leader_status(ch, self.workspace)
        self.assertEqual((status["leader_live"], status["session_id"], status["detail"]),
                         (True, "s-1", f"leader socket ready at {self.socket}"))


class ConnectTest(GrokCase):
    def test_no_socket_starts_the_daemon_and_a_tui_then_registers_managed(self) -> None:
        self.write_history("s-old", 1_000)
        ch = self.channel()
        with open_hub() as hub:
            result = grok.connect_grok_leader_session(hub, ch, self.workspace, True)
            row = get_harness_session(hub, "grok", self.workspace)
        self.assertEqual(self.spawned[0], ["grok", "agent", "leader", "--no-exit-on-disconnect", "--relay-on-demand",
                                           "--leader-socket", str(self.socket)])
        self.assertEqual(self.spawned[1][:3], ["x-terminal-emulator", "-e", "grok"])
        self.assertEqual(self.spawned[1][3:], ["--leader", "--no-alt-screen", "--minimal", "--cwd", self.workspace,
                                               "--leader-socket", str(self.socket), "--resume", "s-old"])
        self.assertEqual((result["started_leader"], result["started_terminal"], result["leader_live"],
                          result["session_id"]), (True, True, True, "s-old"))
        self.assertTrue(result["detail"].startswith(f"Leader is up at {self.socket}. Opened a --leader TUI resuming s-old."))
        self.assertEqual((row["mode"], row["disk_session_id"], row["managed_pid"]), ("managed", "s-old", 501))

    def test_daemon_that_never_opens_its_socket_fails_after_eight_seconds(self) -> None:
        ch = self.channel(spawn=lambda argv, cwd, env: 7)
        with open_hub() as hub, self.assertRaises(StoreError) as caught:
            grok.connect_grok_leader_session(hub, ch, self.workspace, False)
        self.assertEqual(str(caught.exception), f"invalid argument: {grok.missing_leader_detail(str(self.socket))}")
        self.assertEqual(len(self.clock.sleeps), 80)

    def test_live_leader_and_live_session_only_registers(self) -> None:
        self.socket.write_text("", encoding="utf-8")
        self.write_active([{"session_id": "live-1", "pid": 31, "cwd": self.workspace}])
        with open_hub() as hub:
            result = grok.connect_grok_leader_session(hub, self.channel(), self.workspace, False)
            row = get_harness_session(hub, "grok", self.workspace)
        self.assertEqual(self.spawned, [])
        self.assertEqual(result["live_standalone"], {"session_id": "live-1", "pid": 31, "cwd": self.workspace,
                                                     "opened_at": None})
        self.assertEqual(result["detail"], f"Leader socket already live at {self.socket}. "
                                           "Hub will inject into session live-1.")
        self.assertEqual((row["mode"], row["managed_pid"]), ("managed", 31))

    def test_socket_but_no_session_opens_a_tui_and_registers_observed_when_one_appears(self) -> None:
        self.socket.write_text("", encoding="utf-8")
        ch = self.channel()
        original = ch.sleep

        def sleep_then_appear(seconds: float) -> None:
            original(seconds)
            self.write_history("fresh", 1_000)

        ch = Channel(capture=ch.capture, spawn=ch.spawn, sleep=sleep_then_appear, monotonic=ch.monotonic)
        with open_hub() as hub:
            result = grok.connect_grok_leader_session(hub, ch, self.workspace, False)
            row = get_harness_session(hub, "grok", self.workspace)
        self.assertEqual((result["started_leader"], result["started_terminal"], result["session_id"]),
                         (False, True, "fresh"))
        self.assertEqual(result["detail"], f"Leader is up at {self.socket}. Opened a new `grok --leader` TUI in this "
                                           "workspace.")
        self.assertEqual((row["mode"], row["leader_socket"]), ("observed", str(self.socket)))

    def test_terminal_failure_is_an_invalid_argument(self) -> None:
        self.socket.write_text("", encoding="utf-8")

        def refuse(argv, cwd, env):  # noqa: ANN001, ANN202
            raise FileNotFoundError(2, "No such file or directory")

        with open_hub() as hub, self.assertRaises(StoreError) as caught:
            grok.connect_grok_leader_session(hub, self.channel(spawn=refuse), self.workspace, False)
        self.assertTrue(str(caught.exception).startswith(
            "invalid argument: could not find a terminal emulator to launch (tried x-terminal-emulator"))


class UnportedSeamTest(GrokCase):
    def test_connect_refuses_before_starting_anything_while_registration_is_unported(self) -> None:
        """Not in Rust: with the shipped seams, 501 comes before any daemon or terminal."""
        ch = self.channel()
        ch = Channel(capture=Capture(deps=ch.deps, seams=Seams()), spawn=ch.spawn, sleep=ch.sleep,
                     monotonic=ch.monotonic)
        with open_hub() as hub, self.assertRaises(JobError) as caught:
            grok.connect_grok_leader_session(hub, ch, self.workspace, True)
        self.assertEqual((str(caught.exception), caught.exception.status),
                         ("not ported yet: register_harness_session", 501))
        self.assertEqual(self.spawned, [])


class GrokRouteTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.home = temp_dir(self)
        self.ch = Channel(capture=Capture(deps=Deps.offline(self.home), seams=fake_seams()),
                          spawn=lambda argv, cwd, env: 1, sleep=lambda s: None)
        patcher = mock.patch.object(channel_routes, "channel_context", lambda: self.ch)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_status_live_sessions_and_connect_over_http(self) -> None:
        self.start()
        grok_home = self.home / ".grok"
        grok_home.mkdir()
        (grok_home / "active_sessions.json").write_text(json.dumps([{"session_id": "a", "pid": 2, "cwd": "/w"}]),
                                                        encoding="utf-8")
        status, _, rows = self.call("GET", "/ca/harness/grok/live-sessions")
        self.assertEqual((status, rows), (200, [{"session_id": "a", "pid": 2, "cwd": "/w", "opened_at": None}]))
        status, _, out = self.call("GET", "/ca/harness/grok/leader")
        self.assertEqual((status, out["leader_live"], out["session_id"]), (200, False, None))
        self.assertEqual(self.call("POST", "/ca/harness/grok/connect", {"workspace": "/w"})[0], 400)  # resume needed
        status, _, out = self.call("POST", "/ca/harness/grok/connect", {"workspace": "rel", "resume": False})
        self.assertEqual((status, out), (400, {"error": "invalid argument: Grok leader connect requires an absolute "
                                                        "workspace"}))
