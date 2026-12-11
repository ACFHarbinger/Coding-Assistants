# blender

MCP server for Blender. Port of `crates/mcp/blender`. Talks to the add-on in `plugins/blender/`, which opens a localhost line-JSON TCP server inside Blender (default port 9765). The bridge never starts Blender or runs it in background mode: it connects once per `tools/call`, sends `{"op": <tool>, "args": {...}}` and reads `{"ok", "result"|"error"}`. Not run against a live Blender instance.

## Run

```bash
uv sync --offline --directory mcp/blender
uv run --offline --directory mcp/blender python src/server.py [--port 9765] [--allow-run-python] [--workspace DIR]
```

- `--port N`: the add-on's port (default 9765).
- `--allow-run-python`: list and allow `run_python`, which runs Python inside Blender.
- `--workspace DIR` or `CA_MCP_WORKSPACE`: absolute workspace for `remember`.

## Tools

| Tool | Description |
| --- | --- |
| `get_scene_summary` | Active scene overview: object count, active object, frame range, render engine, unit system. |
| `list_objects` | Every object in the active scene as { name, type, location }. |
| `create_primitive` | Add a mesh primitive to the active scene and return its object name. `kind` is cube, uv_sphere, cylinder, cone, plane, torus or ico_sphere; optional `location` [x,y,z], `size` and `name`. |
| `delete_object` | Delete an object from the active scene by name. |
| `export_scene` | Export the active scene to a file. Format is inferred from the path extension (.glb/.gltf/.obj/.fbx/.stl). Optional `selection_only`. |
| `render_still` | Render the current frame to an image file at the given absolute path. |
| `run_python` (gated) | Execute a Python snippet inside Blender (full `bpy` access). Returns stdout plus the repr of a `result` variable if the snippet sets one. |
| `remember` | Save a short-term memory scoped to this tool and workspace. Store not wired in yet (lane M2). |
| `recall` | Search this tool's memories. Store not wired in yet (lane M2). |

The bridge checks no tool argument against its schema (Rust did not either):
every call is forwarded as received and the add-on answers. Add-on errors
come back as text with `isError: true`.

## Tests

```bash
uv run --offline --directory mcp/blender pytest
```

`test/test_server.py` replays `test/scenarios.py` against `src/server.py` and
compares with the Rust transcripts in `test/fixtures/rust/` (recorded before lane R2
deleted the Rust bridge). See [../README.md](../README.md)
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
