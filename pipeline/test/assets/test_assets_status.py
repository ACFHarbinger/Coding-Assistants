import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.registry import assets_status  # noqa: E402


class AssetsStatusTests(unittest.TestCase):
    ROWS = [
        {"id": "a", "kind": "ui_icon", "status": "locked"},
        {"id": "b", "kind": "ui_icon", "status": "draft"},
        {"id": "c", "kind": "clip", "status": "draft"},
    ]

    def test_counts_by_kind_and_status(self) -> None:
        table = assets_status.summarise(self.ROWS)
        self.assertEqual(table["ui_icon"]["draft"], 1)
        self.assertEqual(table["clip"]["draft"], 1)

    def test_render_lists_drafts(self) -> None:
        text = assets_status.render(self.ROWS, drafts=True)
        self.assertIn("2 draft row(s)", text)
        self.assertIn("ui_icon: b", text)


if __name__ == "__main__":
    unittest.main()
