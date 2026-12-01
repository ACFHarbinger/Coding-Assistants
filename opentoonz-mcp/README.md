# opentoonz-mcp

Stdio MCP server (`FastMCP`) for 2D frame-by-frame animation workflows with **OpenToonz** (Flatpak `io.github.OpenToonz` + `tcomposer`).

## Requirements

- Python `>=3.11` and `uv`
- OpenToonz installed via Flatpak (`io.github.OpenToonz`) for `render_scene` and live `tcomposer` checks. Pure-Python XML/level tools (`inspect_tnz`, `inspect_palette`, `list_scenes_and_levels`, `create_level_from_frames`) work even without Flatpak.

## Running

```bash
uv run --directory mcp/opentoonz-mcp python src/opentoonz_mcp/server.py
```

## Testing

```bash
uv run --directory mcp/opentoonz-mcp pytest
```

## Layout

- `src/opentoonz_mcp/server.py` — `FastMCP` server entrypoint and tool registrations
- `src/opentoonz_mcp/discovery.py` — Flatpak/directory discovery and project scanning
- `src/opentoonz_mcp/parsers.py` — `.tnz` scene and `.tpl` palette XML parsers
- `src/opentoonz_mcp/tcomposer.py` — `tcomposer` command builder and headless render runner
- `src/opentoonz_mcp/levels.py` — PNG frame sequence packaging and `.tnz` scene generation
- `src/opentoonz_mcp/templates/` — `.tnz` and XML xsheet cell templates

## Tools

| Tool | Description |
| --- | --- |
| `health` / `opentoonz_info` | Check Flatpak `io.github.OpenToonz` installation, `tcomposer` availability, Flatpak filesystem permissions, and default OpenToonz stuff/projects/palette directories. |
| `inspect_tnz` | Parse an OpenToonz `.tnz` scene XML file (frame count, FPS, camera resolution, background color, levels, xsheet columns/cells, and output profiles). |
| `list_scenes_and_levels` | Scan an OpenToonz project directory for `*_otprj.xml`, `.tnz` scenes, `.pli` vector levels, `.tlv` Toonz raster levels, numbered raster sequences, standalone rasters, and `.tpl` palettes. |
| `render_scene` | Headless render a `.tnz` scene via `flatpak run --command=tcomposer io.github.OpenToonz` with `-range`/`-frame`, `-step`, `-shrink`, `-nthreads`, `-TOONZROOT`, `-o`, `dry_run`, and structured stdout/stderr + created-file reporting. |
| `create_level_from_frames` | Package a PNG frame sequence (from explicit list or naturally sorted directory) into an OpenToonz-ready numbered level (`<name>.0001.png`) plus an optional minimal `.tnz` scene scaffold with auto-detected PNG dimensions. |
| `inspect_palette` | Parse an OpenToonz `.tpl` palette XML file into style names, global IDs, style types, RGBA arrays, hex swatches, pages, and shortcuts. |

## Environment Overrides

- `FLATPAK_BIN`: override the `flatpak` binary path (defaults to `shutil.which("flatpak")`).
- `OPENTOONZ_FLATPAK_ID`: override the Flatpak application ID (defaults to `io.github.OpenToonz`).

## Flatpak Sandbox Note

Keep `.tnz` scenes and render outputs under paths visible to the Flatpak sandbox (such as the repository checkout or `~`). If `tcomposer` reports a missing file for a path that exists on the host, inspect `flatpak_filesystems` from `opentoonz_info` or grant access with `flatpak override --user --filesystem=<dir> io.github.OpenToonz`.
