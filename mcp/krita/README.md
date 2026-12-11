# krita

MCP server for Krita. Port of `crates/mcp/krita`. Talks to the PyKrita plugin in `plugins/krita/`, which opens a localhost line-JSON TCP server inside Krita. Not run against a live Krita instance.

## Run

```bash
uv sync --offline --directory mcp/krita
uv run --offline --directory mcp/krita python src/server.py [--port 9766] [--allow-run-python] [--workspace DIR]
```

- `--port N`: the plugin's port (default 9766).
- `--allow-run-python`: list and allow `run_python`, which runs Python inside Krita.
- `--workspace DIR` or `CA_MCP_WORKSPACE`: absolute workspace for `remember`.

The server checks no tool arguments itself; the plugin does. Every call opens one connection, sends `{"args":…,"op":<tool>}` and reads one reply line.

## Tools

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
| `remember` | Save a short-term memory scoped to this tool and workspace. Store not wired in yet (lane M2). |
| `recall` | Search this tool's memories. Store not wired in yet (lane M2). |

## Tests

```bash
uv run --offline --directory mcp/krita pytest
```

`test/test_server.py` replays `test/scenarios.py` against `src/server.py` and
compares with the Rust transcripts in `test/fixtures/rust/`. It also ports the
four Rust unit tests of `crates/mcp/krita` against a fake link. See
[../README.md](../README.md) for what the comparison ignores.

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
shared one in `mcp_bridge.link_provider`, the same as ableton, unity and
unreal. `remember` and `recall` stay on the bridge's `UnavailableBackend`
until lane M2 wires the hub memory.

`plugins/krita/README.md` still says the MCP half has no Python port, and
`mcp/bin/coding-assistants-mcp` and `mcp/README.md` still list krita as not
ported; the integrator updates those.
