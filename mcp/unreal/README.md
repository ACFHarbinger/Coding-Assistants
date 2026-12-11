# unreal

MCP server for Unreal Engine 5 editor. Port of `crates/mcp/unreal`. Needs the Python Editor Script Plugin and `plugins/unreal/` in `Content/Python/`, which opens a localhost line-JSON TCP server in the editor.

## Run

```bash
uv sync --offline --directory mcp/unreal
uv run --offline --directory mcp/unreal python src/server.py [--port 9768] [--allow-run-python] [--workspace DIR]
```

- `--port N`: the startup script's port (default 9768).
- `--allow-run-python`: list and allow `run_python`, which runs Python in the editor.
- `--workspace DIR` or `CA_MCP_WORKSPACE`: absolute workspace for `remember`.

## Tools

| Tool | Description |
| --- | --- |
| `get_editor_summary` | Project name, engine version, current level path, and actor count. |
| `list_actors` | Actors in the current level as [{ label, class, location }]. |
| `spawn_actor` | Spawn an actor from a class (a built-in name like "StaticMeshActor" / "PointLight", or a /Game/... blueprint class path) at a world location. Returns its label. |
| `destroy_actor` | Destroy an actor in the current level by label. |
| `set_actor_transform` | Set an actor's transform by label. Any of location / rotation (pitch,yaw,roll degrees) / scale as [x,y,z]. |
| `list_assets` | Asset paths directly under a content directory (e.g. "/Game/Maps"). |
| `save_level` | Save the current level. |
| `run_python` (gated) | Execute a Python snippet in the editor (full `unreal` module). Returns stdout plus repr of a `result` variable if set. |
| `remember` | Save a short-term memory scoped to this tool and workspace. Store not wired in yet (lane P5). |
| `recall` | Search this tool's memories. Store not wired in yet (lane P5). |

## Tests

```bash
uv run --offline --directory mcp/unreal pytest
```

`test/test_server.py` replays `test/scenarios.py` against `src/server.py` and
compares with the Rust transcripts in `test/fixtures/rust/` (re-record with
`python3 mcp/_bridge/record_rust.py unreal`). See [../README.md](../README.md)
for what the comparison ignores.
