"""The Telegram remote client: ``remote/command.py``, ``dispatch.py``, ``binding.py``,
``telegram.py`` and ``remote/__init__.py``. Ported from the ``#[cfg(test)]`` modules of
``crates/hub/src/remote/{command,dispatch,binding,telegram}.rs``, named per test; the rest
cover Rust behaviour those tests do not reach (wire texts, file shape, wake pushes).
"""

from __future__ import annotations

import json
import unittest

from golden_support import TempCaHome
from src.agents import remote
from src.agents.remote import binding, telegram
from src.agents.remote._http import RemoteError
from src.agents.remote.binding import BindingStore, Pairing
from src.agents.remote.command import Inbound, parse_inbound
from src.agents.remote.dispatch import HELP, ChatUser, Reply, apply_authenticated, handle_inbound
from src.agents.store import agents, messages, open_hub, sessions, team, wakes
from src.agents.store.audit import list_audit_events
from src.agents.store.clock import now_ns, rfc3339
from src.agents.store.errors import StoreError
from test_remote_support import ScriptedServer, closed_port


def user(user_id: int) -> ChatUser:
    return ChatUser(user_id, user_id, "pk")


class CommandTest(unittest.TestCase):
    def test_parses_pairing_approve_reject_and_help(self) -> None:
        # command.rs: parses_pairing_approve_reject_and_help
        self.assertEqual(parse_inbound("/start ABC123"), Inbound.Start("ABC123"))
        self.assertEqual(parse_inbound("/start@mybot ABC123"), Inbound.Start("ABC123"))
        self.assertEqual(parse_inbound("/approve wake-1"), Inbound.Approve("wake-1"))
        self.assertEqual(parse_inbound("/reject wake-1"), Inbound.Reject("wake-1"))
        self.assertEqual(parse_inbound("/wakes"), Inbound.Wakes())
        self.assertEqual(parse_inbound("/help"), Inbound.Help())
        self.assertEqual(parse_inbound("/approve"), Inbound.Help())

    def test_send_treats_a_uuid_prefix_as_the_session(self) -> None:
        # command.rs: send_treats_a_uuid_prefix_as_the_session
        session = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        self.assertEqual(parse_inbound(f"/send {session} ship it"), Inbound.Send(session, "ship it"))
        self.assertEqual(parse_inbound("/send hello team"), Inbound.Send(None, "hello team"))

    def test_unknown_plain_text_is_not_a_command(self) -> None:
        # command.rs: unknown_plain_text_is_not_a_command
        self.assertEqual(parse_inbound("just chatting"), Inbound.Unknown("just chatting"))

    def test_edges_follow_rust_str_rules(self) -> None:
        self.assertEqual(parse_inbound("   "), Inbound.Unknown(""))
        self.assertEqual(parse_inbound("/start"), Inbound.Start(None))
        self.assertEqual(parse_inbound("/send"), Inbound.Help())
        self.assertEqual(parse_inbound("　/wakes　"), Inbound.Wakes())  # Unicode trim
        self.assertEqual(parse_inbound("/approve w-2"), Inbound.Approve("w-2"))  # NBSP splits
        self.assertEqual(parse_inbound("/send x" + " " + "body"), Inbound.Send(None, "x body"))
        self.assertEqual(parse_inbound("/send AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE  hi "),
                         Inbound.Send("AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE", "hi"))
        self.assertEqual(parse_inbound("/send aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeeg hi").session_id, None)
        self.assertEqual(parse_inbound("/Wakes"), Inbound.Unknown("/Wakes"))


