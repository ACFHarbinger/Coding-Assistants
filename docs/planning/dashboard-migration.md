# Dashboard migration: Coding-Assistants onto the Rogue Play architecture

This is a plan only; no code has been written. It moves Coding-Assistants (CA) off Tauri 2 + React 19 and onto the architecture of Project Rogue Play's (RP) control dashboard: a native C++17 / Qt 6 Widgets shell that talks to a loopback service on `127.0.0.1:8877`. The aim is that the two apps can later become one, sharing agent memory, the agent bus, settings and the harnesses. Business logic stays in Rust behind a loopback API. The React front end is replaced screen by screen with Qt screens. The work is split into lanes of one branch each. Section 1 lists the decisions that need Cross's answer before any lane starts.

Base: CA `main` `6009fb9d`, RP `main` `664a31a0`. Branch `agent/claude-ca-dashboard-migration`. The brief named `docs/planning/`, but CA keeps its planning docs in `docs/moon/planning/`. This file can move there if Cross prefers.

## 1. Decisions for Cross

| # | Question | Recommendation |
| --- | --- | --- |
| D1 | Language boundary | Keep all CA logic in Rust in a new headless daemon, `crates/hubd`. Control on 8877 proxies `/ca/*` to it. See §2. |
| D2 | Event transport (control has no streaming today) | A cursor long-poll, `GET /ca/events?after=<seq>`. The PTY lane measures keystroke echo, and if p95 exceeds 50 ms it asks for a direct socket exception. |
| D3 | ADR 0003 deferred the daemon split until an API shape (RA1, GraphQL) existed; RA1 no longer appears in any roadmap | Record plain loopback JSON in RP's route-table style as that shape, in a new ADR 0004. |
| D4 | Terminal grid needs a terminal-emulator widget, which is a new dependency | Choose between a vendored widget (licence check needed), an external terminal (`hub_relaunch_harness_in_terminal` already does this) or a read-only tail. Recommendation: the external terminal plus a tail first; decide on an embedded widget later. |
| D5 | Port 5555 binds `0.0.0.0`, but RP is loopback-only | Keep it in hubd, off by default, with its own pairing token. It is never proxied through 8877. See §6. |
| D6 | Whose data root wins | `$ROGUE_PLAY_DATA/ca/` (default `~/RoguePlay-Data/ca/`), with `CA_HOME` kept as an override. See §5.3. |
| D7 | Licence for code moving into RP | This needs Cross's answer, not mine. See §7. |
| D8 | The "RP agent memory design" named in the brief | I found none in RP (all branches), in RP's data root, or in CA's `docs/moon/` designs, proposals or research. Which file or branch is it? Until I know, §5.2 uses the RP JSONL bus and CA's Track W wiki (memory.md M10 to M14). |

## 2. Target shape and the language boundary

```
Qt dashboard (RP shell, C++17)
   └── src/net ApiClient ──HTTP──► control :8877 (Python stdlib)
                                     ├── RP routes (unchanged)
                                     └── /ca/* ──UDS──► hubd (Rust, tokio)
                                                         ├── hub crate (SQLite, memory, messages, sync, audit chain)
                                                         ├── orchestrator, harness adapters, spend/quota/health
                                                         ├── PTY sessions, llama.cpp launcher
                                                         └── opt-in listeners: TCP 5555 (Android), A2A 8766
```

**What stays Rust:** all of it. This means `crates/hub` (70k lines), the 35k lines of `src-tauri/src` minus the Tauri shim, the harness adapters, spend, quota and health, the orchestrator, PTY, and the 5555 and A2A listeners. The code moves from `src-tauri` into `crates/hubd` (new). `src-tauri` keeps only `lib.rs`, `invoke.rs`, `bus.rs`, `browser_pane.rs` and `tray.rs` until it is deleted in the last lane.

**Who starts hubd:** control starts it on the first `/ca/*` call, if it is not already running, the same way the dashboard's Server screen attaches to or starts control. While hubd is down, `/ca/*` answers `503 {"error": "hubd not running"}`, and the CA screens show that state in the status strip.

**Why the boundary sits here:**

