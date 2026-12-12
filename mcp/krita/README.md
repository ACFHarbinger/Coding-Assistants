# krita

MCP server for Krita. It is the merge of two servers:

- the **live-link tools**, a port of `crates/mcp/krita`: a client of the PyKrita plugin in `plugins/krita/`, which opens a localhost line-JSON TCP server inside Krita. Not run against a live Krita instance.
- the **headless tools**, copied from Rogue Play's `mcp/krita` (Krita CLI export, `.kra` archive inspection and assembly, preset listing). They run inside this process and never use the plugin.

Rogue Play's `mcp/krita` is superseded by this server when the two repos merge. See [../UPSTREAM.md](../UPSTREAM.md).

## Run

```bash
uv sync --offline --directory mcp/krita
uv run --offline --directory mcp/krita python src/server.py [--port 9766] [--allow-run-python] [--workspace DIR]
```

- `--port N`: the plugin's port (default 9766).
- `--allow-run-python`: list and allow `run_python`, which runs Python inside Krita.
- `--workspace DIR` or `CA_MCP_WORKSPACE`: absolute workspace for `remember`.

Pillow (`pillow>=10.0`) is a dependency of the headless tools. The server checks no live-link tool arguments itself; the plugin does. Every call opens one connection, sends `{"args":…,"op":<tool>}` and reads one reply line.

## Tools

The list order is: the live-link tools, `run_python` when its flag is given, the headless tools, then `remember` and `recall`. A headless tool is never sent to the plugin, so it works with no Krita running.

| Tool | Description |
| --- | --- |
| `get_document_summary` | Active document overview: name, width, height (px), color model/depth, resolution, layer count. |
| `list_layers` | Top-level layers of the active document as { name, type, visible, opacity }. |
| `create_document` | Create a new document and make it active. Returns its name. `width` and `height` required; optional `name`, `color_model` (RGBA / GRAYA / CMYKA, default RGBA) and `resolution` (DPI, default 300). |
| `create_paint_layer` | Add a paint layer to the active document above the active node. Returns its name. Optional `name`. |
| `set_layer_visible` | Show or hide a layer by name, then refresh the projection. |
| `set_layer_opacity` | Set a layer's opacity (0-100) by name. |
| `export_document` | Flatten-export the active document to an image file. Format is inferred from the path extension (.png/.jpg/.webp/.tiff/.kra). `path` is absolute. |
| `run_python` (gated) | Execute a Python snippet inside Krita (full `krita` scripting API). Returns stdout plus the repr of a `result` variable if set. |
| `health` | Headless tool. Server health, discovered Krita binary and version, resource dir, capabilities. |
| `krita_info` | Headless tool. Same payload as `health`. |
| `inspect_kra` | Headless tool. Parses a `.kra` archive in Python (`maindoc.xml`, `documentinfo.xml`, recursive layer tree, animation metadata). |
| `extract_kra_merged` | Headless tool. Extracts `mergedimage.png` from a `.kra` zip, or exports through the Krita CLI (`prefer_cli`). |
| `export_image` | Headless tool. Runs the Krita CLI (`--nosplash --export --export-filename`) between `.kra`, `.png`, `.jpg`, `.psd`, `.webp`, `.tif`, `.bmp`, `.ora`, `.exr`, `.pdf`. |
| `create_kra_from_layers` | Headless tool. Assembles a multi-layer `.kra` (VERSION 2 tiles, `mergedimage.png`, `preview.png`) from PNG layers in Python. |
| `list_krita_presets` | Headless tool. Lists brush presets, brushes, palettes, templates and bundles from the resource dir and `resourcecache.sqlite`. |
| `batch_export` | Headless tool. Exports the `.kra` (or glob-matched) files of a directory, optionally by extracting the merged PNG instead of starting Krita. |
| `remember` | Save a short-term memory scoped to this tool and workspace. Store not wired in yet (lane M2). |
| `recall` | Search this tool's memories. Store not wired in yet (lane M2). |

The process-running headless tools (`export_image`, `extract_kra_merged` with `prefer_cli`, `batch_export`, `health`'s `--version` probe) are always on, as in Rogue Play; there is no flag for them. The Krita binary is found as in Rogue Play: `KRITA_BIN`, then the newest `~/Downloads/Apps/krita-*-x86_64.appimage`, then `krita` on `PATH`; user resources from `KRITA_RESOURCE_DIR`, `$XDG_DATA_HOME/krita` or `~/.local/share/krita`. The write tools refuse `*-locked.*` files unless `allow_overwrite_locked` is true. A headless tool reports its own failures in the result (`{"ok": false, "error": ...}`); a tool error (`isError`) means bad arguments or an exception, with the message only.

## Headless-tool code

| File | From Rogue Play's `mcp/krita/src/` |
| --- | --- |
| `project_server.py` | `server.py`: the FastMCP tool definitions. `local_tools.py` reads its tool list for the input schemas and calls its tools. Running it alone gives Rogue Play's standalone server. |
| `project_constants.py` | `constants.py` |
| `discovery.py`, `export.py`, `kra_builder.py`, `kra_xml.py`, `presets.py`, `templates/`, `queries/` | same names |

Renames and import fixes only; see [../UPSTREAM.md](../UPSTREAM.md).

## Tests

```bash
uv run --offline --directory mcp/krita pytest
```

`test/test_server.py` replays `test/scenarios.py` against `src/server.py` and
compares with the Rust transcripts in `test/fixtures/rust/`. It also ports the
four Rust unit tests of `crates/mcp/krita` against a fake link. The recorded
`tools/list` replies no longer equal ours, so the replay removes the headless tools from
each reply first and the rest must equal the recording;
`test_tool_names_match_the_rust_list_then_the_local_tools` pins the order. See
[../README.md](../README.md) for what the comparison ignores.

`test/test_local_tools.py` covers the headless tools inside the server: their schemas,
that a call is not sent to the plugin and a live-link call still is, error text, a fake
`krita` on a temp `PATH`, and a stdio round trip. `test/test_project_tools.py` is Rogue
Play's 12 tests (fixtures in `test/fixtures/project/`). The one that runs a real Krita is
skipped unless `CA_MCP_KRITA_LIVE=1`, and then skipped again, with the reason, when the
binary cannot run (an AppImage that cannot mount reports "no suitable fusermount binary").

The transcripts were recorded from the Rust `coding-assistants-mcp krita`
binary built before lane R2 (last tree `fd1d01ee`), inside a network
namespace with only loopback up, a fake plugin on 127.0.0.1 port 0, and a
scratch HOME and `CA_HOME`. The recorder was not kept. Besides the standard
link scenarios they cover `calls_plugin_error` (an error reply for each tool),
`export_forwards_path`, `arguments_unchecked` (wrong types and enum values
reach the plugin untouched), `run_python_allowed`, `run_python_refused` (the
tool is unknown, -32601, and the plugin is not contacted) and `argv_flags` /
`argv_port_forms` (repeated flags, unknown flags, bad `--port` values).
No scenario uses the default port 9766.

## Known differences from Rust

See [../README.md](../README.md). Nothing Krita-specific: the provider is the
shared one in `link_provider`, the same as ableton, unity and
unreal. `remember` and `recall` stay on the bridge's `UnavailableBackend`
until lane M2 wires the hub memory.

`plugins/krita/README.md` still says the MCP half has no Python port, and
`mcp/bin/coding-assistants-mcp` and `mcp/README.md` still list krita as not
ported; the integrator updates those.
