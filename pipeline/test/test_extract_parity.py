"""WP-A extractor parity: still/thumb, export job (progress, cancel, cuts,
speed, colors, audio, fit), interval+smart chain, Vertical on Native/Player,
t_ms naming, fit modes."""

from __future__ import annotations

import json
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from pipeline.src.extract import desk, export, still
from pipeline.src.extract import job as desk_job
from pipeline.src.extract.image_ops import png_dimensions

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg not on PATH"
)


def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def _dims(p: str | Path) -> tuple[int, int]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height", "-of", "csv=p=0", str(p)],
        capture_output=True, text=True, check=True).stdout.strip().split(",")
    return int(out[0]), int(out[1])


def _streams(p: str | Path, kind: str) -> str:
    return subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", kind, "-show_entries", "stream=codec_type",
         "-of", "csv=p=0", str(p)], capture_output=True, text=True, check=True).stdout.strip()


def _duration(p: str | Path) -> float:
    return float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
        capture_output=True, text=True, check=True).stdout.strip())


@pytest.fixture()
def clip(tmp_path: Path) -> Path:
    """4 s, 160x90 landscape, 10 fps, with a 440 Hz audio track; scene change at 2 s."""
    p = tmp_path / "clip.mp4"
    _ff("-f", "lavfi", "-i", "color=c=red:s=160x90:r=10:d=2",
        "-f", "lavfi", "-i", "color=c=blue:s=160x90:r=10:d=2",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
        "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "2:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(p))
    return p


# --- still / thumb ----------------------------------------------------------


def test_still_writes_jpeg_at_width(clip: Path, tmp_path: Path) -> None:
    res = still.still_frame(clip, 1000, tmp_path / "s" / "a.jpg", width=80)
    assert (res["width"], res["height"]) == (80, 44) or res["width"] == 80
    assert Path(res["path"]).read_bytes()[:2] == b"\xff\xd8"
    assert res["clamped"] is False


def test_still_never_upscales_and_clamps_past_end(clip: Path, tmp_path: Path) -> None:
    res = still.still_frame(clip, 999_999, tmp_path / "b.jpg", width=640)
    assert res["width"] == 160 and res["clamped"] is True


def test_still_fast_flag_and_cli(clip: Path, tmp_path: Path) -> None:
    out = tmp_path / "c.jpg"
    r = subprocess.run(
        [sys.executable, "-m", "pipeline.src.extract", "still", str(clip), "--t-ms", "500",
         "--out", str(out), "--width", "64", "--fast"],
        capture_output=True, text=True, check=True)
    assert json.loads(r.stdout)["width"] == 64 and out.is_file()


def test_still_rejects_forbidden_out(clip: Path) -> None:
    with pytest.raises(desk.DeskExtractError):
        still.still_frame(clip, 0, Path.home() / "Downloads" / "Data" / "x" / "a.jpg")


def test_thumb_resizes_png_and_gif(clip: Path, tmp_path: Path) -> None:
    snap = desk.snapshot_frame(clip, 500, tmp_path / "snap")
    res = still.thumb_image(snap["output_path"], tmp_path / "t.jpg", width=40)
    assert res["width"] == 40 and res["height"] > 0
    gif = desk.export_range(clip, 0, 1000, "gif", fps=5, out_dir=tmp_path / "g")
    res2 = still.thumb_image(gif["output_path"], tmp_path / "t2.jpg", width=3000)
    assert res2["width"] == 160  # no upscale


# --- export job -------------------------------------------------------------


def test_export_job_progress_and_result(clip: Path, tmp_path: Path) -> None:
    events: list[tuple[float, str]] = []
    res = desk_job.run(
        {"action": "export", "source": str(clip), "start_ms": 0, "end_ms": 3000, "format": "mp4",
         "fps": 10, "out_dir": str(tmp_path / "o")},
        lambda p, s: events.append((p, s)),
    )
    assert res["ok"] and Path(res["output_path"]).is_file()
    assert res["size_bytes"] > 0 and (res["width"], res["height"]) == (160, 90)
    assert res["warning"] is None
    ps = [p for p, _ in events]
    assert ps == sorted(ps) and ps[-1] == 1.0 and len(ps) >= 2
    assert not list((tmp_path / "o").glob("*.part.*"))
    assert _streams(res["output_path"], "a") == ""  # muted by default


def test_export_audio_flag_mp4_only(clip: Path, tmp_path: Path) -> None:
    res = export.run_export({"source": str(clip), "start_ms": 0, "end_ms": 2000, "format": "mp4",
                             "audio": True, "out_dir": str(tmp_path / "o")})
    assert _streams(res["output_path"], "a") == "audio" and res["muted"] is False
    g = export.run_export({"source": str(clip), "start_ms": 0, "end_ms": 1000, "format": "gif",
                           "audio": True, "out_dir": str(tmp_path / "o2")})
    assert g["muted"] is True


