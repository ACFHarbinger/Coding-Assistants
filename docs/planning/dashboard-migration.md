# Dashboard migration: Coding-Assistants onto the Rogue Play architecture

This is a plan only; no code has been written. It moves Coding-Assistants (CA) off Tauri 2, React 19 and Rust, and onto the architecture of Project Rogue Play's (RP) control dashboard: a native C++17 / Qt 6 Widgets shell over a Python loopback service. The goal is that the two apps can later become one, sharing agent memory, the agent bus, settings and the harnesses.

Version 2 follows Cross's answers of 2026-12-10 (§1). The Rust logic is ported to Python and C++, checked against golden fixtures recorded from the Rust code while it still runs, and the Rust is deleted last. The work is split into lanes of one branch each; §2 lists what is still open.

Base: CA `main` `6009fb9d`, RP `main` `664a31a0`. Branch `agent/claude-ca-dashboard-migration`. CA keeps its planning docs in `docs/moon/planning/`; this file can move there.

## 1. Decided

| # | Question | Cross's answer | What it means here |
| --- | --- | --- | --- |
| D1 | Language boundary | "Move the logic to C++ and Python" | All Rust is ported (§3). The Rust-daemon design of v1 is dropped. |
| D2 | Event transport | "Ok" | A cursor long-poll, `GET /ca/events?after=<seq>`, until the D3 spike reports. |
| D3 | API style | "We can explore GraphQL" | A spike lane (G1). Plain JSON routes stay the default until it reports. |
| D4 | Terminal widget | "We can add a new dependency" | A terminal widget for the C++ terminal screen; the candidates are in Q3. |
| D5 | Loopback-only rule | "Lets break the loopback-only rule" | Read narrowly: port 5555 (Android) may bind `0.0.0.0`. Control stays loopback. Lane R1 records the rule change in RP's docs (Q6 confirms the scope). |
| D6 | Data root | "Ok" | `$ROGUE_PLAY_DATA/ca/`; `CA_HOME` stays an override; existing data is copied, never moved. |
| D7 | Licence | "The code is literally all mine" | Both repos stay AGPL-3.0, and moved code can join RP's commercial track. The third-party report (lane P0) still runs. |
| D8 | RP memory design | `~/RoguePlay-Data/agent-scratch/research-memory/design.md` | A v0 scratch sketch. It names CA's memory module as its T2 tier, so memory is ported early (P5). §6 has the details. |

## 2. Still open

| # | Question | Recommendation |
| --- | --- | --- |
| Q1 | Where the new code lands: CA's own `control/` + `dashboard/` (merge later), or straight into RP | CA's own repo first. Use RP's directory names (`control/src/agents/`, `dashboard/src/screens/agents/`) so the merge is a directory move. The shell (Screen interface, ApiClient, nav, accounts) is copied from RP at a pinned commit, with a drift check. CA's control uses `127.0.0.1:8878` until the merge. |
| Q2 | Port, defer or drop: VTuber bridge, Telegram/Discord remote (`hub/src/remote`, 1,916 lines), GitHub board (826), browser pane, Orion 3D views | Port the board. Defer the rest until after parity. |
| Q3 | New dependencies (one batch) | See §4. |
| Q4 | `crates/tui` (9,083 lines, links `hub` directly) | Retire it once the dashboard is at parity. Porting it to an HTTP client is the alternative. |
| Q5 | `crates/mcp/*` servers that RP lacks: ableton, aseprite, clipstudio, unity, unreal | Port them to Python in RP's `mcp/<name>/src/server.py` layout. The blender, krita, opentoonz and godot servers already exist in RP. |
| Q6 | Does D5 cover only port 5555? | Yes: 5555 only. A2A keeps its loopback default. |

## 3. Language split

**The rule:** Python owns state and anything that must outlive the window: the SQLite store, files, processes, provider and network calls, and the listeners. C++ owns the UI, Qt-free view models, and the interactive terminal.

**Why the terminal goes to C++:** in today's code, only the terminal grid uses a PTY (`pty.rs`, called from embedded relaunch and the llama.cpp form). Headless harness launches use plain pipes (`hub/src/bridge/*`, `hub/src/harness/*_spawn.rs`, the schedule trigger runner), and so do Android `StartTask` and wakes. So the PTY moves into the dashboard process: keystroke echo never crosses HTTP, and D2 stops mattering for terminals. The dashboard registers each PTY session with control, so presence still works.

**One behaviour change:** llama.cpp launches become a Python-supervised job rather than a PTY, so a server keeps running after the window closes.

