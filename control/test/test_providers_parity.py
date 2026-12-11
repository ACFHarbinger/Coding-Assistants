"""Edge cases where the port once differed from Rust (verifier fix round 1): spend recorders drop
store errors, the JSON loader refuses lone surrogates as serde_json does, DeepSeek keeps a
negative-zero balance, Claude and Grok follow redirects as reqwest's default policy does, the Kimi
token write-back survives a failed chmod, and a quota refresh writes its snapshot under
``deps.data_root()``. Everything runs against temp dirs and a server on 127.0.0.1, port 0."""

from __future__ import annotations

import http.server
import json
import math
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from test_providers_live import NOW, FakeTransport, LiveCase
from src.agents.providers import quotas, usage_store
from src.agents.providers import values as v
from src.agents.providers.deps import HttpRequest, HttpResponse, TransportError, http_transport
from src.agents.providers.quota import claude, deepseek, grok, kimi
from src.agents.providers.spend import hermes, qwen
from src.agents.providers.spend.claude import claude_recent_assistant_turns
from src.agents.providers.spend.turns import HarnessTurnUsage, file_stem, record_harness_turn_usage
from src.agents.store import StoreError, audit, open_hub


def _usage_rows(hub) -> list[dict]:  # noqa: ANN001
    return [e for e in audit.list_audit_events(hub.conn) if e["operation"] == "provider.usage"]


