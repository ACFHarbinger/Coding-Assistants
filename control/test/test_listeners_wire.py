"""The port 5555 line codec and the pairing-token check.

Replays ``fixtures/golden/wire/tcp-messages.json`` and ``tcp-auth.json`` and ports the tests of
``src-tauri/src/server/tcp_auth.rs`` (each test names its source).
"""

from __future__ import annotations

import json
import os
import unittest

from golden_support import load_fixture
from src.agents import secret
from src.agents.listeners import tcp_auth, wire
from src.agents.listeners.wire import SerdeError
from src.agents.store.jsontext import to_compact
from test_secret_support import SecretEnv, needs_worker


def rejected(reason: str | None) -> object:
    return "ok" if reason is None else {"rejected": reason}


class Messages(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture = load_fixture("wire", "tcp-messages.json")

    def test_every_client_request_decodes_and_reencodes_byte_for_byte(self) -> None:
        variants = []
        for case in self.fixture["client_requests"]:
            with self.subTest(case["variant"]):
                decoded = wire.decode_request(case["line"])
                self.assertEqual(decoded[wire.TAG], case["variant"])
                self.assertEqual(wire.request_line(decoded), case["line"])
                self.assertEqual(to_compact(json.loads(case["line"])), to_compact(case["value"]))
                variants.append(case["variant"])
        self.assertEqual(tuple(variants), wire.VARIANTS)

    def test_decode_fills_serde_defaults(self) -> None:
        case = self.fixture["decode_defaults"]
        self.assertEqual(wire.request_line(wire.decode_request(case["input"])), case["reencoded"])

    def test_undecodable_lines_give_serdes_text(self) -> None:
        for case in self.fixture["undecodable_client_lines"]:
            with self.subTest(case["line"]):
                with self.assertRaises(SerdeError) as caught:
                    wire.decode_request(case["line"])
                self.assertEqual(str(caught.exception), case["serde_error"])

    def test_more_serde_texts(self) -> None:
        cases = {
            "{not json": "key must be a string at line 1 column 2",
            '{"type":"GetStatus"} x': "trailing characters at line 1 column 22",
            '{"type":5}': "invalid type: integer `5`, expected variant identifier at line 1 column 9",
            "null": "invalid type: null, expected internally tagged enum ClientRequest at line 1 column 4",
            '"x"': 'invalid type: string "x", expected internally tagged enum ClientRequest at line 1 column 3',
            "[]": "missing field `type` at line 1 column 2",
            '{"type":"GetStatus","type":"GetStatus"}': "duplicate field `type` at line 1 column 26",
        }
        for line, text in cases.items():
            with self.subTest(line):
                with self.assertRaises(SerdeError) as caught:
                    wire.decode_request(line)
                self.assertEqual(str(caught.exception), text)

    def test_string_escapes_fail_where_serde_json_reads_them(self) -> None:
        # Fix round 2. serde_json 1.0.151 read.rs parse_unicode_escape and
        # SliceRead::decode_hex_escape; the first case is tests/test.rs test_parse_string
        # ("\"\\uD83C\\uFFFF\"" at column 13), wrapped in a SubmitInput (+30 columns).
        head = '{"type":"SubmitInput","input":"'
        cases = {
            head + '\\uD83C\\uFFFF"}': "lone leading surrogate in hex escape at line 1 column 43",
            head + '\\udc00"}': "lone leading surrogate in hex escape at line 1 column 37",
            head + '\\ud800"}': "unexpected end of hex escape at line 1 column 38",
            head + '\\ud800\\n"}': "unexpected end of hex escape at line 1 column 39",
            head + '\\ud800\\ud800"}': "lone leading surrogate in hex escape at line 1 column 43",
            head + '\\ud800': "EOF while parsing a string at line 1 column 37",
            head + '\\ud800\\': "EOF while parsing a string at line 1 column 38",
            head + '\\u12"}': "invalid escape at line 1 column 37",
            head + '\\u12': "EOF while parsing a string at line 1 column 35",
            head + '\\q"}': "invalid escape at line 1 column 33",
            # The parser fails on the surrogate before any field is checked.
            '{"type":"SubmitInput","x":"\\ud800"}': "unexpected end of hex escape at line 1 column 34",
            '{"\\udc00":1,"type":"GetStatus"}': "lone leading surrogate in hex escape at line 1 column 8",
            '{"type":"GetStatus","x":["\\ud800 "]}': "unexpected end of hex escape at line 1 column 33",
        }
        for line, text in cases.items():
            with self.subTest(line):
                with self.assertRaises(SerdeError) as caught:
                    wire.decode_request(line)
                self.assertEqual(str(caught.exception), text)

    def test_escaped_strings_decode_to_their_code_points(self) -> None:
        # read.rs: a leading surrogate followed by a trailing one is one code point.
        line = '{"type":"SubmitInput","input":"\\ud83d\\ude00 \\u00e9\\/\\"\\\\\\b\\f\\n\\r\\t é"}'
        self.assertEqual(wire.decode_request(line), {"type": "SubmitInput", "input": "\U0001F600 é/\"\\\b\f\n\r\t é"})

    def test_unit_variants_ignore_other_keys(self) -> None:
        self.assertEqual(wire.decode_request('{"extra":1,"type":"GetStatus"}'), {"type": "GetStatus"})

    def test_server_responses_encode_in_wire_key_order(self) -> None:
        by_variant = {case["variant"]: case for case in self.fixture["server_responses"]}
        built = {
            "ModelsList": wire.response_line("ModelsList", models={"opencode": ["big-pickle", "small-pickle"]}),
            "TaskStarted": wire.response_line("TaskStarted"),
            "TaskEvent": wire.response_line("TaskEvent", source="Developer", event_type="response",
                                            content="Wrote the test."),
            "TaskComplete": wire.response_line("TaskComplete", result="done"),
            "Status": wire.status(True, "Connected"),
            "Error": wire.error("authentication required"),
            "WakeResolved": wire.response_line("WakeResolved", wake_id="11111111-2222-4333-8444-555555555555"),
            "AgentResourcesList": wire.response_line("AgentResourcesList", work_dir="/workspace/demo",
                                                     prompts=[".agent/prompts/dev.md"],
                                                     rules=[".agent/rules/style.md"], workflows=[],
                                                     skills=[".agent/skills/review.md"]),
        }
        for variant, line in built.items():
            with self.subTest(variant):
                self.assertEqual(line, by_variant[variant]["line"])
        for variant in ("PendingWakesList", "AgentCardsList"):  # record order comes from the store
            line = by_variant[variant]["line"]
            self.assertEqual(wire.struct_json(json.loads(line)), line)


class Authorize(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture = load_fixture("wire", "tcp-auth.json")

    def test_recorded_decisions(self) -> None:
        for case in self.fixture["authorize_cases"]:
            with self.subTest(case):
                self.assertEqual(rejected(tcp_auth.authorize(case["expected"], case["presented"])), case["result"])

    def test_reasons_audit_and_lines(self) -> None:
        self.assertEqual(self.fixture["token_vault_key"], tcp_auth.TOKEN_VAULT_KEY)
        self.assertEqual([r["as_str"] for r in self.fixture["reject_reasons"]], list(tcp_auth.REJECT_REASONS))
        for reason in self.fixture["reject_reasons"]:
            self.assertEqual(tcp_auth.audit_process_json("203.0.113.7:40000", reason["as_str"]),
                             reason["audit_process_json"])
        rejection = self.fixture["rejection"]
        self.assertEqual((rejection["audit_operation"], rejection["audit_path"]),
                         (tcp_auth.AUDIT_OPERATION, tcp_auth.AUDIT_PATH))
        self.assertEqual(wire.error("authentication required"), rejection["response_line"])
        self.assertEqual(wire.status(True, "Authenticated"), self.fixture["success_response_line"])

    def test_unset_server_token_rejects_even_when_a_client_presents_one(self) -> None:
        # tcp_auth.rs unset_server_token_rejects_even_when_a_client_presents_one
        self.assertEqual(tcp_auth.authorize(None, "anything"), tcp_auth.NO_SERVER_TOKEN)
        self.assertEqual(tcp_auth.authorize("", "anything"), tcp_auth.NO_SERVER_TOKEN)

    def test_missing_presented_token_is_rejected(self) -> None:
        # tcp_auth.rs missing_presented_token_is_rejected
        self.assertEqual(tcp_auth.authorize("secret", None), tcp_auth.MISSING_PRESENTED)
        self.assertEqual(tcp_auth.authorize("secret", ""), tcp_auth.MISSING_PRESENTED)

    def test_mismatch_is_rejected_and_match_is_accepted(self) -> None:
        # tcp_auth.rs mismatch_is_rejected_and_match_is_accepted
        self.assertEqual(tcp_auth.authorize("secret", "wrong"), tcp_auth.MISMATCH)
        self.assertEqual(tcp_auth.authorize("secret", "secre"), tcp_auth.MISMATCH)
        self.assertIsNone(tcp_auth.authorize("secret", "secret"))

    def test_audit_json_has_peer_and_reason_but_no_token(self) -> None:
        # tcp_auth.rs audit_json_has_peer_and_reason_but_no_token
        text = tcp_auth.audit_process_json("10.0.0.8:5555", tcp_auth.MISMATCH)
        value = json.loads(text)
        self.assertEqual(value, {"peer": "10.0.0.8:5555", "reason": "mismatch"})
        self.assertNotIn("secret", text)

    def test_constant_time_eq_accepts_equal_slices_only(self) -> None:
        # tcp_auth.rs constant_time_eq_accepts_equal_slices_only
        self.assertTrue(tcp_auth.constant_time_eq(b"ab", b"ab"))
        self.assertFalse(tcp_auth.constant_time_eq(b"ab", b"ac"))
        self.assertFalse(tcp_auth.constant_time_eq(b"ab", b"abc"))
        self.assertFalse(tcp_auth.constant_time_eq(b"", b"a"))
        self.assertTrue(tcp_auth.constant_time_eq(b"", b""))


@needs_worker  # the vault case writes the file vault through the keyring worker
class TokenResolution(SecretEnv):
    def test_vault_wins_over_env_and_blank_counts_as_unset(self) -> None:
        fixture = load_fixture("wire", "tcp-auth.json")
        key = tcp_auth.TOKEN_VAULT_KEY

        def probe(state: str) -> dict:
            value = secret.resolve(key)
            expected = value.expose() if value is not None else None
            return {"state": state, "source": secret.resolved_source(key),
                    "presented_env_token": rejected(tcp_auth.authorize(expected, "env-token")),
                    "presented_vault_token": rejected(tcp_auth.authorize(expected, "vault-token"))}

        got = [probe("nothing set")]
        os.environ[key] = ""
        got.append(probe("env var set to empty string"))
        os.environ[key] = "env-token"
        got.append(probe("env var only"))
        secret.set_secret(key, "vault-token")
        got.append(probe("vault entry and env var"))
        secret.clear_secret(key)
        got.append(probe("vault entry cleared, env var remains"))
        self.assertEqual(to_compact(got), to_compact(fixture["token_resolution"]))


if __name__ == "__main__":
    unittest.main()
