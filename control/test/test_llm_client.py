"""``llm.llm`` (``LLMClient``, ``ModelConfig``, the rate limiter, each provider path) and
``llm.stream``. ``llm.rs`` and ``stream.rs`` have no Rust tests; the ``LLMClient`` and
``ModelConfig`` cases of ``endpoint_link.rs`` are ported here (through the attached-endpoint
seam), the rest follow the Rust code paths, with fake CLIs on a temp ``PATH`` and
``ScriptedServer`` for every HTTP provider."""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from unittest import mock

from src.agents.llm import llm, muse_http
from src.agents.llm.http.error import DirectHttpError
from src.agents.llm.llm import LLMClient, ModelConfig, ProviderLimiter
from src.agents.llm.stream import exit_status_text, stream_cli_child
from src.agents.secret.endpoint import endpoint_secret_key
from src.agents.secret.endpoint_url import ENDPOINT_URL_ERROR, validate_openai_compatible_endpoint
from src.agents.store import open_hub
from src.agents.store.text import trim
from src.shared.errors import JobError
from test_llm_support import DANGEROUS, LlmEnv, chunk, json_response, sse_response

DISCONNECTED_ENDPOINT = "OpenAI-compatible endpoint is disconnected. Connect it before running this role."
PRINT_ARGS = 'for a in "$@"; do printf "%s\\n" "$a"; done\n'


def fake_attached_endpoint(endpoint: str | None, state: str) -> str | None:
    """endpoint_link.rs ``attached_endpoint``, as the test double for the seam."""
    if endpoint is None or not trim(endpoint):
        return None
    if state == "disconnected":
        raise JobError(DISCONNECTED_ENDPOINT, 400)
    validate_openai_compatible_endpoint(endpoint)
    return trim(endpoint)


def config(provider: str = "ollama", model: str = "llama3", endpoint: str | None = None,
           state: str = "connected") -> ModelConfig:
    return ModelConfig(provider=provider, model=model, endpoint=endpoint, endpoint_state=state)


class ClientEnv(LlmEnv):
    def setUp(self) -> None:
        super().setUp()
        limiter = mock.patch.object(llm, "PROVIDER_LIMITER", ProviderLimiter())
        limiter.start()
        self.addCleanup(limiter.stop)
        self.client = LLMClient.new()
        self.work = self.root / "work"
        self.work.mkdir()

    def run_chat(self, cfg: ModelConfig, prompt: str = "hello", work_dir: str | None = None,
                 mcp: str | None = None, token: object = None) -> str:
        return self.client.chat_completion(cfg, prompt, work_dir, self.publish, "Developer", mcp, token)

    def with_seam(self) -> None:
        previous = llm.set_attached_endpoint(fake_attached_endpoint)
        self.addCleanup(llm.set_attached_endpoint, previous)