def test_export_speed_and_clamps(clip: Path, tmp_path: Path) -> None:
    res = export.run_export({"source": str(clip), "start_ms": 0, "end_ms": 4000, "format": "mp4",
                             "speed": 2, "fps": 999, "audio": True, "out_dir": str(tmp_path / "o")})
    assert _duration(res["output_path"]) == pytest.approx(2.0, abs=0.35)
    assert res["fps"] == 60 and "fps clamped" in res["warning"]
    slow = export.run_export({"source": str(clip), "start_ms": 0, "end_ms": 1000, "format": "mp4",
                              "speed": 0.01, "out_dir": str(tmp_path / "o3")})
    assert slow["speed"] == 0.25 and _duration(slow["output_path"]) == pytest.approx(4.0, abs=0.5)


def test_export_cuts_keep_the_rest(clip: Path, tmp_path: Path) -> None:
    # Cut out 1000..3000 of 0..4000: keeps 0..1 s and 3..4 s = 2 s.
    res = export.run_export({"source": str(clip), "start_ms": 0, "end_ms": 4000, "format": "mp4",
                             "cuts_ms": [[1000, 2000], [1500, 3000]], "audio": True,
                             "out_dir": str(tmp_path / "o")})
    assert _duration(res["output_path"]) == pytest.approx(2.0, abs=0.35)
    assert res["kept_ms"] == 2000
    assert "_cuts" in Path(res["output_path"]).name
    with pytest.raises(desk.DeskExtractError):
        export.run_export({"source": str(clip), "start_ms": 0, "end_ms": 1000, "format": "mp4",
                           "cuts_ms": [[0, 5000]], "out_dir": str(tmp_path / "o2")})


def test_keep_regions_math() -> None:
    assert export.keep_regions(None, 1000, 3000) == [(0.0, 2.0)]
    assert export.keep_regions([[1500, 2000]], 1000, 3000) == [(0.0, 0.5), (1.0, 2.0)]


def test_gif_colors_changes_size(clip: Path, tmp_path: Path) -> None:
    a = export.run_export({"source": str(clip), "start_ms": 0, "end_ms": 2000, "format": "gif",
                           "colors": 2, "out_dir": str(tmp_path / "a")})
    b = export.run_export({"source": str(clip), "start_ms": 0, "end_ms": 2000, "format": "gif",
                           "colors": 999, "out_dir": str(tmp_path / "b")})
    assert a["colors"] == 2 and b["colors"] == 256
    assert not list((tmp_path / "a").glob("*.palette.png"))


def test_export_cancel_removes_partial(tmp_path: Path) -> None:
    """A long-ish encode cancelled via the event leaves no .part/.palette file."""
    src = tmp_path / "long.mp4"
    _ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=40", "-c:v", "libx264", "-preset", "ultrafast",
        "-pix_fmt", "yuv420p", str(src))
    ev = threading.Event()
    out = tmp_path / "o"
    errs: list[BaseException] = []

    def work() -> None:
        try:
            export.run_export(
                {"source": str(src), "start_ms": 0, "end_ms": 40000, "format": "mp4",
                 "size": "1080p", "out_dir": str(out), "_cancel_event": ev},
                lambda p, s: ev.set() if p > 0.03 else None,
                install_signal_handlers=False,
            )
        except BaseException as e:  # noqa: BLE001
            errs.append(e)

    t = threading.Thread(target=work)
    t.start()
    t.join(60)
    assert not t.is_alive()
    assert errs and type(errs[0]).__name__ == "_Cancelled"
    assert not list(out.glob("*")) or not any(
        n.name.endswith((".mp4", ".png")) for n in out.iterdir())


