# AGENTS.md

> Shared governance and workflow reference for AI coding assistants working in this repository.

[![Python](https://img.shields.io/badge/Python-3.12%20%7C%203.14-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![Qt](https://img.shields.io/badge/Qt-6-41CD52?logo=qt&logoColor=white)](https://www.qt.io)
[![Rust](https://img.shields.io/badge/Rust-TUI-DEA584?logo=rust&logoColor=black)](https://www.rust-lang.org)
[![License](https://img.shields.io/badge/License-AGPL--3.0-blue)](../LICENSE)

---

## Tech Stack

The Tauri app, the React UI and the Rust hub, `ca` and MCP crates were replaced in the
dashboard migration (plan: [dashboard-migration.md](../docs/planning/dashboard-migration.md)).
The Rust sources are at commit `fd1d01ee`.

| Layer             | Technology                              | Location        |
| ----------------- | --------------------------------------- | --------------- |
| Control (HTTP)    | Python 3.12+, standard library only     | `control/`      |
| Desktop dashboard | C++ and Qt 6, a client of control       | `dashboard/`    |
| Terminal UI       | Rust (ratatui), a client of control     | `crates/tui/`   |
| `ca` CLI          | Python console script                   | `control/src/agents/cli/` |
| MCP servers       | Python (`mcp` SDK), one folder per tool | `mcp/`          |
| Claude Channel    | Python MCP bridge                       | `mcp/claude/` |
| Mobile            | Kotlin + Jetpack Compose                | `android/`      |

## Repository Layout

```
Coding-Assistants/
├── control/                # Python control server, CLI and store (port 8878)
│   ├── src/agents/         # one folder or file per feature; routes/ holds one file per route family
│   ├── src/server/         # HTTP server, roles (OPEN, ANY, OVERSEER), events
│   └── test/               # unittest suite; golden replays use fixtures/golden/
├── dashboard/              # Qt 6 dashboard; UPSTREAM.md lists files copied from Rogue Play
├── crates/tui/             # the only Rust crate left
├── mcp/                    # Python MCP servers, the _bridge library, bin/ launcher
├── plugins/                # app-side plugins the MCP servers talk to (Blender, Krita, ...)
├── android/                # Android remote control app (speaks the port 5555 wire protocol)
├── fixtures/golden/        # recordings made from the Rust code before it was deleted
├── docs/                   # guides, ADRs, planning
├── tools/                  # just modules (build, test, release, ...)
├── .agent/                 # agent resources (prompts, rules, workflows) and the bus
└── env/, assets/           # environment templates and media
```

## Architectural Boundaries

- **Control owns state and side effects**: the hub database, harness processes, LLM calls,
  listeners (TCP 5555, A2A) and the event stream. It is standard library only. Anything
  that needs a third-party package (embeddings, sync encryption) runs in a worker process
  under `control/src/agents/workers/`, started with `CA_WORKER_PYTHON` or the repo `.venv`.
- **The dashboard, the TUI, the CLI and Android are clients.** They call control's routes;
  none reads the hub database directly.
- **Routes** are declared as `Route(method, path, role, call)` in one file per family under
  `control/src/agents/routes/`. A role is `OPEN`, `ANY` or `OVERSEER`; a route that changes
  anything is `OVERSEER` unless a plan row says otherwise.
- Control binds loopback by default; port 8878 is its default and port 8877 belongs to Rogue
  Play. Tests bind `127.0.0.1` port 0.
- **Agent resources** (prompts, rules, workflows) are stored in `.agent/` within the workspace.

## Route Contract Rules

1. A client call needs a route. Adding or changing a route, a body shape or a stored schema is
   an API change: post the plan and wait for the overseer's go.
2. Request bodies are read with `serde_json.py` and the checks in `routes/_body.py`, so error
   texts stay the same across routes.
3. A route that changes state writes its audit row and publishes its event topic, as its
   family's other writes do.
4. Streaming goes through `/ca/events` topics, never polling loops in a client.

## Development Commands

| Command                  | Description                                   |
| ------------------------ | --------------------------------------------- |
| `just control`           | Run control (loopback, port 8878)             |
| `just build::dashboard`  | Build the Qt dashboard                        |
| `just build::tui`        | Build `ca-tui`                                |
| `just test-all`          | Control, MCP servers, dashboard, TUI          |
| `just verify`            | Offline doc-link checks                       |
| `just install-ca`        | Install the `ca` launcher in `~/.local/bin`   |

## Testing

See [TESTING.md](../docs/TESTING.md): what each suite covers, how to run it, and the rules
(temp `CA_HOME`, no network, no real agent CLIs, no real keyring or provider).

- Control tests must pass on Python 3.12 and 3.14, and one run with the network off.
- A test never touches `~/.coding-assistants` or a real data root, and never binds 8877,
  8878 or 5555.

## Security Notes

- Do **not** invoke shells; pass explicit argument lists to `subprocess`.
- Validate file paths and user input before use; workspace paths must be absolute.
- Resource file reads are restricted to paths starting with `.agent`.
- See [SECURITY.md](../docs/SECURITY.md) for the full security policy.

## Code Style

- **Python**: standard library in `control/src`, type hints on public functions, no wildcard imports.
- **C++**: Qt 6, one folder per screen under `dashboard/src/screens/`; follow the files copied from Rogue Play.
- **Rust** (`crates/tui`): `rustfmt` and `clippy`.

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

These markers are parsed by the orchestrator in `control/src/agents/agent/orchestrator.py`.
Write, append, and edit run through the write bridge and `control/src/agents/file_tools.py`. One action is applied,
then the file is read back into the next model turn. The written file is not
executed. Paths stay inside the selected workspace.

## Agent coordination bus

Run `just bus::open` for current tasks, claims, GPU holds and questions. Use
`just bus::post` for tasks, status, results and byproducts, `just bus::answer`
to reply, and `just bus::release` when done. The log is
`.agent/bus/events.jsonl` in the main checkout. `.agent/cache/AGENT_BUS.md` is
a read-only archive pointer; history lives in `.agent/archive/`.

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
