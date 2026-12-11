# Coding-Assistants MCP servers (`mcp/`)

Python ports of the CA-only creative-tool bridges that were in `crates/mcp/`
(their Rust crates were deleted in lane R2; last at `fd1d01ee`), laid out
the way Rogue Play lays out its servers (plan Q5, lane X1). Each speaks MCP
over stdio with the official SDK (`mcp>=1.2,<2`, `FastMCP`) and runs from
its own uv environment.

| Server | Ported from | Talks to | Gated tool (flag) |
| --- | --- | --- | --- |
| [ableton](ableton/) | `crates/mcp/ableton` | `plugins/ableton/` Remote Script, TCP 9770 | `run_lom` (`--allow-run-lom`) |
| [aseprite](aseprite/) | `crates/mcp/aseprite` | `aseprite -b --script plugins/aseprite/dispatch.lua` | `apply_script` (`--allow-apply-script`) |
| [blender](blender/) | `crates/mcp/blender` | `plugins/blender/` add-on, TCP 9765 | `run_python` (`--allow-run-python`) |
| [clipstudio](clipstudio/) | `crates/mcp/clipstudio` | files under three configured roots only | none; input tools need a preflight token and then refuse |
| [godot](godot/) | `crates/mcp/godot` and RP's `mcp/godot` | `plugins/godot/` editor plugin, TCP 9767; plus in-process spritesheet, GIMP and project tools | `run_gdscript` (`--allow-run-script`) |
| [krita](krita/) | `crates/mcp/krita` | `plugins/krita/` plugin, TCP 9766 | `run_python` (`--allow-run-python`) |
| [opentoonz](opentoonz/) | `crates/mcp/opentoonz` | `.tnz` scene files; `--opentoonz <bin>` for renders | `render` (`--allow-render`) |
| [unity](unity/) | `crates/mcp/unity` | `plugins/unity/` editor package, TCP 9769 | `execute_menu_item` (`--allow-menu-exec`) |
| [unreal](unreal/) | `crates/mcp/unreal` | `plugins/unreal/` startup script, TCP 9768 | `run_python` (`--allow-run-python`) |

Every server also lists `remember` and `recall`, and takes `--workspace DIR`
(or `CA_MCP_WORKSPACE`).

## Running

<<<<<<< CA
```bash
uv sync --offline --directory mcp/ableton
uv run --offline --directory mcp/ableton python src/server.py --port 9770
```
=======
Self-contained, offline-capable Python [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) servers for the Rogue Play art, animation, audio/video, and Godot asset pipelines. The one exception to offline is `colab`, which talks to Google.

All servers speak **MCP over `stdio`** using the official Python SDK (`mcp>=1.2,<2`, `FastMCP`) and are launched via `uv` with zero global Python pollution.

---

## Server & Tool Index

| Server | Directory | Entry Point | Toolchain | Primary Tools |
| :--- | :--- | :--- | :--- | :--- |
| **krita** | `mcp/krita/` | `src/server.py` | Krita AppImage (`~/Downloads/Apps/krita-*-x86_64.appimage`) + `.kra` ZIP/XML | `health` / `krita_info`, `inspect_kra`, `extract_kra_merged`, `export_image`, `create_kra_from_layers`, `list_krita_presets`, `batch_export` |
| **opentoonz** | `mcp/opentoonz/` | `src/server.py` | OpenToonz Flatpak (`io.github.OpenToonz`, `tcomposer`) + `.tnz`/`.tpl` XML | `health` / `opentoonz_info`, `inspect_tnz`, `list_scenes_and_levels`, `render_scene`, `create_level_from_frames`, `inspect_palette` |
| **blender** | `mcp/blender/` | `src/server.py` | Blender (`~/Downloads/Apps/blender-*-linux-x64/blender`, `--background`) | `health` / `blender_info`, `inspect_blend`, `export_glb`, `render_preview`, `run_blender_script`, `create_primitive_scene` |
| **inkscape** | `mcp/inkscape/` | `src/server.py` | Inkscape (`/usr/bin/inkscape`) + SVG XML | `health` / `inkscape_info`, `inspect_svg`, `export_svg`, `batch_export_icons`, `query_bounds`, `optimize_plain_svg` |
| **media** | `mcp/media/` | `src/server.py` | FFmpeg & FFprobe (`/usr/bin/ffmpeg`, `/usr/bin/ffprobe`) | `health` / `media_info`, `probe_media`, `process_sfx`, `generate_sfx_tone`, `mix_audio`, `convert_to_ogv`, `extract_frames`, `make_contact_sheet` |
| **godot** | `mcp/godot/` | `src/server.py` | Pillow, GIMP (`/usr/bin/gimp`), Godot (`~/Downloads/Apps/Godot_v*-stable_linux.x86_64`) | `health` / `toolchain_info`, `pack_spritesheet`, `slice_spritesheet`, `analyze_sprite`, `gimp_convert`, `godot_inspect_project`, `godot_headless_check` |
| **comfyui** | `mcp/comfyui/` | `src/server.py` | `comfy-cli` | `health`, `init_node`, `validate_node`, `pack_node`, `init_build`, `validate_build` |
| **colab** | `mcp/colab/` | `src/server.py` | `google-colab-cli` 0.8.1 (online; [sign-in and limits](./colab/README.md)) | `health`, `list_sessions`, `new_session`, `run_job`, `run_code`, `upload_file`, `download_file`, `stop_session` and more |

