# Rogue Play Local MCP Servers (`mcp/`)

Self-contained, offline-capable Python [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) servers for the Rogue Play art, animation, audio/video, and Godot asset pipelines.

All servers speak **MCP over `stdio`** using the official Python SDK (`mcp>=1.2,<2`, `FastMCP`) and are launched via `uv` with zero global Python pollution.

---

## Server & Tool Index

| Server | Directory | Entry Point | Toolchain | Primary Tools |
| :--- | :--- | :--- | :--- | :--- |
| **krita-mcp** | `mcp/krita-mcp/` | `src/krita_mcp/server.py` | Krita AppImage (`~/Downloads/Apps/krita-*-x86_64.appimage`) + `.kra` ZIP/XML | `health` / `krita_info`, `inspect_kra`, `extract_kra_merged`, `export_image`, `create_kra_from_layers`, `list_krita_presets`, `batch_export` |
| **opentoonz-mcp** | `mcp/opentoonz-mcp/` | `src/opentoonz_mcp/server.py` | OpenToonz Flatpak (`io.github.OpenToonz`, `tcomposer`) + `.tnz`/`.tpl` XML | `health` / `opentoonz_info`, `inspect_tnz`, `list_scenes_and_levels`, `render_scene`, `create_level_from_frames`, `inspect_palette` |
| **blender-mcp** | `mcp/blender-mcp/` | `src/blender_mcp/server.py` | Blender (`~/Downloads/Apps/blender-*-linux-x64/blender`, `--background`) | `health` / `blender_info`, `inspect_blend`, `export_glb`, `render_preview`, `run_blender_script`, `create_primitive_scene` |
| **inkscape-mcp** | `mcp/inkscape-mcp/` | `src/inkscape_mcp/server.py` | Inkscape (`/usr/bin/inkscape`) + SVG XML | `health` / `inkscape_info`, `inspect_svg`, `export_svg`, `batch_export_icons`, `query_bounds`, `optimize_plain_svg` |
| **audio-video-mcp** | `mcp/audio-video-mcp/` | `src/audio_video_mcp/server.py` | FFmpeg & FFprobe (`/usr/bin/ffmpeg`, `/usr/bin/ffprobe`) | `health` / `media_info`, `probe_media`, `process_sfx`, `generate_sfx_tone`, `mix_audio`, `convert_to_ogv`, `extract_frames`, `make_contact_sheet` |
| **sprites-godot-mcp** | `mcp/sprites-godot-mcp/` | `src/sprites_godot_mcp/server.py` | Pillow, GIMP (`/usr/bin/gimp`), Godot (`~/Downloads/Apps/Godot_v*-stable_linux.x86_64`) | `health` / `toolchain_info`, `pack_spritesheet`, `slice_spritesheet`, `analyze_sprite`, `gimp_convert`, `godot_inspect_project`, `godot_headless_check` |

Shared helpers (binary globbing, safe path validation, bounded subprocess execution, asset loading, response envelopes) live in `mcp/_common/src/mcp_common/`.

---

## Quick Start & Client Configuration

Replace `/path/to/Project-Rogue-Play` with your local checkout path (for example `$(pwd)`). Ready-to-copy JSON entries for all six servers are in [`mcp_servers.example.json`](./mcp_servers.example.json).

### Prerequisites

