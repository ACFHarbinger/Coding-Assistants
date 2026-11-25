"""Pure-Python tests for arm_track_check (no Blender): tiny synthetic rp-arm-track@1 track."""
import copy
import math
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.animation import arm_track_check as atc  # noqa: E402

REST = {"sho": [100.0, 100.0], "elb": [100.0, 160.0], "wr": [100.0, 220.0], "tip": [100.0, 280.0]}


def synthetic():
    """Rigid chain rotating about the shoulder by a half-sine, 3D lengths constant (depth 0)."""
    frames = []
    for i in range(16):
        ang = math.radians(40 * math.sin(math.pi * i / 15))
        fr = {"depth": {}}
        for j, p in REST.items():
            dx, dy = p[0] - 100.0, p[1] - 100.0
            fr[j] = [100.0 + dx * math.cos(ang) - dy * math.sin(ang), 100.0 + dx * math.sin(ang) + dy * math.cos(ang)]
            fr["depth"][j] = 0.0
        frames.append(fr)
    return {"format": "rp-arm-track@1", "character": "x", "fps": 16, "size": [480, 640],
            "rest": copy.deepcopy(REST), "frames": frames}


class ArmTrackCheck(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(atc.check(synthetic()), [])

    def test_stats(self):
        s = atc.stats(synthetic())
        self.assertGreater(s["tip_path_px"], s["tip_travel_from_rest_px"] * 0.9)
        self.assertAlmostEqual(s["min_foreshortening_ratio"], 1.0, places=3)
        self.assertLess(s["frame15_max_error_px"], 1e-6)

    def test_bad_format_and_count(self):
        t = synthetic()
        t["format"] = "nope"
        self.assertTrue(any("format" in e for e in atc.check(t)))
        t = synthetic()
        t["frames"].pop()
        self.assertTrue(any("16 frames" in e for e in atc.check(t)))

    def test_nan(self):
        t = synthetic()
        t["frames"][3]["wr"][0] = float("nan")
        self.assertTrue(any("not finite" in e for e in atc.check(t)))

    def test_loop_closure(self):
        t = synthetic()
        t["frames"][15]["tip"][0] += 7
        self.assertTrue(any("frame 15" in e for e in atc.check(t)))

    def test_tip_speed(self):
        t = synthetic()
        self.assertTrue(any("tip speed" in e for e in atc.check(t, max_tip_speed=5.0)))

    def test_detached_hand(self):
        t = synthetic()
        t["frames"][5]["tip"][0] += 40
        self.assertTrue(any("3D length wr-tip" in e for e in atc.check(t)))

    def test_depth_foreshortening_counts(self):
        t = synthetic()
        # rotate the forearm toward the camera: 2D shrinks, 3D constant -> still valid
        fr = t["frames"][8]
        fr["wr"] = [fr["elb"][0], fr["elb"][1] + 30.0]
        fr["depth"]["wr"] = fr["depth"]["elb"] + math.sqrt(60**2 - 30**2)
        fr["tip"] = [fr["wr"][0], fr["wr"][1] + 60.0]
        fr["depth"]["tip"] = fr["depth"]["wr"]
        self.assertEqual(atc.check(t, max_tip_speed=1000), [])
        self.assertLess(atc.stats(t)["min_foreshortening_ratio"], 0.6)


if __name__ == "__main__":
    unittest.main()
