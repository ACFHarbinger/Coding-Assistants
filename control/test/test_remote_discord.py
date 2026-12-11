"""The Discord remote client: ``remote/discord.py`` and ``remote/discord_binding.py``.
Ported from ``crates/hub/src/remote/discord_tests.rs`` and ``discord_binding_tests.rs``,
named per test. The REST tests use a scripted server on 127.0.0.1, port 0.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import threading
import time
import unittest

from golden_support import TempCaHome
from src.agents.remote import discord
from src.agents.remote._http import RemoteError
from src.agents.remote.discord import DiscordUser, Reply, parse_messages, truncate
from src.agents.remote.discord_binding import BINDING_FILE, BindingLockGuard, BindingStore, Pairing
from src.agents.store import open_hub, wakes
from src.agents.store.clock import now_ns, rfc3339
from src.agents.store.errors import StoreError
from test_remote_support import ScriptedServer, closed_port

FIXTURE = ('[{"id":"902","channel_id":"100","type":0,"author":{"id":"7","username":"pk","bot":false},'
           '"content":"/wakes"},{"id":"901","channel_id":"100","type":0,"author":{"id":"9","username":"ca-bot",'
           '"bot":true},"content":"paired."},{"id":"900","channel_id":"100","type":0,"author":{"id":"7",'
           '"username":"pk","bot":false},"content":"  "},{"id":"899","channel_id":"100","type":0,"author":'
           '{"id":"8","username":"rk","bot":false},"content":"/start ABC123"}]')


def user(user_id: int) -> DiscordUser:
    return DiscordUser(user_id, 100, "pk")


class ParseTest(unittest.TestCase):
    def test_parse_messages_skips_bots_blank_texts_and_orders_oldest_first(self) -> None:
        # discord_tests.rs: parse_messages_skips_bots_blank_texts_and_orders_oldest_first
        inbound, max_seen = parse_messages(FIXTURE, 100)
        self.assertEqual(max_seen, 902)
        self.assertEqual(len(inbound), 2)
        self.assertEqual((inbound[0][0], inbound[0][2]), (899, "/start ABC123"))
        self.assertEqual(inbound[1], (902, user(7), "/wakes"))

    def test_snowflake_accepts_a_bare_number(self) -> None:
        # discord_tests.rs: snowflake_accepts_a_bare_number
        inbound, max_seen = parse_messages('[{"id":42,"author":{"id":7},"content":"hi"}]', 100)
        self.assertEqual((max_seen, inbound[0][0], inbound[0][2]), (42, 42, "hi"))

    def test_truncate_caps_at_discord_limit(self) -> None:
        # discord_tests.rs: truncate_caps_at_discord_limit
        cut = truncate("x" * 3000)
        self.assertEqual(len(cut), discord.MAX_MESSAGE_CHARS)
        self.assertTrue(cut.endswith("…"))
        self.assertEqual(truncate("short"), "short")

    def test_bad_snowflakes_and_shapes_are_errors(self) -> None:
        self.assertEqual(parse_messages("[]", 1), ([], None))
        self.assertEqual(parse_messages('[{"id":"+5","author":{"id":"1"},"content":null}]', 1), ([], 5))
        for body, text in (('[{"id":-1,"author":{"id":7}}]', "discord json: snowflake out of range"),
                           ('[{"id":1.0,"author":{"id":7}}]', "discord json: snowflake out of range"),
                           ('[{"id":"x","author":{"id":7}}]', "discord json: invalid digit found in string"),
                           ('[{"id":true,"author":{"id":7}}]', "discord json: not a snowflake: true"),
                           ('[{"id":1,"author":{"id":7,"bot":null}}]',
                            "discord json: invalid type: null, expected a boolean"),
                           ('{"message":"x"}', "discord json: invalid type: map, expected a sequence")):
            with self.subTest(body=body), self.assertRaises(RemoteError) as caught:
                parse_messages(body, 1)
            self.assertEqual(str(caught.exception), text)


class HandleTest(TempCaHome, unittest.TestCase):
    def test_strangers_are_silent_and_pairing_then_approve_works(self) -> None:
        # discord_tests.rs: strangers_are_silent_and_pairing_then_approve_works
        with open_hub() as hub:
            bindings = BindingStore.open(hub.data_dir)
            self.assertEqual(discord.handle_inbound(hub, bindings, user(1), "/wakes"), Reply.Silent)
            code = bindings.issue_pairing(100)
            self.assertTrue(discord.handle_inbound(hub, bindings, user(1), f"/start {code}").text.startswith("paired"))
            wake = wakes.request_wake(hub, "claude", "need you", None, True)
            self.assertIn("delivered", discord.handle_inbound(hub, bindings, user(1), f"/approve {wake['id']}").text)
            self.assertEqual(wakes.list_wakes(hub, None, True), [])
            self.assertEqual(discord.handle_inbound(hub, bindings, user(1), "/start").text,
                             "post /start <code> from `ca discord pair` in this channel")

    def test_reload_error_fails_closed_and_denies_stale_authorized_user(self) -> None:
        # discord_tests.rs: reload_error_fails_closed_and_denies_stale_authorized_user
        with open_hub() as hub:
            bindings = BindingStore.open(hub.data_dir)
            bindings.redeem(7, 100, "pk", bindings.issue_pairing(100))
            self.assertTrue(bindings.is_bound(7))
            wake = wakes.request_wake(hub, "claude", "need you", None, True)
            (hub.data_dir / BINDING_FILE).write_bytes(b"corrupted not json")
            with contextlib.redirect_stderr(io.StringIO()) as err:
                reply = discord.handle_inbound(hub, bindings, user(7), f"/approve {wake['id']}")
            self.assertEqual(reply, Reply.Silent)
            self.assertTrue(err.getvalue().startswith("discord binding reload failed: invalid argument: "))
            self.assertEqual(len(wakes.list_wakes(hub, None, True)), 1)

    def test_process_channel_messages_aborts_on_reload_error_without_advancing_cursor(self) -> None:
        # discord_tests.rs: process_channel_messages_aborts_on_reload_error_without_advancing_cursor
        with open_hub() as hub:
            bindings = BindingStore.open(hub.data_dir)
            bindings.redeem(7, 100, "pk", bindings.issue_pairing(100))
            bindings.advance_cursor(100, 10)
            path = hub.data_dir / BINDING_FILE
            path.write_bytes(b"corrupted not json")
            base = f"http://127.0.0.1:{closed_port()}"
            send = lambda token, channel, text: discord.send_message(token, channel, text, base)  # noqa: E731
            with self.assertRaises(RemoteError):
                discord.process_channel_messages(hub, bindings, "token", [(999, user(7), "/wakes")], send)
            self.assertEqual(path.read_bytes(), b"corrupted not json")

    def test_process_channel_messages_persists_cursor_before_reply_failure(self) -> None:
        # discord_tests.rs: process_channel_messages_persists_cursor_before_reply_failure
        server = ScriptedServer([(500, '{"message":"error"}')])
        self.addCleanup(server.close)
        with open_hub() as hub:
            bindings = BindingStore.open(hub.data_dir)
            bindings.redeem(7, 100, "pk", bindings.issue_pairing(100))
            wake = wakes.request_wake(hub, "worker", "need you", None, True)
            send = lambda token, channel, text: discord.send_message(token, channel, text, server.base)  # noqa: E731
            with self.assertRaises(RemoteError) as caught:
                discord.process_channel_messages(hub, bindings, "token", [(999, user(7), f"/approve {wake['id']}")],
                                                 send)
            self.assertEqual(str(caught.exception), "discord create message: http 500")
            self.assertEqual(wakes.list_wakes(hub, None, True), [])
            self.assertEqual(bindings.cursor(100), 999)
            self.assertEqual(BindingStore.open(hub.data_dir).cursor(100), 999)

    def test_push_new_wakes_goes_to_every_bound_channel_once(self) -> None:
        sent: list = []
        with open_hub() as hub:
            bindings = BindingStore.open(hub.data_dir)
            bindings.redeem(7, 100, None, bindings.issue_pairing(100))
            bindings.redeem(8, 200, None, bindings.issue_pairing(200))
            wake = wakes.request_wake(hub, "claude", None, None, True)
            for _ in range(2):
                discord.push_new_wakes(hub, bindings, "t", lambda *a: sent.append(a))
            text = f"wake {wake['id']} for claude — /approve {wake['id']} or /reject {wake['id']}"
            self.assertEqual(sent, [("t", 100, text), ("t", 200, text)])


class RestTest(unittest.TestCase):
    def test_fetch_and_send_hit_the_rest_endpoints_with_bot_auth(self) -> None:
        # discord_tests.rs: fetch_and_send_hit_the_rest_endpoints_with_bot_auth
        server = ScriptedServer([(200, FIXTURE), (200, '{"id": "903"}'), (200, "[]")])
        self.addCleanup(server.close)
        inbound, max_seen = discord.fetch_messages("secret", 100, 900, server.base)
        get = server.requests[0]
        self.assertEqual((get["method"], get["path"]), ("GET", "/channels/100/messages?limit=100&after=900"))
        self.assertEqual(get["headers"]["authorization"], "Bot secret")
        self.assertEqual((max_seen, len(inbound)), (902, 2))
        discord.send_message("secret", 100, "hello", server.base)
        post = server.requests[1]
        self.assertEqual((post["method"], post["path"]), ("POST", "/channels/100/messages"))
        self.assertEqual(post["headers"]["authorization"], "Bot secret")
        self.assertEqual(post["body"], b'{"content":"hello"}')
        discord.fetch_messages("secret", 5, None, server.base)
        self.assertEqual(server.requests[2]["path"], "/channels/5/messages?limit=100")

    def test_send_retries_once_after_a_429_then_succeeds(self) -> None:
        # discord_tests.rs: send_retries_once_after_a_429_then_succeeds
        server = ScriptedServer([(429, '{"message":"rate limited","retry_after":0.01}'), (200, '{"id":"903"}')])
        self.addCleanup(server.close)
        waits: list[float] = []
        discord.send_message("secret", 100, "hello", server.base, waits.append)
        self.assertEqual((len(server.requests), waits), (2, [0.01]))

    def test_rate_limits_and_failures(self) -> None:
        server = ScriptedServer([(429, '{"retry_after": 2.5}'), (429, "not json"), (429, "{}"), (403, "{}")])
        self.addCleanup(server.close)
        with self.assertRaises(discord.ApiError.RateLimited) as caught:
            discord.fetch_messages("s", 1, None, server.base)
        self.assertEqual((caught.exception.wait, str(caught.exception)), (2.5, "discord rate limited for 2.5s"))
        waits: list[float] = []
        with self.assertRaises(discord.ApiError.RateLimited) as caught:
            discord.send_message("s", 1, "x", server.base, waits.append)
        self.assertEqual((waits, caught.exception.wait), ([5.0], 5.0))
        with self.assertRaises(discord.ApiError.Failed) as caught:
            discord.fetch_messages("s", 1, None, server.base)
        self.assertEqual(str(caught.exception), "discord get messages: http 403")
        with self.assertRaises(discord.ApiError.Failed) as caught:
            discord.fetch_messages("SECRET", 1, None, f"http://127.0.0.1:{closed_port()}")
        self.assertTrue(str(caught.exception).startswith("discord get messages: io: "))
        self.assertNotIn("SECRET", str(caught.exception))

    def test_redirects_are_not_followed_so_the_token_stays_put(self) -> None:
        elsewhere = ScriptedServer([(200, "[]")])
        self.addCleanup(elsewhere.close)
        server = ScriptedServer([(302, "", {"Location": f"{elsewhere.base}/steal"})])
        self.addCleanup(server.close)
        with self.assertRaises(discord.ApiError.Failed) as caught:
            discord.fetch_messages("secret", 1, None, server.base)
        self.assertEqual(str(caught.exception), "discord get messages: http 302")
        with self.assertRaises(discord.ApiError.Failed):
            discord.send_message("secret", 1, "x", server.base)
        self.assertEqual((len(server.requests), elsewhere.requests), (2, []))

    def test_resolve_bot_token_reads_the_secret_store(self) -> None:
        seen: list[str] = []
        self.assertIsNone(discord.resolve_bot_token(lambda key: seen.append(key)))
        self.assertEqual(seen, ["DISCORD_BOT_TOKEN"])


class BindingTest(TempCaHome, unittest.TestCase):
    def test_pairing_redeems_once_and_rejects_a_wrong_or_expired_code(self) -> None:
        # discord_binding_tests.rs: pairing_redeems_once_and_rejects_a_wrong_or_expired_code
        store = BindingStore.open(self.tmp)
        store.redeem(7, 100, "pk", store.issue_pairing(100))
        self.assertTrue(store.is_bound(7))
        self.assertEqual(store.bound_users()[0].channel_id, 100)
        store.issue_pairing(100)
        with self.assertRaises(StoreError):
            store.redeem(8, 100, None, "NOPE")
        store.data.pairing = Pairing("DEAD00", rfc3339(now_ns() - 60 * 1_000_000_000), 100)
        store.save()
        with self.assertRaises(StoreError) as caught:
            store.redeem(8, 100, None, "DEAD00")
        self.assertIn("expired", str(caught.exception))
        self.assertFalse(store.is_bound(8))
        self.assertIsNone(BindingStore.open(self.tmp).data.pairing)

    def test_cursors_are_per_channel_monotonic_and_durable(self) -> None:
        # discord_binding_tests.rs: cursors_are_per_channel_monotonic_and_durable
        store = BindingStore.open(self.tmp)
        store.advance_cursor(100, 42)
        store.advance_cursor(100, 12)
        store.advance_cursor(200, 7)
        self.assertEqual((store.cursor(100), store.cursor(200)), (42, 7))
        reopened = BindingStore.open(self.tmp)
        self.assertEqual((reopened.cursor(100), reopened.cursor(200)), (42, 7))

    def test_poll_channels_unions_bound_and_pairing_channels(self) -> None:
        # discord_binding_tests.rs: poll_channels_unions_bound_and_pairing_channels
        store = BindingStore.open(self.tmp)
        self.assertEqual(store.poll_channels(), [])
        store.issue_pairing(300)
        self.assertEqual(store.poll_channels(), [300])
        store.redeem(7, 100, None, store.issue_pairing(300))
        self.assertEqual(store.poll_channels(), [100])

    def test_reload_picks_up_external_unbind_without_stale_restore(self) -> None:
        # discord_binding_tests.rs: reload_picks_up_external_unbind_without_stale_restore
        daemon = BindingStore.open(self.tmp)
        daemon.redeem(7, 100, None, daemon.issue_pairing(100))
        cli = BindingStore.open(self.tmp)
        self.assertEqual(cli.unbind(7), 1)
        daemon.reload()
        self.assertFalse(daemon.is_bound(7))
        daemon.advance_cursor(100, 50)
        reopened = BindingStore.open(self.tmp)
        self.assertEqual((reopened.is_bound(7), reopened.cursor(100)), (False, 50))

    def test_reload_corrupted_file_fails_closed_and_clears_stale_bound_users(self) -> None:
        # discord_binding_tests.rs: reload_corrupted_file_fails_closed_and_clears_stale_bound_users
        store = BindingStore.open(self.tmp)
        store.redeem(7, 100, None, store.issue_pairing(100))
        (self.tmp / BINDING_FILE).write_bytes(b"not valid json")
        with self.assertRaises(StoreError) as caught:
            store.reload()
        self.assertTrue(str(caught.exception).startswith("invalid argument: discord binding: "))
        self.assertEqual((store.is_bound(7), store.bound_users()), (False, []))

    def test_save_writes_atomically_without_leaving_temporary_files(self) -> None:
        # discord_binding_tests.rs: save_writes_atomically_without_leaving_temporary_files
        store = BindingStore.open(self.tmp)
        store.advance_cursor(100, 1)
        self.assertTrue((self.tmp / BINDING_FILE).exists())
        self.assertEqual([p for p in os.listdir(self.tmp) if ".tmp-" in p], [])

    def test_cross_process_lock_prevents_lost_update_when_daemon_marks_wake_notified_after_cli_unbind(self) -> None:
        # discord_binding_tests.rs: cross_process_lock_prevents_lost_update_when_daemon_marks_wake_notified_after_cli_unbind
        daemon = BindingStore.open(self.tmp)
        daemon.redeem(7, 100, None, daemon.issue_pairing(100))
        cli = BindingStore.open(self.tmp)
        self.assertEqual(cli.unbind(7), 1)
        self.assertTrue(daemon.mark_wake_notified("wake-1"))
        self.assertFalse(daemon.is_bound(7))
        reopened = BindingStore.open(self.tmp)
        self.assertFalse(reopened.is_bound(7))
        self.assertTrue(reopened.was_wake_notified("wake-1"))

    def test_cross_process_lock_blocks_concurrent_writers(self) -> None:
        # discord_binding_tests.rs: cross_process_lock_blocks_concurrent_writers
        lock_path = self.tmp / ".discord_binding.lock"
        guard = BindingLockGuard.acquire(lock_path, 1.0)
        with self.assertRaises(StoreError) as caught:
            BindingLockGuard.acquire(lock_path, 0.05)
        self.assertEqual(str(caught.exception), "invalid argument: discord binding lock timeout")
        guard.release()
        BindingLockGuard.acquire(lock_path, 0.05).release()

    def test_stale_lock_with_dead_pid_is_recovered(self) -> None:
        # discord_binding_tests.rs: stale_lock_with_dead_pid_is_recovered
        lock_path = self.tmp / ".discord_binding.lock"
        lock_path.write_text(json.dumps({"pid": 9_999_999, "nonce": "dead", "created_at_ms": int(time.time() * 1000)}))
        guard = BindingLockGuard.acquire(lock_path, 0.1)
        record = json.loads(lock_path.read_text())
        self.assertEqual(record["pid"], os.getpid())
        self.assertNotEqual(record["nonce"], "dead")
        self.assertEqual(list(record), ["pid", "nonce", "created_at_ms"])
        guard.release()
        BindingLockGuard.acquire(lock_path, 0.1).release()

    def test_live_owner_is_not_expired_by_the_acquisition_timeout(self) -> None:
        # discord_binding_tests.rs: live_owner_is_not_expired_by_the_acquisition_timeout
        lock_path = self.tmp / ".discord_binding.lock"
        guard = BindingLockGuard.acquire(lock_path, 1.0)
        record = json.loads(lock_path.read_text())
        record["created_at_ms"] -= 60_000
        lock_path.write_text(json.dumps(record))
        with self.assertRaises(StoreError) as caught:
            BindingLockGuard.acquire(lock_path, 0.08)
        self.assertIn("discord binding lock timeout", str(caught.exception))
        self.assertEqual(json.loads(lock_path.read_text())["nonce"], record["nonce"])
        guard.release()
        BindingLockGuard.acquire(lock_path, 0.2).release()

    def test_abandoned_lock_reclamation_is_exclusive(self) -> None:
        # discord_binding_tests.rs: abandoned_lock_reclamation_is_exclusive
        lock_path = self.tmp / ".discord_binding.lock"
        lock_path.write_text(json.dumps({"pid": 9_999_999, "nonce": "dead",
                                         "created_at_ms": int(time.time() * 1000) - 60_000}))
        overlap, peak = [0], [0]
        guard_lock = threading.Lock()

        def worker() -> None:
            with BindingLockGuard.acquire(lock_path, 2.0):
                with guard_lock:
                    overlap[0] += 1
                    peak[0] = max(peak[0], overlap[0])
                time.sleep(0.04)
                with guard_lock:
                    overlap[0] -= 1

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(peak[0], 1)

    def test_lock_holds_against_another_process(self) -> None:
        """The lock is a kernel flock, so another process (Rust's `ca discord`) sees it too."""
        lock_path = self.tmp / ".discord_binding.json.lock"
        script = ("import fcntl, os, sys, time\n"
                  "fd = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT)\n"
                  "fcntl.flock(fd, fcntl.LOCK_EX)\n"
                  "print('locked', flush=True)\n"
                  "sys.stdin.readline()\n")
        child = subprocess.Popen([sys.executable, "-c", script, str(lock_path)], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(child.stdout.readline().strip(), "locked")
            store = BindingStore(self.tmp / BINDING_FILE)
            with self.assertRaises(StoreError):
                BindingLockGuard.acquire(store.lock_path(), 0.1)
        finally:
            child.stdin.close()
            child.wait(10)
            child.stdout.close()
        store.advance_cursor(1, 2)
        self.assertEqual(BindingStore.open(self.tmp).cursor(1), 2)

    def test_file_is_serde_pretty_with_numeric_cursor_order(self) -> None:
        store = BindingStore.open(self.tmp)
        store.advance_cursor(100, 5)
        store.advance_cursor(9, 2**64 - 1)
        text = (self.tmp / BINDING_FILE).read_text()
        self.assertEqual(text, ('{\n  "pairing": null,\n  "bound": [],\n  "notified_wake_ids": [],\n'
                                '  "channel_cursors": {\n    "9": 18446744073709551615,\n    "100": 5\n  }\n}'))
        (self.tmp / BINDING_FILE).write_text('{"channel_cursors": {"x": 1}}')
        with self.assertRaises(StoreError) as caught:
            BindingStore.open(self.tmp)
        self.assertEqual(str(caught.exception),
                         'invalid argument: discord binding: invalid value: string "x", expected u64')


if __name__ == "__main__":
    unittest.main()