def test_export_sigterm_cli_cancels_cleanly(tmp_path: Path) -> None:
    src = tmp_path / "long.mp4"
    _ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=60", "-c:v", "libx264", "-preset", "ultrafast",
        "-pix_fmt", "yuv420p", str(src))
    out = tmp_path / "o"
    proc = subprocess.Popen(
        [sys.executable, "-m", "pipeline.src.extract", "export", str(src), "--start-ms", "0",
         "--end-ms", "60000", "--format", "mp4", "--size", "4k", "--out", str(out), "--progress"],
        stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    deadline = time.time() + 30
    while time.time() < deadline and not (out.is_dir() and list(out.glob("*.part.mp4"))):
        time.sleep(0.1)
    assert list(out.glob("*.part.mp4")), "export never started"
    proc.send_signal(signal.SIGTERM)
    proc.wait(timeout=20)
    assert proc.returncode == 130
    assert not list(out.glob("*"))


# --- fit / vertical ---------------------------------------------------------


@pytest.mark.parametrize("fit", ["pad", "stretch", "crop"])
def test_vertical_native_is_portrait_box_for_every_fit(clip: Path, tmp_path: Path, fit: str) -> None:
    snap = desk.snapshot_frame(clip, 500, tmp_path / fit, vertical=True, fit=fit)
    assert (snap["width"], snap["height"]) == (90, 160)
    d = png_dimensions(Path(snap["output_path"]).read_bytes())
    assert d is not None and (d[0], d[1]) == (90, 160)
    pl = desk.snapshot_frame(clip, 500, tmp_path / (fit + "p"), size="player", vertical=True, fit=fit)
    assert (pl["width"], pl["height"]) == (90, 160)


def test_pad_letterboxes_and_stretch_fills(clip: Path, tmp_path: Path) -> None:
    pad = desk.snapshot_frame(clip, 500, tmp_path / "p", vertical=True, fit="pad")
    stretch = desk.snapshot_frame(clip, 500, tmp_path / "s", vertical=True, fit="stretch")

    def px(path: str, y: int) -> tuple[int, int, int]:
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", path, "-vf", f"crop=1:1:45:{y}", "-f", "rawvideo",
             "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        return raw[0], raw[1], raw[2]

    assert max(px(pad["output_path"], 2)) < 30       # black bar at the top
    assert px(stretch["output_path"], 2)[0] > 150     # red picture reaches the top


def test_export_vertical_and_fit_and_gif_cap(clip: Path, tmp_path: Path) -> None:
    mp4 = export.run_export({"source": str(clip), "start_ms": 0, "end_ms": 1000, "format": "mp4",
                             "vertical": True, "fit": "crop", "out_dir": str(tmp_path / "a")})
    assert (mp4["width"], mp4["height"]) == (90, 160) and mp4["fit"] == "crop"
    with pytest.raises(desk.DeskExtractError):
        export.run_export({"source": str(clip), "start_ms": 0, "end_ms": 1000, "format": "mp4",
                           "fit": "zoom", "out_dir": str(tmp_path / "b")})


def test_gif_vertical_native_caps_width(tmp_path: Path) -> None:
    src = tmp_path / "hd.mp4"
    _ff("-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=10:d=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src))
    res = export.run_export({"source": str(src), "start_ms": 0, "end_ms": 800, "format": "gif",
                             "vertical": True, "fps": 5, "out_dir": str(tmp_path / "o")})
    assert res["width"] == 720 and res["height"] == 1280


# --- extraction: interval + smart, naming, fit -------------------------------


def test_interval_and_scene_chain(clip: Path, tmp_path: Path) -> None:
    only_int = desk.extract_frames_smart(clip, tmp_path / "i", mode="interval", interval=2)
    both = desk.extract_frames_smart(clip, tmp_path / "b", mode="interval", interval=2,
                                     smart="scene", scene_threshold=0.4)
    assert both["mode_used"] == "interval+scene"
    assert only_int["mode_used"] == "interval" and only_int["total_frames"] == 20
    # frame 0 never scores as a scene change; only the red->blue cut at 2.0 s survives
    assert both["total_frames"] == 1
    assert both["frames"][0]["t_ms"] == pytest.approx(2000, abs=100)


def test_interval_applies_before_mpdecimate(clip: Path, tmp_path: Path) -> None:
    res = desk.extract_frames_smart(clip, tmp_path / "m", mode="mpdecimate", interval=3)
    assert res["mode_used"].startswith("interval+mpdecimate") or res["mode_used"].startswith("interval+")
    assert res["total_frames"] <= 14  # at most ceil(40 / 3) frames reach mpdecimate


def test_plain_modes_keep_old_mode_used(clip: Path, tmp_path: Path) -> None:
    assert desk.extract_frames_smart(clip, tmp_path / "a", mode="scene", scene_threshold=0.4)["mode_used"] == "scene"


def test_naming_t_ms(clip: Path, tmp_path: Path) -> None:
    res = desk.extract_frames_smart(clip, tmp_path / "n", mode="interval", interval=10, naming="t_ms",
                                    vertical=True, fit="stretch")
    names = [Path(f["path"]).name for f in res["frames"]]
    assert names[0] == "clip_0ms.png" and "clip_1000ms.png" in names
    assert all(Path(f["path"]).is_file() for f in res["frames"])
    assert not list((tmp_path / "n" / "frames").glob("frame_*.png"))
    d = png_dimensions(Path(res["frames"][0]["path"]).read_bytes())
    assert d is not None and (d[0], d[1]) == (90, 160)
    rows = [json.loads(line) for line in (tmp_path / "n" / "frames.jsonl").read_text().splitlines()]
    assert rows[0]["blob_path"].endswith("clip_0ms.png") and rows[0]["fit"] == "stretch"
    with pytest.raises(desk.DeskExtractError):
        desk.extract_frames_smart(clip, tmp_path / "x", mode="interval", naming="uuid")


def test_job_run_passes_new_options(clip: Path, tmp_path: Path) -> None:
    res = desk_job.run({"source": str(clip), "out_dir": str(tmp_path / "j"), "mode": "interval",
                        "interval": 10, "smart": "mpdecimate", "naming": "t_ms", "fit": "crop",
                        "vertical": True, "catalog": False})
    assert res["mode_used"].startswith("interval+mpdecimate")
    assert Path(res["frames"][0]["path"]).name.endswith("ms.png")
    with pytest.raises(desk_job.ExtractJobError):
        desk_job.run({"source": str(clip), "mode": "interval", "fit": "zoom", "catalog": False})
