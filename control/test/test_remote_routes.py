"""``/ca/remote/*`` routes and the control-owned runners (``remote/runner.py``), with scripted
transports and a fake secret backend: no bot API, no real token. The run loops follow
``crates/cli/src/command/{telegram,discord}.rs``; the CLI cases of
``fixtures/golden/cli/{telegram,discord}.json`` that touch the store are replayed through the
routes (the CLI text itself is lane P13's).
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from src.agents import routes
from src.agents.remote import discord, runner
from src.agents.remote.binding import BindingStore
from src.agents.remote.dispatch import ChatUser
from src.agents.remote.discord import DiscordUser
from src.agents.remote._http import RemoteError
from src.agents.routes import remote as remote_routes
from src.agents.store import open_hub, wakes
from src.server import accounts
from src.shared.errors import JobError
from src.shared.request import Request
from support import ServerCase, TempHome
from test_remote_support import FakeSecrets, ScriptedDiscord, ScriptedTelegram, wait_for

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "golden" / "cli"
TOKEN = "123456:SECRET-TEST-TOKEN"


def call(fn, body: dict | None = None) -> dict:  # noqa: ANN001
    return fn(Request(args=(), query={}, json=body))


class RouteTest(FakeSecrets, TempHome):
    def error(self, fn, body: dict | None = None) -> JobError:  # noqa: ANN001
        with self.assertRaises(JobError) as caught:
            call(fn, body)
        return caught.exception

    def test_status_without_token_or_bindings(self) -> None:
        for fn in (remote_routes.telegram_status, remote_routes.discord_status):
            self.assertEqual(call(fn), {"token": "missing", "bound": [], "running": False, "started_at": None,
                                        "stopped_at": None, "error": None})
        self.secrets.set("TELEGRAM_BOT_TOKEN", TOKEN)
        status = call(remote_routes.telegram_status)
        self.assertEqual(status["token"], "set")
        self.assertNotIn(TOKEN, json.dumps(status))

    def test_start_without_token_is_refused_with_rusts_text(self) -> None:
        err = self.error(remote_routes.telegram_start)
        self.assertEqual((str(err), err.status), ("TELEGRAM_BOT_TOKEN is not set", 400))
        err = self.error(remote_routes.discord_start, {"interval_secs": 1})
        self.assertEqual((str(err), err.status), ("DISCORD_BOT_TOKEN is not set", 400))
        self.assertIsNone(runner.runner(runner.TELEGRAM))

    def test_bodies_are_checked(self) -> None:
        self.assertEqual(str(self.error(remote_routes.telegram_unbind, {"user_id": "7"})),
                         "user_id must be a 64-bit integer or null")
        self.assertEqual(str(self.error(remote_routes.discord_pair, {})),
                         "channel must be an unsigned 64-bit integer or a decimal string")
        self.assertEqual(str(self.error(remote_routes.discord_pair, {"channel": -1})),
                         "channel must be an unsigned 64-bit integer or a decimal string")
        self.assertEqual(str(self.error(remote_routes.discord_start, {"interval_secs": 2.5})),
                         "interval_secs must be an unsigned 64-bit integer or null")

    def test_telegram_runner_pairs_replies_pushes_wakes_and_persists_the_offset(self) -> None:
        self.secrets.set("TELEGRAM_BOT_TOKEN", TOKEN)
        transport = ScriptedTelegram()
        remote_routes.TRANSPORTS[runner.TELEGRAM] = transport
        status = call(remote_routes.telegram_start)
        self.assertTrue(status["running"])
        self.assertTrue(call(remote_routes.telegram_start)["running"])  # a second start is a no-op
        code = call(remote_routes.telegram_pair)["code"]  # through the live runner's store
        transport.batches.put((41, [(ChatUser(5, 50, "pk"), f"/start {code}"), (ChatUser(6, 60, None), "/wakes")]))
        self.assertTrue(wait_for(lambda: transport.sent))
        self.assertEqual(transport.sent[0], (TOKEN, 50, "paired. /help for commands."))
        with open_hub() as hub:
            wake = wakes.request_wake(hub, "claude", "r", None, True)
        notice = f"wake {wake['id']} for claude — /approve {wake['id']} or /reject {wake['id']}"
        transport.batches.put((42, [(ChatUser(5, 50, "pk"), f"/approve {wake['id']}")]))
        self.assertTrue(wait_for(lambda: len(transport.sent) >= 2))
        self.assertTrue(wait_for(lambda: 42 in transport.offsets))
        status = call(remote_routes.telegram_status)
        self.assertEqual(status["bound"], [{"user_id": 5, "chat_id": 50, "username": "pk",
                                            "bound_at": status["bound"][0]["bound_at"]}])
        status = call(remote_routes.telegram_stop)
        self.assertFalse(status["running"])
        self.assertEqual(BindingStore.open(self.home).update_offset(), 42)
        # The wake was either pushed then approved, or approved before the push saw it.
        self.assertIn(transport.sent[1][2], (notice, f"{wake['id']} → delivered"))
        with open_hub() as hub:
            self.assertEqual(wakes.list_wakes(hub, None, True), [])

    def test_a_failing_runner_stops_with_the_error_and_can_restart(self) -> None:
        self.secrets.set("TELEGRAM_BOT_TOKEN", TOKEN)
        transport = ScriptedTelegram()
        transport.fail_with = RemoteError("telegram getUpdates: http status: 401")
        remote_routes.TRANSPORTS[runner.TELEGRAM] = transport
        call(remote_routes.telegram_start)
        self.assertTrue(wait_for(lambda: not runner.runner(runner.TELEGRAM).alive))
        status = call(remote_routes.telegram_status)
        self.assertEqual((status["running"], status["error"]), (False, "telegram getUpdates: http status: 401"))
        self.assertIsNotNone(status["stopped_at"])
        transport.fail_with = None
        self.assertTrue(call(remote_routes.telegram_start)["running"])

    def test_telegram_unbind_and_pair_without_a_runner_use_the_file(self) -> None:
        code = call(remote_routes.telegram_pair)["code"]
        self.assertRegex(code, r"^[0-9A-F]{6}$")
        store = BindingStore.open(self.home)
        store.redeem(1, 1, None, code)
        self.assertEqual(call(remote_routes.telegram_unbind, {"user_id": 2}), {"removed": 0})
        self.assertEqual(call(remote_routes.telegram_unbind, {}), {"removed": 1})

    def test_discord_runner_polls_pairs_and_advances_cursors(self) -> None:
        self.secrets.set("DISCORD_BOT_TOKEN", TOKEN)
        big = 1_234_567_890_123_456_789  # past 2^53: travels as a string
        store = discord.BindingStore.open(self.home)
        store.redeem(3, 7, None, store.issue_pairing(7))  # channel 7 is rate limited this cycle
        paired = call(remote_routes.discord_pair, {"channel": str(big)})
        transport = ScriptedDiscord()
        sender = DiscordUser(2**60 + 1, big, "pk")
        transport.batches[7] = [discord.ApiError.RateLimited(0.01)]
        transport.batches[big] = [([(10, sender, f"/start {paired['code']}")], 11)]
        remote_routes.TRANSPORTS[runner.DISCORD] = transport
        status = call(remote_routes.discord_start, {"interval_secs": 1})
        self.assertTrue(status["running"])
        self.assertEqual(runner.runner(runner.DISCORD).interval, runner.MIN_POLL_SECS)
        self.assertTrue(wait_for(lambda: transport.sent))
        self.assertEqual(transport.sent, [(TOKEN, big, "paired. /help for commands.")])
        self.assertTrue(wait_for(lambda: discord.BindingStore.open(self.home).cursor(big) == 11))
        self.assertEqual(transport.fetches[:2], [(7, None), (big, None)])
        status = call(remote_routes.discord_stop)
        self.assertEqual(status["bound"][1], {"user_id": str(2**60 + 1), "channel_id": str(big), "username": "pk",
                                              "bound_at": status["bound"][1]["bound_at"]})
        self.assertFalse(status["running"])
        self.assertEqual(call(remote_routes.discord_unbind, {"user_id": str(2**60 + 1)}), {"removed": 1})

    def test_stop_all_stops_every_runner(self) -> None:
        self.secrets.set("TELEGRAM_BOT_TOKEN", TOKEN)
        self.secrets.set("DISCORD_BOT_TOKEN", TOKEN)
        remote_routes.TRANSPORTS.update({runner.TELEGRAM: ScriptedTelegram(), runner.DISCORD: ScriptedDiscord()})
        call(remote_routes.telegram_start)
        call(remote_routes.discord_start)
        started = [runner.runner(p) for p in runner.PLATFORMS]
        runner.stop_all()
        self.assertTrue(all(wait_for(lambda r=r: not r.alive) for r in started))
        self.assertEqual([runner.runner(p) for p in runner.PLATFORMS], [None, None])

    def test_golden_cli_cases_that_touch_the_store(self) -> None:
        """Replays the store effects of fixtures/golden/cli/{telegram,discord}.json."""
        render = {
            ("telegram", "status"): lambda a: _status_text(call(remote_routes.telegram_status), "chat_id"),
            ("discord", "status"): lambda a: _status_text(call(remote_routes.discord_status), "channel_id"),
            ("telegram", "pair"): lambda a: "pairing code {c} (10 minutes). DM the bot: /start {c}\n".format(
                c=call(remote_routes.telegram_pair)["code"]),
            ("discord", "pair"): lambda a: ("pairing code {c} (10 minutes). In channel {ch}, post: /start {c}\n"
                                            .format(c=call(remote_routes.discord_pair, {"channel": a[3]})["code"],
                                                    ch=a[3])),
            ("telegram", "unbind"): lambda a: "unbound {}\n".format(call(
                remote_routes.telegram_unbind, {"user_id": int(a[3])} if len(a) > 2 else {})["removed"]),
            ("discord", "unbind"): lambda a: "unbound {}\n".format(call(
                remote_routes.discord_unbind, {"user_id": a[3]} if len(a) > 2 else {})["removed"]),
        }
        replayed = 0
        for platform in ("telegram", "discord"):
            for case in json.loads((FIXTURES / f"{platform}.json").read_text())["cases"]:
                argv = case["argv"]
                if "--help" in argv or case["exit_code"] == 2:
                    continue  # clap's text: lane P13
                with self.subTest(argv=argv):
                    if argv[1] == "run":
                        start = remote_routes.telegram_start if platform == "telegram" else remote_routes.discord_start
                        self.assertEqual(f"Error: {self.error(start)}\n", case["stderr"])
                    else:
                        out = render[(platform, argv[1])](argv)
                        self.assertEqual(re.sub(r"\b[0-9A-F]{6}\b", "<code>", out), case["stdout"])
                    replayed += 1
        self.assertEqual(replayed, 13)


def _status_text(status: dict, where: str) -> str:
    """``ca <platform> status``'s lines, from the route's answer."""
    lines = [f"token: {status['token']}"]
    if not status["bound"]:
        lines.append("bound: none")
    for user in status["bound"]:
        lines.append(f"bound: {user['user_id']} {where.split('_')[0]} {user[where]} {user['username'] or '-'}")
    return "\n".join(lines) + "\n"


class RemoteOverHttpTest(FakeSecrets, ServerCase):
    def test_every_route_needs_the_overseer(self) -> None:
        self.assertEqual({r.role for r in remote_routes.ROUTES}, {routes.OVERSEER})
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.start()
        for row in remote_routes.ROUTES:
            with self.subTest(path=row.path):
                body = {} if row.method == "POST" else None
                self.assertEqual(self.call(row.method, row.path, body, token=partner)[::2],
                                 (403, {"error": "overseer role required"}))

    def test_status_and_pair_over_http(self) -> None:
        self.start()
        status, _, payload = self.call("GET", "/ca/remote/discord/status")
        self.assertEqual((status, payload["token"], payload["bound"]), (200, "missing", []))
        status, _, payload = self.call("POST", "/ca/remote/discord/pair", {"channel": 42})
        self.assertEqual((status, payload["channel"]), (200, "42"))
        status, _, payload = self.call("POST", "/ca/remote/telegram/start", {})
        self.assertEqual((status, payload), (400, {"error": "TELEGRAM_BOT_TOKEN is not set"}))


if __name__ == "__main__":
    unittest.main()
