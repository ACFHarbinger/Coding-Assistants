# Coding-Assistants crates

| Crate | Binary | Purpose |
| --- | --- | --- |
| [`tui`](tui/) | `ca-tui` | Ratatui terminal client, an HTTP client of CA control (plan Q4, lane T1) |

The other crates (`hub`, `cli`, `claude`, and the MCP servers that have a
Python port) and the Tauri app were replaced by the Python control
(`control/`), the Python `ca` CLI, the Python MCP servers (`mcp/`) and the Qt
dashboard (`dashboard/`), and deleted in lane R2. They are at commit
`fd1d01ee`.

[`mcp/`](mcp/) holds the Rust MCP servers that have no Python port yet
(`blender`, `krita`, `godot`, `opentoonz`, with `core` and `bundle`). They are
kept as source for a later decision, are outside the Cargo workspace and do
not build here: `core` links the deleted `hub` crate and `bundle` the deleted
ported servers.

## Build, run and test

```bash
cargo build -p tui --bin ca-tui
CA_CONTROL_URL=http://127.0.0.1:8878 cargo run -p tui --bin ca-tui -- --workspace "$PWD"
cargo test -p tui
```

`ca tui` (the Python CLI) runs `$CA_TUI_BIN`, else `ca-tui` on `PATH`, with
the same flags. `just install-tui` puts `ca-tui` in `~/.local/bin`. `CA_CONTROL_TOKEN` is the bearer token once control has
accounts.