class EndpointSeamTest(ClientEnv):
    def test_disconnected_role_errors_before_any_provider_spawn(self) -> None:
        # endpoint_link.rs disconnected_role_errors_before_any_provider_spawn
        self.with_seam()
        marker = self.root / "spawned"
        self.fake_cli("ollama", f": > {marker}\n")
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config(endpoint="http://127.0.0.1:9/v1", state="disconnected"))
        self.assertEqual(str(ctx.exception), DISCONNECTED_ENDPOINT)
        self.assertFalse(marker.exists())

    def test_disconnected_openrouter_and_grok_bot_do_not_dispatch(self) -> None:
        # endpoint_link.rs disconnected_openrouter_and_grok_bot_do_not_dispatch
        self.with_seam()
        os.environ.update({"OPENROUTER_API_KEY": "k", "GROK_BOT_API_KEY": "k"})
        server = self.serve([json_response("200 OK", "{}")])
        for provider in ("openrouter", "grok-bot", "grok_bot"):
            with self.assertRaises(JobError) as ctx:
                self.run_chat(config(provider, endpoint=server.base, state="disconnected"))
            self.assertEqual(str(ctx.exception), DISCONNECTED_ENDPOINT, provider)
            with self.assertRaises(JobError) as ctx:
                self.run_chat(config(provider, endpoint="file:///tmp/model"))
            self.assertEqual(str(ctx.exception), ENDPOINT_URL_ERROR, provider)
        self.assertFalse(server.accepted.is_set())

    def test_default_seam_refuses_an_endpoint_with_501_until_wired(self) -> None:
        # Control installs the real seam when it starts serving (lifecycle start hook), and an
        # earlier in-process server test may have done so: reset to the default first.
        previous = llm.set_attached_endpoint(None)
        self.addCleanup(llm.set_attached_endpoint, previous)
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config(endpoint="http://127.0.0.1:9/v1"))
        self.assertEqual((str(ctx.exception), ctx.exception.status), ("not ported yet: attached_endpoint", 501))
        self.fake_cli("ollama", "echo ran\n")
        self.assertEqual(self.run_chat(config(endpoint="   ")), "ran\n")
        self.assertIs(llm.set_attached_endpoint(None), llm._attached_endpoint_not_ported)

    def test_connected_endpoint_gets_a_direct_call_with_its_own_key(self) -> None:
        self.with_seam()
        server = self.serve([sse_response([chunk("a"), chunk("b"), "[DONE]"]),
                             sse_response([chunk("c"), "[DONE]"])])
        os.environ["OPENAI_API_KEY"] = "hosted-key-must-not-leak"
        os.environ[endpoint_secret_key(server.base)] = "slot-key"
        text = self.run_chat(config("opencode", "  ", endpoint=f" {server.base} "))
        self.assertEqual(text, "ab")
        head = server.requests[0].head.lower()
        self.assertIn("authorization: bearer slot-key", head)
        self.assertNotIn("hosted-key", head)
        self.assertEqual(server.requests[0].json()["model"], "gpt-4o")  # blank model: the default
        self.assertEqual(self.kinds(), [("stream", "a"), ("stream", "b"), ("response", "ab")])
        del os.environ[endpoint_secret_key(server.base)]
        self.assertEqual(self.run_chat(config("ollama", "m", endpoint=server.base)), "c")
        self.assertNotIn("authorization:", server.requests[1].head.lower())

    def test_missing_state_stays_connected_for_saved_roles(self) -> None:
        # endpoint_link.rs missing_state_stays_connected_for_saved_roles
        parsed = ModelConfig.from_json({"provider": "ollama", "model": "llama3",
                                        "endpoint": "http://127.0.0.1:11434/v1"})
        self.assertEqual(parsed.endpoint_state, "connected")
        self.assertEqual(fake_attached_endpoint(parsed.endpoint, parsed.endpoint_state), "http://127.0.0.1:11434/v1")


class ModelConfigTest(ClientEnv):
    def test_default_and_round_trip(self) -> None:
        default = ModelConfig()
        self.assertEqual((default.provider, default.model, default.endpoint_state), ("opencode", "big-pickle", "connected"))
        self.assertEqual(default.to_json(), {"provider": "opencode", "model": "big-pickle", "endpoint": None,
                                             "endpoint_state": "connected", "prompt_file": None, "rule_file": None,
                                             "workflow_file": None, "skill_file": None})
        value = {"provider": "openai", "model": "gpt-4o", "endpoint": None, "endpoint_state": "disconnected",
                 "prompt_file": "p.md", "rule_file": None, "workflow_file": "w.md", "skill_file": None, "extra": 1}
        parsed = ModelConfig.from_json(value)
        del value["extra"]
        self.assertEqual(parsed.to_json(), value)

    def test_from_json_refusals(self) -> None:
        for bad, text in (([], "expected struct ModelConfig"), ({"model": "m"}, "missing field `provider`"),
                          ({"provider": "p"}, "missing field `model`"),
                          ({"provider": 1, "model": "m"}, "`provider`"),
                          ({"provider": "p", "model": "m", "endpoint_state": "paused"}, "unknown variant"),
                          ({"provider": "p", "model": "m", "skill_file": 3}, "`skill_file`")):
            with self.assertRaises(JobError) as ctx:
                ModelConfig.from_json(bad)
            self.assertEqual(ctx.exception.status, 400)
            self.assertIn(text, str(ctx.exception))


class RateLimitTest(ClientEnv):
    def test_burst_of_three_then_one_a_second_per_key(self) -> None:
        now = [100.0]
        slept: list[float] = []

        def sleep(seconds: float) -> None:
            slept.append(seconds)
            now[0] += seconds

        limiter = ProviderLimiter(clock=lambda: now[0], sleep=sleep)
        for _ in range(3):
            self.assertIsNone(limiter.check_key("openai"))
        self.assertAlmostEqual(limiter.check_key("openai"), 1.0)
        self.assertIsNone(limiter.check_key("ollama"))
        limiter.wait("openai")
        self.assertEqual(slept, [1.0])
        now[0] += 10
        for _ in range(3):
            self.assertIsNone(limiter.check_key("openai"))

    def test_muse_and_meta_share_a_bucket_through_chat_completion(self) -> None:
        keys: list[str] = []
        with mock.patch.object(llm, "wait_for_rate_limit", keys.append):
            for provider in ("meta", "muse", " openai "):
                with self.assertRaises(JobError):
                    self.run_chat(config(provider))
        self.assertEqual(keys, ["muse", "muse", " openai "])


