# opentoonz

MCP server for OpenToonz. It is the merge of two servers:

- the **live-link tools** (`scene_info`, `render`), a port of `crates/mcp/opentoonz`. OpenToonz has no scripting API and no plugin IPC, so this server does not talk to a running instance (there is no `plugins/opentoonz/` code and no port). `scene_info` reads a `.tnz` scene file directly; `render` runs the OpenToonz binary with the argv you give it. Not run against a real OpenToonz.
- the **project tools**, copied from Rogue Play's `mcp/opentoonz` (`.tnz` and `.tpl` XML inspection, project scanning, level packaging, headless `tcomposer` rendering through the Flatpak). They run inside this process.

Rogue Play's `mcp/opentoonz` is superseded by this server when the two repos merge. See [../UPSTREAM.md](../UPSTREAM.md).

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
| `health` | Project tool. Flatpak `io.github.OpenToonz` installation, `tcomposer` availability, Flatpak filesystem permissions and the default OpenToonz stuff/projects/palette directories. |
| `opentoonz_info` | Project tool. The same report as `health`. |
| `inspect_tnz` | Project tool. Parse a `.tnz` scene as XML: frame count, FPS, camera resolution, background colour, levels, xsheet columns and cells, output profiles. |
| `list_scenes_and_levels` | Project tool. Scan a project directory for `*_otprj.xml`, `.tnz` scenes, `.pli` and `.tlv` levels, numbered raster sequences, standalone rasters and `.tpl` palettes. |
| `render_scene` | Project tool. Headless render of a `.tnz` scene with `flatpak run --command=tcomposer io.github.OpenToonz`: `-range` / `-frame`, `-step`, `-shrink`, `-nthreads`, `-TOONZROOT`, `-o`, `dry_run`, structured output and created files. |
| `create_level_from_frames` | Project tool. Package a PNG frame sequence (explicit list or a naturally sorted directory) into a numbered level (`<name>.0001.png`) and an optional minimal `.tnz` scaffold with PNG dimensions read from the files. |
| `inspect_palette` | Project tool. Parse a `.tpl` palette: style names, global ids, types, RGBA, hex swatches, pages, shortcuts. |
| `remember` | Save a short-term memory scoped to this tool and workspace. Store not wired in yet (lane M2). |
| `recall` | Search this tool's memories. Store not wired in yet (lane M2). |

The list order is: `scene_info`, `render`, the project tools in the order above, then `remember` and `recall`. A project tool is never routed to the `render` code path, so it works with no OpenToonz binary. The tool names do not overlap (`render` is the argv passthrough, `render_scene` is the `tcomposer` one; `scene_info` is the text scan, `inspect_tnz` the XML parse).

`render_scene` and `create_level_from_frames` start processes or write files and are always on, as in Rogue Play; there is no flag for them (`--allow-render` gates only `render`). They find the Flatpak as in Rogue Play: `FLATPAK_BIN`, then `flatpak` on `PATH`; `OPENTOONZ_FLATPAK_ID` overrides the application id. A project tool reports its own failures in the result (`{"ok": false, "error": ...}`); a tool error (`isError`) means bad arguments or an exception, with the message only. Keep scenes and outputs under paths the Flatpak sandbox can see (the checkout or `~`), or grant access with `flatpak override --user --filesystem=<dir> io.github.OpenToonz`.

`scene_info` scans the file's text for tags and `name="value"` pairs as the Rust crate does; it does not parse XML. Fields it cannot find come back as `null`. `render` returns `exit_ok`, `exit_code` (`null` when the binary was killed by a signal), and trimmed `stdout` and `stderr`.

## Project-tool code

| File | From Rogue Play's `mcp/opentoonz/src/` |
| --- | --- |
| `project_server.py` | `server.py`: the FastMCP tool definitions. Never run; `local_tools.py` reads its tool list for the input schemas and calls its tools. |
| `project_constants.py` | `constants.py` |
| `project_discovery.py` | `discovery.py` |
| `project_utils.py` | `utils.py` |
| `project_parsers.py`, `project_tcomposer.py`, `project_levels.py` | `parsers.py`, `tcomposer.py`, `levels.py` |
| `templates/` | same name |

Renames and import fixes only (the bridge is flat, so `constants.py` and `server.py` keep this server's own); see [../UPSTREAM.md](../UPSTREAM.md). No new dependency: Rogue Play's server needs only `mcp`.

## Tests

```bash
uv run --offline --directory mcp/opentoonz pytest
```

`test/test_server.py` replays `test/scenarios.py` against `src/server.py` and
compares with the Rust transcripts in `test/fixtures/rust/` (recorded from
the Rust bundle before the crate was deleted). See [../README.md](../README.md)
for what the comparison ignores. `test/test_tnz.py` ports the Rust unit tests
(each names its source test) and pins the `.tnz` scan edge cases.

`test/test_local_tools.py` covers the project tools inside the server: the tool order, their schemas, that a call is not sent to the OpenToonz binary and a `render` call still is, error text, `render_scene` with a fake `flatpak` on a temp path, and a stdio round trip. `test/test_project_tools.py` is Rogue Play's 10 tests (fixtures in `test/fixtures/project/`). The recorded `tools/list` replies no longer equal ours, so the replay removes the project tools from each reply first and the rest must equal the recording. `test_tool_names_match_the_rust_list_then_the_local_tools` pins the order.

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
  in a store (`memory.MemoryBackend`).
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
