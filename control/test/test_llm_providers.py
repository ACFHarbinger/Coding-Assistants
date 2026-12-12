"""``llm.providers`` and ``llm.muse_http``: the Rust tests of ``providers.rs`` and
``muse_http.rs``, run against ``ScriptedServer`` on 127.0.0.1 (never the Model API)."""

from __future__ import annotations

import socket
import threading
import time
from pathlib import Path

from src.agents.llm import muse_http
from src.agents.llm import providers as p
from src.shared.errors import JobError
from test_llm_support import (DANGEROUS, OFFLINE, LlmEnv, ScriptedServer, charset_response, json_response,
                              read_request)

KEY = "presence-flag-not-a-secret"


def deepseek_models_from_opencode(output: str) -> list[str]:
    """providers.rs ``deepseek_models_from_opencode`` (a test-only helper there too)."""
    return [line[len("deepseek/"):] for line in p.parse_opencode_models(output)
            if line.startswith("deepseek/") and line[len("deepseek/"):]]


class ProvidersTest(LlmEnv):
    def test_opencode_argv_is_explicit_and_rejects_relative_dir(self) -> None:
        # providers.rs opencode_argv_is_explicit_and_rejects_relative_dir
        args = p.opencode_run_args("deepseek", "deepseek-chat", "review this", "/tmp/workspace")
        self.assertEqual(args, ["run", "review this", "-m", "deepseek/deepseek-chat", "--dir", "/tmp/workspace"])
        for call in (lambda: p.opencode_run_args("deepseek", "deepseek-chat", "x", "rel"),
                     lambda: p.opencode_run_args("deepseek", "deepseek-chat", "  ", None),
                     lambda: p.opencode_run_args(" ", "deepseek-chat", "x", None)):
            with self.assertRaises(JobError) as ctx:
                call()
            self.assertEqual(ctx.exception.status, 400)
        self.assertEqual(p.opencode_run_args("p", "m", "x", "  "), ["run", "x", "-m", "p/m"])
        self.assertEqual(p.opencode_model_spec(" deepseek ", " chat "), "deepseek/chat")

    def test_deepseek_models_come_from_opencode_listing_not_hardcoded_secrets(self) -> None:
        # providers.rs deepseek_models_come_from_opencode_listing_not_hardcoded_secrets
        listing = ("openai/gpt-4.1\ndeepseek/deepseek-chat\ndeepseek/deepseek-reasoner\n"
                   "opencode/deepseek-v4-flash-free\ndeepseek/deepseek-v4-flash\n")
        self.assertEqual(deepseek_models_from_opencode(listing),
                         ["deepseek-chat", "deepseek-reasoner", "deepseek-v4-flash"])

    def test_vibe_help_requires_programmatic_flags(self) -> None:
        # providers.rs vibe_help_requires_programmatic_flags
        help_text = ("usage: vibe [-h] [-p [TEXT]] [--output {text,json,streaming}]\n"
                     "            [--auto-approve] [--workdir DIR] [--trust]\n")
        self.assertTrue(p.vibe_programmatic_supported(help_text))
        self.assertFalse(p.vibe_programmatic_supported("usage: vibe [--setup]"))
        self.assertEqual(p.VIBE_HELP_FLAGS, ("-p", "--workdir", "--output", "--trust"))

    def test_vibe_argv_is_explicit_and_rejects_relative_workdir(self) -> None:
        # providers.rs vibe_argv_is_explicit_and_rejects_relative_workdir
        args = p.vibe_run_args("summarize", "/tmp/workspace")
        self.assertEqual(args[:2], ["-p", "summarize"])
        self.assertIn("--trust", args)
        self.assertIn("--auto-approve", args)
        self.assertEqual(args[args.index("--output") + 1], "text")
        self.assertEqual(args[args.index("--workdir") + 1], "/tmp/workspace")
        for call in (lambda: p.vibe_run_args("x", "relative"), lambda: p.vibe_run_args("   ", None)):
            with self.assertRaises(JobError):
                call()

    def test_vibe_auth_uses_presence_only_and_skips_local(self) -> None:
        # providers.rs vibe_auth_uses_presence_only_and_skips_local
        directory = self.root / "vibe"
        directory.mkdir()
        self.assertTrue(p.vibe_is_authenticated("local", directory, None))
        self.assertFalse(p.vibe_is_authenticated("mistral-medium-3.5", directory, None))
        self.assertTrue(p.vibe_is_authenticated("mistral-medium-3.5", directory, "not-a-secret-flag"))
        (directory / ".env").write_text("MISTRAL_API_KEY=do-not-read\n")
        self.assertTrue(p.vibe_is_authenticated("mistral-medium-3.5", directory, None))
        self.assertEqual(p.vibe_home_from_env("/custom/vibe", "/home/user"), Path("/custom/vibe"))
        self.assertEqual(p.vibe_home_from_env(None, "/home/user"), Path("/home/user/.vibe"))
        self.assertEqual(p.vibe_home_from_env("  ", None), Path(".vibe"))

    def test_vibe_argv_keeps_shell_metacharacters_as_one_argument(self) -> None:
        # providers.rs vibe_argv_keeps_shell_metacharacters_as_one_argument
        self.assertEqual(p.vibe_run_args(DANGEROUS, "/tmp/ws").count(DANGEROUS), 1)

    def test_muse_provider_keys_cover_app_and_cli_ids(self) -> None:
        # providers.rs muse_provider_keys_cover_app_and_cli_ids
        for name in ("muse", "meta", " muse "):
            self.assertTrue(p.is_muse_provider(name))
        for name in ("opencode", ""):
            self.assertFalse(p.is_muse_provider(name))

    def test_muse_auth_is_presence_only_and_never_reads_secrets(self) -> None:
        # providers.rs muse_auth_is_presence_only_and_never_reads_secrets
        self.assertFalse(p.muse_is_authenticated(None))
        self.assertFalse(p.muse_is_authenticated("  "))
        self.assertTrue(p.muse_is_authenticated(KEY))
        self.assertEqual(p.MUSE_DEFAULT_MODEL, "muse-spark-1.3")
        self.assertEqual(tuple(p.MUSE_FALLBACK_MODELS), ("muse-spark-1.3",))
        self.assertEqual(tuple(p.VIBE_FALLBACK_MODELS), ("mistral-medium-3.5", "devstral-small", "local"))

    def test_muse_aliases_share_one_rate_limit_bucket(self) -> None:
        # providers.rs muse_aliases_share_one_rate_limit_bucket
        self.assertEqual(p.canonical_rate_limit_key("muse"), "muse")
        self.assertEqual(p.canonical_rate_limit_key("meta"), "muse")
        self.assertEqual(p.canonical_rate_limit_key(" muse "), "muse")
        self.assertEqual(p.canonical_rate_limit_key("openai"), "openai")
        self.assertEqual(p.canonical_rate_limit_key(" openai "), " openai ")

    def test_muse_chat_url_targets_the_model_api(self) -> None:
        # providers.rs muse_chat_url_targets_the_model_api
        self.assertEqual(p.muse_chat_completions_url(), "https://api.meta.ai/v1/chat/completions")

    def test_muse_request_body_is_openai_chat_completions_shaped(self) -> None:
        # providers.rs muse_request_body_is_openai_chat_completions_shaped
        dangerous = "; rm -rf / && echo pwned $(whoami) `id` | cat > /tmp/evil"
        body = p.muse_request_body("muse-spark-1.3", dangerous)
        self.assertEqual(body, {"model": "muse-spark-1.3", "messages": [{"role": "user", "content": dangerous}],
                                "stream": False})

    def test_muse_response_text_reads_choices_zero_message_content(self) -> None:
        # providers.rs muse_response_text_reads_choices_zero_message_content
        ok = ('{"id":"chatcmpl-1","choices":[{"index":0,"message":{"role":"assistant","content":'
              '"working on P4a"},"finish_reason":"stop"}]}')
        self.assertEqual(p.muse_response_text(ok), "working on P4a")
        for bad in ("not json", '{"choices":[]}', '{"choices":[{"message":{"role":"assistant"}}]}'):
            with self.assertRaises(JobError):
                p.muse_response_text(bad)
        with self.assertRaises(JobError) as ctx:
            p.muse_response_text("not json")
        self.assertTrue(str(ctx.exception).startswith("Muse response was not JSON: "))
        with self.assertRaises(JobError) as ctx:
            p.muse_response_text("[1, NaN]")  # serde_json refuses NaN
        # JSON pointer semantics: an object keyed "0" is found like an array index.
        self.assertEqual(p.muse_response_text('{"choices":{"0":{"message":{"content":"x"}}}}'), "x")

    def test_unavailable_texts(self) -> None:
        self.assertEqual(p.muse_unavailable_request("boom"), "Muse (meta) unavailable: Model API request failed "
                                                            "(boom). Check connectivity and retry.")
        self.assertIn("MODEL_API_KEY", p.muse_unavailable_unauthenticated())
        self.assertIn("(boom)", p.vibe_unavailable_not_installed("boom"))
        self.assertIn("(boom)", p.deepseek_unavailable_opencode("boom"))
        self.assertIn("vibe --setup", p.vibe_unavailable_unauthenticated())
        self.assertIn("Upgrade vibe", p.vibe_unavailable_unsupported())