| Today (measured lines, tests included) | Goes to |
| --- | --- |
| `crates/hub` 70,217: store 32,064, bridge 11,004, sync 7,995, settings 4,137, harness 2,584, secret 2,056, mcp 2,034, remote 1,916, a2a 1,545, schedule_trigger 974, github 826, os_tool 754, guardrails 638 | Python, `control/src/agents/` (stdlib), except memory (below) |
| `src-tauri/src` 34,750: commands 17,014, harness 7,775, client 3,648, agent 2,270, server 1,224, core 1,021 | Python (orchestrator, harness adapters, spend/quota/health, LLM clients, TCP 5555, A2A); C++ (PTY, browser pane) |
| Memory: `hub/src/store/models` memories, vectors, links | Python package `memory/` with its own dependencies, run as a worker the way RP runs Cast, so control stays stdlib-only |
| `crates/cli` 4,059 (`ca`) | Python console script `ca`, with the same subcommands and output (RP agents already call `ca` for memory) |
| `crates/claude` 725 (Claude Channel) | Python |
| `crates/tui` 9,083 | Q4 |
| `crates/mcp/*` 4,543 | Q5 |
| React `src/` 50,500 (TS/TSX) | C++ Qt screens (§5) |
| `android/` (Kotlin) | Stays Kotlin, with the same wire protocol |

## 4. Dependencies (Q3)

Checked on this machine, 2026-12-10:

| Need | Candidate | State here |
| --- | --- | --- |
| Terminal emulation (D4) | `libvterm-dev` 0.3.3, or `libqtermwidget6-2-dev` 2.3.0 | Both are in apt; neither is installed. Licences to be read from the package copyright files at install. |
| Keyring entries | Python `keyring` | 25.7.0 is in RP's venv (MIT per its metadata). `secret-tool` is not installed. |
| Writing `settings.toml` | `tomli_w`, or a small hand-written writer | `tomllib` reads (stdlib); `tomli_w` is missing. |
| The same MiniLM vectors as Rust `fastembed` | `onnxruntime` + `tokenizers` | Both missing. The ONNX model is already cached at `~/.coding-assistants/models/fastembed/`. Without them, the fallback is a full reindex with a different embedder. |
| GraphQL spike (D3) | strawberry, ariadne or graphene | None installed. |
| Full-text search for T1 | SQLite FTS5 | Works in stdlib `sqlite3` (SQLite 3.46.1). |

## 5. Mapping

### Commands → routes

The 267 Tauri commands (counted by parsing `src-tauri/src/invoke.rs`) become routes in CA control's route table, each pointing at a Python function.

**Naming rule:** `/ca/<family>/<noun>`. Reads use `GET`, creates `POST`, partial updates `PATCH`, deletes `DELETE`, and actions `POST …/<verb>`. Bodies keep today's serde JSON shapes.

**Roles:** `OVERSEER` covers settings, credentials, Danger, sync trust, oversight, roles, the audit and OS-tool approvals, and every route that runs a process or touches a path: harness start, inject and relaunch, `hub_run_os_tool`, `read_file_absolute`, `hub_save_attachment_to_path`, the llama.cpp launch and `hub_mcp_client_call`. Over Tauri only the local user could call these; over HTTP any account could. Everything else is `ANY`.

| Family | n | Route prefix |
| --- | --- | --- |
| task run / cancel / input | 3 | `/ca/run` |
| workspace resources, file read, process detect | 7 | `/ca/workspace` |
| models | 1 | `/ca/models` |
| listeners (TCP, A2A, IP) | 5 | `/ca/listeners` |
| pty | 5 | none: C++ in the dashboard; session register via `/ca/harness/sessions` |
| llama.cpp | 1 | `/ca/llamacpp` (job) |
| endpoint link, credential, health | 6 | `/ca/endpoint` |
| browser pane | 4 | none: QWebEngineView in the dashboard |
| agents (store) | 6 | `/ca/agents` |
| oversight | 5 | `/ca/oversight` |
| avatar, vtuber | 6 | `/ca/agents/<id>/avatar` |
| memory | 19 | `/ca/memory` |
| messaging | 36 | `/ca/messages`, `/ca/channels`, `/ca/wakes`, `/ca/sessions`, `/ca/audit`, `/ca/export` |
| goal counts | 1 | `/ca/messages/counts` |
| sync | 17 | `/ca/sync` |
| workspaces | 3 | `/ca/workspaces` |
| harness sessions, relaunch, stop, presence, claude channel, grok | 19 | `/ca/harness` |
| transcript capture (10 harnesses) | 10 | `/ca/harness/<id>/capture` |
| os tool | 2 | `/ca/os-tool` |
| workflow tasks, budgets, metrics | 17 | `/ca/tasks`, `/ca/budget`, `/ca/metrics` |
| activity, scorecard | 3 | `/ca/activity`, `/ca/scorecard` |
| schedule, schedule trigger | 8 | `/ca/schedule` |
| quotas, health, system | 5 | `/ca/providers`, `/ca/system` |
| settings, standing policy, danger | 25 | `/ca/settings` |
| credentials, harness models | 15 | `/ca/settings/credentials`, `/ca/settings/harness-models` |
| creative tools, external MCP, MCP client | 10 | `/ca/mcp` |
| GitHub board and branches | 6 | `/ca/board`, `/ca/branches` |
| roles | 13 | `/ca/roles` |
| attachments | 3 | `/ca/attachments` |
| terminal grid layouts | 6 | `/ca/terminal-layouts` |

