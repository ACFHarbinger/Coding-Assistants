# Files taken from Rogue Play

`mcp/` follows Rogue Play's MCP server layout (plan Q5) so the two trees can
merge later. Pinned RP commit: `bc8fe2c141b25e55d7570cf352880074c91ecbfc`.

| CA path | RP path | Class | Changes |
| --- | --- | --- | --- |
| `.gitignore` | `mcp/.gitignore` | verbatim | none |
| `<name>/pyproject.toml`, `bridge/pyproject.toml` | `mcp/godot/pyproject.toml` | adapted | Name and description per server; dependencies only `mcp>=1.2,<2` (no Pillow); `pythonpath` is `["src", "../bridge/src"]`. |
| `<name>/src/server.py` (the `sys.path` bootstrap at the top) | `mcp/godot/src/server.py` | adapted | Puts `../bridge/src` on the path instead of `../_common/src`. The rest of each file is a port of the Rust crate, not RP code. |
| `blender/pyproject.toml`, `blender/src/server.py` (bootstrap) | `mcp/godot/pyproject.toml`, `mcp/godot/src/server.py` | adapted | Same changes as the rows above, copied from `ableton/` (lane X2-blender); the rest is a port of `crates/mcp/blender`. |
| `krita/pyproject.toml`, `krita/src/server.py` (the `sys.path` bootstrap) | `mcp/godot/pyproject.toml`, `mcp/godot/src/server.py` | adapted | Same changes as the `<name>` rows above (lane X2-krita); the rest of `krita/` is a port of `crates/mcp/krita`, not RP code. |
| `godot/` | none | not RP code | RP's `mcp/godot` is a different server (spritesheets, GIMP, headless project checks). CA's port of `crates/mcp/godot` (editor-plugin bridge, `bridge`) lives in `mcp/godot`, the same directory name as RP's different server, so one of the two must be renamed when the trees merge. |
| `opentoonz/pyproject.toml` | `mcp/godot/pyproject.toml` | adapted | Lane X2: as the row above, name `opentoonz`. |
| `opentoonz/src/server.py` (the `sys.path` bootstrap at the top) | `mcp/godot/src/server.py` | adapted | Lane X2: as the row above. `src/tnz.py`, `link.py`, `tools.py` and `constants.py` port `crates/mcp/opentoonz` and are not RP code. |
| `bridge/src/runtime.py` | `mcp/_common/src/mcp_common/runtime.py` | verbatim | none; imported as `from runtime import ...` |
| `bridge/src/tool_discovery.py` | `mcp/_common/src/mcp_common/discovery.py` | renamed | content unchanged; renamed because krita and opentoonz have their own `discovery.py` |
| `bridge/src/data/tool_specs.json` | `mcp/_common/src/mcp_common/data/tool_specs.json` | verbatim | none |
| `bridge/test/test_helpers.py` | `mcp/_common/test/test_helpers.py` | adapted | imports by module name; the test for the removed `helpers` re-export module is dropped |

`README.md` here is CA's own text, not a copy. RP has its own
`mcp/README.md` at the pin; when the two trees merge, the two READMEs need
merging by hand.

`bridge/` is one directory for both trees: CA's own modules (stdio server, app link, memory,
serde text, test harness) and the RP shared helpers below, with no file name in common. RP's
`mcp/_common/src/mcp_common/` was flattened the same way in RP's `mcp/bridge/src/`, so when the
trees merge the two directories are a plain union.

The last four table rows are the RP helpers, copied at the pin. Servers that return the Rust bridges' plain-text
results do not use them; the godot server's RP tools do.
