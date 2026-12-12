"""``llm.http.gateway`` (OpenRouter), ``llm.http.grok_bot``, ``llm.http`` (``mod.rs``), the two
gateway turns and ``llm.events``: the Rust tests of ``http/gateway_tests.rs``,
``http/grok_bot.rs`` and ``http/mod.rs``, then fallback chains, rate limits, usage rows and the events a turn publishes."""

from __future__ import annotations

import json
import os
import threading
import time

from src.agents import events
from src.agents.llm import events as llm_events
from src.agents.llm import grok_bot_turn, openrouter_turn
from src.agents.llm.http import (
    GROK_BOT_DEFAULT_BASE,
    GROK_BOT_DEFAULT_MODEL,
    LM_STUDIO_DEFAULT_BASE,
    http_catalog_models,
    is_direct_http_provider,
    is_grok_bot_provider,
    is_lm_studio_provider,
    is_openai_provider,
    is_openrouter_provider,
    openai_is_authenticated,
    openai_unavailable_unauthenticated,
)
from src.agents.llm.http import grok_bot
from src.agents.llm.http.complete import ChatResult, TokenUsage
from src.agents.llm.http.error import DirectHttpError
from src.agents.llm.http.gateway import (
    APP_REFERER,
    APP_TITLE,
    OPENROUTER_DEFAULT_MODEL,
    chat_with_fallback,
    openrouter_chat_to,
    openrouter_chat_url,
    openrouter_is_authenticated,
    split_fallback_models,
    usage_from_openrouter_json,
)
from src.agents.store import open_hub
from test_llm_support import DANGEROUS, OFFLINE, LlmEnv, charset_response, chunk, json_response, sse_response

KEY = "presence-flag-not-a-secret"
OK_JSON = ('{"id":"gen-1","object":"chat.completion","created":1,"model":"openai/gpt-4o-mini","choices":'
           '[{"index":0,"message":{"role":"assistant","content":"via openrouter"},"finish_reason":"stop"}],'
           '"usage":{"prompt_tokens":3,"completion_tokens":4,"total_tokens":7,"cost":0.0015}}')
OVERLOADED = '{"error":{"message":"model overloaded","type":"server_error"}}'


def usage_rows() -> list[dict]:
    with open_hub() as hub:
        rows = hub.conn.execute("SELECT process_json FROM audit_events WHERE operation = 'provider.usage'"
                                " ORDER BY rowid").fetchall()
    return [json.loads(row[0]) for row in rows]


