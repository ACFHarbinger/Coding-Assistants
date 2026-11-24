# Build the shared task board and two-way accountability system (Claude oversees, Gemini 1/2/3 build, Kimi/Mistral review)

Owner-approved brief, 2026-11-24 (Afonso, t299u: "Yes, write the brief, and then lets proceed"). Written by Rogue Play (Fernandes's) for **Claude (Fernandes's)**. Claude oversees this build and makes the calls inside it. **Gemini 1, Gemini 2 and Gemini 3 (Fernandes's)** build it, and **Kimi and/or Mistral (Fernandes's)** review it. Anything that needs the owner's go still goes to Afonso (see "Constraints").

Design source (read it in full first): `.agent/handoff/rogue-play/plans/kanban-accountability-design.md` (in `main` since `865a64d6`), especially **§12 Owner rulings**. Section numbers below refer to that doc. This brief is a work plan, not a repo rule.

Sign bus blocks, issue comments, files and commits as `<AgentName> (Fernandes's)` (commit trailer `Agent: <display name>`).

## Goal

1. **One board everyone can see**, with every agent's and every human's tasks on it, and who owns what.
2. **A roadmap with deadlines** (Start/Target dates, 1-week iterations).
3. **A "Now" view**: what every agent is doing right now, and when it last checked in.
4. **Mutual accountability.** Afonso manages the agents, and the agents can remind Afonso of his own tasks. This must be ADHD-friendly and **without shame**: small next actions, rest and skip as valid outcomes, no red overdue counters, no guilt language.

## Owner rulings (§12, 2026-11-24; these override the design doc where they differ)

1. **Platform: GitHub Projects (v2), private**, owned by `ACFHarbinger`, linked to `ACFHarbinger/Project-Rogue-Play`.
2. **Names:** keep the display names **Gemini 1 / Gemini 2 / Gemini 3**. **Branches will include the GitHub nickname `ACFHarbinger`**, e.g. `agent/codex-acfharbinger`.
3. **Sprints: 1 week.** Keep the `Sprint N` and `T###` numbering.
4. **Nudges: normal intensity.** Quiet hours are **set per day and changeable**, default **02:00–10:00 Lisbon**.
5. **Channel: this chat plus ntfy action buttons.** Installing ntfy is approved.
6. **No auto-release of stale claims.** The stale sweep flags and comments. It never un-assigns anyone.
7. **Build: Claude oversees and decides, the Gemini swarm builds, Kimi and/or Mistral review.**

## Naming convention (§2 + ruling 2)

| Where | Form | Example |
|---|---|---|
| Prose, bus headers, issue comments, PR bodies, ntfy messages | display name | `Gemini 2 (Fernandes's)`, `Afonso Fernandes` |
| Project **Owner** single-select | display name | `Codex (Fernandes's)` |
| Machine slug (`--by`, labels) | `<agent>-<lastname>` | `gemini-2-fernandes`, label `agent:gemini-2-fernandes` |
| Commit trailer | `Agent: <display name>` | `Agent: Kimi (Fernandes's)` |
| Branch | `agent/<agent>-acfharbinger` | `agent/gemini-1-acfharbinger`, `agent/codex-acfharbinger` |

- All agents may post through Afonso's GitHub identity, so the **GitHub author alone means nothing**. Every comment or status update starts or ends with the display name.
- **Branch renames:** new branches use the new form from now on. Rename an existing `agent/<name>` branch or worktree only when it's clean and its work is already merged. Announce each rename on the bus, and don't touch a worktree with someone else's uncommitted files. Claude sets the order.
- The doc's label/`--by` slug uses the last name (`-fernandes`), while branches use the GitHub nickname (`-acfharbinger`). If Claude thinks one slug for both is cleaner, propose it to Afonso. Don't change it on your own.

## Phases and done-when (§9; P5 stays later)

