"""rig_cutout.py: spec validation, masking, fill, LZF, kra framing, end-to-end."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "art"
sys.path.insert(0, str(TOOLS))

import rig_cutout  # noqa: E402
from PIL import Image  # noqa: E402


def _fixture(tmp: Path) -> tuple[Path, Path, Path]:
    """96x80: blue background, red disk (the figure), one joint near center."""
    still = tmp / "still.png"
    image = Image.new("RGB", (96, 80), (0, 0, 200))
    for y in range(80):
        for x in range(96):
            if (x - 48) ** 2 + (y - 40) ** 2 <= 30**2:
                image.putpixel((x, y), (200, 30, 30))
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

            manifest = json.loads((out_dir / "parts.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["format"], "rp-rig-parts@1")
            self.assertEqual(manifest["painter_order"], ["lower", "upper"])
            self.assertEqual(manifest["uncut"], ["fixture note"])
            lower, upper = manifest["parts"]
            self.assertEqual(lower["pivot"], [48, 40])
            self.assertEqual(upper["pivot"], [48, 20])  # neck joint * 96x80
            self.assertEqual(upper["pivot_joint"], "neck")

            # the upper part must not contain transparent holes inside its
            # polygon: hidden fill made the whole domain opaque
            upper_img = Image.open(out_dir / "parts" / "upper.png")
            alpha_hist = upper_img.split()[3].histogram()
            self.assertEqual(alpha_hist[0], 0)  # no transparent pixels inside

            # background plate exists and is fully opaque
            plate = Image.open(out_dir / "background_plate.png")
            plate_hist = plate.split()[3].histogram()
            self.assertEqual(plate_hist[0], 0)
            self.assertGreater(plate_hist[255], 0)

            # contact sheet + figure mask written
            self.assertTrue((out_dir / "contact_sheet.png").is_file())
            self.assertTrue((out_dir / "figure_mask.png").is_file())

            # kra: mimetype first and stored, one layer element per part
            with zipfile.ZipFile(result["kra"]) as zf:
                infos = zf.infolist()
                self.assertEqual(infos[0].filename, "mimetype")
                self.assertEqual(infos[0].compress_type, zipfile.ZIP_STORED)
                maindoc = zf.read("maindoc.xml").decode("utf-8")
                self.assertEqual(maindoc.count('nodetype="paintlayer"'), 3)
                layer_file = zf.read("rig/layers/l000")
                self.assertTrue(layer_file.startswith(b"VERSION 2\nTILEWIDTH 64"))
                self.assertIn(b"DATA 4\n", layer_file[:64])  # 2x2 tiles for 96x80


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
