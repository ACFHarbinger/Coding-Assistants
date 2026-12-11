# Claude Channel bridge (`mcp/claude-channel`)

Python port of `crates/claude` (`coding-assistants-claude-channel`), the opt-in
MCP stdio server that connects a Claude Code session started with
`claude --channels` to the CA hub. Lane P8 part 3.

| Python | Rust |
| --- | --- |
| `src/server.py` | `crates/claude/src/main.rs`, `main/server.rs`, and the wire of `crates/mcp/core` |
| `src/protocol.py` | `main/protocol.rs` |
| `src/cli.py` | `main/cli.rs` (wraps `control/src/agents/claude_channel/workspaces.py`) |
| `src/events.py`, `src/reply.py`, `src/permissions.py` | `crates/hub/src/bridge/channels/claude/{events,reply,permissions}.rs` |
| `bin/coding-assistants-claude-channel` | the binary name; launches `src/server.py` |

It uses only the standard library (Python 3.12 or newer). It does not use the
MCP SDK or `mcp/_bridge`, because it pushes notifications from a background
thread and handles Claude-specific notifications.

## What it does

- `initialize` declares `experimental["claude/channel"]` and
  `["claude/channel/permission"]`.
- Tools: `reply` (sends a message from `claude` back to the sender, or into a
  work session) and `check_inbox` (drains plain messages and handoffs).
- Every 2 s it reads hub.db. Each wake or task-tagged message to `claude` from an
  enrolled team member is acked and pushed as `notifications/claude/channel`.
  `check_inbox` returns these again, so a client that ignores the notification
  still gets them.
- `notifications/claude/channel/permission_request` is recorded as a pending row
  on the hub audit chain (root `claude_channel_permission`). When a person approves
  or quarantines that row, the verdict is sent once as
  `notifications/claude/channel/permission`. The bridge never decides a verdict.
  Control's `POST /ca/audit/{id}/approve` and `/quarantine` are that human action.

## Hub

The bridge reads and writes CA control's hub.db (`CA_HOME`, else
`$ROGUE_PLAY_DATA/ca`) directly, through `control/src/agents/store`. The Rust
binary does the same through `hub::HubStore`. Run it from a checkout, because it
imports `control/` from the same tree. It does not call the control HTTP service.

## Running

```bash
mcp/claude-channel/bin/coding-assistants-claude-channel [--workspace DIR]
mcp/claude-channel/bin/coding-assistants-claude-channel --setup --workspace /abs/repo
mcp/claude-channel/bin/coding-assistants-claude-channel --list
mcp/claude-channel/bin/coding-assistants-claude-channel --rename --workspace /abs/repo --name NAME
mcp/claude-channel/bin/coding-assistants-claude-channel --delete --workspace /abs/repo
```

CA control's Channel connect (`control/src/agents/claude_channel/terminal.py`)
writes this launcher into the workspace's `.mcp.json`. Set
`CA_CLAUDE_CHANNEL_BRIDGE=rust` to use the Rust binary on `PATH` until R2 deletes
it. `CA_CLAUDE_CHANNEL_POLL_SECONDS` changes the poll interval. It is not in
Rust; the tests use it.

A workspace that was set up earlier is moved on its next connect. If its Channel
entry names the bridge executable, and that file is gone or is the other kind
(Rust binary or Python launcher), control rewrites only `command`. It does this
in `.mcp.json` and in the workspace's canonical config. Args, other servers and
the display name stay. A hand-written command is left alone. So is a working
launcher of the chosen kind from another checkout, and a working entry of the
other kind when the chosen bridge cannot be found. A workspace that is never
connected again through control keeps the old path.

## Tests

```bash
cd mcp/claude-channel && python3 -m unittest discover -s test -v
```

The tests act as the MCP client. They run the launcher on a temp `CA_HOME` and
compare its stdout byte for byte. `test/scenarios.py` holds whole exchanges, and
`test_server.py` drives the poll loop and the permission relay live. The other
tests port the Rust unit tests of the files above, and each test names its Rust
source. No Rust transcript was recorded: the expected lines are what
`crates/mcp/core` writes (compact JSON, keys sorted).

## Known differences from Rust

- **Hub location.** The hub is control's data root, not `~/.coding-assistants`.
  Both use `CA_HOME` when it is set.
- **sqlite error text.** It reads `sqlite: <Python sqlite3 message>`, not
  rusqlite's.
- **Unexpected errors.** An unexpected error inside a tool becomes a tool error
  with the error's text. Rust would panic.
- **Startup failure.** If the hub cannot open at startup, the bridge prints
  `open Hub store: …` and exits 101, like the Rust panic, but without the panic
  banner.
- **`--setup`.** It goes through control's seams, so it fails with
  `not ported yet: register_managed_harness_session` until lane P8 part 1 ports
  that function.
- **Shutdown.** At stdin EOF a poll pass under way gets up to 2 s to finish, and
  pushes after EOF are dropped. Rust's process exit just ends its thread. Stdout
  is written with `os.write` on fd 1, not `sys.stdout`, so a push stuck on a full
  pipe cannot hang the exit, and a client that closed stdout gets exit 0 with
  nothing on stderr, as with Rust.
- **Relay order.** Permission verdicts are relayed in the order the requests
  arrived. Rust walks a `HashSet`, so its order is arbitrary.