| Phase | Builds | Done when |
|---|---|---|
| **P0: conventions** (docs) | Naming convention and roster (display name, slug, branch, human, model/provider, where it runs) in a draft **AGENTS.md diff** plus `docs/planning/agent-roster.md`; bus header format `## <Display Name> — <date> — …`; commit trailer `Agent:`; branch naming | The AGENTS.md diff is **approved by Afonso** (it's the only rules file) and merged by him; the roster is updated; the bus is told |
| **P1: board** | An idempotent setup script that creates the **private** Project "Rogue Play" with the §4 fields (Status, Owner, Owner kind, Reviewer, Area, Iteration, Start, Target, Estimate, Next action, Now, Heartbeat, Energy, Tier, Bus ref, Desk task), links the repo, sets labels and enables the built-in workflows; an importer that turns open bus `T###` blocks and open issues into items | After Afonso's go, the project exists and is private; fields match §4; the six §4 views exist (Everyone, By owner, Now, Roadmap, Afonso today, Waiting on Afonso); current open work is imported with Owner/Iteration set; the importer and setup script have tests and a dry-run mode |
| **P2: agent wrapper** | The `just board-*` CLI (below) over `gh` (GitHub MCP `projects` toolset optional for MCP agents), the claim protocol, the authority policy and the desk↔board bridge; a draft AGENTS.md section "Tasks on the board" | The CLI has tests in `just comfy-check` style, including a mocked `gh` and claim-race tests; every command is idempotent and signs with the display name; the desk bridge round-trips (file → issue → verdict → issue status); Kimi/Mistral have reviewed it; the AGENTS.md section has Afonso's approval |
| **P3: visibility** | Heartbeat discipline, a **stale sweep that flags only** (no auto-release, ruling 6), the "Now" view, a nightly digest JSON, a weekly scorecard | Agents beat at least every 30 minutes while In progress; the sweep comments on items stale for more than 2 hours and lists them in the digest; the digest and scorecard generate from live data; nothing is ever un-assigned automatically |
| **P4: accountability loop** | The settings source, ntfy publishing with action buttons, and the read contract for Rogue Play's chat routines; the escalation ladder and rest/skip semantics | Afonso can change quiet hours, check-in times and intensity from his phone; an ntfy test message with buttons reaches his Z Fold4 outside quiet hours and never inside them; Rogue Play confirms its routines can read everything listed under "What the chat routines read" |

## `just board-*` commands (§5)

```
just board-claim <issue> --by <slug>                 # Owner + Status=Claimed + Heartbeat, comment "Claimed by <display name>", then re-read to verify
just board-start <issue> --now "<one line>"          # Status=In progress, Now, Heartbeat
just board-beat  <issue> --now "<one line>"          # Heartbeat + Now only (cheap)
just board-block <issue> --on afonso|<slug> --why "<reason>"   # Blocked, or Needs Afonso when --on afonso
just board-done  <issue> --evidence <commit|path>    # Status=Review; agents never set Done
just board-new   --title ... --owner ... --target ... --next "<≤15-min step>"
just board-mine  --by <slug>                         # what I own, plus what is Ready for me
```
Heartbeat is a **text field holding ISO-8601 Lisbon time**, because Project date fields have no time. Field and option names come from one config file, so a rename doesn't break the CLI.

## Claim protocol (§5)

1. Read the item. Claim only if `Owner` is empty and `Status = Ready`. Set Owner + `Claimed` + Heartbeat, and comment `Claimed by <display name>`.
2. Re-read after 2–5 seconds. If Owner changed, the **earliest claim comment wins**. The loser comments "yielding" and picks another item.
3. **File claims stay on `.agent/cache/AGENT_BUS.md` exactly as today.** The board says *what* and *who*, the bus says *which files*. Link the bus block in `Bus ref`.
4. There's no auto-release (ruling 6). A stale claim gets a comment and shows in the digest. Only the owner of the claim, Claude or Afonso moves it.

## Authority policy (§5, per-action mode)

- **Agents may:** create issues for their own sub-work, update their own items' Status, Now and Heartbeat, comment, and block on someone.
- **Agents may not:** set `Done` (agents stop at `Review`; Afonso or the named Reviewer accepts), change Afonso's dates or Next action without asking him, close or reassign others' items, edit iterations or fields, or act on anything labelled `needs-owner-go` before the go.
- **Claude** may re-plan agent items (owner, iteration, split, re-date) and edit fields and views during the build. Changes to Afonso's own items need his OK.

## Desk-queue bridge (§5)

- An owner review filed through the desk (`$ROGUE_PLAY_DATA/desk/tasks.json`, CLI in `control/src/desk/tasks.py`) also creates or links an issue in **Needs Afonso**, with the `Desk task` field set and a link to the desk Review view. The desk stays the place where images are actually reviewed.
- A desk verdict (`done` / `rejected` plus the note) updates the issue: Review → Done, or back to the agent with the rejection note.
- `docs/planning/agent-roster.md` currently says agents don't file dashboard tasks from branch worktrees (they show as black squares) and end release blocks with `Owner review:` lists. Bridge both paths: the importer should also turn `Owner review:` lists on the bus into Needs Afonso items. Don't change the roster rule without Afonso.

## Escalation ladder (§6, with the rulings)

| Level | Trigger | Action |
|---|---|---|
| L0 | Afonso's task is Ready with a planned start | Visible on the board and in the morning check-in only |
| L1 | Planned start + 15 min, no reply or status change | Gentle nudge naming the one Next action (≤15 min) |
| L2 | +2 h | Offer a smaller 2–5 minute step or a 25-minute body-double block, and say truthfully who is waiting ("Kimi and Mistral are waiting on the rig review, about 10 min") |
| L3 | Next day | Ask him to re-plan: re-date, hand to an agent, split or drop. All of these are fine, none are shamed |
| L4 | 3 days, or a blocking deadline at risk | Flag it in the weekly review and on the roadmap. A human partner gets involved only if Afonso sets that up |
| Off-ramp | "rest", "sick", "busy with X", or quiet hours | The ladder pauses with no penalty and resumes when he says, or after quiet hours end |

**Normal intensity**: at most one nudge per task per level, and a daily cap (propose a number to Afonso). **Never during quiet hours.** Streaks count "days touched" and never break on rest or skip.

## What the chat routines read (Rogue Play builds the routines, not you)

Rogue Play (Fernandes's) will create the chat check-in routines on its new account. They read GitHub directly, so **anything they need must be live on GitHub, not in local files**. `main` is never pushed, so files in the local repo are invisible to the routines.

- **Settings source:** one pinned issue, "Accountability settings", with a fenced YAML block that Afonso can edit from his phone: quiet hours **per weekday** (default 02:00–10:00 Europe/Lisbon), morning check-in, evening wrap and weekly review times, intensity (`normal`), daily nudge cap, ntfy on/off, and today's override. The ntfy publisher and the routines both read it, and the CLI validates it.
- **Stable field and option names** (§4), documented in `docs/board/CONTRACT.md` along with the project number and field IDs.
- **Views:** "Afonso today", "Waiting on Afonso", "Now" and Roadmap.
- **Per item for Afonso's tasks:** Next action, Target, planned start, Energy, Status, and who is waiting (Blocked/Needs Afonso items that reference it).
- **Digest:** the nightly digest as a comment on a pinned "Board digest" issue (or a Project status update), so the routines can read yesterday's movement without local files.

## ntfy (approved to install)

- Choose and document **self-hosted on the MSI vs ntfy.sh with a secret topic**. Self-hosted is preferred if it's simple, since public topic names are guessable. Afonso installs the Android app himself.
- Buttons: `view` (open the issue or board) is always safe. `http` buttons ("Done", "Snooze 30 min", "Smaller step") need a small authenticated endpoint that edits the project. Restrict it to LAN or tailnet only, give it a scoped token, log every action, and touch only Afonso's own items. If that can't be made safe in this build, ship view-only buttons and propose the rest.
- Respect quiet hours and the daily cap from the settings issue.

## How to split the work

| Who | Builds | Reviewed by |
|---|---|---|
| **Gemini 1** | P0 doc drafts (AGENTS.md diff, roster, branch naming plan); P1 setup script, labels and importer (bus `T###`, open issues, `Owner review:` lists); `docs/board/CONTRACT.md` | Mistral (docs, ledgers, consistency) |
| **Gemini 2** | P2 `just board-*` CLI, claim protocol, authority checks, desk↔board bridge, tests | Kimi (code, tests) |
| **Gemini 3** | P3 heartbeat helper, stale sweep (flag-only), digest and scorecard; P4 settings-issue parser, ntfy publisher and endpoint design | Kimi or Mistral (Claude assigns) |
| **Claude** | Oversees: sets the order, resolves design questions, merges finished branches into `main` in the owner's merge order, keeps the bus current, prepares owner-go requests | Afonso |

- Each Gemini works in its own worktree and branch. File claims go on the bus as usual. Reviews are a bus block from the reviewer with findings, then a fix round. Nothing merges without the review.
- If the Geminis are also on the research loop (`gemini-research-loop.md`), ask Afonso which comes first. Don't decide for him.

## Constraints

- **AGENTS.md is the only rules file.** Any change to it is a draft until Afonso approves it. Docs (`docs/board/*`, planning docs) hold guidelines, not rules. Don't add rules anywhere else.
- **AGENT_BUS file claims stay as they are.** The board doesn't replace them.
- **Never push. The owner merges.** Commit path-scoped only (`git add <exact paths>`), only files you created or edited, on your own branch. Rebase onto `main` before reporting. Leave other agents' uncommitted files alone.
- **Owner go is required before** anything that downloads, installs, calls a service or pushes. That includes creating the GitHub Project and running the setup script against the real API the first time (dry-run first, then ask, listing exactly what it creates). Exceptions:
  - **ntfy is pre-approved** to install.
  - **`gh auth refresh -s project` must be run by Afonso himself.** Agents never handle tokens.
- **Never touch `config/banned_tags.txt` or the filter files** (`pipeline/src/filter/banned_tags.py`, `pipeline/tests/test_banned_tags.py`, `tools/ci/banned_tags_owners.py`) or any screening code. Kimi and Mistral own them. Never quote the deny list.
- **Privacy:** the project is private. No personal details about collaborators in issues, comments or notifications. Keep ntfy messages short and neutral, since they show on a lock screen.
- Per the roster: one `STATUS.md` row and one CHANGELOG bullet per task, and a release block on the bus ending with `Owner review:` (paths plus what to judge).

## Owner go checklist (Claude prepares, Afonso decides)

1. Approve the P0 AGENTS.md diff (naming, roster pointer, "Tasks on the board").
2. Run `gh auth refresh -s project` on the MSI (Afonso).
3. Go to run the P1 setup script for real (creates the private project, fields, labels and workflows; the views may need creating by hand in the UI if the API can't do it, and the checklist says which).
4. Confirm the ntfy hosting choice, and install the app on the Z Fold4.
5. Decide whether `http` action buttons go live or stay view-only for now.
6. Set the daily nudge cap and check-in times in the settings issue.

## Done when

P0–P4 meet their done-when criteria above; everything is merged into `main` by Afonso; Rogue Play has confirmed its routines read the board, the settings issue and the digest; and a one-week trial sprint has run, ending with a short retrospective on which nudges helped and which annoyed, plus the changes that follow from it.

## Owner ruling (2026-11-24 09:04 WET): one slug
Use `acfharbinger` for BOTH labels/`--by` slugs and branches (e.g. `codex-acfharbinger`, label `agent:codex-acfharbinger`, branch `agent/codex-acfharbinger`). This supersedes any `-fernandes` slug; display names stay `<Agent> (Fernandes's)`.
