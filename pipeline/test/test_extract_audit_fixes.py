"""Regressions from the real-episode extractor audit (round 2).

Covers: kept-only PNG writes + index/file mapping, max_frames (v0 cap, smart
stride), the unbounded-v0 guard, grain-robust dedup (and that clean rasters are
untouched), numpy vs scalar decision equivalence, probe codec, the game/ guard
and the GIF width cap / size_bytes / warning.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from pipeline.src.extract import dedup, desk, image_ops, quality
from pipeline.src.extract import job as desk_job
from pipeline.src.extract.image_ops import RgbFrame
from pipeline.src.extract.runner import _import_stitch_harness, extract_video
from pipeline.test.test_extract_desk import _solid_frame, _write_raw_video

np = pytest.importorskip("numpy")

needs_ffmpeg = pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg/ffprobe not on PATH"
)


def _two_colour_video(tmp_path: Path, per_colour: int = 12) -> Path:
    frames = [_solid_frame(96, 64, (200, 40, 40), 0) for _ in range(per_colour)]
    frames += [_solid_frame(96, 64, (40, 40, 200), 0) for _ in range(per_colour)]
    path = tmp_path / "two.mp4"
    _write_raw_video(frames, path, fps=24)
    return path


def _long_video(tmp_path: Path, seconds: int = 130) -> Path:
    path = tmp_path / "long130.mp4"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
         f"color=c=gray:s=64x48:r=2:d={seconds}", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path


# --------------------------------------------------------------- v0 write / cap / guard


@needs_ffmpeg
def test_v0_writes_only_kept_frames_named_by_decode_index(tmp_path: Path) -> None:
    video = _two_colour_video(tmp_path)
    res = extract_video(video, tmp_path / "o", prefer_scenedetect=False)
    rows = [json.loads(l) for l in res.frames_jsonl.read_text().splitlines() if l]
    assert len(rows) == res.total_frames == 24
    kept = [r for r in rows if r["keep"]]
    assert 0 < len(kept) < len(rows)
    pngs = sorted((tmp_path / "o" / "frames").glob("*.png"))
    assert len(pngs) == len(kept) == res.kept_frames  # no PNG per decoded frame
    assert not (tmp_path / "o" / "frames" / ".select_tmp").exists()
    for r in rows:
        if r["keep"]:
            assert Path(r["blob_path"]).name == f"frame_{r['index'] + 1:06d}.png"
        else:
            assert r["blob_path"] is None
    assert len(res.catalog_rows) == len(kept)
    # The PNG for the first frame after the cut really is colour B (index mapping).
    cut = next(r for r in kept if r["index"] >= 12)
    rgb = image_ops.decode_png_analysis(Path(cut["blob_path"]).read_bytes())
    assert rgb.pixel_at(10, 10)[2] > 150 and rgb.pixel_at(10, 10)[0] < 90


@needs_ffmpeg
def test_v0_honours_max_frames(tmp_path: Path) -> None:
    video = _two_colour_video(tmp_path)
    res = extract_video(video, tmp_path / "o", max_frames=10, prefer_scenedetect=False)
    assert res.total_frames == 10
    assert len(list((tmp_path / "o" / "frames").glob("*.png"))) == res.kept_frames <= 10


@needs_ffmpeg
def test_unbounded_v0_on_long_source_fails_fast_with_clear_error(tmp_path: Path) -> None:
    video = _long_video(tmp_path)
    with pytest.raises(desk_job.ExtractJobError) as exc:
        desk_job.run({"source": str(video), "out_dir": str(tmp_path / "o"), "catalog": False}, None)
    msg = str(exc.value)
    assert "range" in msg and "max frames" in msg
    assert not (tmp_path / "o").exists()  # failed before touching the output dir
    # The runner itself enforces the same guard for direct callers.
    from pipeline.src.extract.runner import UnboundedExtractError

    with pytest.raises(UnboundedExtractError):
        extract_video(video, tmp_path / "o2", prefer_scenedetect=False)
    # A range or a max_frames cap lifts the guard.
    ok = desk_job.run(
        {"source": str(video), "out_dir": str(tmp_path / "o3"), "catalog": False,
         "range": {"start_ms": 0, "end_ms": 4000}}, None)
    assert ok["ok"] is True
    ok2 = desk_job.run(
        {"source": str(video), "out_dir": str(tmp_path / "o4"), "catalog": False, "max_frames": 6}, None)
    assert ok2["ok"] is True


# --------------------------------------------------------------- smart modes: stride


@needs_ffmpeg
def test_smart_modes_max_frames_samples_whole_range(tmp_path: Path) -> None:
    frames = [_solid_frame(96, 64, (200, 40, 40), i) for i in range(48)]
    video = tmp_path / "s.mp4"
    _write_raw_video(frames, video, fps=24)  # 2 s
    res = desk.extract_frames_smart(video, tmp_path / "iv", mode="interval", interval=1, max_frames=6)
    times = [round(f["t_ms"]) for f in res["frames"]]
    assert len(times) == 6
    assert times[0] < 100 and times[-1] > 1800  # spans the range, not the first 6 frames
    assert times == sorted(times)
    # No cut-off when the cap is not binding.
    full = desk.extract_frames_smart(video, tmp_path / "iv2", mode="interval", interval=12, max_frames=50)
    assert full["total_frames"] == 4


# --------------------------------------------------------------- grain-robust dedup


def _textured(seed: int, w: int, h: int) -> "np.ndarray":
    rng = np.random.default_rng(seed)
    img = np.full((h, w, 3), 120.0)
    for _ in range(40):
        x, y = int(rng.integers(0, w - 24)), int(rng.integers(0, h - 24))
        img[y : y + int(rng.integers(8, 24)), x : x + int(rng.integers(8, 24))] = rng.integers(20, 235, 3)
    return img


def _clip(n: int, *, sigma: float, pan_every: int, pose_at: int | None, seed: int = 3) -> list[RgbFrame]:
    w, h = 192, 108
    plate = _textured(seed, w + 64, h)
    rng = np.random.default_rng(seed + 1)
    out = []
    for i in range(n):
        off = i // pan_every if pan_every else 0
        img = plate[:, off : off + w].copy()
        if pose_at is not None and i >= pose_at:
            img[40:80, 60:100] = (250, 30, 30)
        if sigma:
            img += rng.normal(0.0, sigma, img.shape)
        out.append(RgbFrame(w, h, np.clip(img, 0, 255).astype(np.uint8).tobytes()))
    return out


def test_noise_sigma_zero_on_clean_and_positive_on_grain() -> None:
    assert dedup.estimate_noise_sigma(_clip(8, sigma=0.0, pan_every=0, pose_at=None)) < 0.05
    assert dedup.estimate_noise_sigma(_clip(8, sigma=1.5, pan_every=0, pose_at=None)) > dedup.NOISE_GATE_SIGMA


def test_grain_and_slow_drift_do_not_survive_but_pose_change_does() -> None:
    frames = _clip(60, sigma=1.5, pan_every=4, pose_at=30)  # 0.25 px/frame drift + grain
    dd = dedup.classify_shot_frames(frames, quality.assess_shot_quality(frames))
    kept = [d for d in dd if d.keep]
    assert len(kept) <= 0.3 * len(frames)  # was ~all frames (pan_static) before
    assert any(d.keep and d.label == "pose_change" and 29 <= d.index <= 31 for d in dd)
    # The old behaviour (noise-blind) kept far more.
    blind = dedup.classify_shot_frames(frames, quality.assess_shot_quality(frames), noise_sigma=0.0)
    assert sum(d.keep for d in blind) > len(kept)
    assert sum(1 for d in dd if d.label == "pan_static" and d.keep) >= 2  # >=2-frame pan guard holds


def test_clean_clip_keeps_every_pan_frame() -> None:
    frames = _clip(12, sigma=0.0, pan_every=1, pose_at=None)  # 1 px/frame, noise-free
    dd = dedup.classify_shot_frames(frames, quality.assess_shot_quality(frames))
    assert all(d.keep for d in dd)


def test_numpy_and_scalar_paths_agree_on_benchmark_and_grain(monkeypatch: pytest.MonkeyPatch) -> None:
    cases_mod, _g, gen = _import_stitch_harness()
    clips = {cid: [image_ops.from_stitch_image(f.image) for f in gen.generate(cid, seed=137).frames]
             for cid in gen.CASE_IDS}
    clips["grain"] = _clip(10, sigma=1.5, pan_every=1, pose_at=5)[:10]

    def run() -> dict[str, list[tuple]]:
        out = {}
        for cid, frames in clips.items():
            qa = quality.assess_shot_quality(frames)
            dd = dedup.classify_shot_frames(frames, qa, noise_sigma=0.0)
            out[cid] = [(d.label, d.keep, d.hold_id, round(d.dual_block_max, 3), round(d.camera_tx, 3)) for d in dd]
        return out

    fast = run()
    for mod in (dedup, quality, image_ops):
        monkeypatch.setattr(mod, "_np", None)
    from pipeline.src.extract import sbd

    monkeypatch.setattr(sbd, "_np", None)
    for f in (f for fr in clips.values() for f in fr):
        f._luma = None
    slow = run()
    assert fast == slow


# --------------------------------------------------------------- probe / out_dir / gif


@needs_ffmpeg
def test_probe_reports_codec_and_bit_depth(tmp_path: Path) -> None:
    video = _two_colour_video(tmp_path, 4)
    info = desk.probe_source(video)
    assert info["codec"] == "h264"
    assert info["bit_depth"] == 8
    assert info["pix_fmt"] == "yuv420p"


def test_check_out_dir_blocks_repo_game_tree(tmp_path: Path) -> None:
    for bad in (desk.REPO_GAME_DIR, desk.REPO_GAME_DIR / "assets" / "x", desk.REPO_GAME_DIR.parent / "game"):
        with pytest.raises(desk.DeskExtractError):
            desk._check_out_dir(bad)
    assert desk._check_out_dir(tmp_path / "ok") == (tmp_path / "ok").resolve()
    # A sibling merely sharing the prefix is fine.
    assert desk._check_out_dir(desk.REPO_ROOT / "gamez-not-the-dir")


@needs_ffmpeg
def test_gif_width_capped_and_reports_size_and_warning(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    frames = [_solid_frame(1280, 720, (200, 40, 40), i) for i in range(12)]
    video = tmp_path / "big.mp4"
    _write_raw_video(frames, video, fps=24)

    def width(p: str) -> int:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width",
             "-of", "csv=p=0", p], capture_output=True, text=True, check=True).stdout
        return int(out.strip())

    res = desk.export_range(video, 0, 400, "gif", fps=8, out_dir=tmp_path / "e")
    assert width(res["output_path"]) == 720 and res["width_cap"] == 720
    assert res["size_bytes"] == Path(res["output_path"]).stat().st_size > 0
    assert "warning" not in res
    big = desk.export_range(video, 0, 400, "gif", fps=8, size="1080p", out_dir=tmp_path / "e2")
    assert width(big["output_path"]) == 1920 and big["width_cap"] is None  # explicit size wins
    mp4 = desk.export_range(video, 0, 400, "mp4", fps=8, out_dir=tmp_path / "e3")
    assert mp4["size_bytes"] > 0
    monkeypatch.setattr(desk, "EXPORT_WARN_BYTES", 1)
    warn = desk.export_range(video, 0, 400, "gif", fps=8, out_dir=tmp_path / "e4")
    assert "MB" in warn["warning"] and "range" in warn["warning"]
