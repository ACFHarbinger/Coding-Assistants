# audio-video-mcp

Local stdio MCP server for game audio DSP, procedural SFX synthesis, multi-track audio mixing, and Godot-loadable Ogg Theora (`.ogv`) video workflows via system `ffmpeg` and `ffprobe`.

## Requirements

- Python `>=3.11` with `uv`
- System `ffmpeg` and `ffprobe` on `PATH` (or overridden via `FFMPEG_BIN` / `FFPROBE_BIN`)
- Codecs checked by `health` / `media_info`: `libtheora`, `libvorbis`, `libopus`, `pcm_s16le`

## Running

```bash
uv run --directory mcp/audio-video-mcp python src/audio_video_mcp/server.py
```

## Testing

```bash
uv run --directory mcp/audio-video-mcp pytest
```

## Tools

| Tool | Purpose |
| --- | --- |
| `health` | Check server health, `ffmpeg`/`ffprobe` discovery, versions, and codec capabilities. |
| `media_info` | Alias/info view reporting `ffmpeg`/`ffprobe` paths, versions, and codec support (`libtheora`, `libvorbis`, `libopus`, `pcm_s16le`). |
| `probe_media` | Run `ffprobe -print_format json` and return duration, streams, sample rate, channels, codec, resolution, fps, frame count, and optional EBU R128 loudness stats. |
| `process_sfx` | Apply game-audio DSP via FFmpeg filters (`trim_silence`, `normalize` via `loudnorm`, `fade_in_sec`/`fade_out_sec`, `pitch_semitones`, `tempo`, `lowpass_hz`, `highpass_hz`, `gain_db`) and export Godot-ready `.ogg` or `.wav`. |
| `generate_sfx_tone` | Pure-Python procedural SFX generator (`click`, `chime`, `whoosh`, `thud`, `laser`, `coin`, or `custom` waveform) outputting `.wav` directly or `.ogg`/`.opus` via FFmpeg. |
| `mix_audio` | Layer/mix multiple audio tracks with per-track `gain_db` and `offset_sec` into `.wav` or `.ogg`. |
| `convert_to_ogv` | Convert MP4/WebM video or a PNG frame sequence (directory or printf pattern) to Godot-loadable Ogg Theora (`.ogv`, default `-c:v libtheora -q:v 8 -an`, optional `denoise`/`hqdn3d`/`nlmeans` post filter) and verify stream integrity with `ffprobe`. |
| `extract_frames` | Extract video frames to PNG/JPG/WebP via FFmpeg with optional `fps`, `start_sec`, `duration_sec`, and `max_frames`. |
| `make_contact_sheet` | Build a thumbnail contact sheet image from a video file or directory of PNG frames via FFmpeg `tile`. |

## MCP Client Configuration Example

```json
{
  "mcpServers": {
    "audio-video-mcp": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "mcp/audio-video-mcp",
        "python",
        "src/audio_video_mcp/server.py"
      ]
    }
  }
}
```
