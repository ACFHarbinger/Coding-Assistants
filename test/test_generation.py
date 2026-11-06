"""The generation/ setup stays tied to the model lock and the loopback binds."""

from __future__ import annotations

import csv
import json
import unittest
from pathlib import Path

from src.artlab.jobs import repo_root
from src.artlab.presets import parse_presets, presets_path


class GenerationTests(unittest.TestCase):
    def test_presets_and_ledger_match_the_lock(self) -> None:
        root = repo_root()
        names = [section["name"] for section in parse_presets(presets_path().read_text(encoding="utf-8"))]
        self.assertEqual(
            names,
            [
                "qwen3.8-27b-q6-agent",
                "qwen3.5-9b-service",
                "qwen3.6-35b-a3b-fast",
                "qwen3.5-122b-a10b-big",
            ],
        )
        self.assertEqual(presets_path(), root / "generation" / "llm" / "presets.ini")
        lock = json.loads((root / "game/tools/art/comfyui/models.lock.json").read_text(encoding="utf-8"))
        with (root / "generation/models-ledger.csv").open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual({row["lock_key"] for row in rows}, set(lock["models"]))
        for script in (
            root / "generation/comfyui/serve.sh",
            root / "generation/llm/serve-agent.sh",
            root / "generation/llm/serve-caption.sh",
        ):
            text = script.read_text(encoding="utf-8")
            self.assertNotIn("0.0.0.0", text)
            self.assertTrue(script.stat().st_mode & 0o111, script)
        link = root / "art/llm/presets.ini"
        self.assertTrue(link.is_symlink())
        self.assertEqual(Path(link).resolve(), presets_path().resolve())


if __name__ == "__main__":
    unittest.main()
