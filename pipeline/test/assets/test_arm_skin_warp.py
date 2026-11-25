"""arm_skin_warp.py: rest = identity, forearm rotation moves the tip, shoulder stays put."""

from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from pipeline.src.assets.animation import arm_skin_warp as asw  # noqa: E402

W, H, N = 240, 320, 16
REST = {"sho": [150, 120], "elb": [110, 170], "wr": [70, 190], "tip": [30, 200]}


def idle_frame(i: int) -> Image.Image:
    rng = np.random.default_rng(1 + i)
    base = (rng.random((H, W, 3)) * 12 + 100).astype(np.uint8)
    img = Image.fromarray(base)
    d = ImageDraw.Draw(img)
    d.line([tuple(REST["sho"]), tuple(REST["elb"])], fill=(200, 60, 60), width=14)
    d.line([tuple(REST["elb"]), tuple(REST["tip"])], fill=(60, 60, 200), width=12)
    tx, ty = REST["tip"]
    d.ellipse([tx - 5, ty - 5, tx + 5, ty + 5], fill=(0, 255, 0))
    return img


def track(frames: list[dict]) -> dict:
    return {"format": asw.TRACK_FORMAT, "character": "synthetic", "fps": 16, "size": [W, H],
            "rest": REST, "frames": frames, "radii": {"blade": 8.0}}  # fmt: skip


def rotated(deg: float) -> dict:
    """Forearm chain rotated about the elbow; shoulder fixed; upper arm fixed."""
    th = math.radians(deg)
    c, s = math.cos(th), math.sin(th)
    e = np.array(REST["elb"], float)

    def rot(p):
        v = np.array(p, float) - e
        return [float(e[0] + c * v[0] - s * v[1]), float(e[1] + s * v[0] + c * v[1])]

    return {"sho": REST["sho"], "elb": REST["elb"], "wr": rot(REST["wr"]), "tip": rot(REST["tip"])}


def rig_for(frames):
    return asw.Rig(track(frames), None)


def centroid_green(arr: np.ndarray) -> tuple[float, float]:
    m = (arr[..., 1] > 200) & (arr[..., 0] < 80) & (arr[..., 2] < 80)
    ys, xs = np.nonzero(m)
    return float(xs.mean()), float(ys.mean())


class ArmSkinTests(unittest.TestCase):
    def test_rest_pose_is_identity_and_no_nan(self):
        rig = rig_for([REST])
        idle = np.asarray(idle_frame(0), dtype=np.float32)
        # force the real pipeline (not the early bypass) with a sub-pixel nudge
        pose = {k: [v[0] + 0.2, v[1]] for k, v in REST.items()}
        out = asw.render_frame(idle, rig, pose)
        self.assertFalse(np.isnan(out).any())
        self.assertLess(float(np.abs(out - idle).mean()), 1.0)

    def test_rotated_forearm_moves_tip_and_keeps_shoulder(self):
        pose = rotated(35.0)
        rig = rig_for([pose])
        idle = np.asarray(idle_frame(0), dtype=np.float32)
        out = asw.render_frame(idle, rig, pose)
        self.assertFalse(np.isnan(out).any())
        gx, gy = centroid_green(out)
        ex, ey = pose["tip"]
        self.assertLess(math.hypot(gx - ex, gy - ey), 2.0)
        moved = math.hypot(ex - REST["tip"][0], ey - REST["tip"][1])
        self.assertGreater(moved, 20.0)
        sx, sy = REST["sho"]
        patch = (slice(sy - 3, sy + 4), slice(sx - 3, sx + 4))
        self.assertLess(float(np.abs(out[patch] - idle[patch]).mean()), 1.0)

    def test_vacated_area_has_no_arm_colour_left_behind(self):
        pose = rotated(60.0)
        rig = rig_for([pose])
        idle = np.asarray(idle_frame(0), dtype=np.float32)
        out = asw.render_frame(idle, rig, pose)
        gx, gy = centroid_green(out)
        # the old tip position must be background now (green dot gone from it)
        tx, ty = REST["tip"]
        self.assertLess(float(out[ty, tx, 1]), 200.0)

    def test_no_translucent_arm_residue_in_old_footprint(self):
        """Ghost regression (docs/planning/arm-skin-warp.md): once the arm is far away, the old
        footprint equals the vacated-layer-only render (soft alpha used to leave an arm-shaped haze)."""
        pose = rotated(70.0)
        rig = rig_for([pose])
        idle = np.asarray(idle_frame(0), dtype=np.float32)
        bg = asw.mirror_fill(idle, rig)
        out = asw.render_frame(idle, rig, pose, bg)
        foot = rig.rest_vacate() > 0.5
        n = rig._bone_n(pose, rig.gx, rig.gy)
        free = foot & (np.minimum(n["U"], n["F"]) > 1.25)
        self.assertGreater(int(free.sum()), 200)
        self.assertLess(float(np.abs(out - bg)[free].mean()), 1.0)

    def test_vacate_covers_arm_alpha_and_is_hard(self):
        rig = rig_for([REST])
        va = rig.rest_vacate()
        shoulder_free = va > 0.99
        # nearly all pixels are fully in or fully out (a 1 px feather only)
        edge = ((va > 0.02) & (va < 0.98)).sum()
        self.assertLess(edge / max(int(shoulder_free.sum()), 1), 0.6)

    def test_cli_frame_count_matches_input(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            for i in range(N):
                idle_frame(i).save(tmp / f"f{i + 1:04d}.png")
            clip = tmp / "idle.ogv"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "16", "-i",
                            str(tmp / "f%04d.png"), "-c:v", "libtheora", "-q:v", "8",
                            "-pix_fmt", "yuv420p", str(clip)], check=True)  # fmt: skip
            frames = [rotated(35.0 * math.sin(math.pi * i / (N - 1))) for i in range(N)]
            tpath = tmp / "t.arm-track.json"
            tpath.write_text(json.dumps(track(frames)))
            jpath = tmp / "j.json"
            jpath.write_text(json.dumps({"joints": {
                "neck": [0.6, 0.3], "Rhip": [0.5, 0.7], "Lhip": [0.7, 0.7]}}))  # fmt: skip
            out = tmp / "out.ogv"
            r = asw.run(clip, tpath, jpath, out, fx=False, debug=True)
            self.assertEqual(r["frames"], N)
            self.assertTrue(out.with_suffix(".bones.png").is_file())
            probe = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams",
                                    "v:0", "-show_entries", "stream=nb_read_frames", "-of",
                                    "csv=p=0", str(out)], capture_output=True, text=True,
                                   check=True)  # fmt: skip
            self.assertEqual(int(probe.stdout.strip()), N)

    def test_fx_overlay_is_anchored_and_scaled(self):
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ov).rectangle([100, 100, 140, 120], fill=(255, 255, 255, 255))
        base = Image.new("RGB", (W, H), (0, 0, 0))
        out = np.asarray(asw.apply_fx(base, ov, 0.5, (10, 20)))
        ys, xs = np.nonzero(out[..., 0] > 128)
        self.assertAlmostEqual(xs.mean(), 120 + 10, delta=1.5)
        self.assertAlmostEqual(ys.mean(), 110 + 20, delta=1.5)
        self.assertAlmostEqual(xs.max() - xs.min(), 20, delta=2)


