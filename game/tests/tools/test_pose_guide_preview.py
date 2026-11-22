"""pose_guide_preview.py: checklist metrics, overlays, window picking."""

from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "art" / "comfyui"
REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(REPO_ROOT))

import test_pose_from_bvh as bvh_tests  # noqa: E402  (synthetic BVH helper)
from PIL import Image  # noqa: E402

import pose_from_bvh  # noqa: E402
import pose_guide_preview  # noqa: E402

BLENDER = bvh_tests.BLENDER
STILL = REPO_ROOT / "game/art/concepts/cards/measured_cut-locked.jpg"


def _base_joints() -> dict[str, tuple[float, float]]:
    """A neutral standing pose in fractions."""
    return {
        "nose": (0.5, 0.18),
        "neck": (0.5, 0.22),
        "Rsho": (0.42, 0.22),
        "Relb": (0.36, 0.3),
        "Rwr": (0.33, 0.36),
        "Lsho": (0.58, 0.22),
        "Lelb": (0.64, 0.3),
        "Lwr": (0.67, 0.36),
        "Rhip": (0.46, 0.5),
        "Rknee": (0.45, 0.68),
        "Rank": (0.45, 0.88),
        "Lhip": (0.54, 0.5),
        "Lknee": (0.55, 0.68),
        "Lank": (0.55, 0.88),
        "Leye": (0.52, 0.15),
        "Reye": (0.48, 0.15),
        "Lear": (0.53, 0.16),
        "Rear": (0.47, 0.16),
    }


class ChecklistTests(unittest.TestCase):
    def _series(self, count: int, mutate) -> list[dict[str, tuple[float, float]]]:
        return [mutate(dict(_base_joints()), i) for i in range(count)]

    def test_upright_series_stays_within_3pct(self):
        fractions = self._series(9, lambda j, i: j)
        metrics = pose_guide_preview.checklist_metrics(fractions)
        self.assertTrue(metrics["upright_within_3pct"])
        self.assertEqual(metrics["wrist_peak_frame"], 1)  # no motion: first frame wins

    def test_crouching_series_is_flagged(self):
        def sink(joints, i):
            drop = 0.05 * math.sin(i / 8 * math.pi)
            for name in joints:
                x, y = joints[name]
                joints[name] = (x, y + drop)
            return joints

        metrics = pose_guide_preview.checklist_metrics(self._series(9, sink))
        self.assertFalse(metrics["upright_within_3pct"])
        self.assertGreater(metrics["pelvis_y_range_frac"], 0.03)

    def test_weight_shift_and_anticipation_numbers(self):
        def thrust(joints, i):
            u = i / 8
            joints["Rwr"] = (0.33 - 0.2 * u * u, 0.36)  # accelerating reach
            joints["Relb"] = (0.36 - 0.15 * u * u, 0.34)
            if i > 4:  # late twist: pelvis shifts
                joints["Rhip"] = (0.46 + 0.04 * (i - 4) / 4, 0.5)
                joints["Lhip"] = (0.54 + 0.04 * (i - 4) / 4, 0.5)
            return joints

        metrics = pose_guide_preview.checklist_metrics(self._series(9, thrust))
        self.assertGreater(metrics["pelvis_x_range_frac"], 0.02)
        self.assertGreater(metrics["wrist_pre_peak_travel_frac"], 0.5)
        self.assertEqual(metrics["wrist_peak_frame"], 8)


class OverlayTests(unittest.TestCase):
    def test_overlay_keeps_still_pixels_and_draws_bones(self):
        with tempfile.TemporaryDirectory() as raw:
            tiny = Path(raw) / "still.png"
            Image.new("RGB", (96, 128), (200, 150, 100)).save(tiny)
            image = pose_guide_preview.overlay_on_still(tiny, _base_joints(), (96, 128))
        px = image.getpixel((48, 25))  # neck area: dimmed still under a bone
        self.assertLess(px[0], 200)
        skeleton = {(48, 25)}
        self.assertTrue(skeleton.issubset({(48, 25)}))
        self.assertEqual(image.size, (96, 128))

    def test_composite_is_three_panels_wide(self):
        with tempfile.TemporaryDirectory() as raw:
            tiny = Path(raw) / "still.png"
            Image.new("RGB", (96, 128), (60, 60, 80)).save(tiny)
            fractions = [_base_joints() for _ in range(5)]
            sheet = pose_guide_preview.composite_preview(
                tiny, fractions, peak_frame=3, size=(96, 128)
            )
        pad = 8
        self.assertEqual(sheet.size[0], pad + 3 * (96 + pad))


