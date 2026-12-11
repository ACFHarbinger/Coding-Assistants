# aseprite

MCP server for Aseprite. Port of `crates/mcp/aseprite`. Aseprite has no live session: each call runs `aseprite -b --script plugins/aseprite/dispatch.lua` with the arguments as `--script-param key=value` and reads the JSON line it prints. Every tool works on a sprite file path.

## Run

```bash
uv sync --offline --directory mcp/aseprite
uv run --offline --directory mcp/aseprite python src/server.py [--aseprite BIN] [--script dispatch.lua] [--allow-apply-script] [--workspace DIR]
```

- `--aseprite BIN`: the Aseprite binary (default `aseprite` on PATH).
- `--script FILE`: the dispatch script (default: this checkout's `plugins/aseprite/dispatch.lua`).
- `--allow-apply-script`: list and allow `apply_script`, which runs arbitrary Lua.
- A run is stopped after 600 s.
- `--workspace DIR` or `CA_MCP_WORKSPACE`: absolute workspace for `remember`.

## Tools

| Tool | Description |
| --- | --- |
| `sprite_info` | Read a sprite file's dimensions, color mode, frame count, layer count, and palette size. |
| `list_layers` | Layer names of a sprite file, bottom to top, with visibility. |
| `export` | Save a sprite to another path/format. Extension of `out` picks the format (.png, .gif, .jpg, .aseprite, ...). For animated GIF/APNG the whole timeline is written. |
| `resize` | Resize a sprite to width x height (px) and save to `out` (or overwrite `path` if omitted). |
| `export_spritesheet` | Pack every frame of a sprite into a single sheet image at `out`, plus a JSON metadata file alongside it. |
| `get_palette` | The sprite's palette as an array of #RRGGBBAA strings. |
| `apply_script` (gated) | Run an arbitrary Aseprite Lua snippet with the sprite open as `spr` (a Sprite). Set `result` to return a string. Saves the sprite afterwards unless the snippet sets `no_save = true`. |
| `remember` | Save a short-term memory scoped to this tool and workspace. Store not wired in yet (lane P5). |
| `recall` | Search this tool's memories. Store not wired in yet (lane P5). |

## Tests

```bash
uv run --offline --directory mcp/aseprite pytest
```

`test/test_server.py` replays `test/scenarios.py` against `src/server.py` and
compares with the Rust transcripts in `test/fixtures/rust/` (re-record with
`python3 mcp/_bridge/record_rust.py aseprite`). See [../README.md](../README.md)
for what the comparison ignores.
