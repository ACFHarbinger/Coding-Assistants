"""#206 extractor hardening tests: queue, cancel, resume, real episodes, read-only sources.

Stdlib unittest so it joins the ``just pipeline-test`` unittest loop; the
ffmpeg-needing tests skip when ffmpeg/ffprobe are not on PATH.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path


def _write_video(path: Path, frames: int = 12, w: int = 96, h: int = 64, seed: int = 0) -> None:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg, "ffmpeg is required on PATH"
    px = bytearray(w * h * 3)
    for i in range(0, len(px), 3):
        j = (i // 3 + seed) % 7
        px[i] = min(255, 40 + j + seed)
        px[i + 1] = min(255, 90 + j)
        px[i + 2] = min(255, 160 + j + seed)
    subprocess.run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "24",
         "-i", "pipe:0", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", str(path)],
        input=bytes(px) * frames, check=True,
    )


def _needs_ffmpeg(test: unittest.TestCase) -> None:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        test.skipTest("ffmpeg/ffprobe not on PATH")


class ReadOnlySourceTests(unittest.TestCase):
    """No ffmpeg needed: the guards fire before any subprocess."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "episode"
        self.source.mkdir()
        (self.source / "v.mp4").write_bytes(b"x")

    def test_out_dir_inside_source_rejected(self) -> None:
        from pipeline.src.extract import desk

        with self.assertRaises(desk.DeskExtractError):
            desk._check_out_dir(self.source / "out", source=self.source)
        with self.assertRaises(desk.DeskExtractError):
            desk._check_out_dir(self.source, source=self.source)
        # out_dir containing the source is rejected too.
        with self.assertRaises(desk.DeskExtractError):
            desk._check_out_dir(self.root, source=self.source)
        # A sibling out dir is fine.
        self.assertEqual(desk._check_out_dir(self.root / "out", source=self.source),
                         (self.root / "out").resolve())

    def test_job_rejects_out_dir_inside_source(self) -> None:
        from pipeline.src.extract import job as extract_job

        with self.assertRaises(extract_job.ExtractJobError):
            extract_job.run({
                "source": str(self.source),
                "out_dir": str(self.source / "out"),
                "mode": "interval",
                "catalog": False,
            })

    def test_forbidden_roots_still_rejected(self) -> None:
        from pipeline.src.extract import desk

        with self.assertRaises(desk.DeskExtractError):
            desk._check_out_dir(Path.home() / "Downloads/Data/x")
        with self.assertRaises(desk.DeskExtractError):
            desk._check_out_dir(self.root / "Rogue-Play-Datasets/Outfits")


class EpisodeQueueResumeCancelTests(unittest.TestCase):
    def setUp(self) -> None:
        _needs_ffmpeg(self)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "episode"
        self.source.mkdir()
        _write_video(self.source / "ep1.mp4", frames=12, seed=0)
        _write_video(self.source / "ep2.mp4", frames=12, seed=3)
        self.out = self.root / "run"

    def _params(self, **extra) -> dict:
        params = {
            "source": str(self.source),
            "out_dir": str(self.out),
            "mode": "interval",
            "interval": 2,
            "content_tier": "T0",
            "catalog": False,
        }
        params.update(extra)
        return params

    def test_probe_folder_lists_episode_videos(self) -> None:
        from pipeline.src.extract import desk

        info = desk.probe_source(self.source)
        self.assertTrue(info["is_folder"])
        self.assertEqual(info["video_count"], 2)
        self.assertEqual([v["name"] for v in info["videos"]], ["ep1.mp4", "ep2.mp4"])
        self.assertGreater(info["total_duration_ms"], 0)
        for v in info["videos"]:
            self.assertEqual((v["width"], v["height"]), (96, 64))
            self.assertFalse(v["is_folder"])

    def test_episode_run_writes_queue_summary_and_aggregate_frames(self) -> None:
        from pipeline.src.extract import job as extract_job

        result = extract_job.run(self._params())
        self.assertTrue(result["ok"])
        self.assertEqual(result["state"], "ok")
        self.assertEqual([v["state"] for v in result["videos"]], ["done", "done"])
        self.assertEqual(result["frame_count"], 12)  # 6 per video at interval=2
        # Aggregate top-level frames.jsonl carries the episode field.
        agg = [json.loads(l) for l in (self.out / "frames.jsonl").read_text().splitlines() if l.strip()]
        self.assertEqual(len(agg), 12)
        self.assertEqual({r["episode"] for r in agg}, {"ep1", "ep2"})
        # Per-video subdirs keep their own provenance.
        for stem in ("ep1", "ep2"):
            self.assertTrue((self.out / stem / "frames.jsonl").is_file())
            self.assertTrue((self.out / stem / "extractor_report.json").is_file())
        summary = json.loads((self.out / "summary.json").read_text())
        self.assertEqual(summary["state"], "ok")
        # Source folder untouched (read-only sources).
        self.assertEqual(sorted(p.name for p in self.source.iterdir()), ["ep1.mp4", "ep2.mp4"])

    def test_resume_skips_completed_videos(self) -> None:
        from pipeline.src.extract import job as extract_job

        first = extract_job.run(self._params())
        report_mtime = (self.out / "ep1" / "extractor_report.json").stat().st_mtime_ns
        second = extract_job.run(self._params())  # resume defaults to true
        self.assertEqual([v["state"] for v in second["videos"]], ["resumed", "resumed"])
        self.assertEqual(second["frame_count"], first["frame_count"])
        # Nothing was re-extracted.
        self.assertEqual((self.out / "ep1" / "extractor_report.json").stat().st_mtime_ns,
                         report_mtime)
        # resume=false forces re-extraction.
        third = extract_job.run(self._params(resume=False))
        self.assertEqual([v["state"] for v in third["videos"]], ["done", "done"])

    def test_cancel_writes_partial_summary_and_resume_continues(self) -> None:
        from pipeline.src.extract import job as extract_job

        event = threading.Event()

        def emit(progress: float, status: str) -> None:
            if progress >= 0.4:  # after the first of two videos completes (0.475)
                event.set()

        with self.assertRaises(extract_job._Cancelled):
            extract_job.run(self._params(_cancel_event=event), emit)
        summary = json.loads((self.out / "summary.json").read_text())
        self.assertEqual(summary["state"], "cancelled")
        self.assertEqual([v["state"] for v in summary["videos"]], ["done", "cancelled"])
        # The completed video's frames are already in the aggregate.
        agg = [json.loads(l) for l in (self.out / "frames.jsonl").read_text().splitlines() if l.strip()]
        self.assertEqual(len(agg), 6)
        self.assertEqual({r["episode"] for r in agg}, {"ep1"})
        # Resuming finishes only the remaining video.
        result = extract_job.run(self._params())
        self.assertEqual([v["state"] for v in result["videos"]], ["resumed", "done"])
        self.assertEqual(result["frame_count"], 12)
        self.assertEqual(json.loads((self.out / "summary.json").read_text())["state"], "ok")


if __name__ == "__main__":
    unittest.main()