class BendRigTests(unittest.TestCase):
    """skin3: forearm-only bend over a frozen plate."""

    def setUp(self):
        self.idle = np.asarray(idle_frame(0), dtype=np.float32)
        self.rig = asw.BendRig(track([REST]))
        self.plate = asw.build_plate(self.idle, self.rig, patch=5)

    def test_tip_lands_on_track_tip_and_upper_arm_is_untouched(self):
        pose = rotated(35.0)
        out = asw.render_bend(self.plate, self.idle, self.rig, pose)
        self.assertFalse(np.isnan(out).any())
        gx, gy = centroid_green(out)
        self.assertLess(math.hypot(gx - pose["tip"][0], gy - pose["tip"][1]), 2.5)
        # the upper arm (shoulder side of the bend ramp) is not moved at all
        sx, sy = REST["sho"]
        patch = (slice(sy - 3, sy + 12), slice(sx - 12, sx + 3))
        self.assertLess(float(np.abs(out[patch] - self.idle[patch]).mean()), 1.0)

    def test_old_tip_and_footprint_hold_no_arm_colour(self):
        pose = rotated(70.0)
        out = asw.render_bend(self.plate, self.idle, self.rig, pose)
        tx, ty = REST["tip"]
        self.assertLess(float(out[ty, tx, 1]), 200.0)
        foot = self.rig.vacate_mask(self.idle) & self.rig.core_mask(self.idle)  # the stub is refilled with sleeve
        free = foot & (asw._seg_dist(self.rig.gx, self.rig.gy, np.array(pose["elb"], float),
                                     np.array(pose["tip"], float))[0] > 16.0)  # fmt: skip
        self.assertGreater(int(free.sum()), 100)
        # vacated pixels are plate pixels, never translucent arm: identical to the plate there
        self.assertLess(float(np.abs(out - self.plate)[free].mean()), 0.5)

    def test_plate_hole_is_filled_from_non_arm_pixels(self):
        vac = self.rig.vacate_mask(self.idle) & self.rig.core_mask(self.idle)
        blue = self.plate[vac][:, 2]
        # idle background is grey noise ~100..112; arm colours (red / blue / green) must be gone
        self.assertLess(float(np.abs(self.plate[vac] - 106.0).max()), 30.0)
        self.assertGreater(float(blue.min()), 80.0)

    def test_scale_track_pulls_toward_rest(self):
        t = track([rotated(40.0)])
        half = asw.scale_track(t, 0.5)
        self.assertEqual(half["frames"][0]["sho"], t["frames"][0]["sho"])
        d_full = math.dist(t["frames"][0]["tip"], REST["tip"])
        d_half = math.dist(half["frames"][0]["tip"], REST["tip"])
        self.assertAlmostEqual(d_half, 0.5 * d_full, delta=0.01)

    def test_rest_pose_passes_idle_through(self):
        out = asw.render_bend(self.plate, self.idle, self.rig, REST)
        self.assertEqual(float(np.abs(out - self.idle).max()), 0.0)


if __name__ == "__main__":
    unittest.main()
