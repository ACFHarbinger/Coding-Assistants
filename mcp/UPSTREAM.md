# Files taken from Rogue Play

`mcp/` follows Rogue Play's MCP server layout (plan Q5) so the two trees can
merge later. Pinned RP commit: `bc8fe2c141b25e55d7570cf352880074c91ecbfc`.

| CA path | RP path | Class | Changes |
| --- | --- | --- | --- |
| `.gitignore` | `mcp/.gitignore` | verbatim | none |
| `<name>/pyproject.toml`, `_bridge/pyproject.toml` | `mcp/godot/pyproject.toml` | adapted | Name and description per server; dependencies only `mcp>=1.2,<2` (no Pillow); `pythonpath` is `["src", "../_bridge/src"]`. |
| `<name>/src/server.py` (the `sys.path` bootstrap at the top) | `mcp/godot/src/server.py` | adapted | Puts `../_bridge/src` on the path instead of `../_common/src`. The rest of each file is a port of the Rust crate, not RP code. |
| `blender/pyproject.toml`, `blender/src/server.py` (bootstrap) | `mcp/godot/pyproject.toml`, `mcp/godot/src/server.py` | adapted | Same changes as the rows above, copied from `ableton/` (lane X2-blender); the rest is a port of `crates/mcp/blender`. |
| `krita/pyproject.toml`, `krita/src/server.py` (the `sys.path` bootstrap) | `mcp/godot/pyproject.toml`, `mcp/godot/src/server.py` | adapted | Same changes as the `<name>` rows above (lane X2-krita); the rest of `krita/` is a port of `crates/mcp/krita`, not RP code. |
| `godot/pyproject.toml`, `godot/src/server.py`, `godot/src/constants.py` | `mcp/godot/{pyproject.toml,src/server.py,src/constants.py}` | name clash only | No content taken. RP's `mcp/godot` is a different server (spritesheets, GIMP, headless project checks; Pillow; `_common`), CA's is the port of `crates/mcp/godot` (editor-plugin bridge, `_bridge`). The two share a path, and these three files conflict when the trees merge. One of them needs another directory name, or the two become one server. |
| `opentoonz/pyproject.toml` | `mcp/godot/pyproject.toml` | adapted | Lane X2: as the row above, name `opentoonz`. |
| `opentoonz/src/server.py` (the `sys.path` bootstrap at the top) | `mcp/godot/src/server.py` | adapted | Lane X2: as the row above. `src/tnz.py`, `link.py`, `tools.py` and `constants.py` port `crates/mcp/opentoonz` and are not RP code. |

`README.md` here is CA's own text, not a copy. RP has its own
`mcp/README.md` at the pin; when the two trees merge, the two READMEs need
merging by hand.

Not copied: `mcp/_common/` (binary discovery, `safe_path`, `run_subprocess`,
`ok_response`). These servers return the Rust bridges' plain-text results
and error strings, which those helpers would change, and none of them
discovers a local binary.
