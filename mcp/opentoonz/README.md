# opentoonz

MCP server for OpenToonz. Port of `crates/mcp/opentoonz`. OpenToonz has no scripting API and no plugin IPC, so this server does not talk to a running instance (there is no `plugins/opentoonz/` code and no port). `scene_info` reads a `.tnz` scene file directly; `render` runs the OpenToonz binary with the argv you give it. Not run against a real OpenToonz.

## Run

```bash
uv sync --offline --directory mcp/opentoonz
uv run --offline --directory mcp/opentoonz python src/server.py [--opentoonz BIN] [--allow-render] [--workspace DIR]
```

- `--opentoonz BIN`: the OpenToonz binary `render` runs (default `opentoonz` on PATH).
- `--allow-render`: allow `render`. The tool is listed either way; without the flag a call answers with a tool error and starts nothing.
- A `render` run is stopped after 600 s.
- `--workspace DIR` or `CA_MCP_WORKSPACE`: absolute workspace for `remember`.
- There is no `--port`; it is ignored with a warning like any unknown argument.

## Tools

| Tool | Description |
| --- | --- |
| `scene_info` | Parse a .tnz (Toonz scene) file: frame count, camera resolution, and the levels it references. Reads the file directly, because OpenToonz has no API to inspect a running scene. |
| `render` (needs `--allow-render`) | Best-effort passthrough: runs the OpenToonz binary with the given argv and returns its exit status and output. Mainline OpenToonz may have no headless render mode, so treat a nonzero exit as "this build can't do it". |
| `remember` | Save a short-term memory scoped to this tool and workspace. Store not wired in yet (lane M2). |
| `recall` | Search this tool's memories. Store not wired in yet (lane M2). |

`scene_info` scans the file's text for tags and `name="value"` pairs as the Rust crate does; it does not parse XML. Fields it cannot find come back as `null`. `render` returns `exit_ok`, `exit_code` (`null` when the binary was killed by a signal), and trimmed `stdout` and `stderr`.

## Tests

```bash
uv run --offline --directory mcp/opentoonz pytest
```

`test/test_server.py` replays `test/scenarios.py` against `src/server.py` and
compares with the Rust transcripts in `test/fixtures/rust/` (recorded from
the Rust bundle before the crate was deleted). See [../README.md](../README.md)
for what the comparison ignores. `test/test_tnz.py` ports the Rust unit tests
(each names its source test) and pins the `.tnz` scan edge cases.

The scenarios write `.tnz` files and a fake OpenToonz
(`test/fixtures/fake_opentoonz.py`) into a scratch directory; no scenario
starts a real OpenToonz, and the ones that use the default binary name put
only the scratch `bin/` on `PATH`. There is no plugin socket, so the
`plugin_replies*`, `arguments_*` and `connection_refused` scenarios of the
socket bridges do not apply. Request lines, tool arguments of every JSON
type, and the `--opentoonz` and `--workspace` command lines are covered by
`scene_info_arguments`, `render_*`, `stdio_framing` and `argv_*`.

## Known differences from Rust

- **Memory.** `remember` and `recall` check their arguments as Rust does, then
  answer `could not remember: memory store unavailable: …` until lane M2 wires
  in a store (`mcp_bridge.memory.MemoryBackend`).
- **Time limit.** A `render` run is stopped after 600 s with
  `OpenToonz did not finish within 600s: BIN`. Rust waits without limit. Only the
  direct child is killed; a grandchild that kept the output pipes open keeps
  running.
- **Process spawning.** The binary is started with Python's `subprocess`. The
  error texts match Rust for the cases recorded (missing file, not
  executable, directory, bad interpreter, no shebang, empty name, NUL byte in
  an argument). Other spawn failures use `strerror (os error N)` and should
  agree, but only these were compared.
- **Text decoding.** Output is decoded with Python's `errors="replace"`, which
  matches `String::from_utf8_lossy` on the invalid sequences in the
  `render_outputs` scenario; other invalid byte patterns were not compared.
- The shared differences in [../README.md](../README.md) apply (request ids that
  are not integers or strings, `internal error: …` instead of a panic).
