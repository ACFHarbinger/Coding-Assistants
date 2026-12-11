"""The live quota adapters, driven through a fake transport, a fake process runner, a fake
secret lookup and a temp home. Every reply is a recorded or contract-shaped body; nothing reaches
the network, a real process or a real home file."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
import urllib.parse
from pathlib import Path

from src.agents.providers import quotas
from src.agents.providers.deps import Deps, HttpRequest, HttpResponse, Ran, TransportError
from src.agents.providers.model import METERED_PROBE_DISABLED_DETAIL
from src.agents.providers.quota import codex, deepseek, gemini, grok, kimi, mistral, muse, opencode
from src.agents.providers.quota import claude, cursor

NOW = 1_790_000_000


class FakeTransport:
    """Answers by URL prefix; records every request."""

    def __init__(self, replies: dict[str, object]) -> None:
        self.replies = replies
        self.requests: list[HttpRequest] = []

    def __call__(self, request: HttpRequest) -> HttpResponse:
        self.requests.append(request)
        for prefix, reply in self.replies.items():
            if request.url.startswith(prefix):
                if isinstance(reply, Exception):
                    raise reply
                status, body = reply  # type: ignore[misc]
                raw = body if isinstance(body, bytes) else json.dumps(body).encode()
                return HttpResponse(status, raw)
        raise AssertionError(f"unexpected request {request.method} {request.url}")


class FakeRunner:
    def __init__(self, ran: Ran | None = None, error: OSError | None = None) -> None:
        self.ran, self.error, self.calls = ran, error, []

    def __call__(self, argv, **kwargs):  # noqa: ANN001, ANN204
        self.calls.append((list(argv), kwargs))
        if self.error is not None:
            raise self.error
        return self.ran


class LiveCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.secrets: dict[str, str] = {}

    def deps(self, transport=None, run=None, metered: bool = True) -> Deps:  # noqa: ANN001
        changes: dict = {"secret": self.secrets.get, "clock": lambda: float(NOW),
                         "allow_metered": lambda: metered}
        if transport is not None:
            changes["transport"] = transport
        if run is not None:
            changes["run"] = run
        return Deps.offline(self.home, **changes)

    def write(self, rel: str, content: object) -> Path:
        path = self.home / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        return path


class ClaudeTest(LiveCase):
    def test_usage_windows_and_the_bearer(self) -> None:
        self.write(".claude/.credentials.json",
                   {"claudeAiOauth": {"accessToken": "tok", "expiresAt": (NOW + 60) * 1000}})
        transport = FakeTransport({claude.USAGE_URL: (200, {
            "five_hour": {"utilization": 12.5, "resets_at": "2026-09-21T10:00:00Z"},
            "seven_day": {"utilization": 40.0, "resets_at": None},
            "extra_usage": {"utilization": 100.4}})})
        out = claude.claude_quota(self.deps(transport))
        self.assertEqual([(w["label"], w["used_percent"], w["remaining_percent"]) for w in out["windows"]],
                         [("Session", 13, 88), ("Weekly (all models)", 40, 60), ("Usage credits", 100, 0)])
        self.assertEqual(out["windows"][2]["resets_at"], claude.next_month_first_utc(NOW))
        self.assertEqual(transport.requests[0].headers["Authorization"], "Bearer tok")

    def test_expired_missing_and_refused(self) -> None:
        self.assertIn("no ~/.claude/.credentials.json", claude.claude_quota(self.deps())["detail"])
        self.write(".claude/.credentials.json", {"claudeAiOauth": {"accessToken": "t", "expiresAt": 1}})
        self.assertIn("expired", claude.claude_quota(self.deps())["detail"])
        self.write(".claude/.credentials.json", {"claudeAiOauth": {"accessToken": "t", "expiresAt": NOW * 2000}})
        out = claude.claude_quota(self.deps(FakeTransport({claude.USAGE_URL: (401, b"")})))
        self.assertEqual(out["detail"], "Claude usage endpoint returned 401 Unauthorized")


class CodexTest(LiveCase):
    def test_reply_two_is_read(self) -> None:
        reply = {"id": 2, "result": {"rateLimits": {
            "primary": {"usedPercent": 30, "resetsAt": 1790001000, "windowDurationMins": 300},
            "secondary": {"usedPercent": 120}}}}
        run = FakeRunner(Ran(['{"id":1,"result":{}}', "noise", json.dumps(reply)], None, "", False))
        out = codex.codex_quota(self.deps(run=run))
        self.assertEqual([(w["label"], w["used_percent"], w["remaining_percent"], w["window_minutes"])
                          for w in out["windows"]], [("Primary", 30, 70, 300), ("Secondary", 100, 0, None)])
        argv, kwargs = run.calls[0]
        self.assertEqual(argv, codex.ARGV)
        self.assertEqual([json.loads(line)["method"] for line in kwargs["stdin_lines"]],
                         ["initialize", "initialized", "account/rateLimits/read"])
        self.assertTrue(kwargs["stop"](json.dumps(reply)))
        self.assertFalse(kwargs["stop"]('{"id":2.0}'))

    def test_errors(self) -> None:
        self.assertEqual(codex.codex_quota(self.deps())["detail"],
                         "codex unavailable: No such file or directory (os error 2)")
        out = codex.codex_quota(self.deps(run=FakeRunner(Ran([], None, "", True))))
        self.assertEqual(out["detail"], "codex app-server did not answer the rate-limit query within 10s")
        run = FakeRunner(Ran(['{"id":2,"error":{"message":"no"}}'], None, "", False))
        self.assertEqual(codex.codex_quota(self.deps(run=run))["detail"],
                         'Codex quota query failed: {"message":"no"}')


class MeteredTest(LiveCase):
    def test_metered_probes_off_spend_nothing(self) -> None:
        run, transport = FakeRunner(error=AssertionError("ran")), FakeTransport({})
        deps = self.deps(transport, run, metered=False)
        for out in (gemini.gemini_quota(deps, False), opencode.opencode_quota(deps, False),
                    muse.muse_quota(deps, False)):
            self.assertEqual(out["detail"], METERED_PROBE_DISABLED_DETAIL)
        self.assertEqual((run.calls, transport.requests), ([], []))
        rows = {q["agent_id"]: q for q in quotas.all_quotas(self.deps(FakeTransport({}), metered=False))}
        self.assertEqual(rows["gemini"]["detail"], METERED_PROBE_DISABLED_DETAIL)

    def test_gemini_and_opencode_read_their_runner_output(self) -> None:
        run = FakeRunner(Ran(["Gemini Models\tWeekly Limit Remaining\t76%\t2026-08-21T04:37:35Z"], 0, "", False))
        out = gemini.gemini_quota(self.deps(run=run), True)
        self.assertEqual(out["windows"][0]["used_percent"], 24)
        self.assertEqual(run.calls[0][1]["cwd"], str(self.home))
        run = FakeRunner(Ran(["- Rolling: 10% (resets in 1h)", "- Weekly: 20%"], 0, "", False))
        out = opencode.opencode_quota(self.deps(run=run), True)
        self.assertEqual([(w["used_percent"], w["resets_at"]) for w in out["windows"]],
                         [(10, NOW + 3600), (20, None)])
        out = opencode.opencode_quota(self.deps(run=FakeRunner(Ran(["sorry, no idea"], 0, "", False))), True)
        self.assertEqual(out["detail"], 'opencode ran /ogc-usage but no quota rows could be read from its '
                                        'reply (got: "sorry, no idea")')

    def test_muse_streams_one_probe(self) -> None:
        self.write(".config/muse/auth.json", {"providers": {"meta": {"api_key": "k"}}})
        stream = ('data: {"type":"response.subscription_usage","subscription":'
                  '{"weekly":{"used_percent":35,"resets_at":1789344000}}}\n').encode()
        transport = FakeTransport({"https://api.meta.ai/v1/responses": (200, stream)})
        out = muse.muse_quota(self.deps(transport), True)
        self.assertEqual(out["windows"][0]["label"], "Weekly limit")
        self.assertEqual(json.loads(transport.requests[0].body)["max_output_tokens"], 16)


class KeyedApiTest(LiveCase):
    def test_deepseek(self) -> None:
        self.assertEqual(deepseek.deepseek_quota(self.deps())["detail"], deepseek.MISSING_KEY)
        self.secrets["DEEPSEEK_API_KEY"] = "sk"
        body = {"is_available": True, "balance_infos": [
            {"currency": "USD", "total_balance": "12.34", "granted_balance": "5.00", "topped_up_balance": "7.34"}]}
        out = deepseek.deepseek_quota(self.deps(FakeTransport({deepseek.BALANCE_URL: (200, body)})))
        self.assertEqual(out["balance"], "Balance $12.34 USD — granted $5.00 + topped-up $7.34")
        self.assertEqual(out["balance_info"], {"currency": "USD", "total": 12.34, "kind": "balance",
                                               "granted": 5.0, "topped_up": 7.34, "paid": 7.34, "gift": 5.0})
        for bad in ("", "not-a-number", "NaN", "inf", "-1.00"):
            body["balance_infos"][0]["total_balance"] = bad
            out = deepseek.deepseek_quota(self.deps(FakeTransport({deepseek.BALANCE_URL: (200, body)})))
            self.assertEqual(out["status"], "unavailable", bad)
        out = deepseek.deepseek_quota(self.deps(FakeTransport({deepseek.BALANCE_URL: TransportError("down")})))
        self.assertEqual(out["detail"], "DeepSeek balance request failed: down")

    def test_mistral_admin_budget_beside_local_usage(self) -> None:
        self.secrets["MISTRAL_ADMIN_API_KEY"] = "adm"
        transport = FakeTransport({
            f"{mistral.ADMIN_BASE}/usage": (200, {"currency": "USD", "usage": {"vibe_usage": 5.0}}),
            f"{mistral.ADMIN_BASE}/spend-limit": (200, {"amount": 20}),
        })
        self.write(".vibe/logs/session/s1/meta.json", {"stats": {"session_prompt_tokens": 7}})
        out = quotas.mistral_quota(self.deps(transport))
        self.assertEqual((out["status"], out["windows"][0]["used_percent"], out["local_usage"]["prompt_tokens"]),
                         ("ok", 25, 7))
        self.assertEqual(transport.requests[0].headers["x-api-key"], "adm")
        out = quotas.mistral_quota(self.deps(FakeTransport({mistral.ADMIN_BASE: (403, b"")})))
        self.assertTrue(out["detail"].startswith("Locally recorded Vibe session usage. Mistral Admin API "
                                                 "rejected the admin key (HTTP 403 Forbidden)"))

    def test_cursor_and_grok_tokens_from_files(self) -> None:
        self.write(".config/cursor/auth.json", {"accessToken": "cur"})
        transport = FakeTransport({cursor.USAGE_URL: (200, {"planUsage": {"totalPercentUsed": 50}})})
        out = cursor.cursor_quota(self.deps(transport))
        self.assertEqual(out["windows"][0]["used_percent"], 50)
        self.assertEqual(transport.requests[0].headers["Authorization"], "Bearer cur")
        self.write(".grok/auth.json", {"https://accounts.x.ai/sign-in": {"key": "g" * 20}})
        transport = FakeTransport({grok.URLS[0]: (500, b""), grok.URLS[1]: (200, {"creditUsagePercent": 10})})
        out = grok.grok_quota(self.deps(transport))
        self.assertEqual((out["status"], out["windows"][0]["label"]), ("ok", "Weekly"))
        self.assertEqual(len(transport.requests), 2)


class KimiAuthTest(LiveCase):
    def test_expired_token_is_refreshed_and_saved(self) -> None:
        cred = self.write(".kimi-code/credentials/kimi-code.json",
                          {"access_token": "old", "refresh_token": "r1", "expires_at": NOW - 5})
        usages = {"usages": {"limit_5h": {"used_ratio": 0.5, "reset_time": "2026-10-23T17:53:26Z"}}}
        transport = FakeTransport({
            "https://auth.kimi.ai/api/oauth/token": (200, {"access_token": "new", "refresh_token": "r2",
                                                           "expires_in": 600}),
            "https://api.kimi.ai/coding/v1/usages": (200, usages),
        })
        out = quotas.kimi_quota(self.deps(transport))
        self.assertEqual((out["status"], out["windows"][0]["used_percent"]), ("ok", 50))
        refresh, read = transport.requests
        self.assertEqual(urllib.parse.parse_qs(refresh.body.decode())["refresh_token"], ["r1"])
        self.assertEqual(read.headers["Authorization"], "Bearer new")
        saved = json.loads(cred.read_text())
        self.assertEqual((saved["access_token"], saved["refresh_token"], saved["expires_at"]),
                         ("new", "r2", NOW + 600))
        self.assertEqual(os.stat(cred).st_mode & 0o777, 0o600)

    def test_no_login_falls_back_to_local_usage(self) -> None:
        out = quotas.kimi_quota(self.deps(FakeTransport({})))
        self.assertEqual(out["status"], "unavailable")
        self.assertTrue(out["detail"].startswith("Not logged in to Kimi Code"))
        self.assertTrue(out["detail"].endswith("run `kimi` once (or `kimi login` if unauthenticated)."))

    def test_api_key_from_config_and_both_regions_on_failure(self) -> None:
        self.write(".kimi-code/config.toml", '[providers."managed:kimi-code"]\napi_key = "sk-k"\n')
        transport = FakeTransport({"https://api.kimi.ai/": (404, b""), "https://api.kimi.com/": (500, b"")})
        with self.assertRaises(kimi.KimiError) as caught:
            kimi.kimi_managed_budget(self.deps(transport))
        self.assertEqual(str(caught.exception),
                         "Kimi /usages endpoint returned HTTP 500 Internal Server Error")
        self.assertEqual([r.headers["Authorization"] for r in transport.requests], ["Bearer sk-k"] * 2)


class ProbeAliasTest(LiveCase):
    def test_aliases_and_local_runtimes(self) -> None:
        deps = self.deps(FakeTransport({}))
        self.assertEqual(quotas.probe_agent_quota(deps, "vibe")["agent_id"], "mistral")
        self.assertEqual(quotas.probe_agent_quota(deps, "hermes-agent")["agent_id"], "hermes")
        self.assertEqual(quotas.probe_agent_quota(deps, "codex")["agent_id"], "chat")
        self.assertEqual(quotas.probe_agent_quota(deps, "ollama")["detail"],
                         "Local Ollama server offline or unmetered local execution")
        unknown = quotas.probe_agent_quota(deps, "zz")
        self.assertEqual((unknown["provider"], unknown["harness_title"]), ("unknown", "zz"))


if __name__ == "__main__":
    unittest.main()
