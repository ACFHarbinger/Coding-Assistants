# ableton

MCP server for Ableton Live. Port of `crates/mcp/ableton`. Talks to the MIDI Remote Script in `plugins/ableton/`, which opens a localhost line-JSON TCP server inside Live. Not run against a live Ableton instance.

## Run

```bash
uv sync --offline --directory mcp/ableton
uv run --offline --directory mcp/ableton python src/server.py [--port 9770] [--allow-run-lom] [--workspace DIR]
```

- `--port N`: the Remote Script's port (default 9770).
- `--allow-run-lom`: list and allow `run_lom`, which runs Python inside Live.
- `--workspace DIR` or `CA_MCP_WORKSPACE`: absolute workspace for `remember`.

## Tools

| Tool | Description |
| --- | --- |
| `get_song_summary` | Live Set overview: name, tempo (BPM), time signature, playing state, track and scene counts. |
| `list_tracks` | Session tracks as [{ index, name, kind, mute, solo, arm }]. `kind` is midi / audio / group / other. Use `index` with the other track tools. |
| `list_scenes` | Scenes as [{ index, name, clip_count }]. `index` is what `fire_scene` / `fire_clip` expect. |
| `fire_clip` | Launch the clip slot at (track_index, scene_index). Empty armed slots start recording. |
| `fire_scene` | Launch every clip in a scene by index (Session View scene launch). |
| `set_tempo` | Set the Live Set tempo in BPM (20–999). |
| `create_midi_track` | Create a MIDI track at the end of the session. Optional `name`. Returns { index, name }. |
| `set_track_name` | Rename a session track by index. |
| `run_lom` (gated) | Execute a Python snippet inside Live against the LOM. Bindings: `song` (current Live Set), `Live` (the Live module). Returns stdout plus the repr of a `result` variable if set. |
| `remember` | Save a short-term memory scoped to this tool and workspace. Store not wired in yet (lane P5). |
| `recall` | Search this tool's memories. Store not wired in yet (lane P5). |

## Tests

```bash
uv run --offline --directory mcp/ableton pytest
```

`test/test_server.py` replays `test/scenarios.py` against `src/server.py` and
compares with the Rust transcripts in `test/fixtures/rust/` (re-record with
`python3 mcp/_bridge/record_rust.py ableton`). See [../README.md](../README.md)
for what the comparison ignores.
