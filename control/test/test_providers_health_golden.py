"""Health probes against ``fixtures/golden/parsers/health.json``, plus the live probes
against a temp home with a fake ``PATH`` lookup and secret lookup."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from golden_support import fixture_text, load_fixture
from src.agents.providers import health as hp
from src.agents.providers.deps import Deps
from src.agents.providers.quota.cursor import CursorAuthDetails
from src.agents.providers.quota.vibe_usage import VibeWhoamiFacts
from src.agents.store.jsontext import to_fixture_text

CHECKED = "<checkedAt>"


def run_probe(name: str, data: dict) -> dict:
    if name == "claude_health_from":
        out = hp.claude_health_from(data["installed"], data["credentials"])
    elif name == "cursor_health_with":
        out = hp.cursor_health_with(data["installed"], CursorAuthDetails(**data["auth"]))
    elif name == "muse_health_with":
        out = hp.muse_health_with(data["installed"], data["logged_in"])
    elif name == "kimi_health_with":
        out = hp.kimi_health_with(data["installed"], data["authenticated"])
    elif name == "qwen_health_with":
        out = hp.qwen_health_with(data["installed"], data["auth"])
    elif name in ("openai_health_with", "openrouter_health_with", "grok_bot_health_with"):
        out = getattr(hp, name)(data["has_key"])
    elif name == "hermes_health_from":
        out = hp.hermes_health_from(data["installed"], data["auth"])
    elif name == "mistral_health_with":
        out = hp.mistral_health_with(data["installed"], VibeWhoamiFacts(**data["whoami"]))
    elif name == "health":
        out = hp.health(hp.IDS[data["ids"]], data["installed"], data["authenticated"],
                        data["auth_expires_at"], data["detail"])
    else:
        raise AssertionError(f"unknown probe {name}")
    return {**out, "checkedAt": CHECKED}


def rebuild() -> object:
    doc = copy.deepcopy(load_fixture("parsers", "health.json"))
    for case in doc["cases"]:
        for sub in case["output"]:
            if case["name"] == "probes":
                sub["output"] = run_probe(sub["name"], sub["input"])
            elif case["name"] == "grok_token_present":
                sub["output"] = hp.grok_token_present(sub["input"])
            elif case["name"] == "logged_in_providers":
                sub["output"] = hp.logged_in_providers(sub["input"])
            elif case["name"] == "epoch_secs_to_iso":
                from src.agents.providers.values import epoch_secs_to_iso

                sub["output"] = epoch_secs_to_iso(sub["input"])
            else:
                raise AssertionError(case["name"])
    return doc


class HealthGoldenTest(unittest.TestCase):
    def test_fixture_byte_for_byte(self) -> None:
        self.assertEqual(to_fixture_text(rebuild()), fixture_text("parsers", "health.json"))


class HealthLiveTest(unittest.TestCase):
    """The probes that read disk, ``PATH`` and secrets, all faked."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.bins: set[str] = set()
        self.secrets: dict[str, str] = {}

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def deps(self) -> Deps:
        return Deps.offline(self.home, which=lambda name: self.home / name if name in self.bins else None,
                            secret=self.secrets.get)

    def write(self, rel: str, content: object) -> None:
        path = self.home / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")

    def test_all_health_order_and_shape_on_an_empty_home(self) -> None:
        rows = hp.all_health(self.deps())
        self.assertEqual([row["agentId"] for row in rows], list(hp.ALL_AGENT_IDS))
        for row in rows:
            self.assertEqual(set(row) - {"authExpiresAt"},
                             {"agentId", "provider", "harnessTitle", "installed", "authenticated",
                              "detail", "checkedAt"})
            self.assertRegex(row["checkedAt"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d.*\+00:00$")
        by_id = {row["agentId"]: row for row in rows}
        self.assertEqual(by_id["claude"]["detail"],
                         "Not logged in to Claude Code (no ~/.claude/.credentials.json)")
        self.assertEqual(by_id["chat"]["detail"], "`codex` was not found on PATH")
        self.assertIsNone(by_id["gemini"]["authenticated"])
        self.assertEqual(by_id["llamacpp"]["detail"], "No local runtime binary found on PATH "
                                                      "(looked for: llama-server, llama-cli, llama-run, llama)")
        self.assertFalse(by_id["deepseek"]["authenticated"])
        self.assertFalse(by_id["deepseek"]["installed"])
        self.assertIn("dsh is not installed", by_id["deepseek"]["detail"])

    def test_aliases_and_unknown_id(self) -> None:
        deps = self.deps()
        self.assertEqual(hp.probe(deps, "codex")["agentId"], "chat")
        self.assertEqual(hp.probe(deps, "vibe")["agentId"], "mistral")
        self.assertEqual(hp.probe(deps, "kimi-code")["agentId"], "kimi")
        self.assertEqual(hp.probe(deps, "grok_bot")["agentId"], "grok-bot")
        unknown = hp.probe(deps, "nope")
        self.assertEqual((unknown["provider"], unknown["harnessTitle"], unknown["detail"]),
                         ("unknown", "nope", "Unknown provider agent id"))

    def test_credentials_on_disk_and_in_the_secret_lookup(self) -> None:
        self.bins |= {"codex", "opencode", "kimi", "llama-cli", "qwen", "hermes"}
        self.write(".codex/auth.json", "{}")
        self.write(".kimi-code/config.toml", 'api_key = "sk-x"\n')
        self.write(".grok/auth.json", {"https://accounts.x.ai/sign-in": {"key": "x" * 20}})
        self.write(".config/muse/auth.json", {"providers": {"meta": {}}})
        self.write(".qwen/settings.json", {"env": {"QK": "v"}, "modelProviders": {"o": [{"envKey": "QK"}]}})
        self.write(".hermes/auth.json", {"providers": {"nous": {"access_token": "t"}}})
        self.secrets["XAI_API_KEY"] = "k"
        by_id = {row["agentId"]: row for row in hp.all_health(self.deps())}
        self.assertTrue(by_id["chat"]["authenticated"])
        self.assertTrue(by_id["kimi"]["authenticated"])
        self.assertTrue(by_id["grok"]["authenticated"])
        self.assertTrue(by_id["muse"]["authenticated"])
        self.assertTrue(by_id["qwen"]["authenticated"])
        self.assertTrue(by_id["hermes"]["authenticated"])
        self.assertTrue(by_id["grok-bot"]["authenticated"])
        self.assertFalse(by_id["opencode"]["authenticated"])
        self.assertEqual(by_id["llamacpp"]["detail"],
                         "Local runtime binary `llama-cli` is present; models run offline and unmetered")
        for row in by_id.values():
            self.assertNotIn("x" * 20, json.dumps(row))

    def test_unparseable_claude_credentials(self) -> None:
        self.write(".claude/.credentials.json", "{not json")
        row = hp.probe(self.deps(), "claude")
        self.assertIsNone(row["authenticated"])
        self.assertEqual(row["detail"], "~/.claude/.credentials.json is present but unparseable")


if __name__ == "__main__":
    unittest.main()
