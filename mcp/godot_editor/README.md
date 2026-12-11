# godot (godot_editor/)

MCP server for the Godot 4 editor. Port of `crates/mcp/godot_editor`. Talks to the editor plugin in `plugins/godot/addons/coding_assistants_bridge/`, an `EditorPlugin` that opens a localhost line-JSON TCP server inside the editor. This is the only way the Rust crate reached Godot: there is no headless `godot` CLI path, and the server never starts Godot itself. Not run against a live Godot editor.

Not to be confused with Rogue Play's `mcp/godot_editor`, which is a different server (spritesheets, GIMP conversion, headless project checks). See [../UPSTREAM.md](../UPSTREAM.md).

## Run

```bash
uv sync --offline --directory mcp/godot_editor
uv run --offline --directory mcp/godot_editor python src/server.py [--port 9767] [--allow-run-script] [--workspace DIR]
```

- `--port N`: the editor plugin's port (default 9767).
- `--allow-run-script`: list and allow `run_gdscript`, which runs GDScript inside the editor.
- `--workspace DIR` or `CA_MCP_WORKSPACE`: absolute workspace for `remember`.

Each `tools/call` opens one connection to `127.0.0.1:<port>`, sends `{"op": <tool>, "args": <arguments>}` and reads one reply line. The bridge checks no arguments; the plugin does.

## Tools

| Tool | Description |
| --- | --- |
| `get_scene_summary` | Currently edited scene: its res:// path, root node name/type, and total node count. |
| `list_nodes` | The edited scene tree as [{ name, type, path }], depth-first. `path` is relative to the scene root and is what add_node/delete_node/set_node_property expect. `max_depth` (default 6). |
| `add_node` | Instance a built-in node class (`class_name`) and add it under `parent` (a node path, or empty for the scene root). The new node's owner is set so it saves with the scene. Returns its path. Optional `name`. |
| `delete_node` | Remove a node (and its children) from the edited scene by `path`. |
| `set_node_property` | Set one `property` on a node by `path`. `value` is JSON; Vector2/Vector3/Color accept a [number,...] array. |
| `save_scene` | Save the currently edited scene to its file. |
| `open_scene` | Open a scene file in the editor and make it the edited scene (`path`: res:// path to a .tscn/.scn). |
| `list_project_scenes` | Every .tscn / .scn file in the project, as res:// paths. |
| `run_gdscript` (gated) | Run a GDScript snippet in the editor. The plugin wraps it in a temporary `@tool` script's `_run()`; set a `result` local to return a repr. Returns stdout + result. |
| `remember` | Save a short-term memory scoped to this tool and workspace. Store not wired in yet (lane M2). |
| `recall` | Search this tool's memories. Store not wired in yet (lane M2). |

## Tests

```bash
uv run --offline --directory mcp/godot_editor pytest
```

`test/test_server.py` replays `test/scenarios.py` against `src/server.py` and
compares with the Rust transcripts in `test/fixtures/rust/` (recorded from the
Rust bundle binary before lane R2 deleted the crate, against a fake plugin on
127.0.0.1 port 0 with scratch HOME and CA_HOME, inside a loopback-only
network namespace). The scenarios are the shared set from
`mcp_bridge.link_scenarios` plus godot ones: an error reply for every tool,
`set_node_property` with every JSON value shape, arguments the bridge does not
check, structured results, the gated tool with and without its flag, and
argument-line cases (`--port` out of range or missing, flag look-alikes,
another server's gate flag). See [../README.md](../README.md) for what the
comparison ignores.

## Known differences from Rust

None beyond those in [../README.md](../README.md#known-differences-from-rust):
`remember` and `recall` check their arguments as Rust does and then answer
`could not remember: memory store unavailable: …` until lane M2 wires the hub
store. The tool list, argument line, plugin lines, results and error text match
the recordings.
