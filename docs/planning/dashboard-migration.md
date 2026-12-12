# Dashboard migration: Agent-Assistants onto the Rogue Play architecture

This is a plan only; no code has been written. It moves Agent-Assistants (CA) off Tauri 2, React 19 and Rust, and onto the architecture of Project Rogue Play's (RP) control dashboard: a native C++17 / Qt 6 Widgets shell over a Python loopback service. The goal is that the two apps can later become one, sharing agent memory, the agent bus, settings and the harnesses.

Version 3 follows Cross's answers of 2026-12-10 to D1–D8 and Q1–Q6 (§1, §2). The Rust logic is ported to Python and C++, checked against golden fixtures recorded from the Rust code while it still runs, and the Rust is deleted last. The work is split into lanes of one branch each. No questions are open; the first code lanes wait for Cross's go.

Base: CA `main` `6009fb9d`, RP `main` `664a31a0`. Branch `agent/claude-ca-dashboard-migration`. CA keeps its planning docs in `docs/moon/planning/`; this file can move there.

## 1. Decided

| # | Question | Cross's answer | What it means here |
| --- | --- | --- | --- |
| D1 | Language boundary | "Move the logic to C++ and Python" | All Rust is ported (§3). The Rust-daemon design of v1 is dropped. |
| D2 | Event transport | "Ok" | A cursor long-poll, `GET /ca/events?after=<seq>`, until the D3 spike reports. |
| D3 | API style | "We can explore GraphQL"; after the spike, "go with the JSON route" | Plain JSON routes only; no GraphQL ([graphql-spike.md](graphql-spike.md)). The memory graph view gets its own route in S1. |
| D4 | Terminal widget | "We can add a new dependency" | A terminal widget for the C++ terminal screen: libvterm or qtermwidget, both in apt (§4). Lane S4 picks one. |
| D5 | Loopback-only rule | "Lets break the loopback-only rule"; Q6: "the loopback rule is over-rule" | The rule is gone for every listener. Port 5555 binds `0.0.0.0` as today. Control and A2A get a host setting that defaults to loopback, so nothing opens to the LAN without being asked. A non-loopback control sends bearer tokens over plain HTTP; TLS is a later option. Lane R1 removes the rule from RP's docs and lifts the dashboard Server screen's loopback-only host check. |
| D6 | Data root | "Ok" | `$ROGUE_PLAY_DATA/ca/`; `CA_HOME` stays an override; existing data is copied, never moved. |
| D7 | Licence | "The code is literally all mine" | Both repos stay AGPL-3.0, and moved code can join RP's commercial track. The third-party report (lane P0) still runs. |
| D8 | RP memory design | `~/RoguePlay-Data/agent-scratch/research-memory/design.md` | A v0 scratch sketch. It names CA's memory module as its T2 tier, so memory is ported early (P5). §6 has the details. |

## 2. Decided in round two

| # | Question | Cross's answer | What it means here |
| --- | --- | --- | --- |
| Q1 | Where the new code lands | "I agree" | CA gets its own `control/` (`control/src/agents/`) and `dashboard/` (`dashboard/src/screens/agents/`), using RP's names. The shell is copied from RP at a pinned commit, with a drift check. CA control listens on port 8878 until the merge. |
| Q2 | VTuber, Telegram/Discord remote, GitHub board, browser pane, Orion 3D | "Lets port them" | All are ported: lanes P15 and S5. |
| Q3 | New dependencies | "Install all" | All are installed (§4): the Python packages and `sqlite-vec` by `uv sync`, and the two apt packages by Cross. |
| Q4 | `crates/tui` | "We can keep it" | It stays in Rust but stops linking `hub`; it becomes an HTTP client of CA control (lane T1). |
| Q5 | CA-only MCP servers | "Port them to Rogue Play's layout" | ableton, aseprite, clipstudio, unity and unreal become `mcp/<name>/src/server.py` (lane X1). |
| Q6 | Scope of D5 | "the loopback rule is over-rule" | See D5. |

## 3. Language split

**The rule:** Python owns state and anything that must outlive the window: the SQLite store, files, processes, provider and network calls, and the listeners. C++ owns the UI, Qt-free view models, and the interactive terminal.

**Why the terminal goes to C++:** in today's code, only the terminal grid uses a PTY (`pty.rs`, called from embedded relaunch and the llama.cpp form). Headless harness launches use plain pipes (`hub/src/bridge/*`, `hub/src/harness/*_spawn.rs`, the schedule trigger runner), and so do Android `StartTask` and wakes. So the PTY moves into the dashboard process: keystroke echo never crosses HTTP, and D2 stops mattering for terminals. The dashboard registers each PTY session with control, so presence still works.

**One behaviour change:** llama.cpp launches become a Python-supervised job rather than a PTY, so a server keeps running after the window closes.

