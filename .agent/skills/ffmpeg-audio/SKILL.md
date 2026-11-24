# FFmpeg audio recipes (skill)

Verified on this machine: `ffmpeg 8.0.1` (full build, incl. `libzimg`). CPU
only, no downloads. All recipes run from the repo root and never overwrite a
source file (write `<name>.out.<ext>` or a new path).

## Inspect

```bash
ffprobe -v error -show_entries stream=codec_name,sample_rate,channels,bits_per_sample -of default=nw=1 FILE
ffmpeg -i FILE -af volumedetect -f null - 2>&1 | grep -E "mean_volume|max_volume"
```

## Convert for Godot

Godot 4.7 imports WAV (16-bit PCM ideal) and OGG Vorbis. For short SFX use
WAV (zero decode latency); for music/ambience loops use OGG q4.

```bash
# any input -> game-ready WAV (mono, 22050 Hz is plenty for UI sounds)
ffmpeg -v error -i IN -ac 1 -ar 22050 -sample_fmt s16 OUT.wav -y
# longer files -> OGG
ffmpeg -v error -i IN -c:a libvorbis -q:a 4 OUT.ogg -y
```

## Loudness hygiene (the SFX kit target: consistent perceived level)

```bash
# normalize one file to -18 LUFS (good SFX target; music -16, leave headroom)
ffmpeg -v error -i IN -af loudnorm=I=-18:TP=-1.5:LRA=11 -ar 22050 OUT.wav -y
# batch-trim silence longer than 0.15 s at both ends
ffmpeg -v error -i IN -af silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse OUT.wav -y
```

## Loop a bed/ambience

```bash
# seamless loop: find a zero-crossing-friendly segment, then
ffmpeg -v error -i IN -af atrim=start=S:end=E,afade=t=in:d=0.05,afade=t=out:st=E-S-0.05:d=0.05 loop.ogg -y
```

## Synthesize without samples (no network)

The project's SFX kit is procedural: `python3 pipeline/src/assets/audio/gen_sfx.py`
(stdlib `wave` + oscillators). For one-off noises ffmpeg's generators work:

```bash
# 0.2 s white-noise burst at decaying volume (whoosh base)
ffmpeg -v error -f lavfi -i "anoisesrc=d=0.2:color=white:amplitude=0.6" -af "afade=t=out:st=0:d=0.2" whoosh.wav -y
# 440->220 Hz sweep (placeholder beep)
ffmpeg -v error -f lavfi -i "sine=frequency=440:duration=0.25" -af "asetrate=22050*0.5,aresample=22050" beep.wav -y
```

## License note

FFmpeg is GPL-2.0+ as shipped here — keep it a build/content tool (CLI
subprocess), never link it into the shipped game or vendor its code, per the
licence audit in `docs/planning/research/anime-stitcher-extractor/round-1-
research-kimi.md` (Q6.1). Generated WAV/OGG outputs are your property.
