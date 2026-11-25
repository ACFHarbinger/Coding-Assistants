#!/usr/bin/env python3
"""Tests for idle_loops.py (synthetic lavfi clips; skip without ffmpeg)."""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
for _p in (HERE, REPO_ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from _synthetic_clips import HAVE_FFMPEG, make_clip, probe  # noqa: E402

from pipeline.src.assets.animation import idle_loops, loop_seam  # noqa: E402


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg/ffprobe not available")
class MakeLoopTests(unittest.TestCase):
    def test_loop_written_with_crossfade_tail(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            src = make_clip(root / "take_fast.ogv")
            out = idle_loops.make_loop(src, 3)
            self.assertEqual(out.name, "take_fast.loop.ogv")
            self.assertEqual(probe(out)[2], 8)
            (root / "a").mkdir()
            (root / "b").mkdir()
            a = loop_seam.decode_frames(src, root / "a")
            b = loop_seam.decode_frames(out, root / "b")
            self.assertEqual(len(a), len(b))
            # Frames before the tail are untouched; the last frame returns to frame 0.
            self.assertLess(loop_seam.mean_abs_diff(a[1], b[1]), 3.0)
            self.assertLess(loop_seam.mean_abs_diff(b[0], b[-1]), 3.0)
            self.assertLess(
                loop_seam.mean_abs_diff(b[0], b[-1]), loop_seam.mean_abs_diff(a[0], a[-1])
            )


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg/ffprobe not available")
class MainTests(unittest.TestCase):
    def run_main(self, root, verdicts):
        def fake_eval(take, *_a, **_k):
            return {"take": take.name, "recommended": verdicts[take.name]}

        argv = sys.argv
        sys.argv = ["idle_loops", str(root)]
        buf = io.StringIO()
        try:
            with (
                mock.patch.object(loop_seam, "evaluate_take", fake_eval),
                contextlib.redirect_stdout(buf),
            ):
                rc = idle_loops.main()
        finally:
            sys.argv = argv
        return rc, buf.getvalue()

    def test_recommended_take_gets_loop_and_reject_is_skipped(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "strike").mkdir()
            good = make_clip(root / "strike" / "strike_a-guard_idle-alert_seed1_fast.ogv")
            bad = make_clip(root / "strike" / "strike_a-guard_idle-alert_seed2_fast.ogv")
            rc, text = self.run_main(root, {good.name: 4, bad.name: None})
            self.assertEqual(rc, 0)
            self.assertTrue(good.with_name(good.stem + ".loop.ogv").exists())
            self.assertFalse(bad.with_name(bad.stem + ".loop.ogv").exists())
            self.assertIn(f"REJECT {bad.name}", text)
            self.assertIn("loop n=4", text)
            self.assertIn("1 loop file(s), 1 rejected", text)


if __name__ == "__main__":
    unittest.main()
