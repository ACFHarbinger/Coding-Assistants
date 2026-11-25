"""guide_checks.py: the T122-rubric direction metrics on synthetic joint arrays (T123)."""

import sys
import unittest
from collections.abc import Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.videos import guide_checks  # noqa: E402


def _frame(**joints: Sequence[float]) -> dict:
    base: dict[str, list[float]] = {
        "nose": [0.5, 0.2],
        "neck": [0.5, 0.3],
        "Rsho": [0.55, 0.32],
        "Lsho": [0.45, 0.32],
        "Rwr": [0.6, 0.4],
        "Lwr": [0.4, 0.4],
        "Rhip": [0.55, 0.6],
        "Lhip": [0.45, 0.6],
        "Leye": [0.48, 0.18],
        "Reye": [0.52, 0.18],
    }
    base.update({k: list(v) for k, v in joints.items()})
    return base


def _attack_frames(n: int = 65) -> list[dict]:
    """Wrist sweeps viewer-left (attack axis ~[-0.85, 0.15]) and leads the pelvis."""
    frames = []
    for i in range(n):
        f = i / (n - 1)
        peak = f if f < 0.5 else 1.0 - (f - 0.5)  # triangular: peak at 50%
        rwr_x = 0.6 - 0.35 * peak  # moves viewer-left
        rwr_y = 0.4 - 0.03 * peak
        shift = 0.05 * peak  # pelvis follows less than the wrist
        frames.append(
            _frame(Rwr=(rwr_x, rwr_y), Rhip=(0.55 - shift, 0.6), Lhip=(0.45 - shift, 0.6))
        )
    return frames


def _retreat_frames(n: int = 65) -> list[dict]:
    """Wrist extends viewer-left to set the strike axis, then tucks to the torso
    while the pelvis keeps drifting backward post-peak (rubric retreat signature)."""
    frames = []
    for i in range(n):
        f = i / (n - 1)
        # wrist extends to the peak, then tucks back to the torso
        ext = f / 0.5 if f <= 0.5 else max(1.0 - (f - 0.5) * 2.0, 0.0)
        rwr_x = 0.6 - 0.35 * ext  # peak 0.25, end 0.60 (tucked near midline 0.5)
        pelvis_x = 0.5 + 0.02 * min(f / 0.5, 1.0) + 0.08 * max(f - 0.5, 0.0) * 2
        frames.append(
            _frame(
                Rwr=(rwr_x, 0.4),
                Rhip=(0.55 + (pelvis_x - 0.5), 0.6),
                Lhip=(0.45 + (pelvis_x - 0.5), 0.6),
            )
        )
    return frames


class GuideChecksTests(unittest.TestCase):
    def test_attack_read_passes_rubric(self) -> None:
        m = guide_checks.check_frames(_attack_frames())
        self.assertEqual(m["read"], "attack")
        self.assertFalse(m["retreat"])
        self.assertTrue(m["weapon_hand_leads"])
        self.assertGreater(m["wrist_forward_travel"], m["pelvis_forward_travel"])
        self.assertTrue(m["head_in_frame"])
        self.assertTrue(m["head_toward_viewer"])
        self.assertAlmostEqual(m["t_peak_frac"], 0.5, delta=0.05)

    def test_retreat_is_detected(self) -> None:
        m = guide_checks.check_frames(_retreat_frames())
        self.assertTrue(m["retreat"])
        self.assertEqual(m["read"], "retreat")

    def test_aimless_when_peak_too_early_or_small(self) -> None:
        frames = [_frame(Rwr=(0.6 - 0.02 * min(i, 1), 0.4)) for i in range(65)]
        m = guide_checks.check_frames(frames)
        self.assertEqual(m["read"], "aimless")  # peak at f1 and displacement < 0.10

    def test_head_out_of_frame_fails(self) -> None:
        frames = _attack_frames()
        for f in frames[40:54]:
            f["nose"] = [0.5, 0.02]  # clips the top edge
        m = guide_checks.check_frames(frames)
        self.assertFalse(m["head_in_frame"])

    def test_head_profile_loses_toward_viewer(self) -> None:
        frames = _attack_frames()
        for f in frames[1:]:  # frame 0 keeps the front-facing eye spread (rubric spread_f0)
            f["Leye"] = [0.505, 0.18]
            f["Reye"] = [0.515, 0.18]  # eyes nearly coincide -> 90 deg profile
        m = guide_checks.check_frames(frames)
        self.assertFalse(m["head_toward_viewer"])

    def test_validate_frames_catches_missing_joints(self) -> None:
        bad = [{"nose": [0.5, 0.2]}]
        self.assertTrue(guide_checks.validate_frames(bad))
        with self.assertRaises(ValueError):
            guide_checks.check_frames(bad)

    def test_degenerate_strike_axis_falls_back(self) -> None:
        frames = _attack_frames()
        for f in frames:  # wrist exactly on the neck line -> zero vector
            f["Rwr"] = [f["neck"][0], f["neck"][1] + 0.001 * 0]
        m = guide_checks.check_frames(frames)
        self.assertEqual(tuple(m["strike_axis"]), guide_checks.DEFAULT_STRIKE_AXIS)


if __name__ == "__main__":
    unittest.main()
