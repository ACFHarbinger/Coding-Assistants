---
name: video-ogv
description: Convert generator output or frame sequences to Godot-loadable Ogg Theora and check them
---
# Video for the game: `.ogv` only

Godot 4.7.2 loads Ogg Theora only. Use Mistral's pinned step (`ogv_encode.py` in
`pipeline/src/assets/videos/`) rather than re-deriving flags. The underlying command:
```bash
ffmpeg -y -i take.mp4 -c:v libtheora -q:v 8 -an take.ogv          # clip
ffmpeg -y -framerate 12 -i frame_%04d.png -c:v libtheora -q:v 8 -an out.ogv   # PNG sequence
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames -of default=nw=1 take.ogv
```
- `VideoStreamPlayer.play()` must be called one frame after `add_child`.
- Score a take with `clip_metrics.py --final --still <locked still> take.ogv` (12 fps); the 2 fps net is unreliable under ~6 s.
- `.mp4` may not play in the Tauri/WebKitGTK dashboard; the dashboard plays the `.ogv`.
- Keep `.ogv` and mp4 in `temp/renders/clips/<sheet-id>/`; only a promoted take is copied under `game/art/`.