class CliPathTest(ClientEnv):
    def test_ollama_streams_stdout_and_logs_stderr(self) -> None:
        self.fake_cli("ollama", "echo warming >&2\n" + PRINT_ARGS + "pwd\n")
        text = self.run_chat(config(model="llama3"), DANGEROUS, str(self.work))
        self.assertEqual(text, f"run\nllama3\n{DANGEROUS}\n{self.work}\n")
        kinds = self.kinds()
        self.assertIn(("log", "warming\n"), kinds)
        self.assertEqual([c for k, c in kinds if k == "stream"], ["run\n", "llama3\n", f"{DANGEROUS}\n", f"{self.work}\n"])

    def test_ollama_failure_and_missing_binary(self) -> None:
        self.fake_cli("ollama", "echo partial\nexit 3\n")
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config())
        self.assertEqual(str(ctx.exception), "Ollama failed with status: exit status: 3.")
        (self.bin / "ollama").unlink()
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config())
        self.assertEqual(str(ctx.exception), "Failed to spawn ollama: No such file or directory (os error 2)")

    def test_cancel_kills_a_running_child(self) -> None:
        pid_file = self.root / "pid"
        self.fake_cli("ollama", f"echo $$ > {pid_file}\necho started\nexec /bin/sleep 30\n")
        token = threading.Event()

        def publish(topic: str, payload: dict) -> None:
            if payload["content"] == "started\n":
                token.set()  # the pid file is written before this line is printed

        started = time.monotonic()
        with self.assertRaises(JobError) as ctx:
            self.client.chat_completion(config(), "x", None, publish, "Developer", None, token)
        self.assertEqual((str(ctx.exception), ctx.exception.status), ("Task cancelled", 409))
        self.assertLess(time.monotonic() - started, 3)
        pid = int(pid_file.read_text())
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    def test_opencode_is_the_default_and_gets_the_mcp_config(self) -> None:
        self.fake_cli("opencode", PRINT_ARGS + 'printf "MCP=%s\\n" "$MCP_CONFIG_FILE"\n')
        text = self.run_chat(config("big", "pickle"), "do it", str(self.work), "mcp.json")
        self.assertEqual(text, f"run\ndo it\n-m\nbig/pickle\n--dir\n{self.work}\nMCP={self.work / 'mcp.json'}\n")
        text = self.run_chat(config("big", "pickle"), "do it", str(self.work), "/abs/mcp.json")
        self.assertTrue(text.endswith("MCP=/abs/mcp.json\n"))
        text = self.run_chat(config("big", "pickle"), "do it", None, "mcp.json")
        self.assertTrue(text.endswith("MCP=\n"))  # no work dir: no MCP_CONFIG_FILE

    def test_opencode_argument_and_deepseek_errors(self) -> None:
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config("deepseek", "chat"), "x", "relative")
        self.assertEqual(str(ctx.exception), "OpenCode --dir must be an absolute path")
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config("deepseek", "chat"))
        self.assertTrue(str(ctx.exception).startswith("DeepSeek (OpenCode) unavailable: opencode CLI is not "
                                                      "installed or failed to start (No such file or directory"))
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config("other", "m"))
        self.assertEqual(str(ctx.exception), "Failed to spawn opencode: No such file or directory (os error 2)")
        self.fake_cli("opencode", "exit 1\n")
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config("deepseek", "chat"))
        self.assertEqual(str(ctx.exception), "DeepSeek (OpenCode) failed with status: exit status: 1.")


VIBE_HELP = 'if [ "$1" = "--help" ]; then echo "usage: vibe [-p TEXT] [--output FMT] [--workdir DIR] [--trust]"; exit 0; fi\n'


