"""``ca telegram`` and ``ca discord`` (lane P13) against fake ``src.agents.remote`` modules.

The real module belongs to lane P15. These tests put fakes with the Rust names
(``crates/hub/src/remote``) in ``sys.modules``; no bot API is reached. The last test runs the
recorded no-token cases against the real module and skips until it exists.
"""

from __future__ import annotations

import importlib.util
import io
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from src.agents import workers

from src.agents.cli.command import discord as discord_cmd, telegram as telegram_cmd
from src.agents.cli.main import main


class FakeBindings:
    """``BindingStore`` / ``DiscordBindingStore`` with in-memory state."""

    opened: list[Path] = []

    def __init__(self, users: list[dict]) -> None:
        self.users = users
        self.offset = 0
        self.cursors: dict[int, int] = {}
        self.reloads = 0

    @classmethod
    def factory(cls, users: list[dict]):
        store = cls(users)

        def open_(data_dir: Path) -> FakeBindings:
            cls.opened.append(Path(data_dir))
            return store
        return store, types.SimpleNamespace(open=open_)

    def issue_pairing(self, channel: int | None = None) -> str:
        self.paired_channel = channel
        return "A1B2C3"

    def bound_users(self) -> list[dict]:
        return self.users

    def unbind(self, user_id: int | None) -> int:
        before = len(self.users)
        self.users[:] = [u for u in self.users if user_id is not None and u["user_id"] != user_id]
        return before - len(self.users)

    def update_offset(self) -> int:
        return self.offset

    def advance_update_offset(self, offset: int) -> None:
        self.offset = offset

    def reload(self) -> None:
        self.reloads += 1

    def poll_channels(self) -> list[int]:
        return sorted({u["channel_id"] for u in self.users})

    def cursor(self, channel: int) -> int | None:
        return self.cursors.get(channel)

    def advance_cursor(self, channel: int, seen: int) -> None:
        self.cursors[channel] = seen


class RateLimited(Exception):
    """``ApiError::RateLimited(Duration)``."""


class Secret:
    def __init__(self, value: str) -> None:
        self.value = value

    def expose(self) -> str:
        return self.value


