# Coding-Assistants MCP servers (`mcp/`)

Python ports of the CA-only creative-tool bridges that were in `crates/mcp/`
(their Rust crates were deleted in lane R2; last at `fd1d01ee`), laid out
the way Rogue Play lays out its servers (plan Q5, lane X1). Each speaks MCP
over stdio with the official SDK (`mcp>=1.2,<2`, `FastMCP`) and runs from
its own uv environment.

| Server | Ported from | Talks to | Gated tool (flag) |
| --- | --- | --- | --- |
| [ableton](ableton/) | `crates/mcp/ableton` | `plugins/ableton/` Remote Script, TCP 9770 | `run_lom` (`--allow-run-lom`) |
| [aseprite](aseprite/) | `crates/mcp/aseprite` | `aseprite -b --script plugins/aseprite/dispatch.lua` | `apply_script` (`--allow-apply-script`) |
| [blender](blender/) | `crates/mcp/blender` | `plugins/blender/` add-on, TCP 9765 | `run_python` (`--allow-run-python`) |
| [clipstudio](clipstudio/) | `crates/mcp/clipstudio` | files under three configured roots only | none; input tools need a preflight token and then refuse |
| [godot](godot/) | `crates/mcp/godot` and RP's `mcp/godot` | `plugins/godot/` editor plugin, TCP 9767; plus in-process spritesheet, GIMP and project tools | `run_gdscript` (`--allow-run-script`) |
| [krita](krita/) | `crates/mcp/krita` | `plugins/krita/` plugin, TCP 9766 | `run_python` (`--allow-run-python`) |
| [opentoonz](opentoonz/) | `crates/mcp/opentoonz` | `.tnz` scene files; `--opentoonz <bin>` for renders | `render` (`--allow-render`) |
| [unity](unity/) | `crates/mcp/unity` | `plugins/unity/` editor package, TCP 9769 | `execute_menu_item` (`--allow-menu-exec`) |
| [unreal](unreal/) | `crates/mcp/unreal` | `plugins/unreal/` startup script, TCP 9768 | `run_python` (`--allow-run-python`) |

Every server also lists `remember` and `recall`, and takes `--workspace DIR`
(or `CA_MCP_WORKSPACE`).

## Running

```bash
uv sync --offline --directory mcp/ableton
uv run --offline --directory mcp/ableton python src/server.py --port 9770
```

`bin/coding-assistants-mcp <name> [flags]` keeps the Rust bundle's command
line and runs `uv run --project mcp/<name> python mcp/<name>/src/server.py [flags]`
in the caller's working directory.
Settings > Creative Tools writes that launcher into workspace configs when no
`coding-assistants-mcp` is on `PATH`, for example:

```json
{"command": "/path/to/Coding-Assistants/mcp/bin/coding-assistants-mcp", "args": ["aseprite", "--workspace", "/path/to/ws"]}
```

`godot` is the merge of the Rust port and Rogue Play's `mcp/godot` (spritesheets, GIMP, headless checks).
Rogue Play's tools run inside the server (`link_provider.LocalTool`) and are listed after the editor tools.
When the trees merge, RP's `mcp/godot` is deleted in favour of this one.

## Layout

```text
mcp/
├── bridge/src/               # shared: stdio server, app link, memory tools + hub backend, serde-style text, test harness, RP's runtime and tool_discovery helpers
└── <name>/
    ├── pyproject.toml
    ├── README.md
    ├── src/server.py         # entry point; constants.py, tools.py (schemas) beside it
    └── test/
        ├── scenarios.py      # JSON-RPC scenarios, shared by the recorder and the tests
        ├── fixtures/rust/    # transcripts recorded from the Rust binary
        └── test_*.py
```

`bridge` is the one shared directory: CA's modules plus RP's `runtime` and `tool_discovery`
(RP's `mcp/_common`, flattened to `mcp/bridge` there too), so the trees merge by union. See
[UPSTREAM.md](UPSTREAM.md) for what was taken from RP.

## How a server matches Rust

`bridge_server.BridgeServer` keeps FastMCP's stdio transport but serves
the Rust schema dicts verbatim and answers `tools/call` itself, so an unknown
tool is JSON-RPC error -32601 and a failed tool is a text result with
`isError: true`, as in `crates/mcp/core`. Result text goes through
`serde_text`, which prints JSON the way `serde_json` 1.0.151 does
(sorted keys, `zmij` floats) and OS errors as `… (os error N)`. Paths print
lossily, as Rust's `Path::display` does.

All JSON is read by `serde_de`, a port of `serde_json`'s
`Deserializer` (default features, no `float_roundtrip`). It accepts what
serde accepts, rounds floats the way serde's default build does (big
integers become floats, `-0` is `-0.0`), and refuses with serde's message
and its `at line L column C` (columns count UTF-8 bytes). That covers plugin
replies, `parameters_json`, the clipstudio config (read as Rust's derived
`RawConfig`: unknown fields are skipped unread, as serde skips them) and the
request lines on stdin.