class VibeTest(ClientEnv):
    def test_vibe_runs_with_the_key_and_model_in_its_environment(self) -> None:
        self.fake_cli("vibe", VIBE_HELP + PRINT_ARGS + 'printf "K=%s M=%s\\n" "$MISTRAL_API_KEY" "$VIBE_ACTIVE_MODEL"\n')
        os.environ["MISTRAL_API_KEY"] = "mistral-key"
        text = self.run_chat(config("mistral", "devstral-small"), "fix", str(self.work))
        self.assertEqual(text, f"-p\nfix\n--trust\n--output\ntext\n--auto-approve\n--workdir\n{self.work}\n"
                               "K=mistral-key M=devstral-small\n")

    def test_vibe_gets_a_vault_only_key_in_its_environment(self) -> None:
        # llm.rs vibe_completion: secret::resolve finds the saved key when the env has none. The
        # vault cipher runs in a worker, so the active backend is a stand-in that holds the key.
        from src.agents import secret
        from src.agents.secret.string import SecretString

        class Vault:
            def get(self, key: str) -> SecretString | None:
                return SecretString("vault-mistral-key") if key == "MISTRAL_API_KEY" else None

        self.fake_cli("vibe", VIBE_HELP + 'printf "K=%s\\n" "$MISTRAL_API_KEY"\n')
        self.assertNotIn("MISTRAL_API_KEY", os.environ)
        with mock.patch.object(secret, "active_backend", return_value=Vault()):
            text = self.run_chat(config("mistral", "devstral-small"), "fix", str(self.work))
        self.assertEqual(text, "K=vault-mistral-key\n")

    def test_vibe_availability_errors(self) -> None:
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config("vibe", "m"))
        self.assertEqual(str(ctx.exception), "Mistral (vibe) unavailable: vibe CLI is not installed or not on PATH "
                                             "(No such file or directory (os error 2)). Install Mistral Vibe and retry.")
        self.fake_cli("vibe", "exit 2\n")
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config("vibe", "m"))
        self.assertIn("(vibe --help exited exit status: 2)", str(ctx.exception))
        self.fake_cli("vibe", "echo 'usage: vibe [--setup]'\n")
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config("vibe", "m"))
        self.assertIn("does not advertise programmatic", str(ctx.exception))
        self.fake_cli("vibe", VIBE_HELP + "echo ok\n")
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config("vibe", "mistral-medium-3.5"))
        self.assertIn("not authenticated", str(ctx.exception))
        self.assertEqual(self.run_chat(config("vibe", "local")), "ok\n")
        (self.user_home / ".vibe").mkdir()
        (self.user_home / ".vibe" / ".env").write_text("MISTRAL_API_KEY=x\n")
        self.assertEqual(self.run_chat(config("vibe", "mistral-medium-3.5")), "ok\n")


class HttpPathTest(ClientEnv):
    def test_openai_needs_its_key(self) -> None:
        with self.assertRaises(DirectHttpError) as ctx:
            self.run_chat(config("openai", "gpt-4o"))
        self.assertEqual(ctx.exception.code(), "unauthenticated")
        self.assertEqual(self.bus, [])

    def test_openai_streams_and_records_usage(self) -> None:
        usage = {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7}
        server = self.serve([sse_response([chunk("Hi"), chunk(choices=False, usage=usage), "[DONE]"])])
        os.environ["OPENAI_API_KEY"] = "openai-key"
        with mock.patch.object(llm, "OPENAI_DEFAULT_BASE", server.base + "/v1"):
            self.assertEqual(self.run_chat(config("openai", "gpt-4o-mini")), "Hi")
        self.assertIn("authorization: bearer openai-key", server.requests[0].head.lower())
        self.assertEqual(self.kinds(), [("stream", "Hi"),
                                        ("usage", '{"completion_tokens":2,"prompt_tokens":5,"total_tokens":7}'),
                                        ("response", "Hi")])
        with open_hub() as hub:
            row = json.loads(hub.conn.execute("SELECT process_json FROM audit_events").fetchone()[0])
        self.assertEqual((row["provider"], row["model"], row["prompt_tokens"]), ("openai", "gpt-4o-mini", 5))

    def test_lm_studio_runs_without_a_key(self) -> None:
        server = self.serve([sse_response([chunk("local"), "[DONE]"])])
        with mock.patch.object(llm, "LM_STUDIO_DEFAULT_BASE", server.base):
            self.assertEqual(self.run_chat(config("lm-studio", "qwen")), "local")
        self.assertNotIn("authorization:", server.requests[0].head.lower())

    def test_muse_path(self) -> None:
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config("meta", "x"))
        self.assertIn("Muse (meta) unavailable: not authenticated", str(ctx.exception))
        token = threading.Event()
        token.set()
        with self.assertRaises(JobError) as ctx:
            self.run_chat(config("muse", "x"), token=token)
        self.assertEqual(str(ctx.exception), "Task cancelled")
        os.environ["MODEL_API_KEY"] = "LLM|1|abc"
        server = self.serve([json_response("200 OK", {"choices": [{"message": {"content": "spark"}}]})])
        with mock.patch.object(muse_http, "muse_chat_completions_url", lambda: server.base + "/v1/chat/completions"):
            self.assertEqual(self.run_chat(config("muse", " ")), "spark")
        self.assertEqual(server.requests[0].json()["model"], "muse-spark-1.3")
        self.assertIn("authorization: bearer llm|1|abc", server.requests[0].head.lower())
        self.assertEqual(self.kinds(), [("response", "spark")])

    def test_default_bus_is_the_control_event_stream(self) -> None:
        from src.agents import events
        self.fake_cli("ollama", "echo hi\n")
        self.client.chat_completion(config(), "x", None, None, "Planner", None, None)
        payloads = [e["payload"] for e in events.log().since(0)]
        self.assertEqual(payloads, [{"source": "Planner", "event_type": "stream", "content": "hi\n"}])


