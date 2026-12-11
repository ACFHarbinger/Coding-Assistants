# godot

Self-contained Python MCP server (stdio via `mcp.server.fastmcp.FastMCP`) for 2D game spritesheets, GIMP headless raster conversions, and Godot project inspection & validation.

## Quick Start

Run the server over stdio:

```bash
uv run --directory mcp/godot python src/server.py
```

Run the test suite:

```bash
uv run --directory mcp/godot pytest
```

## Layout

- `src/server.py` — `FastMCP` server entrypoint and tool registrations
- `src/toolchain.py` — dynamic binary discovery (Godot, GIMP, ImageMagick, Pillow)
- `src/spritesheet.py` — grid/tight spritesheet packing and slicing
- `src/analysis.py` — sprite alpha bounds, POT checks, colors, and pivot analysis
- `src/gimp.py` — headless GIMP batch conversion runner
- `src/godot.py` — pure-Python project inspection and safe headless checks
- `src/scripts/` — GIMP 3.x Python-Fu (`.py`) and GIMP 2.x Script-Fu (`.scm`) conversion scripts

## Binary Discovery (`AGENTS.md §6`)

Version numbers are never hardcoded:

- **Godot**: checks `GODOT_BIN` / `GODOT` env vars, then globs `~/Downloads/Apps/Godot_v*-stable_linux.x86_64` (latest version wins), then `godot4` / `godot` on `PATH`.
- **GIMP**: checks `GIMP_BIN` / `GIMP` env vars, then `gimp` on `PATH`, then `/usr/bin/gimp`. Supports both GIMP 3.x (`python-fu-eval`) and GIMP 2.x (`script-fu`).
- **Pillow**: bundled Python dependency (`pillow>=10.0`).
- **ImageMagick**: optional discovery via `magick` / `convert` on `PATH`.

## Tools

| Tool | Description |
| --- | --- |
| `health` | Server health, discovered local binaries, versions, capabilities, and tool list. |
| `toolchain_info` | Alias/detailed toolchain report (Godot, GIMP, Pillow, ImageMagick). |
| `pack_spritesheet` | Pack PNG frames (folder or explicit list) into a uniform-grid or tight spritesheet PNG + JSON metadata (`frames`, `animations`, Godot `SpriteFrames`-friendly regions), with optional alpha trim, padding, edge extrusion, and power-of-two sizing. |
| `slice_spritesheet` | Slice a spritesheet PNG into individual frame PNGs by metadata JSON (optionally restoring trimmed bounds), `columns x rows`, or `tile_width x tile_height`. |
| `analyze_sprite` | Inspect dimensions, alpha bounding box, trim savings, power-of-two/alignment checks, unique color counts, dominant colors, and pivot suggestions. |
| `gimp_convert` | Headless GIMP batch convert/export (e.g. `.xcf` to `.png`, optional resize/flatten). |
| `godot_inspect_project` | Pure-Python inspection of `project.godot`, `.tscn`/`.tres` files, scene summaries, and broken `res://` reference detection (no editor lock). |
| `godot_headless_check` | Safe headless Godot `--check-only --quit` validation (without `--import`) with `.import` sidecar change detection. |

## MCP Client Config Example

```json
{
  "mcpServers": {
    "godot": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "mcp/godot",
        "python",
        "src/server.py"
      ]
    }
  }
}
```
