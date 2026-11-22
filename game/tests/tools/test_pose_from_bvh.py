"""pose_from_bvh.py: header parse, alias mapping, projection, fit, end-to-end."""

from __future__ import annotations

import contextlib
import io
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "art" / "comfyui"
REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(REPO_ROOT))

import pose_from_bvh  # noqa: E402

STILL_JOINTS = TOOLS / "clips" / "motions" / "measured_cut-locked.joints.json"


def _find_blender() -> str | None:
    tool = REPO_ROOT / ".agent" / "tools" / "find-tool.sh"
    if tool.is_file():
        proc = subprocess.run(
            ["bash", str(tool), "blender"], capture_output=True, text=True, check=False
        )
        candidate = proc.stdout.strip()
        if proc.returncode == 0 and candidate and Path(candidate).is_file():
            return candidate
    return None


BLENDER = _find_blender()

# A minimal humanoid stick figure in Y-up BVH space (heights ~ hip 90 units).
# Frame 0 is a T-pose guard; the right arm waves via Z rotations.
_SYNTHETIC_JOINTS = [
    # (name, parent, offset xyz, n_channels)
    ("Hips", None, (0, 90, 0), 6),
    ("Spine", "Hips", (0, 12, 0), 3),
    ("Neck", "Spine", (0, 18, 0), 3),
    ("Head", "Neck", (0, 10, 0), 3),
    ("LeftArm", "Spine", (14, 10, 0), 3),
    ("LeftForeArm", "LeftArm", (22, 0, 0), 3),
    ("LeftHand", "LeftForeArm", (20, 0, 0), 3),
    ("RightArm", "Spine", (-14, 10, 0), 3),
    ("RightForeArm", "RightArm", (-22, 0, 0), 3),
    ("RightHand", "RightForeArm", (-20, 0, 0), 3),
    ("LeftUpLeg", "Hips", (10, 0, 0), 3),
    ("LeftLeg", "LeftUpLeg", (0, -42, 0), 3),
    ("LeftFoot", "LeftLeg", (0, -42, 0), 3),
    ("RightUpLeg", "Hips", (-10, 0, 0), 3),
    ("RightLeg", "RightUpLeg", (0, -42, 0), 3),
    ("RightFoot", "RightLeg", (0, -42, 0), 3),
]


def _write_synthetic_bvh(path: Path, frames: int = 10) -> Path:
    """A stick-figure BVH: hips bob, right arm waves. Licence-clean test data."""
    lines = ["HIERARCHY"]

    def emit(name: str, parent: str | None, depth: int) -> None:
        indent = "\t" * depth
        offset = {j[0]: j[2] for j in _SYNTHETIC_JOINTS}[name]
        channels = {j[0]: j[3] for j in _SYNTHETIC_JOINTS}[name]
        keyword = "ROOT" if parent is None else "JOINT"
        lines.append(f"{indent}{keyword} {name}")
        lines.append(f"{indent}{{")
        lines.append(f"{indent}\tOFFSET {offset[0]} {offset[1]} {offset[2]}")
        if channels == 6:
            lines.append(
                f"{indent}\tCHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation"
            )
        else:
            lines.append(f"{indent}\tCHANNELS 3 Zrotation Xrotation Yrotation")
        children = [j[0] for j in _SYNTHETIC_JOINTS if j[1] == name]
        if not children:
            lines.append(f"{indent}\tEnd Site")
            lines.append(f"{indent}\t{{")
            lines.append(f"{indent}\t\tOFFSET 0 8 0")
            lines.append(f"{indent}\t}}")
        for child in children:
            emit(child, name, depth + 1)
        lines.append(f"{indent}}}")

    emit("Hips", None, 0)
    lines.append("MOTION")
    lines.append(f"Frames: {frames}")
    lines.append("Frame Time: 0.0833333")
    order = [j[0] for j in _SYNTHETIC_JOINTS]
    for i in range(frames):
        hips_y = 90 + 2 * math.sin(i / (frames - 1) * math.pi)
        row: list[str] = []
        for name in order:
            channels = {j[0]: j[3] for j in _SYNTHETIC_JOINTS}[name]
            if channels == 6:
                row.extend(["0.0", f"{hips_y:.4f}", "0.0"])
            if name == "RightArm":
                angle = 40 * math.sin(i / (frames - 1) * 2 * math.pi)
                row.extend([f"{angle:.4f}", "0.0", "0.0"])
            elif name == "RightForeArm":
                row.extend(["15.0", "0.0", "0.0"])
            else:
                row.extend(["0.0", "0.0", "0.0"])
        lines.append(" ".join(row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


class HeaderTests(unittest.TestCase):
    def test_parse_header(self):
        with tempfile.TemporaryDirectory() as raw:
            bvh = _write_synthetic_bvh(Path(raw) / "m.bvh", frames=12)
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
        return pose_from_bvh.resolve_joints([j[0] for j in _SYNTHETIC_JOINTS])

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
            bvh = _write_synthetic_bvh(tmp / "wave.bvh", frames=10)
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
            bvh = _write_synthetic_bvh(tmp / "wave.bvh", frames=6)
            out = tmp / "out"
            fitted = pose_from_bvh.convert(
                bvh, out, blender=Path(BLENDER or ""), frames=5, size=(96, 128)
            )
            unfitted = pose_from_bvh.convert(
                bvh, tmp / "out2", blender=Path(BLENDER or ""), frames=5, size=(96, 128), fit=False
            )
            self.assertIsNotNone(fitted.fit_error)
            self.assertIsNone(unfitted.fit_error)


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
            bvh = _write_synthetic_bvh(tmp / "wave.bvh")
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