class BindingTest(TempCaHome, unittest.TestCase):
    def test_pairing_redeems_once_and_rejects_a_wrong_or_expired_code(self) -> None:
        # binding.rs: pairing_redeems_once_and_rejects_a_wrong_or_expired_code
        store = BindingStore.open(self.tmp)
        code = store.issue_pairing()
        store.redeem(7, 7, "pk", code)
        self.assertTrue(store.is_bound(7))
        store.issue_pairing()
        with self.assertRaises(StoreError) as caught:
            store.redeem(8, 8, None, "NOPE")
        self.assertEqual(str(caught.exception), "invalid argument: pairing code does not match")
        store.data.pairing = Pairing("DEAD00", rfc3339(now_ns() - 60 * 1_000_000_000))
        with self.assertRaises(StoreError) as caught:
            store.redeem(8, 8, None, "DEAD00")
        self.assertEqual(str(caught.exception), "invalid argument: pairing code expired")
        self.assertFalse(store.is_bound(8))

    def test_update_offset_is_monotonic_and_durable(self) -> None:
        # binding.rs: update_offset_is_monotonic_and_durable
        store = BindingStore.open(self.tmp)
        store.advance_update_offset(42)
        store.advance_update_offset(12)
        self.assertEqual(store.update_offset(), 42)
        self.assertEqual(BindingStore.open(self.tmp).update_offset(), 42)

    def test_code_is_six_uppercase_hex_and_redeem_trims_and_upcases(self) -> None:
        store = BindingStore.open(self.tmp)
        code = store.issue_pairing()
        self.assertRegex(code, r"^[0-9A-F]{6}$")
        store.redeem(5, 50, None, f"  {code.lower()} ")
        self.assertEqual([(u.user_id, u.chat_id) for u in store.bound_users()], [(5, 50)])
        with self.assertRaises(StoreError) as caught:
            store.redeem(5, 50, None, code)
        self.assertEqual(str(caught.exception), "invalid argument: no pairing code is active")

    def test_file_is_serde_pretty_in_struct_order(self) -> None:
        store = BindingStore.open(self.tmp)
        store.data.pairing = Pairing("ABC123", "2030-01-01T00:00:00+00:00")
        store.data.bound.append(binding.BoundUser(7, -7, None, "2026-01-01T00:00:00+00:00"))
        store.data.notified_wake_ids.append("w1")
        store.advance_update_offset(3)
        text = (self.tmp / "telegram_binding.json").read_text(encoding="utf-8")
        self.assertEqual(text, (
            '{\n  "pairing": {\n    "code": "ABC123",\n    "expires_at": "2030-01-01T00:00:00+00:00"\n  },\n'
            '  "bound": [\n    {\n      "user_id": 7,\n      "chat_id": -7,\n      "username": null,\n'
            '      "bound_at": "2026-01-01T00:00:00+00:00"\n    }\n  ],\n  "notified_wake_ids": [\n    "w1"\n  ],\n'
            '  "update_offset": 3\n}'))
        self.assertEqual(BindingStore.open(self.tmp).data, store.data)

    def test_missing_fields_default_and_bad_types_are_invalid(self) -> None:
        path = self.tmp / "telegram_binding.json"
        path.write_text('{"bound": [{"user_id": 1, "chat_id": 2, "bound_at": "x"}], "extra": 1}')
        store = BindingStore.open(self.tmp)
        self.assertEqual((store.is_bound(1), store.update_offset(), store.data.pairing), (True, 0, None))
        for raw, reason in (('{"update_offset": 1.5}', "invalid type: floating point `1.5`, expected i64"),
                            ('{"bound": null}', "invalid type: null, expected a sequence"),
                            ('{"bound": [{"user_id": 1}]}', "missing field `chat_id`"),
                            ("not json", None)):
            with self.subTest(raw=raw):
                path.write_text(raw)
                with self.assertRaises(StoreError) as caught:
                    BindingStore.open(self.tmp)
                self.assertTrue(str(caught.exception).startswith("invalid argument: telegram binding: "))
                if reason:
                    self.assertEqual(str(caught.exception), f"invalid argument: telegram binding: {reason}")

    def test_unbind_one_or_all_and_wake_ids_are_capped_at_64(self) -> None:
        store = BindingStore.open(self.tmp)
        for uid in (1, 2, 3):
            store.issue_pairing()
            store.redeem(uid, uid, None, store.data.pairing.code)
        self.assertEqual(store.unbind(2), 1)
        self.assertEqual(store.unbind(99), 0)
        self.assertEqual(store.unbind(None), 2)
        for index in range(70):
            self.assertTrue(store.mark_wake_notified(f"w{index}"))
        self.assertFalse(store.mark_wake_notified("w69"))
        self.assertEqual(store.data.notified_wake_ids, [f"w{i}" for i in range(6, 70)])


