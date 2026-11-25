"""ogv_encode.py: the pinned ffmpeg mp4-to-ogv step (T90).

GPU-free; ffmpeg tests skip without it.
"""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.videos import ogv_encode  # noqa: E402

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


class OgvEncodeTests(unittest.TestCase):
    def test_argv_is_the_pinned_command(self) -> None:
        argv = ogv_encode.ogv_argv(Path("in.mp4"), Path("out.ogv"))
        self.assertEqual(argv[0], "ffmpeg")
        self.assertEqual(argv[argv.index("-c:v") + 1], "libtheora")
        self.assertEqual(argv[argv.index("-q:v") + 1], "8")
        self.assertIn("-an", argv)
        self.assertEqual(argv[-1], "out.ogv")
        self.assertEqual(ogv_encode.DEFAULT_QUALITY, 8)

    def test_quality_override(self) -> None:
        argv = ogv_encode.ogv_argv(Path("a.mp4"), Path("b.ogv"), quality=5)
        self.assertEqual(argv[argv.index("-q:v") + 1], "5")

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg/ffprobe not installed")
    def test_convert_and_probe_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            mp4 = tmp_path / "in.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc=duration=1:size=160x120:rate=8",
                    "-pix_fmt",
                    "yuv420p",
                    str(mp4),
                ],
                check=True,
            )
            ogv = tmp_path / "out.ogv"
            argv = ogv_encode.convert_mp4_to_ogv(mp4, ogv)
            self.assertTrue(ogv.is_file())
            self.assertIn("libtheora", argv)
            probe = ogv_encode.probe_video(ogv)
            self.assertEqual((probe.width, probe.height), (160, 120))
            self.assertEqual(probe.frames, 8)
            self.assertAlmostEqual(probe.fps, 8.0)

    def test_last_frames_blend_into_frame_zero(self) -> None:
        colours = ((10, 0, 0), (20, 0, 0), (30, 0, 0), (40, 0, 0), (50, 0, 0))
        frames = [Image.new("RGB", (4, 4), colour) for colour in colours]
        out = ogv_encode.crossfade_frames(frames, 2)
        self.assertEqual(len(out), 5)
        self.assertEqual(out[0].getpixel((0, 0)), (10, 0, 0))
        self.assertEqual(out[2].getpixel((0, 0)), (30, 0, 0))
        self.assertEqual(out[3].getpixel((0, 0)), (25, 0, 0))
        self.assertEqual(out[4].getpixel((0, 0)), (10, 0, 0))
        self.assertEqual(frames[4].getpixel((0, 0)), (50, 0, 0))
        with self.assertRaises(ValueError):
            ogv_encode.crossfade_frames(frames, 5)

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg/ffprobe not installed")
    def test_crossfade_mp4_keeps_the_frame_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            mp4 = tmp_path / "in.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc=duration=1:size=64x64:rate=8",
                    "-pix_fmt",
                    "yuv420p",
                    str(mp4),
                ],
                check=True,
            )
            ogv_encode.crossfade_mp4(mp4, 2)
            probe = ogv_encode.probe_video(mp4)
            self.assertEqual(probe.frames, 8)

    def test_denoise_argv_keeps_theora_and_names_the_filter(self) -> None:
        self.assertIsNone(ogv_encode.resolve_post("off"))
        self.assertEqual(ogv_encode.resolve_post("denoise"), "hqdn3d")
        argv = ogv_encode.post_argv(Path("in.mp4"), Path("out.post.ogv"), "hqdn3d")
        self.assertIn("hqdn3d=4:3:6:4.5", argv)
        self.assertIn("libtheora", argv)
        self.assertEqual(ogv_encode.post_ogv_path(Path("take.ogv")).name, "take.post.ogv")
        nlmeans = ogv_encode.post_argv(Path("in.mp4"), Path("out.post.ogv"), "nlmeans")
        self.assertTrue(any(item.startswith("nlmeans=") for item in nlmeans))

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg/ffprobe not installed")
    def test_post_writes_a_second_ogv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            mp4 = tmp_path / "in.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc=duration=0.5:size=64x64:rate=8",
                    "-pix_fmt",
                    "yuv420p",
                    str(mp4),
                ],
                check=True,
            )
            raw = tmp_path / "take.ogv"
            ogv_encode.convert_mp4_to_ogv(mp4, raw)
            post = ogv_encode.post_ogv_path(raw)
            ogv_encode.convert_post(mp4, post, "hqdn3d")
            self.assertTrue(raw.is_file())
            self.assertTrue(post.is_file())
            self.assertNotEqual(raw.read_bytes(), post.read_bytes())


if __name__ == "__main__":
    unittest.main()