Shared helpers (binary globbing, safe path validation, bounded subprocess execution, asset loading, response envelopes) live in `mcp/bridge/src/` (`runtime.py`, `tool_discovery.py`).

---

## Quick Start & Client Configuration

Replace `/path/to/Project-Rogue-Play` with your local checkout path (for example `$(pwd)`). Ready-to-copy JSON entries for all eight servers are in [`mcp_servers.example.json`](./mcp_servers.example.json).

### Prerequisites

- [`uv`](https://docs.astral.sh/uv/) on `PATH` (each server creates its own local `.venv` automatically on first run)
- Local art/game tools installed per `AGENTS.md §6` (each server's `health` tool reports what is detected and works gracefully if an optional binary is absent)

### 1. Antigravity

Merge the `mcpServers` entries from [`mcp_servers.example.json`](./mcp_servers.example.json) into your Antigravity MCP configuration (e.g. `~/.gemini/antigravity/mcp_config.json` or Antigravity IDE **MCP Servers → Manage → View raw config**).

### 2. Claude Code & Claude Desktop

- **Claude Code (project-scoped):** copy `mcp_servers.example.json` to `.mcp.json` at the repo root (or register a single server with `claude mcp add <name> -- uv run --directory /path/to/Project-Rogue-Play/mcp/<name> python src/server.py`).
- **Claude Desktop:** merge `mcpServers` into `~/.config/Claude/claude_desktop_config.json`.

### 3. Cursor

Copy or merge `mcpServers` from [`mcp_servers.example.json`](./mcp_servers.example.json) into `.cursor/mcp.json` (project-local) or `~/.cursor/mcp.json` (global).

### 4. Codex CLI

Add entries under `[mcp_servers.<name>]` in `~/.codex/config.toml`:

```toml
[mcp_servers.krita]
command = "uv"
args = ["run", "--directory", "/path/to/Project-Rogue-Play/mcp/krita", "python", "src/server.py"]

[mcp_servers.opentoonz]
command = "uv"
args = ["run", "--directory", "/path/to/Project-Rogue-Play/mcp/opentoonz", "python", "src/server.py"]

[mcp_servers.blender]
command = "uv"
args = ["run", "--directory", "/path/to/Project-Rogue-Play/mcp/blender", "python", "src/server.py"]

[mcp_servers.inkscape]
command = "uv"
args = ["run", "--directory", "/path/to/Project-Rogue-Play/mcp/inkscape", "python", "src/server.py"]

[mcp_servers.media]
command = "uv"
args = ["run", "--directory", "/path/to/Project-Rogue-Play/mcp/media", "python", "src/server.py"]

[mcp_servers.godot]
command = "uv"
args = ["run", "--directory", "/path/to/Project-Rogue-Play/mcp/godot", "python", "src/server.py"]
>>>>>>> RP

`bin/coding-assistants-mcp <name> [flags]` keeps the Rust bundle's command
line and runs `uv run --project mcp/<name> python mcp/<name>/src/server.py [flags]`
in the caller's working directory.
Settings > Creative Tools writes that launcher into workspace configs when no
`coding-assistants-mcp` is on `PATH`, for example:

```json
{"command": "/path/to/Coding-Assistants/mcp/bin/coding-assistants-mcp", "args": ["aseprite", "--workspace", "/path/to/ws"]}
```

<<<<<<< CA
`godot` is the merge of the Rust port and Rogue Play's `mcp/godot` (spritesheets, GIMP, headless checks).
Rogue Play's tools run inside the server (`link_provider.LocalTool`) and are listed after the editor tools.
When the trees merge, RP's `mcp/godot` is deleted in favour of this one.

## Layout

```text
mcp/
├── bridge/src/               # shared: stdio server, app link, memory tools + hub backend, serde-style text, test harness, RP's runtime and tool_discovery helpers
└── <name>/
    ├── pyproject.toml
    ├── README.md
    ├── src/server.py         # entry point; constants.py, tools.py (schemas) beside it
    └── test/
        ├── scenarios.py      # JSON-RPC scenarios, shared by the recorder and the tests
        ├── fixtures/rust/    # transcripts recorded from the Rust binary
        └── test_*.py
=======
---

## Binary Discovery & Environment Overrides

Per `AGENTS.md §6`, **never hardcode tool version numbers**. Servers discover local binaries via `tool_discovery` (`mcp/bridge/src/data/tool_specs.json`) by globbing `~/Downloads/Apps/` with natural version sorting (latest version wins, matching `.agent/tools/find-tool.sh`) or via `PATH` lookup.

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

Every server under `mcp/<name>/` follows one uniform standard:

1. **Directory layout:**
   ```text
   mcp/<name>/
   ├── pyproject.toml
   ├── README.md
   ├── src/                   # flat: no package directory, src/ is on sys.path
   │   ├── server.py          # FastMCP entry point (uv run python src/server.py)
   │   ├── <module>.py        # modular Python implementation (<500 LoC/file)
   │   ├── templates/         # non-code XML/SVG/TNZ/TSCN/JSON templates
   │   └── scripts/           # separate-language / target-runtime scripts
   └── test/
       └── test_*.py              # unit tests (<500 LoC/file)
   ```
   Shared helpers live under `mcp/bridge/src/` and are imported by module name, for example `from runtime import error_response` (added via `pyproject.toml` `pythonpath = ["src", "../bridge/src"]` for pytest and a top-of-file `sys.path` bootstrap in `src/server.py`, which also puts `src/` itself on the path). Server modules import each other as top-level modules (`from constants import ...`), so do not name a module after a stdlib or third-party top-level module.
2. **SDK & transport:**
   - Pin `"mcp>=1.2,<2"` in `pyproject.toml` (`mcp` 2.x removed `mcp.server.fastmcp`), with `requires-python = ">=3.11"` and `[tool.uv] package = false` so each server runs standalone outside the root `uv` workspace.
   - Use `from mcp.server.fastmcp import FastMCP` and `mcp.run(transport="stdio")`.
   - Never write logs or debug output to `stdout` (breaks JSON-RPC framing); log to `sys.stderr` only.
3. **Structured responses:**
   - Every tool returns a JSON-serializable `dict` with `"ok": bool` and, on failure, `"error": str`.
   - Expected failures (missing file, missing binary, non-zero exit code, timeout) return `{"ok": False, "error": "..."}` rather than crashing the server.
   - Responses stay compact (<25 KB; long `stdout`/`stderr` tails are truncated).
4. **Safety & offline execution:**
   - Resolve paths with `runtime.safe_path`, validate existence before reading, and reject empty paths or null bytes.
   - Never pass `shell=True` to `subprocess.run`; always pass an explicit argument list and `timeout`.
   - Core tools require zero external network calls.
5. **Health / discovery:**
   - Every server exposes a `health` (and/or `<tool>_info`) tool reporting `ok`, `server`, detected `binary`, `version`, `capabilities`, and available `tools`.

---

## Running Tests & Smoke Checks

Run unit tests for any server (or `bridge`):

```bash
uv run --directory mcp/krita pytest
uv run --directory mcp/opentoonz pytest
uv run --directory mcp/blender pytest
uv run --directory mcp/comfyui pytest
uv run --directory mcp/inkscape pytest
uv run --directory mcp/media pytest
uv run --directory mcp/godot pytest
uv run --directory mcp/colab pytest
uv run --directory mcp/bridge pytest
>>>>>>> RP
```

`bridge` is the one shared directory: CA's modules plus RP's `runtime` and `tool_discovery`
(RP's `mcp/_common`, flattened to `mcp/bridge` there too), so the trees merge by union. See
[UPSTREAM.md](UPSTREAM.md) for what was taken from RP.

## How a server matches Rust

`bridge_server.BridgeServer` keeps FastMCP's stdio transport but serves
the Rust schema dicts verbatim and answers `tools/call` itself, so an unknown
tool is JSON-RPC error -32601 and a failed tool is a text result with
`isError: true`, as in `crates/mcp/core`. Result text goes through
`serde_text`, which prints JSON the way `serde_json` 1.0.151 does
(sorted keys, `zmij` floats) and OS errors as `… (os error N)`. Paths print
lossily, as Rust's `Path::display` does.

All JSON is read by `serde_de`, a port of `serde_json`'s
`Deserializer` (default features, no `float_roundtrip`). It accepts what
serde accepts, rounds floats the way serde's default build does (big
integers become floats, `-0` is `-0.0`), and refuses with serde's message
and its `at line L column C` (columns count UTF-8 bytes). That covers plugin
replies, `parameters_json`, the clipstudio config (read as Rust's derived
`RawConfig`: unknown fields are skipped unread, as serde skips them) and the
request lines on stdin.

`transport.Lockstep` sits between the pipes and the SDK so stdio
behaves like Rust's loop: one request at a time, answered in order, all
answered before EOF ends the server; lines serde refuses, and methods other
than `initialize`, `tools/list` and `tools/call`, get no reply; `initialize`
always answers `2024-11-05`; a request before `initialize` is served; and
`tools/call` arguments reach the tool as serde read them, whatever their JSON
type.

## Tests and fixtures

```bash
uv run --offline --directory mcp/<name> pytest     # also mcp/bridge
```

The transcripts were recorded from the Rust `coding-assistants-mcp` binary;
the ported crates, the bundle build and the recorder went in lane R2 (last at `fd1d01ee`), so
they are fixed inputs now. The tests run each scenario against
`src/server.py` and compare with the Rust transcript: every response, every
line the fake plugin received (byte for byte), and the warning lines on
stderr. Before comparing, `testing.comparable` drops or normalises:

- `jsonrpc: "2.0"` on responses;
- the SDK's extra `initialize` capabilities (`experimental`, `listChanged`);
- `isError: false`, which Rust omits;
- the `data` member of JSON-RPC errors, which Rust never sends.

serde_json error text is compared in full. The `plugin_replies_prefixes`,
`plugin_replies_malformed`, `preflight_serde_errors` and `config_serde_*`
scenarios cover every serde error kind these servers can hit.

Only stderr lines starting with `ignoring `, `--port needs` or
`clipstudio config:` are recorded. Responses are compared as JSON values;
the SDK writes keys in its own order.

`memory_*` scenarios (`memory_scenarios`) run `remember` and `recall`
through the store on a scratch `CA_HOME` with no model. They were recorded from
the Rust binary (`python -m memory_scenarios <rust binary>`, inside
`unshare -rn`), and memory ids, random in both, are renamed by first appearance
before comparing.

Scenarios use a fake plugin on 127.0.0.1 port 0, a fake `aseprite` script
and scratch asset roots. They never contact a real app. Byte-for-byte
plugin lines and results hold for the inputs the scenarios cover, which
include big and negative-zero numbers, non-object arguments, NUL bytes and
non-UTF-8 file names.

## Known differences from Rust

- **Memory.** `remember` and `recall` use `hub.db` in-process, as the Rust
  bundle did (`hub_memory.HubMemoryBackend` over the checkout's
  `control/src/agents/store`; no control server needed). The data dir is
  `CA_HOME`, else `$ROGUE_PLAY_DATA/ca`, not Rust's `~/.coding-assistants`.
  Vectors come from the memory worker (`CA_WORKER_PYTHON`, else the repo `.venv`)
  and the MiniLM model (`CA_MEMORY_MODEL_DIR`). Where either is missing, as in Rust
  without a model, a write keeps its row without a vector and recall is keyword-only
  (scores `0.016`). Rust's OpenAI embedding override is not ported. Control needs
  Python 3.12 and `HubMemoryBackend` answers `memory store unavailable` if it cannot
  import it (not tried on 3.11).
- Rust echoes any JSON `id` (`null`, a float, an object); the Python servers
  skip requests whose `id` is not an integer or a string.
- A tool that raises an exception it was not written for answers
  `internal error: …` with `isError: true`; Rust would panic and exit.
- Aseprite runs are capped at 600 s (Rust waits forever), and the default
  `--script` is the checkout's `plugins/aseprite/dispatch.lua` (Rust looks
  beside its binary, then relative to the working directory).
- The `ignoring non-absolute MCP workspace path` warning, and the string
  quoted in a clipstudio config `invalid type: string …` error, escape
  unprintable characters by Unicode category. This approximates Rust's
  `{:?}`. It matches Rust for the characters the scenarios use, but Python's
  Unicode tables can differ from Rust's for other characters.