class GatewayTest(LlmEnv):
    def test_split_fallback_models_drops_empties_and_defaults(self) -> None:
        # gateway_tests.rs split_fallback_models_drops_empties_and_defaults
        self.assertEqual(split_fallback_models("openai/gpt-4o, anthropic/claude-3.5-sonnet"),
                         ["openai/gpt-4o", "anthropic/claude-3.5-sonnet"])
        self.assertEqual(split_fallback_models("  ,  "), [OPENROUTER_DEFAULT_MODEL])
        self.assertEqual(split_fallback_models(""), [OPENROUTER_DEFAULT_MODEL])

    def test_usage_from_openrouter_json_reads_tokens_and_cost(self) -> None:
        # gateway_tests.rs usage_from_openrouter_json_reads_tokens_and_cost
        tokens, cost = usage_from_openrouter_json(
            {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30, "cost": 0.0025})
        self.assertEqual((tokens.prompt_tokens, tokens.completion_tokens, tokens.total_tokens), (10, 20, 30))
        self.assertEqual(cost, 0.0025)
        self.assertIsNone(usage_from_openrouter_json({"prompt_tokens": 1}))
        # total defaults to a saturating sum; `as u32` wraps wider values; cost is optional.
        tokens, cost = usage_from_openrouter_json({"prompt_tokens": 2**32 + 1, "completion_tokens": 2})
        self.assertEqual((tokens.prompt_tokens, tokens.total_tokens, cost), (1, 3, None))
        self.assertIsNone(usage_from_openrouter_json({"prompt_tokens": -1, "completion_tokens": 2}))

    def test_openrouter_provider_and_auth_are_presence_only(self) -> None:
        # gateway_tests.rs openrouter_provider_and_auth_are_presence_only
        self.assertTrue(is_openrouter_provider("openrouter"))
        self.assertTrue(is_openrouter_provider(" openrouter "))
        self.assertFalse(is_openrouter_provider("openai"))
        self.assertFalse(openrouter_is_authenticated(None))
        self.assertFalse(openrouter_is_authenticated("  "))
        self.assertTrue(openrouter_is_authenticated(KEY))

    def test_openrouter_chat_reads_content_usage_and_cost(self) -> None:
        # gateway_tests.rs openrouter_chat_reads_content_usage_and_cost
        server = self.serve([json_response("200 OK", OK_JSON)])
        result = openrouter_chat_to(openrouter_chat_url(server.base + "/v1"), KEY, "openai/gpt-4o-mini",
                                    DANGEROUS, 5)
        self.assertEqual(result.text, "via openrouter")
        self.assertEqual(result.usage.total_tokens, 7)
        self.assertEqual(result.cost, 0.0015)
        self.assertEqual(result.model, "openai/gpt-4o-mini")

    def test_fallback_chain_skips_a_retryable_model(self) -> None:
        # gateway_tests.rs fallback_chain_skips_a_retryable_model
        server = self.serve([json_response("503 Service Unavailable", OVERLOADED), json_response("200 OK", OK_JSON)])
        result = chat_with_fallback(server.base + "/v1", KEY, ["openai/gpt-4o", "openai/gpt-4o-mini"], "hi", 5, None)
        self.assertEqual(result.text, "via openrouter")
        self.assertEqual([r.json()["model"] for r in server.requests], ["openai/gpt-4o", "openai/gpt-4o-mini"])
        self.assertEqual(result.model, "openai/gpt-4o-mini")

    def test_fallback_chain_stops_on_cancel(self) -> None:
        # gateway_tests.rs fallback_chain_stops_on_cancel
        token = threading.Event()
        token.set()
        with self.assertRaises(DirectHttpError) as ctx:
            chat_with_fallback(OFFLINE + "/v1", KEY, ["openai/gpt-4o"], "hi", 5, token)
        self.assertEqual(ctx.exception.code(), "cancelled")

    def test_fallback_chain_refuses_a_bare_string(self) -> None:
        # Rust takes &[String]; a str here would be tried one character at a time.
        server = self.serve([])
        with self.assertRaises(TypeError):
            chat_with_fallback(server.base + "/v1", KEY, "openai/gpt-4o", "hi", 5, None)  # type: ignore[arg-type]
        self.assertEqual(server.requests, [])

    def test_openrouter_offline_host_fails_fast(self) -> None:
        # gateway_tests.rs openrouter_offline_host_fails_fast
        with self.assertRaises(DirectHttpError) as ctx:
            openrouter_chat_to(OFFLINE + "/chat/completions", KEY, "openai/gpt-4o-mini", "hi", 5)
        self.assertEqual(ctx.exception.code(), "transport")

    def test_openrouter_request_keeps_prompt_as_json_data(self) -> None:
        # gateway_tests.rs openrouter_request_keeps_prompt_as_json_data
        server = self.serve([json_response("200 OK", OK_JSON)])
        openrouter_chat_to(openrouter_chat_url(server.base + "/v1"), KEY, "openai/gpt-4o-mini", DANGEROUS, 5)
        seen = server.requests[0]
        self.assertEqual(seen.json(), {"model": "openai/gpt-4o-mini",
                                       "messages": [{"role": "user", "content": DANGEROUS}], "stream": False})
        head = seen.head.lower()
        self.assertIn("http-referer: " + APP_REFERER.lower(), head)
        self.assertIn("x-title: " + APP_TITLE.lower(), head)
        self.assertIn(f"authorization: bearer {KEY}", head)

    def test_rate_limit_moves_to_the_next_model_and_the_last_error_wins(self) -> None:
        limited = json_response("429 Too Many Requests",
                                {"error": {"message": "Rate limit exceeded: free-models-per-min", "code": 429}})
        server = self.serve([limited, json_response("402 Payment Required", "Insufficient credits")])
        with self.assertRaises(DirectHttpError) as ctx:
            chat_with_fallback(server.base, KEY, ["a/one", "b/two"], "hi", 5, None)
        self.assertEqual(str(ctx.exception), "OpenAI-compatible API error: Insufficient credits")
        self.assertEqual(len(server.requests), 2)

    def test_error_message_comes_from_error_message(self) -> None:
        server = self.serve([json_response("400 Bad Request", {"error": {"message": "bad model", "code": 400}})])
        with self.assertRaises(DirectHttpError) as ctx:
            openrouter_chat_to(server.base + "/v1/chat/completions", KEY, "x", "hi", 5)
        self.assertEqual(str(ctx.exception), "OpenAI-compatible API error: bad model")

    def test_reply_without_text_or_json_is_invalid_and_retryable(self) -> None:
        server = self.serve([json_response("200 OK", "not json"),
                             json_response("200 OK", {"choices": [{"message": {"content": ""}}]}),
                             json_response("200 OK", OK_JSON)])
        result = chat_with_fallback(server.base, KEY, ["a", "b", "c"], "hi", 5, None)
        self.assertEqual(result.text, "via openrouter")
        server = self.serve([json_response("200 OK", {"choices": []})])
        with self.assertRaises(DirectHttpError) as ctx:
            chat_with_fallback(server.base, KEY, ["a"], "hi", 5, None)
        self.assertEqual(str(ctx.exception), "OpenAI-compatible response was invalid (response had no "
                                             "choices[0].message.content text)")

    def test_timeout_is_retryable_in_the_chain(self) -> None:
        server = self.serve([self.hang_reply(), json_response("200 OK", OK_JSON)])
        result = chat_with_fallback(server.base, KEY, ["slow", "fast"], "hi", 0.3, None)
        self.assertEqual(result.text, "via openrouter")

    def test_body_with_a_bom_reads_as_reqwest_text(self) -> None:
        # gateway.rs reads response.text(), which sniffs and drops a BOM.
        server = self.serve([json_response("200 OK", "\ufeff" + OK_JSON)])
        self.assertEqual(openrouter_chat_to(server.base + "/v1/chat/completions", KEY, "x", "hi", 5).text,
                         "via openrouter")
        utf16 = ("HTTP/1.1 200 OK\r\nContent-Type: application/json; charset=utf-16le\r\n"
                 f"Content-Length: {len(OK_JSON) * 2}\r\nConnection: close\r\n\r\n").encode()
        server = self.serve([utf16 + OK_JSON.encode("utf-16-le")])
        self.assertEqual(openrouter_chat_to(server.base + "/v1/chat/completions", KEY, "x", "hi", 5).text,
                         "via openrouter")

    def test_a_charset_encoding_rs_does_not_know_is_utf8(self) -> None:
        # Encoding::for_label(..).unwrap_or(UTF_8): "hex" or "undefined" never reach a codec.
        for label in ("hex", "undefined", "base64", "utf-7", "idna", "bogus"):
            server = self.serve([charset_response("200 OK", OK_JSON.encode(), label)])
            result = openrouter_chat_to(server.base + "/v1/chat/completions", KEY, "x", "hi", 5)
            self.assertEqual(result.text, "via openrouter", label)
        server = self.serve([charset_response("400 Bad Request", b"caf\xe9", "windows-1251")])
        with self.assertRaises(DirectHttpError) as ctx:
            openrouter_chat_to(server.base + "/v1/chat/completions", KEY, "x", "hi", 5)
        self.assertEqual(str(ctx.exception), "OpenAI-compatible API error: caf\u0439")

    def test_connect_timeout_is_a_retryable_timeout(self) -> None:
        hole = self.blackhole()
        started = time.monotonic()
        with self.assertRaises(DirectHttpError) as ctx:
            openrouter_chat_to(hole.base + "/v1/chat/completions", KEY, "x", "hi", 0.3)
        self.assertEqual(ctx.exception.code(), "timeout")
        self.assertTrue(ctx.exception.is_retryable())
        self.assertLess(time.monotonic() - started, 3)

    def test_cancel_stops_a_hanging_connect(self) -> None:
        hole = self.blackhole()
        token = threading.Event()
        self.set_later(token, 0.2)
        started = time.monotonic()
        with self.assertRaises(DirectHttpError) as ctx:
            chat_with_fallback(hole.base, KEY, ["a", "b"], "hi", 10, token)
        self.assertEqual(ctx.exception.code(), "cancelled")
        self.assertLess(time.monotonic() - started, 3)

    @staticmethod
    def hang_reply():  # noqa: ANN205
        from test_llm_support import ScriptedServer
        return ScriptedServer.hang(5)


