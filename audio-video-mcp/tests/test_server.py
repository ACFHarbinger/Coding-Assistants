"""Tests for audio-video-mcp (unit + real FFmpeg/FFprobe roundtrip tests)."""

from __future__ import annotations

import shutil
import struct
import subprocess
import wave
import zlib
from pathlib import Path

import pytest
from audio_video_mcp import media, server

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
requires_ffmpeg = pytest.mark.skipif(
    not HAS_FFMPEG, reason="ffmpeg/ffprobe not installed"
)


def _write_solid_png(
    path: Path, width: int, height: int, rgb: tuple[int, int, int]
) -> None:
    """Write a minimal valid RGB PNG file using only stdlib (zlib + struct)."""
    r, g, b = rgb
    row = b"\x00" + bytes([r, g, b]) * width
    raw = row * height

    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _write_padded_wav(
    path: Path, silence_sec: float = 0.25, tone_sec: float = 0.3, sr: int = 44100
) -> None:
    """Write a WAV with leading/trailing silence around a 440 Hz tone."""
    import math

    n_sil = int(silence_sec * sr)
    n_tone = int(tone_sec * sr)
    samples = [0] * n_sil
    for i in range(n_tone):
        samples.append(int(0.5 * 32767 * math.sin(2.0 * math.pi * 440.0 * i / sr)))
    samples.extend([0] * n_sil)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))


