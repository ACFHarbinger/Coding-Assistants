"""Regressions found by running the desk extractor on real 1080p episodes."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from pipeline.src.extract import desk
from pipeline.src.extract import job as desk_job
from pipeline.src.extract.image_ops import decode_png_analysis
from pipeline.test.test_extract_desk import _solid_frame, _write_raw_video


@pytest.fixture()
def long_video(tmp_path: Path) -> Path:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe not on PATH")
    # 48 frames at 24 fps (2 s): colour changes every 12 frames.
    colours = [(200, 40, 40), (40, 200, 40), (40, 40, 200), (200, 200, 40)]
    frames = [_solid_frame(96, 64, colours[i // 12], i) for i in range(48)]
    path = tmp_path / "long.mp4"
    _write_raw_video(frames, path, fps=24)
    return path


def test_interval_t_ms_are_source_times_not_output_index(long_video: Path, tmp_path: Path) -> None:
    res = desk.extract_frames_smart(long_video, tmp_path / "iv", mode="interval", interval=12)
    # Every 12th frame of a 24 fps clip is 500 ms apart (was 41 ms: setpts index time).
    assert [round(f["t_ms"]) for f in res["frames"]] == [0, 500, 1000, 1500]


def test_range_t_ms_include_range_start(long_video: Path, tmp_path: Path) -> None:
    res = desk.extract_frames_smart(
        long_video, tmp_path / "rg", mode="interval", interval=12,
        range_ms={"start_ms": 1000, "end_ms": 2000},
    )
    times = [round(f["t_ms"]) for f in res["frames"]]
    assert times[0] >= 1000 and times == sorted(times)
    assert times[1] - times[0] == pytest.approx(500, abs=2)


def test_v0_honours_range(long_video: Path, tmp_path: Path) -> None:
    result = desk_job.run(
        {"source": str(long_video), "out_dir": str(tmp_path / "v0"), "catalog": False,
         "range": {"start_ms": 1000, "end_ms": 2000}},
        lambda p, s: None,
    )
    rows = [json.loads(l) for l in (tmp_path / "v0" / "frames.jsonl").read_text().splitlines() if l]
    assert rows and min(r["t_start"] for r in rows) >= 0.99
    assert len(rows) == pytest.approx(24, abs=2)  # 1 s of 24 fps, not all 48 frames
    assert result["ok"] is True


def test_decode_png_analysis_downscales_and_accepts_16bit(long_video: Path, tmp_path: Path) -> None:
    res = desk.extract_frames_smart(
        long_video, tmp_path / "b16", mode="interval", interval=12, bit_depth=16
    )
    data = Path(res["frames"][0]["path"]).read_bytes()
    frame = decode_png_analysis(data, max_width=48)
    assert (frame.width, frame.height) == (48, 32)
    assert len(res["catalog_rows"]) == 4
    assert all(r["dhash"] for r in res["catalog_rows"])
