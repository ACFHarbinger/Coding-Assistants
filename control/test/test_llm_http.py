"""``llm.http.complete`` and ``llm.http.error``: the Rust tests of ``complete_tests.rs`` and
``error.rs``, then async-openai's retry and error rules (429, 5xx, connect), streaming edge cases
and cancel, all against ``ScriptedServer`` on 127.0.0.1."""

from __future__ import annotations

import json
import socket
import struct
import threading
import time
from unittest import mock

from src.agents.llm.http import complete
from src.agents.llm.http.complete import (
    OPENAI_DEFAULT_BASE,
    OPENAI_DEFAULT_MODEL,
    OPENAI_FALLBACK_MODELS,
    ChatResult,
    TokenUsage,
    chat,
    chat_stream,
    normalize_api_base,
)
from src.agents.llm.http.error import DirectHttpError, OpenAIError, map_openai_error
from src.agents.llm._wire import SseReader, WireError
from test_llm_support import DANGEROUS, OFFLINE, LlmEnv, ScriptedServer, chunk, json_response, sse_response
from test_llm_support import read_request as read_request_for

KEY = "presence-flag-not-a-secret"
OK_JSON = ('{"id":"chatcmpl-1","object":"chat.completion","created":1,"model":"gpt-4o","choices":'
           '[{"index":0,"message":{"role":"assistant","content":"working on P4"},"finish_reason":"stop"}],'
           '"usage":{"prompt_tokens":3,"completion_tokens":4,"total_tokens":7}}')
RATE_LIMITED = {"error": {"message": "Rate limit reached for gpt-4o", "type": "requests",
                          "param": None, "code": "rate_limit_exceeded"}}
NO_QUOTA = {"error": {"message": "You exceeded your current quota", "type": "insufficient_quota",
                      "param": None, "code": "insufficient_quota"}}


class ErrorTest(LlmEnv):
    def test_codes_are_stable_and_display_is_secret_free(self) -> None:
        # error.rs codes_are_stable_and_display_is_secret_free
        unauth = DirectHttpError.unavailable("OpenAI unavailable: not authenticated.")
        self.assertEqual(unauth.code(), "unauthenticated")
        self.assertNotIn("sk-", str(unauth))
        api = DirectHttpError.Api("invalid_request_error")
        self.assertEqual(api.code(), "api")
        self.assertIn("invalid_request_error", str(api))
        self.assertEqual(DirectHttpError.Timeout().code(), "timeout")
        self.assertEqual(DirectHttpError.Cancelled().code(), "cancelled")
        self.assertTrue(DirectHttpError.Timeout().is_retryable())
        self.assertFalse(DirectHttpError.Cancelled().is_retryable())
        self.assertFalse(unauth.is_retryable())

    def test_string_conversion_matches_display(self) -> None:
        # error.rs string_conversion_matches_display
        error = DirectHttpError.Timeout()
        self.assertEqual(str(error), "OpenAI-compatible request timed out. Check connectivity and retry.")
        self.assertEqual(error, DirectHttpError.Timeout())

    def test_display_text_per_variant_and_status(self) -> None:
        self.assertEqual(str(DirectHttpError.Transport("x")), "OpenAI-compatible request failed (x)")
        self.assertEqual(str(DirectHttpError.Api("x")), "OpenAI-compatible API error: x")
        self.assertEqual(str(DirectHttpError.InvalidResponse("x")), "OpenAI-compatible response was invalid (x)")
        self.assertEqual(str(DirectHttpError.Cancelled()), "Task cancelled")
        self.assertEqual(str(DirectHttpError.Unauthenticated("hint")), "hint")
        self.assertEqual([e.status for e in (DirectHttpError.Unauthenticated("h"), DirectHttpError.Timeout(),
                                             DirectHttpError.Cancelled(), DirectHttpError.Api("a"))],
                         [503, 504, 409, 502])

    def test_map_openai_error(self) -> None:
        self.assertEqual(map_openai_error(OpenAIError("reqwest", "e", timeout=True)).code(), "timeout")
        self.assertEqual(map_openai_error(OpenAIError("reqwest", "e")), DirectHttpError.Transport("e"))
        self.assertEqual(map_openai_error(OpenAIError("api", "m")), DirectHttpError.Api("m"))
        self.assertEqual(map_openai_error(OpenAIError("stream", "s")), DirectHttpError.Transport("s"))
        for kind in ("json_deserialize", "invalid_argument", "file"):
            self.assertEqual(map_openai_error(OpenAIError(kind, "j")), DirectHttpError.InvalidResponse("j"))


