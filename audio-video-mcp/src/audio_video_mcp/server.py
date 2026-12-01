"""MCP server for game audio, SFX processing, mixing, and Godot OGV video workflows.

Uses system FFmpeg/FFprobe (discovered via env overrides FFMPEG_BIN / FFPROBE_BIN or PATH)
and pure-Python procedural WAV synthesis for rapid game audio prototyping.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_SRC_DIR = Path(__file__).resolve().parents[1]
_COMMON_SRC = _SRC_DIR.parents[1] / "_common" / "src"
for _p in (_SRC_DIR, _COMMON_SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from mcp.server.fastmcp import FastMCP

from audio_video_mcp.audio_ops import mix_audio_impl, process_sfx_impl
from audio_video_mcp.media import (
    SERVER_NAME,
    build_info_payload,
    probe_media_internal,
    resolve_path,
)
from audio_video_mcp.synth import generate_sfx_tone_impl
from audio_video_mcp.video_ops import (
    convert_to_ogv_impl,
    extract_frames_impl,
    make_contact_sheet_impl,
)

mcp = FastMCP(SERVER_NAME)


@mcp.tool()
def health() -> dict[str, Any]:
    """Check server health, FFmpeg/FFprobe availability, versions, and key game codecs."""
    return build_info_payload()


@mcp.tool()
def media_info() -> dict[str, Any]:
    """Inspect FFmpeg/FFprobe paths, versions, and codec support (libtheora, libvorbis, libopus, pcm_s16le)."""
    return build_info_payload()


@mcp.tool()
def probe_media(
    path: str,
    measure_loudness: bool = False,
    count_frames: bool = False,
    timeout: int = 60,
) -> dict[str, Any]:
    """Probe an audio or video file with ffprobe and return duration, streams, codec, resolution, fps, and optional loudness stats."""
    resolved = resolve_path(path)
    return probe_media_internal(
        resolved,
        measure_loudness=measure_loudness,
        count_frames=count_frames,
        timeout=timeout,
    )


@mcp.tool()
def process_sfx(
    input_path: str,
    output_path: str,
    trim_silence: bool = False,
    silence_threshold_db: float = -45.0,
    normalize: bool = False,
    target_lufs: float = -16.0,
    true_peak_db: float = -1.5,
    fade_in_sec: float = 0.0,
    fade_out_sec: float = 0.0,
    pitch_semitones: float = 0.0,
    tempo: float = 1.0,
    lowpass_hz: float | None = None,
    highpass_hz: float | None = None,
    gain_db: float = 0.0,
    sample_rate: int | None = None,
    channels: int | None = None,
    codec: str | None = None,
    quality: float | None = None,
    timeout: int = 120,
) -> dict[str, Any]:
    """Apply game-audio DSP via FFmpeg filters and export Godot-ready .ogg or .wav audio."""
    return process_sfx_impl(
        input_path=input_path,
        output_path=output_path,
        trim_silence=trim_silence,
        silence_threshold_db=silence_threshold_db,
        normalize=normalize,
        target_lufs=target_lufs,
        true_peak_db=true_peak_db,
        fade_in_sec=fade_in_sec,
        fade_out_sec=fade_out_sec,
        pitch_semitones=pitch_semitones,
        tempo=tempo,
        lowpass_hz=lowpass_hz,
        highpass_hz=highpass_hz,
        gain_db=gain_db,
        sample_rate=sample_rate,
        channels=channels,
        codec=codec,
        quality=quality,
        timeout=timeout,
    )


@mcp.tool()
def generate_sfx_tone(
    output_path: str,
    preset: str = "click",
    duration_sec: float | None = None,
    frequency_hz: float | None = None,
    end_frequency_hz: float | None = None,
    waveform: str = "sine",
    attack_sec: float | None = None,
    release_sec: float | None = None,
    volume: float = 0.8,
    sample_rate: int = 44100,
    channels: int = 1,
    seed: int | None = 42,
) -> dict[str, Any]:
    """Generate procedural game SFX (click, chime, whoosh, thud, laser, coin, or custom waveform) as .wav or .ogg."""
    return generate_sfx_tone_impl(
        output_path=output_path,
        preset=preset,
        duration_sec=duration_sec,
        frequency_hz=frequency_hz,
        end_frequency_hz=end_frequency_hz,
        waveform=waveform,
        attack_sec=attack_sec,
        release_sec=release_sec,
        volume=volume,
        sample_rate=sample_rate,
        channels=channels,
        seed=seed,
    )


@mcp.tool()
def mix_audio(
    tracks: list[dict[str, Any]],
    output_path: str,
    duration_mode: str = "longest",
    normalize: bool = False,
    sample_rate: int = 44100,
    channels: int = 2,
    codec: str | None = None,
    quality: float | None = None,
    timeout: int = 120,
) -> dict[str, Any]:
    """Mix/layer multiple audio tracks with per-track gain_db and offset_sec into .wav or .ogg."""
    return mix_audio_impl(
        tracks=tracks,
        output_path=output_path,
        duration_mode=duration_mode,
        normalize=normalize,
        sample_rate=sample_rate,
        channels=channels,
        codec=codec,
        quality=quality,
        timeout=timeout,
    )


@mcp.tool()
def convert_to_ogv(
    input_path: str,
    output_path: str,
    quality: int = 8,
    framerate: float | None = None,
    keep_audio: bool = False,
    post_filter: str | None = None,
    timeout: int = 180,
) -> dict[str, Any]:
    """Convert MP4/WebM video or a PNG frame sequence (directory or printf pattern) to Godot-loadable Ogg Theora (.ogv) and verify stream integrity."""
    return convert_to_ogv_impl(
        input_path=input_path,
        output_path=output_path,
        quality=quality,
        framerate=framerate,
        keep_audio=keep_audio,
        post_filter=post_filter,
        timeout=timeout,
    )


@mcp.tool()
def extract_frames(
    input_path: str,
    output_dir: str,
    fps: float | None = None,
    start_sec: float | None = None,
    duration_sec: float | None = None,
    max_frames: int | None = None,
    prefix: str = "frame_",
    image_format: str = "png",
    timeout: int = 120,
) -> dict[str, Any]:
    """Extract video frames to an output directory using FFmpeg."""
    return extract_frames_impl(
        input_path=input_path,
        output_dir=output_dir,
        fps=fps,
        start_sec=start_sec,
        duration_sec=duration_sec,
        max_frames=max_frames,
        prefix=prefix,
        image_format=image_format,
        timeout=timeout,
    )


@mcp.tool()
def make_contact_sheet(
    input_path: str,
    output_path: str,
    cols: int = 4,
    rows: int | None = None,
    thumb_width: int = 320,
    fps: float | None = None,
    max_frames: int | None = None,
    padding: int = 4,
    background: str = "black",
    timeout: int = 120,
) -> dict[str, Any]:
    """Build a thumbnail contact sheet image from a video file or directory of PNG frames via FFmpeg."""
    return make_contact_sheet_impl(
        input_path=input_path,
        output_path=output_path,
        cols=cols,
        rows=rows,
        thumb_width=thumb_width,
        fps=fps,
        max_frames=max_frames,
        padding=padding,
        background=background,
        timeout=timeout,
    )


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