class GrokBotTest(LlmEnv):
    def test_grok_bot_is_not_the_cli_harness(self) -> None:
        # grok_bot.rs grok_bot_is_not_the_cli_harness (HarnessId half: harness.ids owns it)
        for name in ("grok-bot", "grok_bot", " grok-bot "):
            self.assertTrue(is_grok_bot_provider(name))
        for name in ("grok", "xai", "supergrok", "openrouter"):
            self.assertFalse(is_grok_bot_provider(name))
        self.assertEqual(GROK_BOT_DEFAULT_MODEL, "grok-4.6")
        self.assertEqual(GROK_BOT_DEFAULT_BASE, "https://api.x.ai/v1")
        self.assertEqual(tuple(grok_bot.GROK_BOT_FALLBACK_MODELS), ("grok-4.6", "grok-4", "grok-3-mini"))

    def test_grok_bot_auth_is_presence_only(self) -> None:
        # grok_bot.rs grok_bot_auth_is_presence_only
        self.assertFalse(grok_bot.grok_bot_is_authenticated(None))
        self.assertFalse(grok_bot.grok_bot_is_authenticated("  "))
        self.assertTrue(grok_bot.grok_bot_is_authenticated(KEY))

    def test_resolve_prefers_the_grok_bot_slot_then_xai(self) -> None:
        self.assertIsNone(grok_bot.resolve_grok_bot_key())
        os.environ["XAI_API_KEY"] = "xai-key"
        self.assertEqual(grok_bot.resolve_grok_bot_key().expose(), "xai-key")
        os.environ["GROK_BOT_API_KEY"] = "bot-key"
        self.assertEqual(grok_bot.resolve_grok_bot_key().expose(), "bot-key")
        os.environ["GROK_BOT_API_KEY"] = "   "  # blank counts as missing
        self.assertEqual(grok_bot.resolve_grok_bot_key().expose(), "xai-key")


