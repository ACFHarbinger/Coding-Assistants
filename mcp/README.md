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
`mcp_bridge.serde_text`, which prints JSON the way `serde_json` 1.0.151 does
(sorted keys, `zmij` floats) and OS errors as `… (os error N)`.

## Tests and fixtures

```bash
uv run --offline --directory mcp/<name> pytest     # also mcp/_bridge
python3 mcp/_bridge/record_rust.py [name ...]      # re-record from the Rust binary
```

The tests run each scenario against `src/server.py` and compare with the
Rust transcript. The comparison ignores only:

- the SDK's extra `initialize` capabilities (`experimental`, `listChanged`);
- `isError: false`, which Rust omits;
- the message of the error for a `tools/call` with no `params.name` (both are -32602);
- the text of serde_json parse errors after their prefix.

Scenarios use a fake plugin on 127.0.0.1 port 0, a fake `aseprite` script
and scratch asset roots. They never contact a real app.

## Known differences from Rust

- **Memory.** `remember` and `recall` check their arguments exactly as Rust
  does, but no hub store is wired in yet: past the checks they answer
  `could not remember: memory store unavailable: …`. Hub memory is ported in
  lane P5; `mcp_bridge.memory.MemoryBackend` is the seam for it.
- Rust sends no reply to `ping` or other unknown methods; the SDK replies.
- The SDK needs `initialize` before other requests; Rust does not.
- Aseprite runs are capped at 600 s (Rust waits forever), and the default
  `--script` is the checkout's `plugins/aseprite/dispatch.lua` (Rust looks
  beside its binary, then relative to the working directory).
