"""clip_compare.py: frame picking, metric lines, sheet geometry, CLI."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "art" / "comfyui"
GAME = Path(__file__).resolve().parents[2]
REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(REPO_ROOT))

from PIL import Image  # noqa: E402

import clip_compare  # noqa: E402
import clip_metrics  # noqa: E402


def _solid(path: Path, size: tuple[int, int], value: int) -> Path:
    Image.new("RGB", size, (value, value, value)).save(path)
    return path


class PickRowFramesTests(unittest.TestCase):
    def test_even_spacing_includes_first_and_last(self):
        frames = [Path(f"f{i}") for i in range(10)]
        picked = clip_compare.pick_row_frames(frames, 4)
        self.assertEqual(picked, [frames[0], frames[3], frames[6], frames[9]])

    def test_single_frame_repeats_across_columns(self):
        frames = [Path("only")]
        self.assertEqual(clip_compare.pick_row_frames(frames, 3), [frames[0]] * 3)

    def test_cols_beyond_frames_repeat_evenly(self):
        frames = [Path("a"), Path("b")]
        self.assertEqual(
            clip_compare.pick_row_frames(frames, 4),
            [frames[0], frames[0], frames[1], frames[1]],
        )


class MetricLineTests(unittest.TestCase):
    def _score(self, tmp: Path, value: int, count: int = 4) -> clip_metrics.ClipScore:
        still = _solid(tmp / "still.png", (288, 384), value)
        frames = [_solid(tmp / f"f{i}.png", (288, 384), value) for i in range(count)]
        return clip_metrics.score_sampled(still, frames)

    def test_static_take_is_marked(self):
        with tempfile.TemporaryDirectory() as raw:
            score = self._score(Path(raw), 96)
        line = clip_compare.metric_line("take-a", score)
        self.assertIn("take-a", line)
        self.assertIn("STATIC", line)

    def test_moving_take_is_not_marked(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _solid(tmp / "still.png", (288, 384), 32)
            frames = []
            for i in range(4):
                frame = Image.new("RGB", (288, 384), (32, 32, 32))
                for x in range(20 + i * 40, 60 + i * 40):
                    for y in range(150, 190):
                        frame.putpixel((x, y), (235, 235, 235))
                path = tmp / f"m{i}.png"
                frame.save(path)
                frames.append(path)
            score = clip_metrics.score_sampled(still, frames)
        line = clip_compare.metric_line("take-b", score)
        self.assertNotIn("STATIC", line)
        self.assertIn("motion=", line)

    def test_track_appends_progress_numbers(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _solid(tmp / "still.png", (288, 384), 32)
            frames = []
            for i in range(4):
                frame = Image.new("L", (288, 384), 16)
                for x in range(20 + i * 40, 60 + i * 40):
                    for y in range(150, 190):
                        frame.putpixel((x, y), 235)
                path = tmp / f"p{i}.png"
                frame.save(path)
                frames.append(path)
            track = clip_metrics.track_motion(frames)
            score = clip_metrics.score_sampled(still, frames)
        line = clip_compare.metric_line("take-c", score, track)
        self.assertIn("travel=", line)
        self.assertIn("loop=", line)
        self.assertIn("hold=", line)

    def _textured_score(self, ratio: float) -> clip_metrics.ClipScore:
        return clip_metrics.ClipScore(
            frames=4,
            flicker_median=1.0,
            flicker_p95=2.0,
            flicker_max=2.0,
            smeared=False,
            smear_cells=0,
            drift_median=6.0,
            drift_p95=6.0,
            drift_max=6.0,
            recolour_cells=0.0,
            desat_cells=0.0,
            flicker_series=(1.0, 1.0, 1.0),
            drift_series=(6.0, 6.0, 6.0, 6.0),
            texture_still=0.01,
            texture_ratio_p95=ratio,
            texture_ratio_max=ratio + 0.2,
        )

    def test_texture_ratio_is_listed(self):
        line = clip_compare.metric_line("take-t", self._textured_score(1.2))
        self.assertIn("tex p95=1.20", line)
        self.assertNotIn("POINT-CLOUD", line)

    def test_texture_ratio_over_the_gate_is_flagged(self):
        line = clip_compare.metric_line("take-t", self._textured_score(2.4))
        self.assertIn("tex p95=2.40", line)
        self.assertIn("POINT-CLOUD", line)


class BuildSheetTests(unittest.TestCase):
    def test_geometry_and_output(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            rows = []
            for label, colour in (("one", 200), ("two", 60)):
                frames = [_solid(tmp / f"{label}{i}.png", (240, 160), colour) for i in range(3)]
                rows.append((label, frames, f"{label} metrics"))
            out = tmp / "sheet.png"
            clip_compare.build_sheet(rows, out, thumb_height=80)
            self.assertTrue(out.is_file())
            with Image.open(out) as sheet:
                cell_width = 120  # 240 * 80 / 160
                width = clip_compare.PAD + 3 * (cell_width + clip_compare.PAD)
                header = clip_compare.TEXT_LINE + clip_compare.PAD
                row_height = 80 + 2 * clip_compare.TEXT_LINE + 2 * clip_compare.PAD
                self.assertEqual(sheet.size, (width, header + 2 * row_height + clip_compare.PAD))

    def test_guide_strip_sits_above_the_take(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            frame = _solid(tmp / "frame.png", (40, 80), 40)
            strip = _solid(tmp / "strip_skeleton.png", (80, 10), 220)
            out = tmp / "sheet.png"
            clip_compare.build_sheet(
                [("take", [frame], "metrics")],
                out,
                thumb_height=40,
                strips=[strip],
            )
            with Image.open(out) as sheet:
                bare = tmp / "bare.png"
                clip_compare.build_sheet(
                    [("take", [frame], "metrics")], out.with_name("bare.png"), thumb_height=40
                )
                with Image.open(bare) as plain:
                    extra = clip_compare.STRIP_HEIGHT + clip_compare.PAD
                    self.assertEqual(sheet.size[1], plain.size[1] + extra)
                band_y = clip_compare.TEXT_LINE + clip_compare.PAD + 2
                pixel = sheet.getpixel((clip_compare.PAD + 2, band_y))
            self.assertIsInstance(pixel, tuple)
            assert isinstance(pixel, tuple)
            self.assertGreater(pixel[0], 180)

    def test_detail_crops_stay_full_size(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            frame = Image.new("RGB", (100, 200), (10, 10, 10))
            frame.putpixel((31, 5), (255, 0, 0))
            frame.putpixel((40, 160), (0, 0, 255))
            path = tmp / "frame.png"
            frame.save(path)
            crops = clip_compare.write_detail_crops([path], tmp / "crops", 0)
            self.assertEqual(len(crops), 9)
            face = next(tile for label, tile in crops if label == "f0 face")
            with Image.open(face) as image:
                self.assertEqual(image.size, (40, 52))
                self.assertEqual(image.getpixel((1, 1)), (255, 0, 0))
            out = tmp / "sheet.png"
            clip_compare.build_sheet(
                [("take", [path], "metrics")],
                out,
                thumb_height=40,
                crops=[crops[:3]],
            )
            found = False
            with Image.open(out) as sheet:
                for y in range(sheet.height):
                    for x in range(sheet.width):
                        if sheet.getpixel((x, y)) == (255, 0, 0):
                            found = True
                            break
                    if found:
                        break
            self.assertTrue(found)
            bare = tmp / "bare.png"
            clip_compare.build_sheet([("take", [path], "metrics")], bare, thumb_height=40)
            with Image.open(bare) as plain, Image.open(out) as wide:
                self.assertGreater(wide.size[0], plain.size[0])


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class CompareSmokeTests(unittest.TestCase):
    def test_two_static_takes_end_to_end(self):
        import clip_sheet

        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            still = _solid(tmp / "still.png", (288, 384), 96)
            takes = []
            for name in ("take-a", "take-b"):
                ogv = tmp / f"{name}.ogv"
                encode = shutil.which("ffmpeg")
                assert encode is not None
                proc = subprocess.run(
                    [
                        encode,
                        "-y",
                        "-v",
                        "error",
                        "-loop",
                        "1",
                        "-i",
                        str(still),
                        "-t",
                        "2",
                        "-r",
                        "8",
                        "-c:v",
                        "libtheora",
                        "-q:v",
                        "6",
                        str(ogv),
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                takes.append(ogv)
            out = tmp / "sheet.png"
            lines = clip_compare.compare(takes, still, out, cols=3)
            self.assertEqual(len(lines), 2)
            self.assertIn("take-a", lines[0])
            self.assertIn("take-b", lines[1])
            self.assertTrue(out.is_file())
            self.assertTrue(clip_sheet.SHEETS_DIR.is_dir())  # import sanity


if __name__ == "__main__":
    unittest.main()
