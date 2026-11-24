"""rig_preview.py: hinge chain, easing, and a synthetic 3-part render. No GPU."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.sprites import rig_preview  # noqa: E402


def _png(path: Path, size: tuple[int, int], color: tuple[int, int, int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", size, color).save(path)


def _parts(root: Path) -> Path:
    """Torso, arm hinged at the same pivot, blade 20 px to the right of the arm."""
    parts = root / "parts"
    _png(parts / "torso.png", (10, 20), (200, 40, 40, 255))
    _png(parts / "arm.png", (16, 8), (40, 40, 200, 255))
    _png(parts / "blade.png", (8, 8), (40, 180, 40, 255))
    payload = {
        "format": "rp-rig-parts@1",
        "size": [80, 40],
        "painter_order": ["torso", "arm", "blade"],
        "parts": [
            {
                "name": "torso",
                "file": "parts/torso.png",
                "bbox": [10, 10, 20, 30],
                "pivot": [20, 10],
                "parent": None,
            },
            {
                "name": "arm",
                "file": "parts/arm.png",
                "bbox": [20, 8, 36, 16],
                "pivot": [20, 10],
                "parent": "torso",
            },
            {
                "name": "blade",
                "file": "parts/blade.png",
                "bbox": [40, 8, 48, 16],
                "pivot": [40, 10],
                "parent": "arm",
            },
        ],
    }
    path = root / "parts.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _keys(root: Path, **extra: object) -> Path:
    payload: dict[str, object] = {
        "format": "rp-rig-keys@1",
        "parts": "parts.json",
        "fps": 8,
        "frames": 4,
        "loop": True,
        "keyframes": [
            {"frame": 0, "easing": "linear", "root": {"dx": 0, "dy": 0}, "parts": {}},
            {"frame": 2, "easing": "linear", "parts": {"torso": {"rot": 8}}},
        ],
    }
    payload.update(extra)
    path = root / "keys.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


class RigMathTests(unittest.TestCase):
    def test_easing_and_linear_midpoint(self) -> None:
        self.assertEqual(rig_preview.ease("linear", 0.5), 0.5)
        self.assertEqual(rig_preview.ease("ease_in", 0.5), 0.25)
        self.assertEqual(rig_preview.ease("ease_in_out", 0.5), 0.5)
        with self.assertRaises(ValueError):
            rig_preview.ease("bounce", 0.5)

    def test_clockwise_quarter_turn_sends_right_down(self) -> None:
        x, y = rig_preview.rotate_cw(20, 0, 90)
        self.assertAlmostEqual(x, 0.0, places=5)
        self.assertAlmostEqual(y, 20.0, places=5)

    def test_chain_orbits_the_blade_around_the_shoulder(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            parts = rig_preview.load_parts(_parts(root))
            keys = rig_preview.load_keys(_keys(root))
            expanded = rig_preview.expand_keys(keys, list(parts.parts))
            root_xy, poses = rig_preview.pose_at(expanded, keys.frames, keys.loop, 2)
            poses = {**poses, "torso": rig_preview.PartPose(rot=90)}
            placed = rig_preview.world_pivots(parts, poses, root_xy)
            self.assertAlmostEqual(placed["arm"][0][0], 20.0, places=5)
            self.assertAlmostEqual(placed["arm"][0][1], 10.0, places=5)
            self.assertAlmostEqual(placed["blade"][0][0], 20.0, places=5)
            self.assertAlmostEqual(placed["blade"][0][1], 30.0, places=5)
            self.assertAlmostEqual(placed["blade"][1], 90.0, places=5)

    def test_root_shift_moves_a_parentless_pivot(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            parts = rig_preview.load_parts(_parts(root))
            rest = {name: rig_preview.PartPose() for name in parts.parts}
            placed = rig_preview.world_pivots(parts, rest, (5.0, 0.0))
            self.assertEqual(placed["torso"][0], (25.0, 10.0))
            self.assertEqual(placed["blade"][0], (45.0, 10.0))

    def test_mid_key_is_halfway_and_the_loop_returns(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            parts = rig_preview.load_parts(_parts(root))
            keys = rig_preview.load_keys(_keys(root))
            expanded = rig_preview.expand_keys(keys, list(parts.parts))
            _, mid = rig_preview.pose_at(expanded, keys.frames, True, 1)
            self.assertAlmostEqual(mid["torso"].rot, 4.0, places=5)
            _, back = rig_preview.pose_at(expanded, keys.frames, True, 3)
            self.assertAlmostEqual(back["torso"].rot, 4.0, places=5)
            _, held = rig_preview.pose_at(expanded, keys.frames, False, 3)
            self.assertAlmostEqual(held["torso"].rot, 8.0, places=5)

    def test_default_chain_is_shoulder_elbow_wrist_dagger(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            names = ("torso", "upper_arm_R", "forearm_R", "hand_R", "dagger")
            part_rows = []
            for name in names:
                _png(root / "parts" / f"{name}.png", (2, 2), (255, 0, 0, 255))
                part_rows.append(
                    {
                        "name": name,
                        "file": f"parts/{name}.png",
                        "bbox": [0, 0, 2, 2],
                        "pivot": [1, 1],
                    }
                )
            path = root / "parts.json"
            path.write_text(
                json.dumps({"format": "rp-rig-parts@1", "size": [4, 4], "parts": part_rows}),
                encoding="utf-8",
            )
            loaded = rig_preview.load_parts(path)
            self.assertIsNone(loaded.parts["torso"].parent)
            self.assertEqual(loaded.parts["upper_arm_R"].parent, "torso")
            self.assertEqual(loaded.parts["forearm_R"].parent, "upper_arm_R")
            self.assertEqual(loaded.parts["hand_R"].parent, "forearm_R")
            self.assertEqual(loaded.parts["dagger"].parent, "hand_R")


class RigRenderTests(unittest.TestCase):
    def test_rest_pixel_hides_and_fx_overlays(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _parts(root)
            _png(root / "fx.png", (80, 40), (0, 0, 0, 0))
            flash = Image.open(root / "fx.png")
            flash.putpixel((1, 1), (255, 255, 0, 255))
            flash.save(root / "fx.png")
            flash.close()
            _keys(
                root,
                frames=2,
                hide_parts={"1": ["blade"]},
                fx_overlays={"0": "fx.png"},
                keyframes=[{"frame": 0, "easing": "linear", "parts": {}}],
            )
            written = rig_preview.render_rig(root / "keys.json", root / "out", ogv=False)
            frames = [path for path in written if path.parent.name == "frames"]
            self.assertEqual(len(frames), 2)
            with Image.open(frames[0]) as image:
                self.assertEqual(image.getpixel((44, 12)), (40, 180, 40))
                self.assertEqual(image.getpixel((1, 1)), (255, 255, 0))
            with Image.open(frames[1]) as image:
                self.assertEqual(image.getpixel((44, 12)), rig_preview.PLATE)
            self.assertTrue((root / "out" / "strip.png").is_file())

    def test_fx_overlays_stay_on_their_frame_and_leave_the_loop_seam_alone(self) -> None:
        """T171: strike-frame FX contract on the measured-cut keys shape.

        fx_overlays apply to their frame only (no leak to neighbours), compose
        with hide_parts on the same frame (dagger hidden under the f30 smear),
        and a mid-loop fx never touches the last-frame vs frame-0 loop seam.
        """
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _parts(root)
            flash = Image.new("RGBA", (80, 40), (0, 0, 0, 0))
            for y in range(2, 6):
                for x in range(60, 64):
                    flash.putpixel((x, y), (255, 255, 0, 255))
            flash.save(root / "fx.png")
            flash.close()
            keys = _keys(
                root,
                frames=4,
                hide_parts={"1": ["blade"]},
                fx_overlays={"1": "fx.png"},
                keyframes=[{"frame": 0, "easing": "linear", "parts": {}}],
            )
            written = rig_preview.render_rig(keys, root / "out", ogv=False)
            frames = sorted(path for path in written if path.parent.name == "frames")
            self.assertEqual(len(frames), 4)

            def fx_pixels(path: Path) -> int:
                with Image.open(path) as image:
                    return sum(
                        1
                        for y in range(2, 6)
                        for x in range(60, 64)
                        if image.getpixel((x, y)) == (255, 255, 0)
                    )

            # Frame 1 carries the fx and hides the blade; neighbours keep the
            # blade and gain no fx residue.
            self.assertEqual(fx_pixels(frames[1]), 16)
            for index in (0, 2, 3):
                self.assertEqual(fx_pixels(frames[index]), 0)
            with Image.open(frames[1]) as image:
                self.assertEqual(image.getpixel((44, 12)), rig_preview.PLATE)
            with Image.open(frames[0]) as image:
                self.assertEqual(image.getpixel((44, 12)), (40, 180, 40))
            # A single key holds the rest pose for the whole loop, so the
            # last frame must still equal frame 0 exactly at the seam.
            report = rig_preview.check_loop(frames, root / "loop")
            self.assertTrue(report.ok)

    def test_fx_only_renders_plate_and_overlays_without_parts(self) -> None:
        """T181: --fx-only is the retired rig's still-plate FX testbed mode."""
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _parts(root)
            _png(root / "bg.png", (80, 40), (90, 90, 90, 255))
            parts = json.loads((root / "parts.json").read_text(encoding="utf-8"))
            parts["background"] = "bg.png"
            (root / "parts.json").write_text(json.dumps(parts), encoding="utf-8")
            flash = Image.new("RGBA", (80, 40), (0, 0, 0, 0))
            for y in range(2, 6):
                for x in range(60, 64):
                    flash.putpixel((x, y), (255, 255, 0, 255))
            flash.save(root / "fx.png")
            flash.close()
            keys = _keys(
                root,
                frames=3,
                fx_overlays={"1": "fx.png"},
                keyframes=[{"frame": 0, "easing": "linear", "parts": {}}],
            )
            self.assertEqual(
                rig_preview.main([str(keys), "--fx-only", "--no-ogv", "--out", str(root / "out")]),
                0,
            )
            frames = sorted((root / "out" / "frames").glob("*.png"))
            self.assertEqual(len(frames), 3)
            with Image.open(frames[1]) as image:
                self.assertEqual(image.getpixel((62, 3)), (255, 255, 0))
                # Parts are not posed: the torso's rest pixel reads the plate.
                self.assertEqual(image.getpixel((14, 14)), (90, 90, 90))
            for index in (0, 2):
                with Image.open(frames[index]) as image:
                    self.assertEqual(image.getpixel((62, 3)), (90, 90, 90))
                    self.assertEqual(image.getpixel((14, 14)), (90, 90, 90))
            self.assertTrue((root / "out" / "strip.png").is_file())
            with self.assertRaises(SystemExit) as raised:
                rig_preview.main(
                    [str(keys), "--fx-only", "--check-artefacts", "--out", str(root / "bad")]
                )
            self.assertEqual(raised.exception.code, 2)  # argparse mutual-exclusion error

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_ogv_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _parts(root)
            _keys(root, frames=2, loop=False, keyframes=[{"frame": 0, "easing": "linear"}])
            written = rig_preview.render_rig(root / "keys.json", root / "out")
            ogvs = [path for path in written if path.suffix == ".ogv"]
            self.assertEqual(len(ogvs), 1)
            self.assertGreater(ogvs[0].stat().st_size, 0)

    def test_cli_refuses_a_bad_format(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "keys.json"
            path.write_text("{}", encoding="utf-8")
            code = rig_preview.main([str(path), "--no-ogv", "--out", str(Path(raw) / "out")])
            self.assertEqual(code, 1)

    def test_feather_softens_only_the_edge_and_pad_stays_clear_at_rest(self) -> None:
        block = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
        block.paste(Image.new("RGBA", (4, 4), (255, 0, 0, 255)), (2, 2))
        softened = rig_preview._feather_image(block, 1)
        edge = softened.getpixel((2, 2))
        neighbour = softened.getpixel((1, 2))
        self.assertIsInstance(edge, tuple)
        self.assertIsInstance(neighbour, tuple)
        assert isinstance(edge, tuple)
        assert isinstance(neighbour, tuple)
        self.assertLess(edge[3], 255)
        self.assertGreater(neighbour[3], 0)
        padded, pivot, owned = rig_preview.prepare_part(
            block, rig_preview.PartDef("a", Path("a.png"), (2, 2, 6, 6), (2, 2), None, 0, 2)
        )
        self.assertTrue(owned)
        self.assertEqual(padded.size, (12, 12))
        self.assertEqual(pivot, (2.0, 2.0))
        corner = padded.getpixel((0, 0))
        self.assertIsInstance(corner, tuple)
        assert isinstance(corner, tuple)
        self.assertEqual(corner[3], 0)
        padded.close()
        softened.close()
        block.close()

    def test_order_override_puts_the_arm_behind_the_torso(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _png(root / "torso.png", (4, 4), (200, 0, 0, 255))
            _png(root / "arm.png", (4, 4), (0, 0, 200, 255))
            payload = {
                "format": "rp-rig-parts@1",
                "size": [4, 4],
                "source": "still.png",
                "painter_order": ["torso", "arm"],
                "parts": [
                    {
                        "name": "torso",
                        "file": "torso.png",
                        "bbox": [0, 0, 4, 4],
                        "pivot": [0, 0],
                        "parent": None,
                    },
                    {
                        "name": "arm",
                        "file": "arm.png",
                        "bbox": [0, 0, 4, 4],
                        "pivot": [0, 0],
                        "parent": "torso",
                    },
                ],
            }
            Image.new("RGB", (4, 4), (0, 0, 200)).save(root / "still.png")
            (root / "parts.json").write_text(json.dumps(payload), encoding="utf-8")
            _keys(
                root,
                frames=2,
                painter_order={"1": ["arm", "torso"]},
                keyframes=[{"frame": 0, "easing": "linear", "parts": {}}],
            )
            written = rig_preview.render_rig(root / "keys.json", root / "out", ogv=False)
            frames = sorted(path for path in written if path.parent.name == "frames")
            with Image.open(frames[0]) as image:
                self.assertEqual(image.getpixel((1, 1)), (0, 0, 200))
            with Image.open(frames[1]) as image:
                self.assertEqual(image.getpixel((1, 1)), (200, 0, 0))

    def test_check_rest_passes_the_fixture_and_fails_a_mismatch(self) -> None:
        fixture = Path(__file__).parent / "fixtures" / "rig_rest" / "parts.json"
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            code = rig_preview.main(["--check-rest", str(fixture), "--out", str(root / "ok")])
            self.assertEqual(code, 0)
            self.assertTrue((root / "ok" / "rest_diff.png").is_file())
            self.assertTrue((root / "ok" / "overlaps.png").is_file())
            report = rig_preview.check_rest(fixture, root / "report")
            self.assertEqual(report.mean_abs, 0.0)
            self.assertEqual(report.max_abs, 0)
            self.assertEqual(report.overlaps, ())
            bad = json.loads(fixture.read_text(encoding="utf-8"))
            bad["parts"][0]["file"] = "right.png"
            (root / "parts.json").write_text(json.dumps(bad), encoding="utf-8")
            for name in ("still.png", "left.png", "right.png"):
                (root / name).write_bytes((fixture.parent / name).read_bytes())
            failed = rig_preview.main(
                ["--check-rest", str(root / "parts.json"), "--out", str(root / "bad")]
            )
            self.assertEqual(failed, 1)

    def test_artefact_check_clean_and_detects_stray_dark_bright_and_off_canvas(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _parts(root)
            # Clean synthetic render: all parts inside canvas, no stray dark/bright regions.
            clean_keys = _keys(
                root,
                frames=3,
                loop=True,
                keyframes=[
                    {"frame": 0, "easing": "linear", "root": {"dx": 0, "dy": 0}, "parts": {}},
                    {"frame": 1, "easing": "linear", "parts": {"torso": {"rot": 5}}},
                    {"frame": 2, "easing": "linear", "parts": {"torso": {"rot": 0}}},
                ],
            )
            clean_report = rig_preview.check_artefacts(clean_keys)
            self.assertTrue(clean_report.ok)
            self.assertEqual(clean_report.failing_frames, ())
            self.assertEqual(
                rig_preview.main(
                    [str(clean_keys), "--no-ogv", "--check-artefacts", "--out", str(root / "clean")]
                ),
                0,
            )

            # Stray dark and bright blobs outside the figure mask via an fx overlay.
            fx = Image.new("RGBA", (80, 40), (0, 0, 0, 0))
            for y in range(2, 6):
                for x in range(60, 64):
                    fx.putpixel((x, y), (0, 0, 0, 255))
            for y in range(25, 29):
                for x in range(60, 64):
                    fx.putpixel((x, y), (255, 255, 255, 255))
            fx.save(root / "stray_fx.png")
            fx.close()
            stray_keys = _keys(
                root,
                frames=2,
                loop=False,
                fx_overlays={"1": "stray_fx.png"},
                keyframes=[{"frame": 0, "easing": "linear", "parts": {}}],
            )
            stray_report = rig_preview.check_artefacts(stray_keys)
            self.assertFalse(stray_report.ok)
            self.assertTrue(stray_report.frames[0].ok)
            kinds = {region.kind for region in stray_report.frames[1].stray_regions}
            self.assertEqual(kinds, {"dark", "bright"})
            self.assertEqual(
                rig_preview.main(
                    [str(stray_keys), "--no-ogv", "--check-artefacts", "--out", str(root / "stray")]
                ),
                1,
            )

            # Part pushed off-canvas on frame 1.
            off_keys = _keys(
                root,
                frames=2,
                loop=False,
                keyframes=[
                    {"frame": 0, "easing": "linear", "root": {"dx": 0, "dy": 0}, "parts": {}},
                    {"frame": 1, "easing": "linear", "root": {"dx": -15, "dy": 0}, "parts": {}},
                ],
            )
            off_report = rig_preview.check_artefacts(off_keys)
            self.assertFalse(off_report.ok)
            self.assertIn("torso", off_report.frames[1].off_canvas)

    def test_debug_parts_writes_tinted_labelled_frames_and_strip(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _parts(root)
            keys_path = _keys(
                root,
                frames=2,
                loop=False,
                keyframes=[{"frame": 0, "easing": "linear", "parts": {}}],
            )
            code = rig_preview.main(
                [str(keys_path), "--no-ogv", "--debug-parts", "--out", str(root / "dbg")]
            )
            self.assertEqual(code, 0)
            debug_frame = root / "dbg" / "debug_frames" / "frame_0000.png"
            normal_frame = root / "dbg" / "frames" / "frame_0000.png"
            self.assertTrue(debug_frame.is_file())
            self.assertTrue((root / "dbg" / "debug_strip.png").is_file())
            with Image.open(debug_frame) as dbg, Image.open(normal_frame) as norm:
                self.assertEqual(dbg.size, norm.size)
                # Tinted torso pixel differs from untinted torso color.
                self.assertNotEqual(dbg.getpixel((12, 12)), norm.getpixel((12, 12)))

    def test_loop_check_passes_matching_ends_and_fails_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _parts(root)
            ok_keys = _keys(
                root,
                frames=3,
                loop=False,
                keyframes=[
                    {"frame": 0, "easing": "linear", "parts": {"torso": {"rot": 0}}},
                    {"frame": 1, "easing": "linear", "parts": {"torso": {"rot": 10}}},
                    {"frame": 2, "easing": "linear", "parts": {"torso": {"rot": 0}}},
                ],
            )
            self.assertEqual(
                rig_preview.main(
                    [str(ok_keys), "--no-ogv", "--loop-check", "--out", str(root / "loop_ok")]
                ),
                0,
            )
            self.assertTrue((root / "loop_ok" / "loop_diff.png").is_file())

            bad_keys = _keys(
                root,
                frames=2,
                loop=False,
                keyframes=[
                    {"frame": 0, "easing": "linear", "root": {"dx": 0, "dy": 0}, "parts": {}},
                    {"frame": 1, "easing": "linear", "root": {"dx": 10, "dy": 0}, "parts": {}},
                ],
            )
            self.assertEqual(
                rig_preview.main(
                    [str(bad_keys), "--no-ogv", "--loop-check", "--out", str(root / "loop_bad")]
                ),
                1,
            )
            self.assertTrue((root / "loop_bad" / "loop_diff.png").is_file())


if __name__ == "__main__":
    unittest.main()