The rows sum to 267. The per-command lists are in v1 of this file (commit `7aaae593`). A grep finds 59 commands that no `src/` file names. That is a hint only, so P0 confirms it with `just verify`'s IPC audit before anything is cut.

### Events

| Tauri event | New transport |
| --- | --- |
| `agent-event`, `agent-memory-recall`, `task-lifecycle`, `hub:agents-changed` | `/ca/events` ring buffer in control |
| `pty-output:<id>`, `pty-exit:<id>` | in-process Qt signals in the dashboard |
| `android-task-request`, `android-cancel-request`, `android-input` | in-process Python calls (TCP listener → orchestrator) |
| `remote-status` (listened for, never emitted) | `GET /ca/listeners` |

### React views → Qt screens

All of these go in a new **Agents** nav group, each as an `rp::dashboard::Screen` registered with `add_screen`.

| React (view → tab) | Qt screen |
| --- | --- |
| Chat & Memory → Chat / Memory / Journal | `ca-chat`, `ca-memory`, `ca-journal` |
| Work → Dashboard (overview, timeline, activity) | `ca-overview` |
| Work → Dashboard → Orion topology, 3D | `ca-topology` (QOpenGLWidget or Quick; Q2) |
| Work → Tasks / Board + Branches | `ca-tasks`, `ca-board` |
| Operations → System, Usage, Tools, Wakes, Scorecard | `ca-ops` (five tabs) |
| Orchestrate → Setup & Config + Remote, Schedule, Channels | `ca-orchestrate`, `ca-schedule`, `ca-channels` |
| Orchestrate → Terminal Grid (+ llama.cpp form, browser pane) | `ca-terminals` |
| TaskTab, ApprovalPanel, OsToolApprovalModal | dialogs in `ca-orchestrate` |
| Settings window (11 tabs) | `ca-settings`, which becomes the agents' settings home after the merge |

**Screens that overlap with RP after the merge:**
- **`ca-tasks` and RP `tasks`.** They stay apart: RP tasks are overseer review items, and CA tasks are agent workflows.
- **`ca-overview`.** It becomes a section of RP Overview.
- **The bus.** The two bus views merge (§6).

## 6. Memory, bus and the D8 design

The design (v0 sketch) has four tiers:

- **T0, working:** the agent's own context.
- **T1, episodic:** an append-only SQLite store with FTS5 and vectors, holding every log, transcript, bus message, commit and run.
- **T2, semantic:** CA's memory module, extended with research-graph edges.
- **T3, salience:** a small per-agent neural net.

How the migration supplies each tier:

- **T2.** The port of hub memory (memories, tiers, vectors, `memory_links`) is T2. `memory_links.relation` is free text, so the design's edge types (`cites`, `builds_on`, `contradicts` and the rest) need no schema change. The node kinds become a `kind` value on memories.
- **T1 sources.** CA already captures transcripts from 10 harnesses, has `bus_entries`, and stores messages. RP has the JSONL bus (`ci/agent/bus_event.schema.json`) and git history. Lane M1 builds the T1 store and the ingesters, as design phase 1, but only if Cross wants it inside this migration.
- **Bus.** RP's JSONL bus is the shared format:
  - `bus_entries` maps onto it: `from`=`agent`, `type`=`topic`, `task`=`task_id`, and `refs` includes `issue_ref`.
  - The JSONL file is the record; SQLite is a rebuildable index.
