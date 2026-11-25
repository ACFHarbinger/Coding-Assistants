"""clip_metrics.py: aggregation, proposed-gate verdicts, prop probe, and CLI."""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
GAME = REPO_ROOT / "game"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PIL import Image, ImageDraw  # noqa: E402

from pipeline.src.assets.videos import clip_metrics  # noqa: E402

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


class BladeSplitTests(unittest.TestCase):
    def test_blade_box_from_wrists_pads_and_clamps(self):
        box = clip_metrics.blade_box_from_wrists([[0.3, 0.4], [0.5, 0.6]], pad=0.1)
        for got, want in zip(box, (0.2, 0.3, 0.6, 0.7), strict=True):
            self.assertAlmostEqual(got, want)
        edge = clip_metrics.blade_box_from_wrists([[0.02, 0.95]], pad=0.1)
        for got, want in zip(edge, (0.0, 0.85, 0.12, 1.0), strict=True):
            self.assertAlmostEqual(got, want)

    def test_blade_box_from_guide_reads_track(self):
        import json as jsonlib

        with tempfile.TemporaryDirectory() as raw:
            guide = Path(raw) / "guide.json"
            guide.write_text(
                jsonlib.dumps({"wrist_track": {"Rwr": [[0.3, 0.4], [0.5, 0.6]]}}),
                encoding="utf-8",
            )
            for got, want in zip(
                clip_metrics.blade_box_from_guide(guide) or (), (0.2, 0.3, 0.6, 0.7), strict=True
            ):
                self.assertAlmostEqual(got, want)
            guide.write_text(jsonlib.dumps({"checklist": {}}), encoding="utf-8")
            self.assertIsNone(clip_metrics.blade_box_from_guide(guide))

    def test_split_smear_cells_partitions_by_box(self):
        cells = [(2, 2), (3, 2), (10, 12)]
        box = (0.1, 0.1, 0.4, 0.3)  # covers columns 1-4, rows 1-4 on a 12x16 grid
        blade, body = clip_metrics.split_smear_cells(cells, box)
        self.assertEqual(blade, [(2, 2), (3, 2)])
        self.assertEqual(body, [(10, 12)])

    def test_score_sampled_splits_blade_and_body_smear(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _noise_with_flat_block(tmp / "still.png", None)
            frame = Image.open(still)
            for x in range(60, 120):  # flat block inside the blade box
                for y in range(60, 120):
                    frame.putpixel((x, y), (128, 128, 128))
            for x in range(200, 240):  # flat block outside the blade box
                for y in range(300, 340):
                    frame.putpixel((x, y), (128, 128, 128))
            frame.save(tmp / "f0.png")
            score = clip_metrics.score_sampled(
                still, [tmp / "f0.png"], blade_box=(0.15, 0.12, 0.45, 0.36)
            )
        self.assertTrue(score.smeared)
        self.assertIsNotNone(score.smear_cells_blade)
        self.assertIsNotNone(score.smear_cells_body)
        assert score.smear_cells_blade is not None
        assert score.smear_cells_body is not None
        self.assertGreaterEqual(score.smear_cells_blade, 1)
        self.assertGreaterEqual(score.smear_cells_body, 1)
        self.assertEqual(score.smear_cells_blade + score.smear_cells_body, score.smear_cells)

    def test_score_sampled_without_box_keeps_split_none(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _solid(tmp / "still.png", (288, 384), 96)
            frames = [_solid(tmp / f"f{i}.png", (288, 384), 96) for i in range(3)]
            score = clip_metrics.score_sampled(still, frames)
        self.assertIsNone(score.smear_cells_blade)
        self.assertIsNone(score.smear_cells_body)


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


class TextureProbeTests(unittest.TestCase):
    """T132 stipple probe: clean cel art vs the 2px "point cloud" lattice."""

    def _cel(self, path: Path, stipple: bool, size: tuple[int, int] = (288, 384)) -> Path:
        """Flat cel fills with outlines and sparse 1px detail (hair-strand
        texture), optionally drowned in a 2px checkerboard stipple."""
        image = Image.new("RGB", size, (242, 240, 248))
        draw = ImageDraw.Draw(image)
        for box in ((60, 40, 140, 200), (150, 60, 220, 190), (90, 210, 200, 330)):
            draw.rectangle(box, outline=(24, 24, 34))
        pixels = image.load()
        assert pixels is not None
        for y in range(1, size[1] - 1):
            for x in range(1, size[0] - 1):
                if (x * 7 + y * 13) % 43 == 0:
                    pixels[x, y] = (24, 24, 34)
                elif stipple and (x + y) % 2 == 0:
                    pixels[x, y] = (202, 200, 208)  # 40 below the base fill
        image.save(path)
        return path

    def test_stipple_energy_separates_cel_from_point_cloud(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            clean = self._cel(tmp / "clean.png", stipple=False)
            noisy = self._cel(tmp / "noisy.png", stipple=True)
            box = (0.0, 0.0, 1.0, 1.0)
            clean_e = clip_metrics.texture_energy(clean, box)
            noisy_e = clip_metrics.texture_energy(noisy, box)
        self.assertLess(clean_e, 0.1)
        self.assertGreater(noisy_e, 0.5)
        self.assertGreater(noisy_e, 5 * clean_e)

    def test_score_sampled_ratio_fails_point_cloud_frames(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = self._cel(tmp / "still.png", stipple=False)
            frames = [self._cel(tmp / f"f{i}.png", stipple=True) for i in range(4)]
            score = clip_metrics.score_sampled(still, frames, texture_box=(0.0, 0.0, 1.0, 1.0))
        assert score.texture_ratio_p95 is not None
        self.assertGreater(score.texture_ratio_p95, clip_metrics.PROPOSED_TEXTURE_RATIO)
        verdicts = clip_metrics.evaluate_proposed(score)
        self.assertTrue(any("texture ratio" in line and "FAIL" in line for line in verdicts))

    def test_score_sampled_clean_frames_pass_the_texture_gate(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = self._cel(tmp / "still.png", stipple=False)
            frames = [self._cel(tmp / f"f{i}.png", stipple=False) for i in range(4)]
            score = clip_metrics.score_sampled(still, frames, texture_box=(0.0, 0.0, 1.0, 1.0))
        assert score.texture_ratio_p95 is not None
        self.assertAlmostEqual(score.texture_ratio_p95, 1.0, delta=0.1)
        verdicts = clip_metrics.evaluate_proposed(score)
        self.assertTrue(any("texture ratio" in line and "pass" in line for line in verdicts))

    def test_score_sampled_without_texture_box_keeps_texture_none(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _solid(tmp / "still.png", (288, 384), 96)
            frames = [_solid(tmp / f"f{i}.png", (288, 384), 96) for i in range(3)]
            score = clip_metrics.score_sampled(still, frames)
        self.assertIsNone(score.texture_still)
        self.assertIsNone(score.texture_ratio_p95)
        self.assertIsNone(score.texture_ratio_max)

    def test_still_is_measured_at_frame_size(self):
        # the lock still is 864x1152 while takes are 480x640; the size=
        # plumbing must measure it exactly as the frame-sized downscale
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            big = self._cel(tmp / "big.png", stipple=False, size=(576, 768))
            from PIL import Image

            with Image.open(big) as source:
                source.resize((288, 384), Image.Resampling.BILINEAR).save(tmp / "small.png")
            box = (0.0, 0.0, 1.0, 1.0)
            resized = clip_metrics.texture_energy(big, box, size=(288, 384))
            direct = clip_metrics.texture_energy(tmp / "small.png", box)
        self.assertAlmostEqual(resized, direct, places=12)

    def test_auto_texture_box_only_for_the_recorded_still(self):
        box = clip_metrics._auto_texture_box(Path("anywhere/measured_cut-locked.jpg"))
        self.assertIsNotNone(box)
        self.assertIsNone(clip_metrics._auto_texture_box(Path("courtyard-aftermath.jpg")))
        original = clip_metrics.DEFAULT_TEXTURE_JOINTS
        try:
            clip_metrics.DEFAULT_TEXTURE_JOINTS = Path("/nonexistent/joints.json")
            self.assertIsNone(clip_metrics._auto_texture_box(Path("measured_cut-locked.jpg")))
        finally:
            clip_metrics.DEFAULT_TEXTURE_JOINTS = original

    def test_body_box_from_joints_pads_and_validates(self):
        with tempfile.TemporaryDirectory() as raw:
            joints = Path(raw) / "j.json"
            joints.write_text(
                json.dumps(
                    {
                        "format": "rp-still-joints@1",
                        "joints": {"nose": [0.5, 0.5], "Rank": [0.4, 0.9]},
                    }
                ),
                encoding="utf-8",
            )
            box = clip_metrics.body_box_from_joints(joints, pad=0.06)
            for got, want in zip(box, (0.34, 0.44, 0.56, 0.96), strict=True):
                self.assertAlmostEqual(got, want)
            joints.write_text('{"format": "other"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                clip_metrics.body_box_from_joints(joints)


class ActionBandTests(unittest.TestCase):
    def _score(self, drift: float) -> clip_metrics.ClipScore:
        return clip_metrics.ClipScore(
            frames=5,
            flicker_median=1.0,
            flicker_p95=2.0,
            flicker_max=2.0,
            smeared=False,
            smear_cells=0,
            drift_median=drift,
            drift_p95=drift,
            drift_max=drift,
            recolour_cells=0.0,
            desat_cells=0.0,
            flicker_series=(1.0, 1.0, 1.0, 1.0),
            drift_series=(drift, drift, drift, drift, drift),
        )

    def test_action_flag_switches_the_drift_band(self):
        inside = clip_metrics.evaluate_proposed(self._score(12.0), action=True)
        self.assertTrue(any("action drift 12.00 in band 9-14" in line for line in inside), inside)
        over = clip_metrics.evaluate_proposed(self._score(15.5), action=True)
        self.assertTrue(any("action drift 15.50 over band" in line for line in over), over)
        under = clip_metrics.evaluate_proposed(self._score(6.0), action=True)
        self.assertTrue(any("action drift 6.00 under band" in line for line in under), under)

    def test_default_band_is_unchanged(self):
        lines = clip_metrics.evaluate_proposed(self._score(6.0))
        self.assertTrue(any("advisory drift 6.00 in band 5-7" in line for line in lines), lines)
        self.assertFalse(any("action drift" in line for line in lines), lines)


class MotionTrackTests(unittest.TestCase):
    """Synthesized frames: a 60x60 bright square moving on a dark canvas."""

    SIZE = (288, 384)
    SQUARE = 60

    def _frames(self, tmp: Path, xs: list[int]) -> list[Path]:
        frames = []
        for i, x in enumerate(xs):
            image = Image.new("L", self.SIZE, 16)
            for px in range(x, x + self.SQUARE):
                for py in range(150, 150 + self.SQUARE):
                    image.putpixel((px, py), 235)
            path = tmp / f"t{i}.png"
            image.save(path)
            frames.append(path)
        return frames

    def test_out_and_back_closes_the_loop(self):
        with tempfile.TemporaryDirectory() as raw:
            # steps of 12 keep every displacement under the 60px box width, so
            # the changed fraction grows monotonically instead of saturating
            frames = self._frames(Path(raw), [20, 32, 44, 56, 68, 56, 44, 32, 20])
            track = clip_metrics.track_motion(frames)
        self.assertEqual(track.changed_series[0], 0.0)
        # peak displacement 48 px: symmetric difference of two 60x60 boxes
        # with a 12 px overlap = 2 * 60 * 48 changed pixels
        expected_travel = 2 * self.SQUARE * 48 / (self.SIZE[0] * self.SIZE[1])
        self.assertAlmostEqual(track.travel, expected_travel, places=4)
        self.assertEqual(track.loop_gap, 0.0)
        self.assertTrue(track.closes_loop)
        self.assertAlmostEqual(track.peak_fraction, 4 / 8)

    def test_one_way_does_not_close_the_loop(self):
        with tempfile.TemporaryDirectory() as raw:
            frames = self._frames(Path(raw), [20, 32, 44, 56, 68])
            track = clip_metrics.track_motion(frames)
        self.assertAlmostEqual(track.loop_gap, track.travel)
        self.assertFalse(track.closes_loop)
        self.assertEqual(track.peak_index, len(frames) - 1)

    def test_settled_end_has_small_hold_step(self):
        with tempfile.TemporaryDirectory() as raw:
            frames = self._frames(Path(raw), [20, 70, 120, 170, 220, 220, 220, 220])
            track = clip_metrics.track_motion(frames)
        self.assertEqual(track.hold_step, 0.0)

    def test_empty_frames_raise(self):
        with self.assertRaises(ValueError):
            clip_metrics.track_motion([])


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

    def test_motion_track_and_action_flags_print_their_lines(self):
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
                code = clip_metrics.main(
                    [str(ogv), "--still", str(still), "--motion-track", "--action"]
                )
            self.assertEqual(code, 0)
            out = stdout.getvalue()
            self.assertIn("progress travel=", out)
            self.assertIn("action drift", out)


class FlatFillHfTests(unittest.TestCase):
    """M2 recalibration (Q12 row 2): flat-fill high-frequency energy."""

    def _flat(self, size=(64, 64), value=180):
        from PIL import Image

        return Image.new("L", size, value)

    def test_flat_image_has_zero_energy(self):
        self.assertEqual(clip_metrics.flat_fill_hf(self._flat()), 0.0)

    def test_salt_noise_on_flat_fill_raises_energy(self):
        # coarse pollution (compression salt, banding specks): a 3x3 median
        # passes a 2 px stipple lattice, which is texture_energy's job instead

        ref = self._flat()
        img = self._flat()
        px = img.load()
        assert px is not None
        for y in range(2, 62):
            for x in range(2, 62):
                if (x * 7 + y * 13) % 11 == 0:
                    px[x, y] = 120
        energy = clip_metrics.flat_fill_hf(img, ref)
        self.assertGreater(energy, 5.0)

    def test_line_art_not_counted_as_flat_fill(self):
        img = self._flat()
        px = img.load()
        assert px is not None
        for y in range(60):
            for x in range(60):
                if abs(y - x) < 2:
                    px[x, y] = 20
        self.assertLess(clip_metrics.flat_fill_hf(img), 0.5)

    def test_temporal_hf_variance(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for i, dirty in enumerate((False, False, True, False)):
                img = self._flat()
                if dirty:
                    px = img.load()
                    assert px is not None
                    for y in range(2, 62):
                        for x in range(2, 62):
                            if (x * 5 + y * 11) % 31 == 0:
                                px[x, y] = 120
                path = Path(tmp) / f"f{i:03d}.png"
                img.save(path)
                paths.append(path)
            ref = self._flat()
            ref_path = Path(tmp) / "ref.png"
            ref.save(ref_path)
            report = clip_metrics.temporal_hf(paths, (0.0, 0.0, 1.0, 1.0), reference=ref_path)
        self.assertEqual(len(report["series"]), 4)
        self.assertGreater(report["series"][2], report["series"][0])
        self.assertGreater(report["variance"], 0.0)


if __name__ == "__main__":
    unittest.main()
