"""pose_motion.py: easing, interpolation, validation, rendering, CLI."""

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

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.animation import pose_motion  # noqa: E402

TOOLS = _paths.COMFY_DATA_DIR

SLASH = TOOLS / "clips" / "motions" / "upright-slash.json"

# A minimal two-keyframe motion for most tests (all 18 joints at f0).
_J0 = {
    "nose": [0.5, 0.1],
    "neck": [0.5, 0.2],
    "Rsho": [0.4, 0.2],
    "Relb": [0.3, 0.3],
    "Rwr": [0.2, 0.4],
    "Lsho": [0.6, 0.2],
    "Lelb": [0.7, 0.3],
    "Lwr": [0.8, 0.4],
    "Rhip": [0.45, 0.5],
    "Rknee": [0.4, 0.7],
    "Rank": [0.42, 0.9],
    "Lhip": [0.55, 0.5],
    "Lknee": [0.6, 0.7],
    "Lank": [0.58, 0.9],
    "Leye": [0.52, 0.09],
    "Reye": [0.48, 0.09],
    "Lear": [0.54, 0.1],
    "Rear": [0.46, 0.1],
}


def _write_motion(tmp: Path, keyframes: list[dict], frames: int = 9) -> Path:
    path = tmp / "m.json"
    path.write_text(
        json.dumps(
            {
                "format": "rp-motion@1",
                "id": "test-motion",
                "width": 64,
                "height": 80,
                "fps": 8,
                "frames": frames,
                "keyframes": keyframes,
            }
        ),
        encoding="utf-8",
    )
    return path


def _two_keyframes() -> list[dict]:
    moved = dict(_J0)
    moved["Rwr"] = [0.4, 0.5]
    return [
        {"frame": 0, "easing": "linear", "joints": dict(_J0)},
        {"frame": 8, "easing": "linear", "joints": moved},
    ]


class EasingTests(unittest.TestCase):
    def test_linear_is_identity(self):
        self.assertEqual(pose_motion.ease("linear", 0.25), 0.25)

    def test_ease_in_quadratic(self):
        self.assertAlmostEqual(pose_motion.ease("ease_in", 0.5), 0.25)

    def test_ease_out_quadratic(self):
        self.assertAlmostEqual(pose_motion.ease("ease_out", 0.5), 0.75)

    def test_ease_in_out_midpoint(self):
        self.assertAlmostEqual(pose_motion.ease("ease_in_out", 0.5), 0.5)

    def test_unknown_easing_raises(self):
        with self.assertRaises(ValueError):
            pose_motion.ease("bounce", 0.5)


