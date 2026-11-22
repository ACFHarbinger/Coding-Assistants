"""clip_metrics.py: aggregation, proposed-gate verdicts, prop probe, and CLI."""

from __future__ import annotations

import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "art" / "comfyui"
GAME = Path(__file__).resolve().parents[2]
REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(REPO_ROOT))

from PIL import Image  # noqa: E402

import clip_metrics  # noqa: E402

VC16_OGV = GAME / "art/concepts/romance/seraphine-sabine/courtyard-aftermath-vial-pilot.ogv"
VC16_STILL = GAME / "art/concepts/romance/seraphine-sabine/courtyard-aftermath.jpg"


def _solid(path: Path, size: tuple[int, int], value: int) -> Path:
    Image.new("RGB", size, (value, value, value)).save(path)
    return path


def _noise_with_flat_block(path: Path, block: tuple[int, int, int, int] | None) -> Path:
    """Gaussian-noise image (high detail everywhere) with an optional flat block."""
    image = Image.effect_noise((288, 384), 24).convert("RGB")
    if block is not None:
        flat = Image.new("RGB", (block[2] - block[0], block[3] - block[1]), (128, 128, 128))
        image.paste(flat, (block[0], block[1]))
    image.save(path)
    return path


class P95FloorTests(unittest.TestCase):
    def test_floor_rank_matches_thresholds_method(self):
        values = [float(i) for i in range(1, 13)]  # 12 samples like a VC16 flicker series
        # int(0.95 * 11) = 10 -> sorted[10] = 11.0
        self.assertEqual(clip_metrics.p95_floor(values), 11.0)
        self.assertEqual(clip_metrics.p95_floor([5.0]), 5.0)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            clip_metrics.p95_floor([])


