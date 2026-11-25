"""clip_arm_energy.py: joint loading, region boxes, aggregates, and CLI (T201)."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PIL import Image  # noqa: E402

from pipeline.src.assets.videos import clip_arm_energy  # noqa: E402


def fake_joints() -> dict[str, list[float]]:
    joints = {name: [0.5, 0.5] for name in clip_arm_energy.JOINTS_REQUIRED}
    joints["Rsho"] = [0.50, 0.30]
    joints["Relb"] = [0.40, 0.40]
    joints["Rwr"] = [0.30, 0.35]
    return joints


class LoadJointsTests(unittest.TestCase):
    def test_roundtrip_and_missing_joint(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "j.json"
            data = {"format": "rp-still-joints@1", "joints": fake_joints()}
            path.write_text(json.dumps(data), encoding="utf-8")
            loaded = clip_arm_energy.load_joints(path)
            self.assertEqual(loaded["Rsho"], [0.50, 0.30])
            del data["joints"]["Relb"]
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                clip_arm_energy.load_joints(path)

    def test_wrong_format_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "j.json"
            path.write_text(json.dumps({"format": "nope", "joints": fake_joints()}))
            with self.assertRaises(ValueError):
                clip_arm_energy.load_joints(path)


class RegionBoxTests(unittest.TestCase):
    def test_box_scales_and_pads(self):
        box = clip_arm_energy.region_box(fake_joints(), (400, 400), "arm_R")
        # xs: 0.30..0.50, ys: 0.30..0.40, pad = 0.05 * 400 = 20 px
        self.assertEqual((box.left, box.top, box.right, box.bottom), (100, 100, 221, 181))

    def test_box_clamps_to_frame(self):
        joints = fake_joints()
        joints["Rwr"] = [0.01, 0.02]
        box = clip_arm_energy.region_box(joints, (400, 400), "arm_R")
        self.assertEqual(box.left, 0)
        self.assertEqual(box.top, 0)


class RegionEnergyTests(unittest.TestCase):
    def test_static_region_is_zero(self):
        frames = [Image.new("RGB", (64, 64), (80, 80, 80)) for _ in range(4)]
        box = clip_arm_energy.RegionBox(8, 8, 40, 40)
        energy = clip_arm_energy.region_energy(frames, box)
        self.assertEqual(energy.max_step, 0.0)
        self.assertEqual(energy.f0max, 0.0)
        self.assertEqual(energy.jerkR, 0.0)

    def test_motion_outside_region_is_ignored(self):
        base = Image.new("RGB", (64, 64), (80, 80, 80))
        frames = []
        for i in range(4):
            frame = base.copy()
            # A bright square moves in the bottom-right corner only.
            for dx in range(48, 56):
                for dy in range(48, 56):
                    frame.putpixel((dx + i, dy), (255, 255, 255))
            frames.append(frame)
        box = clip_arm_energy.RegionBox(8, 8, 40, 40)
        energy = clip_arm_energy.region_energy(frames, box)
        self.assertEqual(energy.max_step, 0.0)

    def test_motion_inside_region_aggregates(self):
        frames = []
        for i in range(5):
            frame = Image.new("RGB", (64, 64), (80, 80, 80))
            for dx in range(16, 24):
                for dy in range(16, 24):
                    frame.putpixel((dx + i, dy), (255, 255, 255))
            frames.append(frame)
        box = clip_arm_energy.RegionBox(8, 8, 48, 48)
        energy = clip_arm_energy.region_energy(frames, box)
        # Each step shifts the 8x8 white square 1 px: 16 changed pixels of
        # |255-80| = 175 inside a 40x40 box -> per-channel mean 16*175/1600.
        expected_step = 16 * 175 / (40 * 40)
        self.assertAlmostEqual(energy.max_step, expected_step, places=2)
        self.assertAlmostEqual(energy.median_step, expected_step, places=2)
        self.assertGreaterEqual(energy.p95_step, energy.median_step)
        self.assertGreater(energy.f0max, energy.max_step)
        # Steps are perfectly steady, so the relative jerk is zero.
        self.assertEqual(energy.jerkR, 0.0)

    def test_percentile_nearest_rank(self):
        self.assertEqual(clip_arm_energy.percentile([1.0, 2.0, 3.0, 4.0], 95.0), 4.0)
        self.assertEqual(clip_arm_energy.percentile([], 95.0), 0.0)


class CliTests(unittest.TestCase):
    def test_empty_subject_dir_returns_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "strike").mkdir()
            joints_path = root / "j.json"
            joints_path.write_text(
                json.dumps({"format": "rp-still-joints@1", "joints": fake_joints()}),
                encoding="utf-8",
            )
            stderr = io.StringIO()
            argv = [str(root), "--subject", "strike", "--joints", str(joints_path)]
            with contextlib.redirect_stderr(stderr):
                self.assertEqual(clip_arm_energy.main(argv), 1)
            self.assertIn("no takes", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
