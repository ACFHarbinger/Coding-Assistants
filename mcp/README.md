# Coding-Assistants MCP servers (`mcp/`)

Python MCP servers for creative and game tools. Each speaks MCP over stdio with the
official SDK (`mcp>=1.2,<2`, `FastMCP`) and runs from its own uv environment
(`[tool.uv] package = false`, no global install). Two families share this directory and the
`bridge/` helpers:

- **Editor bridges**, ports of the Rust bridges that were in `crates/mcp/` (deleted in lane R2;
  last at `fd1d01ee`): ableton, aseprite, blender, clipstudio, godot, krita, opentoonz, unity,
  unreal. They talk to a plugin in the app (`plugins/<tool>/`) and keep the Rust command line,
  tool schemas and replies.
- **Headless tools**, copied from Rogue Play (RP): the CLIs and files behind blender, krita,
  opentoonz and godot, plus inkscape, media, colab and comfyui. They return
  `{"ok": bool, ...}` dicts and need no running app.

| Server | Talks to | Tools |
| --- | --- | --- |
| [ableton](ableton/) | `plugins/ableton/` Remote Script, TCP 9770 | live-link; gated `run_lom` (`--allow-run-lom`) |
| [aseprite](aseprite/) | `aseprite -b --script plugins/aseprite/dispatch.lua` | batch bridge; gated `apply_script` (`--allow-apply-script`) |
| [blender](blender/) | `plugins/blender/` add-on, TCP 9765; Blender `--background` | live-link (gated `run_python`, `--allow-run-python`) plus RP's `health` / `blender_info`, `inspect_blend`, `export_glb`, `render_preview`, `run_blender_script`, `create_primitive_scene` |
| [clipstudio](clipstudio/) | files under three configured roots only | no gated tool; input tools need a preflight token and then refuse |
| [godot](godot/) | `plugins/godot/` editor plugin, TCP 9767; in-process tools | editor tools (gated `run_gdscript`, `--allow-run-script`) plus RP's `health` / `toolchain_info`, `pack_spritesheet`, `slice_spritesheet`, `analyze_sprite`, `gimp_convert`, `godot_inspect_project`, `godot_headless_check` |
| [krita](krita/) | `plugins/krita/` plugin, TCP 9766; Krita AppImage and `.kra` files | live-link (gated `run_python`) plus RP's `health` / `krita_info`, `inspect_kra`, `extract_kra_merged`, `export_image`, `create_kra_from_layers`, `list_krita_presets`, `batch_export` |
| [opentoonz](opentoonz/) | `.tnz` scene files; `--opentoonz <bin>` or the Flatpak `tcomposer` for renders | scene tools (gated `render`, `--allow-render`) plus RP's `health` / `opentoonz_info`, `inspect_tnz`, `list_scenes_and_levels`, `render_scene`, `create_level_from_frames`, `inspect_palette` |
| [unity](unity/) | `plugins/unity/` editor package, TCP 9769 | live-link; gated `execute_menu_item` (`--allow-menu-exec`) |
| [unreal](unreal/) | `plugins/unreal/` startup script, TCP 9768 | live-link; gated `run_python` (`--allow-run-python`) |
| [inkscape](inkscape/) | Inkscape CLI (`inkscape`) and SVG XML | `health` / `inkscape_info`, `inspect_svg`, `export_svg`, `batch_export_icons`, `query_bounds`, `optimize_plain_svg` |
| [media](media/) | FFmpeg and FFprobe | `health` / `media_info`, `probe_media`, `process_sfx`, `generate_sfx_tone`, `mix_audio`, `convert_to_ogv`, `extract_frames`, `make_contact_sheet` |
| [comfyui](comfyui/) | `comfy-cli` | `health`, `init_node`, `validate_node`, `pack_node`, `init_build`, `validate_build` |
| [colab](colab/) | `google-colab-cli` 0.8.1; online, everything sent leaves this machine ([sign-in and limits](colab/README.md)) | `health`, `list_sessions`, `new_session`, `run_job`, `run_code`, `upload_file`, `download_file` and more |

[claude](claude/) is a separate stdio server (the Claude Code channel bridge), not a creative tool.
Every editor bridge also lists `remember` and `recall`, and takes `--workspace DIR` (or
`CA_MCP_WORKSPACE`).

## Running

```bash
uv sync --offline --directory mcp/ableton
uv run --offline --directory mcp/ableton python src/server.py --port 9770
```

`bin/coding-assistants-mcp <name> [flags]` keeps the Rust bundle's command line and runs
`uv run --project mcp/<name> python mcp/<name>/src/server.py [flags]` in the caller's working
directory (so relative paths keep their meaning; `uv run --directory` would change it). It
accepts the nine editor bridges and inkscape, media, colab and comfyui.
Settings > Creative Tools writes that launcher into workspace configs when no
`coding-assistants-mcp` is on `PATH`, for example:

```json
{"command": "/path/to/Coding-Assistants/mcp/bin/coding-assistants-mcp", "args": ["aseprite", "--workspace", "/path/to/ws"]}
```

Settings > Creative Tools lists all thirteen: the nine editor bridges, then inkscape, media, colab
and comfyui. The last four are headless (transport `subprocess`, no port, no `--allow-*` flag, no
app to detect) and ignore the `--workspace` flag Settings appends. They can also be configured as
below.

