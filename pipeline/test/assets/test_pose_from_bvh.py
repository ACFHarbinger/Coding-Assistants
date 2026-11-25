"""pose_from_bvh.py: header parse, alias mapping, projection, fit, end-to-end."""

from __future__ import annotations

import contextlib
import io
import shutil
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

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.animation import pose_from_bvh  # noqa: E402

TOOLS = _paths.COMFY_DATA_DIR

STILL_JOINTS = TOOLS / "clips" / "motions" / "measured_cut-locked.joints.json"
CALM_JOINTS = TOOLS / "clips" / "motions" / "measured_cut-calm-start.joints.json"


BLENDER = mocap_fixture.find_blender()


class HeaderTests(unittest.TestCase):
    def test_parse_header(self):
        with tempfile.TemporaryDirectory() as raw:
            bvh = mocap_fixture.write_synthetic_bvh(Path(raw) / "m.bvh", frames=12)
            count, fps = pose_from_bvh.parse_bvh_header(bvh)
        self.assertEqual(count, 12)
        self.assertAlmostEqual(fps, 12.0, delta=0.01)


class AliasTests(unittest.TestCase):
    def test_cmu_names_resolve(self):
        bones = [
            "Hips",
            "Spine",
            "Neck",
            "Head",
            "LeftArm",
            "LeftForeArm",
            "LeftHand",
            "RightArm",
            "RightForeArm",
            "RightHand",
            "LeftUpLeg",
            "LeftLeg",
            "LeftFoot",
            "RightUpLeg",
            "RightLeg",
            "RightFoot",
        ]
        mapping = pose_from_bvh.resolve_joints(bones)
        self.assertEqual(len(mapping), 14)
        self.assertEqual(mapping["Rwr"], "RightHand")
        self.assertEqual(mapping["Lank"], "LeftFoot")

    def test_mixamo_prefix_and_suffix_resolve(self):
        bones = [
            "mixamorig:Head",
            "mixamorig:Neck",
            "mixamorig:RightArm",
            "mixamorig:RightForeArm",
            "mixamorig:RightHand.001",
            "mixamorig:LeftArm",
            "mixamorig:LeftForeArm",
            "mixamorig:LeftHand",
            "mixamorig:RightUpLeg",
            "mixamorig:RightLeg",
            "mixamorig:RightFoot",
            "mixamorig:LeftUpLeg",
            "mixamorig:LeftLeg",
            "mixamorig:LeftFoot",
        ]
        mapping = pose_from_bvh.resolve_joints(bones)
        self.assertEqual(mapping["Rwr"], "mixamorig:RightHand.001")

    def test_missing_limbs_raise_with_names(self):
        with self.assertRaises(ValueError) as ctx:
            pose_from_bvh.resolve_joints(["Hips", "Spine"])
        self.assertIn("Rsho", str(ctx.exception))


class ProjectionTests(unittest.TestCase):
    def _mapping(self) -> dict[str, str]:
        return pose_from_bvh.resolve_joints([j[0] for j in mocap_fixture.SYNTHETIC_JOINTS])

    def test_yaw_zero_maps_x_and_z(self):
        joints = dict.fromkeys(self._mapping().values(), (1.0, 2.0, 3.0))
        out = pose_from_bvh.project(joints, self._mapping(), 0.0)
        self.assertAlmostEqual(out["Rwr"][0], 1.0)
        self.assertAlmostEqual(out["Rwr"][1], -3.0)  # image y grows downward

    def test_yaw_rotates_about_vertical(self):
        joints = dict.fromkeys(self._mapping().values(), (1.0, 0.0, 5.0))
        out = pose_from_bvh.project(joints, self._mapping(), 90.0)
        self.assertAlmostEqual(out["Rsho"][0], 0.0, places=5)
        self.assertAlmostEqual(out["Rsho"][1], -5.0)

    def test_face_synthesis_places_reye_image_left(self):
        points = {"head": (100.0, 50.0), "neck": (100.0, 80.0)}
        pose_from_bvh.synthesize_face(points)
        self.assertLess(points["Reye"][0], points["Leye"][0])
        self.assertAlmostEqual(points["nose"][0], 100.0)
        # mirrored input still yields Reye image-left (deterministic)
        points2 = {"head": (100.0, 50.0), "neck": (100.0, 80.0)}
        pose_from_bvh.synthesize_face(points2)
        self.assertLess(points2["Reye"][0], points2["Leye"][0])


class ResampleTests(unittest.TestCase):
    def test_two_frames_interpolate_linearly(self):
        frames = [{"RightHand": (0.0, 0.0, 0.0)}, {"RightHand": (10.0, 0.0, 0.0)}]
        out = pose_from_bvh.resample(frames, ["RightHand"], 5)
        self.assertEqual(len(out), 5)
        self.assertAlmostEqual(out[2]["RightHand"][0], 5.0)


