# godot (godot/)

MCP server for Godot 4. It is the merge of two servers:

- the **editor tools**, a port of `crates/mcp/godot`: a client of the editor plugin in `plugins/godot/addons/coding_assistants_bridge/`, an `EditorPlugin` that opens a localhost line-JSON TCP server inside the editor. Not run against a live Godot editor.
- the **project tools**, copied from Rogue Play's `mcp/godot` (spritesheets, GIMP conversion, project inspection, headless checks). They run inside this process and never use the plugin.

Rogue Play's `mcp/godot` is superseded by this server when the two repos merge. See [../UPSTREAM.md](../UPSTREAM.md).

## Run

```bash
uv sync --offline --directory mcp/godot
uv run --offline --directory mcp/godot python src/server.py [--port 9767] [--allow-run-script] [--workspace DIR]
```

- `--port N`: the editor plugin's port (default 9767).
- `--allow-run-script`: list and allow `run_gdscript`, which runs GDScript inside the editor.
- `--workspace DIR` or `CA_MCP_WORKSPACE`: absolute workspace for `remember`.

Pillow (`pillow>=10.0`) is a dependency of the project tools. Each editor-tool `tools/call` opens one connection to `127.0.0.1:<port>`, sends `{"op": <tool>, "args": <arguments>}` and reads one reply line. The bridge checks no arguments of the editor tools; the plugin does.

## Tools

The list order is: the editor tools, `run_gdscript` when its flag is given, the project tools, then `remember` and `recall`. A project tool is never sent to the plugin, so it works with no editor running.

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
| `health` | Project tool. Server health, discovered local binaries (Godot, GIMP, ImageMagick, Pillow) and capabilities. |
| `toolchain_info` | Project tool. Locate the Godot binary, GIMP binary, Pillow and ImageMagick, with versions. |
| `pack_spritesheet` | Project tool. Pack PNG frames into a uniform-grid or tight spritesheet PNG plus JSON metadata (Godot SpriteFrames-friendly); optional padding, extrusion, alpha trim, power-of-two size. |
| `slice_spritesheet` | Project tool. Slice a spritesheet PNG into frame PNGs by metadata JSON, `columns` x `rows`, or `tile_width` x `tile_height`. |
| `analyze_sprite` | Project tool. Dimensions, alpha bounding box, power-of-two and alignment checks, colour count, dominant colours, pivot suggestions. |
| `gimp_convert` | Project tool. Runs headless GIMP to convert or export (`.xcf` to `.png` and back; optional resize and flatten). |
| `godot_inspect_project` | Project tool. Reads `project.godot`, `.tscn` and `.tres` files in Python and reports broken `res://` references. |
| `godot_headless_check` | Project tool. Runs `godot --headless --check-only` (never `--import`) and reports changed `.import` files. |
| `remember` | Save a short-term memory scoped to this tool and workspace. Store not wired in yet (lane M2). |
| `recall` | Search this tool's memories. Store not wired in yet (lane M2). |

Both process-running project tools (`gimp_convert`, `godot_headless_check`) are always on, as in Rogue Play; there is no flag for them. Binaries are found as in Rogue Play: `GODOT_BIN` / `GODOT`, then `~/Downloads/Apps/Godot_v*-stable_linux.x86_64`, then `godot4` / `godot` on `PATH`; `GIMP_BIN` / `GIMP`, then `gimp`. A project tool reports its own failures in the result (`{"ok": false, "error": ...}`); a tool error (`isError`) means bad arguments or an exception, with the message only.

## Project-tool code

| File | From Rogue Play's `mcp/godot/src/` |
| --- | --- |
| `project_server.py` | `server.py`: the FastMCP tool definitions. Never run; `local_tools.py` reads its tool list for the input schemas and calls its tools. |
| `project_constants.py` | `constants.py` |
| `godot_project.py` | `godot.py` |
| `analysis.py`, `gimp.py`, `spritesheet.py`, `toolchain.py`, `scripts/` | same names |

Renames and import fixes only; see [../UPSTREAM.md](../UPSTREAM.md). `health` and `toolchain_info` still report Rogue Play's tool names and capabilities (the project tools), not the editor tools.

## Tests

```bash
uv run --offline --directory mcp/godot pytest
```

`test/test_server.py` replays `test/scenarios.py` against `src/server.py` and
compares with the Rust transcripts in `test/fixtures/rust/` (recorded from the
Rust bundle binary before lane R2 deleted the crate, against a fake plugin on
127.0.0.1 port 0 with scratch HOME and CA_HOME, inside a loopback-only
network namespace). The scenarios are the shared set from
`link_scenarios` plus godot ones: an error reply for every tool,
`set_node_property` with every JSON value shape, arguments the bridge does not
check, structured results, the gated tool with and without its flag, and
argument-line cases (`--port` out of range or missing, flag look-alikes,
another server's gate flag). See [../README.md](../README.md) for what the
comparison ignores. The recorded `tools/list` replies no longer equal ours, so the
replay removes the project tools from each reply first and the rest must equal the
recording. `test_tool_names_match_the_rust_list_then_the_local_tools` pins the order.

`test/test_local_tools.py` covers the project tools inside the server: their schemas,
that a call is not sent to the plugin and an editor call still is, error text, and a
stdio round trip. `test/test_project_tools.py` is Rogue Play's 14 tests (fixtures in
`test/fixtures/project/`). Two of them run a real Godot or GIMP and are skipped unless
`CA_MCP_GODOT_LIVE=1`; the health test uses fake binaries on a temp `PATH`.

## Known differences from Rust

The editor tools have none beyond those in [../README.md](../README.md#known-differences-from-rust):
`remember` and `recall` check their arguments as Rust does and then answer
`could not remember: memory store unavailable: …` until lane M2 wires the hub
store. The tool list, argument line, plugin lines, results and error text match
the recordings.
