---
name: krita
description: Krita 5.3 for paint-over, end stills and layered sources; CLI export and the krita MCP tools
---
# Krita (5.3.4.1 verified)

Path: `K=$(.agent/tools/find-tool.sh krita)` (AppImage).

Headless conversion works (verified png -> kra -> png):
```bash
"$K" --nosplash --export --export-filename out.kra in.png
"$K" --nosplash --export --export-filename out.png layered.kra   # flattened
```
There is **no `--script` flag** in this build. Programmatic editing goes through
the `krita` MCP tools (`krita_new_canvas`, `krita_open_file`, `krita_add_layer`,
`krita_stroke`, `krita_draw_shape`, `krita_fill`, `krita_export_layers`,
`krita_save`) which need Krita running with the plugin: call `krita_health`
first; if it fails, tell the owner to start Krita rather than launching a
second instance.

Rules of thumb
- Work on a **copy** of a locked still; never save over `*-locked.*`.
- Keep the paint-over on its own layer, source image underneath, so the owner can diff.
- Export the final flat PNG to the same name pattern as the source plus a suffix (`-end.png`), `.kra` beside it.
- Paint-over for first/last-frame end stills must keep identity: only the pose changes (see `workflows/clip-take.md`).
