"""Tests for the desk extractor backend (Round 10 issue #198).

Covers the contract calls in ``pipeline/src/extract/desk.py`` +
``pipeline/src/extract/job.py``: probe, Frame Interval, Smart Extract
(mpdecimate / scene thresholds), output sizes + Vertical Output, snapshot
naming, muted GIF/MP4 range export, and the ``extract`` job ``run(params,
emit)`` happy path + payload validation. v0 benchmark coverage stays in
test_extract.py (synthetic 6/6).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_SRC = REPO_ROOT / "harness" / "src"
if str(HARNESS_SRC) not in sys.path:
    sys.path.insert(0, str(HARNESS_SRC))

from stitch_harness import cases as harness_cases  # noqa: E402

from pipeline.src.extract import desk  # noqa: E402
from pipeline.src.extract import job as desk_job  # noqa: E402
from pipeline.src.extract.image_ops import RgbFrame, png_dimensions  # noqa: E402


def _write_raw_video(
    frames: list[RgbFrame], out_path: Path, *, fps: int = 24, pix_fmt: str = "yuv420p"
) -> None:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg, "ffmpeg is required on PATH"
    w, h = frames[0].width, frames[0].height
    raw = b"".join(f.rgb for f in frames)
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
        "-i", "pipe:0",
        "-c:v", "libx264", "-crf", "10", "-pix_fmt", pix_fmt,
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        str(out_path),
    ]
    subprocess.run(cmd, input=raw, check=True)


def _solid_frame(w: int, h: int, rgb: tuple[int, int, int], noise_seed: int = 0) -> RgbFrame:
    px = bytearray(w * h * 3)
    for i in range(0, len(px), 3):
        j = (i // 3 + noise_seed) % 7
        px[i] = min(255, rgb[0] + j)
        px[i + 1] = min(255, rgb[1] + j)
        px[i + 2] = min(255, rgb[2] + j)
    return RgbFrame(w, h, bytes(px))


@pytest.fixture()
def video(tmp_path: Path) -> Path:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe not on PATH")
    # 12 frames at 24 fps: 6 of colour A, hard cut, 6 of colour B.
    frames = [_solid_frame(96, 64, (200, 40, 40), i) for i in range(6)]
    frames += [_solid_frame(96, 64, (40, 40, 200), i) for i in range(6)]
    path = tmp_path / "clip.mp4"
    _write_raw_video(frames, path, fps=24)
    return path


@pytest.fixture()
def big_video(tmp_path: Path) -> Path:
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not on PATH")
    frames = [_solid_frame(1280, 720, (200, 40, 40), i) for i in range(4)]
    path = tmp_path / "big.mp4"
    _write_raw_video(frames, path, fps=24)
    return path


# ---------------------------------------------------------------------------
# probe / snapshot / export_range
# ---------------------------------------------------------------------------


def test_probe_source_reports_stream_info(video: Path) -> None:
    info = desk.probe_source(video)
    assert info["available"] is True
    assert info["width"] == 96 and info["height"] == 64
    assert info["fps"] == pytest.approx(24.0)
    assert info["duration_ms"] == pytest.approx(500, abs=60)
    assert info["pix_fmt"] == "yuv420p"
    assert info["is_folder"] is False


def test_snapshot_naming_and_size(video: Path, tmp_path: Path) -> None:
    out = tmp_path / "snaps"
    res = desk.snapshot_frame(video, 100, out, size="native")
    expected = out / "clip_snap_100ms.png"
    assert res["written"] is True
    assert Path(res["output_path"]) == expected
    assert expected.is_file()
    dims = png_dimensions(expected.read_bytes())
    assert dims is not None and (dims[0], dims[1]) == (96, 64)


def test_export_range_mp4_is_muted_and_named(video: Path, tmp_path: Path) -> None:
    out = tmp_path / "exports"
    res = desk.export_range(video, 0, 500, "mp4", fps=12, out_dir=out)
    expected = out / "clip_0ms_500ms.mp4"
    assert Path(res["output_path"]) == expected and expected.is_file()
    assert res["muted"] is True
    ffprobe = shutil.which("ffprobe")
    assert ffprobe
    probe = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type",
         "-of", "csv=p=0", str(expected)],
        capture_output=True, text=True, check=True,
    )
    assert probe.stdout.strip() == ""  # no audio stream: muted


def test_export_range_gif_with_fps(video: Path, tmp_path: Path) -> None:
    out = tmp_path / "exports"
    res = desk.export_range(video, 0, 400, "gif", fps=8, out_dir=out)
    expected = out / "clip_0ms_400ms.gif"
    assert Path(res["output_path"]) == expected and expected.is_file()
    assert expected.stat().st_size > 1000  # a real multi-frame GIF, not a stub
    assert res["fps"] == 8


# ---------------------------------------------------------------------------
# extract modes
# ---------------------------------------------------------------------------


def test_interval_mode_keeps_every_nth_frame(video: Path, tmp_path: Path) -> None:
    out = tmp_path / "iv"
    res = desk.extract_frames_smart(video, out, mode="interval", interval=3)
    assert res["mode_used"] == "interval"
    assert res["kept_frames"] == 4  # 12 frames, every 3rd
    frames_jsonl = Path(res["frames_jsonl"])
    rows = [json.loads(l) for l in frames_jsonl.read_text().splitlines() if l.strip()]
    assert len(rows) == 4
    assert all("t_ms" in r and "blob_path" in r for r in rows)  # provenance
    # rp-extractor-report@1 stays schema-valid through the harness parser.
    report = harness_cases.ExtractorReport.from_dict(
        json.loads(Path(res["report_path"]).read_text())
    )
    assert len(report.frames) == 4
    assert all(f.t_start < f.t_end for f in report.frames)
    assert len(res["catalog_rows"]) == 4


def test_scene_mode_keeps_cut_frames(video: Path, tmp_path: Path) -> None:
    out = tmp_path / "sc"
    # The hard red->blue cut keeps its frame at 0.1 while static holds drop.
    res = desk.extract_frames_smart(video, out, mode="scene", scene_threshold=0.1)
    assert res["mode_used"] == "scene"
    assert 1 <= res["kept_frames"] < 12
    # A threshold above the cut score keeps nothing and raises (empty report
    # would violate rp-extractor-report@1).
    with pytest.raises(desk.DeskExtractError):
        desk.extract_frames_smart(video, tmp_path / "sc2", mode="scene", scene_threshold=0.6)


def test_mpdecimate_mode_reports_mode_used(video: Path, tmp_path: Path) -> None:
    out = tmp_path / "mp"
    res = desk.extract_frames_smart(video, out, mode="mpdecimate")
    # GPL mpdecimate when the local ffmpeg has it, LGPL decimate fallback else.
    assert res["mode_used"] in ("mpdecimate", "mpdecimate:decimate-fallback")
    assert 1 <= res["kept_frames"] < 12


def test_range_limits_extraction(video: Path, tmp_path: Path) -> None:
    out = tmp_path / "rg"
    res = desk.extract_frames_smart(
        video, out, mode="interval", interval=1, range_ms={"start_ms": 0, "end_ms": 250}
    )
    assert res["kept_frames"] == pytest.approx(6, abs=1)  # ~0.25s of 24fps


def test_size_preset_and_vertical(big_video: Path, tmp_path: Path) -> None:
    out = tmp_path / "sz"
    res = desk.extract_frames_smart(big_video, out, mode="interval", interval=2, size="480p")
    png = Path(res["frames"][0]["path"])
    dims = png_dimensions(png.read_bytes())
    assert dims is not None and (dims[0], dims[1]) == (854, 480)

    out_v = tmp_path / "szv"
    res_v = desk.extract_frames_smart(
        big_video, out_v, mode="interval", interval=2, size="480p", vertical=True
    )
    dims_v = png_dimensions(Path(res_v["frames"][0]["path"]).read_bytes())
    assert dims_v is not None and (dims_v[0], dims_v[1]) == (480, 854)  # swapped


# ---------------------------------------------------------------------------
# job.run(params, emit)
# ---------------------------------------------------------------------------


def test_job_run_happy_path_interval(video: Path, tmp_path: Path) -> None:
    events: list[tuple[float, str]] = []
    result = desk_job.run(
        {
            "source": str(video),
            "out_dir": str(tmp_path / "run1"),
            "mode": "interval",
            "interval": 2,
            "size": "native",
            "content_tier": "T0",
            "catalog": True,
            "catalog_path": str(tmp_path / "catalog.sqlite3"),
            "job_id": "job-test-1",
        },
        lambda p, s: events.append((p, s)),
    )
    assert result["ok"] is True
    assert result["mode_used"] == "interval"
    assert result["frame_count"] == 6
    assert result["frames"] and all("path" in f and "t_ms" in f for f in result["frames"])
    assert Path(result["report_path"]).is_file()
    assert len(result["catalog_rows"]) == 6
    assert result["catalog_rows"][0]["content_tier"] == "T0"
    assert result["catalog_rows"][0]["ingested_by_job"] == "job-test-1"
    # frames.jsonl provenance + schema-valid report on disk.
    run_dir = Path(result["out_dir"])
    assert (run_dir / "frames.jsonl").is_file()
    harness_cases.ExtractorReport.from_dict(json.loads(Path(result["report_path"]).read_text()))
    # catalog rows landed in the SQLite catalog.
    with sqlite3.connect(tmp_path / "catalog.sqlite3") as db:
        count = db.execute("SELECT COUNT(*) FROM images").fetchone()[0]
    assert count == 6
    # emit saw progress and finished at 1.0.
    assert events and events[-1][0] == 1.0


def test_job_run_v0_is_default(video: Path, tmp_path: Path) -> None:
    result = desk_job.run(
        {"source": str(video), "out_dir": str(tmp_path / "runv0"), "catalog": False},
        lambda p, s: None,
    )
    assert result["ok"] is True
    assert result["mode_used"] == "v0"
    report = json.loads(Path(result["report_path"]).read_text())
    assert report["method"] == "rp-extract-v0"
    assert report["schema"] == "rp-extractor-report@1"


def test_job_run_folder_source(video: Path, tmp_path: Path) -> None:
    folder = tmp_path / "ep"
    folder.mkdir()
    shutil.copy(video, folder / "ep01.mp4")
    result = desk_job.run(
        {"source": str(folder), "out_dir": str(tmp_path / "runf"), "mode": "interval", "interval": 4,
         "catalog": False},
        None,
    )
    assert result["ok"] is True
    assert result["frame_count"] == 3
    assert Path(result["report_path"]).is_file()  # summary.json


def test_job_run_default_out_dir_under_data_root(
    video: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ROGUE_PLAY_DATA", str(tmp_path / "data"))
    result = desk_job.run({"source": str(video), "mode": "interval", "interval": 6, "catalog": False}, None)
    assert result["out_dir"].startswith(str(tmp_path / "data" / "extract" / "clip"))
    assert Path(result["out_dir"]).is_dir()


@pytest.mark.parametrize(
    "params",
    [
        {"mode": "interval", "interval": 0},
        {"mode": "interval", "interval": 1001},
        {"mode": "scene", "scene_threshold": 0.3},
        {"mode": "wat"},
        {"size": "8k"},
        {"bit_depth": 12},
        {"content_tier": "T9"},
        {"range": {"start_ms": 500, "end_ms": 100}},
        {"source": "/nonexistent/video.mp4"},
    ],
)
def test_job_run_rejects_bad_params(params: dict, tmp_path: Path) -> None:
    payload = {"source": str(tmp_path / "x.mp4"), "out_dir": str(tmp_path / "o"), **params}
    if params.get("source"):
        payload["source"] = params["source"]
    else:
        (tmp_path / "x.mp4").write_bytes(b"not a video")
    with pytest.raises(desk_job.ExtractJobError):
        desk_job.run(payload, None)


def test_job_run_rejects_forbidden_out_dir(video: Path, tmp_path: Path) -> None:
    with pytest.raises(desk_job.ExtractJobError):
        desk_job.run(
            {"source": str(video), "out_dir": str(Path.home() / "Downloads/Data/frames"), "catalog": False},
            None,
        )
    with pytest.raises(desk_job.ExtractJobError):
        desk_job.run(
            {"source": str(video), "out_dir": str(tmp_path / "Rogue-Play-Datasets/Outfits/x"), "catalog": False},
            None,
        )