class ListModelsTest(ClientEnv):
    def test_list_models_reads_clis_and_keys(self) -> None:
        self.fake_cli("opencode", 'echo "deepseek/deepseek-chat"\necho\necho " openai/gpt-4.1 "\n')
        self.fake_cli("ollama", 'echo "NAME ID SIZE"\necho "llama3:latest abc 4GB"\n')
        self.fake_cli("vibe", VIBE_HELP)
        os.environ.update({"MODEL_API_KEY": "k", "OPENROUTER_API_KEY": "k"})
        self.assertEqual(self.client.list_models(), [
            "deepseek/deepseek-chat", "openai/gpt-4.1", "ollama/llama3:latest",
            "mistral/mistral-medium-3.5", "mistral/devstral-small", "mistral/local", "muse/muse-spark-1.3",
            "openrouter/openai/gpt-4o-mini", "openrouter/openai/gpt-4o", "openrouter/anthropic/claude-3.5-sonnet"])

    def test_nothing_installed_and_no_keys(self) -> None:
        self.assertEqual(self.client.list_models(), [])


class StreamChildTest(ClientEnv):
    def popen(self, script: str) -> subprocess.Popen:
        path = self.fake_cli("child", script)
        return subprocess.Popen([str(path)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE)

    def test_invalid_utf8_on_stdout_fails(self) -> None:
        child = self.popen("printf 'ok\\n\\377\\n'\n")
        with self.assertRaises(JobError) as ctx:
            stream_cli_child(child, self.publish, "S", None, "Child")
        self.assertEqual(str(ctx.exception), "stream did not contain valid UTF-8")
        self.assertEqual(self.kinds(), [("stream", "ok\n")])

    def test_signal_exit_and_last_line_without_newline(self) -> None:
        child = self.popen("printf 'tail'\nkill -9 $$\n")
        with self.assertRaises(JobError) as ctx:
            stream_cli_child(child, self.publish, "S", None, "Child")
        self.assertEqual(str(ctx.exception), "Child failed with status: signal: 9 (SIGKILL).")
        self.assertEqual(stream_cli_child(self.popen("printf 'tail'\n"), self.publish, "S", None, "C"), "tail")

    def test_bad_stderr_line_closes_stderr_so_a_noisy_child_is_not_blocked(self) -> None:
        # stream.rs: read_line fails on invalid UTF-8, the stderr task ends and drops the reader,
        # so the child's next stderr writes fail (EPIPE) instead of filling the pipe and hanging.
        child = self.popen(
            "trap '' PIPE\n"
            "printf '\\377 bad\\n' >&2\n"
            "i=0\n"
            "while [ $i -lt 10000 ]; do\n"
            "  printf '%0200d\\n' 0 >&2 2>/dev/null || break\n"
            "  i=$((i+1))\n"
            "done\n"
            "printf 'done\\n'\n")
        token = threading.Event()
        self.set_later(token, 10)
        started = time.monotonic()
        self.assertEqual(stream_cli_child(child, self.publish, "S", token, "Child"), "done\n")
        self.assertLess(time.monotonic() - started, 9)
        self.assertEqual(self.kinds(), [("stream", "done\n")])

    def test_exit_status_text(self) -> None:
        self.assertEqual(exit_status_text(0), "exit status: 0")
        self.assertEqual(exit_status_text(-15), "signal: 15 (SIGTERM)")
