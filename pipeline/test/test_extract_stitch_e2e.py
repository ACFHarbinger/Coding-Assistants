"""End-to-end #202 test: one synthetic video -> extract frames -> stitch file + catalog row.

Runs the two Round 10 desk job modules back to back exactly as the worker does
(``pipeline.src.extract.job.run`` then ``pipeline.src.stitch.job.run``) and
checks the catalog rows both runs write. Stdlib unittest so it joins the
``just pipeline-test`` unittest loop; skips without ffmpeg/Pillow.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path


def _write_raw_video(frames: list[tuple[int, int, bytes]], out_path: Path, *, fps: int = 24) -> None:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg, "ffmpeg is required on PATH"
    w, h, _ = frames[0]
    raw = b"".join(rgb for _, _, rgb in frames)
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
        "-i", "pipe:0",
        "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p",
        str(out_path),
    ]
    subprocess.run(cmd, input=raw, check=True)


def _solid(w: int, h: int, rgb: tuple[int, int, int], seed: int = 0) -> tuple[int, int, bytes]:
    px = bytearray(w * h * 3)
    for i in range(0, len(px), 3):
        j = (i // 3 + seed) % 7
        px[i] = min(255, rgb[0] + j)
        px[i + 1] = min(255, rgb[1] + j)
        px[i + 2] = min(255, rgb[2] + j)
    return w, h, bytes(px)


class ExtractStitchE2E(unittest.TestCase):
    def setUp(self) -> None:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("ffmpeg/ffprobe not on PATH")
        try:
            import numpy  # noqa: F401
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("numpy/Pillow not installed (stitch backend deps)")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_video_to_frames_to_stitch_file_and_catalog_rows(self) -> None:
        from pipeline.src.extract import job as extract_job
        from pipeline.src.stitch import job as stitch_job

        # One synthetic video: 12 frames, hard cut in the middle.
        frames = [_solid(96, 64, (200, 40, 40), i) for i in range(6)]
        frames += [_solid(96, 64, (40, 40, 200), i) for i in range(6)]
        video = self.root / "clip.mp4"
        _write_raw_video(frames, video, fps=24)

        catalog_path = self.root / "catalog.sqlite3"
        run_dir = self.root / "run"

        # Step 1: extract job (Frame Interval 2) -> frames + frames.jsonl + report.
        events: list[tuple[float, str]] = []
        extracted = extract_job.run(
            {
                "source": str(video),
                "out_dir": str(run_dir),
                "mode": "interval",
                "interval": 2,
                "content_tier": "T0",
                "catalog": True,
                "catalog_path": str(catalog_path),
                "job_id": "e2e-extract",
            },
            lambda p, s: events.append((p, s)),
        )
        self.assertTrue(extracted["ok"])
        self.assertEqual(extracted["mode_used"], "interval")
        self.assertEqual(extracted["frame_count"], 6)
        self.assertTrue((run_dir / "frames.jsonl").is_file())
        self.assertTrue((run_dir / "extractor_report.json").is_file())
        self.assertTrue(events and events[-1][0] == 1.0)
        frame_paths = [f["path"] for f in extracted["frames"]]
        self.assertTrue(all(Path(p).is_file() for p in frame_paths))

        # Step 2: stitch job over three kept frames -> {stem}_stitch1.png + row.
        stitch_dir = self.root / "stitch"
        stitched = stitch_job.run(
            {
                "inputs": frame_paths[:3],
                "mode": "horizontal",
                "spacing": 2,
                "out_dir": str(stitch_dir),
                "stem": "e2e",
                "content_tier": "T0",
                "catalog": True,
                "catalog_path": str(catalog_path),
            },
            None,
        )
        output = Path(stitched["output_path"])
        self.assertEqual(output.name, "e2e_stitch1.png")
        self.assertTrue(output.is_file())
        self.assertEqual(stitched["mode"], "horizontal")
        self.assertEqual(stitched["input_count"], 3)
        # Second run takes the next free N, never overwrites.
        stitched2 = stitch_job.run(
            {
                "inputs": frame_paths[:2],
                "mode": "vertical",
                "out_dir": str(stitch_dir),
                "stem": "e2e",
                "catalog": False,
            },
            None,
        )
        self.assertEqual(Path(stitched2["output_path"]).name, "e2e_stitch2.png")

        # Both runs landed rows in the shared catalog: 6 frames + 1 stitch.
        with sqlite3.connect(catalog_path) as db:
            rows = db.execute("SELECT media_type, ingested_by_job FROM images").fetchall()
        media_types = sorted(r[0] for r in rows)
        self.assertEqual(media_types, ["frame"] * 6 + ["stitch"])
        self.assertIn(("frame", "e2e-extract"), rows)


if __name__ == "__main__":
    unittest.main()
