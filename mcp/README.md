# Coding-Assistants MCP servers (`mcp/`)

Python ports of the CA-only creative-tool bridges in `crates/mcp/`, laid out
the way Rogue Play lays out its servers (plan Q5, lane X1). Each speaks MCP
over stdio with the official SDK (`mcp>=1.2,<2`, `FastMCP`) and runs from
its own uv environment.

| Server | Rust crate | Talks to | Gated tool (flag) |
| --- | --- | --- | --- |
| [ableton](ableton/) | `crates/mcp/ableton` | `plugins/ableton/` Remote Script, TCP 9770 | `run_lom` (`--allow-run-lom`) |
| [aseprite](aseprite/) | `crates/mcp/aseprite` | `aseprite -b --script plugins/aseprite/dispatch.lua` | `apply_script` (`--allow-apply-script`) |
| [clipstudio](clipstudio/) | `crates/mcp/clipstudio` | files under three configured roots only | none; input tools need a preflight token and then refuse |
| [unity](unity/) | `crates/mcp/unity` | `plugins/unity/` editor package, TCP 9769 | `execute_menu_item` (`--allow-menu-exec`) |
| [unreal](unreal/) | `crates/mcp/unreal` | `plugins/unreal/` startup script, TCP 9768 | `run_python` (`--allow-run-python`) |

Every server also lists `remember` and `recall`, and takes `--workspace DIR`
(or `CA_MCP_WORKSPACE`).

## Running

```bash
uv sync --offline --directory mcp/ableton
uv run --offline --directory mcp/ableton python src/server.py --port 9770
```

A client entry is `{"command": "uv", "args": ["run", "--directory", "/path/to/Coding-Assistants/mcp/<name>", "python", "src/server.py", ...flags]}`.
The flags are the Rust binary's: `coding-assistants-mcp <name> [flags]`
becomes `python src/server.py [flags]`.

## Layout

```text
mcp/
├── _bridge/src/mcp_bridge/   # shared: stdio server, app link, memory tools, serde-style text, test harness
├── _bridge/record_rust.py    # records Rust transcripts as fixtures
└── <name>/
    ├── pyproject.toml
    ├── README.md
    ├── src/server.py         # entry point; constants.py, tools.py (schemas) beside it
    └── test/
        ├── scenarios.py      # JSON-RPC scenarios, shared by the recorder and the tests
        ├── fixtures/rust/    # transcripts recorded from the Rust binary
        └── test_*.py
```

`_bridge` is named apart from RP's `mcp/_common` so both can sit in one tree
after the merge; these servers do not use `_common`. See
[UPSTREAM.md](UPSTREAM.md) for what was taken from RP.

## How a server matches Rust

`mcp_bridge.server.BridgeServer` keeps FastMCP's stdio transport but serves
the Rust schema dicts verbatim and answers `tools/call` itself, so an unknown
tool is JSON-RPC error -32601 and a failed tool is a text result with
`isError: true`, as in `crates/mcp/core`. Result text goes through
`mcp_bridge.serde_text`, which parses and prints JSON the way `serde_json`
1.0.151 does (sorted keys, `zmij` floats, big integers as floats, `-0` as
`-0.0`, refusals for out-of-range numbers, lone surrogates and nesting past
127) and OS errors as `… (os error N)`. Paths print lossily, as Rust's
`Path::display` does.

`mcp_bridge.transport.Lockstep` sits between the pipes and the SDK so stdio
behaves like Rust's loop: one request at a time, answered in order, all
answered before EOF ends the server; lines serde refuses, and methods other
than `initialize`, `tools/list` and `tools/call`, get no reply; `initialize`
always answers `2024-11-05`; a request before `initialize` is served; and
`tools/call` arguments reach the tool as serde read them, whatever their JSON
type.

## Tests and fixtures

```bash
uv run --offline --directory mcp/<name> pytest     # also mcp/_bridge
python3 mcp/_bridge/record_rust.py [name ...]      # re-record from the Rust binary
```

The recorder runs `target/debug/coding-assistants-mcp` from this checkout, or
the binary named by `CA_MCP_RUST_BIN`. The tests run each scenario against
`src/server.py` and compare with the Rust transcript: every response, every
line the fake plugin received (byte for byte), and the warning lines on
stderr. Before comparing, `testing.comparable` drops or normalises:

- `jsonrpc: "2.0"` on responses;
- the SDK's extra `initialize` capabilities (`experimental`, `listChanged`);
- `isError: false`, which Rust omits;
- the `data` member of JSON-RPC errors, which Rust never sends;
- the text of serde_json parse errors after their prefix
  (`plugin sent invalid JSON: `, `parameters_json: `, `config json: `).

Only stderr lines starting with `ignoring `, `--port needs` or
`clipstudio config:` are recorded. Responses are compared as JSON values;
the SDK writes keys in its own order.

Scenarios use a fake plugin on 127.0.0.1 port 0, a fake `aseprite` script
and scratch asset roots. They never contact a real app. Byte-for-byte
plugin lines and results hold for the inputs the scenarios cover, which
include big and negative-zero numbers, non-object arguments, NUL bytes and
non-UTF-8 file names.

## Known differences from Rust

- **Memory.** `remember` and `recall` check their arguments exactly as Rust
  does, but no hub store is wired in yet: past the checks they answer
  `could not remember: memory store unavailable: …`. Hub memory is ported in
  lane P5; `mcp_bridge.memory.MemoryBackend` is the seam for it. Until then
  these servers cannot replace the Rust ones in client configs.
- Rust echoes any JSON `id` (`null`, a float, an object); the Python servers
  skip requests whose `id` is not an integer or a string.
- A tool that raises an exception it was not written for answers
  `internal error: …` with `isError: true`; Rust would panic and exit.
- A clipstudio config whose unknown field nests deeper than Python's JSON
  parser allows (about 1000 levels) is refused; Rust skips the field.
- Aseprite runs are capped at 600 s (Rust waits forever), and the default
  `--script` is the checkout's `plugins/aseprite/dispatch.lua` (Rust looks
  beside its binary, then relative to the working directory).
- The `ignoring non-absolute MCP workspace path` warning escapes unprintable
  characters by Unicode category. This approximates Rust's `{:?}`. It
  matches Rust for the characters in the `argv_unicode_workspace` scenario,
  but Python's Unicode tables can differ from Rust's for other characters.