- [`uv`](https://docs.astral.sh/uv/) on `PATH` (each server creates its own local `.venv` automatically on first run)
- Local art/game tools installed per `AGENTS.md §6` (each server's `health` tool reports what is detected and works gracefully if an optional binary is absent)

### 1. Antigravity

Merge the `mcpServers` entries from [`mcp_servers.example.json`](./mcp_servers.example.json) into your Antigravity MCP configuration (e.g. `~/.gemini/antigravity/mcp_config.json` or Antigravity IDE **MCP Servers → Manage → View raw config**).

### 2. Claude Code & Claude Desktop

- **Claude Code (project-scoped):** copy `mcp_servers.example.json` to `.mcp.json` at the repo root (or register a single server with `claude mcp add <name> -- uv run --directory /path/to/Project-Rogue-Play/mcp/<name> python src/<pkg>/server.py`).
- **Claude Desktop:** merge `mcpServers` into `~/.config/Claude/claude_desktop_config.json`.

### 3. Cursor

Copy or merge `mcpServers` from [`mcp_servers.example.json`](./mcp_servers.example.json) into `.cursor/mcp.json` (project-local) or `~/.cursor/mcp.json` (global).

### 4. Codex CLI

Add entries under `[mcp_servers.<name>]` in `~/.codex/config.toml`:

```toml
[mcp_servers.krita-mcp]
command = "uv"
args = ["run", "--directory", "/path/to/Project-Rogue-Play/mcp/krita-mcp", "python", "src/krita_mcp/server.py"]

[mcp_servers.opentoonz-mcp]
command = "uv"
args = ["run", "--directory", "/path/to/Project-Rogue-Play/mcp/opentoonz-mcp", "python", "src/opentoonz_mcp/server.py"]

[mcp_servers.blender-mcp]
command = "uv"
args = ["run", "--directory", "/path/to/Project-Rogue-Play/mcp/blender-mcp", "python", "src/blender_mcp/server.py"]

[mcp_servers.inkscape-mcp]
command = "uv"
args = ["run", "--directory", "/path/to/Project-Rogue-Play/mcp/inkscape-mcp", "python", "src/inkscape_mcp/server.py"]

[mcp_servers.audio-video-mcp]
command = "uv"
args = ["run", "--directory", "/path/to/Project-Rogue-Play/mcp/audio-video-mcp", "python", "src/audio_video_mcp/server.py"]

[mcp_servers.sprites-godot-mcp]
command = "uv"
args = ["run", "--directory", "/path/to/Project-Rogue-Play/mcp/sprites-godot-mcp", "python", "src/sprites_godot_mcp/server.py"]
```

---

## Binary Discovery & Environment Overrides

Per `AGENTS.md §6`, **never hardcode tool version numbers**. Servers discover local binaries via `mcp_common` (`mcp/_common/src/mcp_common/data/tool_specs.json`) by globbing `~/Downloads/Apps/` with natural version sorting (latest version wins, matching `.agent/tools/find-tool.sh`) or via `PATH` lookup.

You can override any binary path via the `env` block in your MCP client config:

| Tool | Default Discovery | Env Override |
| :--- | :--- | :--- |
| Blender | `~/Downloads/Apps/blender-*-linux-x64/blender` | `BLENDER_BIN` |
| Krita | `~/Downloads/Apps/krita-*-x86_64.appimage` | `KRITA_BIN` |
| Godot | `~/Downloads/Apps/Godot_v*-stable_linux.x86_64` | `GODOT_BIN` |
| Inkscape | `shutil.which("inkscape")` | `INKSCAPE_BIN` |
| FFmpeg / FFprobe | `shutil.which("ffmpeg")` / `shutil.which("ffprobe")` | `FFMPEG_BIN` / `FFPROBE_BIN` |
| GIMP | `shutil.which("gimp")` | `GIMP_BIN` |
| OpenToonz | `flatpak run --command=tcomposer io.github.OpenToonz` | `FLATPAK_BIN` |

---

## Shared Server Contract

Every server under `mcp/<name>/` (with snake_case package `<pkg>`) follows one uniform standard:

1. **Directory layout:**
   ```text
   mcp/<name>/
   ├── pyproject.toml
   ├── README.md
   ├── src/
   │   └── <pkg>/
   │       ├── __init__.py
   │       ├── __main__.py
   │       ├── server.py          # FastMCP entry point
   │       ├── <module>.py        # modular Python implementation (<500 LoC/file)
   │       ├── templates/         # non-code XML/SVG/TNZ/TSCN/JSON templates
   │       └── scripts/           # separate-language / target-runtime scripts
   └── tests/
       └── test_*.py              # unit tests (<500 LoC/file)
   ```
   Shared helpers live under `mcp/_common/src/mcp_common/` and are imported as `mcp_common` (added via `pyproject.toml` `pythonpath = ["src", "../_common/src"]` for pytest and a top-of-file `sys.path` bootstrap in `src/<pkg>/__init__.py` and `src/<pkg>/server.py`).
2. **SDK & transport:**
   - Pin `"mcp>=1.2,<2"` in `pyproject.toml` (`mcp` 2.x removed `mcp.server.fastmcp`), with `requires-python = ">=3.11"` and `[tool.uv] package = false` so each server runs standalone outside the root `uv` workspace.
   - Use `from mcp.server.fastmcp import FastMCP` and `mcp.run(transport="stdio")`.
   - Never write logs or debug output to `stdout` (breaks JSON-RPC framing); log to `sys.stderr` only.
3. **Structured responses:**
   - Every tool returns a JSON-serializable `dict` with `"ok": bool` and, on failure, `"error": str`.
   - Expected failures (missing file, missing binary, non-zero exit code, timeout) return `{"ok": False, "error": "..."}` rather than crashing the server.
   - Responses stay compact (<25 KB; long `stdout`/`stderr` tails are truncated).
4. **Safety & offline execution:**
   - Resolve paths with `mcp_common.safe_path`, validate existence before reading, and reject empty paths or null bytes.
   - Never pass `shell=True` to `subprocess.run`; always pass an explicit argument list and `timeout`.
   - Core tools require zero external network calls.
5. **Health / discovery:**
   - Every server exposes a `health` (and/or `<tool>_info`) tool reporting `ok`, `server`, detected `binary`, `version`, `capabilities`, and available `tools`.

---

## Running Tests & Smoke Checks

Run unit tests for any server (or `_common`):

```bash
uv run --directory mcp/krita-mcp pytest
uv run --directory mcp/opentoonz-mcp pytest
uv run --directory mcp/blender-mcp pytest
uv run --directory mcp/inkscape-mcp pytest
uv run --directory mcp/audio-video-mcp pytest
uv run --directory mcp/sprites-godot-mcp pytest
uv run --directory mcp/_common pytest
```

Verify a server launches cleanly over stdio:

```bash
uv run --directory mcp/krita-mcp python src/krita_mcp/server.py
```
