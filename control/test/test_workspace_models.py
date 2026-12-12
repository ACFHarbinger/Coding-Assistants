"""The model list (``workspace/models.py``, ``routes/models.py``) against fake ``opencode``,
``ollama`` and ``vibe`` executables on a temp ``PATH`` and a fake secret lookup. No real CLI
runs. Ported cases from ``client/providers.rs`` and ``client/http`` tests are named.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents.routes import models as models_routes
from src.agents.workspace import models
from src.shared.request import Request

OPENCODE_LISTING = """openai/gpt-4.1
deepseek/deepseek-chat
  deepseek/deepseek-reasoner

opencode/deepseek-v4-flash-free
bare-model
"""
OLLAMA_LISTING = """NAME            ID              SIZE      MODIFIED
llama3:8b       365c0bd3c000    4.7 GB    2 weeks ago

qwen2.5:7b      845dbda0ea48    4.7 GB    3 days ago
"""
VIBE_HELP = """usage: vibe [-h] [-p [TEXT]] [--output {text,json,streaming}]
            [--auto-approve] [--workdir DIR] [--trust]
"""


class FakeCliCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="ca-fake-cli-")
        self.addCleanup(tmp.cleanup)
        self.bin = Path(tmp.name)
        patcher = mock.patch.dict(os.environ, {"PATH": str(self.bin)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def fake(self, name: str, stdout: str | bytes = "", code: int = 0, stderr: str = "") -> None:
        data = self.bin / f"{name}.out"
        data.write_bytes(stdout if isinstance(stdout, bytes) else stdout.encode())
        (self.bin / f"{name}.err").write_text(stderr)
        script = self.bin / name
        script.write_text(f"#!/bin/sh\nwhile IFS= read -r line || [ -n \"$line\" ]; do printf '%s\\n' \"$line\"; done "
                          f"< '{data}'\nwhile IFS= read -r line; do printf '%s\\n' \"$line\" >&2; done < '{self.bin / f'{name}.err'}'\n"
                          f"exit {code}\n")
        script.chmod(0o755)


def no_secrets(_name: str) -> str | None:
    return None


class ListModelsTest(FakeCliCase):
    def test_all_cli_sources_in_rusts_order(self) -> None:
        self.fake("opencode", OPENCODE_LISTING)
        self.fake("ollama", OLLAMA_LISTING)
        self.fake("vibe", VIBE_HELP)
        self.assertEqual(models.list_models(secret=no_secrets), [
            "openai/gpt-4.1", "deepseek/deepseek-chat", "deepseek/deepseek-reasoner",
            "opencode/deepseek-v4-flash-free", "bare-model",
            "ollama/llama3:8b", "ollama/qwen2.5:7b",
            "mistral/mistral-medium-3.5", "mistral/devstral-small", "mistral/local",
        ])

    def test_missing_or_failing_clis_add_nothing(self) -> None:
        self.fake("opencode", OPENCODE_LISTING, code=1)
        self.fake("vibe", "usage: vibe [--setup]")
        self.assertEqual(models.list_models(secret=no_secrets), [])

    def test_vibe_flags_may_be_on_stderr_and_bad_utf8_drops_a_source(self) -> None:
        self.fake("opencode", b"deepseek/x\n\xff\n")
        self.fake("vibe", "", stderr=VIBE_HELP)
        self.assertEqual(models.list_models(secret=no_secrets),
                         ["mistral/mistral-medium-3.5", "mistral/devstral-small", "mistral/local"])

    def test_keys_add_fixed_rows(self) -> None:
        keys = {"MODEL_API_KEY": "presence-flag-not-a-secret", "OPENAI_API_KEY": "  ",
                "OPENROUTER_API_KEY": "or-key", "XAI_API_KEY": "xai-key"}
        self.assertEqual(models.list_models(secret=keys.get), [
            "muse/muse-spark-1.3",
            "openrouter/openai/gpt-4o-mini", "openrouter/openai/gpt-4o", "openrouter/anthropic/claude-3.5-sonnet",
            "grok-bot/grok-4.6", "grok-bot/grok-4", "grok-bot/grok-3-mini",
        ])
        # resolve_grok_bot_key: a blank-but-set GROK_BOT_API_KEY wins and is not authenticated.
        blank = {"GROK_BOT_API_KEY": " ", "XAI_API_KEY": "xai-key", "OPENAI_API_KEY": "sk"}
        self.assertEqual(models.list_models(secret=blank.get), ["openai/gpt-4o", "openai/gpt-4o-mini"])

    def test_default_secret_reads_the_environment(self) -> None:
        # clear=True: a key exported in the caller's shell must not leak in (or the rows change).
        with mock.patch.dict(os.environ, {"PATH": os.environ["PATH"], "OPENAI_API_KEY": "sk-test"}, clear=True):
            self.assertEqual(models.list_models(), ["openai/gpt-4o", "openai/gpt-4o-mini"])

    def test_grouping_matches_get_available_models(self) -> None:
        self.fake("opencode", OPENCODE_LISTING)
        self.fake("ollama", OLLAMA_LISTING)
        with mock.patch.object(models_routes, "SECRET", {"OPENROUTER_API_KEY": "k"}.get):
            grouped = models_routes.get_available_models(Request(args=(), query={}))
        self.assertEqual(grouped, {
            "openai": ["gpt-4.1"],
            "deepseek": ["deepseek-chat", "deepseek-reasoner"],
            "opencode": ["deepseek-v4-flash-free", "bare-model"],
            "ollama": ["llama3:8b", "qwen2.5:7b"],
            "openrouter": ["openai/gpt-4o-mini", "openai/gpt-4o", "anthropic/claude-3.5-sonnet"],
        })
        self.assertEqual(models.group_models(["MiXeD/One", "x"]), {"mixed": ["One"], "opencode": ["x"]})

    def test_a_hung_cli_times_out(self) -> None:
        (self.bin / "opencode").write_text("#!/bin/sh\nwhile :; do :; done\n")
        (self.bin / "opencode").chmod(0o755)
        with mock.patch.object(models, "RUN_TIMEOUT", 0.2):
            self.assertEqual(models.list_models(secret=no_secrets), [])


class HelperTest(unittest.TestCase):
    def test_deepseek_models_come_from_opencode_listing_not_hardcoded_secrets(self) -> None:
        # providers.rs: deepseek_models_come_from_opencode_listing_not_hardcoded_secrets
        listing = ("openai/gpt-4.1\ndeepseek/deepseek-chat\ndeepseek/deepseek-reasoner\n"
                   "opencode/deepseek-v4-flash-free\ndeepseek/deepseek-v4-flash\n")
        deepseek = [line[len("deepseek/"):] for line in models.parse_opencode_models(listing)
                    if line.startswith("deepseek/") and line != "deepseek/"]
        self.assertEqual(deepseek, ["deepseek-chat", "deepseek-reasoner", "deepseek-v4-flash"])

    def test_vibe_help_requires_programmatic_flags(self) -> None:
        # providers.rs: vibe_help_requires_programmatic_flags
        self.assertTrue(models.vibe_programmatic_supported(VIBE_HELP))
        self.assertFalse(models.vibe_programmatic_supported("usage: vibe [--setup]"))


if __name__ == "__main__":
    unittest.main()