class TestHealthAndInfo:
    @requires_ffmpeg
    def test_health_and_media_info_real(self) -> None:
        h = server.health()
        info = server.media_info()
        assert h["ok"] is True
        assert info["ok"] is True
        assert h["server"] == "audio-video-mcp"
        assert h["binary"] is not None
        assert h["version"] is not None
        assert h["ffmpeg"]["path"] is not None
        assert h["ffprobe"]["path"] is not None
        for codec in ("libtheora", "libvorbis", "libopus", "pcm_s16le"):
            assert codec in h["codecs"]
            assert h["codecs"][codec] is True
            assert codec in h["capabilities"]
        assert "convert_to_ogv" in h["tools"]
        assert "process_sfx" in h["tools"]

    def test_health_missing_binary(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(media, "find_binary", lambda env_var, name: None)
        res = server.health()
        assert res["ok"] is False
        assert "error" in res
        assert "ffmpeg" in res["error"]

    def test_presets_data_loaded(self) -> None:
        presets_path = Path(media.__file__).resolve().parent / "data" / "presets.json"
        assert presets_path.is_file()
        assert "libtheora" in media.CHECKED_CODECS
        assert "chime" in media.SFX_PRESETS


class TestProceduralSfx:
    @pytest.mark.parametrize(
        "preset", ["click", "chime", "whoosh", "thud", "laser", "coin", "custom"]
    )
    def test_generate_all_presets_wav(self, tmp_path: Path, preset: str) -> None:
        out = tmp_path / f"{preset}.wav"
        res = server.generate_sfx_tone(
            str(out), preset=preset, sample_rate=22050, channels=1
        )
        assert res["ok"] is True
        assert out.is_file()
        assert res["size_bytes"] > 44
        with wave.open(str(out), "rb") as wf:
            assert wf.getnchannels() == 1
            assert wf.getframerate() == 22050
            assert wf.getnframes() == res["frames"]

    def test_generate_stereo_custom_and_deterministic_seed(
        self, tmp_path: Path
    ) -> None:
        a = tmp_path / "a.wav"
        b = tmp_path / "b.wav"
        res_a = server.generate_sfx_tone(
            str(a),
            preset="whoosh",
            duration_sec=0.2,
            channels=2,
            seed=123,
        )
        res_b = server.generate_sfx_tone(
            str(b),
            preset="whoosh",
            duration_sec=0.2,
            channels=2,
            seed=123,
        )
        assert res_a["ok"] is True and res_b["ok"] is True
        assert a.read_bytes() == b.read_bytes()

    @requires_ffmpeg
    def test_generate_ogg_output(self, tmp_path: Path) -> None:
        out = tmp_path / "ui_chime.ogg"
        res = server.generate_sfx_tone(str(out), preset="chime", duration_sec=0.3)
        assert res["ok"] is True
        assert out.is_file()
        probe = server.probe_media(str(out))
        assert probe["ok"] is True
        assert probe["has_audio"] is True
        assert probe["audio"]["codec_name"] == "vorbis"

    def test_generate_invalid_params(self, tmp_path: Path) -> None:
        assert (
            server.generate_sfx_tone(str(tmp_path / "x.wav"), preset="unknown")["ok"]
            is False
        )
        assert (
            server.generate_sfx_tone(str(tmp_path / "x.wav"), volume=1.5)["ok"] is False
        )
        assert (
            server.generate_sfx_tone(str(tmp_path / "x.wav"), channels=5)["ok"] is False
        )


class TestProbeAndAudioProcessing:
    @requires_ffmpeg
    def test_probe_wav_with_loudness(self, tmp_path: Path) -> None:
        wav = tmp_path / "chime.wav"
        server.generate_sfx_tone(
            str(wav), preset="chime", duration_sec=0.5, sample_rate=44100
        )
        probe = server.probe_media(str(wav), measure_loudness=True)
        assert probe["ok"] is True
        assert probe["has_audio"] is True
        assert probe["has_video"] is False
        assert probe["audio"]["sample_rate"] == 44100
        assert probe["audio"]["channels"] == 1
        assert probe["audio"]["codec_name"] == "pcm_s16le"
        assert probe["duration_sec"] == pytest.approx(0.5, abs=0.05)
        assert probe["loudness"] is not None
        assert probe["loudness"]["integrated_lufs"] is not None

    def test_probe_missing_file(self, tmp_path: Path) -> None:
        res = server.probe_media(str(tmp_path / "does_not_exist.wav"))
        assert res["ok"] is False
        assert "not found" in res["error"].lower()

    @requires_ffmpeg
    def test_process_sfx_dsp_to_ogg(self, tmp_path: Path) -> None:
        src = tmp_path / "padded.wav"
        _write_padded_wav(src, silence_sec=0.25, tone_sec=0.4)
        dst = tmp_path / "processed.ogg"

        res = server.process_sfx(
            str(src),
            str(dst),
            trim_silence=True,
            normalize=True,
            fade_in_sec=0.02,
            fade_out_sec=0.05,
            pitch_semitones=2.0,
            tempo=1.25,
            lowpass_hz=6000.0,
            highpass_hz=80.0,
            sample_rate=44100,
            channels=1,
        )
        assert res["ok"] is True
        assert dst.is_file()
        assert res["codec"] == "libvorbis"
        assert res["probe"] is not None
        assert res["probe"]["audio"]["codec_name"] == "vorbis"
        # Trimmed + sped up should be significantly shorter than original 0.9s
        assert res["probe"]["duration_sec"] < 0.7

    @requires_ffmpeg
    def test_process_sfx_in_place(self, tmp_path: Path) -> None:
        wav = tmp_path / "inplace.wav"
        server.generate_sfx_tone(str(wav), preset="thud", duration_sec=0.25)
        res = server.process_sfx(str(wav), str(wav), gain_db=-3.0, fade_out_sec=0.05)
        assert res["ok"] is True
        assert wav.is_file()

    @requires_ffmpeg
    def test_mix_audio_with_offsets_and_gains(self, tmp_path: Path) -> None:
        t1 = tmp_path / "thud.wav"
        t2 = tmp_path / "chime.wav"
        server.generate_sfx_tone(str(t1), preset="thud", duration_sec=0.3)
        server.generate_sfx_tone(str(t2), preset="chime", duration_sec=0.3)

        mixed_ogg = tmp_path / "mixed.ogg"
        res = server.mix_audio(
            tracks=[
                {"path": str(t1), "gain_db": 0.0, "offset_sec": 0.0},
                {"path": str(t2), "gain_db": -6.0, "offset_sec": 0.4},
            ],
            output_path=str(mixed_ogg),
            duration_mode="longest",
            channels=2,
        )
        assert res["ok"] is True
        assert mixed_ogg.is_file()
        assert res["track_count"] == 2
        assert res["probe"]["audio"]["channels"] == 2
        # Track 2 starts at 0.4s and lasts 0.3s -> ~0.7s total
        assert res["probe"]["duration_sec"] >= 0.65

    def test_mix_audio_validation(self, tmp_path: Path) -> None:
        assert server.mix_audio([], str(tmp_path / "out.wav"))["ok"] is False
        assert (
            server.mix_audio(
                [{"path": str(tmp_path / "missing.wav")}], str(tmp_path / "out.wav")
            )["ok"]
            is False
        )


class TestVideoOgvFramesAndContactSheet:
    @requires_ffmpeg
    def test_png_sequence_to_ogv_extract_and_contact_sheet(
        self, tmp_path: Path
    ) -> None:
        frames_dir = tmp_path / "frames"
        colors = [
            (220, 40, 40),
            (40, 200, 60),
            (40, 80, 220),
            (220, 200, 40),
            (200, 60, 200),
            (40, 200, 200),
        ]
        for idx, rgb in enumerate(colors, start=1):
            _write_solid_png(frames_dir / f"frame_{idx:04d}.png", 160, 120, rgb)

        # 1. Directory mode -> OGV
        ogv_path = tmp_path / "clip.ogv"
        conv = server.convert_to_ogv(
            str(frames_dir), str(ogv_path), quality=8, framerate=12.0
        )
        assert conv["ok"] is True
        assert conv["verified"] is True
        assert conv["stream"]["codec_name"] == "theora"
        assert conv["stream"]["width"] == 160
        assert conv["stream"]["height"] == 120
        assert conv["stream"]["nb_frames"] == 6

        # 2. Printf pattern mode -> OGV with denoise post filter
        ogv_post = tmp_path / "clip_post.ogv"
        conv_post = server.convert_to_ogv(
            str(frames_dir / "frame_%04d.png"),
            str(ogv_post),
            quality=8,
            framerate=12.0,
            post_filter="denoise",
        )
        assert conv_post["ok"] is True
        assert conv_post["verified"] is True
        assert conv_post["stream"]["nb_frames"] == 6

        # 3. Probe OGV
        probe = server.probe_media(str(ogv_path))
        assert probe["ok"] is True
        assert probe["has_video"] is True
        assert probe["has_audio"] is False
        assert probe["video"]["codec_name"] == "theora"
        assert probe["video"]["nb_frames"] == 6

        # 4. Extract frames from OGV
        extracted_dir = tmp_path / "extracted"
        ext = server.extract_frames(str(ogv_path), str(extracted_dir), max_frames=4)
        assert ext["ok"] is True
        assert ext["frame_count"] == 4
        assert len(ext["frames"]) == 4

        # 5. Contact sheet from OGV
        sheet_video = tmp_path / "sheet_video.png"
        cs1 = server.make_contact_sheet(
            str(ogv_path), str(sheet_video), cols=3, rows=2, thumb_width=80, padding=2
        )
        assert cs1["ok"] is True
        assert sheet_video.is_file()
        assert cs1["width"] == 3 * 80 + 2 * 4  # 3 cols + 4 padding/margin gaps
        assert cs1["height"] == 2 * 60 + 2 * 3

        # 6. Contact sheet directly from PNG directory
        sheet_dir = tmp_path / "sheet_dir.png"
        cs2 = server.make_contact_sheet(
            str(frames_dir), str(sheet_dir), cols=3, thumb_width=80, padding=0
        )
        assert cs2["ok"] is True
        assert sheet_dir.is_file()
        assert cs2["rows"] == 2
        assert cs2["width"] == 240
        assert cs2["height"] == 120

    @requires_ffmpeg
    def test_mp4_to_ogv_roundtrip(self, tmp_path: Path) -> None:
        mp4 = tmp_path / "sample.mp4"
        subprocess.run(
            [
                shutil.which("ffmpeg"),
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=s=128x96:d=0.5:r=12",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(mp4),
            ],
            check=True,
        )
        ogv = tmp_path / "sample.ogv"
        res = server.convert_to_ogv(str(mp4), str(ogv), quality=8)
        assert res["ok"] is True
        assert res["verified"] is True
        assert res["stream"]["codec_name"] == "theora"
        assert res["stream"]["width"] == 128
        assert res["stream"]["height"] == 96
        assert res["stream"]["nb_frames"] >= 5

    def test_convert_to_ogv_invalid_inputs(self, tmp_path: Path) -> None:
        assert (
            server.convert_to_ogv(
                str(tmp_path / "missing.mp4"), str(tmp_path / "out.ogv")
            )["ok"]
            is False
        )
        assert (
            server.convert_to_ogv(str(tmp_path), str(tmp_path / "out.ogv"))["ok"]
            is False
        )
        assert (
            server.convert_to_ogv(str(tmp_path), str(tmp_path / "out.ogv"), quality=99)[
                "ok"
            ]
            is False
        )