class FitTests(unittest.TestCase):
    def test_recovers_known_transform(self):
        src = {n: (float(i), float(i % 3)) for i, n in enumerate(pose_from_bvh._FITTED)}
        scale, offset = 2.5, (7.0, -3.0)
        dst = {n: (scale * p[0] + offset[0], scale * p[1] + offset[1]) for n, p in src.items()}
        got_scale, got_offset = pose_from_bvh.fit_similarity(src, dst)
        self.assertAlmostEqual(got_scale, scale)
        self.assertAlmostEqual(got_offset[0], offset[0])
        self.assertAlmostEqual(got_offset[1], offset[1])
        fitted = {
            n: (got_scale * p[0] + got_offset[0], got_scale * p[1] + got_offset[1])
            for n, p in src.items()
        }
        self.assertLess(pose_from_bvh.fit_error(fitted, dst), 0.001)

    def test_best_fit_picks_the_mirrored_facing(self):
        base = {n: (float(i), float(i % 3)) for i, n in enumerate(pose_from_bvh._FITTED)}
        scale, offset = 2.0, (5.0, 4.0)
        target = {n: (scale * -p[0] + offset[0], scale * p[1] + offset[1]) for n, p in base.items()}
        mirror, got_scale, got_offset, error = pose_from_bvh.best_fit(base, target)
        self.assertTrue(mirror)
        self.assertAlmostEqual(got_scale, scale)
        self.assertAlmostEqual(got_offset[0], offset[0])
        self.assertLess(error, 0.001)

    def test_still_joints_load_as_pixels(self):
        pixels = pose_from_bvh.load_still_joints(STILL_JOINTS, (480, 640))
        self.assertAlmostEqual(pixels["nose"][0], 0.472 * 480, delta=0.6)
        self.assertAlmostEqual(pixels["Rank"][1], 0.855 * 640, delta=0.6)


@unittest.skipUnless(BLENDER, "needs the Blender binary (find-tool.sh blender)")
class BlenderEndToEndTests(unittest.TestCase):
    def test_synthetic_bvh_to_pose_video(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            bvh = mocap_fixture.write_synthetic_bvh(tmp / "wave.bvh", frames=10)
            out = tmp / "out"
            result = pose_from_bvh.convert(
                bvh,
                out,
                blender=Path(BLENDER or ""),
                frames=9,
                size=(96, 128),
            )
            self.assertEqual(result.frames, 9)
            self.assertIsNotNone(result.fit_scale)
            self.assertGreater(result.fit_scale or 0.0, 0.0)
            self.assertIsNotNone(result.fit_error)
            skeleton = sorted((out / "skeleton").glob("*.png"))
            self.assertEqual(len(skeleton), 9)
            self.assertTrue((out / "strip_skeleton.png").is_file())
            self.assertTrue((out / "wave.gif").is_file())
            self.assertTrue((out / "silhouette").is_dir())

    def test_fit_improves_frame0_match(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            bvh = mocap_fixture.write_synthetic_bvh(tmp / "wave.bvh", frames=6)
            out = tmp / "out"
            fitted = pose_from_bvh.convert(
                bvh, out, blender=Path(BLENDER or ""), frames=5, size=(96, 128)
            )
            unfitted = pose_from_bvh.convert(
                bvh, tmp / "out2", blender=Path(BLENDER or ""), frames=5, size=(96, 128), fit=False
            )
            self.assertIsNotNone(fitted.fit_error)
            self.assertIsNone(unfitted.fit_error)

    def test_start_pose_swaps_the_ease_in_anchor(self):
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
                start_pose=CALM_JOINTS,
            )
            assert result.fractions is not None
            calm = pose_from_bvh.load_still_fractions(CALM_JOINTS)
            # frame 0 is the calm anchor itself; the mocap region is untouched
            for name in ("nose", "Rwr", "Rank"):
                self.assertAlmostEqual(result.fractions[0][name][0], calm[name][0])
                self.assertAlmostEqual(result.fractions[0][name][1], calm[name][1])
            plain = pose_from_bvh.convert(
                bvh, tmp / "out2", blender=Path(BLENDER or ""), frames=9, size=(96, 128)
            )
            assert plain.fractions is not None
            for name in ("nose", "Rwr"):
                self.assertAlmostEqual(result.fractions[3][name][0], plain.fractions[3][name][0])
                self.assertAlmostEqual(result.fractions[3][name][1], plain.fractions[3][name][1])

    def test_start_pose_missing_joints_raises(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            bvh = mocap_fixture.write_synthetic_bvh(tmp / "wave.bvh", frames=6)
            partial = tmp / "partial.json"
            partial.write_text(
                '{"format": "rp-still-joints@1", "joints": {"nose": [0.5, 0.5]}}',
                encoding="utf-8",
            )
            with self.assertRaises(ValueError) as ctx:
                pose_from_bvh.convert(
                    bvh,
                    tmp / "out",
                    blender=Path(BLENDER or ""),
                    frames=5,
                    size=(96, 128),
                    ease_in=2,
                    start_pose=partial,
                )
        self.assertIn("misses joints", str(ctx.exception))


class CliTests(unittest.TestCase):
    def test_missing_bvh_is_exit_2(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = pose_from_bvh.main(
                    [str(tmp / "none.bvh"), "--out-dir", str(tmp / "o"), "--blender", "/bin/true"]
                )
        self.assertEqual(code, 2)
        self.assertIn("pose_from_bvh:", stderr.getvalue())

    def test_no_blender_is_exit_2(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            bvh = mocap_fixture.write_synthetic_bvh(tmp / "wave.bvh")
            old = shutil.copy(bvh, tmp / "copy.bvh")
            env_blender = pose_from_bvh._find_blender
            pose_from_bvh._find_blender = lambda: None
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    code = pose_from_bvh.main([str(old), "--out-dir", str(tmp / "o")])
            finally:
                pose_from_bvh._find_blender = env_blender
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
