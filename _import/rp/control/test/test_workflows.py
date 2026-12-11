"""Pinned ComfyUI workflow files."""

from __future__ import annotations

import unittest

from src.workflows.check import check_workflows


class WorkflowCheckTests(unittest.TestCase):
    def test_repo_workflows(self) -> None:
        report = check_workflows()
        names = [item["name"] for item in report["workflows"]]
        self.assertIn("card_art", names)
        card = next(item for item in report["workflows"] if item["name"] == "card_art")
        self.assertEqual(card["format"], "rp-comfy-segments@1")
        self.assertTrue(report["ok"], report["workflows"])


if __name__ == "__main__":
    unittest.main()
