"""Harness model catalogs (``src-tauri/src/commands/settings/harness_models.rs``).

The probes run fake ``opencode`` / ``agy`` / ``grok`` scripts from a temp ``PATH``; no real
CLI runs. Rust has no unit test for this file; the cases follow its source, and
``parse_opencode_models`` (``client/providers.rs``) as ``model_lines``.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from src.agents.settings import harness_models as hm

SLEEP = shutil.which("sleep") or "/bin/sleep"


class HarnessModelsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="ca-models-")
        self.addCleanup(tmp.cleanup)
        self.bin = Path(tmp.name)
        env = mock.patch.dict(os.environ, {"PATH": str(self.bin)})
        env.start()
        self.addCleanup(env.stop)
        hm.clear_cache()
        self.addCleanup(hm.clear_cache)

    def fake(self, name: str, body: str) -> Path:
        path = self.bin / name
        path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        path.chmod(0o755)
        return path

    def test_cli_models_come_first_then_missing_fallbacks(self) -> None:
        self.fake("grok", r"printf ' grok-5 \r\n\n grok-4\n'")
        found = hm.catalog("grok")
        self.assertEqual(found["models"], ["grok-5", "grok-4", "grok-4.6", "grok-3", "grok-3-mini", "grok-2"])
        self.assertEqual(found["effort_options"], ["low", "medium", "high"])
        self.assertEqual(found["harness"], "grok")

    def test_deepseek_keeps_only_its_models_from_opencode(self) -> None:
        self.fake("opencode", "printf 'openai/gpt-x\\ndeepseek/deepseek-chat\\ndeepseek/new\\n'")
        self.assertEqual(
            hm.catalog("deepseek")["models"],
            ["deepseek/deepseek-chat", "deepseek/new", "deepseek/deepseek-v4-flash", "deepseek/deepseek-reasoner"],
        )
        self.assertEqual(hm.catalog("opencode")["models"][:3], ["openai/gpt-x", "deepseek/deepseek-chat", "deepseek/new"])

    def test_gemini_reads_agy(self) -> None:
        self.fake("agy", "echo gemini-9")
        self.assertEqual(hm.catalog("gemini")["models"][:2], ["gemini-9", "gemini-3.7-flash-medium"])

    def test_missing_failing_or_empty_cli_gives_the_fallbacks(self) -> None:
        self.assertEqual(hm.catalog("grok")["models"], hm.fallback_models("grok"))
        self.fake("agy", "echo gemini-9; exit 3")
        self.assertEqual(hm.catalog("gemini")["models"], hm.fallback_models("gemini"))
        self.fake("opencode", "printf '\\n  \\n'")
        self.assertEqual(hm.catalog("opencode")["models"], hm.fallback_models("opencode"))

    def test_a_slow_cli_times_out(self) -> None:
        self.fake("grok", f"exec {SLEEP} 5")
        with mock.patch.object(hm, "PROBE_TIMEOUT_SECS", 0.3):
            began = time.monotonic()
            found = hm.catalog("grok")
        self.assertLess(time.monotonic() - began, 3)
        self.assertEqual(found["models"], hm.fallback_models("grok"))

    def test_a_forked_child_does_not_hold_the_probe_open(self) -> None:
        self.fake("grok", f"{SLEEP} 5 & echo grok-x; wait")
        with mock.patch.object(hm, "PROBE_TIMEOUT_SECS", 0.3):
            began = time.monotonic()
            found = hm.catalog("grok")
        self.assertLess(time.monotonic() - began, 3)
        self.assertEqual(found["models"], hm.fallback_models("grok"))

    def test_cache_until_refresh(self) -> None:
        self.fake("grok", "echo grok-a")
        self.assertEqual(hm.catalog("grok")["models"][0], "grok-a")
        self.fake("grok", "echo grok-b")
        self.assertEqual(hm.catalog("grok")["models"][0], "grok-a")
        self.assertEqual(hm.catalog("grok", refresh=True)["models"][0], "grok-b")
        self.assertEqual(hm.catalog("grok")["models"][0], "grok-b")
        # The cache hands out copies.
        hm.catalog("grok")["models"].clear()
        self.assertEqual(hm.catalog("grok")["models"][0], "grok-b")

    def test_unknown_and_unprobed_harnesses(self) -> None:
        self.assertEqual(hm.catalog("nope"), {"harness": "nope", "models": [], "effort_options": []})
        self.assertEqual(hm.catalog(" grok")["models"], [])  # the raw string, as Rust matches it
        self.assertEqual(hm.catalog("codex")["models"], hm.fallback_models("chat"))
        self.assertEqual(hm.catalog("claude")["effort_options"], ["low", "medium", "high", "max"])
        self.assertEqual(hm.catalog("vibe")["effort_options"], [])

    def test_all_catalogs_run_together_in_sorted_order(self) -> None:
        for name in ("opencode", "agy", "grok"):
            self.fake(name, f"exec {SLEEP} 5")
        with mock.patch.object(hm, "PROBE_TIMEOUT_SECS", 0.5):
            began = time.monotonic()
            found = hm.all_catalogs()
        # Four probes in parallel cost one timeout window, not four.
        self.assertLess(time.monotonic() - began, 1.8)
        self.assertEqual(list(found), ["chat", "claude", "deepseek", "gemini", "grok", "opencode", "vibe"])
        self.assertEqual(found["vibe"]["models"], hm.fallback_models("vibe"))

    def test_model_lines(self) -> None:
        self.assertEqual(hm.model_lines("a\r\n b \n\n\tc\t"), ["a", "b", "c"])
        self.assertEqual(hm.model_lines(""), [])


if __name__ == "__main__":
    unittest.main()