- **Rust stays the owner of the data.** A Python port would re-implement 105k lines of tested Rust: the SQLite schema, sync merge, the audit chain and vector search. PyO3 would put a cargo-built extension inside a stdlib-only server and tie control's releases to cargo builds. A daemon is also what the CLI, the TUI and Android need anyway (platform.md P7, "extract only after a second client requires it"; the Qt dashboard is that second client).
- **The dashboard still talks only to 8877.** RP's rule holds: the dashboard keeps one origin, one bearer-auth gate (`accounts.py`) and one audit log. Control authenticates the call, records the audit row, then forwards it over a Unix socket with `X-CA-Account` and `X-CA-Role` headers. hubd binds only that socket (mode 0600), so it can trust those headers.
- **The cost is one proxy hop and ~200 lines of stdlib Python** (`http.client` over `AF_UNIX`). Control already runs on `ThreadingHTTPServer`, so a held long-poll does not block other routes.
- **The seam already exists.** `hub::bus::InProcessBus` (P1, landed) already feeds two subscribers, the Tauri forwarder and the TCP fan-out. hubd adds a third: a ring buffer with sequence numbers that backs `/ca/events`.

## 3. Tauri command → loopback route

There are 267 registered commands (`src-tauri/src/invoke.rs`, counted by parsing the `generate_handler!` list).

**Naming rule:** `/ca/<family>/<noun>`. Reads use `GET`, creates `POST`, partial updates `PATCH`, deletes `DELETE`, and actions `POST …/<verb>`. Request and response bodies stay exactly the serde types used today, so no schema changes in the first pass.

**Roles:** commands that change settings or credentials, or are listed under Danger, sync trust, oversight, roles, `os_tool` approve or audit approve, are `OVERSEER`. So is every route that runs a process or touches a path: `pty_*`, `hub_run_os_tool`, `read_file_absolute`, `hub_save_attachment_to_path`, `launch_llamacpp_server`, `hub_mcp_client_call`, and harness start, inject and relaunch. Over Tauri only the local user could call these; over HTTP any account could. Everything else is `ANY`.

| Family (module) | n | Route prefix | Commands |
| --- | --- | --- | --- |
| task (lib) | 3 | `/ca/run` | run_agent_task, cancel_task, submit_user_input |
| resources/workspace (lib) | 7 | `/ca/workspace` | get_agent_resources, get_resource_content, read_file_absolute, list_agent_config_files, bootstrap_workspace, validate_workspace_path, detect_agent_processes |
| models (lib) | 1 | `/ca/models` | get_available_models |
| listeners (lib) | 5 | `/ca/listeners` | start/stop_tcp_server, start/stop_a2a_server, get_server_ip |
| pty | 5 | `/ca/pty/<id>` | pty_spawn, pty_write, pty_resize, pty_kill, pty_session_status |
| llamacpp | 1 | `/ca/llamacpp` | launch_llamacpp_server |
| endpoint link/auth/health | 6 | `/ca/endpoint` | endpoint_link_connect/disconnect/health, endpoint_credential_status/set/clear |
| browser_pane | 4 | n/a, done in Qt | browser_pane_open/place/navigate/close (QWebEngineView, already an RP dependency) |
| store | 6 | `/ca/agents` | hub_init, hub_get_data_dir, hub_list_agents, hub_set_agent_display_name, hub_set_agent_role, hub_upsert_agent_card |
| oversight | 5 | `/ca/oversight` | hub_set_oversight_role, …_exception_authority, hub_grant/revoke_oversight_exception, hub_graduate_trial |
| avatar, vtuber | 6 | `/ca/agents/<id>/avatar` | hub_set/clear_agent_avatar, hub_read_avatar_preview, hub_set_agent_animated_avatar, hub_test_vtuber_bridge, hub_forward_vtuber_speech |
| memory | 19 | `/ca/memory` | hub_write/update/list/delete/promote/mark_stale memory; search plain/semantic/hybrid; reindex vectors; compact, consolidate; link/unlink/list links, related, for_topic, suggest/apply links |
| messaging | 36 | `/ca/messages`, `/ca/channels`, `/ca/wakes`, `/ca/sessions`, `/ca/audit`, `/ca/export` | every `messaging::hub_*` command (send/poll/list/mark read, channels, wakes and wake policy, team and work sessions, journal, export, purge/age-out, audit approve/quarantine) |
| goal_counts | 1 | `/ca/messages/counts` | hub_tagged_send_counts |
| sync | 17 | `/ca/sync` | every `hub_sync_*` command |
| workspaces | 3 | `/ca/workspaces` | hub_list/save/delete_workspace |
| harness sessions (commands, relaunch, stop, presence) | 19 | `/ca/harness` | hub_start/inject/register… harness, the managed start/relaunch(terminal, embedded)/stop calls, list sessions, record capture, presence, claude_channel_* (5), hub_grok_* (3) |
| capture | 10 | `/ca/harness/<id>/capture` | hub_capture_{claude,codex,cursor,gemini,grok,muse,qwen,vibe,kimi,hermes}_session |
| os_tool | 2 | `/ca/os-tool` | hub_run_os_tool, hub_approve_os_tool |
| workflow | 17 | `/ca/tasks`, `/ca/budget`, `/ca/metrics` | hub_create/list/get/advance/cancel/retry_task, complete_parallel_member, budgets, metrics, gate_provider_call, resume/pause, record_shutdown |
| activity, scorecard | 3 | `/ca/activity`, `/ca/scorecard` | hub_get_activity_view, hub_get_task_timeline, hub_get_scorecard |
| schedule, schedule_trigger | 8 | `/ca/schedule` | hub_schedule_create/list/get/cancel/tick, settings_schedule_trigger_status/install/remove |
| quotas, health, system | 5 | `/ca/providers`, `/ca/system` | hub_get/refresh_provider_quota(s), hub_get/refresh_provider_health, system_snapshot |
| settings, standing_policy, danger | 25 | `/ca/settings` | settings_* (17), standing policy (5), purge transcript/memories/data (3) |
| credentials, harness_models | 15 | `/ca/settings/credentials`, `/ca/settings/harness-models` | credential fields/set/clear/status, linked accounts (3), harness model and effort, global and per workspace (8) |
| creative_tools, external_mcp, mcp_invoke | 10 | `/ca/mcp` | creative_tools_* (4), external_mcp_* (3), hub_mcp_client_servers/tools/call |
| github board/branches | 6 | `/ca/board`, `/ca/branches` | hub_list_project_board, move/create card, set overlay, list branches, set branch issue |
| roles | 13 | `/ca/roles` | every `roles::hub_*` command |
| attachments | 3 | `/ca/attachments` | hub_save_attachment(_to_path), hub_get_attachment (bytes via `get_bytes`) |
| terminal grid layouts | 6 | `/ca/terminal-layouts` | save/load/list/delete/export/import |

