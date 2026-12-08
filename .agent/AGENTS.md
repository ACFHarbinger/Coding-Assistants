# AGENTS.md

> Shared governance and workflow reference for AI coding assistants working in this repository.

[![Tauri](https://img.shields.io/badge/Tauri-2-24C8D8?logo=tauri&logoColor=white)](https://v2.tauri.app)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev)
[![Rust](https://img.shields.io/badge/Rust-2021-DEA584?logo=rust&logoColor=black)](https://www.rust-lang.org)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.8-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![License](https://img.shields.io/badge/License-AGPL--3.0-blue)](../LICENSE)

---

## Tech Stack

| Layer        | Technology                         | Location       |
| ------------ | ---------------------------------- | -------------- |
| Frontend     | React 19 + TypeScript              | `src/`         |
| Backend      | Rust (edition 2021) + Tauri 2      | `src-tauri/`   |
| Build (FE)   | Vite 7                             | `vite.config.ts` |
| Build (BE)   | Cargo                              | `Cargo.toml`   |
| IPC          | `invoke` / `#[tauri::command]`     | Both           |
| Async        | Tokio                              | `src-tauri/`   |
| HTTP Client  | Reqwest 0.12                       | `src-tauri/`   |
| LLM SDK      | async-openai 0.26                  | `src-tauri/`   |
| Mobile       | Kotlin + Jetpack Compose           | `android/`     |

## Repository Layout

```
Coding-Assistants/
├── src/                    # React frontend
│   ├── App.tsx             # Root component & orchestration UI
│   ├── main.tsx            # Entry point
│   └── index.css           # Global styles (glass-morphism theme)
├── src-tauri/              # Rust backend
│   ├── src/
│   │   ├── lib.rs          # Tauri commands & app state
│   │   ├── main/main.rs    # Tauri binary entry point
│   │   ├── agent/          # Multi-agent orchestration engine
│   │   ├── client/         # LLM provider integrations
│   │   ├── harness/        # Harness capture and delivery adapters
│   │   ├── hub/            # Shared Hub desktop commands
│   │   ├── server/         # TCP remote-control server
│   │   └── core/           # Workspace file and process utilities
│   ├── Cargo.toml          # Rust dependencies
│   ├── tauri.conf.json     # Tauri configuration
│   └── capabilities/       # Permission capabilities
├── crates/
│   ├── hub/                # Shared store
│   ├── cli/                # `ca` CLI
│   ├── tui/                # Ratatui TUI
│   ├── claude/             # Claude Channel binary
│   └── mcp/                # MCP sidecars
├── android/                # Android remote control app
├── .agent/                 # Agent resources (prompts, rules, workflows)
├── env/                    # Environment variable templates
├── public/                 # Static assets
└── assets/                 # Media assets
```

## Architectural Boundaries

- **UI and presentation logic** live in `src/`. No system calls, no file I/O.
- **System access, file I/O, LLM orchestration, and networking** live in `src-tauri/`.
- **IPC payloads** must be JSON-serializable and aligned with Rust `serde` structs.
- **Agent resources** (prompts, rules, workflows) are stored in `.agent/` within the workspace directory.

## IPC Contract Rules

1. Every frontend `invoke("command_name", payload)` must map to a `#[tauri::command]` named `command_name`.
2. If a Rust command signature changes, update **all** corresponding `invoke` calls immediately.
3. Derive `Serialize` / `Deserialize` for every type crossing the IPC boundary.
4. Use Tauri events (`emit` / `listen`) for streaming data from backend to frontend.

### Registered Commands

| Command              | Purpose                                   |
| -------------------- | ----------------------------------------- |
| `run_agent_task`     | Execute multi-agent task sequence          |
| `submit_user_input`  | Send user response to waiting agent        |
| `cancel_task`        | Cancel running agent task                  |
| `browser_pane_open` / `browser_pane_place` | Create and position a remote child webview |
| `browser_pane_navigate` / `browser_pane_close` | Navigate or close a browser grid pane |
| `hub_get_task_timeline` | Read task timeline events and collaboration status |
| `get_agent_resources`| List prompts, rules, and workflows         |
| `get_resource_content`| Read a resource file from `.agent/`       |
| `read_file_absolute` | Read file at absolute path                 |
| `get_available_models`| Query available LLM models               |
| `start_tcp_server`   | Start remote control TCP server            |
| `stop_tcp_server`    | Stop remote control TCP server             |
| `get_server_ip`      | Get local network IP address               |

## Performance and Responsiveness

- Never block the UI thread. All heavy work happens in Rust async commands.
- LLM calls are async processes with line-by-line streaming via Tauri events.
- Use cancellation tokens (`AtomicBool`) to allow task interruption.
- TCP server uses `tokio::sync::broadcast` for efficient event fan-out.

## Error Handling

- Prefer `Result<T, String>` or a typed error enum for Tauri commands.
- Surface clear, user-friendly error messages to the frontend.
- Log errors to stderr in debug builds; do not expose internal stack traces to users.

## Development Commands

| Command                | Description                      |
| ---------------------- | -------------------------------- |
| `npm run dev`          | Frontend dev server (port 1420)  |
| `npm run tauri dev`    | Full app dev mode (FE + BE)      |
| `npm run build`        | Frontend production build        |
| `npm run tauri build`  | Bundle desktop application       |

## Testing

- `just verify` runs the offline IPC, Tauri-schema, and doc-link checks. See [verification_suite.md](../docs/moon/planning/verification_suite.md).
- **Frontend**: Vitest (`npm test`). **Backend**: `cargo test` in `src-tauri/`.
- See [TESTING.md](../docs/TESTING.md) for the testing strategy.

## Security Notes

- Do **not** invoke shells; pass explicit args to `std::process::Command`.
- Validate file paths and user input before use.
- Resource file reads are restricted to paths starting with `.agent`.
- See [SECURITY.md](../docs/SECURITY.md) for the full security policy.

## Code Style

- **Rust**: Follow standard `rustfmt` conventions. Use `clippy` for linting.
- **TypeScript**: Strict mode enabled. No unused locals or parameters.
- **CSS**: Use CSS custom properties for theming. Follow the existing glass-morphism design system.

## Agent Communication Protocol

Agents communicate via special markers embedded in LLM responses:

| Marker                      | Purpose                                      |
| --------------------------- | -------------------------------------------- |
| `[[ASK_USER]]`              | Pause execution and request user input        |
| `[[ASK_AGENT:RoleName]]`   | Request input from another agent (requires auth) |
| `[[WRITE: path]]` … `[[/WRITE]]` | Overwrite a workspace file. The body is the new contents. |
| `[[APPEND: path]]` … `[[/APPEND]]` | Append the body to a workspace file. |
| `[[EDIT: path \| line N]]` … `[[/EDIT]]` | Replace 1-based line `N`, or `lines N-M`. An empty body deletes that range. |

`WRITE: path`, `APPEND: path`, and `EDIT: path [line N]` are accepted when the matching close tag is present. A bare colon line with no close tag is prose and is ignored.

These markers are parsed by `AgentSystem::interactive_completion` in
`src-tauri/src/agent/orchestrator.rs`. Write, append, and edit run through
`src-tauri/src/agent/write_bridge.rs` and `FileTools`. One action is applied,
then the file is read back into the next model turn. The written file is not
executed. Paths stay inside the selected workspace.

## Contribution Guidelines

See [CONTRIBUTING.md](../git/CONTRIBUTING.md) for the full contribution workflow.

## Byproducts and scratch work

Rule set by Cross on 2026-12-08. It applies to every agent and subagent session.

- End every session with a `BYPRODUCTS` list in your report, and on the agent
  bus if this repo has one. List anything you built or found beyond the brief,
  such as an app, mockup, test rig, script or idea, with its path and one line
  on what it does. Write "none" if there is nothing.
- If you write a script for the same job a second time, promote it into the
  repo's shared tooling with a recipe (for example a `just` recipe) instead of
  making a third copy.
- Keep anything worth keeping out of `/tmp`. On Cross's machines it is RAM,
  and a reboot wipes it.

## Ask Cross before verifying alone

Rule set by Cross on 2026-12-08.

- When you're unsure what Cross intends (scope, layout, naming, what counts
  as done), ask him before building or checking anything.
- Before a multi-file move, a schema or API change, or deleting anything,
  post the plan in one short message and wait for his go.
- If confirming a result would take a new script or a third try, stop and
  ask instead. Use a harness recipe if one exists; if not, say what you'd check.
- Post questions on the bus with the tag QUESTION, keep them short with
  options where possible, and work on something else while you wait.
- Batch small questions together; don't ask about anything the brief
  or AGENTS.md already settles.
- On creative or subjective work (lore, characters, UI/UX, naming,
  brainstorms), explore your own ideas too, including wild ones. When
  Cross gives a direction, deliver it first, then add at least one
  alternative that goes somewhere he didn't ask for, with a line on why.
- Where Cross was explicit, follow him exactly. Freedom covers what he
  left open, never what he decided.
- Asking is for intent, not permission to think: don't wait on Cross
  before sketching, prototyping or pitching an idea.