class HttpModTest(LlmEnv):
    def test_openai_provider_key_is_exact(self) -> None:
        # http/mod.rs openai_provider_key_is_exact
        self.assertTrue(is_openai_provider("openai"))
        self.assertTrue(is_openai_provider(" openai "))
        self.assertFalse(is_openai_provider("opencode"))
        self.assertFalse(is_openai_provider(""))
        self.assertTrue(is_lm_studio_provider("lm_studio"))
        self.assertTrue(is_lm_studio_provider("lm-studio"))
        self.assertEqual(LM_STUDIO_DEFAULT_BASE, "http://127.0.0.1:1234")

    def test_openai_auth_is_presence_only(self) -> None:
        # http/mod.rs openai_auth_is_presence_only
        self.assertFalse(openai_is_authenticated(None))
        self.assertFalse(openai_is_authenticated("  "))
        self.assertTrue(openai_is_authenticated(KEY))
        self.assertIn("OPENAI_API_KEY", openai_unavailable_unauthenticated())

    def test_openrouter_is_not_openai(self) -> None:
        # http/mod.rs openrouter_is_not_openai
        self.assertFalse(is_openai_provider("openrouter"))
        self.assertTrue(is_openrouter_provider("openrouter"))

    def test_direct_http_covers_p4_providers_not_cli_harnesses(self) -> None:
        # http/mod.rs direct_http_covers_p4_providers_not_cli_harnesses
        for provider in ("openai", "openrouter", "grok-bot", "lm_studio"):
            self.assertTrue(is_direct_http_provider(provider, None), provider)
        self.assertTrue(is_direct_http_provider("opencode", "http://127.0.0.1:1234"))
        for provider in ("opencode", "vibe", "ollama", "muse"):
            self.assertFalse(is_direct_http_provider(provider, None), provider)
        self.assertFalse(is_direct_http_provider("opencode", "   "))

    def test_http_catalog_models_follow_key_presence(self) -> None:
        self.assertEqual(http_catalog_models(), [])
        os.environ.update({"OPENAI_API_KEY": "k", "OPENROUTER_API_KEY": "k", "XAI_API_KEY": "k"})
        self.assertEqual(http_catalog_models(), [
            "openai/gpt-4o", "openai/gpt-4o-mini",
            "openrouter/openai/gpt-4o-mini", "openrouter/openai/gpt-4o", "openrouter/anthropic/claude-3.5-sonnet",
            "grok-bot/grok-4.6", "grok-bot/grok-4", "grok-bot/grok-3-mini"])


