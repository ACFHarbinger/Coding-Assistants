# Changelog

[![Version](https://img.shields.io/badge/Version-0.1.0-orange)](https://github.com/ACFHarbinger/Coding-Assistants/blob/fd1d01ee/package.json)
[![License](https://img.shields.io/badge/License-AGPL--3.0-blue)](../LICENSE)

All notable changes to this project are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Changed

- **500-line source cap (#158):** orchestration IPC types, write-bridge tests, and llama.cpp terminal-grid tests moved into sibling files so every Rust and TypeScript source unit is at or below 500 physical lines. `tools/dev/check-source-length.mjs` enforces that in CI. Public APIs are unchanged.

### Fixed

- **Android system Back (#211)**: Snapshot restore consumes Back and returns to the dashboard when a session is connected, or to the connection screen when it is not. Configure and Execute still pop one screen. The dashboard still confirms before disconnect. Back during an in-progress restore does not finish the activity.
- **Claude harness spend for identical replies and tool-only responses (#84)**: Usage is recorded once per transcript session and provider message (`message.id`, otherwise the transcript entry id). Two billable replies with the same text are both counted. A response that contains only tool or thinking blocks still records its reported tokens. Repeated polls do not count the same message twice. Chat capture still collapses identical reply text.
- **Disconnected OpenRouter and Grok Bot endpoints (#88)**: Disconnect is applied before those providers' own request paths. A disconnected or invalid saved endpoint does not send a paid request to the saved address.

### Added

- **Verification suite:** `just verify` checks desktop command names, the Tauri config and capability files, and relative documentation links. Plan: `docs/moon/planning/verification_suite.md`.
- **OS tool approval dialog (#64)**: A pending `os_tool.proposed` command opens a desktop dialog that lists the program, each argument, and the working directory separately. Approve runs that exact command through `hub_approve_os_tool`. Reject quarantines it and does not run it. The journal no longer offers its status-only Approve button on these rows.
- **3D collaboration view (#387):** the Work dashboard topology switcher can show the constellation graph on one `three` 0.187.0 canvas (`@types/three` 0.187.0 is dev-only). WebGL failure or context loss falls back to the 2D constellation. Cinematic orbit is a toggle, default off, and does not animate unless the view is visible and the user has not requested reduced motion. The package is the U26 exception recorded in `docs/DEPENDENCY_POLICY.md`.
- **Terminal Grid llama.cpp launch**: Orchestrate → Terminal Grid can start `llama-server` in a pane beside the harness CLIs and the DeepSeek GUI. The form asks for an absolute model file and a port (default 8080), then spawns `llama-server --host 127.0.0.1 --port <port> -m <model>` with no shell. The pane header shows `http://127.0.0.1:<port>`. If `llama-server` is not on PATH, launch fails with an install hint and does not fall back to `llama-cli`. Closing the pane stops the process; a dead server is not restarted on restore.
- **Workspace write-bridge for in-process roles:** A role reply can overwrite, append, or edit a file inside the selected workspace with `[[WRITE]]`, `[[APPEND]]`, or `[[EDIT]]` (colon forms are accepted when the matching close tag is present). `AgentSystem::interactive_completion` applies one block, reads the file back, and continues the turn. Paths cannot leave the workspace or follow a symlink, appends and line edits are capped at 1 MiB, and the written file is not executed. llama.cpp still returns raw text through an attached OpenAI-compatible endpoint; the parser lives in the orchestrator, not in llama.cpp.

- **Muse Spark cancellation (#88, 2026-10-27)**: A cancel flag that is already set returns `Task cancelled` and does not open the Model API socket or publish an assistant response. A flag set during the reqwest call drops that future, which aborts the connection, and the body is not published. Ready for review on `agent/grok-88-cancel`; not merged. Authentication configuration and provider-specific adapters remain open on #88.
- **Connect an Orchestrate role to an OpenAI-compatible endpoint (#88)**: Setup & Config can connect a role to an http(s) address that is already running, including localhost. Connected roles send chat completions there and do not spawn a provider process. Disconnect keeps the address and does not stop the external service. A disconnected address does not fall through to `ollama`, `opencode`, OpenRouter, or Grok Bot. Older saved endpoints stay connected. Authentication settings and provider-specific adapters were still open after that slice.
- **Endpoint health check (#88, 2026-10-27)**: A connected role can check reachability with `endpoint_link_health`, which GETs `{base}/models` and does not send an API key. HTTP 2xx is reachable. HTTP 401 or 403 is reachable and needs authentication. Other HTTP statuses are reachable but unexpected. Connection refused, timeout, and DNS failure are unreachable. A disconnected, blank, or non-http(s) address returns that result and does not open a socket. Ready for review on `agent/grok-88-health`; not merged. Streaming, authentication configuration, provider-specific adapters, and cancellation remain.
- **Terminal Grid browser pane for the DeepSeek GUI**: Orchestrate → Terminal Grid can add a DeepSeek web-GUI leaf beside harness terminals. The pane opens `https://chat.deepseek.com/` in a child webview positioned over that leaf. Public https addresses can be opened from the pane's address bar. Private hosts, localhost, credentialed URLs, and non-https schemes are rejected, and the remote page is not granted app commands. Harness terminals stay mounted; the browser leaf does not start a PTY.
- **Orchestrate Panel Bento Layout, Terminal Chrome, & Bridge Tiles (V8, #379)**: Completed the final slice of the Deep-Space NOC & Orion visual language rollout across the Orchestrate views. In `ConfigPanel.tsx`, restructured child setup sections into a responsive 2-column NOC bento grid with `nocPanelStyle` MCP configuration (462 LoC). In `TerminalPane.tsx`, added a compact 28px NOC telemetry header bar per terminal pane displaying the harness badge, PID liveness dot, tabular instance snippet, and tactile maximize/close buttons (190 LoC). In `HarnessTerminalGrid.tsx`, updated terminal canvas border chrome, launchpad empty states, and focus rings. In `SchedulePanel.tsx`, modernized scheduled task headers and filter toggles into tactile console switches with `.tabular-nums` countdown badges. In `ChannelsTab.tsx`, styled Grok leader and Claude Channel bridge workspace tiles with `nocPanelStyle` and live connection status indicators. All 8 roadmap slices (V1–V8) are now fully implemented and verified.
- **Work Panel Telemetry Tiles, Pipeline Stepper, & Board Polish (V7, #378)**: Modernized the Work panel views with the Deep-Space NOC visual language. In `DashboardPanel.tsx`, adopted `<SubtabBar>`, upgraded summary cards to `<KpiCardGrid>`, added collaboration overview telemetry tiles, and rendered per-agent roster cards with `<Meter>` budget utilization, tabular metrics, and enrollment badges (reducing file size from 433 to 375 LoC). In `ActivityView.tsx`, converted activity counters and items to `nocPanelStyle` and `nocCardDenseStyle` with `<EmptyStateChip>` on empty filters (reducing file size from 480 to 446 LoC). In `TaskTab.tsx`, built a visual workflow-stage pipeline stepper with stage state tracking (`open`, `pending`, `input_required`, `auth_required`, `done`) and clean handoff transcripts. In `BoardTab.tsx`, upgraded kanban column headers with priority accents and `.tabular-nums` count pills. In `BranchesTab.tsx`, added proportional two-tone `+ahead / -behind` diff stat bars and linked issue badges. Added unit test coverage in `src/components/__tests__/TaskTab.test.tsx`.
- **Operations → Wakes & MCP Tools NOC Status Tiles (V6, #377)**: Upgraded `WakesPanel.tsx` and `McpToolsPanel.tsx` from plain list rows to `nocPanelStyle` and `nocCardDenseStyle` telemetry cards. In `WakesPanel.tsx`, added semantic severity status badges (`pending` warn, `delivered` ok, idle fallback), `.tabular-nums` timestamps, human approval gate warning chips, `<StalenessDot>` refresh tracking, and `<EmptyStateChip>` on empty wake queues. In `McpToolsPanel.tsx`, modernized tool execution panels with `<StalenessDot>`, empty-state guidance for missing workspace root or unconfigured servers, focus rings (`noc-focusable`), and monospace execution result logs with explicit status badges (`OK` / `ERR`). Added unit tests in `src/components/panels/operations/__tests__/WakesPanel.test.tsx`.
- **Chat & Memory Adaptive NOC Polish (V5, #376)**: Applied lighter NOC chrome to Chat & Memory and Governance. In `MessagerSidebar.tsx`, added NOC presence dots (`#10b981` managed, `#6366f1` observed, `#94a3b8` idle) and cyan-tinted `.tabular-nums` unread badges. In `MessageComposer.tsx`, upgraded Recipient Mode (`All Team` / `Subset` / `Single`) and Intent Tag (`⚡ [TASK]`, `🔔 [WAKE]`, approval gate) controls into tactile glowing console switches with keyboard focus rings (`noc-focusable`). In `MessagerMemoryTab.tsx`, styled memory cards and Write Memory with `nocPanelStyle` and rendered similarity scores with explicit-tone `Meter` (`label="Similarity"`, `tone="cyan"`). In `JournalPanel.tsx`, restyled audit stream records with `nocCardDenseStyle`, category pills (`os_tool.*`, `budget.*`, `task.*`, `oversight.*`), monospace chain hashes, `<EmptyStateChip>` on empty lists, and styled action buttons. Added unit tests in `src/components/panels/governance/__tests__/JournalPanel.test.tsx`.
- **Operations → Usage & Scorecard Hybrid NOC Polish (V4, #375)**: Restyled `UsagePanel.tsx`, `HubCharts.tsx`, `PaygQuotaMeter.tsx`, and `LocalUsageMeter.tsx` using the shared NOC kit. Added `KpiCardGrid` for comparable telemetry counts (*Active Budgets*, *Paused Agents*, *Live Quota Providers* — strictly zero cross-currency/cross-period spend sum), compact inline budget configuration bar, hybrid horizontal comparison bars with compact dual-ring `ConcentricArcGauge` dials for multi-window providers when caps are known (preserving `#303` `"No spend cap"` / `"Spend cap unavailable"` wording honesty), and inline `Meter` utilization bars. Restyled `ScorecardTab.tsx`, `ScorecardDigest.tsx`, and `ScorecardOversight.tsx` into `nocCardDenseStyle` bento cards with `.tabular-nums` and budget utilization meters while preserving `#340` text provenance chips (`measured`/`estimated`/`unknown`) and zero composite scores. Added unit test coverage in `src/components/panels/operations/__tests__/UsagePanel.test.tsx`.
- **App Cockpit Header Extraction (`AppHeader.tsx`) & `<SubtabBar>` Adoption (V3, #374)**: Extracted the app header from `src/App.tsx` (reducing `App.tsx` from 498 to 432 LoC) into `src/components/common/AppHeader.tsx`, providing a segmented HUD mode switcher (`Chat & Memory`, `Orchestrate`, `Operations`, `Work`) with active cyan glow and indicator, responsive 2-row wrapping at ≤1024px/800px without page-level horizontal scroll, zero inline `backdropFilter` (preserving `#213`), and standardized `<HudStatusPill>` badges for **Workspace Root** (showing folder basename with full path in `title` and on focus) and **Active Team Session**. Adopted `<SubtabBar>` across `WorkPanel.tsx` (Dashboard/Tasks/Board/Branches), `OperationsPanel.tsx` (System/Usage/Tools/Wakes/Scorecard), `MessagerPanel.tsx` (Chat/Memory/Journal), and `App.tsx` (Orchestrate Setup/Terminals/Schedule/Channels) with 100% click-target and accessibility compatibility.
- **Shared Telemetry Kit Extraction & Dev-Only `KitGallery` (V2, #373)**: Extracted reusable NOC primitives into `src/components/common/telemetry/` (`panel.ts`, `gauges.tsx` with `ConcentricArcGauge`, explicit-tone `Meter`, and `ProvenanceBadge`, `charts.tsx` with `TelemetryTimeSeriesCard`, `status.tsx` with `MonitorTileStrip`, `KpiCardGrid`, `StalenessDot`, `HudStatusPill`, and `EmptyStateChip`, and `SubtabBar.tsx`) while keeping backwards-compatible re-exports in `SystemGauges.tsx` and `SystemTelemetryCharts.tsx`. Added dev-only `KitGallery.tsx` (`import.meta.env.DEV` guard) and `KitGallery.test.tsx` covering all severity, provenance (`measured`/`estimated`/`unknown`), staleness, and empty/error states.
- **Shared NOC Design Tokens & Contrast/Drift Gates (V1, #372)**: Added `:root` `--noc-*` custom properties (status/series colors, 3-tier typography ramp, spacing/elevation/radius tokens, motion choreography, and focus ring) to `src/index.css` and mirrored them in `src/components/common/telemetry/tokens.ts`. Migrated `SystemGauges.tsx`, `SystemTelemetryCharts.tsx`, and `SystemTab.tsx` to the shared token system (re-tinting `#64748b` micro-labels to `#94a3b8` for WCAG AA ≥4.5:1 contrast on `#0f172a`), and added automated 1:1 CSS↔TS drift and WCAG AA contrast checks in `src/components/common/telemetry/__tests__/tokens.test.ts`.
- **UI Aesthetic & NOC Telemetry Visual-Polish Roadmap (`docs/moon/roadmaps/ui_polish.md`, `ui.md` U26, `dashboard.md` D7, `docs/moon/proposals/ui-visualization-brainstorm.md`)**: Finalized the 6-agent UI visual-polish brainstorm with owner-locked decisions into an 8-slice implementation plan (`V1`–`V8`): paired `:root` `--noc-*` CSS custom properties and `tokens.ts` guarded by token-drift + WCAG AA (`≥ 4.5:1`) contrast Vitests (`V1`), a shared `src/components/common/telemetry/` primitive kit + dev-only `KitGallery` (`V2`), an extracted `AppHeader.tsx` cockpit bar + `<SubtabBar>` adoption (`V3`), hybrid horizontal bar + dual-ring `ConcentricArcGauge` quota dials on `Usage` + `Scorecard` bento polish (`V4`), adaptive NOC surfaces for `Chat & Memory` (`V5`), `Operations → Wakes & Tools` (`V6`), `Work` (`V7`), and `Orchestrate` (`V8`).
- **NOC Hardware & Concentric Radial Telemetry UI for Operations → System (`SystemTab.tsx`, `SystemGauges.tsx`, `SystemTelemetryCharts.tsx`)**: Redesigned the System subtab into a dark NOC hardware telemetry dashboard combining a color-coded `"Current Status of All Monitors"` status tile strip, a 6-card KPI summary row, multi-ring concentric arc gauges (`Mem + Swap`, `GPU Core + VRAM`, `Storage Mounts`), dual-arc per-core CPU radial gauges (frequency ratio + core load), and multi-series SVG time-series area/line charts with gridlines, time ticks, mean reference line, and legends (`CPU & GPU Utilization`, `Memory & Swap Allocation`, `Disk Throughput Read/Write`, `Per-Core CPU Load`). Extracted modular gauge and chart components to keep all files strictly under 500 LoC and added CSS `@property` progress-ring rules in `src/index.css`.
- **Shared Hub split into top-level panels (#303 Hub split)**: the single 13-tab "Shared Hub" panel is retired in favor of focused top-level panels. **Work** (`WorkPanel.tsx`) holds Dashboard/Tasks/Board/Branches; **Operations** (`OperationsPanel.tsx`) holds System/Usage/Tools/Wakes/Scorecard; **Chat & Memory** (`MessagerPanel.tsx`, already existed) gains Chat/Memory/Journal subtabs, with a new `messager/MessagerMemoryTab.tsx` merging the old narrow Memory Drawer with the former Hub Memory tab's write/edit/reindex features; **Channels** moves into **Orchestrate** as a subtab alongside Setup & Config/Terminal Grid/Schedule, rendering `hub/ChannelsTab.tsx` directly. Hub's old Inbox tab is retired outright (redundant with chat), and the short-lived standalone Governance panel (Journal+Scorecard) is folded back in one level: Journal now lives under Chat & Memory, Scorecard under Operations. The old "attach memory to a chat message" composer-insert became a **"Copy reference" to clipboard** action, since Memory is now a full-width tab with no composer in view. `HubPanel.tsx`, `HubPanelView.tsx`, `hub/MemoryTab.tsx`, `messager/MemoryDrawer.tsx`, and `GovernancePanel.tsx` are all deleted; `hub/types.ts`'s now-unused `HubTab` type is removed. `npx tsc --noEmit` clean, `npx vitest run` passing (268 tests), `cargo build --workspace` clean, production `npm run build` succeeds.
- **`allow_metered_quota_probes` setting (Settings → Orchestration, default on)**: most provider-usage adapters read a free metadata endpoint (`claude` hits the same `/api/oauth/usage` route `/usage` renders from; `cursor`/`grok`/`codex`/`deepseek` use first-party endpoints or `codex app-server`), but three have no free surface — `gemini` (`agy --print "/usage"`) and `opencode` (`opencode run "/ogc-usage"`) cost a model turn, and `muse` costs one minimal completion (~24 tokens). The new global-only boolean gates just those three: when off they report `status: "unavailable"` with a detail pointing back at the setting, while every other provider is unaffected. Default is on so a bare install still checks every provider; a distributor turns it off before handing the app to testers (an install wizard to prompt for defaults like this is planned). Global-only because quota is an account-level concept — no workspace override, hence no `_status` pill on `EffectiveOrchestrationPolicy.allow_metered_quota_probes`. Gate is threaded as an `allow_metered: bool` arg into `gemini_quota`/`opencode_quota`/`muse_quota` and read once per refresh in both `hub_get_provider_quotas` and `hub_refresh_provider_quota`. `cargo test -p hub` (319), `cargo test -p tauri-app` (173 + quota adapters), `cargo clippy -p hub -p tauri-app`, and `npm test` (92) all pass.
- **Background usage-refresh settings (`quota_auto_refresh_enabled` / `quota_auto_refresh_interval_secs`, Settings → Orchestration)**: the Usage strip's background poll is now user-controlled and **off by default** — a timed refresh spends tokens on the metered adapters (`gemini`/`opencode`/`muse`) with no user in the loop, so a fresh install stays quiet until opted in. When on, the cadence is `quota_auto_refresh_interval_secs`, range-checked to 30–3600s (default 300s) by `OrchestrationPolicy::validate`. Both fields are global-only (no workspace override, no `_status`), added to `OrchestrationPolicy` / `EffectiveOrchestrationPolicy` / the `OrchestrationPatch` IPC and mirrored in `src/components/settings/types.ts`. Backend + contract only this slice; the `OrchestrationTab` controls and the `QuotaStatusStrip` gating are assigned to Gemini (see `.agent/cache/AGENT_BUS.md`, 2026-09-09). `cargo test -p hub` (320), `cargo test -p tauri-app --lib` (173), `cargo clippy -p hub -p tauri-app`, `npx tsc`, and `npm test` (92) all pass.
- **Codex turn-completion replies (C14.2, #149, `1633837`)**: Hub-delivered Codex tasks now wait for the matching `turn/completed` app-server notification and route its final `agentMessage` text back to the original sender; session replies use unique subjects. This fixes the missing-reply gap but does **not** add #149's persistent per-thread app-server daemon/broker, whose control-socket framing remains an open follow-up. `cargo build --workspace` and `cargo clippy --workspace --all-targets` are clean; no tests were run.
- **Claude Channel automated acceptance coverage (C14.3, #150, `b95baaf`)**: added an isolated HubStore-level acceptance round trip for the opt-in Claude Code Channel bridge. It checks the enrolled-sender task path, quiet-versus-interrupting delivery with ack-on-drain, replies returning to the original sender, and never-auto-approved permission relay. `cargo build --workspace` and `cargo check -p hub --tests` compile clean; no tests were executed under the machine's no-test-suite constraint.
- **Memory graph links + heuristic link-suggestion matcher (M7, #159)**: memories can now be linked to each other directly (`memory_links`, a directed edge with freeform `relation` and mandatory `created_by` provenance), not just to their originating source event — `link/unlink/links/related/topic` CLI/IPC commands, plus a dependency-free tag+token similarity matcher (`suggest-links`/`apply-suggestions`) that scores candidate connections and, under a new `off`/`suggest`/`auto` `LinkSuggestionMode` setting, can auto-draw high-confidence edges (attributed to the system, never an agent's own author field). See `docs/moon/CHANGELOG.md` for the full detail, including a real threshold recalibration from a smoke test. **Frontend UI landed same day** — a per-memory links panel with suggest-and-link, plus a "Browse by topic" view grouping memories by agent side by side. M7 is now closed end to end.
- **Codex bridge auto-registers a manually-started session (C14.8 follow-up)**: `deliver_codex_task` (`crates/hub/src/bridge/codex.rs`) already delivered into a Codex thread discovered via the on-disk fallback (`latest_codex_thread_id`) when no Hub registration existed, but never persisted that discovery — "Managed harness readiness" stayed empty and every later delivery re-scanned the whole `~/.codex/sessions` tree from scratch. The first successful delivery now calls `register_harness_session` to record it as **observed** (never managed — the Hub didn't spawn that process and must not claim ownership of it), so it becomes visible in the UI and later lookups hit the registration directly. `register_harness_session` unconditionally resets mode/writer/pid on conflict, so this is gated on there being no existing registration at all, to avoid silently downgrading an already-managed session. Regression test exercises the real fallback+auto-register path end-to-end (not just the inner `_from()` helper) by overriding `$HOME` to a temp `.codex/sessions/` tree.
- **Chat & Memory attachments**: paste an image from the clipboard directly into the composer textarea, or click the new **📎 Attach** button next to Send Message, to attach one or more files to a message. Attachments are stored as plain files under `<hub_home>/attachments/` and indexed in a new `attachments` table (`crates/hub/src/store/attachments.rs`; `hub_save_attachment`/`hub_get_attachment` Tauri commands, base64 over the IPC boundary), referenced from the message body via an `[attachment:<id>:<filename>]` token — the same embedded-reference pattern `[Memory #<id>]` already uses, so no schema change to `messages` or any existing `send_message`/`send_tagged_message` call site. The Chat & Memory stream renders images inline (click to download) and other files as a small download chip (`messager/attachments.tsx`). All harness dispatch is a plain CLI subprocess prompt rather than a multimodal API call, so task/wake delivery to a live work-session harness substitutes each token with the attachment's absolute on-disk path in the dispatched body only (`resolveDispatchBody`) — the stored/displayed message keeps the friendly token — letting each harness's own file-read/vision tool open it directly.
- **Tauri backend organization:** `src-tauri/src` is grouped into `agent`,
  `client`, `harness`, `hub`, `server`, `core`, and `main` modules without
  changing the public IPC command contract.
- **Hub command organization:** the Tauri Hub boundary is split into focused
  store, memory, messaging, workflow, quota, and test modules. All public IPC
  command names and payload contracts remain stable.
- **Crate naming:** workspace packages are `hub` and `cli`; the installed
  binary remains `ca`.
- **Hub-Native Multi-Agent Orchestration (U11–U12, C10–C12)**:
  - **Create & Load Team Chat (U11)**: Added `Create & Open` and `Load & Open` entry points in Orchestrate view to manage durable work sessions and switch focus to Chat & Memory.
  - **Recipient Addressing & Intent Tags (U12, C10, C11)**: Added Recipient Mode controls (`All Team`, `Subset`, `Single Agent`) and Intent Tag toggles (`⚡ [TASK]`, `🔔 [WAKE]`), enforcing task-refuse vs wake-enroll semantics with durable per-recipient `SendOutcome` records.
  - **Harness lifecycle and capture (C12)**: Implemented explicit-argument
    wake/start adapters for Grok (`grok`), OpenAI Codex (`codex`), Anthropic
    Claude Code (`claude`), and Google Antigravity CLI (`agy`), plus on-disk
    transcript capture. Task delivery uses only a provider-supported active
    bridge and otherwise remains durably queued.
  - **4-Harness Session Capture (C12)**: Added on-disk session transcript reverse-engineering for all four harness identities (`harness_grok.rs`, `harness_codex.rs`, `harness_claude.rs`, `harness_gemini.rs`), with SHA-256 content deduplication and active work session refresh polling.
  - **CLI Harness Capture & Tagged Dispatch (`cli`)**: Added `ca harness capture` for headless transcript capture and `ca msg tag --dispatch` for CLI-native tagged message injection.
- **Website Documentation Portal Sync (V1-DOCS-SYNC)**: Regenerated `docs/website/src/data/docs.json` for full capability roadmap, architecture, and changelog alignment.
- **Claude Channel: selective interruption and desktop connect/spawn (C14.3 follow-up, #150)**: only wake and task-tagged Hub messages are now pushed into a live Channel-connected session as an interruption; plain chat and handoffs stay durably queued and are surfaced through a new `check_inbox` MCP tool Claude can call on its own initiative, formatting and acking whatever quiet traffic is waiting (`hub::bridge::claude_channel::{poll_channel_events, poll_quiet_channel_events}`, `crates/claude`). The Shared Hub → Channels tab now shows a live connected/not-connected status per configured workspace (`claude_channel_is_connected` / `hub::is_channel_session_live`, a process-table check for the bridge process) and a **Connect** button that opens a real terminal running `claude --dangerously-load-development-channels server:coding-assistants-channel` when none is connected (`claude_channel_connect` / `hub::launch_claude_channel_session`) — Claude Code's Channel research preview has no headless daemon mode, so this always spawns a real terminal emulator rather than a detached background process, unlike the Codex/Gemini managed-session adapters. Live acceptance against a real `claude --channels` session is now verified (ping/wake/task round-trip).
- **Chat read receipts**: a durable `read_markers` table tracks how far each team member has read into a chat scope (channel, work session, or DM pairing). `HubStore::mark_read`/`list_read_markers`, matching `hub_mark_read`/`hub_list_read_markers` Tauri commands, and a `ca msg read`/`ca msg readers` CLI pair. The desktop Chat & Memory view marks the human's own view automatically and shows a "✓✓ Read by ..." marker under each message once another team member's marker has caught up to it; Claude's `reply` tool auto-marks itself read for the session it just replied in.
- **Chat & Memory sort order toggle**: a header button next to the search box lets the human dev flip the active channel/DM/work-session stream between descending (newest first, default) and ascending (oldest first) date-time order (`MessagerPanel.tsx`'s `sortOrder` state, rendered in `messager/ChatHeader.tsx`). Messages are sorted by an actual parsed `created_at` comparison (`messager/utils.ts`'s `sortByCreatedAt`, stable on ties) rather than assumed pre-existing array order — the Hub's own message queries return rows `ORDER BY created_at DESC` (newest first), so a naive "reverse if descending" toggle silently inverted both orderings from what their labels claimed. Auto-scroll, the "jump to latest" affordance, and the near-edge scroll tracking all follow whichever end of the list is currently newest (`isNearNewestEdge`/`newestEdgeScrollTop`). Clicking the toggle itself now lands on the literal first message of the newly chosen order (`jumpToStartRef`) — oldest-first genuinely opens at the oldest message, not always the newest one re-pinned to the opposite edge, which is what made the two orderings look identical before. Purely a client-side view toggle — no backend or storage change.
- **Provider bridge audit (C14.6–C14.8, #154, #155, #156)**: diagnosed why Hub-delivered messages weren't reaching live sessions for Grok, Gemini/Antigravity (`agy`), and Codex, using the same scrutiny applied while building the Claude Channel. Grok's leader-mode ACP delivery path is implemented correctly but needs a running `--leader` process (#154, documentation/UX gap, not a code bug). Gemini/agy's managed-worker delivery passes the prompt as `--prompt <text>`, but `agy --help` documents `--prompt` as a bare `--print` alias — the real prompt is silently dropped, producing off-topic replies (#155, real bug, root-caused, not yet fixed). Codex delivery likely fails silently for a live session the user started by hand because nothing auto-registers it with the Hub, and even a resolved thread is only ever turned through a disposable headless `app-server` client, never the visible TUI (#156). Task breakdowns for each provider's own agent are in `.agent/cache/AGENT_BUS.md` and the linked issues; no fixes were made to any of the three bridges in this round.
- **Grok leader channel (C14.6 / #154)**: Hub inject still uses documented ACP (`grok agent --leader stdio`). Shared Hub → Channels and Orchestrate can start `grok agent leader` and open `grok --leader` when `~/.grok/leader.sock` is missing. Standalone TUIs stay capture-only. A Hub task ping reached a live Grok session.
- **Source size refactor, Grok's frontend slice (I8 / #158, #152)**: `ConfigPanel.tsx` and `MessagerPanel.tsx` split under 500 LoC; Channels UI is `hub/ChannelsTab.tsx`. Fabricated `managed-<pid>` ids are rejected.
- **Source size refactor, Claude's slice (I8 / #158)**: `crates/hub/src/bridge/claude_channel.rs` (1,069 LoC) split into `hub::bridge::channels::claude::{workspaces,events,reply,permissions,terminal}` (largest file 394 LoC); `crates/claude/src/main.rs` (613 LoC) split into a thin `main.rs` entry point plus `main/{cli,protocol,server}.rs` (largest 307 LoC, using `#[path]` module attributes since a binary crate root can't resolve submodules into a same-named directory implicitly); `src/components/settings/SettingsApp.tsx` (812 LoC) split by tab into `settings/tabs/{shared,GeneralTab,WorkspaceTab,MemoryTab,OrchestrationTab}.tsx` (largest 242 LoC), `SettingsApp.tsx` itself now 457. Every touched file is ≤500 LoC. Public API (`hub::{poll_channel_events, ...}` crate-root re-exports), the MCP protocol surface, CLI subcommands, and Settings UI/state behavior are all unchanged — only module boundaries moved. Added a few module-boundary tests (`terminal_exec_prefix_*`, `handle_request_initialize_declares_both_channel_capabilities`, `handle_request_records_a_permission_request_exactly_once`).

### Changed

- **Orchestrate Setup Section Layout Alignment**: Switched the Orchestrate configuration panel layout (`ConfigPanel.tsx`) from a multi-column responsive bento grid (`repeat(auto-fit, minmax(360px, 1fr))`) to a clean, full-width vertical column layout (`flex-direction: column`, `gap: 1.25rem`). Removed redundant individual bottom margins across child panels (`WorkspaceRootSection.tsx`, `HarnessReadinessPanel.tsx`, `WorkSessionSection.tsx`, and `DetectedProcessesSection.tsx`) to eliminate double-margin spacing artifacts and provide ample horizontal space for paths, controls, and session inputs.

### Fixed

- **Terminal Grid "Launch any of the 0 supported harness CLIs" showing 0:** the empty-grid helper text read `Object.keys(harnessCounts).length`, but `harnessCounts` only tallies currently *open* terminal panes per harness (empty before anything is launched), not the supported-harness list. Now reads `ALL_HARNESSES.length`, the actual palette of launchable harnesses (`terminal/HarnessTerminalGrid.tsx`).
- **Local Llama.cpp readiness dot stuck red when installed:** `llamacpp_health()` probed only `llama-server`, but llama.cpp installs its tools under several names depending on the packaging (`llama-server` / `llama-cli` / `llama-run`, or a bare `llama`). A freshly-installed llama.cpp therefore showed a red "not installed" dot while equivalently-installed Ollama and Mistral Vibe went green. Health now accepts any of those names (`local_runtime_health_multi`), and the `detail` string lists what it searched for so a still-red dot is self-diagnosing. Pre-2024 names (`server`, `main`) are deliberately not probed — too generic to match safely against an arbitrary PATH.
- **Managed harness worker reaping (#222):** Start managed now retains ownership
  of its child process instead of dropping it after recording the PID. A worker
  that exits during the short startup grace period is waited/reaped and the UI
  reports its exit code with a **Start managed** retry action. Longer-running
  workers are reaped on completion and atomically clear only their matching
  managed-session PID, so an old reaper cannot mark a replacement worker dead.
  Ordinary one-shot harness spawns also drain and reap their child process.
- **Blank white main window:** `harness/types.ts` was accidentally overwritten with Orchestrate config types, so Vite failed to load harness exports and React never mounted. Restored the harness session/delivery types.
- **Orchestrate persistence and process discovery:** the selected workspace
  root and persisted team roster survive restart. The discovery action now
  toggles between **Detect running agents** and purple **Hide detected
  agents**, making its visibility state clear and avoiding any implication
  that a discovered terminal process is automatically controllable.
- **Tagged harness-delivery failure reporting (C12)**: A failed Tauri harness
  injection no longer aborts the entire recipient batch and masquerades as a
  generic send failure. Chat & Memory now retains the durable post and lists
  every rejected or unavailable target in the owner-facing delivery alert.
- **Session-message IPC serialization (C10–C12)**: Tauri now accepts the
  camelCase nested payload used by Chat & Memory for tagged and ordinary
  work-session sends (`isTask`, `isWake`, and `sessionId`), preventing tagged
  sends from failing before delivery with a missing `is_task` argument.
- **Standalone Settings window reliability (regression on S3 / #129, #153)**:
  the Settings window now reliably opens (explicit focus on first creation),
  closes (`core:window:allow-close` was missing from the app's capability,
  so the in-window Close button's `close()` call was silently rejected by
  Tauri's permission system while the OS window-manager `X` bypassed it), and
  reopens repeatedly within the same app run without requiring a restart
  (Settings is no longer hidden-and-kept-alive like the tray-resident main
  window). Also replaced a panicking `.unwrap()` in the shared window-close
  handler that could take down the whole app.
- **Claude's chat replies disappearing on every new message (#150 follow-up)**:
  `record_channel_reply` gave every reply in the same session the identical,
  non-unique subject `channel:session:<id>:reply`. The desktop Chat & Memory
  view's per-post dedup (meant to collapse team fan-out *copies* of one
  broadcast post, not distinct sends) treated every reply as the same post
  and kept only the most recent, so each earlier reply from Claude vanished
  the instant a new one arrived. Each reply's subject is now uuid-suffixed,
  matching the pattern `send_session_message` already uses by default.
- **Any agent's chat capture overwriting another agent's, in the same session (#150 follow-up, same bug class as above)**: `record_harness_capture` — the C12 poller that pulls each harness's own on-disk transcript into the Hub for Grok/Chat-Codex/Claude/Gemini alike — gave every captured chunk in a session the identical, non-unique subject `channel:session:<id>:capture` regardless of which agent authored it. The same per-post dedup collapse applied across agents, not just within one: a fresh capture from any agent made the desktop chat appear to silently overwrite whatever the *previous* capture (from any other agent) had shown. Each capture's subject is now uuid-suffixed the same way.

---

## [0.1.0] - 2026-01-31 (Current)

### Added

- Shared Hub implementation for local-first memory and communication: durable
  memory promotion/deletion/compaction, inbox polling, deduplicated wake
  requests, Tauri commands, and desktop Shared Hub navigation.

- Shared Hub lifecycle controls: short-term age-out and stale-memory purge,
  message/wake status resolution, and persisted wake human-gate/auto-wake
  policy exposed through the `ca` CLI and Tauri commands.

- M6 acceptance coverage for cross-agent handoffs: provenance is now exposed
  on `MemoryRecord`, source-aware writes are supported, and an integration
  test verifies handoff retrieval, wake deduplication/resolution, and Markdown
  export together.

- Shared Hub Wakes panel now exposes persisted wake policy controls and a
  pending-wake delivery action, completing the desktop side of C4's standing
  policy boundary.

- C5 workflow orchestration now supports bounded parallel stages, queued agent
  release, retry limits, failed terminal state, CLI/Tauri commands, and Shared
  Hub task controls.

- C6 now provides per-agent budget tracking, exhaustion pause, durable Markdown
  delegation handoffs, wake blocking, and human-controlled resume through the
  CLI/Tauri Hub boundary. Automatic provider spend reporting remains open.

- Tauri agent execution now enforces configured budgets before provider calls
  and records one call unit after successful completions, triggering the
  durable exhaustion handoff when a role reaches its limit.

- Cancelled Tauri runs now write a reviewable shutdown handoff under the shared
  Markdown handoff directory and emit a durable delegation message.

- Shared Hub now exposes a Budget tab for configuring per-agent limits,
  recording caller-defined usage, viewing pause state, and resuming agents.

- Added an atomic pre-provider budget reservation command so external adapters
  can reject over-limit calls before invocation, matching Tauri enforcement.

- C4 task-level delegation approval is now persisted and exposed through CLI
  and Tauri workflow creation, with a regression test for ungated task wakes.

- Fixed browser-mode startup errors by guarding Tauri invocation/event APIs and
  reporting when a command requires the desktop runtime.

- **AGPL-3.0 license** for open-source distribution (`1b580e3`)
- **Local model serving** via Ollama and file-based memory persistence (`8a098ec`)
- **Android companion app updates** with improved UI and stability (`2c3d4ff`)
- **Cargo workspace** with root-level `Cargo.toml` and updated `.gitignore` (`dc5ec99`)
- **Android remote control app** with TCP/IP connectivity to the desktop app (`0bd5e73`)
  - Kotlin + Jetpack Compose + Material 3
  - WiFi-based connection to desktop TCP server on port 5555
  - Model browsing, task submission, and real-time event monitoring
- **Dynamic role management** -- add and remove an arbitrary number of agent roles (`75be40a`)
- **Inter-agent communication** via `[[ASK_AGENT:RoleName]]` markers with authorization modal (`bf42181`)
- **User-in-the-loop interaction** via `[[ASK_USER]]` markers with input modal (`b19a8ee`)
- **Task cancellation on app close** -- agents are cancelled when the window is closed (`ad9bd8e`)
- **MCP server support** -- configure Model Context Protocol servers (sequential-thinking, filesystem, memory) (`9c013e7`)
- **Markdown report generation** -- agents produce a project memory file at end of task (`d8fa18b`)
- **Agent activity viewer** -- real-time event log with colored badges per agent role (`e5e29df`)
- **Agent resource system** -- `.agent/` directory with prompts, rules, and workflows (`af3e681`, `c1d16f7`, `678a3f3`, `f71afc9`)
  - Prompts: system instructions per role
  - Rules: constraints and guidelines
  - Workflows: step-by-step procedures
  - Resource preview modal
- **Governance documentation** -- AGENTS.md and supporting project docs (`4e7eb54`)
- **Reviewer role** and workspace directory browser button (`688f6eb`)
- **Provider and model dropdowns** -- dynamic UI for selecting LLM providers and their models (`df94f84`)

### Changed

- **Complete rewrite** from previous Python-based architecture to Tauri 2 + Rust + React 19 + TypeScript (`db5066d`)
  - Frontend: React 19 with glass-morphism dark theme
  - Backend: Rust with Tokio async runtime
  - IPC: Tauri command/event system replacing previous approach
  - Build: Vite 7 for frontend, Cargo for backend

### Fixed

- **App styling** -- resolved CSS issues after the Tauri rewrite (`6bee41d`)
- **Model naming** -- corrected model name display and selection (`50721ff`)

---

## [0.0.1] - 2025-12-13 (Pre-Tauri)

Initial Python-based prototype with GUI.

### Added

- **Base code** with initial agent orchestration logic (`dd366d3`)
- **File system tools** with tests (`e264110`)
- **Argument parser and GUI** for desktop interaction (`bd583bb`)
- **Multi-model role selection** -- reviewer role with ability to assign different models per role (`c8ffecb`)
- **GUI tests** (`eb27d36`)

---

## Version History Summary

| Version | Date       | Milestone                                         |
| ------- | ---------- | ------------------------------------------------- |
| 0.1.0   | 2026-01-31 | Tauri 2 rewrite, multi-agent orchestration, Android app, MCP, remote control |
| 0.0.1   | 2025-12-13 | Initial prototype with Python GUI                 |

---

## Versioning

This project uses [Semantic Versioning](https://semver.org/):

- **MAJOR**: Incompatible changes to the agent system, IPC contract, or configuration format
- **MINOR**: New features (providers, agent capabilities, UI components) in a backwards-compatible manner
- **PATCH**: Bug fixes and documentation updates