class ScoreSampledTests(unittest.TestCase):
    def test_static_frames_are_zero(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _solid(tmp / "still.png", (288, 384), 96)
            frames = [_solid(tmp / f"f{i}.png", (288, 384), 96) for i in range(4)]
            score = clip_metrics.score_sampled(still, frames)
        self.assertEqual(score.flicker_median, 0.0)
        self.assertEqual(score.flicker_max, 0.0)
        self.assertFalse(score.smeared)
        self.assertEqual(score.smear_cells, 0)
        self.assertEqual(score.drift_median, 0.0)
        self.assertEqual(score.recolour_cells, 0.0)
        self.assertEqual(score.desat_cells, 0.0)

    def test_strobing_frames_fail_the_proposed_flicker_gate(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _solid(tmp / "still.png", (288, 384), 32)
            frames = [
                _solid(tmp / f"f{i}.png", (288, 384), 32 if i % 2 == 0 else 224) for i in range(5)
            ]
            score = clip_metrics.score_sampled(still, frames)
        self.assertIsNotNone(score.flicker_median)
        assert score.flicker_median is not None
        self.assertGreater(score.flicker_median, clip_metrics.PROPOSED_FLICKER_MEDIAN)
        verdicts = clip_metrics.evaluate_proposed(score)
        self.assertTrue(any("flicker median" in line and "FAIL" in line for line in verdicts))
        # uniform frames lose no detail: the smear gates stay out of the way
        self.assertFalse(score.smeared)

    def test_flat_block_on_noisy_still_is_smeared(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _noise_with_flat_block(tmp / "still.png", None)
            frames = [
                _noise_with_flat_block(tmp / f"f{i}.png", (48, 48, 120, 120)) for i in range(3)
            ]
            score = clip_metrics.score_sampled(still, frames)
        self.assertTrue(score.smeared)
        self.assertGreaterEqual(score.smear_cells, 4)

    def test_single_frame_has_no_flicker(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _solid(tmp / "still.png", (288, 384), 96)
            frame = _solid(tmp / "f0.png", (288, 384), 96)
            score = clip_metrics.score_sampled(still, [frame])
        self.assertIsNone(score.flicker_median)
        self.assertIsNone(score.flicker_p95)
        self.assertIsNone(score.flicker_max)
        self.assertEqual(score.frames, 1)

    def test_motion_median_is_the_flicker_series_median(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _solid(tmp / "still.png", (288, 384), 32)
            frames = [
                _solid(tmp / f"f{i}.png", (288, 384), 32 if i % 2 == 0 else 224) for i in range(5)
            ]
            score = clip_metrics.score_sampled(still, frames)
        self.assertEqual(score.motion_median, score.flicker_median)

    def test_static_take_fails_the_proposed_motion_floor(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _solid(tmp / "still.png", (288, 384), 96)
            frames = [_solid(tmp / f"f{i}.png", (288, 384), 96) for i in range(4)]
            score = clip_metrics.score_sampled(still, frames)
        verdicts = clip_metrics.evaluate_proposed(score)
        self.assertTrue(any("STATIC" in line for line in verdicts), verdicts)

    def test_moving_take_passes_the_motion_floor(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _solid(tmp / "still.png", (288, 384), 32)
            frames = []
            for i in range(5):
                frame = Image.new("RGB", (288, 384), (32, 32, 32))
                for x in range(20 + i * 40, 60 + i * 40):
                    for y in range(150, 190):
                        frame.putpixel((x, y), (235, 235, 235))
                path = tmp / f"m{i}.png"
                frame.save(path)
                frames.append(path)
            score = clip_metrics.score_sampled(still, frames)
        self.assertIsNotNone(score.motion_median)
        assert score.motion_median is not None
        self.assertGreaterEqual(score.motion_median, clip_metrics.PROPOSED_MOTION_FLOOR)
        verdicts = clip_metrics.evaluate_proposed(score)
        self.assertFalse(any("STATIC" in line for line in verdicts), verdicts)


class PropProbeTests(unittest.TestCase):
    def _frames(self, tmp: Path, growing: bool) -> list[Path]:
        frames = []
        for i in range(6):
            image = Image.new("L", (200, 120), 16)
            right = 40 + (i * 12 if growing else 0)
            for x in range(20, right):
                for y in range(40, 80):
                    image.putpixel((x, y), 235)
            path = tmp / f"p{i}.png"
            image.save(path)
            frames.append(path)
        return frames

    def test_growing_extent_is_flagged(self):
        with tempfile.TemporaryDirectory() as raw:
            frames = self._frames(Path(raw), growing=True)
            probe = clip_metrics.probe_prop(frames, (0.0, 0.0, 0.6, 1.0))
        self.assertTrue(probe.changing_extent)
        self.assertGreater(probe.extent_net, 0.1)
        self.assertGreater(probe.mean_extent_step, 0.0)

    def test_static_extent_is_steady(self):
        with tempfile.TemporaryDirectory() as raw:
            frames = self._frames(Path(raw), growing=False)
            probe = clip_metrics.probe_prop(frames, (0.0, 0.0, 0.6, 1.0))
        self.assertFalse(probe.changing_extent)
        self.assertAlmostEqual(probe.extent_net, 0.0, places=3)

    def test_box_out_of_range_raises(self):
        with tempfile.TemporaryDirectory() as raw:
            frames = self._frames(Path(raw), growing=False)
            with self.assertRaises(ValueError):
                clip_metrics.probe_prop(frames, (0.0, 0.0, 1.2, 1.0))


@unittest.skipUnless(VC16_OGV.is_file() and shutil.which("ffmpeg"), "needs VC16-2 and ffmpeg")
class Vc16ReproductionTests(unittest.TestCase):
    """The published thresholds.md numbers must reproduce on the pilot clip.

    Tolerances cover ffmpeg-version sampling differences; the values are
    deterministic on the pinned local ffmpeg.
    """

    def test_vc16_2_scores_match_thresholds_md(self):
        score, _ = clip_metrics.score_take(VC16_OGV, VC16_STILL)
        self.assertAlmostEqual(score.flicker_median or 0.0, 2.15, delta=0.15)
        self.assertAlmostEqual(score.flicker_p95 or 0.0, 3.60, delta=0.30)
        self.assertAlmostEqual(score.flicker_max or 0.0, 3.84, delta=0.30)
        self.assertAlmostEqual(score.drift_median, 6.65, delta=0.15)
        self.assertAlmostEqual(score.drift_max, 6.91, delta=0.30)
        self.assertAlmostEqual(score.recolour_cells, 55.0, delta=6.0)
        self.assertAlmostEqual(score.desat_cells, 35.0, delta=6.0)
        self.assertFalse(score.smeared)
        self.assertLessEqual(score.smear_cells, 2)

    def test_vc16_2_passes_the_proposed_gates(self):
        score, _ = clip_metrics.score_take(VC16_OGV, VC16_STILL)
        verdicts = "\n".join(clip_metrics.evaluate_proposed(score))
        self.assertNotIn("FAIL", verdicts)
        self.assertIn("in band", verdicts)


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class CliTests(unittest.TestCase):
    def test_static_ogv_end_to_end(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _solid(tmp / "still.png", (288, 384), 96)
            ogv = tmp / "take.ogv"
            encode = shutil.which("ffmpeg")
            assert encode is not None
            import subprocess

            proc = subprocess.run(
                [
                    encode,
                    "-y",
                    "-v",
                    "error",
                    "-loop",
                    "1",
                    "-i",
                    str(still),
                    "-t",
                    "2",
                    "-r",
                    "8",
                    "-c:v",
                    "libtheora",
                    "-q:v",
                    "6",
                    str(ogv),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = clip_metrics.main([str(ogv), "--still", str(still)])
            self.assertEqual(code, 0)
            self.assertIn("frames=", stdout.getvalue())
            self.assertIn("smeared=False", stdout.getvalue())

    def test_missing_still_is_exit_2(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = clip_metrics.main([str(tmp / "none.ogv"), "--still", str(tmp / "none.jpg")])
        self.assertEqual(code, 2)
        self.assertIn("clip_metrics:", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