class CompleteTest(LlmEnv):
    def test_normalize_api_base_adds_v1_and_strips_slash(self) -> None:
        # complete_tests.rs normalize_api_base_adds_v1_and_strips_slash
        self.assertEqual(normalize_api_base("https://api.openai.com/v1"), "https://api.openai.com/v1")
        self.assertEqual(normalize_api_base("https://api.openai.com/v1/"), "https://api.openai.com/v1")
        self.assertEqual(normalize_api_base("http://127.0.0.1:1234"), "http://127.0.0.1:1234/v1")
        self.assertEqual(normalize_api_base("  "), OPENAI_DEFAULT_BASE)
        self.assertEqual(normalize_api_base(" http://h:1// "), "http://h:1/v1")

    def test_token_usage_json_is_secret_free(self) -> None:
        # complete_tests.rs token_usage_json_is_secret_free
        usage = TokenUsage(3, 4, 7)
        self.assertEqual(usage.to_json(), {"prompt_tokens": 3, "completion_tokens": 4, "total_tokens": 7})
        self.assertEqual(usage.to_json_with_cost(0.5)["cost"], 0.5)
        self.assertNotIn("cost", usage.to_json_with_cost(None))
        self.assertEqual(ChatResult("t", usage, 0.25).usage_json()["cost"], 0.25)
        self.assertIsNone(ChatResult("t").usage_json())

    def test_constants(self) -> None:
        # http/mod.rs openai_auth_is_presence_only (constants half)
        self.assertEqual(OPENAI_DEFAULT_MODEL, "gpt-4o")
        self.assertEqual(tuple(OPENAI_FALLBACK_MODELS), ("gpt-4o", "gpt-4o-mini"))
        self.assertEqual(complete.OPENAI_REQUEST_TIMEOUT_SECS, 120)

    def test_chat_reads_content_and_usage(self) -> None:
        # complete_tests.rs chat_reads_content_and_usage
        server = self.serve([json_response("200 OK", OK_JSON)])
        result = chat(server.base, KEY, "gpt-4o", "hi", 5)
        self.assertEqual(result.text, "working on P4")
        self.assertEqual(result.usage, TokenUsage(3, 4, 7))
        self.assertEqual(result.model, "gpt-4o")
        seen = server.requests[0]
        self.assertTrue(seen.head.startswith("POST /v1/chat/completions HTTP/1.1"))
        self.assertEqual(seen.json(), {"messages": [{"role": "user", "content": "hi"}], "model": "gpt-4o"})

    def test_chat_maps_api_error_without_retry(self) -> None:
        # complete_tests.rs chat_maps_api_error_without_retry
        body = ('{"error":{"message":"Incorrect API key provided","type":"invalid_request_error",'
                '"param":null,"code":"invalid_api_key"}}')
        server = self.serve([json_response("401 Unauthorized", body), json_response("200 OK", OK_JSON)])
        with self.assertRaises(DirectHttpError) as ctx:
            chat(server.base, KEY, "gpt-4o", "hi", 5)
        self.assertEqual(ctx.exception.code(), "api")
        self.assertIn("Incorrect API key provided", str(ctx.exception))
        self.assertNotIn("sk-", str(ctx.exception))
        self.assertEqual(len(server.requests), 1)

    def test_chat_offline_host_fails_with_transport(self) -> None:
        # complete_tests.rs chat_offline_host_fails_fast_without_retry. async-openai 0.42.3's
        # retry layer does retry a refused connect three times (0.1 + 0.2 + 0.4 s) first.
        started = time.monotonic()
        with self.assertRaises(DirectHttpError) as ctx:
            chat(OFFLINE, KEY, "gpt-4o", "hi", 5)
        self.assertEqual(ctx.exception.code(), "transport")
        self.assertEqual(str(ctx.exception), "OpenAI-compatible request failed (error sending request "
                                             "for url (http://127.0.0.1:1/v1/chat/completions))")
        self.assertLess(time.monotonic() - started, 3)

    def test_chat_hung_host_hits_the_request_timeout(self) -> None:
        # complete_tests.rs chat_hung_host_hits_the_request_timeout
        server = self.serve([ScriptedServer.hang()])
        started = time.monotonic()
        with self.assertRaises(DirectHttpError) as ctx:
            chat(server.base, KEY, "gpt-4o", "hi", 0.3)
        elapsed = time.monotonic() - started
        self.assertGreaterEqual(elapsed, 0.25)
        self.assertLess(elapsed, 3)
        self.assertEqual(ctx.exception.code(), "timeout")

    def test_chat_stream_concatenates_deltas_and_reads_usage(self) -> None:
        # complete_tests.rs chat_stream_concatenates_deltas_and_reads_usage
        events = [chunk("hel", role="assistant"), chunk("lo", finish="stop"),
                  chunk(choices=False, usage={"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5}),
                  "[DONE]"]
        server = self.serve([sse_response(events)])
        deltas: list[str] = []
        result = chat_stream(server.base, KEY, "gpt-4o", DANGEROUS, 5, None, deltas.append)
        self.assertEqual(deltas, ["hel", "lo"])
        self.assertEqual(result.text, "hello")
        self.assertEqual(result.usage.total_tokens, 5)
        body = server.requests[0].json()
        self.assertEqual(body["messages"][0]["content"], DANGEROUS)
        self.assertEqual((body["stream"], body["stream_options"]), (True, {"include_usage": True}))

    def test_empty_key_omits_the_authorization_header(self) -> None:
        # complete_tests.rs empty_key_omits_the_authorization_header
        server = self.serve([json_response("200 OK", OK_JSON)])
        chat(server.base, "  ", "gpt-4o", "hi", 5)
        self.assertNotIn("authorization:", server.requests[0].head.lower())

    def test_saved_key_sends_a_bearer_token(self) -> None:
        # complete_tests.rs saved_key_sends_a_bearer_token
        server = self.serve([json_response("200 OK", OK_JSON)])
        chat(server.base, "role-key", "gpt-4o", "hi", 5)
        self.assertIn("authorization: bearer role-key", server.requests[0].head.lower())

    def test_chat_stream_honours_cancel_token(self) -> None:
        # complete_tests.rs chat_stream_honours_cancel_token
        token = threading.Event()
        token.set()
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream(OFFLINE, KEY, "gpt-4o", "hi", 5, token, lambda _d: None)
        self.assertEqual(ctx.exception.code(), "cancelled")

    def test_chat_without_content_is_invalid(self) -> None:
        body = json.loads(OK_JSON)
        body["choices"][0]["message"]["content"] = ""
        server = self.serve([json_response("200 OK", body)])
        with self.assertRaises(DirectHttpError) as ctx:
            chat(server.base, KEY, "gpt-4o", "hi", 5)
        self.assertEqual(str(ctx.exception), "OpenAI-compatible response was invalid (response had no "
                                             "choices[0].message.content text)")


class RetryTest(LlmEnv):
    """async-openai 0.42.3 ``OpenAIRetry``: at most 3 retries on 429 / 5xx / connect."""

    def test_rate_limit_is_retried_after_retry_after(self) -> None:
        server = self.serve([json_response("429 Too Many Requests", RATE_LIMITED, {"Retry-After": "0"}),
                             json_response("200 OK", OK_JSON)])
        self.assertEqual(chat(server.base, KEY, "gpt-4o", "hi", 5).text, "working on P4")
        self.assertEqual(len(server.requests), 2)

    def test_rate_limit_gives_up_after_three_retries_with_the_api_message(self) -> None:
        reply = json_response("429 Too Many Requests", RATE_LIMITED, {"Retry-After": "0"})
        server = self.serve([reply] * 5)
        with self.assertRaises(DirectHttpError) as ctx:
            chat(server.base, KEY, "gpt-4o", "hi", 5)
        self.assertEqual(str(ctx.exception), "OpenAI-compatible API error: Rate limit reached for gpt-4o")
        self.assertEqual(len(server.requests), 4)

    def test_insufficient_quota_is_not_retried(self) -> None:
        server = self.serve([json_response("429 Too Many Requests", NO_QUOTA), json_response("200 OK", OK_JSON)])
        with self.assertRaises(DirectHttpError) as ctx:
            chat(server.base, KEY, "gpt-4o", "hi", 5)
        self.assertEqual(str(ctx.exception), "OpenAI-compatible API error: You exceeded your current quota")
        self.assertEqual(len(server.requests), 1)

    def test_rate_limit_body_that_does_not_read_is_invalid_at_once(self) -> None:
        server = self.serve([json_response("429 Too Many Requests", "slow down"), json_response("200 OK", OK_JSON)])
        with self.assertRaises(DirectHttpError) as ctx:
            chat(server.base, KEY, "gpt-4o", "hi", 5)
        self.assertEqual(ctx.exception.code(), "invalid_response")
        self.assertEqual(len(server.requests), 1)

    def test_server_error_is_retried_then_its_body_is_the_message(self) -> None:
        reply = json_response("503 Service Unavailable", "upstream overloaded", {"Retry-After": "0"})
        server = self.serve([reply] * 4)
        with self.assertRaises(DirectHttpError) as ctx:
            chat(server.base, KEY, "gpt-4o", "hi", 5)
        self.assertEqual(str(ctx.exception), "OpenAI-compatible API error: upstream overloaded")
        self.assertEqual(len(server.requests), 4)

    def test_server_error_then_success_streams(self) -> None:
        server = self.serve([json_response("502 Bad Gateway", "{}", {"Retry-After": "0"}),
                             sse_response([chunk("ok"), "[DONE]"])])
        self.assertEqual(chat_stream(server.base, KEY, "m", "hi", 5, None, lambda _d: None).text, "ok")

    def test_backoff_without_retry_after(self) -> None:
        server = self.serve([json_response("500 Internal Server Error", "x")] * 2
                            + [json_response("200 OK", OK_JSON)])
        started = time.monotonic()
        chat(server.base, KEY, "gpt-4o", "hi", 5)
        self.assertGreaterEqual(time.monotonic() - started, 0.29)  # 0.1 s then 0.2 s

    def test_cancel_stops_a_retry_wait(self) -> None:
        token = threading.Event()
        server = self.serve([json_response("429 Too Many Requests", RATE_LIMITED, {"Retry-After": "30"})])
        threading.Timer(0.2, token.set).start()
        started = time.monotonic()
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream(server.base, KEY, "gpt-4o", "hi", 5, token, lambda _d: None)
        self.assertEqual(ctx.exception.code(), "cancelled")
        self.assertLess(time.monotonic() - started, 3)

    def test_other_error_body_that_does_not_read_is_invalid(self) -> None:
        server = self.serve([json_response("404 Not Found", "<html>nope</html>")])
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream(server.base, KEY, "gpt-4o", "hi", 5, None, lambda _d: None)
        self.assertEqual(ctx.exception.code(), "invalid_response")
        self.assertNotIn("nope", str(ctx.exception))


class StreamTest(LlmEnv):
    def test_crlf_and_keepalive_are_handled(self) -> None:
        raw = (": ping\r\n\r\nevent: keepalive\r\ndata: {}\r\n\r\n"
               f"data: {chunk('a')}\r\n\r\n" f"data:{chunk('b')}\rdata: \r\r" "data: [DONE]\n\n"
               f"data: {chunk('never')}\n\n")
        server = self.serve([sse_response([], raw=raw)])
        result = chat_stream(server.base, KEY, "m", "hi", 5, None, lambda _d: None)
        self.assertEqual(result.text, "ab")

    def test_stream_without_done_ends_at_eof_and_drops_an_unterminated_event(self) -> None:
        raw = f"﻿data: {chunk('x')}\n\ndata: {chunk('y')}\n"
        server = self.serve([sse_response([], raw=raw)])
        self.assertEqual(chat_stream(server.base, KEY, "m", "hi", 5, None, lambda _d: None).text, "x")

    def test_empty_stream_is_invalid(self) -> None:
        server = self.serve([sse_response([chunk(choices=False), "[DONE]"])])
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream(server.base, KEY, "m", "hi", 5, None, lambda _d: None)
        self.assertEqual(str(ctx.exception),
                         "OpenAI-compatible response was invalid (stream produced no assistant text)")

    def test_chunk_missing_a_required_field_is_invalid(self) -> None:
        bad = json.loads(chunk("x"))
        del bad["id"]
        server = self.serve([sse_response([json.dumps(bad)])])
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream(server.base, KEY, "m", "hi", 5, None, lambda _d: None)
        self.assertEqual(str(ctx.exception), "OpenAI-compatible response was invalid (missing field `id`)")

    def test_unknown_finish_reason_is_invalid(self) -> None:
        server = self.serve([sse_response([chunk("x", finish="eos")])])
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream(server.base, KEY, "m", "hi", 5, None, lambda _d: None)
        self.assertIn("unknown variant `eos`", str(ctx.exception))

    def test_top_level_service_tier_and_fingerprint_are_typed(self) -> None:
        # async-openai's ServiceTier enum and Option<String> fields reject other values.
        good = json.loads(chunk("x"))
        good.update(service_tier="flex", system_fingerprint="fp_1", obfuscation="pad")
        self.assertEqual(complete.parse_chunk(json.dumps(good))[0], ["x"])
        for field, value, text in (
                ("service_tier", "on_demand", "unknown variant `on_demand`, expected one of `auto`, "
                 "`default`, `flex`, `scale`, `priority`, `fast`"),
                ("system_fingerprint", 7, "invalid type: integer `7`, expected a string"),
                ("obfuscation", False, "invalid type: boolean `false`, expected a string")):
            bad = json.loads(chunk("x"))
            bad[field] = value
            with self.assertRaises(OpenAIError) as ctx:
                complete.parse_chunk(json.dumps(bad))
            self.assertEqual(str(ctx.exception.message), text)
        response = json.loads(OK_JSON)
        response["service_tier"] = "on_demand"
        server = self.serve([json_response("200 OK", response)])
        with self.assertRaises(DirectHttpError) as ctx:
            chat(server.base, KEY, "m", "hi", 5)
        self.assertEqual(ctx.exception.code(), "invalid_response")
        self.assertIn("unknown variant `on_demand`", str(ctx.exception))

    def test_cancel_mid_stream_stops_and_closes(self) -> None:
        token = threading.Event()
        parts = [b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\r\n",
                 f"data: {chunk('one')}\n\n".encode()]
        server = self.serve([ScriptedServer.slow_stream(parts, 0.05, then_hold=10)])
        deltas: list[str] = []

        def on_delta(delta: str) -> None:
            deltas.append(delta)
            token.set()

        started = time.monotonic()
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream(server.base, KEY, "m", "hi", 5, token, on_delta)
        self.assertEqual(ctx.exception.code(), "cancelled")
        self.assertEqual(deltas, ["one"])
        self.assertLess(time.monotonic() - started, 3)
        self.assertTrue(server.closed_by_client.wait(3))

    def test_deadline_mid_stream_is_a_transport_error(self) -> None:
        # reqwest's total timeout fires inside the byte stream; async-openai reports it as a
        # StreamError, which map_openai_error makes a transport error, not a timeout.
        parts = [b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\r\n",
                 f"data: {chunk('one')}\n\n".encode()]
        server = self.serve([ScriptedServer.slow_stream(parts, 0.01, then_hold=10)])
        deltas: list[str] = []
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream(server.base, KEY, "m", "hi", 0.5, None, deltas.append)
        self.assertEqual(deltas, ["one"])
        self.assertEqual(str(ctx.exception), "OpenAI-compatible request failed (EventStream error: "
                                             "Transport error: error decoding response body)")

    def test_chunked_keep_alive_stream_with_split_events_and_characters(self) -> None:
        # Live providers stream with Transfer-Encoding: chunked on a kept-alive connection.
        raw = lambda text: json.dumps(json.loads(chunk(text)), ensure_ascii=False)  # noqa: E731
        first = f"data: {raw('héllo ')}\n\n".encode()
        second = f"data: {raw('wörld')}\n\n".encode()
        cut = first.index("é".encode()) + 1  # inside the two-byte character
        body = [first[:cut], first[cut:] + second[:10], second[10:], b"data: [DONE]\n\n"]
        frames = [f"{len(part):x}\r\n".encode() + part + b"\r\n" for part in body] + [b"0\r\n\r\n"]
        head = (b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n"
                b"Transfer-Encoding: chunked\r\n\r\n")
        server = self.serve([ScriptedServer.slow_stream([head, *frames], 0.02, then_hold=5)])
        deltas: list[str] = []
        started = time.monotonic()
        result = chat_stream(server.base, KEY, "m", "hi", 5, None, deltas.append)
        self.assertEqual(deltas, ["héllo ", "wörld"])
        self.assertEqual(result.text, "héllo wörld")
        self.assertLess(time.monotonic() - started, 3)
        self.assertTrue(server.closed_by_client.wait(3))

    def test_chunked_stream_ending_without_done(self) -> None:
        part = f"data: {chunk('x')}\n\n".encode()
        head = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
        frames = [f"{len(part):x}\r\n".encode() + part + b"\r\n", b"0\r\n\r\n"]
        server = self.serve([ScriptedServer.slow_stream([head, *frames], 0.01, then_hold=5)])
        self.assertEqual(chat_stream(server.base, KEY, "m", "hi", 5, None, lambda _d: None).text, "x")

    def test_sse_reader_matches_eventsource_stream(self) -> None:
        reader = SseReader()
        out = reader.feed(b"id: 7\nevent: x\ndata: a\ndata:b\n\n:c\n\ndata\n\nretry: 5\n")
        # "data" with no colon adds an empty line, so that event dispatches with empty data.
        self.assertEqual([(e.event, e.data, e.id) for e in out], [("x", "a\nb", "7"), ("message", "", "7")])
        out = reader.feed(b"\r")
        self.assertEqual(out, [])
        out = reader.feed(b"\ndata: z\r\n\r\n")
        self.assertEqual([(e.event, e.data, e.id) for e in out], [("message", "z", "7")])

    def test_bad_utf8_keeps_the_events_before_it_and_fails_at_the_end(self) -> None:
        # eventsource-stream 0.2.3 Utf8Stream: the valid prefix of a read goes on, the bad bytes
        # (and all after them) wait, and the error comes only at the end of the body.
        body = f"data: {chunk('hi')}\n\ndata: \xff\n\ndata: [DONE]\n\n".encode("latin-1")
        server = self.serve([sse_response([], raw="") + body])
        deltas: list[str] = []
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream(server.base, KEY, "m", "hi", 5, None, deltas.append)
        self.assertEqual(deltas, ["hi"])
        self.assertEqual(str(ctx.exception), "OpenAI-compatible request failed (EventStream error: "
                                             "UTF8 error: invalid utf-8 sequence of 1 bytes from index 0)")

    def test_sse_reader_utf8_errors_use_rust_wording(self) -> None:
        reader = SseReader()
        self.assertEqual([e.data for e in reader.feed(b"data: a\n\ndata: \xe2\x82")], ["a"])
        with self.assertRaisesRegex(Exception, r"^incomplete utf-8 byte sequence from index 0$"):
            reader.finish()
        reader = SseReader()
        self.assertEqual(reader.feed(b"data: \xe2\x28\xa1 later\n\n"), [])
        with self.assertRaisesRegex(Exception, r"^invalid utf-8 sequence of 1 bytes from index 0$"):
            reader.finish()
        reader = SseReader()  # a split character is only held until its second half arrives
        self.assertEqual(reader.feed(b"data: \xc3"), [])
        self.assertEqual([e.data for e in reader.feed(b"\xa9\n\n")], ["é"])
        reader.finish()

    def test_sse_reader_drops_the_bom_of_the_first_non_empty_text(self) -> None:
        reader = SseReader()
        self.assertEqual(reader.feed(b""), [])
        self.assertEqual(reader.feed(b"\xef\xbb"), [])  # not yet text
        self.assertEqual([e.data for e in reader.feed(b"\xbfdata: x\n\n")], ["x"])


class ConnectTest(LlmEnv):
    """The connect phase: async-openai retries a connect error (``is_connect``) but not reqwest's
    total timeout, and a cancel token stops a connect that hangs."""

    def counting(self) -> list[int]:
        calls: list[int] = []
        real = complete.Exchange

        def exchange(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
            calls.append(1)
            return real(*args, **kwargs)

        patcher = mock.patch.object(complete, "Exchange", side_effect=exchange)
        patcher.start()
        self.addCleanup(patcher.stop)
        return calls

    def test_refused_connect_is_retried_three_times(self) -> None:
        calls = self.counting()
        with self.assertRaises(DirectHttpError) as ctx:
            chat(OFFLINE, KEY, "gpt-4o", "hi", 5)
        self.assertEqual(ctx.exception.code(), "transport")
        self.assertEqual(len(calls), 4)

    def test_connect_timeout_is_not_retried(self) -> None:
        # reqwest 0.13.4 maps its total timeout to error::request(TimedOut), which is not
        # is_connect(), so OpenAIRetry returns it at once.
        hole = self.blackhole()
        calls = self.counting()
        started = time.monotonic()
        with self.assertRaises(DirectHttpError) as ctx:
            chat(hole.base, KEY, "gpt-4o", "hi", 0.3)
        elapsed = time.monotonic() - started
        self.assertEqual(ctx.exception.code(), "timeout")
        self.assertEqual(len(calls), 1)
        self.assertGreaterEqual(elapsed, 0.25)
        self.assertLess(elapsed, 3)

    def test_cancel_stops_a_hanging_connect(self) -> None:
        hole = self.blackhole()
        token = threading.Event()
        self.set_later(token, 0.2)
        started = time.monotonic()
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream(hole.base, KEY, "m", "hi", 10, token, lambda _d: None)
        self.assertEqual(ctx.exception.code(), "cancelled")
        self.assertLess(time.monotonic() - started, 3)

    def test_cancel_and_deadline_stop_a_hanging_tls_handshake(self) -> None:
        # The server takes the connection and never answers the ClientHello.
        server = self.serve([ScriptedServer.hang(10), ScriptedServer.hang(10)])
        url = f"https://127.0.0.1:{server.port}"
        token = threading.Event()
        self.set_later(token, 0.2)
        started = time.monotonic()
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream(url, KEY, "m", "hi", 10, token, lambda _d: None)
        self.assertEqual(ctx.exception.code(), "cancelled")
        self.assertLess(time.monotonic() - started, 3)
        started = time.monotonic()
        with self.assertRaises(DirectHttpError) as ctx:
            chat(url, KEY, "m", "hi", 0.3)
        self.assertEqual(ctx.exception.code(), "timeout")
        self.assertLess(time.monotonic() - started, 3)

    def test_cancel_and_deadline_stop_a_hanging_name_lookup(self) -> None:
        real = socket.getaddrinfo

        def slow(host, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
            if host == "slow-dns.invalid":
                time.sleep(3)
                raise socket.gaierror(socket.EAI_NONAME, "not found")
            return real(host, *args, **kwargs)

        with mock.patch("socket.getaddrinfo", side_effect=slow):
            token = threading.Event()
            self.set_later(token, 0.2)
            started = time.monotonic()
            with self.assertRaises(DirectHttpError) as ctx:
                chat_stream("http://slow-dns.invalid:9", KEY, "m", "hi", 10, token, lambda _d: None)
            self.assertEqual(ctx.exception.code(), "cancelled")
            self.assertLess(time.monotonic() - started, 3)
            started = time.monotonic()
            with self.assertRaises(DirectHttpError) as ctx:
                chat("http://slow-dns.invalid:9", KEY, "m", "hi", 0.3)
            self.assertEqual(ctx.exception.code(), "timeout")
            self.assertLess(time.monotonic() - started, 3)


def _cut_body(status: str, declared: int, sent: bytes, *, reset: bool):  # noqa: ANN202
    """A scripted reply that declares ``declared`` body bytes, sends ``sent``, then resets the
    connection (``reset``, an RST through ``SO_LINGER`` 0) or closes it cleanly."""
    def reply(conn: socket.socket, server: ScriptedServer) -> None:
        seen = read_request_for(conn)
        if seen is not None:
            server.requests.append(seen)
        conn.sendall((f"HTTP/1.1 {status}\r\nContent-Type: application/json\r\n"
                      f"Content-Length: {declared}\r\n\r\n").encode() + sent)
        time.sleep(0.05)
        if reset:
            conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        conn.close()
    return reply


class _Typed:
    """A connection whose first ``sendall`` swaps in another response head (``_cut_body``
    writes a JSON head; the SSE test needs ``text/event-stream``)."""

    def __init__(self, conn: socket.socket, head: str) -> None:
        self._conn, self._head = conn, head

    def sendall(self, data: bytes) -> None:
        self._conn.sendall(self._head.encode() + data.partition(b"\r\n\r\n")[2])

    def __getattr__(self, name: str) -> object:
        return getattr(self._conn, name)


def _new_watchers(before: set[threading.Thread]) -> list[threading.Thread]:
    """``llm-http-watch`` threads started since ``before`` that are still alive after a grace
    of a few polls (a closed exchange's watcher exits one poll after ``close``)."""
    deadline = time.monotonic() + 2
    while True:
        live = [t for t in threading.enumerate() if t.name == "llm-http-watch" and t not in before]
        if not live or time.monotonic() > deadline:
            return live
        time.sleep(0.02)


class ExchangeClosedTest(LlmEnv):
    """B2-FIX-CONTROL 1a: a 429 whose body fails to read still closes its exchange."""

    def test_rate_limit_body_reset_mid_body_leaks_no_watcher(self) -> None:
        server = self.serve([_cut_body("429 Too Many Requests", 200, b'{"error":{"mess', reset=True)])
        before = set(threading.enumerate())
        with self.assertRaises(DirectHttpError) as ctx:
            chat(server.base, KEY, "gpt-4o", "hi", 5)
        self.assertEqual(ctx.exception.code(), "transport")
        self.assertEqual(str(ctx.exception), "OpenAI-compatible request failed (error decoding response body "
                                             f"for url ({server.base}/v1/chat/completions))")
        self.assertEqual(_new_watchers(before), [])

    def test_server_error_and_success_bodies_reset_mid_body_leak_no_watcher(self) -> None:
        for status in ("500 Internal Server Error", "503 Service Unavailable", "200 OK"):
            with self.subTest(status=status):
                # A 5xx is retried three times (complete.py), so every attempt gets the same cut body.
                server = self.serve([_cut_body(status, 300, b'{"choices":[{"mess', reset=True)] * 4)
                before = set(threading.enumerate())
                with self.assertRaises(DirectHttpError) as ctx:
                    chat(server.base, KEY, "gpt-4o", "hi", 5)
                self.assertEqual(ctx.exception.code(), "transport")
                self.assertEqual(str(ctx.exception), "OpenAI-compatible request failed (error decoding response "
                                                     f"body for url ({server.base}/v1/chat/completions))")
                self.assertEqual(_new_watchers(before), [])

    def test_stream_bodies_reset_mid_body_leak_no_watcher(self) -> None:
        sse = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: 4000\r\n\r\n"
        sse_reply = _cut_body("200 OK", 4000, f"data: {chunk('one')}\n\n".encode(), reset=True)
        cut_500 = _cut_body("500 Internal Server Error", 300, b'{"error"', reset=True)
        for name, replies in (("500", [cut_500] * 4), ("sse", [lambda conn, srv: sse_reply(_Typed(conn, sse), srv)])):
            with self.subTest(name=name):
                server = self.serve(replies)
                before = set(threading.enumerate())
                with self.assertRaises(DirectHttpError):
                    chat_stream(server.base, KEY, "gpt-4o", "hi", 5, threading.Event(), lambda _d: None)
                self.assertEqual(_new_watchers(before), [])

    def test_rate_limit_body_cut_on_the_stream_path_leaks_no_watcher(self) -> None:
        server = self.serve([_cut_body("429 Too Many Requests", 200, b'{"error"', reset=False)])
        before = set(threading.enumerate())
        with self.assertRaises(DirectHttpError):
            chat_stream(server.base, KEY, "gpt-4o", "hi", 5, threading.Event(), lambda _d: None)
        self.assertEqual(_new_watchers(before), [])


class BodyErrorUrlTest(LlmEnv):
    """B2-FIX-CONTROL 1b: reqwest 0.13 ``do_bytes`` adds `` for url (<url>)`` to a body error;
    ``bytes_stream`` (the SSE path) does not."""

    def test_non_streaming_body_error_names_the_url(self) -> None:
        server = self.serve([_cut_body("200 OK", 500, OK_JSON[:20].encode(), reset=False)])
        with self.assertRaises(DirectHttpError) as ctx:
            chat(server.base, KEY, "gpt-4o", "hi", 5)
        self.assertEqual(str(ctx.exception), "OpenAI-compatible request failed (error decoding response body "
                                             f"for url ({server.base}/v1/chat/completions))")

    def test_stream_error_status_body_is_read_whole_and_names_the_url(self) -> None:
        # The error body of a streaming request is read with bytes()/text(), not the stream.
        server = self.serve([_cut_body("400 Bad Request", 500, b'{"error"', reset=False)])
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream(server.base, KEY, "gpt-4o", "hi", 5, None, lambda _d: None)
        self.assertEqual(str(ctx.exception), "OpenAI-compatible request failed (error decoding response body "
                                             f"for url ({server.base}/v1/chat/completions))")

    def test_sse_body_error_has_no_url(self) -> None:
        head = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: 4000\r\n\r\n"
        body = f"data: {chunk('one')}\n\n".encode()
        reply = _cut_body("200 OK", 4000, body, reset=True)
        server = self.serve([lambda conn, srv: reply(_Typed(conn, head), srv)])
        deltas: list[str] = []
        with self.assertRaises(DirectHttpError) as ctx:
            chat_stream(server.base, KEY, "gpt-4o", "hi", 5, None, deltas.append)
        self.assertEqual(deltas, ["one"])
        self.assertEqual(str(ctx.exception), "OpenAI-compatible request failed (EventStream error: "
                                             "Transport error: error decoding response body)")

    def test_other_text_reads_name_the_url(self) -> None:
        # Muse and the OpenRouter gateway read with reqwest's text(), which goes through do_bytes.
        from src.agents.llm.http.gateway import openrouter_chat_to
        from src.agents.llm.muse_http import muse_chat_request_to
        from src.shared.errors import JobError

        server = self.serve([_cut_body("200 OK", 500, b'{"choices"', reset=False)])
        url = f"{server.base}/v1/chat/completions"
        with self.assertRaises(DirectHttpError) as ctx:
            openrouter_chat_to(url, KEY, "m", "hi", 5)
        self.assertEqual(ctx.exception.code(), "transport")
        self.assertIn(f"error decoding response body for url ({url})", str(ctx.exception))
        server = self.serve([_cut_body("200 OK", 500, b'{"choices"', reset=False)])
        url = f"{server.base}/v1/chat/completions"
        with self.assertRaises(JobError) as ctx:
            muse_chat_request_to(url, KEY, "m", "hi", 5, None)
        self.assertEqual(ctx.exception.status, 503)
        self.assertEqual(str(ctx.exception), "Muse (meta) unavailable: Model API request failed (error decoding "
                                             f"response body for url ({url})). Check connectivity and retry.")

    def test_wire_error_display(self) -> None:
        url = "http://127.0.0.1:9/v1/chat/completions"
        self.assertEqual(WireError("body", url).display(), f"error decoding response body for url ({url})")
        self.assertEqual(WireError("body", url, with_url=False).display(), "error decoding response body")
        self.assertEqual(WireError("request", url).display(), f"error sending request for url ({url})")
