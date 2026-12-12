# blender

MCP server for Blender. It is the merge of two servers:

- the **live-link tools**, a port of `crates/mcp/blender`: a client of the add-on in `plugins/blender/`, which opens a localhost line-JSON TCP server inside Blender (default port 9765). These tools never start Blender or run it in background mode: each `tools/call` connects once, sends `{"op": <tool>, "args": {...}}` and reads `{"ok", "result"|"error"}`. Not run against a live Blender instance.
- the **headless tools**, copied from Rogue Play's `mcp/blender` (inspection, GLB export, previews, scripts, starter scenes). They run inside this process, start their own `blender -b` and never use the add-on.

Rogue Play's `mcp/blender` is superseded by this server when the two repos merge. See [../UPSTREAM.md](../UPSTREAM.md).

## Run

```bash
uv sync --offline --directory mcp/blender
uv run --offline --directory mcp/blender python src/server.py [--port 9765] [--allow-run-python] [--workspace DIR]
```

- `--port N`: the add-on's port (default 9765).
- `--allow-run-python`: list and allow `run_python`, which runs Python inside Blender.
- `--workspace DIR` or `CA_MCP_WORKSPACE`: absolute workspace for `remember`.

## Tools

The list order is: the live-link tools, `run_python` when its flag is given, the headless tools, then `remember` and `recall`. A headless tool is never sent to the add-on, so it works with no Blender open.

| Tool | Description |
| --- | --- |
| `get_scene_summary` | Active scene overview: object count, active object, frame range, render engine, unit system. |
| `list_objects` | Every object in the active scene as { name, type, location }. |
| `create_primitive` | Add a mesh primitive to the active scene and return its object name. `kind` is cube, uv_sphere, cylinder, cone, plane, torus or ico_sphere; optional `location` [x,y,z], `size` and `name`. |
| `delete_object` | Delete an object from the active scene by name. |
| `export_scene` | Export the active scene to a file. Format is inferred from the path extension (.glb/.gltf/.obj/.fbx/.stl). Optional `selection_only`. |
| `render_still` | Render the current frame to an image file at the given absolute path. |
| `run_python` (gated) | Execute a Python snippet inside Blender (full `bpy` access). Returns stdout plus the repr of a `result` variable if the snippet sets one. |
| `health` | Headless tool. Server health, located Blender binary, version, capabilities and tool list (fast `--version` check; optional `probe_engines`). |
| `blender_info` | Headless tool. Full environment report: version, build, EEVEE/Workbench/Cycles availability, Cycles CPU/GPU devices. |
| `inspect_blend` | Headless tool. Inspect a `.blend`: scenes, objects, mesh stats, armatures, materials, actions, cameras, collections. |
| `export_glb` | Headless tool. Export a `.blend` (or convert `.fbx`/`.obj`/`.glb`/`.gltf`) to `.glb`/`.gltf` with Godot-friendly options. |
| `render_preview` | Headless tool. Render a single preview or an N-angle turntable of a model to PNG (`PERSP`/`ORTHO`, transparent background, EEVEE/Cycles/Workbench; Cycles defaults to CPU). |
| `run_blender_script` | Headless tool. Run an inline Python script or `.py` file in background Blender against an optional `.blend`, with timeout, traceback detection and JSON capture. |
| `create_primitive_scene` | Headless tool. Create a starter `.blend` with camera, optional 3-point lighting, a primitive, optional ground and reference image. |
| `remember` | Save a short-term memory scoped to this tool and workspace. Store not wired in yet (lane M2). |
| `recall` | Search this tool's memories. Store not wired in yet (lane M2). |

For the live-link tools the bridge checks no argument against its schema (Rust did not either):
every call is forwarded as received and the add-on answers. Add-on errors
come back as text with `isError: true`. The headless tools check their arguments as FastMCP does;
a tool reports its own failures in the result (`{"ok": false, "error": ...}`), and a tool error
(`isError`) means bad arguments or an exception, with the message only.

All headless tools are always on, as in Rogue Play; there is no flag for them. `run_blender_script`
runs model-written Python in a background Blender. The binary is found as in Rogue Play: `BLENDER_BIN`,
then the latest `~/Downloads/Apps/blender-*-linux-x64/blender`, then `blender` on `PATH`.

## Headless-tool code

| File | From Rogue Play's `mcp/blender/src/` |
| --- | --- |
| `project_server.py` | `server.py`: the FastMCP tool definitions. Never run; `local_tools.py` reads its tool list for the input schemas and calls its tools. |
| `operations.py`, `runner.py`, `scripts/`, `data/constants.json` | same names; scripts and constants are found relative to the module |

Renames and import fixes only; see [../UPSTREAM.md](../UPSTREAM.md). `health` and `blender_info` report Rogue Play's tool names and capabilities (the headless tools), not the live-link tools. Pillow is not needed.

## Tests

```bash
uv run --offline --directory mcp/blender pytest
```

`test/test_project_tools.py` (Rogue Play's suite) and `test/test_local_tools.py` (the merged server, with a fake `blender` script) never start Blender. Rogue Play's three live smoke tests start a real headless Blender and run only with `CA_BLENDER_LIVE=1` (Rogue Play ran them whenever a binary was found).

`test/test_server.py` replays `test/scenarios.py` against `src/server.py` and
compares with the Rust transcripts in `test/fixtures/rust/` (recorded before lane R2
deleted the Rust bridge). The recorded `tools/list` replies no longer equal ours, so the
replay removes the headless tools from each reply first and the rest must equal the
recording. `test_tool_names_match_the_rust_list_then_the_local_tools` pins the order. See [../README.md](../README.md)
for what the comparison ignores. Besides the scenarios every TCP-plugin
bridge has, four are Blender's own: `calls_error` (add-on error text per tool),
`calls_unchecked_arguments`, `run_python_allowed` and `gate_flag_before_port`.
The file also ports the six unit tests of the Rust crate (each names its
source test) against a fake link.

## Known differences from Rust

- Memory: see [../README.md](../README.md#known-differences-from-rust).
  `remember` and `recall` check their arguments but then fail until lane M2
  wires the store.
- No difference in the six app tools, the gate, `--port`, `--workspace` and
  the unknown-argument warning.