class SpendErrorsDroppedTest(unittest.TestCase):
    """``let _ = recorded;`` in harness/spend.rs and harness/hermes_spend.rs."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "hub"
        patcher = mock.patch.dict(os.environ, {"CA_HOME": str(self.data)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def lock_for_sync(self, hub) -> None:  # noqa: ANN001
        lock = Path(hub.data_dir) / "sync" / "lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text(json.dumps({"pid": os.getpid(), "started_at": "2026-01-01T00:00:00Z",
                                    "action": "backup"}), encoding="utf-8")

    def test_a_sync_locked_hub_is_not_an_error(self) -> None:
        turn = HarnessTurnUsage("claude", "claude", "hi", None, 1, 2, None, "s:m")
        with open_hub() as hub:
            self.lock_for_sync(hub)
            self.assertIsNone(record_harness_turn_usage(hub, "h", turn))
            self.assertIsNone(record_harness_turn_usage(hub, "h", HarnessTurnUsage("claude", "claude", "", None, 1)))
            reports = self.root / "hermes"
            reports.mkdir()
            (reports / "s1.json").write_text('{"session_id":"s1","input_tokens":3}', encoding="utf-8")
            hermes.record_hermes_session_usage(hub, "h", reports, "s1")
            self.assertEqual(_usage_rows(hub), [])

    def test_an_unencodable_turn_is_dropped_and_the_hub_still_writes(self) -> None:
        with open_hub() as hub:
            self.assertIsNone(record_harness_turn_usage(
                hub, "h", HarnessTurnUsage("claude", "claude", "", "\ud800", 1, None, None, "s:x")))
            self.assertIsNotNone(record_harness_turn_usage(
                hub, "h", HarnessTurnUsage("claude", "claude", "", "m", 1, None, None, "s:y")))
            rows = _usage_rows(hub)
            self.assertEqual([json.loads(r["process_json"])["model"] for r in rows], ["m"])
            self.assertFalse(hub.conn.in_transaction)

    def test_non_utf8_file_names_read_as_rust_to_str(self) -> None:
        name = os.fsdecode(b"r\xff")  # not UTF-8: a surrogate escape in Python
        self.assertIsNone(file_stem(Path(f"/x/{name}.jsonl")))
        self.assertEqual(file_stem(Path("/x/abc.jsonl")), "abc")
        reports = self.root / "hermes"
        reports.mkdir()
        try:
            (reports / f"{name}.json").write_text('{"session_id":"s1","input_tokens":3}', encoding="utf-8")
        except (OSError, UnicodeEncodeError):
            self.skipTest("this file system refuses non-UTF-8 names")
        [report] = hermes.hermes_usage_turns(reports, "s1")
        self.assertTrue(report.turn.usage_key.startswith("s1:unknown:"))
        with open_hub() as hub:
            hermes.record_hermes_session_usage(hub, "h", reports, "s1")
            self.assertEqual(len(_usage_rows(hub)), 1)

    def test_a_failed_turn_does_not_stop_the_next(self) -> None:
        turns = [HarnessTurnUsage("qwen", "qwen", "", None, 1, None, None, "s:a"),
                 HarnessTurnUsage("qwen", "qwen", "", None, 2, None, None, "s:b")]
        real = usage_store.record_provider_usage_once
        calls = []

        def flaky(hub, usage, key):  # noqa: ANN001, ANN202
            calls.append(key)
            if key == "s:a":
                raise StoreError("io", "disk full")
            return real(hub, usage, key)

        with open_hub() as hub, mock.patch.object(qwen, "session_turns", return_value=turns), \
                mock.patch.object(usage_store, "record_provider_usage_once", flaky):
            qwen.record_qwen_session_usage(hub, self.root / "unused.jsonl", "s", "h")
            rows = _usage_rows(hub)
        self.assertEqual(calls, ["s:a", "s:b"])
        self.assertEqual([json.loads(r["process_json"])["prompt_tokens"] for r in rows], [2])

    def test_hermes_goes_on_after_a_failed_report(self) -> None:
        reports = self.root / "hermes"
        reports.mkdir()
        (reports / "a.json").write_text('{"session_id":"s1","input_tokens":3}', encoding="utf-8")
        (reports / "b.json").write_text('{"session_id":"s1","input_tokens":4}', encoding="utf-8")
        real = usage_store.record_provider_usage_once
        seen = []

        def flaky(hub, usage, key):  # noqa: ANN001, ANN202
            seen.append(usage.prompt_tokens)
            if usage.prompt_tokens == 3:
                raise OSError("unreadable")
            return real(hub, usage, key)

        with open_hub() as hub, mock.patch.object(usage_store, "record_provider_usage_once", flaky):
            hermes.record_hermes_session_usage(hub, "h", reports, "s1")
            rows = _usage_rows(hub)
        self.assertEqual(seen, [3, 4])
        self.assertEqual([json.loads(r["process_json"])["prompt_tokens"] for r in rows], [4])


class LoneSurrogateTest(unittest.TestCase):
    def test_serde_json_refuses_lone_surrogates(self) -> None:
        for text in ('"\\ud800"', '"\\udc00"', '{"\\ud800":1}', '["\\ud83d\\u0041"]', '{"a":["x","\\udfff"]}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                v.loads(text)
        with self.assertRaises(ValueError):
            v.loads_bytes(b'{"model":"\\ud800"}')

    def test_pairs_and_escaped_backslashes_still_parse(self) -> None:
        self.assertEqual(v.loads('"\\ud83d\\ude00"'), "\U0001f600")
        self.assertEqual(v.loads('"\\\\ud800"'), "\\ud800")  # a backslash, then plain text
        self.assertEqual(v.loads('{"a":"\\u00e9"}'), {"a": "é"})

    def test_a_claude_line_with_a_lone_surrogate_is_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.jsonl"
            bad = '{"type":"assistant","message":{"id":"m","model":"\\ud800","content":[],"usage":{"input_tokens":3}}}'
            good = '{"type":"assistant","message":{"id":"n","model":"x","content":[],"usage":{"input_tokens":4}}}'
            path.write_text(bad + "\n" + good + "\n", encoding="utf-8")
            turns = claude_recent_assistant_turns(path, 10)
        self.assertEqual([(t.model, t.prompt_tokens) for t in turns], [("x", 4)])


class DeepSeekNegativeZeroTest(unittest.TestCase):
    def test_minus_zero_total_is_kept(self) -> None:
        out = deepseek.deepseek_quota_from_body(
            {"balance_infos": [{"currency": "USD", "total_balance": "-0"}]}, 0)
        total = out["balance_info"]["total"]
        self.assertEqual((total, math.copysign(1.0, total)), (0.0, -1.0))
        self.assertIn('"total":-0.0', v.to_text(out["balance_info"]))


class _RedirectHandler(http.server.BaseHTTPRequestHandler):
    other_base = ""

    def log_message(self, *args: object) -> None:
        pass

    def do_GET(self) -> None:  # noqa: N802
        if self.path.startswith("/hop/"):
            left = int(self.path.rsplit("/", 1)[1])
            target = "/echo" if left <= 1 else f"/hop/{left - 1}"
            self._redirect(target)
            return
        if self.path == "/cross":
            self._redirect(f"{self.other_base}/echo")
            return
        body = json.dumps({"auth": self.headers.get("Authorization"),
                           "token": self.headers.get("X-XAI-Token-Auth")}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _redirect(self, location: str) -> None:
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()


class RedirectPolicyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.servers = []
        for _ in range(2):
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _RedirectHandler)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            self.servers.append(server)
        self.base, self.other = (f"http://127.0.0.1:{s.server_address[1]}" for s in self.servers)
        _RedirectHandler.other_base = self.other

    def get(self, path: str, follow: bool) -> HttpResponse:
        return http_transport(HttpRequest("GET", f"{self.base}{path}", {
            "Authorization": "Bearer t", "X-XAI-Token-Auth": "xai-grok-cli"}, None, 5, follow_redirects=follow))

    def test_followed_up_to_ten_hops_with_the_bearer(self) -> None:
        self.assertEqual(self.get("/hop/10", True).json(), {"auth": "Bearer t", "token": "xai-grok-cli"})
        with self.assertRaises(TransportError) as caught:
            self.get("/hop/11", True)
        self.assertTrue(str(caught.exception).startswith("error following redirect for url ("))

    def test_cross_origin_drops_the_credential(self) -> None:
        self.assertEqual(self.get("/cross", True).json(), {"auth": None, "token": "xai-grok-cli"})

    def test_policy_none_is_the_default(self) -> None:
        self.assertEqual(self.get("/hop/1", False).status, 302)

    def test_which_adapters_follow(self) -> None:
        self.assertFalse(HttpRequest("GET", "u", {}).follow_redirects)


class AdapterRedirectFlagTest(LiveCase):
    def test_claude_and_grok_follow_deepseek_does_not(self) -> None:
        self.write(".claude/.credentials.json",
                   {"claudeAiOauth": {"accessToken": "tok", "expiresAt": (NOW + 60) * 1000}})
        transport = FakeTransport({claude.USAGE_URL: (200, {})})
        claude.claude_quota(self.deps(transport))
        self.write(".grok/auth.json", {"https://accounts.x.ai/sign-in": {"key": "g" * 20}})
        transport_g = FakeTransport({grok.URLS[0]: (200, {"creditUsagePercent": 10})})
        grok.grok_quota(self.deps(transport_g))
        self.secrets["DEEPSEEK_API_KEY"] = "sk"
        transport_d = FakeTransport({deepseek.BALANCE_URL: (200, {"balance_infos": []})})
        deepseek.deepseek_quota(self.deps(transport_d))
        self.assertEqual([r.follow_redirects for r in transport.requests + transport_g.requests[:1]],
                         [True, True])
        self.assertEqual([r.follow_redirects for r in transport_d.requests], [False])


class KimiChmodTest(unittest.TestCase):
    def test_a_failed_chmod_still_renames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "kimi-code.json"
            path.write_text('{"access_token":"old"}', encoding="utf-8")
            token = kimi.KimiStoredToken("new", "r", NOW, "", "Bearer", 600)
            with mock.patch.object(kimi.os, "chmod", side_effect=PermissionError("no")):
                kimi.save_refreshed_token(path, token)
            self.assertEqual(json.loads(path.read_text())["access_token"], "new")
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["kimi-code.json"])


class RefreshDataRootTest(LiveCase):
    def test_snapshot_goes_to_the_deps_data_root(self) -> None:
        self.secrets["DEEPSEEK_API_KEY"] = "sk"
        data = self.home / "elsewhere"
        transport = FakeTransport({deepseek.BALANCE_URL: (200, {"balance_infos": [
            {"currency": "USD", "total_balance": "5.00"}]})})
        with mock.patch.dict(os.environ, {"CA_HOME": str(self.home / "not-this")}):
            quotas.refresh_quota(self.deps(transport).with_(data_root=lambda: data), "deepseek")
        with open_hub(data) as hub:
            rows = [e for e in audit.list_audit_events(hub.conn) if e["operation"] == "quota.snapshot"]
        self.assertEqual(json.loads(rows[0]["process_json"])["balance"], 5.0)
        self.assertFalse((self.home / "not-this").exists())


if __name__ == "__main__":
    unittest.main()
