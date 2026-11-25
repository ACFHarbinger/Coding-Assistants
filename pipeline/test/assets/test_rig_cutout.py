"""rig_cutout.py: spec validation, masking, fill, LZF, kra framing, end-to-end."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PIL import Image  # noqa: E402

from pipeline.src.assets.sprites import rig_cutout  # noqa: E402


def _fixture(tmp: Path) -> tuple[Path, Path, Path]:
    """96x80: blue background, red hexagon figure, one joint near center."""
    still = tmp / "still.png"
    image = Image.new("RGB", (96, 80), (0, 0, 200))
    hexagon = [(19, 8), (72, 8), (82, 40), (67, 72), (29, 72), (14, 40)]
    from PIL import ImageDraw

    ImageDraw.Draw(image).polygon(hexagon, fill=(200, 30, 30))
    image.save(still)
    joints = tmp / "joints.json"
    joints.write_text(
        json.dumps({"format": "rp-still-joints@1", "joints": {"neck": [0.5, 0.25]}}),
        encoding="utf-8",
    )
    spec = tmp / "spec.json"
    spec.write_text(
        json.dumps(
            {
                "silhouette": [
                    [
                        [0.2, 0.1],
                        [0.75, 0.1],
                        [0.85, 0.5],
                        [0.7, 0.9],
                        [0.3, 0.9],
                        [0.15, 0.5],
                    ]
                ],
                "parts": [
                    {
                        "name": "lower",
                        "polygon": [
                            [0.1, 0.45],
                            [0.9, 0.45],
                            [0.9, 0.95],
                            [0.1, 0.95],
                        ],
                        "pivot": [0.5, 0.5],
                        "pivot_joint": None,
                    },
                    {
                        "name": "upper",
                        "polygon": [
                            [0.1, 0.05],
                            [0.9, 0.05],
                            [0.9, 0.6],
                            [0.1, 0.6],
                        ],
                        "pivot_joint": "neck",
                    },
                ],
                "uncut": ["fixture note"],
            }
        ),
        encoding="utf-8",
    )
    return still, spec, joints


class SpecTests(unittest.TestCase):
    def test_bad_point_raises(self):
        with tempfile.TemporaryDirectory() as raw:
            bad = Path(raw) / "s.json"
            bad.write_text(
                json.dumps({"silhouette": [[0.1, 0.1], [0.2, 9.9], [0.3, 0.1]], "parts": []}),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                rig_cutout.load_spec(bad)

    def test_short_polygon_raises(self):
        with tempfile.TemporaryDirectory() as raw:
            bad = Path(raw) / "s.json"
            bad.write_text(
                json.dumps(
                    {
                        "silhouette": [[0.1, 0.1], [0.9, 0.1], [0.5, 0.9]],
                        "parts": [{"name": "x", "polygon": [[0.1, 0.1], [0.2, 0.2]]}],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                rig_cutout.load_spec(bad)

    def test_multi_polygon_silhouette_accepted(self):
        with tempfile.TemporaryDirectory() as raw:
            spec = Path(raw) / "s.json"
            spec.write_text(
                json.dumps(
                    {
                        "silhouette": [
                            [[0.1, 0.1], [0.9, 0.1], [0.5, 0.9]],
                            [[0.0, 0.0], [0.05, 0.0], [0.0, 0.05]],
                        ],
                        "parts": [{"name": "a", "polygon": [[0.1, 0.1], [0.9, 0.1], [0.5, 0.9]]}],
                    }
                ),
                encoding="utf-8",
            )
            loaded = rig_cutout.load_spec(spec)
            self.assertEqual(len(loaded["silhouette"]), 2)


class FillTests(unittest.TestCase):
    def test_nearest_fill_covers_interior(self):
        image = Image.new("RGB", (40, 40), (200, 50, 50))
        known = Image.new("L", (40, 40), 0)
        for i in range(40):
            for j in (0, 39):
                known.putpixel((i, j), 255)
                known.putpixel((j, i), 255)
        out = rig_cutout.nearest_fill(image, known, Image.new("L", (40, 40), 255))
        self.assertEqual(out.getpixel((20, 20)), (200, 50, 50))

    def test_sealed_pocket_gets_mean_colour(self):
        image = Image.new("RGB", (30, 30), (10, 200, 10))
        known = Image.new("L", (30, 30), 0)
        from PIL import ImageDraw

        ImageDraw.Draw(known).rectangle((2, 2, 27, 27), outline=255, width=1)
        out, _depth = rig_cutout.continuation_fill(image, known, Image.new("L", (30, 30), 255))
        self.assertEqual(out.getpixel((15, 15)), (10, 200, 10))

    def test_continuation_fill_keeps_known_pixels(self):
        image = Image.new("RGB", (40, 40), (200, 50, 50))
        image.putpixel((0, 20), (1, 2, 3))
        known = Image.new("L", (40, 40), 0)
        for y in range(40):
            known.putpixel((0, y), 255)
        out, _depth = rig_cutout.continuation_fill(image, known, Image.new("L", (40, 40), 255))
        self.assertEqual(out.getpixel((0, 20)), (1, 2, 3))
        for channel, want in zip(out.getpixel((20, 20)), (200, 50, 50), strict=True):
            self.assertLessEqual(abs(channel - want), 20)

    def test_lzf_roundtrip(self):
        pattern = bytes(range(256)) * 8 + bytes([7]) * 500 + bytes(range(64)) * 40
        packed = rig_cutout._lzf_compress(pattern)
        back = self._lzf_decompress(packed)
        self.assertEqual(back, pattern)

    @staticmethod
    def _lzf_decompress(data: bytes) -> bytes:
        out = bytearray()
        i = 0
        while i < len(data):
            ctrl = data[i]
            i += 1
            if ctrl < 32:
                ln = ctrl + 1
                out += data[i : i + ln]
                i += ln
            else:
                ln = ctrl >> 5
                off = (ctrl & 0x1F) << 8
                if ln == 7:
                    ln += data[i]
                    i += 1
                off += data[i]
                i += 1
                ref = len(out) - off - 1
                ln += 2
                for _ in range(ln):
                    out.append(out[ref])
                    ref += 1
        return bytes(out)

    def test_tile_planes_are_bgra_premultiplied(self):
        image = Image.new("RGBA", (64, 64), (200, 100, 50, 255))
        image.putpixel((0, 0), (100, 50, 25, 128))
        planes = rig_cutout._tile_planes(image, 0, 0, (64, 64))
        self.assertEqual(len(planes), 64 * 64 * 4)
        r0 = planes[8192]
        a0 = planes[12288]
        self.assertEqual(a0, 128)
        self.assertEqual(r0, (100 * 128 + 127) // 255)
        self.assertEqual(planes[1], 50)  # opaque neighbour keeps its B
        self.assertEqual(planes[4097], 100)

    def test_encode_layer_file_framing(self):
        image = Image.new("RGBA", (128, 64), (0, 0, 0, 0))
        body = rig_cutout._encode_layer_file(image, (128, 64))
        head = body.partition(b"\n0,0,LZF,")[0]
        self.assertIn(b"DATA 2", head)  # tile count, not format version
        self.assertIn(b"64,0,LZF,", body)  # pixel offsets, not tile indices
        self.assertIn(b"0,0,LZF,", body)


class CutPartsTests(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still, spec, joints = _fixture(tmp)
            out_dir = tmp / "rig"
            result = rig_cutout.cut_parts(still, spec, out_dir, joints)
            self.assertEqual([p["name"] for p in result["parts"]], ["lower", "upper"])
            self.assertEqual(result["mean_abs"], 0.0)
            self.assertEqual(result["max_abs"], 0)

            manifest = json.loads((out_dir / "parts.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["format"], "rp-rig-parts@1")
            self.assertEqual(manifest["painter_order"], ["lower", "upper"])
            self.assertIn("fixture note", manifest["uncut"])
            self.assertEqual(manifest["source"], "../still.png")
            self.assertEqual(manifest["source_sha256"], rig_cutout._sha256(still))
            rest_diff = manifest["rest_diff"]
            self.assertEqual(rest_diff["mean_abs"], 0.0)
            self.assertEqual(rest_diff["max_abs"], 0)
            self.assertEqual(rest_diff["threshold"], 1.5)
            self.assertEqual(rest_diff["png"], "rest_diff.png")
            lower, upper = manifest["parts"]
            self.assertEqual(lower["pivot"], [48, 40])
            self.assertEqual(upper["pivot"], [48, 20])  # neck joint * 96x80
            self.assertEqual(upper["pivot_joint"], "neck")
            self.assertGreater(lower["hidden_px"], 0)
            self.assertEqual(upper["hidden_px"], 0)  # topmost everywhere inside
            self.assertGreater(lower["hidden_depth_px"], 0)

            # the hidden strip of the lower part (covered by the upper part)
            # is painted as a red continuation, not left transparent and not
            # smeared from the blue background
            lower_img = Image.open(out_dir / "parts" / "lower.png").convert("RGBA")
            box = lower["bbox"]
            probe = lower_img.getpixel((48 - box[0], 44 - box[1]))
            assert isinstance(probe, tuple)
            self.assertEqual(probe[3], 255)
            for channel, want in zip(probe[:3], (200, 30, 30), strict=True):
                self.assertLessEqual(abs(channel - want), 12)

            # the upper part is clipped to the figure: its rectangle corners
            # outside the hexagon are transparent, the figure opaque
            upper_img = Image.open(out_dir / "parts" / "upper.png").convert("RGBA")
            ubox = upper["bbox"]
            corner = upper_img.getpixel((0, 0))
            center = upper_img.getpixel((48 - ubox[0], 20 - ubox[1]))
            assert isinstance(corner, tuple) and isinstance(center, tuple)
            self.assertEqual(corner[3], 0)
            self.assertEqual(center[3], 255)

            # background plate: lock pixels outside, opaque everywhere; the
            # figure interior is an inpainted background continuation so
            # motion holes never read as flat base
            plate = Image.open(out_dir / "background_plate.png").convert("RGBA")
            outside = plate.getpixel((0, 0))
            inside = plate.getpixel((48, 40))
            assert isinstance(outside, tuple) and isinstance(inside, tuple)
            self.assertEqual(outside[:3], (0, 0, 200))
            self.assertEqual(outside[3], 255)
            self.assertEqual(inside[3], 255)
            for channel, want in zip(inside[:3], (0, 0, 200), strict=True):
                self.assertLessEqual(abs(channel - want), 20)

            # rest composite + amplified diff + contact sheet written
            self.assertTrue((out_dir / "rest_composite.png").is_file())
            self.assertTrue((out_dir / "rest_diff.png").is_file())
            self.assertTrue((out_dir / "contact_sheet.png").is_file())
            self.assertTrue((out_dir / "figure_mask.png").is_file())

            # kra: mimetype first and stored, one visible + one hidden layer
            # per part plus the plate
            with zipfile.ZipFile(result["kra"]) as zf:
                infos = zf.infolist()
                self.assertEqual(infos[0].filename, "mimetype")
                self.assertEqual(infos[0].compress_type, zipfile.ZIP_STORED)
                maindoc = zf.read("maindoc.xml").decode("utf-8")
                self.assertEqual(maindoc.count('nodetype="paintlayer"'), 5)
                self.assertIn('name="lower visible"', maindoc)
                self.assertIn('name="lower hidden"', maindoc)
                self.assertIn('name="upper visible"', maindoc)
                layer_file = zf.read("rig/layers/l000")
                self.assertTrue(layer_file.startswith(b"VERSION 2\nTILEWIDTH 64"))
                self.assertIn(b"DATA 4\n", layer_file[:64])  # 2x2 tiles for 96x80

    def test_uncovered_silhouette_raises_and_writes_gap_map(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still, spec, joints = _fixture(tmp)
            data = json.loads(spec.read_text(encoding="utf-8"))
            data["parts"][1]["polygon"] = [  # shrink "upper" off the hexagon top
                [0.1, 0.2],
                [0.3, 0.2],
                [0.3, 0.6],
                [0.1, 0.6],
            ]
            spec.write_text(json.dumps(data), encoding="utf-8")
            out_dir = tmp / "rig"
            with self.assertRaises(ValueError):
                rig_cutout.cut_parts(still, spec, out_dir, joints)
            self.assertTrue((out_dir / "gap_map.png").is_file())


class CliTests(unittest.TestCase):
    def test_missing_still_is_exit_2(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            _still, spec, _joints = _fixture(tmp)
            code = rig_cutout.main(
                [str(tmp / "none.png"), "--spec", str(spec), "--out-dir", str(tmp / "o")]
            )
        self.assertEqual(code, 2)

    def test_missing_spec_is_exit_2(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still, _spec, _joints = _fixture(tmp)
            code = rig_cutout.main(
                [str(still), "--spec", str(tmp / "none.json"), "--out-dir", str(tmp / "o")]
            )
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