The rows sum to 267. A string grep finds 59 commands that no `src/` file names, among them `run_agent_task`. That grep is only a hint, so it does not drop any route; lane L0 checks it against `just verify`'s IPC audit before any route is cut.

### Events

| Tauri event | Emitter | New transport |
| --- | --- | --- |
| `agent-event`, `agent-memory-recall`, `task-lifecycle`, `hub:agents-changed` | the hub `InProcessBus` | `/ca/events?after=&topics=` ring buffer (D2) |
| `pty-output:<id>`, `pty-exit:<id>` | `pty.rs`, direct `app.emit` (not on the bus) | the PTY moves onto the bus; then `/ca/pty/<id>/output?after=` |
| `android-task-request`, `android-cancel-request`, `android-input` | `tcp_server.rs` | in-process in hubd (TCP → orchestrator); no UI event |
| `remote-status` | App.tsx listens for it, but grep finds no emitter | the listener status comes from `GET /ca/listeners` |

The only React `listen` calls are for `remote-status`, `hub:agents-changed` and `pty-*`. I found no TS listener for `agent-event` or `task-lifecycle`. That finding is grep-level and lane L0 confirms it.

## 4. React views → Qt screens

The mapping is by view and tab, not by the ~130 components. Every screen is an `rp::dashboard::Screen` registered with `add_screen`, in a new nav group, **Agents**.

| React (view → tab) | Qt screen id | Notes |
| --- | --- | --- |
| Chat & Memory → Chat | `ca-chat` | MessagerPanel, MessageStream, Composer, attachments, avatars |
| Chat & Memory → Memory | `ca-memory` | memory search, links, topics |
| Chat & Memory → Journal | `ca-journal` | audit approve or quarantine; badge count |
| Work → Dashboard (overview, timeline, activity) | `ca-overview` | lane charts in QPainter, following RP's telemetry and stats screens |
| Work → Dashboard → Orion topology, 3D collaboration | `ca-topology` | QOpenGLWidget or Quick, both already RP dependencies. Last lane; it can stay in a QWebEngineView with the existing JS until then |
| Work → Tasks | `ca-tasks` | workflow tasks. Distinct from RP's overseer `tasks` screen; the merge is in §5.1 |
| Work → Board, Branches | `ca-board` | two tabs |
| Operations → System, Usage, Tools, Wakes, Scorecard | `ca-ops` | five tabs; Usage covers spend, quota and health |
| Orchestrate → Setup & Config (+ Remote panel) | `ca-orchestrate` | team, workspace root, models, listeners |
| Orchestrate → Terminal Grid (+ llama.cpp form, browser pane) | `ca-terminals` | D4 |
| Orchestrate → Schedule | `ca-schedule` | |
| Orchestrate → Channels | `ca-channels` | |
| TaskTab, ApprovalPanel, OsToolApprovalModal | dialogs in `ca-orchestrate` | |
| Settings window (General, Workspace, Memory, Orchestration, Agents, Creative Tools, External MCP, Credentials, Sync, Diagnostics, Danger) | `ca-settings` | one screen with a tab per section; global or workspace scope toggle |

