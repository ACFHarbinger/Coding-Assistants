"""Tests for Round 10 Stitch backend (#199): all 7 Merge modes, naming, OpenCV+ASP, job.run.

CPU-only, offline, zero downloads, zero writes outside TemporaryDirectory.
"""

from __future__ import annotations

import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image as PilImage
from pipeline.src import config as pipeline_config
from pipeline.src.catalog import db as catalog_db
from pipeline.src.stitch import (
    ALIGNMENT_MODES,
    STITCH_MODES,
)
from pipeline.src.stitch import (
    cli as stitch_cli,
)
from pipeline.src.stitch import (
    job as stitch_job,
)
from pipeline.src.stitch import (
    layouts as stitch_layouts,
)
from pipeline.src.stitch import (
    naming as stitch_naming,
)


def _save_solid(path: Path, width: int, height: int, rgb: tuple[int, int, int]) -> Path:
    PilImage.new("RGB", (width, height), rgb).save(path, format="PNG")
    return path


def _save_rgba(path: Path, width: int, height: int, rgba: tuple[int, int, int, int]) -> Path:
    PilImage.new("RGBA", (width, height), rgba).save(path, format="PNG")
    return path


def _textured_scene(width: int, height: int, seed: int = 199) -> np.ndarray:
    """Deterministic multi-frequency anime-like test scene for overlap / pan tests."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:height, 0:width]
    r = (110 + 45 * np.sin(xx / 9.0) + 35 * np.cos(yy / 11.0))
    g = (120 + 40 * np.cos((xx + yy) / 13.0) + 30 * np.sin(xx / 5.0))
    b = (130 + 45 * np.sin((xx - yy) / 10.0) + 25 * np.cos(yy / 7.0))
    scene = np.stack([r, g, b], axis=-1)
    # Add crisp distinct blocks/edges so FFT NCC and vertical NCC lock cleanly.
    for _ in range(32):
        bx = int(rng.integers(0, max(1, width - 20)))
        by = int(rng.integers(0, max(1, height - 20)))
        bw = int(rng.integers(8, 22))
        bh = int(rng.integers(8, 22))
        col = rng.integers(30, 235, size=(3,)).astype(np.float64)
        scene[by : by + bh, bx : bx + bw] = col
    return np.clip(scene, 0, 255).astype(np.uint8)


class NamingAndRootGuardTests(unittest.TestCase):
    def test_lowest_unused_n_and_gap_rule(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            p1, n1 = stitch_naming.next_stitch_path(out_dir, "ep01", ".png")
            self.assertEqual((p1.name, n1), ("ep01_stitch1.png", 1))

            # Populate 1..5 and 7..12 -> next unused MUST be 6.
            for idx in [*range(1, 6), *range(7, 13)]:
                (out_dir / f"ep01_stitch{idx}.png").write_bytes(b"x")
            p_gap, n_gap = stitch_naming.next_stitch_path(out_dir, "ep01", ".png")
            self.assertEqual((p_gap.name, n_gap), ("ep01_stitch6.png", 6))

            # Fill 6 -> next unused must jump to 13.
            (out_dir / "ep01_stitch6.png").write_bytes(b"x")
            p_next, n_next = stitch_naming.next_stitch_path(out_dir, "ep01", ".png")
            self.assertEqual((p_next.name, n_next), ("ep01_stitch13.png", 13))

            # Leading-zero counter occupies its integer value; GIF extension is independent.
            (out_dir / "clip_stitch01.gif").write_bytes(b"x")
            p_gif, n_gif = stitch_naming.next_stitch_path(out_dir, "clip", ".gif")
            self.assertEqual((p_gif.name, n_gif), ("clip_stitch2.gif", 2))

    def test_unsafe_stem_and_forbidden_output_dirs_rejected(self) -> None:
        for bad in ("", "   ", "../evil", "a/b", "a\\b", ".."):
            with self.assertRaises(ValueError):
                stitch_naming.sanitize_stem(bad)

        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp) / "home"
            fake_repo = Path(tmp) / "repo"
            (fake_home / "Downloads" / "Data").mkdir(parents=True)
            (fake_home / "Rogue-Play-Datasets" / "Outfits").mkdir(parents=True)
            (fake_repo / "game" / "art").mkdir(parents=True)

            with self.assertRaises(ValueError):
                stitch_naming.validate_output_dir(
                    fake_home / "Downloads" / "Data" / "sub",
                    repo_root=fake_repo,
                    home_dir=fake_home,
                )
            with self.assertRaises(ValueError):
                stitch_naming.validate_output_dir(
                    fake_home / "Rogue-Play-Datasets" / "Outfits" / "set1",
                    repo_root=fake_repo,
                    home_dir=fake_home,
                )
            with self.assertRaises(ValueError):
                stitch_naming.validate_output_dir(
                    fake_repo / "game" / "art",
                    repo_root=fake_repo,
                    home_dir=fake_home,
                )

            resolved = stitch_naming.resolve_output_dir(
                None,
                env={"ROGUE_PLAY_DATA": str(Path(tmp) / "rpdata")},
                repo_root=fake_repo,
                home_dir=fake_home,
            )
            self.assertEqual(resolved, (Path(tmp) / "rpdata" / "stitch").resolve())


class LayoutModesTests(unittest.TestCase):
    def test_horizontal_spacing_and_all_six_alignments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            a = _save_solid(d / "a.png", 40, 20, (220, 20, 20))
            b = _save_solid(d / "b.png", 30, 60, (20, 20, 220))

            expected_dims = {
                "default": (76, 60),
                "top_left": (76, 60),
                "bottom_right": (76, 60),
                "center": (76, 60),
                # scaled_grow grows A (40x20 -> 120x60) to match B's height 60: 120 + 6 + 30 = 156
                "scaled_grow": (156, 60),
                # squish_shrink shrinks B (30x60 -> 10x20) to match A's height 20: 40 + 6 + 10 = 56
                "squish_shrink": (56, 20),
            }
            for align in ALIGNMENT_MODES:
                out = d / f"h_{align}.png"
                res = stitch_layouts.render_horizontal([a, b], out, spacing=6, alignment=align)
                self.assertEqual((res.width, res.height), expected_dims[align], align)
                with PilImage.open(out) as img:
                    self.assertEqual(img.size, expected_dims[align], align)
                    if align == "top_left":
                        self.assertEqual(img.getpixel((5, 5)), (220, 20, 20))
                        self.assertEqual(img.getpixel((5, 50)), (255, 255, 255))
                    elif align == "bottom_right":
                        self.assertEqual(img.getpixel((5, 5)), (255, 255, 255))
                        self.assertEqual(img.getpixel((5, 50)), (220, 20, 20))
                    elif align in ("default", "center"):
                        self.assertEqual(img.getpixel((5, 5)), (255, 255, 255))
                        self.assertEqual(img.getpixel((5, 30)), (220, 20, 20))
                    # Verify 6px white spacing gap for non-scaled alignments
                    if align not in ("scaled_grow", "squish_shrink"):
                        self.assertEqual(img.getpixel((42, 30)), (255, 255, 255))

    def test_vertical_spacing_and_all_six_alignments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            a = _save_solid(d / "a.png", 20, 40, (20, 200, 20))
            b = _save_solid(d / "b.png", 60, 30, (200, 200, 20))

            expected_dims = {
                "default": (60, 78),
                "top_left": (60, 78),
                "bottom_right": (60, 78),
                "center": (60, 78),
                # scaled_grow: A (20x40 -> 60x120) + 8 + 30 = 158
                "scaled_grow": (60, 158),
                # squish_shrink: B (60x30 -> 20x10) -> 40 + 8 + 10 = 58
                "squish_shrink": (20, 58),
            }
            for align in ALIGNMENT_MODES:
                out = d / f"v_{align}.png"
                res = stitch_layouts.render_vertical([a, b], out, spacing=8, alignment=align)
                self.assertEqual((res.width, res.height), expected_dims[align], align)
                with PilImage.open(out) as img:
                    if align == "top_left":
                        self.assertEqual(img.getpixel((5, 5)), (20, 200, 20))
                        self.assertEqual(img.getpixel((50, 5)), (255, 255, 255))
                    elif align == "bottom_right":
                        self.assertEqual(img.getpixel((5, 5)), (255, 255, 255))
                        self.assertEqual(img.getpixel((50, 5)), (20, 200, 20))

    def test_grid_auto_explicit_and_alignments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            imgs = [
                _save_solid(d / f"g{i}.png", 20 if i % 2 == 0 else 40, 30, (40 * i, 100, 180))
                for i in range(3)
            ]
            # Auto 3 images -> 2 cols x 2 rows, cell 40x30, spacing 4 -> (84, 64)
            out_auto = d / "grid_auto.png"
            res = stitch_layouts.render_grid(imgs, out_auto, spacing=4, alignment="center")
            self.assertEqual((res.width, res.height), (84, 64))

            # squish_shrink -> cell 20x30 -> (44, 64)
            out_sq = d / "grid_sq.png"
            res_sq = stitch_layouts.render_grid(imgs, out_sq, spacing=4, alignment="squish_shrink")
            self.assertEqual((res_sq.width, res_sq.height), (44, 64))

            # Explicit 1x3 -> (128, 30)
            out_1x3 = d / "grid_1x3.png"
            res_1x3 = stitch_layouts.render_grid(imgs, out_1x3, spacing=4, rows=1, cols=3)
            self.assertEqual((res_1x3.width, res_1x3.height), (128, 30))

            with self.assertRaises(ValueError):
                stitch_layouts.render_grid(imgs, d / "too_small.png", rows=1, cols=2)

    def test_canvas_auto_and_explicit_layout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            a = _save_rgba(d / "a.png", 30, 20, (255, 0, 0, 255))
            b = _save_rgba(d / "b.png", 30, 40, (0, 0, 255, 255))

            # Minimal contract call (no canvas_layout) -> RGBA transparent canvas
            out_auto = d / "canvas_auto.png"
            res = stitch_layouts.render_canvas([a, b], out_auto, spacing=10, alignment="top_left")
            self.assertEqual((res.width, res.height), (70, 40))
            with PilImage.open(out_auto) as im:
                self.assertEqual(im.mode, "RGBA")
                self.assertEqual(im.getpixel((35, 10)), (0, 0, 0, 0))  # transparent spacing
                self.assertEqual(im.getpixel((5, 5)), (255, 0, 0, 255))

            # Explicit free placement with z-order override
            out_free = d / "canvas_free.png"
            res_free = stitch_layouts.render_canvas(
                [a, b],
                out_free,
                canvas_width=100,
                canvas_height=80,
                canvas_background="black",
                canvas_layout=[
                    {"path": str(a), "x": 10, "y": 10, "w": 40, "h": 40, "z": 2},
                    {"path": str(b), "x": 20, "y": 20, "w": 40, "h": 40, "z": 1},
                ],
            )
            self.assertEqual((res_free.width, res_free.height), (100, 80))
            with PilImage.open(out_free) as im_free:
                self.assertEqual(im_free.getpixel((0, 0)), (0, 0, 0, 255))
                # (25, 25) is overlapped by both; z=2 (red) wins over z=1 (blue).
                self.assertEqual(im_free.getpixel((25, 25)), (255, 0, 0, 255))

    def test_sequential_detects_vertical_overlap_and_blends(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            full = _textured_scene(120, 260, seed=7)
            # Two overlapping vertical slices (overlap = 80 px): total stacked = 340, true = 260.
            top_slice = d / "s0.png"
            bot_slice = d / "s1.png"
            PilImage.fromarray(full[:170], mode="RGB").save(top_slice)
            PilImage.fromarray(full[90:260], mode="RGB").save(bot_slice)

            out = d / "seq.png"
            res = stitch_layouts.render_sequential([top_slice, bot_slice], out)
            self.assertEqual(res.width, 120)
            # Should match true 260 px height closely (far below unmerged 340 px).
            self.assertLessEqual(abs(res.height - 260), 2, f"got height={res.height}")

            # With spacing > 0, stacks directly with gap (170 + 10 + 170 = 350).
            out_sp = d / "seq_sp.png"
            res_sp = stitch_layouts.render_sequential([top_slice, bot_slice], out_sp, spacing=10)
            self.assertEqual((res_sp.width, res_sp.height), (120, 350))

    def test_gif_duration_and_frames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            f0 = _save_solid(d / "f0.png", 32, 24, (255, 0, 0))
            f1 = _save_solid(d / "f1.png", 32, 24, (0, 255, 0))
            f2 = _save_solid(d / "f2.png", 32, 24, (0, 0, 255))
            out = d / "anim.gif"
            res = stitch_layouts.render_gif([f0, f1, f2], out, gif_ms=140)
            self.assertEqual((res.width, res.height), (32, 24))
            with PilImage.open(out) as gif:
                self.assertEqual(gif.format, "GIF")
                self.assertEqual(getattr(gif, "n_frames", 1), 3)
                self.assertEqual(gif.info.get("duration"), 140)


class PanoramaEnginesAndJobTests(unittest.TestCase):
    def _make_pan_frames(self, directory: Path) -> list[Path]:
        scene = _textured_scene(240, 120, seed=42)
        paths: list[Path] = []
        for idx, x0 in enumerate((0, 14, 28, 42)):
            p = directory / f"pan_{idx:02d}.png"
            PilImage.fromarray(scene[:, x0 : x0 + 140], mode="RGB").save(p)
            paths.append(p)
        return paths

    def test_opencv_lock_entry_valid_and_missing_cv2_is_graceful(self) -> None:
        lock = pipeline_config.load_pipeline_lock()
        self.assertIn(stitch_layouts.OPENCV_LOCK_KEY, lock["entries"])
        entry = lock["entries"][stitch_layouts.OPENCV_LOCK_KEY]
        self.assertEqual(entry["license"], "Apache-2.0")

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            frames = self._make_pan_frames(d)
            with mock.patch("importlib.import_module", side_effect=ImportError("no cv2")):
                with self.assertRaises(RuntimeError) as ctx:
                    stitch_job.run(
                        {
                            "inputs": [str(p) for p in frames],
                            "mode": "panorama",
                            "pan_engine": "opencv",
                            "out_dir": str(d / "out"),
                            "stem": "pan",
                            "catalog": False,
                        }
                    )
                self.assertIn("opencv-python-headless", str(ctx.exception))
                self.assertIn("asp", str(ctx.exception))

    def test_panorama_asp_skip_and_adjacent_emit_poses_and_matches(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            frames = self._make_pan_frames(d)
            out_dir = d / "out"
            cat_path = d / "catalog.sqlite3"
            events: list[tuple[float, str]] = []

            res_skip = stitch_job.run(
                {
                    "inputs": [str(p) for p in frames],
                    "mode": "panorama",
                    "pan_engine": "asp",
                    "pan_mode": "skip",
                    "out_dir": str(out_dir),
                    "stem": "scene",
                    "catalog": True,
                    "catalog_path": str(cat_path),
                    "job_id": "job-pan-1",
                },
                emit=lambda prog, msg: events.append((prog, msg)),
            )
            self.assertEqual(res_skip["n"], 1)
            self.assertEqual(Path(res_skip["output_path"]).name, "scene_stitch1.png")
            self.assertEqual(res_skip["engine_used"], "asp")
            self.assertIsNotNone(res_skip["poses_path"])
            self.assertTrue(Path(res_skip["output_path"]).is_file())
            self.assertTrue(Path(res_skip["poses_path"]).is_file())
            self.assertGreater(res_skip["width"], 140)

            # Verify poses.json keeps ASP match data readable for Match Graph / HITL / etc.
            poses_doc = json.loads(Path(res_skip["poses_path"]).read_text(encoding="utf-8"))
            self.assertEqual(poses_doc["schema"], "rp-stitch-poses@1")
            self.assertEqual(poses_doc["engine"], "asp")
            self.assertEqual(poses_doc["pan_mode"], "skip")
            self.assertEqual(len(poses_doc["poses"]), 4)
            self.assertGreaterEqual(len(poses_doc["matches"]), 3)
            for edge in poses_doc["matches"]:
                for key in ("src_index", "dst_index", "ux", "uy", "rel_scale", "ncc_peak", "psr", "valid"):
                    self.assertIn(key, edge)

            # Progress monotonically non-decreasing and ends at 1.0
            self.assertTrue(events)
            self.assertEqual(events[-1][0], 1.0)
            self.assertEqual([e[0] for e in events], sorted(e[0] for e in events))

            # Catalog row actually persisted in temp SQLite catalog
            row = res_skip["catalog_row"]
            self.assertIsNotNone(row)
            self.assertEqual(row["media_type"], "stitch")
            self.assertEqual(row["ingested_by_job"], "job-pan-1")
            with catalog_db.connect(cat_path) as cat:
                fetched = cat.get_image(row["id"])
                self.assertIsNotNone(fetched)
                self.assertEqual(fetched["media_type"], "stitch")

            # Second run with adjacent compare mode -> increments to stitch2, never overwrites stitch1!
            res_adj = stitch_job.run(
                {
                    "inputs": [str(p) for p in frames],
                    "mode": "panorama",
                    "pan_engine": "asp",
                    "pan_mode": "adjacent",
                    "out_dir": str(out_dir),
                    "stem": "scene",
                    "catalog": False,
                }
            )
            self.assertEqual(res_adj["n"], 2)
            self.assertEqual(Path(res_adj["output_path"]).name, "scene_stitch2.png")
            self.assertNotEqual(res_adj["poses_path"], res_skip["poses_path"])
            poses_adj = json.loads(Path(res_adj["poses_path"]).read_text(encoding="utf-8"))
            self.assertEqual(poses_adj["pan_mode"], "adjacent")

    def test_panorama_opencv_engine_with_mocked_cv2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            frames = self._make_pan_frames(d)
            out_dir = d / "out"

            created_modes: list[int] = []

            class FakeStitcher:
                def setRegistrationResol(self, resol: float) -> None:
                    self.resol = resol

                def estimateTransform(self, imgs: list[np.ndarray]) -> int:
                    self.imgs = imgs
                    return 0

                def composePanorama(self) -> tuple[int, np.ndarray]:
                    # Return a synthetic BGR panorama (pure red in RGB -> (0, 0, 255) in BGR)
                    bgr = np.zeros((120, 200, 3), dtype=np.uint8)
                    bgr[:, :, 2] = 240
                    return 0, bgr

            fake_cv2 = types.SimpleNamespace(
                Stitcher_OK=0,
                Stitcher_ERR_NEED_MORE_IMGS=1,
                Stitcher_ERR_HOMOGRAPHY_EST_FAIL=2,
                Stitcher_ERR_CAMERA_PARAMS_ADJUST_FAIL=3,
                ocl=types.SimpleNamespace(setUseOpenCL=lambda flag: None),
                Stitcher_create=lambda mode=1: (created_modes.append(mode) or FakeStitcher()),
            )

            with mock.patch("importlib.import_module", return_value=fake_cv2):
                res = stitch_job.run(
                    {
                        "inputs": [str(p) for p in frames],
                        "mode": "panorama",
                        "pan_engine": "opencv",
                        "pan_mode": "adjacent",  # ignored for opencv per contract
                        "out_dir": str(out_dir),
                        "stem": "cvpan",
                        "catalog": False,
                    }
                )

            self.assertEqual(res["engine_used"], "opencv")
            self.assertEqual(res["n"], 1)
            self.assertEqual((res["width"], res["height"]), (200, 120))
            self.assertEqual(created_modes, [1])
            # Verify BGR -> RGB conversion preserved red channel
            with PilImage.open(res["output_path"]) as img:
                self.assertEqual(img.getpixel((10, 10)), (240, 0, 0))
            poses = json.loads(Path(res["poses_path"]).read_text(encoding="utf-8"))
            self.assertEqual(poses["engine"], "opencv")

    def test_job_run_all_seven_modes_and_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            frames = self._make_pan_frames(d)
            out_dir = d / "out"

            for mode in STITCH_MODES:
                res = stitch_job.run(
                    {
                        "inputs": [str(p) for p in frames],
                        "mode": mode,
                        "spacing": 4,
                        "alignment": "center",
                        "gif_ms": 120,
                        "pan_engine": "asp",
                        "pan_mode": "skip",
                        "out_dir": str(out_dir),
                        "stem": f"m_{mode}",
                        "catalog": False,
                    }
                )
                expected_ext = ".gif" if mode == "gif" else ".png"
                self.assertEqual(Path(res["output_path"]).suffix, expected_ext, mode)
                self.assertTrue(Path(res["output_path"]).is_file(), mode)
                self.assertEqual(res["n"], 1, mode)
                if mode == "panorama":
                    self.assertEqual(res["engine_used"], "asp")
                    self.assertIsNotNone(res["poses_path"])
                else:
                    self.assertIsNone(res["engine_used"])
                    self.assertIsNone(res["poses_path"])

            # Reject dropped third-party engines, bad modes, bad alignments, bad spacing
            with self.assertRaises(ValueError):
                stitch_job.run({"inputs": [str(frames[0]), str(frames[1])], "mode": "panorama", "pan_engine": "overmix", "out_dir": str(out_dir)})
            with self.assertRaises(ValueError):
                stitch_job.run({"inputs": [str(frames[0])], "mode": "unknown", "out_dir": str(out_dir)})
            with self.assertRaises(ValueError):
                stitch_job.run({"inputs": [str(frames[0])], "mode": "horizontal", "alignment": "bad", "out_dir": str(out_dir)})
            with self.assertRaises(ValueError):
                stitch_job.run({"inputs": [str(frames[0])], "mode": "horizontal", "spacing": -1, "out_dir": str(out_dir)})
            with self.assertRaises(ValueError):
                stitch_job.run({"inputs": [str(frames[0])], "mode": "panorama", "out_dir": str(out_dir)})

    def test_cli_merge_subcommand(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            a = _save_solid(d / "a.png", 20, 20, (10, 20, 30))
            b = _save_solid(d / "b.png", 20, 20, (40, 50, 60))
            out_dir = d / "cli_out"
            rc = stitch_cli.main(
                [
                    "merge",
                    str(a),
                    str(b),
                    "--mode",
                    "horizontal",
                    "--spacing",
                    "4",
                    "--out-dir",
                    str(out_dir),
                    "--stem",
                    "cli",
                    "--no-catalog",
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "cli_stitch1.png").is_file())


if __name__ == "__main__":
    unittest.main()
