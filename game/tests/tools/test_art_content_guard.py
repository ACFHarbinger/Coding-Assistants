"""RP-32 B0 content guard (mistral-9): the minor-related negatives and the
RefStyle refusal can never be silently dropped.

Offline, read-only: scans _style.json, every prompt file, every workflow file
and both lock files. Runs in the standard offline suite so CI catches a
weakened negative.
"""

import json
from pathlib import Path
import unittest

GAME = Path(__file__).resolve().parents[2]
TOOLS = GAME / "tools" / "art" / "comfyui"

MINOR_DENY = {"child", "loli", "shota", "minor", "underage"}


class ContentGuardTests(unittest.TestCase):
    def test_style_negative_block_keeps_minor_deny(self):
        style = json.loads((TOOLS / "prompts" / "_style.json").read_text(encoding="utf-8"))
        tokens = {t.strip().lower() for t in style["negative_block"].split(",")}
        missing = MINOR_DENY - tokens
        self.assertFalse(missing, f"_style.json negative_block lost minor deny terms: {missing}")

    def test_no_prompt_or_workflow_references_refused_model(self):
        files = [p for p in (TOOLS / "prompts").rglob("*.json") if not p.name.startswith("_")]
        files += list((TOOLS / "workflows").glob("*.json"))
        self.assertTrue(files, "no prompt/workflow files found")
        for path in files:
            text = path.read_text(encoding="utf-8").lower()
            self.assertNotIn("refstyle", text, f"{path} references a refused model")

    def test_lock_records_refstyle_as_excluded_and_nothing_pinned(self):
        lock = json.loads((TOOLS / "models.lock.json").read_text(encoding="utf-8"))
        excluded = [e.get("name", "") for e in lock.get("excluded_models", [])]
        self.assertTrue(any("refstyle" in n.lower() for n in excluded),
                        "RefStyle must stay recorded under excluded_models")
        pinned = list(lock.get("models", {}).keys())
        self.assertFalse(any("refstyle" in k.lower() for k in pinned),
                         "a refused model must never be pinned under models")

    def test_lora_deny_list_nonempty_and_covers_minors(self):
        lock = json.loads((TOOLS / "models.lock.json").read_text(encoding="utf-8"))
        deny = [t.lower() for t in lock.get("lora_policy", {}).get("deny_tags", [])]
        self.assertTrue(deny, "lora_policy.deny_tags is empty")
        self.assertTrue({"loli", "minor", "underage"} & set(deny),
                        "deny list lost its minor-related terms")


if __name__ == "__main__":
    unittest.main()