## 5. Merge path

### 5.1 Nav entries after the merge

The **Agents** group joins RP's four groups. The eight CA screens that have no RP counterpart become RP nav entries as they are: chat, memory, journal, ops, orchestrate, terminals, schedule and channels. Three screens overlap with RP:

- **`ca-tasks` and RP `tasks`.** They stay two screens until one task model exists. RP tasks are overseer review items; CA tasks are multi-stage agent workflows.
- **`ca-overview` and RP `overview`.** The CA tiles become a section of RP Overview.
- **The CA bus and RP `bus`.** These merge, as described in §5.2.

`ca-board` and `ca-topology` join the Agents group. `ca-settings` becomes RP's settings home for agents: hub's `settings.toml` sections (harnesses, credentials, orchestration, sync) show there, and RP's per-screen settings stay where they are.

### 5.2 Memory and bus convergence

- **Bus.** RP's JSONL bus (`ci/agent/bus_event.schema.json`: `id, ts, from, to, type, title, task, refs, status, options, reply_to, body`) is the shared event format. CA's `bus_entries` table (`agent, topic, body, created_at, issue_ref, task_id`) maps onto it: `from`=`agent`, `type`=`topic`, `task`=`task_id`, and `refs` includes `issue_ref`. hubd gets an importer and an exporter, so the JSONL log stays the file of record and hub stays the query index.
- **One rule for both:** the file is the truth and SQLite is a rebuildable cache. This is the same rule as Track W (M10: "Markdown is the source of truth").
- **Memory.** Hub memory (tiers, vectors, links) and the Track W wiki (M10 to M14) become the shared store. The M14 MCP server (`wiki_*`, `memory_*`, `msg_*`) is how RP agents reach it, because agents in both repos already work through MCP.
- **Already landed.** The `agent/rogue-play-memory-cli` merge (`da1468c4`) added hub agent registration and a `ca` memory command, so RP agents can already write hub memory through the CLI.
- **Open point.** This part is provisional until D8 names the RP memory design.

### 5.3 Data root

`$ROGUE_PLAY_DATA` wins, because it is already shared across RP worktrees. hub's home moves to `$ROGUE_PLAY_DATA/ca/` (today it is `~/.coding-assistants`, or `CA_HOME` when that is set):

- `paths::default_hub_home()` gains this lookup.
- `CA_HOME` still overrides it.
- A one-time copy (never a move) brings existing data across, and the old directory is left in place.

**Settings:** `settings.toml` stays hub's, under the new root. The Qt shell's `native_settings.json` keeps only UI state.

## 6. Android, port 5555 and A2A

- **Port 5555.** The TCP server moves into hubd unchanged: the same JSON-lines protocol (`ClientRequest`/`ServerResponse`) and the same P6 pairing token. The Android app needs no protocol change.
- **It stays off by default.** It starts only from `POST /ca/listeners/tcp` (OVERSEER).
- **It binds `0.0.0.0` today.** That LAN listener is the one exception to RP's loopback rule, so it needs Cross's explicit yes (D5). If the answer is no, the fallback is loopback plus an SSH forward from the phone.
- **Auth.** The pairing token and the 8877 bearer tokens stay separate systems. A phone never gets a control account.
- **A2A on 8766.** It moves into hubd the same way, still default-off with loopback bind.
- **The Android app itself** stays in CA, out of the merge.

## 7. Licence

These are facts, not a legal conclusion:

- CA's `LICENSE` is AGPL-3.0, and `crates/hub` is declared `AGPL-3.0-only`.
- RP is dual-licensed: AGPL-3.0, or a paid commercial licence that RP's `LICENSE` grants as the copyright holder.
- CA history has six author names: three human-looking accounts, `Claude` and `Muse` (agents), and `dependabot`. Are all three human accounts Cross's? Everything below assumes yes.
- `vendor/deepseek-harness` is a submodule of the owner's own repo.
- `plugins/*` contain no licence files.

What follows from those facts:

- **CA → RP.** Code from CA can go into RP's AGPL track as it is.
- **RP's commercial track** can only include it if the owner holds the copyright to all of the moved code. That holds if the agent commits are the owner's work product, and the dependabot changes are lockfile bumps.
- **RP → CA.** Code from RP goes into CA under AGPL-only. That is fine, but the commercial option does not travel with it.
- **"only" vs "or later".** Choose one wording for both repos before the merge.
- **Third-party crates and npm packages.** Their licences need a `cargo deny` / licence report in lane L0. After L9, the npm list mostly drops out.

## 8. Lanes

Each lane is one branch and lands green before the next lane that depends on it.

| Lane | Branch scope | Depends on | Tests |
| --- | --- | --- | --- |
| L0 | ADR 0004 (supersedes the RA1 choice in ADR 0003); licence report; confirm the 59 uncalled commands and the 3 unheard events via `just verify` | D1 to D3 | doc-link check; `cargo deny check licenses` (if installed, else say so) |
| L1 | `crates/hubd` skeleton: UDS HTTP server, route table, `/health`, `/ca/events` ring buffer as a third `InProcessBus` subscriber | L0 | Rust unit tests for the route table, sequence-number order, a buffer overrun that answers 410, and a fake subscriber |
| L2 | Move the orchestrator, harness, spend, quota and health out of `src-tauri` into a lib used by both hubd and the Tauri shim (no behaviour change; a pure move) | L1 | the existing `cargo test` suites pass unchanged; `just verify` |
| L3 | Read-only routes: agents, memory list/search, messages list, activity, scorecard, providers, system, settings get | L2 | golden JSON per route (Tauri command output == route output, same fixture hub) |
| L4 | Write routes plus roles: the remaining families, OVERSEER gating in hubd as defence in depth | L3 | per-route tests, including 403 for `ANY` on overseer routes and audit rows written |
| L5 | RP control: `/ca/*` proxy, bearer and audit, UDS client, long-poll passthrough | L1 (in RP) | RP `control/test`: proxy with a fake UDS server; `route_golden.json` updated; held poll does not block `/health` |
| L6 | RP dashboard `src/net` `CaClient` + event poller; `Agents` nav group; `ca-chat`, `ca-memory`, `ca-journal` | L3, L5 | Qt-free core tests for the poller cursor; offscreen GUI smoke per screen |
| L7 | `ca-overview`, `ca-ops`, `ca-tasks`, `ca-board`, `ca-schedule`, `ca-channels` | L6 | same pattern; screenshots under `~/RoguePlay-Data/screenshots/ca-*` |
| L8 | `ca-orchestrate`, `ca-settings`, PTY on the bus + `ca-terminals` per D4; latency probe (D2) | L6, D4 | PTY round-trip test against hubd; p95 echo measurement reported, not asserted |
| L9 | TCP 5555 + A2A into hubd; Android smoke against hubd | L2 | existing `a2a_tests`, tcp auth tests; Android unit tests unchanged |
| L10 | Data root move (`$ROGUE_PLAY_DATA/ca/`, copy not move) | D6 | hub path tests for `CA_HOME` precedence and the copy being idempotent |
| L11 | Bus import/export between `bus_entries` and RP JSONL | L4, D8 | round trip with RP's `bus_event.schema.json` validation |
| L12 | `ca-topology` native port | L7 | offscreen render smoke |
| L13 | Retire Tauri + React (`src/`, `src-tauri` shim, npm deps) | all screens at parity, Cross's go | full `cargo test`, `just verify`, dashboard ctest |

`crates/cli` (`ca`) and `crates/tui` keep linking `hub` directly and need no change. They can switch to hubd later.

`crates/claude` (the Claude Channel binary) stays as it is.

`crates/mcp/*` overlaps with RP's own Blender, Krita, Inkscape, Godot and OpenToonz MCP servers. Which side keeps each server is decided after L13 and is outside this plan.

## 9. What I checked and what I did not

**Checked:**
- The command count, from parsing `invoke.rs`.
- Event emitters and listeners, by grep.
- The panel tree, from the files and `App.tsx`.
- `0.0.0.0` in `tcp_server.rs`.
- RP's Qt modules: `WebEngineWidgets`, `OpenGLWidgets` and `Quick` are already linked.
- That control has no streaming route.
- ADR 0003, and the memory.md and platform.md roadmaps.

**Not checked:**
- Whether a terminal widget package or `cargo deny` is installed.
- Proxy latency.
- Any build. Nothing was built or run.