class RemoteSandbox(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="ca-cli-remote-")
        self.addCleanup(tmp.cleanup)
        self.addCleanup(workers.stop_all)
        self.hub_home = Path(tmp.name) / "hub"
        self.env = {"PATH": "/usr/bin:/bin", "HOME": tmp.name, "CA_HOME": str(self.hub_home),
                    "CA_SECRET_BACKEND": "file"}
        patcher = mock.patch.dict(os.environ, self.env)
        patcher.start()
        self.addCleanup(patcher.stop)
        FakeBindings.opened = []

    def ca(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = main(list(argv), stdin=io.StringIO(), stdout=out, stderr=err, env=self.env, cwd=Path(self.hub_home))
        return code, out.getvalue(), err.getvalue()

    def install(self, name: str, module: types.ModuleType) -> None:
        patcher = mock.patch.dict(sys.modules, {name: module})
        patcher.start()
        self.addCleanup(patcher.stop)


class TelegramTests(RemoteSandbox):
    """command/telegram.rs."""

    def fake(self, users: list[dict], token: str | None = None):
        store, binding_store = FakeBindings.factory(users)
        remote = types.ModuleType("src.agents.remote")
        remote.BindingStore = binding_store
        remote.resolve_bot_token = lambda: None if token is None else Secret(token)
        remote.calls = []
        self.install("src.agents.remote", remote)
        return store, remote

    def test_pair_status_unbind(self) -> None:
        store, _ = self.fake([{"user_id": 42, "chat_id": 7, "username": "ana"},
                              {"user_id": 43, "chat_id": 8, "username": None}])
        self.assertEqual(self.ca("telegram", "pair"),
                         (0, "pairing code A1B2C3 (10 minutes). DM the bot: /start A1B2C3\n", ""))
        self.assertEqual(self.ca("telegram", "status"),
                         (0, "token: missing\nbound: 42 chat 7 ana\nbound: 43 chat 8 -\n", ""))
        self.assertEqual(self.ca("telegram", "unbind", "--user-id", "42"), (0, "unbound 1\n", ""))
        self.assertEqual(self.ca("telegram", "unbind"), (0, "unbound 1\n", ""))
        self.assertEqual(self.ca("telegram", "status"), (0, "token: missing\nbound: none\n", ""))
        self.assertEqual(FakeBindings.opened[0], self.hub_home)

    def test_run_needs_a_token(self) -> None:
        self.fake([])
        self.assertEqual(self.ca("telegram", "run"), (1, "", "Error: TELEGRAM_BOT_TOKEN is not set\n"))

    def test_run_loop_polls_and_advances_the_offset(self) -> None:
        store, remote = self.fake([], token="secret-token")
        replies = iter([(5, [("user", "hi")]), (0, [])])

        def get_updates(token, offset):
            remote.calls.append(("get", token, offset))
            return next(replies)
        remote.get_updates = get_updates
        remote.process_updates = lambda hub, bindings, token, inbound: remote.calls.append(("process", inbound))
        out, err = io.StringIO(), io.StringIO()
        telegram_cmd.run_loop(remote, object(), store, types.SimpleNamespace(stdout=out, stderr=err), rounds=2)
        self.assertEqual(remote.calls, [("get", "secret-token", 0), ("process", [("user", "hi")]),
                                        ("get", "secret-token", 5), ("process", [])])
        self.assertEqual(store.offset, 5)
        self.assertEqual(err.getvalue(), "no bound users yet; run `ca telegram pair` and /start the code\n")

    def test_bot_errors_stop_the_loop(self) -> None:
        store, remote = self.fake([{"user_id": 1, "chat_id": 2, "username": None}], token="t")

        def get_updates(token, offset):
            raise RuntimeError("telegram getUpdates failed: 502")
        remote.get_updates = get_updates
        self.assertEqual(self.ca("telegram", "run"), (1, "", "Error: telegram getUpdates failed: 502\n"))


class DiscordTests(RemoteSandbox):
    """command/discord.rs."""

    def fake(self, users: list[dict], token: str | None = None):
        store, binding_store = FakeBindings.factory(users)
        package = types.ModuleType("src.agents.remote")
        discord = types.ModuleType("src.agents.remote.discord")
        discord.BindingStore = binding_store
        discord.resolve_bot_token = lambda: None if token is None else Secret(token)
        discord.calls = []
        package.discord = discord
        self.install("src.agents.remote", package)
        self.install("src.agents.remote.discord", discord)
        return store, discord

    def test_pair_status_unbind(self) -> None:
        store, _ = self.fake([{"user_id": 42, "channel_id": 9, "username": "ana"}])
        self.assertEqual(self.ca("discord", "pair", "--channel", "123456789012345678"),
                         (0, "pairing code A1B2C3 (10 minutes). In channel 123456789012345678, post: /start A1B2C3\n",
                          ""))
        self.assertEqual(store.paired_channel, 123456789012345678)
        self.assertEqual(self.ca("discord", "status"), (0, "token: missing\nbound: 42 channel 9 ana\n", ""))
        self.assertEqual(self.ca("discord", "unbind"), (0, "unbound 1\n", ""))
        self.assertEqual(self.ca("discord", "status"), (0, "token: missing\nbound: none\n", ""))

    def test_run_needs_a_token(self) -> None:
        self.fake([])
        self.assertEqual(self.ca("discord", "run"), (1, "", "Error: DISCORD_BOT_TOKEN is not set\n"))

    def test_run_loop_waits_out_rate_limits_and_keeps_the_poll_floor(self) -> None:
        store, discord = self.fake([{"user_id": 1, "channel_id": 9, "username": None},
                                    {"user_id": 2, "channel_id": 4, "username": None}], token="t")
        limited = []

        def fetch_messages(token, channel, cursor):
            discord.calls.append(("fetch", channel, cursor))
            if channel == 4 and not limited:
                limited.append(1)
                raise RateLimited(2.5)
            return [("msg", channel)], 100 + channel
        discord.fetch_messages = fetch_messages
        discord.process_channel_messages = lambda hub, b, t, inbound: discord.calls.append(("process", inbound))
        discord.push_new_wakes = lambda hub, b, t: discord.calls.append(("wakes",))
        sleeps: list[float] = []
        out, err = io.StringIO(), io.StringIO()
        discord_cmd.run_loop(discord, object(), store, max(1, discord_cmd.MIN_POLL_SECS),
                             types.SimpleNamespace(stdout=out, stderr=err), rounds=2, sleep=sleeps.append)
        self.assertEqual(sleeps, [2.5, 5, 5])
        self.assertEqual(store.cursors, {4: 104, 9: 109})
        self.assertEqual(store.reloads, 2)
        self.assertIn(("fetch", 9, 109), discord.calls)
        self.assertEqual(err.getvalue(), "")


@unittest.skipUnless(importlib.util.find_spec("src.agents.remote") is not None,
                     "src.agents.remote (lane P15) is not in this tree yet")
class RealRemoteTests(RemoteSandbox):
    """The recorded no-token cases (fixtures/golden/cli/telegram.json, discord.json) on the real module."""

    def test_status_and_run_without_a_token(self) -> None:
        env = {"TELEGRAM_BOT_TOKEN": "", "DISCORD_BOT_TOKEN": ""}
        with mock.patch.dict(os.environ, env):
            os.environ.pop("TELEGRAM_BOT_TOKEN")
            os.environ.pop("DISCORD_BOT_TOKEN")
            self.assertEqual(self.ca("telegram", "status"), (0, "token: missing\nbound: none\n", ""))
            self.assertEqual(self.ca("telegram", "run"), (1, "", "Error: TELEGRAM_BOT_TOKEN is not set\n"))
            self.assertEqual(self.ca("discord", "status"), (0, "token: missing\nbound: none\n", ""))
            self.assertEqual(self.ca("discord", "run"), (1, "", "Error: DISCORD_BOT_TOKEN is not set\n"))


if __name__ == "__main__":
    unittest.main()