| Today (measured lines, tests included) | Goes to |
| --- | --- |
| `crates/hub` 70,217: store 32,064, bridge 11,004, sync 7,995, settings 4,137, harness 2,584, secret 2,056, mcp 2,034, remote 1,916, a2a 1,545, schedule_trigger 974, github 826, os_tool 754, guardrails 638 | Python, `control/src/agents/` (stdlib), except memory (below) |
| `src-tauri/src` 34,750: commands 17,014, harness 7,775, client 3,648, agent 2,270, server 1,224, core 1,021 | Python (orchestrator, harness adapters, spend/quota/health, LLM clients, TCP 5555, A2A); C++ (PTY, browser pane) |
| Memory: `hub/src/store/models` memories, vectors, links | Python, with the vector work in a long-lived worker process (`control/src/agents/workers/memory/`, under the repo `.venv`) the way RP runs Cast, so the server stays stdlib-only. Sync encryption uses the same mechanism (`workers/sync/`) |
| `crates/cli` 4,059 (`ca`) | Python console script `ca`, with the same subcommands and output (RP agents already call `ca` for memory) |
| `crates/claude` 725 (Claude Channel) | Python |
| `crates/tui` 9,083 | Stays Rust, as an HTTP client of control (Q4) |
| `crates/mcp/*` 4,543 | Python, in RP's `mcp/<name>/src/server.py` layout (Q5) |
| React `src/` 50,500 (TS/TSX) | C++ Qt screens (§5) |
| `android/` (Kotlin) | Stays Kotlin, with the same wire protocol |

## 4. Dependencies (Q3, installed 2026-12-10)

The Python packages are in the worktree's uv environment (`pyproject.toml`, group `migration`; `uv sync`). The licences below come from the installed metadata.

| Need | Package | Version | Licence |
| --- | --- | --- | --- |
| Keyring entries | keyring | 25.7.0 | MIT |
| Writing `settings.toml` | tomli-w | 1.2.0 | MIT |
| MiniLM vectors | onnxruntime, tokenizers | 1.32.0, 0.23.3 | MIT, Apache-2.0 |
| vec0 tables in `hub.db` | sqlite-vec | 0.1.9 (Rust pins 0.1.8-alpha.1) | MIT or Apache-2.0 |
| Terminal emulation (D4) | `libvterm-dev`, `libvterm0`; `libqtermwidget6-2-dev`, `libqtermwidget6-2` (apt) | 0.3.3-3build1; 2.3.0-0ubuntu1 (`dpkg-query -W`) | libvterm: MIT (`src/unicode.c` under a permissive notice). qtermwidget: GPL-2+ for `Files: *`, with LGPL-2+ and LGPL-2.1+ files in `lib/` (`qtermwidget.cpp`, `kpty*`, `kprocess*`, `TerminalCharacterDecoder*`), BSD-3-Clause CMake files and public-domain `konsole_wcwidth`. Read from `/usr/share/doc/<pkg>/copyright`; the `-dev` and runtime files are identical |
| Full-text search for T1 | SQLite FTS5 | stdlib `sqlite3`, SQLite 3.46.1 | public domain |

**Smoke test:** the cached MiniLM ONNX model (`~/.coding-assistants/models/fastembed/`) loads with onnxruntime on CPU. Lane P1 found it reproduces the stored Rust vectors (§10).

