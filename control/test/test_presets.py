"""Local preset file parser."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.artlab.presets import describe_presets, parse_presets, presets_path
from rp_host import needs_host


class PresetTests(unittest.TestCase):
    @needs_host("pipeline/data/generation/llm/presets.ini")
    def test_repo_file_lists_four_roles(self) -> None:
        text = presets_path().read_text(encoding="utf-8")
        names = [section["name"] for section in parse_presets(text)]
        self.assertEqual(
            names,
            [
                "qwen3.8-27b-q6-agent",
                "qwen3.5-9b-service",
                "qwen3.6-35b-a3b-fast",
                "qwen3.5-122b-a10b-big",
            ],
        )
        described = describe_presets()
        self.assertEqual(len(described), 4)
        self.assertIn("both GPUs", described[0]["role"])
        for item in described:
            self.assertIn("files_present", item)

    def test_missing_file_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "presets.ini"
            path.write_text("[demo]\nmodel = /no/such/model.gguf\n", encoding="utf-8")
            described = describe_presets(path)
        self.assertFalse(described[0]["files_present"])
        self.assertEqual(described[0]["model_present"], False)


if __name__ == "__main__":
    unittest.main()
