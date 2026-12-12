# Files taken from Rogue Play

`mcp/` follows Rogue Play's MCP server layout (plan Q5) so the two trees can
share one implementation. Pinned RP commit: `3f5c24db3c3fdcdf866b19837a9f73037ed10fc3`. The union import
(rows marked "import" below) took the servers RP added since from RP's
`f9e43f93a842833d3ec10ff300416dbd6ec6ca5a` (RP tag `ca-import-pin`; its branch was merged into RP main as rebased copies and deleted).

| CA path | RP path | Class | Changes |
| --- | --- | --- | --- |
| `.gitignore` | `mcp/.gitignore` | verbatim | none |
| `<name>/pyproject.toml`, `bridge/pyproject.toml` | `mcp/godot/pyproject.toml` | adapted | Name and description per server; dependencies only `mcp>=1.2,<2` (no Pillow); `pythonpath` is `["src", "../bridge/src"]`. |
| `<name>/src/server.py` (the `sys.path` bootstrap at the top) | `mcp/godot/src/server.py` | adapted | Puts `../bridge/src` on the path instead of `../_common/src`. The rest of each file is a port of the Rust crate, not RP code. |
| `blender/pyproject.toml`, `blender/src/server.py` (bootstrap) | `mcp/godot/pyproject.toml`, `mcp/godot/src/server.py` | adapted | Same changes as the rows above, copied from `ableton/` (lane X2-blender); the rest is a port of `crates/mcp/blender`. |
| `krita/pyproject.toml`, `krita/src/server.py` (the `sys.path` bootstrap) | `mcp/godot/pyproject.toml`, `mcp/godot/src/server.py` | adapted | Same changes as the `<name>` rows above (lane X2-krita); the rest of `krita/` is a port of `crates/mcp/krita`, not RP code. |
| `godot/` (editor tools) | none | not RP code | CA's port of `crates/mcp/godot` (editor-plugin bridge via `bridge`). `godot/` is the merge of this server and RP's `mcp/godot`: RP's tools are copied from RP's `mcp/godot` at the pin (rows below), and when the trees merge RP's directory is deleted in favour of this one. |
| `godot/pyproject.toml` | `mcp/godot/pyproject.toml` | adapted | Rows above, plus `pillow>=10.0` (RP's dependency) for the copied tools. |
| `godot/src/analysis.py`, `gimp.py`, `scripts/gimp2_convert.scm`, `scripts/gimp3_convert.py` | `mcp/godot/src/` (same names) | verbatim | none |
| `godot/src/spritesheet.py`, `toolchain.py` | `mcp/godot/src/` (same names) | adapted | `from constants import` is `from project_constants import` (CA has its own `constants.py`). |
| `godot/src/godot_project.py` | `mcp/godot/src/godot.py` | adapted | Renamed (RP's `godot` is not a good module name beside `server`); `from constants import` is `from project_constants import`. |
| `godot/src/project_constants.py` | `mcp/godot/src/constants.py` | verbatim | Renamed only. Its `TOOL_NAMES` and `CAPABILITIES` are RP's: `health` reports the project tools. |
| `godot/src/project_server.py` | `mcp/godot/src/server.py` | adapted | Renamed; imports follow the two renames; the `sys.path` bootstrap, `main()` and the `__main__` block are removed. Never run: `local_tools.py` reads its FastMCP tool list for the schemas and calls its tools. |
| `godot/test/test_project_tools.py` | `mcp/godot/test/test_server.py` | adapted | Same 14 tests. Imports use the renamed modules, fixtures path is `fixtures/project/`, the health test uses fake binaries on a temp `PATH` (RP's runs the real ones), and the two live tests need `CA_MCP_GODOT_LIVE=1` (RP's run whenever Godot or GIMP is installed). |
| `godot/test/fixtures/project/` | `mcp/godot/test/fixtures/` (`live_proj`, `mini_game`) | verbatim | none |
| `bridge/src/link_provider.py` (`LocalTool`, `local_tools`) | none | not RP code | Lets a link server carry in-process tools; used by `godot`. |
| `opentoonz/pyproject.toml` | `mcp/godot/pyproject.toml` | adapted | Lane X2: as the row above, name `opentoonz`. |
| `opentoonz/src/server.py` (the `sys.path` bootstrap at the top) | `mcp/godot/src/server.py` | adapted | Lane X2: as the row above. `src/tnz.py`, `link.py`, `tools.py` and `constants.py` port `crates/mcp/opentoonz` and are not RP code. |
| `bridge/src/runtime.py` | `mcp/bridge/src/runtime.py` (pin: `mcp/_common/src/mcp_common/runtime.py`) | verbatim | none; imported as `from runtime import ...` |
| `bridge/src/tool_discovery.py` | `mcp/bridge/src/tool_discovery.py` (pin: `mcp/_common/src/mcp_common/discovery.py`) | verbatim | none; named `tool_discovery` because krita and opentoonz have their own `discovery.py` |
| `bridge/src/data/tool_specs.json` | `mcp/bridge/src/data/tool_specs.json` | verbatim | none |
| `bridge/test/test_helpers.py` | `mcp/bridge/test/test_helpers.py` | verbatim | none (import) |
| `bridge/pyproject.toml` | `mcp/bridge/pyproject.toml` | merged | RP's file, plus the `mcp>=1.2,<2` dependency CA's modules need; description names both trees. `pythonpath` stays `["src"]`. |
| `bridge/test/test_launcher.py` | none | not RP code | Tests `bin/coding-assistants-mcp` for the four copied servers. |
| `inkscape/`, `media/`, `colab/`, `comfyui/` | `mcp/<name>/` | verbatim, except `colab/test/test_server.py` | none (import). The colab test that compared its CLI pin with the repo root dev group now skips when the root has no pin (CA has none). Each already uses `pythonpath = ["src", "../bridge/src"]`, flat modules and a `_BRIDGE_SRC` bootstrap. |
| `bin/coding-assistants-mcp` | none | not RP code | `ART_SERVERS` lists inkscape, media, colab and comfyui beside CA's `PORTED`. `control/src/agents/mcp_config/creative.py` lists the same four as Creative Tools catalog rows (`ART_SERVERS`, with `EDITOR_BRIDGES` for the nine); a test keeps the two files in step. |
| `mcp_servers.example.json` | `mcp/mcp_servers.example.json` | adapted | One entry per server of this tree, paths under `/path/to/Coding-Assistants`. |

`README.md` here is the two READMEs merged by hand at the import.

`bridge/` is one directory for both trees: CA's own modules (stdio server, app link, memory,
serde text, test harness) and the RP shared helpers below, with no file name in common. RP's
`mcp/_common/src/mcp_common/` was flattened the same way in RP's `mcp/bridge/src/`, so the
import was a plain union.

The `runtime`, `tool_discovery` and `tool_specs.json` rows are the RP helpers. Servers that return
the Rust bridges' plain-text results do not use them; the godot server's RP tools and the four
copied servers do.
