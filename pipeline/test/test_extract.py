"""Tests for frame extractor v0 (Issue #142)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS_SRC = REPO_ROOT / "harness" / "src"
if str(HARNESS_SRC) not in sys.path:
    sys.path.insert(0, str(HARNESS_SRC))

from stitch_harness import cases as harness_cases  # noqa: E402
from stitch_harness import gates as harness_gates  # noqa: E402
from stitch_harness import generator as harness_gen  # noqa: E402

from pipeline.src.catalog import db as catalog_db  # noqa: E402
from pipeline.src.datasets import import_folder  # noqa: E402
from pipeline.src.extract import (  # noqa: E402
    RgbFrame,
    VideoProbe,
    assess_shot_quality,
    benchmark_synthetic,
    build_color_filter,
    classify_shot_frames,
    detect_shots,
    extract_folder,
    extract_synthetic_case,
    extract_video,
)
from pipeline.src.extract.cli import main as extract_cli_main  # noqa: E402
from pipeline.src.extract.ffmpeg_decode import decide_cadence_from_signals  # noqa: E402


# ---------------------------------------------------------------------------
# 1. harness/ synthetic benchmark (all 6 cases)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case_id", harness_gen.CASE_IDS)
def test_synthetic_case_passes_stitch_harness_score_extractor(case_id: str) -> None:
    case = harness_gen.generate(case_id, seed=137)
    report = extract_synthetic_case(case)
    # Round-trip through strict rp-extractor-report@1 schema parser.
    parsed = harness_cases.ExtractorReport.from_dict(report.to_dict())
    score = harness_gates.score_extractor(case, parsed)
    failed_gates = [f"{g.name}: {g.detail} (val={g.value})" for g in score.gates if not g.passed]
    assert score.passed, f"{case_id} failed gates: {failed_gates}"

    # Verify zero false-positive quality flags on clean synthetic cases.
    if case_id != "extractor_quality":
        for frame in parsed.frames:
            assert frame.flags == (), f"{case_id} frame {frame.index} unexpected flags {frame.flags}"
    else:
        by_idx = {f.index: f.flags for f in parsed.frames}
        assert by_idx[2] == ("blur",)
        assert by_idx[4] == ("border",)
        assert by_idx[6] == ("subtitle",)
        for clean_idx in (0, 1, 3, 5, 7):
            assert by_idx[clean_idx] == ()


def test_moving_foreground_hold_ids_exact() -> None:
    case = harness_gen.generate("moving_foreground", seed=137)
    report = extract_synthetic_case(case)
    assert [f.hold_id for f in report.frames] == [0, 0, 0, 1, 1, 1, 2, 2]
    assert [f.label for f in report.frames] == [
        "pan_static",
        "pan_static",
        "pan_static",
        "pose_change",
        "pan_static",
        "pan_static",
        "pose_change",
        "pan_static",
    ]


def test_cli_benchmark_passes_all_six_cases(capsys: pytest.CaptureFixture[str]) -> None:
    rc = extract_cli_main(["benchmark", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["passed"] is True
    assert len(payload["cases"]) == len(harness_gen.CASE_IDS)
    assert all(c["passed"] for c in payload["cases"])


# ---------------------------------------------------------------------------
# 2. IVTC 4-signal cadence pre-gate and planar-RGB zscale color filtergraph
# ---------------------------------------------------------------------------


def _fake_probe(**overrides: object) -> VideoProbe:
    base: dict[str, object] = {
        "path": Path("/tmp/fake.mkv"),
        "width": 1920,
        "height": 1080,
        "r_frame_rate": 24000 / 1001,
        "avg_frame_rate": 24000 / 1001,
        "duration": 10.0,
        "pix_fmt": "yuv420p10le",
        "color_space": "bt709",
        "color_range": "tv",
        "field_order": "progressive",
        "repeat_pict_ratio": 0.0,
        "interlaced_frame_ratio": 0.0,
        "tff_ratio": 1.0,
        "nb_frames": 240,
    }
    base.update(overrides)
    return VideoProbe(**base)  # type: ignore[arg-type]


def test_cadence_pregate_bypasses_clean_23976p() -> None:
    dec = decide_cadence_from_signals(
        _fake_probe(), vfr_score=0.0, idet_counts=(0, 0, 100, 5)
    )
    assert dec.mode == "bypass"
    assert dec.filter_chain is None


def test_cadence_pregate_enables_lgpl_ivtc_on_cfr_hard_telecine() -> None:
    probe_tff = _fake_probe(
        r_frame_rate=30000 / 1001,
        avg_frame_rate=30000 / 1001,
        field_order="tt",
        interlaced_frame_ratio=0.40,
    )
    dec = decide_cadence_from_signals(
        probe_tff, vfr_score=0.0, idet_counts=(42, 2, 56, 0)
    )
    assert dec.mode == "ivtc_lgpl"
    assert dec.filter_chain is not None
    assert "fieldmatch=order=tff:combmatch=full" in dec.filter_chain
    assert "bwdif=mode=0:deint=interlaced" in dec.filter_chain
    assert "decimate" in dec.filter_chain
    # Never GPL pullup or yadif.
    assert "pullup" not in dec.filter_chain
    assert "yadif" not in dec.filter_chain

    # BFF dominance switches fieldmatch order to bff.
    dec_bff = decide_cadence_from_signals(
        probe_tff, vfr_score=0.0, idet_counts=(3, 45, 52, 0)
    )
    assert dec_bff.mode == "ivtc_lgpl"
    assert "fieldmatch=order=bff:combmatch=full" in (dec_bff.filter_chain or "")


def test_cadence_pregate_guards_vfr_and_soft_telecine() -> None:
    dec_vfr = decide_cadence_from_signals(
        _fake_probe(r_frame_rate=30000 / 1001, avg_frame_rate=30000 / 1001),
        vfr_score=0.42,
        idet_counts=(40, 0, 60, 0),
    )
    assert dec_vfr.mode == "vfr_passthrough"
    assert dec_vfr.filter_chain is None

    dec_soft = decide_cadence_from_signals(
        _fake_probe(repeat_pict_ratio=0.25),
        vfr_score=0.0,
        idet_counts=(0, 0, 100, 0),
    )
    assert dec_soft.mode == "vfr_passthrough"
    assert dec_soft.filter_chain is None


def test_build_color_filter_planar_rgb_zscale_and_fallback() -> None:
    p10 = _fake_probe(pix_fmt="yuv420p10le", color_space="bt709", color_range="tv")
    f8 = build_color_filter(p10, bit_depth=8, use_zscale=True)
    assert "zscale=matrixin=709:rangein=limited:matrix=gbr:range=full:dither=error_diffusion" in f8
    assert f8.endswith("format=gbrp,format=rgb24")

    f16 = build_color_filter(p10, bit_depth=16, use_zscale=True)
    assert "format=gbrp16le,format=rgb48le" in f16

    fb = build_color_filter(p10, bit_depth=8, use_zscale=False)
    assert fb.startswith("scale=in_color_matrix=bt709")
    assert fb.endswith("format=rgb24")


# ---------------------------------------------------------------------------
# 3. Shot boundary detection (impact-flash bridge + real hard cut)
# ---------------------------------------------------------------------------


def _solid_frame(w: int, h: int, color: tuple[int, int, int], rect: tuple[int, int, int, int, tuple[int, int, int]] | None = None) -> RgbFrame:
    buf = bytearray(bytes(color) * (w * h))
    if rect is not None:
        rx, ry, rw, rh, rc = rect
        for y in range(max(0, ry), min(h, ry + rh)):
            for x in range(max(0, rx), min(w, rx + rw)):
                off = (y * w + x) * 3
                buf[off : off + 3] = bytes(rc)
    return RgbFrame(w, h, bytes(buf))


def test_sbd_bridges_single_white_flash_and_detects_real_cut() -> None:
    scene_a = _solid_frame(64, 48, (40, 80, 150), (10, 10, 20, 24, (220, 190, 150)))
    white_flash = _solid_frame(64, 48, (252, 252, 252))
    scene_b = _solid_frame(64, 48, (180, 70, 50), (34, 16, 22, 20, (30, 40, 55)))
    # 5 frames of A, 1-frame white impact flash, 5 frames of A, then hard cut to 6 frames of B.
    seq = [scene_a] * 5 + [white_flash] + [scene_a] * 5 + [scene_b] * 6
    shots = detect_shots(seq, prefer_scenedetect=False)
    assert len(shots) == 2
    assert shots[0].start_index == 0 and shots[0].end_index == 11
    assert shots[1].start_index == 11 and shots[1].end_index == 17


def test_static_hold_and_pose_change_on_static_camera() -> None:
    bg = _solid_frame(64, 48, (160, 180, 200), (6, 8, 12, 30, (60, 80, 100)))
    pose2 = _solid_frame(64, 48, (160, 180, 200), (6, 8, 12, 30, (60, 80, 100)))
    # Add a contrasting foreground pose change at (32, 16, 12x16).
    buf = bytearray(pose2.rgb)
    for y in range(16, 32):
        for x in range(32, 44):
            off = (y * 64 + x) * 3
            buf[off : off + 3] = bytes((35, 35, 50))
    pose2 = RgbFrame(64, 48, bytes(buf))

    seq = [bg, bg, bg, pose2, pose2]
    qa = assess_shot_quality(seq)
    dd = classify_shot_frames(seq, qa)
    assert [d.label for d in dd] == ["hold", "hold", "hold", "pose_change", "hold"]
    assert [d.hold_id for d in dd] == [0, 0, 0, 1, 1]
    assert dd[0].keep is True
    assert dd[1].keep is False
    assert dd[3].keep is True


# ---------------------------------------------------------------------------
# 4. End-to-end ffmpeg subprocess decode + folder extraction + Catalog DB
# ---------------------------------------------------------------------------


def _write_raw_video(
    frames: list[RgbFrame], out_path: Path, *, fps: int = 24, pix_fmt: str = "yuv420p"
) -> None:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg, "ffmpeg is required on PATH"
    w, h = frames[0].width, frames[0].height
    raw = b"".join(f.rgb for f in frames)
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{w}x{h}",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        "-c:v",
        "libx264",
        "-crf",
        "10",
        "-pix_fmt",
        pix_fmt,
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        str(out_path),
    ]
    subprocess.run(cmd, input=raw, check=True)


def test_end_to_end_ffmpeg_folder_extract_and_catalog_ingest(tmp_path: Path) -> None:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe not on PATH")

    ep_dir = tmp_path / "sample_episode"
    ep_dir.mkdir()

    # Clip 1: 10-bit yuv420p10le MKV with Shot 1 (moving_foreground synthetic frames)
    # + hard cut to Shot 2 (static hold frames).
    mf_case = harness_gen.generate("moving_foreground", seed=137)
    shot1 = [RgbFrame(sf.image.width, sf.image.height, sf.image.rgb) for sf in mf_case.frames]
    static_b = _solid_frame(96, 64, (190, 80, 60), (20, 12, 30, 32, (35, 50, 85)))
    clip1_path = ep_dir / "ep01_10bit.mkv"
    _write_raw_video(shot1 + [static_b] * 6, clip1_path, fps=24, pix_fmt="yuv420p10le")

    # Clip 2: 8-bit MP4 with letterbox border frames.
    eq_case = harness_gen.generate("extractor_quality", seed=137)
    clip2_frames = [RgbFrame(sf.image.width, sf.image.height, sf.image.rgb) for sf in eq_case.frames]
    clip2_path = ep_dir / "ep02_quality.mp4"
    _write_raw_video(clip2_frames, clip2_path, fps=24, pix_fmt="yuv420p")

    out_dir = tmp_path / "extracted"
    cat_path = tmp_path / "catalog.sqlite3"
    with catalog_db.connect(cat_path) as cat:
        folder_res = extract_folder(
            ep_dir,
            out_dir,
            catalog=cat,
            prefer_scenedetect=False,
        )
        assert len(folder_res.videos) == 2
        assert folder_res.summary_json.is_file()
        assert folder_res.catalog_rows_jsonl.is_file()

        res1 = folder_res.videos[0]
        assert res1.probe.pix_fmt == "yuv420p10le"
        assert res1.cadence.mode == "bypass"
        assert len(res1.shots) == 2  # Shot 1 (moving_foreground) + Shot 2 (static_b)
        assert res1.total_frames == 14
        assert res1.kept_frames < res1.total_frames  # static holds deduped
        # Only KEPT frames are written to disk / the catalog (no PNG per decoded frame).
        assert res1.catalog_inserted == res1.kept_frames
        assert len(list((res1.out_dir / 'frames').glob('*.png'))) == res1.kept_frames

        # Validate emitted rp-extractor-report@1 strictly through stitch_harness schema.
        rep1_dict = json.loads(res1.report_json.read_text(encoding="utf-8"))
        rep1 = harness_cases.ExtractorReport.from_dict(rep1_dict)
        assert rep1.parent_video_id == res1.parent_video_id
        assert len(rep1.frames) == 14
        assert all(f.t_start < f.t_end for f in rep1.frames)

        # Verify emitted PNGs are 8-bit RGB compatible with import_folder.probe_image().
        first_png = Path(res1.catalog_rows[0]["blob_path"])
        mime, w, h, dhash = import_folder.probe_image(first_png.read_bytes())
        assert mime == "image/png"
        assert (w, h) == (96, 64)
        assert dhash is not None and len(dhash) == 16

        # Verify SQLite catalog rows carry parent_video_id, t_start, t_end, media_type="frame".
        first_id = res1.catalog_rows[0]["id"]
        stored = cat.get_image(first_id)
        assert stored is not None
        assert stored["media_type"] == "frame"
        assert stored["parent_video_id"] == res1.parent_video_id
        assert stored["t_start"] is not None and stored["t_end"] is not None
        assert float(stored["t_start"]) < float(stored["t_end"])

        # Clip 2: verify quality flags survived H.264 round-trip on frame 4 (border) & 6 (subtitle).
        res2 = folder_res.videos[1]
        rep2 = harness_cases.ExtractorReport.from_dict(
            json.loads(res2.report_json.read_text(encoding="utf-8"))
        )
        by_idx2 = {f.index: f.flags for f in rep2.frames}
        assert "border" in by_idx2[4]
        assert "subtitle" in by_idx2[6]
        assert "blur" in by_idx2[2]