class LoadMotionTests(unittest.TestCase):
    def test_linear_interpolation_midpoint(self):
        with tempfile.TemporaryDirectory() as raw:
            motion = pose_motion.load_motion(_write_motion(Path(raw), _two_keyframes()))
        mid = motion.joints_at(4)
        self.assertAlmostEqual(mid["Rwr"][0], 0.3)
        self.assertAlmostEqual(mid["Rwr"][1], 0.45)

    def test_partial_joints_carry_forward(self):
        with tempfile.TemporaryDirectory() as raw:
            keys = _two_keyframes()
            keys[1]["joints"] = {"Rwr": [0.4, 0.5]}
            motion = pose_motion.load_motion(_write_motion(Path(raw), keys))
        frame8 = motion.joints_at(8)
        self.assertEqual(frame8["nose"], (0.5, 0.1))
        self.assertEqual(frame8["Rwr"], (0.4, 0.5))

    def test_ease_in_out_slows_segment_ends(self):
        with tempfile.TemporaryDirectory() as raw:
            keys = _two_keyframes()
            keys[0]["easing"] = "ease_in_out"
            motion = pose_motion.load_motion(_write_motion(Path(raw), keys))
        # eased u(0.25) < linear 0.25, so the wrist has moved less
        quarter = motion.joints_at(2)
        self.assertLess(quarter["Rwr"][0], 0.25)

    def test_frames_outside_keyframes_hold(self):
        with tempfile.TemporaryDirectory() as raw:
            keys = _two_keyframes()
            keys.insert(1, {"frame": 4, "easing": "linear", "joints": dict(_J0)})
            motion = pose_motion.load_motion(_write_motion(Path(raw), keys))
        self.assertEqual(motion.joints_at(0)["Rwr"], (0.2, 0.4))
        self.assertEqual(motion.joints_at(8)["Rwr"], (0.4, 0.5))

    def test_unknown_joint_rejected(self):
        with tempfile.TemporaryDirectory() as raw:
            keys = _two_keyframes()
            keys[1]["joints"] = {"tail": [0.1, 0.1]}
            with self.assertRaises(ValueError):
                pose_motion.load_motion(_write_motion(Path(raw), keys))

    def test_joint_out_of_bounds_rejected(self):
        with tempfile.TemporaryDirectory() as raw:
            keys = _two_keyframes()
            keys[1]["joints"] = {"Rwr": [1.2, 0.5]}
            with self.assertRaises(ValueError):
                pose_motion.load_motion(_write_motion(Path(raw), keys))

    def test_non_increasing_frames_rejected(self):
        with tempfile.TemporaryDirectory() as raw:
            keys = _two_keyframes()
            keys[1]["frame"] = 0
            with self.assertRaises(ValueError):
                pose_motion.load_motion(_write_motion(Path(raw), keys))

    def test_first_keyframe_must_define_all_joints(self):
        with tempfile.TemporaryDirectory() as raw:
            keys = _two_keyframes()
            del keys[0]["joints"]["Lank"]
            with self.assertRaises(ValueError):
                pose_motion.load_motion(_write_motion(Path(raw), keys))

    def test_unknown_easing_rejected(self):
        with tempfile.TemporaryDirectory() as raw:
            keys = _two_keyframes()
            keys[0]["easing"] = "bounce"
            with self.assertRaises(ValueError):
                pose_motion.load_motion(_write_motion(Path(raw), keys))

    def test_wrong_format_rejected(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "m.json"
            path.write_text(json.dumps({"format": "nope"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                pose_motion.load_motion(path)


class RenderTests(unittest.TestCase):
    def _tiny_motion(self, tmp: Path) -> pose_motion.Motion:
        path = _write_motion(tmp, _two_keyframes(), frames=9)
        return pose_motion.load_motion(path)

    def test_skeleton_size_and_background(self):
        with tempfile.TemporaryDirectory() as raw:
            motion = self._tiny_motion(Path(raw))
            image = pose_motion.render_skeleton(motion, 0)
        self.assertEqual(image.size, (64, 80))
        self.assertEqual(image.getpixel((0, 0)), (0, 0, 0))

    def test_joint_dot_lands_on_the_nose(self):
        with tempfile.TemporaryDirectory() as raw:
            motion = self._tiny_motion(Path(raw))
            image = pose_motion.render_skeleton(motion, 0)
        # nose at (0.5, 0.1) of 64x80 = (32, 8); the white joint dot covers
        # its neighbourhood (PIL's tiny-ellipse raster leaves the exact
        # centre pixel empty, so check a small window).
        window = [image.getpixel((x, y)) for y in range(6, 11) for x in range(30, 35)]
        self.assertTrue(any(px == (255, 255, 255) for px in window), window)

    def test_silhouette_is_white_on_black(self):
        with tempfile.TemporaryDirectory() as raw:
            motion = self._tiny_motion(Path(raw))
            image = pose_motion.render_silhouette(motion, 0)
        self.assertEqual(image.getpixel((32, 8)), (255, 255, 255))
        self.assertEqual(image.getpixel((0, 0)), (0, 0, 0))

    def test_render_is_deterministic(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            motion = self._tiny_motion(tmp)
            a = pose_motion.render_skeleton(motion, 2)
            b = pose_motion.render_skeleton(motion, 2)
        self.assertEqual(a.tobytes(), b.tobytes())


class CommittedMotionTests(unittest.TestCase):
    def test_upright_motions_load_and_render_all_frames(self):
        for name in ("upright-slash", "upright-thrust"):
            with self.subTest(motion=name):
                motion = pose_motion.load_motion(TOOLS / "clips" / "motions" / f"{name}.json")
                self.assertEqual(motion.frames, 65)
                for frame in (0, 12, 24, 36, 46, 64):
                    image = pose_motion.render_skeleton(motion, frame)
                    self.assertEqual(image.size, (motion.width, motion.height))
                # standing height kept: the nose never drops from the start
                start_y = motion.joints_at(0)["nose"][1]
                for frame in range(motion.frames):
                    self.assertAlmostEqual(motion.joints_at(frame)["nose"][1], start_y)


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class CliTests(unittest.TestCase):
    def test_end_to_end_writes_frames_gif_and_strips(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            out = tmp / "out"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = pose_motion.main([str(SLASH), "--out-dir", str(out)])
            self.assertEqual(code, 0, stdout.getvalue())
            self.assertTrue((out / "skeleton" / "f0000.png").is_file())
            self.assertTrue((out / "skeleton" / "f0064.png").is_file())
            self.assertTrue((out / "silhouette" / "f0036.png").is_file())
            self.assertTrue((out / "upright-slash.gif").is_file())
            self.assertTrue((out / "strip_skeleton.png").is_file())
            self.assertTrue((out / "strip_silhouette.png").is_file())

    def test_missing_file_is_exit_2(self):
        with tempfile.TemporaryDirectory() as raw:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = pose_motion.main(
                    [str(Path(raw) / "none.json"), "--out-dir", str(Path(raw) / "o")]
                )
        self.assertEqual(code, 2)
        self.assertIn("pose_motion:", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
