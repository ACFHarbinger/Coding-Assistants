# unity

MCP server for Unity editor. Port of `crates/mcp/unity`. Needs `plugins/unity/Editor/` in the project so the editor opens a localhost line-JSON TCP server. Unity has no C# eval; the gated tool runs a menu item, not code.

## Run

```bash
uv sync --offline --directory mcp/unity
uv run --offline --directory mcp/unity python src/server.py [--port 9769] [--allow-menu-exec] [--workspace DIR]
```

- `--port N`: the editor bridge's port (default 9769).
- `--allow-menu-exec`: list and allow `execute_menu_item`.
- `--workspace DIR` or `CA_MCP_WORKSPACE`: absolute workspace for `remember`.

## Tools

| Tool | Description |
| --- | --- |
| `get_editor_summary` | Unity version, active scene name/path, root GameObject count, and play-mode state. |
| `list_gameobjects` | The active scene hierarchy as [{ name, path, active, components }]. `path` (e.g. "Player/Weapon") is what the other tools expect. |
| `create_gameobject` | Create a GameObject in the active scene. `primitive` (Cube/Sphere/Capsule/Cylinder/Plane/Quad) creates a primitive; otherwise an empty GameObject. Returns its path. |
| `delete_gameobject` | Destroy a GameObject (and its children) by path. |
| `set_transform` | Set a GameObject's local transform by path. Any of position / rotation (euler degrees) / scale as [x,y,z]. |
| `add_component` | Add a component to a GameObject by type name (e.g. "Rigidbody", "BoxCollider", "Light"). |
| `list_assets` | Asset paths under a project folder (e.g. "Assets/Prefabs"), via AssetDatabase. |
| `save_scene` | Save the active scene. |
| `execute_menu_item` (gated) | Run an editor menu command by its full path, e.g. "GameObject/Align With View" or "Assets/Refresh". Returns whether Unity found the item. |
| `remember` | Save a short-term memory scoped to this tool and workspace. Store not wired in yet (lane P5). |
| `recall` | Search this tool's memories. Store not wired in yet (lane P5). |

## Tests

```bash
uv run --offline --directory mcp/unity pytest
```

`test/test_server.py` replays `test/scenarios.py` against `src/server.py` and
compares with the Rust transcripts in `test/fixtures/rust/` (re-record with
`python3 mcp/_bridge/record_rust.py unity`). See [../README.md](../README.md)
for what the comparison ignores.
