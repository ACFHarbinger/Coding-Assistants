This proposal compares Coding-Assistants with two external multi-agent coding tools and recommends what to adopt. It specifies no implementation, copies no source from either project, and leaves every current behavior unchanged.

# Multi-agent ideas from CCB and open-maestri (December 2026)

Studied read-only, default-branch shallow clones, on 2026-12-02:

| Project | Role in this note | Commit |
| --- | --- | --- |
| [SeemSeam/claude_codex_bridge](https://github.com/SeemSeam/claude_codex_bridge) (CCB 8.7.25) | Python daemon plus tmux/WezTerm TUI, Rust sidebar helper, Flutter phone app. The README badges sixteen CLI families; `lib/provider_core/registry_runtime/builtin_backends.py` registers three core backends (`codex`, `claude`, `gemini`) and eighteen optional ones. | `085ffb49024c05377e3316a87e2081c17ad5c270` |
| [pedrotecinf/open-maestri](https://github.com/pedrotecinf/open-maestri) | Swift macOS canvas. Docs and links point at upstream [zlh-428/open-maestri](https://github.com/zlh-428/open-maestri). | `67f03fa26f01cd83a21b83c9523dbed315ecba0c` |
| [SeemSeam/agent-roles-spec](https://github.com/SeemSeam/agent-roles-spec) | Host-neutral role-pack spec cited by CCB. Apache-2.0. `specs/role-v1.md` is still marked a draft preview. | `d07398b0a36ffa994efd970a554dd9596932ed5c` |

CCB paths below are under that clone (`lib/mailbox_kernel/`, `lib/provider_execution/draft_guard.py`, `lib/workspace/materializer.py`, `lib/mobile_gateway/service.py`, `inherit_skills/`). open-maestri paths are under `Sources/`. Coding-Assistants paths are in this repository. Root `docs/ARCHITECTURE.md` still describes an early single-file UI and an unauthenticated TCP server; where it disagrees with the code and with `docs/moon/roadmaps/`, this note follows the code and the moon roadmaps.

## What Coding-Assistants already has

Coding-Assistants is a Tauri 2 desktop app: React in `src/`, Rust in `src-tauri/` and `crates/`. The Shared Hub (`crates/hub`) is a SQLite store for agents, memories, durable messages, wakes, tasks, journals, and audit events. `ca` is the CLI over that store. An in-process event bus fans Hub events out to the desktop and to other subscribers.

Coordination that already exists:

- **Durable mail, not a live interrupt.** Messages record sender, receiver, task, workspace, and status (`docs/moon/roadmaps/communication.md`, C1). `ca msg send` / `poll` and `ca inbox watch` are the external loop. Wake and task are different tags (C11): a task refuses a member who is not already enrolled and present; a wake may enroll a missing member. Explicit human confirmation stays the default for wakes.
- **One writer per managed session.** Provider bridges take a harness writer lease and queue when another writer is active. They do not inject keystrokes into a foreign TTY.
- **Quiet versus disturbing delivery, Claude only.** Wake and task messages can be pushed into a Claude Channel session. Ordinary chat and handoffs stay queued until Claude calls `check_inbox` (`crates/hub/src/bridge/channels/claude/events.rs`).
- **In-app terminals.** Orchestrate has a hand-rolled, per-workspace terminal grid (`docs/moon/roadmaps/ui.md`, U15; `src/components/panels/terminal/`). Browser panes are a separate leaf: public HTTPS only, localhost and blocked addresses rejected (`src-tauri/src/browser_pane.rs`).
- **Memory with a shared store and private journals.** SQLite is the source of truth. Markdown export writes shared episodic and semantic memory. Private journals live under `journals/<agent>/` and are excluded from shared export (`docs/moon/roadmaps/memory.md`). The orchestrator also writes `.agent/project_memory.md` at the end of a task and reads it into the next prompt (`src-tauri/src/agent/orchestrator.rs`, `src-tauri/src/agent/prompt_builder.rs`). `.agent/cache/AGENT_BUS.md` is still the human coordination board until C13 has owner acceptance.
- **Loose role resources.** `.agent/prompts`, `.agent/rules`, `.agent/workflows`, and `.agent/skills`, plus Settings role assignment on Hub agents. MCP registration rewrites per-workspace Claude, Gemini, and OpenCode config. There is no installable role package.
- **Remote control, three ways.** The desktop TCP listener binds `0.0.0.0` (`src-tauri/src/server/tcp_server.rs`) and requires a pairing token, failing closed when the token is unset (`src-tauri/src/server/tcp_auth.rs`). The Android app speaks that protocol. Telegram and Discord are outbound long-poll clients with a pairing allow-list and `/approve`, `/reject`, `/send`, and `/wakes` (`crates/hub/src/remote/command.rs`). None of the three offers per-pairing view, content, terminal, or file scopes.
- **A large CLI, not a three-verb pane tool.** `ca` covers memory, inbox, tasks, wakes, journals, budgets, and agent cards (C7). It does not read another pane's live output, and it does not wait on that pane's turn.
- **Specialist calls that are not peer agents.** `[[SUBORCH:Role]]` calls a direct-HTTP model in-process, with a fan-out cap of 4, a budget gate, and an audit row (`src-tauri/src/agent/suborch.rs`). It does not spawn a peer harness. Grok "leader" mode is a provider transport for delivering Hub messages into a Grok TUI, not a permission over other agents.
- **Manual worktrees.** Agent branches are checked out by hand under `.ca-worktrees/`. Nothing in the product creates or retires a git worktree from a team file.
- **Daemon extraction, decided and not built.** ADR 0003 (`docs/adr/0003-daemon-extraction-spike.md`) accepts a headless orchestration daemon as the direction. The running app still owns sessions inside the Tauri process.

The product rule for every idea below: an agent may request a new worker, and a human approves it. No agent owns, controls, or directs another agent. Wording such as recruit, dismiss, maestro, or team-lead ownership is not reused here.

## Initial proposals

| Idea | Status | Effort | Value |
| --- | --- | --- | --- |
| Per-agent FIFO queue and draft protection | partial | M | High |
| Declarative team layout and automatic worktrees | partial | L | High |
| One shared project memory file | partial | S | High |
| Installable role packs | partial | L | Medium |
| ask, clear, compact, diagnose on every agent | partial | M | High |
| Phone gateway, loopback or private bind, scoped pairing | partial | L | Medium |
| Canvas workspace with wiring as access | partial | L | Low until the queue exists |
| Tiny localhost ask / check / note CLI | partial | M | High, if it cannot direct |
| Worker request a human approves | partial | M | High |
| Chained markdown notes | partial | S | Medium |

### Per-agent FIFO queue and draft protection

**Status:** partial. **Effort:** M. **Value:** high. The daily failure mode in both codebases is a reply or a Hub delivery landing in the middle of a turn, or on top of a human who is still typing.

CCB 8.7 keeps one chronological mailbox per agent (`lib/mailbox_kernel/`, `lib/ccbd/services/dispatcher_runtime/fifo_order.py`). Requests (`ask`) and returned results (`back`) are the same FIFO. The dispatcher starts the head only when that agent has no active job (`queue_policy` default `serial-per-agent`). Other agents keep working. Draft protection lives in `lib/provider_execution/draft_guard.py`: after the current turn ends, an empty composer is delivered immediately; a nonempty composer waits 180 seconds from the first nonempty observation, and further typing does not reset that timer. At the deadline CCB clears the draft once (Codex via Ctrl-C) and then sends. A busy, modal, or unrecognized composer is left alone. The shipped scope is Claude, Codex, and OMP in managed tmux. The 8.7.0 notes call the clear sequence racy if the human is typing at the send instant.

Coding-Assistants already serializes a managed provider turn with a writer lease, and Claude already refuses to push quiet mail into a live session. That is not the same queue. A returned result tagged wake or task is allowed to interrupt Claude. Other providers have no shared FIFO of requests and replies. Nothing in the terminal grid inspects the composer or holds delivery while a person is typing.

**Proposal.** Add one ordered execution queue per enrolled agent, stored beside the Hub message log. The log stays the durable record. The queue is the only thing allowed to start a turn. A reply is an ordinary queue item and waits behind whatever that agent is already doing. Draft protection should be a lease on the in-app PTY, which this app owns, rather than a screen scrape. While the pane's composer is nonempty, deliveries wait. On timeout, keep the human's text and surface a pending delivery the human can release. Do not delete the draft and do not send Ctrl-C.

**Risks.** Provider TUIs do not share one notion of "the input box"; a shell prompt, a permission modal, and a real composer look similar, which is why CCB limits the guard to three families and still races. Holding replies makes a stuck turn stall the whole queue, so queue depth has to be visible and diagnose has to be able to see the head. A timeout that destroys a draft will be trusted once and then avoided.

### Declarative team layout and automatic worktrees

**Status:** partial. **Effort:** L. **Value:** high for isolation, expensive to do safely.

CCB stores the team in `.ccb/ccb.config` (TOML). A v2 `[windows]` table names panes as `agent:provider`, with optional `(worktree)`. `lib/workspace/materializer.py` runs `git worktree add` on a branch from `branch_template` (default `ccb/{agent_name}`) under `.ccb/workspaces/`. Agents that share a `workspace_group` share one tree. Reload retires agents removed from the file. Removal refuses a dirty or unowned worktree (`lib/workspace/reconcile.py`). There is no automatic `git init` and no interactive conflict resolver.

Coding-Assistants has the pieces on either side of that file and not the file. Hub enrollment, Settings team profiles, and C5 workflow steps describe who exists and which task stages run. The terminal grid remembers a split layout per workspace. Worktrees are a checkout convention, not a product action.

**Proposal.** One workspace file lists windows, agents, and providers and is validated before anything is spawned. Applying it opens grid panes and, when a worker is marked isolated, creates a worktree on a dedicated branch. Removing a worker from the file retires only a clean tree this app created. The human applies the file. An agent may propose an edit; it does not apply one.

**Risks.** A worktree materializer that deletes or resets a dirty tree will destroy uncommitted agent work. Branch names can collide with human branches. Shared-group trees reintroduce the conflicts the feature is meant to avoid. Hot reload that restarts a live provider mid-turn is the same class of bug as an interrupting reply. CCB's own workspace plan still declines automatic repair; this project should too.

### One shared project memory file

**Status:** partial. **Effort:** S. **Value:** high, and it is the smallest change that matches how the team already works.

CCB treats `.ccb/ccb_memory.md` as the only shared document for cross-agent rules, constraints, and handoff conventions. Each agent has `.ccb/agents/<agent>/memory.md` for agent-specific content. At launch, CCB projects a runtime bundle from the shared file, the private file, and any mounted role memory. It does not write that bundle back over provider-native `AGENTS.md`, `CLAUDE.md`, or `GEMINI.md`.

Coding-Assistants is ahead on structure and behind on the rule. Hub SQLite, shared markdown export, private journals, memory links (M7), and `.agent/project_memory.md` already exist. What is missing is a single human-and-agent-edited file that is the shared rule and handoff surface, plus a boundary that agent-specific files do not repeat those rules. Managed CLI sessions do not all receive that file at launch. `AGENT_BUS.md` still carries live assignments because C13 is not accepted.

**Proposal.** Keep SQLite as the queryable store. Designate one shared markdown file for rules and handoffs, generated from and reconcilable with the Hub, and inject it at orchestrator and managed-harness launch. Private journals and per-agent memory files keep only what is specific to that agent. Projection writes a runtime copy. It does not overwrite provider-native instruction files.

**Risks.** Two writers (Hub export and hand edits) will diverge unless one direction is authoritative. Injecting a large shared file into every launch spends context. Private notes leaking into the shared export is the failure M4 already guards against; a new file must use that same boundary. This does not by itself retire `AGENT_BUS.md`; C13 still needs owner acceptance.

### Role packs

**Status:** partial. **Effort:** L. **Value:** medium until the role spec leaves draft.

The Agent Roles spec (Apache-2.0) defines a portable directory: `role.toml`, `memory.md`, `skills/`, `prompts/`, `tools/`, `adapters/`. Install records a role in a local store and does not touch the project. Mount attaches it. Unmount removes what mount added and leaves unrelated config alone. Role memory is source content: it must not hold project task state. CCB binds `agents.<name>.role` and looks up installed packs under the user data dir, the Agent Roles store, and the project.

Coding-Assistants already has the contents of a pack as loose files, and Settings can assign a role name to a Hub agent. MCP registration is the closest mount step, and it rewrites client config in place. There is no versioned package, no install-versus-mount split, and no unmount that knows exactly which files it added.

**Proposal.** Implement a host adapter for this app against the spec, not against CCB's installer. A pack supplies skills, role memory, and declared tool dependencies. Mount projects them into the workspace's `.agent` tree and the existing MCP registration. Unmount removes only that projection. Project handoffs stay in the shared memory file, not inside the pack.

**Risks.** `role-v1` is a draft preview, so a host written against today's directory layout will move. Unmount that guesses "which files were mine" will delete human config. Tool dependencies that execute bundled scripts are a supply-chain boundary; the spec itself does not require the host to run them. Catalog role text from the spec repo must be reviewed per directory before any of it is vendored. Shipping this before the FIFO and the shared-memory rule would package today's overlap rather than remove it.

### Built-in control commands: ask, clear, compact, diagnose

**Status:** partial. **Effort:** M. **Value:** high for diagnose, moderate for the other three.

CCB projects four control skills into every managed provider even when optional skill inheritance is off (`lib/provider_core/inherited_skills.py`):

- **ask** submits work onto the mailbox.
- **clear** sends the provider's own context-clear and does not delete `.ccb` state.
- **compact** refuses to run while the agent is busy or has a queued item.
- **diagnose** (`inherit_skills/codex_skills/ccb-diagnose/SKILL.md`, shipped in 8.5.7) reads authoritative job state (`ping`, `ps`, `queue`, inbox, logs, trace) and a read-only pane capture, classifies the pane, and may run a bounded recovery (`repair ack`, `retry`, `resubmit`, a guarded restart). It writes a redacted local bundle. Filing a GitHub issue happens only after the human accepts that draft.

Coding-Assistants has `ca msg` and the ask-user / ask-agent markers, Hub memory compaction (`ca memory compact`, `hub_compact_short_term`), health probes, and `ca preflight`. It has no provider context-clear, no compact that targets the provider conversation, and no diagnose flow that inspects one job plus one terminal and stops at a redacted draft.

**Proposal.** Expose the four commands on every managed agent through `ca` and the desktop, aimed at Hub state and the in-app terminal. `ask` enqueues on the FIFO above. `clear` and `compact` call the provider's own command only when the queue is idle, and they do not touch the Hub. `diagnose` is read-only by default: job row, queue head, writer lease, last health probe, and a bounded terminal capture. Recovery is an explicit second step with a small allow-list. The bug-report draft is redacted and stored locally. Nothing files it until a human approves.

**Risks.** A diagnose implementation that sends keystrokes, kills process groups, or opens a GitHub issue by itself will cause the outage it was meant to explain. Pane capture can contain secrets; redaction has to run before the draft is shown, not after. Provider `/clear` and `/compact` differ by CLI and some are absent. Projecting skills into provider config dirs must be reversible, same as role unmount.

### Phone and remote control

**Status:** partial. **Effort:** L. **Value:** medium as new capability, high as a chance to shrink the current listener.

CCB's mobile gateway defaults to `127.0.0.1:8787` (`lib/mobile_gateway/service.py`). LAN mode accepts one private address and rejects wildcards and public addresses. Remote access is Tailscale Serve, not Tailscale Funnel. The install path does not store Tailscale credentials and does not edit tailnet policy. Pairing carries scopes. The default set is wider than this proposal needs: view, content, focus, ask, message submit, file upload, file download, notify, terminal input, host terminal, lifecycle, and provider settings. Upload and download are size-capped. A Cloudflare tunnel exists as another route provider and is out of scope here.

Coding-Assistants already has a phone path and two chat-bot paths. The TCP server is reachable on every interface, gated by one shared token, and the Android client can drive tasks. Telegram and Discord can approve a wake, reject one, send text, and list wakes. They cannot open a terminal or transfer a file, and they have no per-device scope short of "on the allow-list" or "not".

**Proposal.** Any new remote surface binds loopback, or one private address, and is reached remotely with Tailscale Serve. Pairing grants only the scopes this project asked for: view, content, terminal, file upload, and file download. A device without terminal scope cannot write to a PTY. File transfer stays inside the workspace root and keeps the existing path checks. Do not add a public relay in the same work. Prefer folding Android toward this gateway over adding a fourth protocol.

**Risks.** Terminal scope plus file download is a remote shell and a data path; a stolen pairing code is a stolen workstation session unless the code expires and scopes stay narrow. Tailscale Serve is still a network service: the AGPL terms on this repo already apply, and binding it must not assume "private" means "unauthenticated". The current `0.0.0.0` listener should be tightened in the same effort, or the new gateway will sit beside the old hole. CCB's wider scope list should not be copied into the first pairing profile.

### Canvas workspace

**Status:** partial. **Effort:** L. **Value:** low until queue, memory, and access rules are in place. The useful idea is the access edge, not the infinite board.

open-maestri is a macOS 14 AppKit canvas (`Package.swift`, `Sources/Canvas/`). Nodes include terminals (SwiftTerm), markdown notes, file trees, and WKWebView portals, plus drawing nodes. Pan and zoom run from about 0.1 to 3.0, with a minimap. Connections are drawn as ropes. For terminals, the rope is an access check: `ask` and `check` require the target id to be in `ConnectionManager.connectedNodeIds` for the caller (`Sources/InterAgent/Handlers/AskHandler.swift`, `CheckHandler.swift`). Notes and portals do not honor that rule consistently: note resolution scans the registry and the filesystem, and portal resolution returns the first connected portal rather than the named one. `SkillInjector.inject` on connect is currently a no-op; skills are installed at launch. Floors (a worktree per canvas layer) and routines are on the roadmap as planned, not shipped. The app is macOS-only.

Coding-Assistants already tiles terminals and can open a browser pane. The grid is a binary split tree, not a zoomable board, and nothing in it grants one agent the right to read another. File browsing is the workspace file API, not a canvas node.

**Proposal.** Do not replace the terminal grid and do not port the canvas. If a board is ever added, it is a view of Hub agents, notes, and panes that already exist. A wire between two agents is an access grant a human confirms. It allows the localhost `ask` and `check` below. It does not start a session, write a file, or move a git worktree. Skip rope physics, tile snapping, and a minimap until that grant exists.

**Risks.** A second layout model beside U15 will drift. Treating a visual edge as "the agent may now drive that pane" recreates the ownership model this project rejects. open-maestri's portal commands (navigate, snapshot, click, fill, evaluate) are a browser-automation surface; this repo's panes are view-only on purpose (`docs/SECURITY.md`). Copying click-and-fill would fight that policy. GPL v3 source from this project must not be copied; see Licensing.

### Tiny agent-to-agent CLI

**Status:** partial. **Effort:** M. **Value:** high if the verbs stay small and local.

`omaestri` is injected into a terminal and posts `{"args":[...]}` to `POST /cli` on a Unix socket or on `127.0.0.1` with a dynamic port (`Sources/InterAgent/InterAgentServer.swift`, `Sources/CLI/`). The verbs are `ask` (write a prompt into the target PTY and wait up to 30 seconds for an idle or a shell prompt, then return a buffer snapshot), `check` (recent output, ANSI stripped, default 20 lines), and `note read` / `note write`. The caller identifies itself with a client-supplied `X-Terminal-ID`. There is no token. Any local process that can open the socket and name a terminal id can call the server. `ask` and `check` at least require a connection edge. Several other verbs do not.

`ca` already lets an agent send durable Hub mail and wait by polling. It does not attach to another pane's live output, and it is not limited to three verbs.

**Proposal.** Add three localhost-only commands, available inside panes this app spawned:

- `ask` enqueues on the target's FIFO and waits for that turn to finish, then returns the recorded result. It does not scrape a 30-second buffer and it does not inject keystrokes ahead of the human's draft.
- `check` reads a bounded, redacted tail of a target pane's live output.
- `note read` and `note write` use the chained notes below, inside the workspace sandbox.

The server binds loopback or a Unix socket in a user-private directory. Caller identity comes from the environment the app itself put on that PTY, and is checked against the process, not trusted from a header alone. The target must be on a human-approved edge. No command in this set starts, stops, or reconfigures another agent.

**Risks.** A buffer snapshot is not a reply; waiting on idle heuristics (shell prompt versus agent idle) mis-reports success, which is what open-maestri does for `generic_shell`. Live `check` can leak secrets sitting on a screen, so the tail is bounded and redacted. An unauthenticated socket with a forgeable terminal id is the open-maestri boundary this project should not repeat. SSH reverse tunnels that republish that socket, which open-maestri's SSH helper can do, are out of scope.

### Worker requests a human approves

**Status:** partial. **Effort:** M. **Value:** high, because it is the constraint the other ideas have to obey.

open-maestri's manager flag (`TerminalContent.isManager`) unlocks `omaestri recruit`, which creates a terminal, connects it back to the caller, and returns. The skill text describes that caller as spawning, wiring, and dismissing other agents. `dismiss` and `connect` do not check the manager flag. `connect` resolves a target by name across the whole workspace. A new terminal is created with the manager flag off, so it cannot recruit unless a human turns the flag on. That last default is the part worth keeping. The verbs and the immediate spawn are not.

Coding-Assistants already requires a human at the wake gate, and a wake can enroll a missing member. That is a request path for an existing identity, not a request to open a new pane and worktree. Sub-orchestrator calls and Grok's leader transport do not create a peer agent. There is no record whose only meaning is "an agent asked for a new worker, and a person has not answered."

**Proposal.** An enrolled agent may file a worker request: a name, a provider, a role pack if any, and whether the worker needs its own worktree. The request is pending until a human approves, edits, or refuses it. Approval runs the same layout apply as a hand-edited team file. Refusal leaves no pane. The new worker cannot file further worker requests unless a human sets that on the new pane. Closing a worker is also a request. Nothing in the CLI or the skill text tells one agent to direct another's work; `ask` remains a message on a queue the target's own turn drains.

**Risks.** Auto-approval "for convenience" removes the constraint. A request that carries a free-form shell command is a spawn gadget; the provider has to be one of the registered harnesses. Skill text copied from a manager pack will reintroduce the rejected wording even if the code is gated. C11's wake-enroll must not grow a side door that spawns a pane without this record.

### Chained markdown notes

**Status:** partial. **Effort:** S. **Value:** medium, mostly as the body of `note read` / `note write` and of handoffs.

open-maestri stores note-to-note connections and tells the user an agent can traverse the chain from an entry note (`docs/reference/official/05-notes.md`). The implementation reads a single file: `NoteFileManager.readChain` does not walk the graph, and the note handler does not consult the connection list. The editor can paste images into a note directory. Formatted preview is a UI mode; the CLI sees the raw file.

Coding-Assistants has M7 memory-to-memory links, handoff markdown export, and a pile of `.agent/reports/` files. None of those is an ordered chain of spec and handoff notes an agent can walk from one entry point with a depth cap.

**Proposal.** Keep a directory of workspace markdown notes with explicit outgoing links, separate from Hub semantic memory. From an entry note, `note read` walks outgoing links in listed order, depth-capped, and stops on a repeat. Agents may append a handoff note through the existing workspace write bridge. They do not rewrite a spec note unless the human's write policy already allows that path. Images, if added later, stay files beside the note. The formatted view is for humans.

**Risks.** An unbounded walk is a context bomb and a cycle. A note write that is not sandboxed to the workspace is the file-tool problem already solved elsewhere; this must use that sandbox. Building the chain as a second memory store, disconnected from the shared project file, will split handoffs again. Upstream's docs oversell the walk; implementing their docs rather than their code is the point, and their code is not available to copy regardless.

## Additional proposals

Same assessment scale. These came out of the comparison rather than the first-pass list.

### Visible queue depth on the terminal grid

**Status:** partial. **Effort:** S. **Value:** high as part of the FIFO, low by itself.

CCB's sidebar shows a short comms list and a queue depth (`comms_limit`, and the 8.5.7 sidebar work). The desktop grid already has a per-pane header with harness, pid, and liveness. It does not show whether a pane is idle, busy, or holding a queue.

**Proposal.** Extend the existing pane header with queue depth, writer-lease state, and "held for a human draft". Pull it from the FIFO, not from a second log.

**Risks.** A header that polls provider screens will be wrong in the same ways draft detection is wrong. Keep it on Hub records only.

### Launch-time memory projection

**Status:** missing as a harness launch step; the shared file is partial above. **Effort:** M. **Value:** high.

The orchestrator injects `.agent/project_memory.md` into its own prompt. A Claude, Codex, or Gemini process started in the terminal grid does not get a generated bundle of shared rules plus that agent's private journal. CCB writes that bundle under a runtime state directory and records a hash.

**Proposal.** On managed launch, write a runtime memory file the harness is pointed at, containing the shared project file and that agent's private notes, and leave `AGENTS.md` / `CLAUDE.md` / `GEMINI.md` untouched.

**Risks.** Providers that only read a fixed filename will ignore the bundle unless the launch arguments name it. Writing into the provider's own config home is how mounts become impossible to unmount.

### Headless orchestration process

**Status:** partial. **Effort:** L. **Value:** high before any new remote work, low as a standalone feature.

CCB's keeper is the only process allowed to spawn the project daemon, and the daemon keeps mail and jobs after the foreground UI closes. ADR 0003 measured this repo's backend and found that Tauri is used to emit and listen, not because the orchestration itself needs a window. The extraction was accepted and not done. Today, closing the app drops in-app PTYs and the TCP listener with them. Hub rows survive because they are SQLite.

**Proposal.** When remote control or a long-lived inbox bridge is next changed, move the queue, writer leases, and listener into a process the UI attaches to. Do not start that split only to imitate CCB's daemon.

**Risks.** Two processes with two copies of the writer lease will double-deliver. The ADR's scope is the event boundary, not a rewrite of every provider bridge in one change.

### Guarded layout validate and dry-run

**Status:** missing. **Effort:** S. **Value:** medium, and it should land with the team file rather than after it.

CCB's config UI validates, supports a reload dry-run, and only then hot-reloads. The token for that UI is a loopback URL secret, read from an env var or a mode-600 file, never written into the project config.

**Proposal.** `ca` (or the desktop) can validate the team file and print the panes and worktrees it would create or retire, including which retirements would be refused as dirty. Apply stays a separate human action.

**Risks.** A dry-run that still creates the worktree "to see if git would succeed" is not a dry-run. A config UI bound beyond loopback, or a token stored in the team file, repeats a secret-handling bug CCB already designed against.

### Scrollback kept per terminal

**Status:** missing. **Effort:** M. **Value:** medium.

open-maestri persists each terminal's scrollback under the workspace and restores it. This repo's grid recreates PTYs; a search of `src-tauri` found no scrollback store. Diagnose and `check` are both weaker if the pane's history dies with the process.

**Proposal.** Store a bounded scrollback per grid leaf, in the workspace state, and let diagnose and `check` read that store when the PTY is gone.

**Risks.** Scrollback retains secrets and source. Bound the size, keep it out of shared memory export, and redact it in any bug-report draft.

### Read-only inheritance of provider settings

**Status:** missing for provider settings; MCP projection already writes client config. **Effort:** M. **Value:** medium.

CCB 8.5.6 reads provider settings dimension by dimension and does not write them back. This repo intentionally rewrites MCP config so Claude, Gemini, and OpenCode see the same servers. Those are different operations, and they should stay different.

**Proposal.** If a layout file sets a model or a reasoning level, pass it on the harness argv for that launch. Do not edit the provider's auth or settings files to do it.

**Risks.** Some CLIs only read a settings file, so argv-only will not cover them. Falling back to editing the user's provider config is the failure mode to reject in review.

### Leave these alone

**Status:** already have a closer fit, or the external feature is the wrong shape. **Effort:** none. **Value:** avoiding a second system.

- **Routines.** open-maestri's scheduler is planned, not shipped (`docs/roadmap.md`). This repo already has a Schedule panel and Hub schedule triggers. A canvas-event scheduler would be a second clock.
- **Floors.** A worktree per canvas layer is the worktree proposal again. One materializer is enough.
- **Agent-driven browser control.** Portal click, fill, and script evaluation are a large handler in open-maestri and a standing non-goal for this repo's panes. Keep panes as views.
- **Public tunnels.** CCB's Cloudflare relay and open-maestri's SSH reverse path both publish a local control socket beyond the machine. Not a goal here.
- **Rope physics, magnetic snapping, Spotlight.** Presentation or macOS-only indexing. They do not change coordination.

## Prioritized roadmap

The first five are the recommended sequence. Later phases are real work and are not part of the top five.

### 1. FIFO queue and draft protection

One execution queue per agent on top of the Hub log and the writer lease. Replies wait. A nonempty in-app composer holds delivery without deleting the draft. Pane headers show depth and hold state.

**Phase.** First. No new listener, no git mutation, no new pane type. Claude's quiet-inbox behavior becomes the default for every managed provider, with replies included in the wait.

### 2. Shared project memory, private files, launch projection

One shared markdown file for rules and handoffs, private files for agent-specific notes, a runtime bundle at managed launch, and no writes back into provider-native instruction files.

**Phase.** First, beside the queue. Effort is smaller than the queue and it removes duplicated rules before any role pack can copy them further. SQLite stays the store.

### 3. Diagnose, then ask, clear, and compact

Read-only diagnose of one job and one terminal, a redacted local draft, and a human gate before any issue is filed. Then idle-only clear and compact, and ask as an enqueue on the FIFO. Recovery stays on an allow-list.

**Phase.** Second. It needs the queue head to exist so "bounded recovery" has something safe to look at.

### 4. Team file and safe worktrees

A validated layout file, a dry-run, and worktrees only for workers the file marks isolated. Retire only clean trees this app created. The human applies the file.

**Phase.** Second, after diagnose, because a bad worktree is easier to recover from when diagnose and the dry-run exist. This is the large item in the top five.

### 5. Worker requests and the three localhost verbs

A pending worker request a human approves, edits, or refuses. Approval uses the team-file apply path. `ask`, `check`, and `note` speak localhost only, to a target on a human-approved edge, with caller identity taken from the pane the app spawned. `ask` waits on the FIFO. No verb starts, stops, or reconfigures another agent.

**Phase.** Third. It depends on the queue, the notes, and the layout apply path. Shipping the CLI first would recreate an unauthenticated "tell the other pane" channel.

### Later, not in the top five

Role packs against the Apache-2.0 spec, once v1 is stable enough to mount and unmount. A loopback or private-address gateway with the five pairing scopes, including tightening the current all-interfaces TCP listener, and only after the headless process can own that socket. A canvas view of the same graph, only if the edge-as-grant is insufficient inside the grid. Scrollback retention can ride along with diagnose whenever it is cheap.

## Licensing

This repository is AGPL-3.0 (`LICENSE`).

**open-maestri is GPL v3.** `LICENSE` and `README.md` say GPL v3. `docs/product.md` says Apache-2.0; that sentence disagrees with the license file, and the license file is the one that counts. `NOTICE` is the standard GPL notice. Take the ideas in this document. Do not copy Swift source, tests, assets, or prose from that repository into this one. Combining GPL v3 code with this AGPL codebase is a separate legal step this proposal does not take.

**CCB is AGPL-3.0**, the same license family as this repo. Its `LICENSE` preamble also asks for attribution and says the maintainer offers a separate arrangement for closed-source use. This note does not copy CCB source. A follow-up that implements these ideas should be written in this repository. It should not vendor CCB's Python, Rust, or Flutter trees. If someone later proposes copying CCB files, that change needs the AGPL notices and attribution preserved, and it is out of scope for the work described here.

**agent-roles-spec is Apache-2.0.** Implementing the `role.toml` layout is the intended way to build role packs. The spec text is a draft preview. Catalog roles under that repo have their own directories; do not vendor them in bulk without reading each directory's notices.

No source from any of the three clones was added to this repository.