`transport.Lockstep` sits between the pipes and the SDK so stdio
behaves like Rust's loop: one request at a time, answered in order, all
answered before EOF ends the server; lines serde refuses, and methods other
than `initialize`, `tools/list` and `tools/call`, get no reply; `initialize`
always answers `2024-11-05`; a request before `initialize` is served; and
`tools/call` arguments reach the tool as serde read them, whatever their JSON
type.

## Tests and fixtures

```bash
uv run --offline --directory mcp/<name> pytest     # also mcp/bridge
```

The transcripts were recorded from the Rust `coding-assistants-mcp` binary;
the ported crates, the bundle build and the recorder went in lane R2 (last at `fd1d01ee`), so
they are fixed inputs now. The tests run each scenario against
`src/server.py` and compare with the Rust transcript: every response, every
line the fake plugin received (byte for byte), and the warning lines on
stderr. Before comparing, `testing.comparable` drops or normalises:

- `jsonrpc: "2.0"` on responses;
- the SDK's extra `initialize` capabilities (`experimental`, `listChanged`);
- `isError: false`, which Rust omits;
- the `data` member of JSON-RPC errors, which Rust never sends.

serde_json error text is compared in full. The `plugin_replies_prefixes`,
`plugin_replies_malformed`, `preflight_serde_errors` and `config_serde_*`
scenarios cover every serde error kind these servers can hit.

Only stderr lines starting with `ignoring `, `--port needs` or
`clipstudio config:` are recorded. Responses are compared as JSON values;
the SDK writes keys in its own order.

`memory_*` scenarios (`memory_scenarios`) run `remember` and `recall`
through the store on a scratch `CA_HOME` with no model. They were recorded from
the Rust binary (`python -m memory_scenarios <rust binary>`, inside
`unshare -rn`), and memory ids, random in both, are renamed by first appearance
before comparing.

Scenarios use a fake plugin on 127.0.0.1 port 0, a fake `aseprite` script
and scratch asset roots. They never contact a real app. Byte-for-byte
plugin lines and results hold for the inputs the scenarios cover, which
include big and negative-zero numbers, non-object arguments, NUL bytes and
non-UTF-8 file names.

## Known differences from Rust

- **Memory.** `remember` and `recall` use `hub.db` in-process, as the Rust
  bundle did (`hub_memory.HubMemoryBackend` over the checkout's
  `control/src/agents/store`; no control server needed). The data dir is
  `CA_HOME`, else `$ROGUE_PLAY_DATA/ca`, not Rust's `~/.coding-assistants`.
  Vectors come from the memory worker (`CA_WORKER_PYTHON`, else the repo `.venv`)
  and the MiniLM model (`CA_MEMORY_MODEL_DIR`). Where either is missing, as in Rust
  without a model, a write keeps its row without a vector and recall is keyword-only
  (scores `0.016`). Rust's OpenAI embedding override is not ported. Control needs
  Python 3.12 and `HubMemoryBackend` answers `memory store unavailable` if it cannot
  import it (not tried on 3.11).
- Rust echoes any JSON `id` (`null`, a float, an object); the Python servers
  skip requests whose `id` is not an integer or a string.
- A tool that raises an exception it was not written for answers
  `internal error: …` with `isError: true`; Rust would panic and exit.
- Aseprite runs are capped at 600 s (Rust waits forever), and the default
  `--script` is the checkout's `plugins/aseprite/dispatch.lua` (Rust looks
  beside its binary, then relative to the working directory).
- The `ignoring non-absolute MCP workspace path` warning, and the string
  quoted in a clipstudio config `invalid type: string …` error, escape
  unprintable characters by Unicode category. This approximates Rust's
  `{:?}`. It matches Rust for the characters the scenarios use, but Python's
  Unicode tables can differ from Rust's for other characters.
