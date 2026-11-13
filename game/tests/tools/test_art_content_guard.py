"""RP-32 B0 content guard (mistral-9): the minor-related negatives and the
LoRA minor deny list can never be silently dropped.

Offline, read-only: scans _style.json and the lock file. Runs in the standard offline suite so CI catches a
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
        # Owner decision 2026-11-13: youthful is not a style negative. It
        # describes attractive or healthy-looking people, often older ones,
        # not child-like characters.
        self.assertNotIn("youthful", tokens)

    def test_lora_deny_list_nonempty_and_covers_minors(self):
        lock = json.loads((TOOLS / "models.lock.json").read_text(encoding="utf-8"))
        deny = [t.lower() for t in lock.get("lora_policy", {}).get("deny_tags", [])]
        self.assertTrue(deny, "lora_policy.deny_tags is empty")
        self.assertTrue({"loli", "minor", "underage"} & set(deny),
                        "deny list lost its minor-related terms")
        # Owner decision 2026-11-13: aged down goes to review at any rating
        # and is not a deny tag. youthful is not a style negative or a deny
        # tag: it describes attractive or healthy-looking people, often older
        # ones, not child-like characters. young is a review tag, not a
        # global hard deny.
        self.assertNotIn("aged down", deny)
        self.assertNotIn("youthful", deny)
        self.assertNotIn("young", deny)


if __name__ == "__main__":
    unittest.main()
