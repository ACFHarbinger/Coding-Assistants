"""fx_over_idle_roster.py --swing-scale: key scaling and warp behaviour (CPU, no ffmpeg)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from pipeline.src.assets.effects import fx_over_idle_roster as r  # noqa: E402

SIZE = (480, 640)


def _joints(kind: str) -> dict[str, tuple[float, float]]:
    path = r.DEFAULT_BLOCK_JOINTS if kind == "block" else r.DEFAULT_ADVANCE_JOINTS
    return r.load_joints(REPO / path, SIZE)


def _noise() -> Image.Image:
    rng = np.random.default_rng(3)
    arr = rng.integers(0, 255, (SIZE[1], SIZE[0], 4), dtype=np.uint8)
    arr[..., 3] = 255
    return Image.fromarray(arr, "RGBA")


def _ramp() -> Image.Image:
    """R = x/2, G = y/3 (px units recoverable), so sampled shifts are measurable."""
    gy, gx = np.mgrid[0:SIZE[1], 0:SIZE[0]]
    arr = np.stack([gx // 2, gy // 3, np.zeros_like(gx), np.full_like(gx, 255)], -1)
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def _shift_at(out: Image.Image, x: int, y: int) -> float:
    """Pixel travel of the content at (x, y): source coord the warp sampled there."""
    px = out.getpixel((x, y))
    return float(np.hypot(px[0] * 2 - x, px[1] * 3 - y))


class SwingScaleTests(unittest.TestCase):
    def test_scale_key_identity_and_scaling(self) -> None:
        key = (3.8, -3.5, -9.5)
        self.assertIs(r.scale_key(key, 1.0), key)
        self.assertEqual(r.scale_key(key, 2.0), (7.6, -7.0, -19.0))
        self.assertEqual(r.scale_key((0.0, 0.0, 0.0), 2.0), (0.0, 0.0, 0.0))

    def test_cli_default_is_one(self) -> None:
        import argparse
        from unittest import mock

        seen: dict[str, float] = {}

        def fake(kind, *a, **kw):  # noqa: ANN001
            seen[kind] = kw["swing_scale"]
            return Path("x.ogv")

        with mock.patch.object(r, "compose_roster_fx", fake):
            r.main(["--warp"])
            self.assertEqual(seen, {"block": 1.0, "advance": 1.0})
            r.main(["--warp", "--swing-scale", "2.0"])
            self.assertEqual(seen, {"block": 2.0, "advance": 2.0})
        self.assertTrue(argparse)

    def test_block_warp_moves_more_at_larger_scale(self) -> None:
        img, j = _ramp(), _joints("block")
        key = r.BLOCK_WARP_KEYS[5]
        one = r.warp_block_frame(img, j, *r.scale_key(key, 1.0))
        two = r.warp_block_frame(img, j, *r.scale_key(key, 2.0))
        self.assertGreater(_shift_at(one, 108, 258), 8.0)
        self.assertGreater(_shift_at(two, 108, 258), 1.6 * _shift_at(one, 108, 258))

    def test_advance_warp_moves_more_at_larger_scale(self) -> None:
        img, j = _ramp(), _joints("advance")
        s, c = r.ADVANCE_SWORD_WARP_KEYS[6], r.ADVANCE_CLOAK_WARP_KEYS[6]
        one = r.warp_advance_frame(img, j, r.scale_key(s, 1.0), r.scale_key(c, 1.0))
        two = r.warp_advance_frame(img, j, r.scale_key(s, 2.0), r.scale_key(c, 2.0))
        self.assertGreater(_shift_at(one, 100, 344), 3.0)
        self.assertGreater(_shift_at(two, 100, 344), 1.6 * _shift_at(one, 100, 344))

    def test_face_and_torso_stay_pinned_at_scale_two(self) -> None:
        img = _noise()
        out = r.warp_block_frame(img, _joints("block"), *r.scale_key(r.BLOCK_WARP_KEYS[5], 2.0))
        box = (260, 120, 380, 330)  # bust/torso, right of the torso pin
        self.assertTrue(np.array_equal(np.asarray(img.crop(box)), np.asarray(out.crop(box))))


def _alpha_px(layer: Image.Image) -> int:
    return int((np.asarray(layer)[..., 3] > 0).sum())


class FxScaleAndTightWarpTests(unittest.TestCase):
    def test_fx_scale_default_is_unchanged_and_smaller_shrinks(self) -> None:
        base, _ = r._make_advance_fx(SIZE)
        same, _ = r._make_advance_fx(SIZE, fx_scale=1.0)
        small, _ = r._make_advance_fx(SIZE, fx_scale=0.6)
        for f in base:
            self.assertTrue(np.array_equal(np.asarray(base[f]), np.asarray(same[f])))
        for f in (4, 5, 6, 7):
            self.assertLess(_alpha_px(small[f]), 0.8 * _alpha_px(base[f]), f"frame {f}")

    def test_cli_passes_advance_options(self) -> None:
        from unittest import mock

        seen: dict[str, dict] = {}

        def fake(kind, *a, **kw):  # noqa: ANN001
            seen[kind] = kw
            return Path("x.ogv")

        with mock.patch.object(r, "compose_roster_fx", fake):
            r.main(["--warp", "--only", "advance"])
            self.assertEqual(
                (seen["advance"]["fx_scale"], seen["advance"]["tight_warp"]), (1.0, False)
            )
            r.main(["--warp", "--only", "advance", "--fx-scale", "0.6", "--tight-warp",
                    "--trail", "0.25", "--cloak-scale", "1.2"])
            kw = seen["advance"]
            self.assertEqual((kw["fx_scale"], kw["tight_warp"], kw["trail"]), (0.6, True, 0.25))
            self.assertEqual(kw["cloak_scale"], 1.2)

    def test_default_warp_unchanged_by_tight_flag_off(self) -> None:
        img, j = _noise(), _joints("advance")
        s, c = r.ADVANCE_SWORD_WARP_KEYS[6], r.ADVANCE_CLOAK_WARP_KEYS[6]
        a = r.warp_advance_frame(img, j, s, c)
        b = r.warp_advance_frame(img, j, s, c, tight=False)
        self.assertTrue(np.array_equal(np.asarray(a), np.asarray(b)))

    def test_tight_warp_keeps_body_pinned_and_narrows_support(self) -> None:
        img, j = _noise(), _joints("advance")
        s = r.scale_key(r.ADVANCE_SWORD_WARP_KEYS[6], 2.0)
        c = r.scale_key(r.ADVANCE_CLOAK_WARP_KEYS[6], 1.2)
        loose = np.asarray(r.warp_advance_frame(img, j, s, c)).astype(int)
        tight = np.asarray(r.warp_advance_frame(img, j, s, c, tight=True)).astype(int)
        src = np.asarray(img).astype(int)
        body = (slice(130, 600), slice(190, 270))  # torso/legs column, between both pins
        self.assertTrue(np.array_equal(src[body], tight[body]))
        moved_loose = (np.abs(loose - src).sum(axis=2) > 0).sum()
        moved_tight = (np.abs(tight - src).sum(axis=2) > 0).sum()
        self.assertLess(moved_tight, moved_loose)

    def test_background_guard_zero_on_orange_one_on_dark(self) -> None:
        arr = np.zeros((64, 64, 4), np.float32)
        arr[..., 3] = 255
        arr[:, 32:, :3] = (230, 110, 30)  # bright orange beam
        g = r._background_guard(arr)
        self.assertLess(float(g[32, 50]), 0.05)
        self.assertGreater(float(g[32, 4]), 0.95)

    def test_trail_only_touches_moved_pixels(self) -> None:
        a = Image.new("RGBA", (32, 32), (10, 10, 10, 255))
        g = a.copy()
        g.paste((200, 50, 50, 255), (20, 20, 28, 28))
        out = np.asarray(r.blend_trail(a, g, 0.5))
        self.assertTrue(np.array_equal(out[:8, :8], np.asarray(a)[:8, :8]))
        self.assertGreater(int(out[24, 24, 0]), 10)
        self.assertLess(int(out[24, 24, 0]), 200)


if __name__ == "__main__":
    unittest.main()
