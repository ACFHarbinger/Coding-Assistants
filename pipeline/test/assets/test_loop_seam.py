#!/usr/bin/env python3
"""Unit tests for pipeline/src/assets/animation/loop_seam.py (T191, synthetic frames, no ffmpeg)."""

import contextlib
import io
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.animation import loop_seam  # noqa: E402


def solid(size, value):
    return loop_seam.Image.new("RGB", size, (value, value, value))


class CrossfadeSequenceTests(unittest.TestCase):
    def setUp(self):
        self.size = (8, 8)
        self.frames = [solid(self.size, 40 + i * 10) for i in range(6)]

    def test_zero_crossfade_returns_unchanged_copies(self):
        out = loop_seam.crossfade_sequence(self.frames, 0)
        self.assertEqual(len(out), len(self.frames))
        for got, src in zip(out, self.frames, strict=False):
            self.assertEqual(got.tobytes(), src.tobytes())
            self.assertIsNot(got, src)

    def test_last_frame_becomes_opening(self):
        out = loop_seam.crossfade_sequence(self.frames, 3)
        self.assertEqual(out[-1].tobytes(), self.frames[0].tobytes())

    def test_toward_ramp_matches_clip_player(self):
        n = 2
        out = loop_seam.crossfade_sequence(self.frames, n)
        length = len(self.frames)
        for step in range(n):
            toward = float(step + 1) / float(n)
            idx = length - n + step
            expected = loop_seam.blend_toward(self.frames[idx], self.frames[0], toward)
            self.assertEqual(out[idx].tobytes(), expected.tobytes())

    def test_crossfade_capped_at_length_minus_one(self):
        out = loop_seam.crossfade_sequence(self.frames, 99)
        self.assertEqual(out[-1].tobytes(), self.frames[0].tobytes())


class BlendAndDiffTests(unittest.TestCase):
    def test_blend_toward_clamps_weight(self):
        frame = solid((4, 4), 200)
        opening = solid((4, 4), 0)
        self.assertEqual(loop_seam.blend_toward(frame, opening, 2.0).tobytes(), opening.tobytes())
        self.assertEqual(loop_seam.blend_toward(frame, opening, -1.0).tobytes(), frame.tobytes())

    def test_mean_abs_diff_identical_and_opposite(self):
        a = solid((4, 4), 12)
        self.assertEqual(loop_seam.mean_abs_diff(a, a.copy()), 0.0)
        self.assertEqual(loop_seam.mean_abs_diff(a, solid((4, 4), 12 + 100)), 100.0)

    def test_body_baseline_excludes_wrap_step(self):
        frames = [solid((4, 4), 0), solid((4, 4), 10), solid((4, 4), 250)]
        # Only d(f0, f1) = 10 counts; the huge d(f1, f2) wrap step is excluded.
        self.assertAlmostEqual(loop_seam.body_baseline(frames), 10.0)


class MeasureAndRecommendTests(unittest.TestCase):
    def test_zero_row_reports_before_as_tail_step(self):
        frames = [solid((4, 4), 0), solid((4, 4), 50), solid((4, 4), 200)]
        row = loop_seam.measure_crossfade(frames, 0)
        self.assertEqual(row.crossfade, 0)
        self.assertAlmostEqual(row.before, 200.0)
        self.assertAlmostEqual(row.max_tail_step, 200.0)
        self.assertIsNone(row.tail_exposure)

    def test_recommend_zero_when_plain_seam_is_natural(self):
        base = [solid((4, 4), 0), solid((4, 4), 10)] * 5
        frames = [*base, base[0].copy()]
        rec, rows, baseline = loop_seam.recommend(frames)
        self.assertEqual(rec, 0)
        self.assertAlmostEqual(baseline, 10.0)
        self.assertEqual(len(rows), len(loop_seam.DEFAULT_CANDIDATES))

    def test_recommend_blends_a_single_frame_jump(self):
        frames = [solid((4, 4), 80)] * 7 + [solid((4, 4), 255)]
        rec, rows, _ = loop_seam.recommend(frames)
        self.assertEqual(rec, min(n for n in loop_seam.DEFAULT_CANDIDATES if n > 0))
        before = {row.crossfade: row for row in rows}[0]
        self.assertAlmostEqual(before.before, 175.0)

    def test_recommend_rejects_a_flare_tail(self):
        # Three-frame terminal flare: the fade ghosts it over the close at
        # every candidate length, so no crossfade qualifies.
        frames = [solid((4, 4), 20 + i) for i in range(6)] + [
            solid((4, 4), 255),
            solid((4, 4), 255),
            solid((4, 4), 255),
        ]
        rec, rows, _ = loop_seam.recommend(frames)
        self.assertIsNone(rec)
        self.assertEqual([row.crossfade for row in rows], list(loop_seam.DEFAULT_CANDIDATES))

    def test_recommend_respects_candidate_list(self):
        frames = [solid((4, 4), 80)] * 7 + [solid((4, 4), 255)]
        rec, rows, _ = loop_seam.recommend(frames, candidates=(0, 8))
        self.assertEqual(rec, 8)
        self.assertEqual([row.crossfade for row in rows], [0, 8])


class CliTests(unittest.TestCase):
    def test_no_takes_is_an_argparse_error(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as ctx:
            loop_seam.main([])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("no takes", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