- **Read path.** The design's prefetch and on-demand queries go through the Track W M14 MCP server (`memory_*`, `wiki_*`, `msg_*`), written in Python.
- **Out of scope.** T3, consolidation, the approval queue and the benchmark are research work. They get a seam (the memory worker's interface), not a lane.
- **Already landed.** The `agent/rogue-play-memory-cli` merge (`da1468c4`) lets RP agents write hub memory through `ca`. P13 keeps that working.

## 7. What a rewrite must still read

Each invariant gets a golden fixture, recorded in lane P1 from the Rust code while it still runs, and a test in the lane that ports it.

| Invariant | Test |
| --- | --- |
| `hub.db` schema, 36 `CREATE TABLE`s plus indexes and the M9 version gate | The `sqlite_master` dump matches; Python opens a Rust-written DB and Rust opens a Python-written one |
| Audit hash chain | Byte-identical chain on the same events; `ca audit verify` passes on both sides |
| Sync snapshot and merge format | Rust snapshots import in Python and round-trip; three-way merge cases match |
| Stored vectors | Same embedder: cosine ≥ 0.9999 against stored rows. Otherwise a reindex lane that re-embeds everything |
| Keyring entries | Same service and account names; a stored Rust credential reads in Python |
| `settings.toml` | Load and save keep every key; Rust-written files load in Python. Comments may be lost with `tomli_w` (Q3) |
| Port 5555 JSON lines, A2A JSON-RPC | Recorded transcripts replay with identical responses; the Android unit tests are unchanged |
| `ca` CLI | Golden stdout and exit codes per subcommand |
| Command outputs | A golden JSON per command family on a fixture hub; route output must match |

## 8. Lanes

Each lane is one branch. The Python, C++ and Rust test suites all stay green throughout, because the Tauri app keeps working until R2.

| Lane | Scope | Tests |
| --- | --- | --- |
| P0 | ADR 0004 (C++/Python boundary; supersedes ADR 0003); dependency and licence report (Q3); confirm the 59 uncalled commands | doc-link check; licence list from package metadata |
| P1 | Golden fixture recorder (test-only Rust) for every §7 invariant | fixtures regenerate byte-identically twice |
| P2 | `control/` skeleton per Q1: route table, accounts and audit, `/health`, `/ca/events` ring buffer | route table, cursor order, 410 on overrun, held poll doesn't block `/health` |
| P3 | `dashboard/` shell per Q1: copied from RP at a pinned commit, drift check, Agents group, Server screen | Qt-free core ctest; offscreen smoke |
| P4 | Python store core: open `hub.db`, schema gate, agents, workspaces, settings read | schema and settings fixtures |
| P5 | Memory: memories, links, vectors, search; `memory/` worker; `/ca/memory` | vector and command fixtures; FTS and hybrid ranking cases |
| P6 | Messaging, channels, wakes, journal, audit chain | audit chain bytes; messaging fixtures |
| P7 | Workflow tasks, budgets, roles, oversight, schedule, trigger | fixtures; 403 on `ANY` for overseer routes |
| P8 | Harness adapters: spawn, stop, relaunch, the 10 capture parsers, presence, Claude Channel | parsers against recorded transcripts; spawns against fake CLIs |
| P9 | Spend, quota, health, system snapshot | recorded HTTP responses; no live provider calls |
| P10 | Credentials and keyring, settings write, creative tools and external MCP config writers, MCP client | keyring and `settings.toml` fixtures |
| P11 | Orchestrator and LLM clients (`run_agent_task`, markers, write bridge) | marker and write-bridge cases ported from the Rust tests |
| P12 | Sync | snapshot and merge fixtures; scripted cloud transports |
| P13 | `ca` CLI in Python | golden stdout per subcommand |
| P14 | Port 5555 (`0.0.0.0` per D5) and A2A | wire transcripts; Android smoke |
| S1 | `ca-chat`, `ca-memory`, `ca-journal` | offscreen smoke; screenshots under `~/RoguePlay-Data/screenshots/ca-*` |
| S2 | `ca-overview`, `ca-ops`, `ca-tasks`, `ca-board`, `ca-schedule`, `ca-channels` | same |
| S3 | `ca-orchestrate`, `ca-settings` | same |
| S4 | `ca-terminals`: C++ PTY + the terminal widget (D4), browser pane | PTY round trip; resize; exit code |
| S5 | `ca-topology` (Q2) | offscreen render smoke |
| G1 | GraphQL spike (D3): SDL for three families, a Qt client sketch, subscriptions vs the long-poll | written report; no route changes |
| M1 | T1 episodic store and ingesters (D8 phase 1), if Cross wants it here | ingest-replay determinism |
| R1 | RP docs: the port 5555 exception to the loopback rule (D5) | path-lint, docs |
| R2 | Delete Tauri, React and Rust (needs every fixture test green and Cross's go) | full Python, C++ and Android suites |

**Order:**
1. P0 and P1 first.
2. P2 to P4 can then run side by side.
3. P5 to P14 follow in the listed order, each after its store dependencies.
4. Each S lane starts once its routes exist.
5. G1 and M1 may run at any time.

## 9. What I checked and what I did not

**Checked:**
- The command count, by parsing `invoke.rs`.
- Events, by grep.
- Line counts, with `wc -l` per module.
- That only the terminal grid and the llama.cpp form use a PTY, by grep.
- Installed packages: `python3` imports, RP's venv metadata, `apt-cache show`.
- That FTS5 works in stdlib `sqlite3`.
- That the MiniLM model is cached.
- That `memory_links.relation` is free text.

**Not checked:**
- Package licences, except `keyring`.
- Whether `onnxruntime` reproduces the Rust vectors.
- Anything built or run for the port.