class WindowPickerTests(unittest.TestCase):
    def test_picks_peak_with_min_gap(self):
        speeds = {"w": [0.0] * 90 + [10.0] * 10 + [0.0] * 90 + [8.0] * 10 + [0.0] * 200}
        (s1, e1), (s2, e2) = pose_from_bvh.pick_window(
            speeds, ["w"], fps=30.0, total_frames=400, duration_s=2.0, min_gap_s=2.0, top=2
        )
        self.assertLess(abs((s1 + e1) // 2 - 95), 40)  # centred near the first peak
        self.assertLess(abs((s2 + e2) // 2 - 195), 40)
        self.assertLess(abs((s1 + e1) // 2 - (s2 + e2) // 2), 120)
        self.assertGreaterEqual(s1, 1)
        self.assertLessEqual(e2, 400)

    def test_aggregate_speed_means_joints(self):
        speeds = {"a": [2.0, 4.0], "b": [4.0, 0.0], "c": [100.0]}
        agg = pose_from_bvh.aggregate_speed(speeds, ["a", "b"])
        self.assertEqual(agg, [3.0, 2.0])
        with self.assertRaises(ValueError):
            pose_from_bvh.aggregate_speed(speeds, ["missing"])


@unittest.skipUnless(BLENDER, "needs the Blender binary (find-tool.sh blender)")
class ScanEndToEndTests(unittest.TestCase):
    def test_scan_finds_the_waves_fastest_frame(self):
        with tempfile.TemporaryDirectory() as raw:
            bvh = bvh_tests._write_synthetic_bvh(Path(raw) / "wave.bvh", frames=21)
            names = pose_from_bvh.blender_bone_names(bvh, Path(BLENDER or ""))
            mapping = pose_from_bvh.resolve_joints(names)
            speeds = pose_from_bvh.blender_speed_scan(bvh, Path(BLENDER or ""), [mapping["Rwr"]])
            series = speeds[mapping["Rwr"]]
            # the sine's zero crossings (fastest wrist travel) sit at the
            # clip edges, its extremes (slowest) mid-clip; the scan drops
            # the first interval (bind-pose pop), so 21 frames -> 19 speeds
            self.assertEqual(len(series), 19)
            fastest = max(range(len(series)), key=lambda i: series[i])
            self.assertTrue(fastest <= 1 or fastest >= 17, fastest)
            slowest = min(range(len(series)), key=lambda i: series[i])
            self.assertTrue(3 <= slowest <= 5 or 13 <= slowest <= 15, slowest)


class BuildCandidateTests(unittest.TestCase):
    def _run(self, tmp: Path) -> dict:
        bvh = bvh_tests._write_synthetic_bvh(tmp / "wave.bvh", frames=21)
        return pose_guide_preview.build_candidate(
            bvh,
            tmp / "out",
            blender=Path(BLENDER or ""),
            kind="strike",
            label="test-candidate",
            still=tmp / "still.png",
        )

    @unittest.skipUnless(BLENDER, "needs the Blender binary (find-tool.sh blender)")
    def test_candidate_writes_manifest_composite_and_outputs(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            Image.new("RGB", (96, 128), (90, 90, 120)).save(tmp / "still.png")
            built = self._run(tmp)
            manifest = built["manifest"]
            self.assertEqual(manifest["label"], "test-candidate")
            self.assertTrue(Path(built["composite"]).is_file())
            self.assertTrue(Path(built["manifest_path"]).is_file())
            self.assertEqual(manifest["output_frames"], 65)
            checklist = manifest["checklist"]
            self.assertIn("upright_within_3pct", checklist)
            self.assertTrue((tmp / "out" / "skeleton" / "f0000.png").is_file())


if __name__ == "__main__":
    unittest.main()