class DispatchTest(TempCaHome, unittest.TestCase):
    def test_strangers_are_silent_and_pairing_then_approve_works(self) -> None:
        # dispatch.rs: strangers_are_silent_and_pairing_then_approve_works
        with open_hub() as hub:
            bindings = BindingStore.open(hub.data_dir)
            self.assertEqual(handle_inbound(hub, bindings, user(1), "/wakes"), Reply.Silent)
            code = bindings.issue_pairing()
            reply = handle_inbound(hub, bindings, user(1), f"/start {code}")
            self.assertTrue(reply.text.startswith("paired"))
            wake = wakes.request_wake(hub, "claude", "need you", None, True)
            reply = handle_inbound(hub, bindings, user(1), f"/approve {wake['id']}")
            self.assertIn("delivered", reply.text)
            self.assertEqual(wakes.list_wakes(hub, None, True), [])
            # The human decision is audited with the channel it came through.
            resolved = [e for e in list_audit_events(hub.conn) if e["operation"] == "wake.resolved"]
            self.assertEqual(json.loads(resolved[0]["process_json"])["via"], "telegram")

    def test_bound_send_posts_a_team_message_from_human(self) -> None:
        # dispatch.rs: bound_send_posts_a_team_message_from_human
        with open_hub() as hub:
            agents.upsert_agent(hub, "human", "Human")
            agents.upsert_agent(hub, "claude", "Claude")
            team.set_team_member(hub, "human", True)
            team.set_team_member(hub, "claude", True)
            bindings = BindingStore.open(hub.data_dir)
            code = bindings.issue_pairing()
            handle_inbound(hub, bindings, user(9), f"/start {code}")
            self.assertEqual(handle_inbound(hub, bindings, user(9), "/send ship it"), Reply.Text("sent (1)"))
            inbox = messages.list_messages(hub, "claude", None)
            self.assertEqual((inbox[0]["from_agent"], inbox[0]["body"]), ("human", "ship it"))

    def test_replies_for_each_command(self) -> None:
        with open_hub() as hub:
            bindings = BindingStore.open(hub.data_dir)
            self.assertEqual(handle_inbound(hub, bindings, user(1), "/start"),
                             Reply.Text("send /start <code> from `ca telegram pair`"))
            self.assertEqual(handle_inbound(hub, bindings, user(1), "/start ZZZZZZ"),
                             Reply.Text("invalid argument: no pairing code is active"))
            bindings.issue_pairing()
            handle_inbound(hub, bindings, user(1), f"/start {bindings.data.pairing.code}")
            self.assertEqual(handle_inbound(hub, bindings, user(1), "/wakes"), Reply.Text("no pending wakes"))
            self.assertEqual(handle_inbound(hub, bindings, user(1), "hello"), Reply.Text(HELP))
            self.assertEqual(handle_inbound(hub, bindings, user(1), "/reject nope"), Reply.Text("not found: nope"))
            wake = wakes.request_wake(hub, "grok", None, None, True)
            self.assertEqual(handle_inbound(hub, bindings, user(1), "/wakes"), Reply.Text(f"{wake['id']} grok "))
            self.assertEqual(handle_inbound(hub, bindings, user(1), f"/reject {wake['id']}"),
                             Reply.Text(f"{wake['id']} → cancelled"))
            missing = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
            self.assertEqual(handle_inbound(hub, bindings, user(1), f"/send {missing} hi"),
                             Reply.Text(f"work session {missing} not found"))
            self.assertEqual(apply_authenticated(hub, "carrier-pigeon", Inbound.Approve("x")),
                             Reply.Text("invalid argument: unknown wake resolution channel: carrier-pigeon"))

    def test_send_to_a_session_goes_to_its_members_but_not_human_or_system(self) -> None:
        with open_hub() as hub:
            agents.upsert_agent(hub, "codex", "Codex")
            session = sessions.create_work_session(hub, "s", ["human", "claude", "codex"])
            reply = apply_authenticated(hub, "telegram", Inbound.Send(session["id"], "status?"))
            self.assertEqual(reply, Reply.Text("sent (2)"))
            self.assertEqual({m["to_agent"] for m in messages.list_messages(hub) if m["body"] == "status?"},
                             {"claude", "codex"})


UPDATES = """{
    "ok": true,
    "result": [
        {"update_id": 40, "message": {"message_id": 1, "from": {"id": 9, "username": "pk"},
         "chat": {"id": 9, "type": "private"}, "text": "/wakes"}},
        {"update_id": 41, "message": {"message_id": 2, "from": {"id": 9, "username": "pk"},
         "chat": {"id": -100, "type": "group"}, "text": "/approve x"}}
    ]
}"""


