---
name: opentoonz
description: OpenToonz 1.8 (Flatpak) for 2D frame-by-frame animation; headless render with tcomposer
---
# OpenToonz (1.8.0, Flatpak)

GUI: `flatpak run io.github.OpenToonz`. Command-line tools live in the same sandbox:
```bash
flatpak run --command=tcomposer io.github.OpenToonz scene.tnz -o out/frame.png -range 1 48
flatpak run --command=tconverter io.github.OpenToonz ...     # level conversion
flatpak run --command=tcleanup  io.github.OpenToonz ...      # scan cleanup
```
(Verified: the binaries exist and `tcomposer` prints usage; no scene was rendered yet.)

- The sandbox only sees `~` paths granted by Flatpak; keep scenes and outputs under the repo checkout or `~/Downloads`. If a path is not found, use `flatpak override --user --filesystem=<dir> io.github.OpenToonz` and tell the owner (it changes their config).
- Render to a PNG sequence, then encode with `skills/video-ogv`. Do not commit PNG sequences.
- Use for hand-drawn frame animation (attack smears, expression cycles); for cut-out character idles prefer the rig route in `workflows/sprite-rig-2d.md`.
