"""pose_guide_preview.py: checklist metrics, overlays, window picking."""

from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = Path(__file__).resolve().parents[3]
for _p in (HERE, REPO_ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import mocap_fixture  # noqa: E402
from PIL import Image  # noqa: E402

from pipeline.src.assets.animation import pose_from_bvh, pose_guide_preview  # noqa: E402

BLENDER = mocap_fixture.find_blender()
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
        assert isinstance(px, tuple)
        self.assertLess(px[0], 200)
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


class SpeedAndHoldTests(unittest.TestCase):
    @unittest.skipUnless(BLENDER, "needs the Blender binary (find-tool.sh blender)")
    def test_speed_slows_the_motion(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            bvh = mocap_fixture.write_synthetic_bvh(tmp / "wave.bvh", frames=17)

            def travel(result: pose_from_bvh.PoseVideoResult) -> float:
                assert result.fractions is not None
                total = 0.0
                for a, b in zip(result.fractions, result.fractions[1:], strict=False):
                    total += abs(a["Rwr"][0] - b["Rwr"][0]) + abs(a["Rwr"][1] - b["Rwr"][1])
                return total

            full = pose_from_bvh.convert(
                bvh, tmp / "o1", blender=Path(BLENDER or ""), frames=17, size=(96, 128)
            )
            slow = pose_from_bvh.convert(
                bvh,
                tmp / "o2",
                blender=Path(BLENDER or ""),
                frames=17,
                size=(96, 128),
                speed=0.5,
            )
        assert full.fractions is not None and slow.fractions is not None
        self.assertEqual(len(slow.fractions), 17)
        self.assertLess(travel(slow), travel(full))

    @unittest.skipUnless(BLENDER, "needs the Blender binary (find-tool.sh blender)")
    def test_hold_last_repeats_the_guard(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            bvh = mocap_fixture.write_synthetic_bvh(tmp / "wave.bvh", frames=17)
            result = pose_from_bvh.convert(
                bvh,
                tmp / "out",
                blender=Path(BLENDER or ""),
                frames=9,
                size=(96, 128),
                hold_last=3,
            )
        assert result.fractions is not None
        self.assertEqual(len(result.fractions), 9)
        for i in (6, 7, 8):
            self.assertEqual(result.fractions[i]["Rwr"], result.fractions[5]["Rwr"])
        self.assertNotEqual(result.fractions[4]["Rwr"], result.fractions[5]["Rwr"])

    def test_hold_last_without_motion_frames_raises(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            bvh = mocap_fixture.write_synthetic_bvh(tmp / "wave.bvh", frames=6)
            with self.assertRaises(ValueError):
                pose_from_bvh.convert(
                    bvh,
                    tmp / "out",
                    blender=Path("/bin/true"),
                    frames=4,
                    size=(96, 128),
                    hold_last=3,
                )


class BlendAndConstraintTests(unittest.TestCase):
    def test_ease_in_blends_from_the_still(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            bvh = mocap_fixture.write_synthetic_bvh(tmp / "wave.bvh", frames=9)
            result = pose_from_bvh.convert(
                bvh,
                tmp / "out",
                blender=Path(BLENDER or ""),
                frames=9,
                size=(96, 128),
                ease_in=3,
            )
            assert result.fractions is not None
            still = pose_from_bvh.load_still_fractions(Path(pose_from_bvh.DEFAULT_STILL_JOINTS))
            # frame 0 is the still itself; frame 1 is mid-blend; frame 2+ pure
            for name in ("nose", "Rank"):
                self.assertAlmostEqual(result.fractions[0][name][0], still[name][0])
                self.assertAlmostEqual(result.fractions[0][name][1], still[name][1])
            plain = pose_from_bvh.convert(
                bvh, tmp / "out2", blender=Path(BLENDER or ""), frames=9, size=(96, 128)
            )
            assert plain.fractions is not None
            self.assertNotEqual(result.fractions[1]["nose"], plain.fractions[1]["nose"])
            self.assertNotEqual(result.fractions[0]["nose"], plain.fractions[0]["nose"])

    @unittest.skipUnless(BLENDER, "needs the Blender binary (find-tool.sh blender)")
    def test_build_candidate_records_the_start_pose(self):
        calm = (
            Path(pose_from_bvh.DEFAULT_STILL_JOINTS).parent / "measured_cut-calm-start.joints.json"
        )
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            Image.new("RGB", (96, 128), (90, 90, 120)).save(tmp / "still.png")
            bvh = mocap_fixture.write_synthetic_bvh(tmp / "wave.bvh", frames=9)
            built = pose_guide_preview.build_candidate(
                bvh,
                tmp / "out",
                blender=Path(BLENDER or ""),
                kind="strike",
                label="calm-test",
                still=tmp / "still.png",
                frames=9,
                size=(96, 128),
                window=(1, 9),
                ease_in=3,
                start_pose=calm,
            )
        self.assertEqual(built["manifest"]["start_pose"], str(calm))
        result = built["result"]
        assert result.fractions is not None
        anchor = pose_from_bvh.load_still_fractions(calm)
        self.assertAlmostEqual(result.fractions[0]["Rwr"][0], anchor["Rwr"][0])
        self.assertAlmostEqual(result.fractions[0]["Rwr"][1], anchor["Rwr"][1])

    def test_constraints_3d_flag_a_sinking_pelvis(self):
        mapping = {"Rhip": "RightUpLeg", "Lhip": "LeftUpLeg"}
        standing: dict[str, tuple[float, float, float]] = {
            "RightUpLeg": (0.0, 0.0, 90.0),
            "LeftUpLeg": (0.0, 0.0, 90.0),
        }
        mild: dict[str, tuple[float, float, float]] = {
            "RightUpLeg": (0.0, 0.0, 85.5),
            "LeftUpLeg": (0.0, 0.0, 85.5),
        }
        deep: dict[str, tuple[float, float, float]] = {
            "RightUpLeg": (0.0, 0.0, 72.0),
            "LeftUpLeg": (0.0, 0.0, 72.0),
        }
        self.assertEqual(pose_guide_preview.constraints_3d([standing, mild], mapping), [])
        problems = pose_guide_preview.constraints_3d(
            [standing, mild], mapping, pelvis_drop_max=0.03
        )
        self.assertTrue(any("sinks" in p for p in problems), problems)
        problems = pose_guide_preview.constraints_3d([standing, deep], mapping)
        self.assertTrue(any("sinks" in p for p in problems), problems)

    def test_head_in_frame_flags_off_screen_nose(self):
        ok = [{"nose": (0.5, 0.5)} for _ in range(4)]
        self.assertEqual(pose_guide_preview.head_in_frame(ok), [])
        bad = [dict(ok[0]), {"nose": (0.5, 1.04)}, dict(ok[0])]
        problems = pose_guide_preview.head_in_frame(bad)
        self.assertTrue(any("leaves the frame" in p for p in problems), problems)


@unittest.skipUnless(BLENDER, "needs the Blender binary (find-tool.sh blender)")
class ScanEndToEndTests(unittest.TestCase):
    def test_scan_finds_the_waves_fastest_frame(self):
        with tempfile.TemporaryDirectory() as raw:
            bvh = mocap_fixture.write_synthetic_bvh(Path(raw) / "wave.bvh", frames=21)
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
        bvh = mocap_fixture.write_synthetic_bvh(tmp / "wave.bvh", frames=21)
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