class TelegramWireTest(unittest.TestCase):
    def test_parse_updates_keeps_private_text_and_advances_offset(self) -> None:
        # telegram.rs: parse_updates_keeps_private_text_and_advances_offset
        offset, inbound = telegram.parse_updates(UPDATES)
        self.assertEqual(offset, 42)
        self.assertEqual(len(inbound), 1)
        self.assertEqual(inbound[0][0].user_id, 9)
        self.assertEqual(inbound[0][1], "/wakes")

    def test_parse_updates_errors_and_empty_batches(self) -> None:
        self.assertEqual(telegram.parse_updates('{"ok": true, "result": []}'), (0, []))
        self.assertEqual(telegram.parse_updates('{"ok": true}'), (0, []))
        self.assertEqual(telegram.parse_updates('{"ok": true, "result": [{"update_id": 5}]}'), (6, []))
        for body, text in (('{"ok": false, "description": "Unauthorized"}', "Unauthorized"),
                           ('{"ok": false}', "telegram api error"),
                           ('{"result": []}', "telegram json: missing field `ok`"),
                           ('{"ok": true, "result": [{"update_id": "1"}]}',
                            'telegram json: invalid type: string "1", expected i64'),
                           ('{"ok": true, "result": [{"update_id": 1, "message": {"text": "x"}}]}',
                            "telegram json: missing field `chat`")):
            with self.subTest(body=body), self.assertRaises(RemoteError) as caught:
                telegram.parse_updates(body)
            self.assertEqual(str(caught.exception), text)

    def test_get_updates_and_send_message_hit_the_bot_api(self) -> None:
        server = ScriptedServer([(200, UPDATES), (200, '{"ok": true, "result": {}}'),
                                 (200, '{"ok": false, "description": "chat not found"}'),
                                 (401, '{"ok": false, "description": "Unauthorized"}')])
        self.addCleanup(server.close)
        offset, inbound = telegram.get_updates("123:abc", 7, server.base)
        self.assertEqual((offset, inbound[0][1]), (42, "/wakes"))
        self.assertEqual(server.requests[0]["path"],
                         "/bot123:abc/getUpdates?offset=7&timeout=30&allowed_updates=%5B%22message%22%5D")
        telegram.send_message("123:abc", 9, "hé\n", server.base)
        sent = server.requests[1]
        self.assertEqual((sent["method"], sent["path"]), ("POST", "/bot123:abc/sendMessage"))
        self.assertEqual(sent["body"], '{"chat_id":9,"text":"hé\\n"}'.encode())
        self.assertEqual(sent["headers"]["content-type"], "application/json")
        with self.assertRaises(RemoteError) as caught:
            telegram.send_message("123:abc", 9, "x", server.base)
        self.assertEqual(str(caught.exception), "chat not found")
        with self.assertRaises(RemoteError) as caught:
            telegram.get_updates("123:abc", 0, server.base)
        self.assertEqual(str(caught.exception), "telegram getUpdates: http status: 401")

    def test_redirects_are_not_followed(self) -> None:
        elsewhere = ScriptedServer([(200, '{"ok": true, "result": []}')])
        self.addCleanup(elsewhere.close)
        server = ScriptedServer([(307, "", {"Location": f"{elsewhere.base}/x"})])
        self.addCleanup(server.close)
        with self.assertRaises(RemoteError) as caught:
            telegram.get_updates("123:abc", 0, server.base)
        self.assertEqual(str(caught.exception), "telegram getUpdates: http status: 307")
        self.assertEqual(elsewhere.requests, [])

    def test_transport_errors_never_show_the_token(self) -> None:
        base = f"http://127.0.0.1:{closed_port()}"
        for call in (lambda: telegram.get_updates("SECRET-TOKEN", 0, base),
                     lambda: telegram.send_message("SECRET-TOKEN", 1, "x", base)):
            with self.assertRaises(RemoteError) as caught:
                call()
            text = str(caught.exception)
            self.assertNotIn("SECRET-TOKEN", text)
            self.assertRegex(text, r"^telegram (getUpdates|sendMessage): io: ")


class ProcessUpdatesTest(TempCaHome, unittest.TestCase):
    def test_replies_then_pushes_each_new_pending_wake_once(self) -> None:
        sent: list[tuple[str, int, str]] = []
        send = lambda token, chat, text: sent.append((token, chat, text))  # noqa: E731
        with open_hub() as hub:
            bindings = BindingStore.open(hub.data_dir)
            remote.push_new_wakes(hub, bindings, "t", send)  # nobody bound: no list, no send
            code = bindings.issue_pairing()
            remote.process_updates(hub, bindings, "t", [(user(3), f"/start {code}"), (user(4), "/wakes")], send)
            self.assertEqual(sent, [("t", 3, "paired. /help for commands.")])
            wake = wakes.request_wake(hub, "claude", "r", None, True)
            remote.process_updates(hub, bindings, "t", [], send)
            remote.process_updates(hub, bindings, "t", [], send)
            notice = f"wake {wake['id']} for claude — /approve {wake['id']} or /reject {wake['id']}"
            self.assertEqual(sent[1:], [("t", 3, notice)])
            self.assertTrue(BindingStore.open(hub.data_dir).was_wake_notified(wake["id"]))

    def test_resolve_bot_token_reads_the_secret_store(self) -> None:
        from src.agents.secret import SecretString

        seen: list[str] = []
        token = remote.resolve_bot_token(lambda key: seen.append(key) or SecretString("x"))
        self.assertEqual((seen, token.expose()), (["TELEGRAM_BOT_TOKEN"], "x"))


if __name__ == "__main__":
    unittest.main()
