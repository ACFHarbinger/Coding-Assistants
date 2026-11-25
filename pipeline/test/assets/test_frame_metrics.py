"""frame_metrics.py: the stills checks, shared with clip scoring, keep their defaults."""

from __future__ import annotations

import inspect
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.images import character_sheet, frame_metrics  # noqa: E402


def _solid(path: Path, rgb: tuple[int, int, int]) -> Path:
    from PIL import Image

    Image.new("RGB", (80, 80), rgb).save(path)
    return path


class SharedMetricTests(unittest.TestCase):
    def test_stills_names_are_the_shared_functions(self):
        self.assertIs(character_sheet.chroma_patches, frame_metrics.chroma_patches)
        self.assertIs(character_sheet.colour_drift, frame_metrics.colour_drift)
        self.assertIs(character_sheet.soft_cells, frame_metrics.soft_cells)
        self.assertIs(character_sheet.smeared, frame_metrics.smeared)
        self.assertEqual(
            inspect.signature(frame_metrics.chroma_patches).parameters["ratio"].default,
            0.6,
        )

    def test_identical_frames_do_not_flicker_or_desaturate(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            frame = _solid(root / "a.png", (200, 20, 20))
            score = frame_metrics.score_frames(frame, [frame, frame])
        self.assertEqual(score.flicker_median, 0.0)
        self.assertEqual(score.flicker_p95, 0.0)
        self.assertFalse(score.smeared)
        self.assertEqual(score.desat_cells, 0.0)
        self.assertEqual(score.recolour_cells, 0.0)

    def test_a_vivid_to_grey_block_is_desaturated_at_the_default_ratio(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            lock = _solid(root / "lock.png", (200, 20, 20))
            faded = _solid(root / "faded.png", (80, 80, 80))
            self.assertTrue(frame_metrics.chroma_patches(lock, faded))
            self.assertFalse(frame_metrics.chroma_patches(lock, lock))
            score = frame_metrics.score_frames(lock, [lock, faded])
        self.assertGreater(score.flicker_median or 0.0, 1.0)
        self.assertGreater(score.desat_cells, 0.0)


if __name__ == "__main__":
    unittest.main()
