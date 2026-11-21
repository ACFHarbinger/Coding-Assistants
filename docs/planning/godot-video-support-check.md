# Godot 4.7.2 video-support check (ticket P0-4, issue #98)

Checked 2026-11-21 by Claude, on the owner's local Godot `4.7.2.stable.official.ed1daf0bf` (`~/Downloads/Apps/Godot_v4.7.2-stable_linux.x86_64`), headless, in a scratch project outside the repo. No dependency was added and no file under `game/` was changed. Test file: the existing VC16-2 pilot (`courtyard-aftermath-vial-pilot.ogv` and its `.mp4` source, 480x640, 24 fps, 6.04 s; draft status kept, model/licence/seed `unknown`).

## What was measured

| Question | Result |
| --- | --- |
| Which video files does the engine load? | `ResourceLoader.get_recognized_extensions_for_type("VideoStream")` returns `["ogv", "tres", "res"]`. Only Ogg Theora/Vorbis. |
| Theora `.ogv` | Loads as `VideoStreamTheora`. |
| H.264 `.mp4` (the pilot's source file) | `No loader found for resource`. Not playable. |
| VP9 `.webm` (encoded here from the mp4 with `ffmpeg`, libvpx-vp9) | `No loader found for resource`. Not playable. |
| Playback through `VideoStreamPlayer` | Plays; `get_video_texture()` is 480x640; `stream_position` tracks wall clock (5.97 s at 5.98 s wall); `finished` fires at 6.02 s wall (stream length 6.0417 s). |
| Loop | With `loop = true` the position wrapped (0.98 s after 7 s). |
| Stream from an external file path | `VideoStreamTheora.file = "<absolute path>"` plays the same way. |
| Start latency | First frame within the first processed frame after `play()` in headless mode (about 0.2 s to the first 0.17 s position print). Not measured with a GPU window. |
| Audio | The `.ogv` carries a Vorbis track. Headless uses the dummy audio driver, so audibility was **not** verified; `audio_track` reads 0 and a track is present. |

One gotcha: calling `play()` in the same frame the player is added to the tree left `is_playing()` false in this headless run. Calling it one frame later worked.

## What was not tested

- **Packed vs streamed.** No export templates are installed (`~/.local/share/godot/export_templates` is empty), so no `.pck` or Linux export was built. Whether the `.ogv` is read from the pack, how large the pack gets (the pilot is about 2.1 MB), and the start latency from a pack are unknown. Related to the export audit (#112) and the smoke test (#108).
- **Desktop vs web export**, a windowed run on a GPU, audible audio, and a longer or larger clip (1280x720 would be a different load).
- **Decoder performance.** Theora decodes on the CPU in the engine; a larger clip needs a timing run on the target machine.

## What this means for the pipeline

1. **The encode target for clips is Theora/Vorbis `.ogv`.** Generators and hosted services produce MP4 or WebM. Every clip needs an `ffmpeg` conversion step, and that step changes the picture (Theora is lossy; flat cel colour is where it shows). The clip schema's `import_path` (P0-2, #110) should point at the `.ogv`, and the motion metrics should be computed on that file, as the roadmap already says.
2. **The conversion is a recorded step**: `source` (the generator output) and `import_path` (the `.ogv`) are two rows' worth of provenance, with the ffmpeg command line in the notes.
3. **No new dependency is needed for the pilot or the first viewer** (#124). A video extension (to play H.264 or VP9 natively) would be a new dependency and needs the owner's go; nothing here suggests it is needed.
4. **Audio** is optional: the guides do not plan sound for clips. If clips carry sound, Vorbis inside the `.ogv` works, pending an audible check.

## Proposed decision record for #98 (for the owner)

- **Player node:** `VideoStreamPlayer` with a `VideoStreamTheora`.
- **Format:** Theora video, Vorbis audio, `.ogv`. No MP4/WebM in the project.
- **Packaging:** open until a Linux export exists (#112, #108); then measure pack size and start latency. Until then, files stay in the project for evaluation only (the roadmap's evaluation vs shipping rule).
- **Audio:** keep the Vorbis track if present; verify audibly in a windowed run.

## Reproduce

```bash
G=~/Downloads/Apps/Godot_v4.7.2-stable_linux.x86_64
mkdir vt && cd vt && cp <clip>.ogv a.ogv && printf 'config_version=5\n[application]\nconfig/name="vt"\n' > project.godot
ffmpeg -i <clip>.mp4 -c:v libvpx-vp9 -b:v 1M -an b.webm
$G --headless --path . --import
# t.gd: print(ResourceLoader.get_recognized_extensions_for_type("VideoStream")); load a.ogv, a.mp4, b.webm
# p.gd: VideoStreamPlayer, add to tree, await one frame, play(); print stream_position and get_video_texture().get_size()
$G --headless --path . -s t.gd
```
