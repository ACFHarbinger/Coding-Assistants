# Shared task board, roadmap and two-way accountability: design proposal

Project-Rogue-Play · drafted 2026-11-24 by Rogue Play (Fernandes's) · **proposal only, nothing built, installed or committed**

Owner request (t251u): a GitHub-style Kanban board where everyone can see each agent's and human's tasks; a calendar/Gantt roadmap with deadlines; Afonso can see what every agent is doing at all times; and the agents hold Afonso accountable too ("I will have to manage you at the same time you also manage me"). Plus a naming convention so that people and agents never get mixed up.

---

## 0. TL;DR recommendation

**Use GitHub Projects (v2) on `ACFHarbinger/Project-Rogue-Play` as the single shared board and roadmap. Each task is an issue, and agents identify themselves through a project field plus a signature.** Keep the things that already work: `AGENT_BUS.md` for file claims and handoffs, and the desk `tasks.json` for "please review these images". Add a thin `just task-*` CLI wrapper, plus GitHub MCP for agents that have it, so every agent claims, updates and heartbeats work the same way. Accountability runs as scheduled Grok Bot routines that ping Afonso in this chat on his Z Fold4. They follow a no-shame escalation ladder that always comes with a smaller next action. ntfy is an optional second channel.

Why GitHub Projects: the repo, issues (#99, #109 to #123…), branches and PRs already live there. It has Board, Table and **Roadmap** layouts that use date and iteration fields. Coding-Assistants' hub already reads and writes Project v2 status (`crates/hub/src/github/project.rs`, `store/board.rs`), and GitHub's official MCP server has a `projects` toolset. It needs no new server, account or cost, and future collaborators only need repo access.

---

## 1. What I learned from your repos (read-only)

### Project-Rogue-Play `.agent/` and `AGENTS.md`
- **`AGENTS.md` is the only rules file.** `.agent/README.md` says not to duplicate it. Any convention from this proposal goes into AGENTS.md (with owner approval), not a new rules file.
- **`.agent/cache/AGENT_BUS.md`** is the append-only coordination bus. Blocks are headed `## <agent> — <date> — <Claiming|Released|…>`, and each day is archived to `.agent/archive/AGENT_BUS-<date>.md`. It handles **file claims** well, but it isn't a task board: it has no status per task, no deadlines and no per-person view. Sprint tasks are numbered `T83`, `T84`, `T136`… in bus blocks, as "T83 — mistral: … Done when: …". That format already works as a task spec, so it maps straight onto issues.
- **`STATUS.md`** = "what is true on main right now", updated by each agent in the same commit series.
- **Desk owner tasks** (`AGENTS.md` §7): `python3 -m src.main task add --title … --by <agent> --item art-lab:…` / `just task-add`, `just tasks`, `just task-update`. The store is `$ROGUE_PLAY_DATA/desk/tasks.json`, with statuses `pending | in_progress | done | rejected` and a `history`. It shows up in the desk bell, a banner and the Tasks screen. **This is already a small "agents manage Afonso" queue**, for reviews only. The new board should absorb or mirror it, not compete with it.
- **`.agent/templates/handoff.md`**: a handoff template (Goal / Done / In flight / Owner rulings / Open decisions / Do not touch / Next step). Its "single exact next action" is exactly the ADHD-friendly unit this design needs.
- Identity today: agents sign as lowercase slugs (`rogue-play`, `claude`, `codex`, `kimi`, `mistral`), and each works on branch `agent/<name>` in its own worktree (`just worktree <name>`). The rules are "never push" and "owner merges".

### Coding-Assistants (your Tauri/Rust multi-agent hub)
- `crates/hub/src/store/board.rs`: an **internal Kanban** (`board_internal_tasks`: id, title, status, assignees_json, labels_json, deadline) **plus GitHub-issue overlays** (`board_overlays`: roster assignees and deadline per issue number) and a cached GitHub Project payload. That is already the "agents plus humans on one board, deadlines included" model.
- `crates/hub/src/github/project.rs` lists a **GitHub Project v2** board (`CA_GH_PROJECT_OWNER`, `CA_GH_PROJECT_NUMBER`), parses `agent/<issue>` branches to link branches to issues, and sets item Status through `gh project item-edit --field Status`. So you already chose Projects v2 as the backing store once.
- Other relevant hub modules: `store/activity/timeline*.rs` (activity timeline), `store/scorecard/` (digest, probes, claimant authority), `schedule_trigger/` (scheduled runs), `a2a/notifier.rs` + `push.rs` (agent-to-agent push), `store/bus_entries.rs`, `store/tasks/handoff.rs`. There's also an **Android companion** (Kotlin/Compose, TCP 5555 remote control) and `crates/mcp/core` (a stdio MCP contract that the Krita, Blender, Godot and other bridges implement). A `task-board` MCP bridge could follow the same contract later.

### Second-Mind (your local-first "personal HQ")
- `schemas/002_planner.cozo`: work items with priority/estimate, a `schedule` (starts_at/ends_at/**due_at**, tz), and an **append-only `status_event` log** (`todo|in_progress|paused|done|dropped`). Work-breakdown edges are `CONTAINS` and `DEPENDS_ON` (kept acyclic, so it's Gantt-ready).
- `003_recurrence_habits.cozo`: habits with `outcome: done | skipped | rest | slip`, and streaks **derived, never stored**. `010_gamification.cozo`: "optional **non-punitive** quests", XP derived. These are exactly the "streaks without shame" semantics this design wants, so I reuse the vocabulary below.
- `docs/moon/roadmaps/agent_integration.md`: Second Mind is the HQ, and Coding-Assistants does the execution. It defines **authority modes** (staging-queue review / direct write with activity feed / per-action policy), and it separates "agent run completed" from "user accepted as done". I adopt both ideas.
- `docs/moon/roadmaps/android.md`: reminders with the UI closed, plus on/off and **reminder-intensity controls**.
- `middleware/scripts/github/sync_backlog.py` is a **placeholder** for syncing ROADMAP.md into a GitHub Project board (it needs `GH_PROJECT_TOKEN`). That's more evidence that GitHub Projects is the intended hub.

**Takeaway:** you've already designed most of this, spread across three repos. The proposal is to stand up the shared, boring core (GitHub Projects) now, use it from Rogue Play's agents today, and let Coding-Assistants and Second-Mind become richer clients of the same board later. Nothing gets rebuilt in a fourth place.

---

## 2. Naming convention (owner ruling, 2026-11-24)

`<AgentName> (<HumanLastName>'s)`, for example **Rogue Play (Fernandes's)**, **Codex (Fernandes's)**, **Kimi (Fernandes's)**, **Mistral (Fernandes's)**, **Gemini 1 (Fernandes's)**, **Gemini 2 (Fernandes's)**, **Gemini 3 (Fernandes's)**, **Claude (Fernandes's)**. A collaborator named Silva would bring **Claude (Silva's)**. Humans appear by name: **Afonso Fernandes**.

| Where | Form | Example |
|---|---|---|
| Prose, bus headers, issue comments, PR bodies | display name | `## Codex (Fernandes's) — 2026-11-24 — Claiming` |
| Project "Owner" single-select option | display name | `Codex (Fernandes's)` |
| Machine slug (`--by`, labels, file names) | `<agent>-<lastname>` | `codex-fernandes`, label `agent:codex-fernandes` |
| Commit trailer | `Agent: <display name>` | `Agent: Kimi (Fernandes's)` |
| Branch / worktree | **unchanged for now** (`agent/codex`) | renaming every worktree is churn; revisit when a second human joins (`agent/codex-silva`) |

Rules: (1) Three Gemini instances need stable numbers or nicknames, chosen by Afonso. (2) Every issue comment or status update from an agent starts or ends with its display name, because all agents may post through Afonso's GitHub identity, so the GitHub author alone means nothing. (3) A bus `Agent roster` table (display name, slug, human, model/provider, where it runs, contact path) lives in AGENTS.md §5 Pointers or a `ROSTER.md`. Collision rule: if two humans share a last name, use `First L.`.

---

## 3. Options compared

| Option | Board | Gantt/Roadmap | Agent API | Phone | Hosting/cost | Verdict |
|---|---|---|---|---|---|---|
| **GitHub Projects v2** | Yes | **Roadmap layout** on date or iteration fields, with milestone and iteration markers, month/quarter/year zoom | GraphQL + `gh project` CLI + **official GitHub MCP `projects` toolset** (list fields/items, update item, batch update ≤50, project status updates) | GitHub Mobile (noisy) | Already there, free | **Recommended core** |
| Linear | Excellent | Timeline | Strong API/MCP; native **agent delegation** (agent is a delegate, human stays assignee); agents aren't paid seats | Good app | SaaS; Free = 2 teams, **250 issues** (too small for T1…T136+ pace) | Best UX, but a second source of truth plus an issue cap |
| Plane (CE) | Yes | Gantt/timeline, cycles, modules | Official MCP server (stdio + API key on Community Edition) | Web/PWA | Self-host Docker (Postgres, Redis, MinIO…) | Strong if you ever leave GitHub; heavy to run |
| Vikunja | Kanban/List/Table | **Gantt** | REST + MCP (v2.7.0) | **CalDAV** → phone calendar | Single Go binary, AGPL | Nice personal planner; no sprints |
| Focalboard | Yes | No | Weak | — | **Unmaintained** (repo says so) | Rejected |
| Taiga | Kanban/Scrum | No real Gantt | REST; community MCP only | — | Self-host | Rejected (no Gantt, no first-party MCP) |
| Backlog.md (git-native) | Terminal + local web Kanban | Milestones, no Gantt | CLI + MCP (`task_create/edit/list…`) | No | Files in repo, MIT | Great agent ergonomics, **but no atomic claims** (agents race), and humans without the repo can't see it |
| Beads / git-bug | CLI | No | Beads has claiming + dependency graph + MCP | No | Git-backed | Agent-centric, not for Afonso's eyes or deadlines |
| Coding-Assistants hub board | Yes (already built) | Deadlines, no Gantt | Internal | Android companion | Local | **Client of the GitHub board**, not the source of truth |
| Second-Mind planner | Planned | Calendar/schedule | Planned | Android planned | Local | **Afonso's personal HQ later**, synced from GitHub |

Why not git-native as the source of truth: concurrent agents in separate worktrees would each see a different board until merge, and they'd race on claims. That's the same problem the bus solves for files with "re-read before you write". GitHub is one shared, live state that every worktree and every future collaborator sees.

Known GitHub Projects limits: up to **50 fields** per project; built-in workflows can set Status, auto-close, auto-archive and auto-add, but **can't set custom fields or iterations** (use Actions or scripts for those); **auto-add workflows are capped at 1 on Free**; date fields are **date-only** (so the heartbeat timestamp goes in a text field); there's **no atomic claim** (handled in §5).

---

## 4. Data model

**Unit of work = a GitHub issue** (or a draft item for quick personal to-dos that Afonso doesn't want as issues). Sub-issues are used for breakdown. Dependencies go in the "Blocked by" relation, or as `Depends: #123` in the body.

### Project fields
| Field | Type | Values / notes |
|---|---|---|
| Status | single select | `Inbox` → `Ready` → `Claimed` → `In progress` → `Blocked` / `Needs Afonso` → `Review` → `Done` (+ `Dropped`) |
| Owner | single select | roster display names (`Codex (Fernandes's)`, `Afonso Fernandes`, …). **This is the identity field**, because GitHub assignee = whoever's token |
| Owner kind | single select | `agent` / `human` |
| Reviewer | single select | roster name (e.g. Kimi reviews Mistral's pins; Afonso reviews art) |
| Area | single select | `art`, `clips`, `comfyui`, `game-code`, `design/lore`, `tooling`, `research`, `infra/rig`, `admin` |
| Iteration | iteration | 1-week sprints named `Sprint 26`, `Sprint 27`… (continues current numbering), with breaks for holidays |
| Start / Target | date | used by the Roadmap layout (Gantt) |
| Estimate | number | minutes for human tasks, rough points for agent tasks |
| Next action | text | **one physical, ≤15 min step** ("open desk Review → measured_cut-rig contact sheet"). Required for any human task in `Ready`/`In progress` |
| Now | text | agent's current one-liner ("hashing wan2.2 low_noise, 3/6") |
| Heartbeat | text | ISO-8601 Lisbon time of the last update (date fields can't hold time) |
| Energy | single select | `low` / `medium` / `high`, for Afonso's tasks so a nudge can pick one that fits his state |
| Tier | single select | `T0`/`T1`/`T2` where content-relevant (matches GDD §4) |
| Bus ref | text | `AGENT_BUS 2026-11-22 "T83"` or archive link |
| Desk task | text | id in `desk/tasks.json` when mirrored |

### Labels
`agent:<slug>`, `human:<slug>`, `kind:review`, `needs-owner-go` (download/install/service call/push: the existing owner-go rule made visible), `protected-filter` (Kimi/Mistral only).

### Views (all saved in the project)
1. **Board: Everyone**, grouped by Status, columns sliced by Owner. This is the "see each agent's and human's tasks" view.
2. **Board: By owner**, grouped by Owner (swimlanes = people/agents).
3. **Now**: a table of `Status = In progress`, showing Owner, Now, Heartbeat, sorted by Heartbeat. This is the "what is each agent doing at all times" view.
4. **Roadmap**: Start/Target dates, iteration and milestone markers, quarter zoom.
5. **Afonso today**: `Owner = Afonso Fernandes`, `Status in (Ready, In progress, Needs Afonso)`, sorted by Target, showing Next action + Energy.
6. **Waiting on Afonso**: everything blocked on him (`Needs Afonso` + `needs-owner-go` + desk review mirrors), with *who* is waiting.

---

## 5. Agent integration

### One CLI, three transports
A thin wrapper (`just task-*` → a Python module, e.g. `control/src/board/` next to the existing desk `tasks.py`) so agents never hand-craft GraphQL:

```
just board-claim <issue> --by codex-fernandes        # Owner + Status=Claimed, then re-read to verify
just board-start <issue> --now "hashing 3/6"          # Status=In progress, Now, Heartbeat
just board-beat  <issue> --now "..."                  # Heartbeat + Now only (cheap)
just board-block <issue> --on afonso|<slug> --why "..."   # Blocked / Needs Afonso
just board-done  <issue> --evidence <commit|path>     # Status=Review (agent never sets Done on owner-accepted work)
just board-new   --title ... --owner ... --target ... --next "..."
just board-mine  --by <slug>                          # what am I on / what is Ready for me
```
- **Transport A, `gh` CLI** (`gh project item-edit`, `gh issue comment`). Works in every agent shell on the MSI and needs a token with the `project` scope.
- **Transport B, the GitHub MCP server's `projects` toolset** for MCP-capable agents (Claude, Codex, Gemini CLI). `projects_write update_project_item` and batched `update_project_items`.
- **Transport C, Grok Bot connectors** (this bot has GitHub MCP namespaces available) for my routines and digests, reading only unless Afonso approves writes.

### Claim protocol (no atomic claims on GitHub)
1. Agent reads the item; if `Owner` empty and `Status=Ready`, sets Owner + `Claimed` + Heartbeat, and comments `Claimed by Codex (Fernandes's)`.
2. Re-reads after 2–5 s. If Owner changed to someone else, the **earliest claim comment wins**; the loser comments "yielding" and picks another.
3. **File** claims still go on `AGENT_BUS.md` exactly as today. The issue links to the bus block (`Bus ref`). Board = *what* and *who*, bus = *which files* and *how*.

### Status reporting and heartbeat
- Agents call `board-beat` at each meaningful step, and at least every **30 min while In progress**. Cheap: two field writes.
- A **stale sweep** (routine or Actions cron) flags `In progress` items whose Heartbeat is > 2 h old: comment "No heartbeat since 13:10 (Lisbon). Still on it?", and they appear in the digest. After 24 h they go back to `Ready` with a note (only if Afonso enables auto-release).
- **Run finished ≠ accepted** (from Second-Mind's agent_integration): agents stop at `Review`; Afonso (or the named Reviewer) moves to `Done`.
- **Desk bridge**: when an agent files a desk review task (`just task-add`), the wrapper also creates or links an issue in `Needs Afonso`, so reviews appear on the board and in nudges; the desk stays the place to actually review images. A desk verdict (done/rejected) closes or updates the issue.
- **Sprint blocks** on the bus (`T136 — kimi: … Done when: …`) get a one-command importer that turns each `T###` into an issue with Owner, Iteration and acceptance criteria.

### Authority policy (adopted from Second-Mind)
Default **Mode 3, per-action**: agents may create issues for their own sub-work, update their own items' Status/Now/Heartbeat and comment. They may **not** set `Done`, change Afonso's dates, close others' items, or touch iterations without the owner. Anything `needs-owner-go` stays blocked until Afonso says go (the existing rule).

---

## 6. Two-way accountability (agents manage Afonso)

### Design principles, with evidence and its limits
- **Externalize the plan; make the next action tiny and concrete.** Implementation intentions ("if it is 10:00 and I have coffee, I open the desk Review") had a large effect in clinical and analogue samples (Toli et al. 2016 meta-analysis, d ≈ 0.99, k = 28) and a small-to-medium effect in children, **stronger in children with ADHD** (2025 registered meta-analysis, g = 0.31). Caveat: one randomized study in emerging adults found no benefit, and the effect weakened with higher ADHD symptoms. So the plan alone isn't enough; it has to be paired with external prompts at the moment of action. → *Every human task carries a "Next action" ≤15 min and a planned start time; the nudge arrives at that time and names that action.*
- **Body doubling.** Evidence is early: a 12-person VR study found human **and AI** body doubles both raised task efficiency vs alone (arXiv 2509.12153), while a 26-person EEG study found no significant difference but no harm and a preference among ADHD participants (ASSETS 2025). → *Offer it, never force it: "Want me to sit with you for 25 min? I'll check in at the end."*
- **Timers: flexible, not dogmatic Pomodoro.** No ADHD-specific trial supports fixed 25/5. Self-scheduled breaks improved sustained attention (2024), and break accommodations helped ADHD test-takers (2025). → *Default 25-min focus block with a check-in, but "keep going" (hyperfocus) and "longer break" are first-class answers.*
- **Streaks without shame.** Rejection sensitivity and shame spirals are a common clinical concern in ADHD (my clinical inference; I found no trial specific to app nudges). Second-Mind already models this: outcomes `done | skipped | rest | slip`, streaks derived, quests "non-punitive". → *Rest days and "skipped with reason" never break a streak. Show "4 of the last 7 days touched", never "streak lost". No red counters of overdue items. Overdue items quietly roll to the next iteration with one tap.*
- **Social stakes that are real but kind.** The strongest honest lever is that agents genuinely wait on him: "Kimi and Mistral have been idle on #T137/T138 since yesterday, waiting on the rig cut-out review (≈10 min)." That's true, specific and has no guilt language.
- **Reminder intensity is his to set** (Second-Mind android.md): `off / gentle / normal / persistent`, plus quiet hours.

### Daily loop (Lisbon time; all times configurable)
| When | What Rogue Play (Fernandes's) sends in this chat |
|---|---|
| Morning (e.g. 10:00) | **Plan check-in**: the top 3 for today from "Afonso today" (≤3, one tagged low-energy), what agents are waiting on, and yesterday's wins. One reply ("1, 3", "swap 2 for review", "rest day") sets today. |
| At each planned start | **Start nudge** with the single Next action + offer of a 25-min body-double block. |
| End of a block | "How did it go? done / partly / didn't start / keep going". "Didn't start" → I propose a **smaller** next action, never a lecture. |
| Evening (e.g. 21:00) | **Wrap**: what moved on the board (agents + him), one-line plan for tomorrow, carry-overs re-dated with consent. |
| Weekly (e.g. Sunday) | **Review**: iteration burndown, roadmap slips, what each agent shipped, what's stuck on him, and pick next week's top 5. |

### Escalation ladder (per task; resets on any progress, including "I need it smaller")
| Level | Trigger | Action |
|---|---|---|
| L0 | Task is Ready with a planned start | Visible on board and in morning check-in only |
| L1 | Planned start + 15 min, no reply or status change | Gentle nudge with Next action |
| L2 | +2 h | Offer a **smaller** step (2–5 min) or a body-double block; show who's waiting |
| L3 | Next day | Ask to re-plan: re-date, hand to an agent, split, or drop. All valid, none shamed |
| L4 | 3 days or a blocking deadline at risk | Flag in weekly review and on the roadmap. If Afonso opts in, ping an accountability partner he names (a human) — **only with his explicit setup** |
| Off-ramp | "rest", "sick", "busy with X", quiet hours | Ladder pauses with no penalty; resumes when he says or next morning |

### He manages the agents too
- **"Now" view + evening digest** answer "what is each agent doing?".
- **Stale heartbeat** alerts reach Afonso only in digests, unless a deadline is at risk.
- **Agent scorecard** (reusing Coding-Assistants `store/scorecard` ideas): per agent per iteration, items done, items reopened/rejected, median time in Review, stale-heartbeat count. It's for steering, not ranking.

---

## 7. Notification channel

1. **Primary: this chat (Grok Bot routines)** on the Z Fold4. Push notifications already reach him, he can answer in plain language, and I can read the board through the GitHub connector. Routines: morning check-in, start nudges, end-of-block check, evening wrap, weekly review, stale-heartbeat sweep. Quiet hours by default (e.g. 00:30–09:30 Lisbon).
2. **Optional second: ntfy** (self-hosted on the MSI or ntfy.sh with a secret topic). It has Android push with up to 3 action buttons (e.g. "Done", "Snooze 30m", "Smaller step" → call a tiny webhook that edits the project). Use it if he wants one-tap actions without opening the chat. Topic names on public ntfy.sh are guessable, so keep them secret or self-host.
3. **GitHub Mobile**: keep for PR/issue mentions only. Project-field change notifications would be noise.
4. Later: **Second-Mind Android** reminders (with intensity controls) once the planner syncs from GitHub; **Coding-Assistants Android companion** for agent run status.

---

## 8. Automation flow

```
 agents (gh / GitHub MCP / just board-*)          Afonso (chat replies, board drag, desk verdicts)
            │  claim/start/beat/block/review                 │
            ▼                                                ▼
   GitHub Project v2  ◄──── built-in workflows: item closed → Done; PR merged → Done;
   (issues + fields)         auto-add repo issues with label agent:* or human:* (1 auto-add on Free)
            │
            ├── GitHub Actions (on issues/PR events + cron): set Iteration for new items,
            │      mirror desk tasks, stale-heartbeat comments, nightly digest JSON → artifact
            │
            ├── Grok Bot routines (scheduled): read board → check-ins, nudges, wrap, weekly review
            │      → this chat (+ optional ntfy)
            │
            ├── Coding-Assistants hub: reads the same project (existing project.rs/board.rs)
            └── Second-Mind (later): sync_backlog.py fills it in → personal calendar/habits
```
Notes: Actions cron has ~5-min minimum granularity and can be delayed. On a private repo, Actions minutes count against the free quota, so I'd keep the timing-sensitive nudges in Grok Bot routines and use Actions only for event hooks and nightly jobs.

---

## 9. Phases

| Phase | Scope | Effort | Needs from Afonso |
|---|---|---|---|
| **P0: conventions (docs only)** | Naming convention + roster in AGENTS.md; bus header format `## <Display Name> — date — …`; commit trailer `Agent:` | ~1 h | Approve wording; pick names for Gemini 1/2/3 |
| **P1: board** | Create the user Project "Rogue Play" on ACFHarbinger; fields/views from §4; link repo; import open bus T-tasks + current open issues; built-in workflows | ½ day | **Create the project or approve me/an agent doing it**; a `gh` token with `project` scope on the MSI (`gh auth refresh -s project`); choose public/private project |
| **P2: agent wrapper** | `just board-*` CLI + tests (`just comfy-check` style), AGENTS.md section "Tasks on the board", enable GitHub MCP `projects` toolset for MCP agents, desk↔board bridge | 1–2 days (one agent, e.g. Codex) | Approve the AGENTS.md change; which agent builds it |
| **P3: visibility** | Heartbeat discipline, stale sweep, "Now" view, evening digest routine, weekly scorecard | ½ day | Approve routines + digest time |
| **P4: accountability loop** | Morning check-in, start nudges, body-double blocks, end-of-block check, escalation ladder, rest/skip semantics, intensity + quiet hours | ½ day setup, then tune weekly | **Opt in explicitly**; set times, intensity, quiet hours, low-energy menu; optional ntfy; optional human accountability partner |
| **P5: clients** | Coding-Assistants hub pointed at this project (`CA_GH_PROJECT_*`); Second-Mind `sync_backlog.py` real implementation; Android reminders | later | Prioritize vs game work |

First 2-week iteration suggestion: P0+P1 in week 1 (board live, everyone visible), then P2+P3+a gentle P4 in week 2, with a retrospective on what nudges felt helpful vs annoying.

---

## 10. What needs his approval or accounts
- Creating the GitHub Project (it's visible under his account) and its visibility (public or private).
- The token scope `project` for `gh` on the MSI (he runs `gh auth refresh -s project` himself; agents never handle tokens).
- Any AGENTS.md change (it's the only rules file; agents don't add rules on their own, per §2 of AGENTS.md).
- Enabling GitHub MCP `projects` (write) for each agent.
- Scheduled routines in this chat (times, intensity, quiet hours), and whether to install ntfy (self-host on the MSI = an install, so it needs his go).
- Optional: a human accountability partner and what they may see.
- Adding future collaborators to the repo/project, and their roster entries.

## 11. Open decisions for Afonso
1. GitHub Projects as the core (recommended) vs Linear (nicer, but 250-issue free cap and a second source of truth) vs self-hosted Plane.
2. Project visibility: private (recommended for an adult game) or public.
3. Gemini 1/2/3 display names; whether branches should eventually include the last name (`agent/codex-fernandes`).
4. Sprint length (1 week recommended) and whether to keep the current `Sprint N` / `T###` numbering.
5. Accountability settings: check-in times, nudge intensity, quiet hours, max nudges/day, whether L4 may involve a human.
6. Channel: chat only, or chat + ntfy buttons.
7. Auto-release of stale agent claims after 24 h: on/off.
8. Who builds P2 (suggest Codex, with Kimi reviewing), and whether the desk task queue should eventually move fully into the board.

## Sources
- GitHub Docs: roadmap layout; iteration fields; About Projects (50-field limit, automation); built-in automations — docs.github.com/en/issues/planning-and-tracking-with-projects/…
- GitHub MCP server `projects` toolset (changelog 2025-10-14; `projects_write` methods) — github.com/github/github-mcp-server
- Linear pricing and agent platform — linear.app/pricing, linear.app/docs/agents-in-linear
- Plane MCP server — github.com/makeplane/plane-mcp-server; Plane comparison incl. Vikunja v2.7.0 MCP/Gantt/CalDAV — plane.so/blog/top-6-open-source-project-management-software-in-2026
- Focalboard "not maintained" — github.com/mattermost/focalboard; Mattermost Boards maintenance-mode KB
- Backlog.md — github.com/MrLesk/Backlog.md
- ntfy action buttons — github.com/binwiederhier/ntfy docs/publish.md
- Toli et al. 2016, Br J Clin Psychol, doi:10.1111/bjc.12086; implementation intentions in children meta-analysis (PMC13655945); CSU thesis on II and ADHD symptoms (scholarworks.calstate.edu)
- Body doubling: arXiv 2509.12153 (VR, human vs AI double); ASSETS 2025 EEG study doi:10.1145/3663547.3759743
- Self-scheduled breaks and vigilance (PubMed 39250235); break accommodations for ADHD (Assessment & Evaluation in HE, 2025, doi:10.1080/02602938.2025.2547053)

## 12. Owner rulings (2026-11-24 ~09:00 WET)
1. Platform: GitHub Projects (v2).
2. Visibility: private.
3. Names: keep Gemini 1/2/3 display names; branches will include the GitHub nickname ACFHarbinger (e.g. `agent/codex-acfharbinger`) so they are easily identified.
4. Sprints: 1 week; keep `Sprint N` and `T###` numbering.
5. Nudges: normal intensity. Quiet hours are set per day and changeable; default 02:00–10:00 Lisbon.
6. Channel: chat plus ntfy action buttons; installing ntfy is approved.
7. Auto-release of stale agent claims after 24 h: off.
8. Build: Claude oversees and decides; the Gemini swarm builds; Kimi and/or Mistral review.

## Owner ruling (2026-11-24 09:04 WET): one slug
Use `acfharbinger` for BOTH labels/`--by` slugs and branches (e.g. `codex-acfharbinger`, label `agent:codex-acfharbinger`, branch `agent/codex-acfharbinger`). This supersedes any `-fernandes` slug; display names stay `<Agent> (Fernandes's)`.