`cryptography` 51.0.1 (Apache-2.0 or BSD-3-Clause) is already in the environment as a dependency of `keyring`. The sync port (P12) needs it for ChaCha20-Poly1305 and should list it directly.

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
| Work → Dashboard → Orion topology, 3D | `ca-topology` (QOpenGLWidget or Quick) |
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
| P0 | ADR 0004 (C++/Python boundary; supersedes ADR 0003); confirm the 59 uncalled commands | doc-link check |
| P1 | Golden fixture recorder (test-only Rust) for every §7 invariant | fixtures regenerate byte-identically twice |
| P2 | `control/` skeleton per Q1: route table, accounts and access log (not the `audit_events` chain, which is P6), `/health`, `/ca/events` ring buffer | route table, cursor order, 410 on overrun, held poll doesn't block `/health` |
| P3 | `dashboard/` shell per Q1: copied from RP at a pinned commit, drift check, Agents group, Server screen | Qt-free core ctest; offscreen smoke |
| P4 | Python store core: open `hub.db`, schema gate, agents, workspaces, settings read | schema and settings fixtures |
| P5 | Memory: memories, links, vectors, search; `memory/` worker; `/ca/memory` | vector and command fixtures; FTS and hybrid ranking cases |
| P6 | Messaging, channels, wakes, journal, audit chain | audit chain bytes; messaging fixtures |
| P7 | Workflow tasks, budgets, roles, oversight, schedule, trigger | fixtures; 403 on `ANY` for overseer routes |
| P8 | Harness adapters: spawn, stop, relaunch, the 10 capture parsers, presence, Claude Channel; the network sampler (`network.rs`, `net_samples.rs`) | parsers against recorded transcripts; spawns against fake CLIs |
| P9 | Spend, quota, health, system snapshot | recorded HTTP responses; no live provider calls |
| P10 | Credentials and keyring, settings write, creative tools and external MCP config writers, MCP client | keyring and `settings.toml` fixtures |
| P11 | Orchestrator and LLM clients (`run_agent_task`, markers, write bridge) | marker and write-bridge cases ported from the Rust tests |
| P12 | Sync | snapshot and merge fixtures; scripted cloud transports |
| F1 | Fold the 47 `_borrowed_*` helpers into their owners; keep one port each of handoff, guardrails and `rust_lines`; move the replay recorder into `golden_support` (after wave A) | the whole control suite and the golden replays, unchanged |
| P13 | `ca` CLI in Python | golden stdout per subcommand |
| P14 | Port 5555 (`0.0.0.0` per D5) and A2A | wire transcripts; Android smoke |
| P15 | Telegram/Discord remote clients, VTuber bridge (Q2) | scripted transports; binding store fixtures |
| T1 | TUI over HTTP: `crates/tui` drops `hub`, calls CA control (Q4) | existing TUI tests against a fake control |
| X1 | MCP servers ableton, aseprite, clipstudio, unity, unreal in `mcp/<name>/src/server.py` (Q5) | tool-list and call fixtures per server |
| S1 | `ca-chat`, `ca-memory`, `ca-journal`; the memory graph view reads a new `GET /ca/memory/graph?memory_id=&depth=` (nodes and links in one reply, in place of GraphQL) | offscreen smoke; screenshots under `~/RoguePlay-Data/screenshots/ca-*` |
| S2 | `ca-overview`, `ca-ops`, `ca-tasks`, `ca-board`, `ca-schedule`, `ca-channels` | same |
| S3 | `ca-orchestrate`, `ca-settings` | same |
| S4 | `ca-terminals`: C++ PTY + the terminal widget (D4), browser pane | PTY round trip; resize; exit code |
| S5 | `ca-topology` | offscreen render smoke |
| G1 | GraphQL spike (D3): SDL for three families, a Qt client sketch, subscriptions vs the long-poll | written report; no route changes |
| M1 | T1 episodic store and ingesters (D8 phase 1), if Cross wants it here | ingest-replay determinism |
| R1 | RP: remove the loopback rule from the docs; the Server screen accepts any host, warning on non-loopback (D5, Q6) | RP control and dashboard tests; path-lint |
| R2 | Delete Tauri, React and Rust (needs every fixture test green and Cross's go) | full Python, C++ and Android suites |

**Order:**
1. P0 and P1 first.
2. P2 to P4 can then run side by side.
3. P5 to P15 follow in the listed order, each after its store dependencies.
4. Each S lane starts once its routes exist; T1 once the routes it calls exist.
5. G1, M1, X1 and R1 may run at any time.

## 9. What I checked and what I did not

**Checked:**
- The command count, by parsing `invoke.rs`.
- Events, by grep.
- Line counts, with `wc -l` per module.
- That only the terminal grid and the llama.cpp form use a PTY, by grep.
- Installed packages and their licences, from metadata after `uv sync`.
- A MiniLM embedding on CPU, using the cached model.
- That FTS5 works in stdlib `sqlite3`.
- That the MiniLM model is cached.
- That `memory_links.relation` is free text.

**Not checked:**
- Anything built or run for the port itself (lanes P2 onward).

## 10. Lane P1 results (2026-12-10)

Golden fixtures for every §7 invariant are in `fixtures/golden/<area>/`, about 4.9 MB in total. Eleven units each recorded one area; an independent agent then verified each unit. All eleven passed; `cli` passed after one fix round. These findings change later lanes:

- **Vectors (P5).** Python reproduces the Rust vectors: the minimum cosine is 0.99999993 over 24 texts. To get that, Python must:
  - truncate at 256 tokens (`tokenizer.json`'s own setting); 128 or 512 drops the cosine to about 0.92–0.95;
  - mean-pool with the attention mask, with all `token_type_ids` zero and no query or passage prefix;
  - embed one text per call.
  A re-embed lane is not needed. Tie order in hybrid search is unspecified; the port must pick a fixed tie-break.
- **`hub.db` (P4).** All 36 tables exist; `memory_vectors` is the only virtual table (vec0). Stdlib `sqlite3` reads every table except `memory_vectors`. With `sqlite-vec` 0.1.9 loaded, Python reads, queries (KNN), writes and deletes the 0.1.8-alpha.1 table, and `integrity_check` stays ok. vec0 preallocates a 1.5 MiB chunk, so the seeded DB is stored in three parts with a manifest. Not covered yet: Rust opening a Python-written DB, and Python reading a WAL-mode DB.
- **Audit chain (P6).** One chain, `audit_events`. Each `event_hash` is the SHA-256 of compact JSON with sorted keys over 8 fields; the genesis `previous_hash` is null. Python must use `json.dumps(..., sort_keys=True, separators=(",", ":"), ensure_ascii=False)`; the default `ensure_ascii=True` breaks on non-ASCII paths. `fixtures/golden/audit/algorithm.md` has the details.
- **Sync (P12).** Blobs are ChaCha20-Poly1305: the nonce is bytes 6–18, and the AAD is bytes 0–6. A Python decrypt of a Rust blob worked. `fixtures/golden/sync/format.md` has the details. Not recorded: cloud backend request shapes.
- **Settings (P10).** `toml_edit` keeps comments only at top level and in `[storage]` and `[orchestration]`. `[harness.*]`, `[[profile]]` and `[[workspace]]` are rebuilt on every save. So Python compares parsed values, not bytes.
- **Wire (P14).** The real TCP handlers need a Wry `AppHandle`, so the session was recorded through a line-for-line copy of the dispatch code. TCP `CancelTask` and `SubmitInput` only emit events that nothing listens to; that is a bug today.
- **Uncalled commands (P0, `dashboard-migration-uncalled-commands.md`).** Of the 59:
  - 1 has a production caller: `run_agent_task`, from TCP `StartTask`;
  - 11 are called only from tests;
  - 47 have no caller.
- **Terminal widget (S4).** qtermwidget is mainly GPL-2+, and libvterm is MIT. Under GPL-2+, a shipped dashboard linking qtermwidget could not go on RP's commercial track. Recommendation: libvterm.
- **Gaps left open:**
  - **Terminal grid layouts** (6 commands): their logic lives only in src-tauri, so they need a src-tauri recorder.
  - **Private bridge stream parsers** (cursor, gemini, grok, hermes, kimi): hub does not export the `bridge` module.
  - **Audit payloads:** some writers' payload shapes were not recorded.
  - **Interactive and networked `ca` commands:** `tui`, `telegram run` and `discord run`.

## 11. Lanes P2 to P4 results (2026-12-11)

All four parts are merged: P2 control, P3 dashboard shell, P4 store core, and P4 settings read. Each part was checked by two independent agents, one for fidelity to Rust and one for the contract and safety rules.

| Check | Result |
| --- | --- |
| Control suite (`control/`) | 213 tests pass on Python 3.14 and 3.12 (1 skipped) |
| Dashboard (`cmake --preset debug`, offscreen ctest) | 12/12 pass. The drift check exits 1 when a verbatim file is edited |
| Full stack over HTTP, on a free port | The no-account mode makes every caller the overseer. With accounts, no token or a bad token gives 401, and a partner gets 403 on `/ca/settings/*` and 200 on `/ca/agents`. An agent rename emits `hub:agents-changed` on `/ca/events`, and a stale cursor gets 410 |
| Rust opening a Python-written `hub.db` | `ca agents` lists the agent Python wrote, and `ca audit verify` passes on 4 events. Rust adds `memory_vectors` on open and leaves `schema_version` at 3 |
| P1 re-record | Two `CA_GOLDEN_RECORD=1` runs left every fixture byte-identical |

**How things work now:**
- **The contract** is `control/src/agents/routes/__init__.py`. A family is one module that exports `ROUTES`, and modules are found by file name.
- **Bodies** use the Rust parameter names in snake_case (`agent_id`), not Tauri's camelCase invoke arguments.
- **Agent ids** go in the body or the query, not the path, because ids can contain `/` (for example `cross/claude`).
- **Events.** `GET /ca/events?after=<seq>&wait=<s>&boot=<id>`:
  - It returns `{boot, events, next}`.
  - The server keeps 1024 events and holds a poll for at most 25 s.
  - It returns 410 when the cursor's events were dropped, when the cursor is ahead of the server, or when `boot` does not match.
  - `control/README.md` has the full rules.
- **Accounts.** The server writes an access log at `<data root>/control/access.jsonl`. The dashboard reads its token from `<data root>/control/accounts.json`, or from the `CA_DASHBOARD_TOKEN` variable.
- **Host and port.** Control refuses a non-loopback `--host` until an account exists. On a wildcard bind it accepts IP-literal Host headers; hostnames need `--allow-host`. The dashboard defaults to port 8878, and only attaches to a server whose `/health` says `"service": "ca-control"`.
- **Pins.** Both `control/UPSTREAM.md` and `dashboard/UPSTREAM.md` pin RP at `bc8fe2c1`. After lane R1 lands in RP, re-pin both.

**Where Python differs from Rust on purpose:**
- Python refuses a `schema_version` newer than 3; Rust opens it.
- Python creates `harness_spend_keys` on open; Rust creates it lazily.
- Python runs migrations once per file per process; Rust runs them on every open.
- Python's audit writes use `BEGIN IMMEDIATE`, to avoid a deadlock between two writers in WAL mode.
- **Settings read uses `tomllib`.** A few TOML values that `toml_edit` accepts are rejected by `tomllib`, so the file reads as invalid and the defaults are served:
  - a time with second 60 (a leap second);
  - the year 0000.

  Only a hand-added key could hold such a value, so we accept this. Error text matches only for the recorded cases.

**What later lanes inherit:**
- **P5.** It adds `memory_vectors` and `meta.embedding_model` through `store.schema.add_memory_vectors`.
- **P6 and P8.** They need a per-row body limit, or a raw-body kind, in the contract; JSON bodies are capped at 64 KiB today.
- **P7.** It covers the replay of `hub_list_agents` with oversight.
- **P8.** It takes over `settings/harness_ids.py`. That module's `--version` probes run on the request thread with a 10 s timeout.
- **P10.** It builds on `SettingsStore.document` and keeps inline tables inline. These settings commands are not ported yet:
  - standing policy and danger;
  - `settings_list_audit_events`;
  - the credential and catalog commands;
  - `settings_schedule_trigger_status`.
- **The S lanes.** `ca-home` is a placeholder; the lanes replace it with the screens in §5.

## 12. Wave A results (2026-12-11)

Ten lanes are merged: P5 memory, P6 messages, P6 journal, P7 workflow, P7 roles, P7 schedule, P9 providers, P12 sync, X1 MCP servers and G1 GraphQL spike. Each lane had two verifiers (fidelity, contract and safety) and up to two fix rounds. Seven passed. P5, P7 schedule and P9 still had findings, and those were fixed after the merge (commit `daa8f24d`):

- **Request bodies are read as `serde_json` reads them.** NaN, Infinity, numbers that overflow an f64, lone surrogates and more than 127 levels of nesting are a 400, `request body is not valid JSON: <reason>`, before any route runs. Over HTTP, this closes the schedule findings (NaN handoff metadata stored as null, a surrogate trigger path giving a 500) for every route at once. The trigger also refuses non-UTF-8 paths itself, as Rust does, for the CLI, and never leaves a temp unit file behind. The reader is `control/src/agents/serde_json.py`; wave B lanes read all outside JSON with it. Route-level number and Unicode checks are now tested by direct call. This changes the error text of every bad-body 400; it is listed for Cross in §12's questions.
- **Provider parsing** refuses nesting past `serde_json`'s limit before `json.loads` can recurse, and splits and trims whitespace as Rust does.
- **Memory Unicode tables** (word splitting and lowercasing) are generated from this machine's `rustc` (Unicode 17) by `control/tools/unicode/generate.py`. A test compares every code point when `rustc` is installed, and fails if `rustc` moves to a new Unicode version: rerun the generator then. The verifiers' own repros (the P9 depth, HTTP and whitespace scripts, the P5 lowercase and Unicode Ext-J link-score cases, the P7 surrogate trigger) were rerun on the merged branch and now give Rust's answers.

| Check | Result |
| --- | --- |
| Control suite | 778 tests pass on Python 3.14 and 3.12, with `CA_WORKER_PYTHON` set (1 skipped) |
| Routes | 154 rows in `python3 -m src.main routes` |
| Dashboard | Builds; ctest 12/12; drift check exits 0 |
| `tools/verify/run.py` | All pass except `npm test`, which cannot import `three` (fails on main too) |
| Python writes, Rust reads | Over HTTP, Python wrote 2 memories with 2 vectors (384 floats each), a message, a journal line, a wake and a task. `ca memory list`, `memory search`, `memory semantic-search` (it reads the vec0 rows Python wrote; vector parity itself rests on the P1 golden vectors), `msg list`, `task list` and `agents` all read them. `audit verify` passed but checked 0 events, so it says nothing about wave A's audit writers |

**Accepted differences from Rust:**
- A provider HTTP response that does not decode gives Python's JSON error text in the quota `detail`; Rust gives reqwest's `error decoding response body for url (...)`. Only the display text differs: the row is unavailable either way.
- The quota refresh route is `POST /ca/providers/quotas/refresh` (plural); one worker's notes said `quota`.

**Not ported yet:**
- **The network sampler** (`commands/system/network.rs` and `crates/hub/src/net_samples.rs`, about 850 lines). `system_snapshot` writes no network samples, so Team Scorecard T6 has no data. Proposed for P8.
- **47 `_borrowed_*` helpers in 13 files.** Lanes ported another lane's query privately rather than wait for it. There are also two pairs of duplicate ports: `schedule_handoff.py` / `tasks_handoff.py` and `schedule_guardrails.py` / `tasks_guardrails.py`. Proposed lane **F1** folds each helper into its owning module and keeps one port of each pair. It also moves the replay recorder from `test_messages_replay.py` into `golden_support.py`.
- **X1's Python MCP servers** need a P5 `MemoryBackend`, and a pydantic-core wheel for Python 3.14, before they replace the Rust ones.

**Cross's answers (2026-12-11):**
1. The bad-body error text stays ("sure").
2. GraphQL: Cross asked "why not add GQL?", read the spike's costs (graphql-spike.md §6), and chose "go with the JSON route". No GraphQL; S1 adds `GET /ca/memory/graph`.
3. Lane F1 runs before wave B ("Yes").
4. The network sampler goes to P8 ("Sure, why not").
5. The 10 wave A worktrees and branches are removed ("Yes please").

**Lane F1 (2026-12-11, merged `76391b6c`).** All 47 `_borrowed_*` helpers now call their owning modules; `roles_borrowed.py`, `tasks_borrowed.py` and `tasks_serde.py` are gone. One copy each of the guardrails (`store/guardrails.py`), the handoff filter (`store/handoff_filter.py`), `rust_lines` (`store/text.py`), `f64_display` (`store/jsontext.py`) and the route body checks (`routes/_body.py`). Three helpers with no owner yet are parked under their Rust names: `store/slice_stamp.py`, `store/harness_sessions.py` and `harness/{kimi,hermes}_spawn.py` (P8 takes the last two). The replay recorder is shared in `test/golden_rec.py`. `test/test_stack_integration.py` runs the HTTP round trip; with `CA_RUST_CA_BIN` set, it also checks the Rust `ca` reads it back, offline. 795 tests pass on 3.14 and 3.12 (3 skipped); `routes` output is byte-identical.

## 13. Lane R2 results (2026-12-11)

The Tauri app, the React UI and the replaced Rust crates are deleted (base `fd1d01ee`, where every fixture test was green). 844 files went: `src-tauri/` (176), `src/` (275), `crates/hub` (309), `crates/cli` (35), `crates/claude` (6), the five ported servers in `crates/mcp` (15 of its 30 files), the Vite, TypeScript and npm root files, `public/`, `tests/e2e/`, the sidecar staging action and scripts, `tools/bench`, and the Tauri-only verify checks (`ipc.py`, `schema.py`, `units.sh`). The Rust sources stay readable at `fd1d01ee`.

- **Cargo.** The workspace is `crates/tui` alone. `Cargo.lock` was pruned offline to 124 packages, all at their old versions. `crates/tui` gained a `ca-tui` binary, because the Rust `ca` that linked it is gone; Python `ca tui` runs it (`$CA_TUI_BIN`, else `ca-tui` on `PATH`).
- **Consumers fixed first.** The A2A card-version test read the deleted `src-tauri/Cargo.toml`; it now reads the Android `releaseVersionName`, which `just release::bump` sets together with `a2a.VERSION`. The Claude Channel's Rust-bridge hint and docstrings were corrected. `.codex/config.toml` now launches `mcp/claude/bin/coding-assistants-claude-channel`. `mcp/bridge/record_rust.py` is gone; the MCP transcripts are fixed inputs now.
- **CI and tooling.** GitHub, Forgejo, Gitea and GitLab now run the control suite on 3.12 and 3.14, the Claude Channel and MCP server tests, the dashboard build with offscreen ctest and the drift check, and Android. The npm, Tauri, desktop-release, benchmark, and Rust TUI (`cargo fmt` / `clippy` / `test`) jobs were dropped; the TUI source stays until the C++ replacement lands. `release.yml` keeps the Android job. pre-commit, the just recipes, the dev container and the issue templates were updated to match.
- **Held under the stop clause (fix round 1).** The Rust MCP servers with no Python port (`blender`, `krita`, `godot`, `opentoonz`, with `core` and `bundle`) were restored as source in `crates/mcp`, excluded from the Cargo workspace; they do not build here (`core` links the deleted `hub`). Settings > Creative Tools now finds the five ported tools through `mcp/bin/coding-assistants-mcp` (same command line as the bundle; it runs `uv run --project mcp/<tool> python mcp/<tool>/src/server.py` in the caller's working directory) when no `coding-assistants-mcp` is on `PATH`; the four held tools resolve only from `PATH`. Fix round 1 also made `ca-tui` take non-UTF-8 paths and clap's `requires` rules, split `crates/tui/src/control/mod.rs` under the 500-line cap, tied the A2A card version to `just release::bump`, and fixed the dev container, the dependency policy and the plugin READMEs.
- **Docs.** README, DEVELOPMENT, TESTING, TROUBLESHOOTING, RELEASE_CHECKLIST, CONTRIBUTING and `verification_suite.md` were rewritten. ARCHITECTURE, SECURITY, DEPENDENCIES, TUTORIAL and two acceptance lists got a "historical" banner. Roadmaps, ADRs and the changelogs stay as history.

| Check | Result |
| --- | --- |
| Control suite, 3.14 inside `unshare -rn` | 2354 tests pass, 7 skipped (5 because `unshare -r` runs as root, plus the two opt-in Rust/DB-out checks), with `CA_WORKER_PYTHON` set (without it a fresh worktree skips the worker tests); the base's 2335 plus 19 new, one renamed (`test_card_version_is_the_release_version`) |
| Control suite, 3.12 worker venv | 2354 tests pass, 3 skipped |
| `mcp/claude` | 65 tests pass on 3.14 and 3.12 |
| MCP servers (`uv run --offline ... pytest`) | `bridge` 30, ableton 25, aseprite 15, clipstudio 94, unity 24, unreal 24: all pass |
| `mcp/godot` (lane G) | Rogue Play's eight godot tools merged into it (in-process, `LocalTool` in `bridge`): godot 59 pass, 2 skipped (live Godot/GIMP, opt-in); bridge 57 pass, 1 skipped; the other eight servers unchanged |
| Dashboard | `cmake --preset debug`, build, offscreen ctest 42/42; `check_upstream_drift.py` exits 0 |
| `cargo test --offline --locked -p tui` | 75 pass, 1 ignored (needs a live control); `fmt --check`, `clippy -D warnings` and the source-length check clean |

**Open (for Cross):** all but the last item were closed after R2 (section 15).
- ~~Held creative-tool servers~~, ~~MCP memory~~ and ~~`.agent/AGENTS.md`~~: done.
- `docs/website/src/data/docs.json` is a stale generated snapshot that nothing imports.

## 14. Seams still unported (lane WIRE-SEAMS)

A serving control installs the real function behind every seam it can (`src.agents.seam_wiring`, a start and stop hook; a test's own fake is never replaced). `control/test/test_seams_wired.py` measures a running control and fails for any stub missing from this table, which is its `ALLOWED_UNPORTED`. These answer 501. Lines count the Rust functions a port needs (`git show fd1d01ee:<path>`), tests excluded.

| Seam | Rust path | Lines | What depends on it |
| --- | --- | --- | --- |
| `bridges.deliver_codex_task` | crates/hub/src/bridge/channels/chat/mod.rs 98-250, turn.rs 1-175, reply.rs 1-63 (app-server JSON-RPC turn, reply routing) | 385 | POST /ca/harness/inject with a task for a live managed session (Codex) |
| `tasks.remote_peer_dispatch` | crates/hub/src/peer.rs and store/tasks/mod.rs 263-318 (TCP delegation, pairing token) | 225 | workflow steps with a `peer`: creating and advancing a task refuse them with 501; they change the audit order the workflow goldens pin |
| `episodic.seams.consolidate` | none (D8 design phase 4, not a Rust port; owned by the episodic lane) | 0 | T1 to T2 consolidation of episodic events |

## 15. After R2 (2026-12-11)

| Step | Result |
| --- | --- |
| X2 | All nine creative tools run from `mcp/` through `coding-assistants-mcp`: blender, krita, godot and opentoonz were ported from the Rust crates (`crates/mcp` deleted). `remember` and `recall` use the hub through `HubMemoryBackend`. `~/.local/bin/ca` is a launcher for the Python CLI; the Rust binary is kept as `ca.rust-2026-11-29`. `src-tauri/` leftovers deleted. |
| L | Control serves the five settings routes the TUI waited for (`PATCH /ca/settings/tui`, `POST /ca/settings/danger/reset-workspace`, `GET /ca/settings/backups`, `POST /ca/settings/backups/restore`, `POST /ca/settings/quarantine`; all OVERSEER) and `pending.rs` is gone. `POST /ca/episodic/ingest` writes one `approved` audit row and publishes `episodic-changed` when it added events. |
| W | Control, one-shot `ca task` commands and `ca msg tag --dispatch` share the installed functions. The three unported seams in section 14 still return 501. |
| Layout | `mcp/bridge/src/` is flat (no `mcp_bridge` folder); `mcp/godot` and `mcp/claude` replace `godot_editor` and `claude-channel` (the executable, routes and Python package keep their names). RP's `mcp/_common` became `mcp/bridge` the same way, and its `runtime` and `tool_discovery` modules are in CA's `bridge`, so the two trees merge by union. `mcp/godot` also serves Rogue Play's eight godot tools in-process; RP's `mcp/godot` is superseded by it at the merge. |

| Check (CA `main`) | Result |
| --- | --- |
| Control, 3.14 inside `unshare -rn` / 3.12 | 2550 tests pass, 7 / 3 skipped |
| MCP servers | bridge 57 (1 skipped), ableton 32, aseprite 16, blender 35, clipstudio 95, godot 59 (2 skipped), krita 36, opentoonz 63, unity 25, unreal 25, claude 65 |
| Dashboard / TUI | ctest 42/42, drift 0; `cargo test --offline -p tui` passes |
| Not run | CI workflows, Android, the docs website build, any lane server against a live app |

## 16. Moving Rogue Play's app into this repository (started 2026-12-11)

Goal: this repository becomes a submodule of Rogue Play (RP), so RP's `dashboard/`, `control/`, `mcp/`, `common/` and `ci/agent` move here. Decided with Cross: RP's screens come too, history is kept (`git subtree split`), the mount point is decided later. `game/`, `pipeline/`, `harness/`, `generation/` and `docs/` stay in RP.

| Step | State |
| --- | --- |
| `common/` | Done on `agent/claude-ca-common`: eight commits imported, 51 tests pass. `repo_root()` is the host repository (`ROGUE_PLAY_HOST_ROOT`, else the superproject of a submodule, else this root); `app_root()` is this code's own root. See `common/UPSTREAM.md`. |
| `harness` imports | RP's `control/` imports `harness` only from 20 tests (`control/test/test_style_lab_*.py`, `test_gpu_env.py`, `conftest.py`). They belong in RP's `harness/test/`; move them before importing `control/`. `control/src` imports no `harness`. |
| `pipeline`, `infra` imports | One production import: `control/src/dashboard/bench/annotations.py` (to read). Four test files stay in RP. |
| `math` | Not a dependency: RP's `math/` is Lean, and the grep hits were the standard library. |
| Same-name MCP servers | `blender`, `krita`, `opentoonz` exist in both trees as different servers; each needs a merge like `godot` had. |
| Cutover | RP's `control/` calls `common.paths.repo_root()` 53 times and expects the RP checkout. RP then needs `common/` re-exported from this submodule (or on `PYTHONPATH`) and `ROGUE_PLAY_HOST_ROOT` unset, so the superproject rule applies. A freeze on RP's `dashboard/`, `control/` and `mcp/` is needed while the history import runs. |

## 17. Union import of RP's app (2026-12-12)

RP's `dashboard/`, `control/`, `mcp/` and `ci/agent` were imported with history (`git subtree`, pin `f9e43f93`, RP tag `ca-import-pin`, the three agent branches combined), then merged file by file against the earlier pin `bc8fe2c1`. Worked as three swarm waves of lanes with two verifiers each; not pushed.

| Area | Result |
| --- | --- |
| Dashboard | One app, `ca_dashboard`; one control server and one port (default 8878). First screen is Overview; the CA screens sit in a last "Agents" group. `UPSTREAM.md` re-pinned; the drift check passes. ctest 180/180 on a standalone CA; the 20 tests that seed RP data (`dashboard_sandbox_e2e`, `screen_token_*`) skip with a reason unless `ROGUE_PLAY_HOST_ROOT` names an RP checkout, where they pass. |
| Control | One server serves CA's `/ca/` routes and RP's routes. RP-only routes answer 503 on a non-RP host. RP's accounts file is copied once into CA's store (`<data root>/control/accounts.json`) and never read in place. `/health` keeps CA's open rule on loopback (RP answered 401 to a bad token). 3375 tests pass standalone on 3.14 and 3.12 (319 skipped, each naming what is missing); with an RP host 3483 (3.14) and 3441 (3.12) pass. `control/test/rp_host.py` declares host dependencies. |
| MCP | 14 suites pass on 3.12 (blender, krita, opentoonz extended with RP's headless tools; inkscape, media, colab, comfyui added). Settings > Creative Tools lists 13 rows. Live tests against real apps are opt-in (`CA_BLENDER_LIVE`, `CA_MCP_KRITA_LIVE`). |
| Dependencies | Root `pyproject.toml` has a `dev` group: pytest, PyYAML, jsonschema, hypothesis, `google-colab-cli==0.8.1` (3.12+). |
| Remote servers | `McpServerEntry` has an optional `url`; each client config gets its own remote form. Tripo Studio (hosted 3D, OAuth) is in the external catalog, off by default. The in-app MCP client never lists or calls a remote server. |

Open: RP's cutover (re-export `common/`, a `ci/` shim, freeze RP's `dashboard/`, `control/`, `mcp/`); a CI job with `ROGUE_PLAY_HOST_ROOT`; the unclosed `Popen` pipes in `previews.py` and `bridge/jobs/worker.py` (ResourceWarnings at thread exit); the CA-origin `test_listeners_tcp` port-reuse flake and one unidentified transient failure on 3.12; the 3 hybrid tests that need `harness` stay RP-side; `find_system_binary` in `mcp/bridge/src/tool_discovery.py` falls back to PATH when an override names a missing file. Not run: CI workflows, Android, the docs website build, any server against a live app, `cargo`, Python 3.14 MCP suites (no cp314 wheels offline).

### Running the host-mode control suite

From the app checkout, run `uv sync --frozen --group dev --python 3.12`, then
`cd control` and run `ROGUE_PLAY_HOST_ROOT=/absolute/path/to/Project-Rogue-Play PYTHONPATH=. ../.venv/bin/python -m pytest -q test`.
The GitHub workflow **Control with Rogue Play host** runs the same suite on manual dispatch from the default branch.
Configure the `rogue-play-host` environment with the host repository slug in `ROGUE_PLAY_HOST_REPOSITORY`,
its approved commit SHA in `ROGUE_PLAY_HOST_REVISION`, and a read-only host credential in
`ROGUE_PLAY_HOST_READ_TOKEN`. Test logs stay on the ephemeral runner.

### Post-import sync and Rogue Play mount

The post-import baseline is Rogue Play commit `3f5c24db3c3fdcdf866b19837a9f73037ed10fc3`.
The original `ca-import-pin` identifies the earlier history import. The incremental merge
carries the bus task API, activity charts, GPU-test isolation, and the Rogue Play Android
companion. That companion has its own Gradle root at `android/rogue-play/`.
The Agent Assistants Android app continues to build from `android/`.

Rogue Play mounts a pinned app revision at `submodules/coding-assistants`. Shared app
changes belong in this repository. Rogue Play keeps the host-specific test fixtures,
datasets, and its own credentials.