class TurnTest(LlmEnv):
    def test_openrouter_turn_needs_a_key(self) -> None:
        with self.assertRaises(DirectHttpError) as ctx:
            openrouter_turn.openrouter_completion(None, "m", "hi", self.publish, "Planner", None)
        self.assertEqual(str(ctx.exception), "OpenRouter unavailable: not authenticated. Add OPENROUTER_API_KEY "
                                             "in Settings → Credentials or export it in the environment.")
        self.assertEqual(self.bus, [])

    def test_openrouter_turn_publishes_and_records_usage_via_the_gateway(self) -> None:
        os.environ["OPENROUTER_API_KEY"] = "or-key"
        server = self.serve([json_response("503 Service Unavailable", OVERLOADED), json_response("200 OK", OK_JSON)])
        text = openrouter_turn.openrouter_completion(f"  {server.base}  ", "openai/gpt-4o, openai/gpt-4o-mini",
                                                     "hi", self.publish, "Planner", None)
        self.assertEqual(text, "via openrouter")
        self.assertIn("authorization: bearer or-key", server.requests[0].head.lower())
        self.assertEqual(self.kinds(), [
            ("stream", "via openrouter"),
            ("usage", '{"completion_tokens":4,"cost":0.0015,"prompt_tokens":3,"total_tokens":7}'),
            ("response", "via openrouter")])
        self.assertTrue(all(topic == "agent-event" and p["source"] == "Planner" for topic, p in self.bus))
        rows = usage_rows()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual((row["provider"], row["via_gateway"], row["model"], row["cost"], row["currency"]),
                         ("openai", "openrouter", "openai/gpt-4o-mini", 0.0015, "measured"))
        self.assertEqual((row["actor_agent"], row["agent"], row["attribution"]), ("Planner", "Planner", "registered"))
        self.assertNotIn("or-key", json.dumps(rows))

    def test_grok_bot_turn_streams_deltas_with_the_xai_key(self) -> None:
        os.environ["XAI_API_KEY"] = "xai-key"
        server = self.serve([sse_response([chunk("hi "), chunk("there"), "[DONE]"])])
        text = grok_bot_turn.grok_bot_completion(server.base, "  ", "hello", self.publish, "Reviewer", None)
        self.assertEqual(text, "hi there")
        self.assertEqual(server.requests[0].json()["model"], GROK_BOT_DEFAULT_MODEL)
        self.assertIn("authorization: bearer xai-key", server.requests[0].head.lower())
        self.assertEqual(self.kinds(), [("stream", "hi "), ("stream", "there"), ("response", "hi there")])
        self.assertEqual(usage_rows(), [])  # nothing measured, nothing recorded

    def test_grok_bot_turn_needs_a_key(self) -> None:
        with self.assertRaises(DirectHttpError) as ctx:
            grok_bot_turn.grok_bot_completion(None, "m", "hi", self.publish, "Reviewer", None)
        self.assertEqual(ctx.exception.code(), "unauthenticated")
        self.assertIn("GROK_BOT_API_KEY or XAI_API_KEY", str(ctx.exception))


class EventsTest(LlmEnv):
    def test_emit_http_result_order_and_default_bus(self) -> None:
        result = ChatResult("done", TokenUsage(1, 2, 3), None, "gpt-4o")
        llm_events.emit_http_result(None, "Developer", result, False, "openai", None)
        published = [(e["topic"], e["payload"]) for e in events.log().since(0)]
        self.assertEqual(published, [
            ("agent-event", {"source": "Developer", "event_type": "usage",
                             "content": '{"completion_tokens":2,"prompt_tokens":1,"total_tokens":3}'}),
            ("agent-event", {"source": "Developer", "event_type": "response", "content": "done"})])
        row = usage_rows()[0]
        self.assertEqual((row["provider"], row["prompt_tokens"], row["completion_tokens"], row["currency"]),
                         ("openai", 1, 2, "unknown"))
        self.assertNotIn("via_gateway", row)

    def test_full_stream_is_skipped_for_empty_text_and_gateway_without_vendor(self) -> None:
        llm_events.emit_http_result(self.publish, "S", ChatResult("", None, 0.5, "plain-model"), True,
                                    "openrouter", "openrouter")
        self.assertEqual(self.kinds(), [("response", "")])
        row = usage_rows()[0]
        self.assertEqual((row["provider"], row["via_gateway"], row["cost"]), ("unknown", "openrouter", 0.5))

    def test_bus_may_be_an_object_with_emit_or_publish(self) -> None:
        seen: list[tuple[str, str]] = []

        class EmitBus:  # Rust's InProcessBus spelling
            def emit(self, topic: str, payload: dict) -> None:
                seen.append(("emit", payload["event_type"]))

        llm_events.emit_http_result(EmitBus(), "S", ChatResult("t"), False, "openai", None)
        llm_events.emit_http_result(events.log(), "S", ChatResult("u"), False, "openai", None)
        self.assertEqual(seen, [("emit", "response")])
        self.assertEqual([e["payload"]["content"] for e in events.log().since(0)], ["u"])
        with self.assertRaises(TypeError):
            llm_events.emit_http_result(object(), "S", ChatResult("t"), False, "openai", None)

    def test_a_store_failure_is_dropped(self) -> None:
        os.environ["CA_HOME"] = str(self.root / "file-not-dir")
        (self.root / "file-not-dir").write_text("x")
        llm_events.emit_http_result(self.publish, "S", ChatResult("t", TokenUsage(1, 1, 2)), False, "openai", None)
        self.assertEqual([k for k, _ in self.kinds()], ["usage", "response"])