class MuseHttpTest(LlmEnv):
    def test_muse_offline_host_fails_fast_without_retry(self) -> None:
        # muse_http.rs muse_offline_host_fails_fast_without_retry
        started = time.monotonic()
        with self.assertRaises(JobError) as ctx:
            muse_http.muse_chat_request_to(OFFLINE + "/chat/completions", KEY, "muse-spark-1.3", "hi", 5, None)
        self.assertIn("Model API request failed", str(ctx.exception))
        self.assertLess(time.monotonic() - started, 1)

    def test_muse_hung_host_hits_the_request_timeout(self) -> None:
        # muse_http.rs muse_hung_host_hits_the_request_timeout
        server = self.serve([ScriptedServer.hang()])
        started = time.monotonic()
        with self.assertRaises(JobError) as ctx:
            muse_http.muse_chat_request_to(server.base + "/chat/completions", KEY, "muse-spark-1.3", "hi", 0.3, None)
        self.assertGreaterEqual(time.monotonic() - started, 0.25)
        self.assertIn("Model API request failed", str(ctx.exception))

    def test_preset_cancel_does_not_open_or_emit(self) -> None:
        # muse_http.rs preset_cancel_does_not_open_or_emit
        server = self.serve([ScriptedServer.hang()])
        token = threading.Event()
        token.set()
        started = time.monotonic()
        with self.assertRaises(JobError) as ctx:
            muse_http.muse_chat_turn_to(server.base + "/chat/completions", KEY, "muse-spark-1.3", "hi", 5,
                                        self.publish, "Muse", token)
        self.assertEqual(str(ctx.exception), muse_http.CANCELLED)
        self.assertLess(time.monotonic() - started, 0.2)
        time.sleep(0.15)
        self.assertFalse(server.accepted.is_set(), "pre-set cancel opened a socket")
        self.assertEqual(self.bus, [])

    def test_inflight_cancel_aborts_without_publishing_the_body(self) -> None:
        # muse_http.rs inflight_cancel_aborts_without_publishing_the_body
        token = threading.Event()
        closed = threading.Event()

        def reply(conn: socket.socket, server: ScriptedServer) -> None:
            read_request(conn)
            token.set()  # only after the request is in
            conn.settimeout(8)
            try:
                while conn.recv(1024):
                    pass
            except OSError:
                return
            closed.set()

        server = self.serve([reply])
        started = time.monotonic()
        with self.assertRaises(JobError) as ctx:
            muse_http.muse_chat_turn_to(server.base + "/chat/completions", KEY, "muse-spark-1.3", "hi", 8,
                                        self.publish, "Muse", token)
        self.assertEqual(str(ctx.exception), muse_http.CANCELLED)
        self.assertLess(time.monotonic() - started, 3)
        self.assertTrue(closed.wait(2), "aborting the call did not close the socket")
        self.assertEqual(self.bus, [])

    def test_finished_call_still_publishes_when_not_cancelled(self) -> None:
        # muse_http.rs finished_call_still_publishes_when_not_cancelled
        body = '{"choices":[{"message":{"role":"assistant","content":"spark"}}]}'
        server = self.serve([json_response("200 OK", body)])
        text = muse_http.muse_chat_turn_to(server.base + "/chat/completions", KEY, "muse-spark-1.3", "hi", 5,
                                           self.publish, "Muse", None)
        self.assertEqual(text, "spark")
        self.assertEqual(self.bus, [("agent-event", {"source": "Muse", "event_type": "response", "content": "spark"})])
        seen = server.requests[0]
        self.assertIn(f"authorization: bearer {KEY}", seen.head.lower())
        self.assertEqual(seen.json()["stream"], False)

    def test_cancel_while_connecting_returns_at_once(self) -> None:
        # muse_http.rs with_cancel races the whole request (connect included) against the token.
        hole = self.blackhole()
        token = threading.Event()
        self.set_later(token, 0.2)
        started = time.monotonic()
        with self.assertRaises(JobError) as ctx:
            muse_http.muse_chat_turn_to(hole.base + "/chat/completions", KEY, "m", "hi", 5,
                                        self.publish, "Muse", token)
        self.assertEqual(str(ctx.exception), muse_http.CANCELLED)
        self.assertLess(time.monotonic() - started, 3)
        self.assertEqual(self.bus, [])

    def test_connect_timeout_is_unavailable(self) -> None:
        hole = self.blackhole()
        started = time.monotonic()
        with self.assertRaises(JobError) as ctx:
            muse_http.muse_chat_request_to(hole.base + "/chat/completions", KEY, "m", "hi", 0.3, None)
        self.assertIn("Model API request failed", str(ctx.exception))
        self.assertLess(time.monotonic() - started, 3)

    def test_body_is_read_as_reqwest_text(self) -> None:
        # reqwest Response::text: a BOM is sniffed and dropped; the Content-Type charset counts.
        body = '{"choices":[{"message":{"role":"assistant","content":"ok"}}]}'
        server = self.serve([json_response("200 OK", "\ufeff" + body)])
        self.assertEqual(muse_http.muse_chat_request_to(server.base + "/c", KEY, "m", "hi", 5, None), "ok")
        latin = ('HTTP/1.1 500 Internal Server Error\r\nContent-Type: text/plain; charset=ISO-8859-1\r\n'
                 'Content-Length: 5\r\nConnection: close\r\n\r\n').encode() + b"caf\xe9!"
        server = self.serve([latin])
        with self.assertRaises(JobError) as ctx:
            muse_http.muse_chat_request_to(server.base + "/c", KEY, "m", "hi", 5, None)
        self.assertEqual(str(ctx.exception), "Muse Model API returned 500 Internal Server Error: caf\u00e9!")

    def test_a_charset_encoding_rs_does_not_know_is_utf8(self) -> None:
        body = '{"choices":[{"message":{"role":"assistant","content":"ok"}}]}'.encode()
        for label in ("hex", "undefined", "rot13", "utf-32", "bogus"):
            server = self.serve([charset_response("200 OK", body, label)])
            self.assertEqual(muse_http.muse_chat_request_to(server.base + "/c", KEY, "m", "hi", 5, None),
                             "ok", label)

    def test_failure_status_quotes_status_and_body(self) -> None:
        server = self.serve([json_response("401 Unauthorized", '{"error":"bad key"}')])
        with self.assertRaises(JobError) as ctx:
            muse_http.muse_chat_request_to(server.base + "/chat/completions", KEY, "m", "hi", 5, None)
        self.assertEqual(str(ctx.exception), 'Muse Model API returned 401 Unauthorized: {"error":"bad key"}')
        server = self.serve([json_response("429 Too Many Requests", "slow down")])
        with self.assertRaises(JobError) as ctx:
            muse_http.muse_chat_request_to(server.base + "/chat/completions", KEY, "m", "hi", 5, None)
        self.assertEqual(str(ctx.exception), "Muse Model API returned 429 Too Many Requests: slow down")
        self.assertEqual(len(server.requests), 1)  # never retried