## Client configuration

[`mcp_servers.example.json`](mcp_servers.example.json) has one `uv run --directory` entry per
server; replace `/path/to/Coding-Assistants` with your checkout (for example `$(pwd)`).

- **Antigravity:** merge the `mcpServers` entries into `~/.gemini/antigravity/mcp_config.json`
  (or the IDE's MCP Servers > Manage > View raw config).
- **Claude Code:** copy it to `.mcp.json` at the repo root, or register one server with
  `claude mcp add <name> -- uv run --directory /path/to/Coding-Assistants/mcp/<name> python src/server.py`.
- **Claude Desktop:** merge `mcpServers` into `~/.config/Claude/claude_desktop_config.json`.
- **Cursor:** merge it into `.cursor/mcp.json` or `~/.cursor/mcp.json`.
- **Codex CLI:** one table per server in `~/.codex/config.toml`:

```toml
[mcp_servers.inkscape]
command = "uv"
args = ["run", "--directory", "/path/to/Coding-Assistants/mcp/inkscape", "python", "src/server.py"]
```

`uv` must be on `PATH` (each server gets its own `.venv` on first run). Each server's `health`
tool reports what it found and degrades gracefully when an optional binary is missing. To check
that one launches over stdio: `uv run --directory mcp/krita python src/server.py`.

## Remote servers (Settings > External MCP)

Not every server is a local process. **Tripo Studio** (hosted 3D generation, `https://msapi.tripo3d.ai/mcp`,
streamable HTTP, OAuth) is listed in the external catalog as a *remote* entry: enabling it writes the
client's own remote form (`{"type":"http","url"}` in `.mcp.json`, `httpUrl` for Gemini, `type: "remote"` for
opencode, `url = ...` for Codex) and nothing else. No token is written or read; sign in once per agent CLI
(`claude mcp login tripo`, or `/mcp`). The in-app MCP client does not list or call remote servers.
It is off by default because prompts leave the machine and generation spends Tripo credits; a model it makes is
a draft until it has a provenance row and a licence check. Its companion Skill is a separate install
(`~/.claude/skills/tripo-studio-mcp`, from `Tripo-Developer/Tripo-Studio-MCP`).

## Binary discovery

Never hardcode tool versions. The headless servers find binaries with `tool_discovery`
(`bridge/src/data/tool_specs.json`): the newest match of a glob under `~/Downloads/Apps/`
(natural version order, as `.agent/tools/find-tool.sh` does), else `PATH`. An environment
variable in the client's `env` block overrides it:

| Tool | Default discovery | Override |
| --- | --- | --- |
| Blender | `~/Downloads/Apps/blender-*-linux-x64/blender` | `BLENDER_BIN` |
| Krita | `~/Downloads/Apps/krita-*-x86_64.appimage` | `KRITA_BIN` |
| Godot | `~/Downloads/Apps/Godot_v*-stable_linux.x86_64` | `GODOT_BIN` |
| Inkscape | `inkscape` on `PATH` | `INKSCAPE_BIN` |
| FFmpeg, FFprobe | `ffmpeg`, `ffprobe` on `PATH` | `FFMPEG_BIN`, `FFPROBE_BIN` |
| GIMP | `gimp` on `PATH` | `GIMP_BIN` |
| OpenToonz | `flatpak run --command=tcomposer io.github.OpenToonz` | `FLATPAK_BIN` |

## Server contract

- **Layout.** `pyproject.toml`, `README.md`, a flat `src/` with `server.py` as entry point
  (no package directory), and `test/`. Shared helpers live in `bridge/src/` and are imported by
  module name (`from runtime import error_response`): pytest gets them from
  `pythonpath = ["src", "../bridge/src"]` and `src/server.py` puts `src/` and `../bridge/src` on
  `sys.path` itself. Do not name a module after a stdlib or third-party top-level module, or
  after a `bridge/src` module (`memory`, `testing`, `transport`, `runtime`, `tool_discovery`, ...).
- **SDK.** `from mcp.server.fastmcp import FastMCP`, `mcp>=1.2,<2` (2.x removed
  `mcp.server.fastmcp`), `requires-python = ">=3.11"`, run over stdio. Nothing but JSON-RPC goes
  to stdout; log to stderr.
- **Headless tools** return a JSON-serializable dict with `"ok"` and, on failure, `"error"`
  (missing file or binary, non-zero exit, timeout never crash the server). Responses stay under
  about 25 KB. Paths go through `runtime.safe_path`, subprocesses take an argument list and a
  timeout (never `shell=True`), and the local tools make no network call (colab is the online exception).
- **Health.** Every headless server has a `health` (or `<tool>_info`) tool that reports `ok`,
  `server`, the detected `binary`, `version`, `capabilities` and `tools`.
- **Editor bridges** follow the Rust contract below instead of the dict contract.

## Layout of an editor bridge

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
```

`godot` is the merge of the Rust port and Rogue Play's `mcp/godot` (spritesheets, GIMP, headless
checks). RP's tools run inside the server (`link_provider.LocalTool`) and are listed after the
editor tools.

`bridge` is the one shared directory: CA's modules plus Rogue Play's `runtime` and
`tool_discovery` (from RP's `mcp/_common`). See [UPSTREAM.md](UPSTREAM.md) for what came from RP.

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
