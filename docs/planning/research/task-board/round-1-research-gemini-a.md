# Topic 1 (`task-board`) — Extra Research: Task Board & Two-Way Accountability

- **Author:** Gemini-A (Fernandes's) (`gemini-1`, branch `agent/gemini`)
- **Date:** 2026-11-24
- **Cross-check target:** Mistral (`mistral`, `agent/mistral`)
- **Scope & Ground Rules:** Short, sourced pre-roadmap research (target `20–25 KB`), grounded in `.agent/handoff/rogue-play/plans/kanban-accountability-design.md` (incl. §12 Owner Rulings, `865a64d6`), `docs/planning/roadmap-proposals/research-phase-roadmap.md` (Lane 1.5), `control/src/desk/tasks.py`, local `gh 2.105.0`, and read-only `Coding-Assistants/crates/hub/src/{store/board.rs,github/project.rs}`. Proposals only (`"we recommend…"`, `"option A vs B"`), never repo rules. Zero downloads, installs, live authenticated API writes, generations, or protected-filter edits.

## Settled Owner Rulings (Do Not Re-Litigate)

Recorded in `.agent/handoff/rogue-play/plans/kanban-accountability-design.md` §12 (2026-11-24 ~09:00 WET) and `research-phase-roadmap.md` §7:
1. **Platform & visibility:** Private **GitHub Projects v2** (**Project #34** is live with `Status`, `Priority`, `Size`, `Estimate`; add `Lane`, `Agent`, `Day`).
2. **Cadence & naming:** 1-week sprints (`Sprint N`, `T###`); keep `Gemini 1/2/3` display names; branches will include `ACFHarbinger`.
3. **Nudges & channel:** Normal intensity, daily-configurable quiet hours (**default `02:00–10:00 Lisbon`**); **Grok Bot chat + `ntfy` action buttons** (`ntfy` install approved).
4. **Stale claims & build split:** 24 h auto-release of stale agent claims is **OFF**. Claude oversees/decides; Gemini swarm builds; Kimi/Mistral review.

---

## 1. GitHub Projects v2 (Project #34): Limits, Schema & Rate-Limit Math

- **Claim 1.1 — GitHub Projects v2 limits easily fit Project #34's 1-week & multi-month pace, with two real Free-plan constraints (1 auto-add workflow; date-only date fields):**
  - **Source:** GitHub Docs, *"About Projects"* / *"Planning and tracking with Projects"* ([docs.github.com/en/issues/planning-and-tracking-with-projects](https://docs.github.com/en/issues/planning-and-tracking-with-projects), accessed 2026-11-24).
  - **Quote / Figure:** Projects v2 supports up to **50 fields** per project, **50 options** per single-select field, up to **50,000 items** (expanded from the legacy 1,200-active cap), and **1 built-in auto-add workflow on GitHub Free** (`5` on Pro/Team, `20` on Enterprise). Date fields store `YYYY-MM-DD` only (confirmed locally via `gh project item-edit --help`: `--date string: Date value for the field (YYYY-MM-DD)`), so timestamps require a `TEXT` field.
  - **Confidence:** `high` | **Evidence level:** `official docs` + local CLI (`gh 2.105.0`).

- **Claim 1.2 — `gh project item-edit` mutates only ONE field per invocation; GraphQL batching + local field-ID caching keep ~8 agents far below GitHub's secondary rate limits:**
  - **Source 1:** Local `gh` CLI (`gh version 2.105.0`, 2026-11-17), `gh project item-edit --help`. Verbatim: *"For non-draft issues, only a single field value can be updated per invocation."*
  - **Source 2:** GitHub Docs, *"Rate limits for the GraphQL API"* ([docs.github.com/en/graphql/overview/rate-limits-and-node-limits-for-the-graphql-api](https://docs.github.com/en/graphql/overview/rate-limits-and-node-limits-for-the-graphql-api), 2026) and *"Rate limits for the REST API — Secondary rate limits"*.
  - **Quote / Figure:** Primary GraphQL limit is **5,000 points/hour** per user; secondary limits cap **100 concurrent requests**, **80 content-generating requests/minute**, **500 content-generating requests/hour**, and **2,000 GraphQL points/minute** across REST + GraphQL under the owner's single GitHub token.
  - **Back-of-envelope budget (8 agents, 30-min heartbeat):**
    - Naive `gh project item-edit`: `8 × 2 × 2 fields = 32` mutations/hr (`+ ~20–40` claim/start/done/mirror writes = `52–72/hr`), plus name→ID lookups if uncached.
    - **Recommended aliased GraphQL (`gh api graphql`):** Batch `Status` + `Agent` + `Now` + `Heartbeat` into **1 HTTP mutation** using a local cached JSON of Project #34 IDs → **`~25–40` mutations/hr** (`<8%` of `500/hr` secondary cap; `<1%` of `5,000 pts/hr`). Add `±30–90 s` jitter and exponential backoff on 403/429 to avoid `80/min` bursts.
  - **Confidence:** `high` | **Evidence level:** `official docs` + local CLI check.

- **Claim 1.3 — Official GitHub MCP `projects` toolset is opt-in (`MIT`), complementing `just board-*`:**
  - **Source:** GitHub Blog & `github/github-mcp-server` ([github.com/github/github-mcp-server](https://github.com/github/github-mcp-server), `MIT`; `projects` toolset added Oct 2025).
  - **Quote / Figure:** The `projects` toolset (`update_project_item`, list/add/remove items) is excluded from default toolsets and requires explicit opt-in.
  - **Recommendation:** Standardize all agents on **`just board-*` over `gh`** in Week 1 (enforces field conventions + batched mutations in every shell); add GitHub MCP `projects` in Week 2+ for MCP-native clients (e.g., Grok Bot read-only digests).
  - **Confidence:** `high` | **Evidence level:** `official docs` + `code`.

- **Proposed Project #34 Field Delta (13 total; 37 spare under 50-field cap):**
  - Keep live: `Status` (`Inbox / Ready / Claimed / In progress / Needs Afonso / Blocked / Review / Done`), `Priority`, `Size`, `Estimate`.
  - Add Week 1: `Lane` (`L1 Tooling & Judge`…`L6 Process`), `Agent` (roster display names + `Afonso Fernandes`), `Day` (`D1–D7` or `DATE`), `Next action` (text, ≤15-min step), `Now` (text), `Heartbeat` (text, ISO-8601 `Europe/Lisbon`), `Desk task` (text, `tasks.json` UUID).
  - Optional Week 2: `Iteration` (1-week `Sprint N`), `Energy` (`low/medium/high`), `Reviewer`, `Bus ref`.

---

## 2. `just board-*` CLI, Safe Concurrent Claiming & Dashboard Mirroring

- **Claim 2.1 — Coding-Assistants already implements `gh project` parsing + offline cache fallback (ideas reference):**
  - **Source:** Read-only `/home/pkhunter/Repositories/Repo/Coding-Assistants/crates/hub/src/github/project.rs` (`L95–260`) & `store/board.rs` (`L6–33, 207–250`).
  - **Quote / Figure:** `project.rs` calls `gh project item-list <num> --owner ACFHarbinger --limit 400 --format json` and `gh project item-edit`; `store/board.rs` caches fetched JSON in SQLite (`board_github_cache`) for offline fallback.
  - **Confidence:** `high` | **Evidence level:** `code`.

- **Claim 2.2 — Safe concurrent claiming without GitHub atomic locks: Option A vs Option B (Recommended):**
  - GitHub Projects v2 GraphQL has **no compare-and-swap (CAS)** on `updateProjectV2ItemFieldValue` (concurrent writes last-write-wins).
  - **Option A (Remote-only, design doc §5):** Read item → if `Agent` empty & `Status=Ready`, set `Agent` + `Claimed` + post comment `Claimed by <Display Name>` → sleep 2–5 s → re-read comments; earliest GitHub `createdAt` wins; loser yields and restores winner's `Agent`.
  - **Option B (Recommended — Local `flock` + server comment arbitration):** Wrap read→write→comment in an exclusive `fcntl.flock` on `$ROGUE_PLAY_DATA/desk/board_claim.lock` (same pattern as `control/src/desk/tasks.py:100–110`), eliminating same-host races while keeping the server `createdAt` check + 3 s re-read for remote agents. File claims stay in `.agent/cache/AGENT_BUS.md`.
  - **Confidence:** `high` | **Evidence level:** `official docs` + `code`.

- **Claim 2.3 — Heartbeats, informative `Now` lines & stale detection (Owner Ruling #7: auto-release OFF):**
  - **Recommended `Now` line (≤120 chars):** `<step> (<progress>) | <next or blocker>` (e.g., `"synthetic pan/zoom cases (4/6) | next: flat-cel"`).
  - **Stale detection (`just board-stale --hours 2`):** Read-only scan of `In progress` items with `Heartbeat > 2 h` old. Per Owner Ruling #7, **never auto-release**; surface in evening digest (or one check-in comment after `>4 h`).
  - **Authority:** `just board-done <issue> --evidence <sha|path>` sets **`Review`**, never `Done` on owner-accepted work.

- **Claim 2.4 — Mirroring dashboard tasks (`control/src/desk/tasks.py`) cleanly without breaking `AGENTS.md §7`:**
  - **Source:** Read-only `control/src/desk/tasks.py` (`L25–32, 94–138, 149–150`).
  - **Quote / Figure:** Tasks live in `$ROGUE_PLAY_DATA/desk/tasks.json` (`fcntl.flock` + atomic `os.replace`), statuses `pending | in_progress | done | rejected`, validated `#/review?...` routes, UUID `id`s. Branch worktrees never file desk tasks (`AGENTS.md §7`).
  - **Recommended Week-1 mirroring (one-way `desk → Project #34`, idempotent):** `just board-mirror` (stdlib Python in `control/src/board/`, run on `main`/Claude after `task add`/`update`; never blocks offline `task add`). Key each mirror by `Desk task = <uuid>` + `<!-- desk-task:<uuid> -->` body marker. Map `pending → Needs Afonso` (`kind:review`), `in_progress → In progress`, `done → Done` (close), `rejected → Ready` (re-open with rejection note). Keep one-way in Week 1 so desk verdicts remain single source of truth without split-brain conflicts.
  - **Confidence:** `high` | **Evidence level:** `code`.

- **Proposed `just board-*` CLI (`control/src/board/`, stdlib Python over `gh`):** `board-list`, `board-claim`, `board-start`, `board-beat`, `board-block`, `board-done`, `board-mirror`, `board-stale`.

---

## 3. ADHD-Informed Accountability: Evidence vs. Popular Advice

The table below separates peer-reviewed RCT/meta-analytic findings from early/small studies and unvalidated popular advice, so nudge routines stay grounded and never overclaim.

| Mechanism | Primary Source(s) | Exact Evidence / Quote | Evidence Level & Confidence | Design Implication (Proposal) |
|---|---|---|---|---|
| **Implementation intentions ("if-then" + tiny next step)** | Toli, Webb & Hardy (2016), *Br. J. Clin. Psychol.* 55(1):69–90, [doi:10.1111/bjc.12086](https://doi.org/10.1111/bjc.12086); Gawrilow et al. (action control in ADHD) | Meta-analysis of experimental studies in clinical/analogue mental-health samples found a large goal-attainment effect ($d^+ = 0.99$ after outlier adjustment). *Caveat (from design doc §6):* adult-ADHD replication is weaker when plans are unprompted at the cue moment. | `peer-reviewed RCT or meta-analysis` · `high` (general clinical), `medium` (unprompted adult ADHD) | Pair every human `Ready` task with a concrete ≤15-min `Next action` **and** fire an external cue at the planned start time rather than relying on memory. |
| **External SMS / digital prompting in adult ADHD** | Biederman et al. (2019), *J. Clin. Psychopharmacol.* 39(4):351–356, [doi:10.1097/JCP.0000000000001055](https://doi.org/10.1097/JCP.0000000000001055); recent adult-ADHD digital-intervention reviews (PubMed 2020–2025) | Automated text-messaging intervention significantly improved stimulant adherence/timely refills in adults with ADHD vs standard care; digital-intervention meta-analyses report small-to-moderate inattention/EF gains but highlight high **attrition** and moderate-to-high RCT risk of bias. | `peer-reviewed RCT or meta-analysis` · `high` (short-term prompting helps), `medium` (long-term task adherence) | Keep prompts short, actionable, and low-friction (1-tap reply/button) to fight digital attrition; avoid lengthy forms. |
| **Notification batching vs continuous alerts** | Fitz, Kushlev et al. (2019), *Computers in Human Behavior* 101:84–94 ([doi:10.1016/j.chb.2019.07.016](https://doi.org/10.1016/j.chb.2019.07.016)); Pielot et al. (*ACM MobileHCI*) | Delivering smartphone notifications in periodic batches (e.g. a few fixed times/day) significantly reduced stress and **inattention/hyperactivity symptoms** and raised sense of control vs continuous real-time alerts; Pielot et al. show high-frequency unbatched alerts drive notification fatigue and annoyance. | `peer-reviewed study` (field experiment) · `high` | **Batch agent updates into morning + evening digests** (not per-commit pings), mute GitHub Mobile project-field noise, and enforce daily quiet hours (`02:00–10:00 Lisbon`). |
| **Pomodoro vs flexible / self-scheduled breaks** | Biwer et al. (2023), *Br. J. Educ. Psychol.* 93(S2):353–367; Patel, Yang, Steyvers & Benjamin (2024), *JEP: Applied* 30(4):554–570 ([PMID: 39250235](https://pubmed.ncbi.nlm.nih.gov/39250235/)) | **No ADHD-specific RCT supports rigid 25/5 Pomodoro.** Biwer et al. (non-ADHD students) found systematic pre-determined breaks reduced fatigue/distraction vs completely unstructured self-regulated breaks; Patel et al. found self-scheduled pacing beat rigid fixed-rate controls on sustained vigilance when boundaries hold. | `peer-reviewed study` (non-ADHD cohorts) · `medium` | Use a **flexible soft check-in** (default 25 min), making `"keep going"` (protecting hyperfocus) and `"longer break"` first-class replies rather than enforcing rigid 25/5 lockouts. |
| **Body doubling (human & AI)** | Eagle, Baltaxe-Admony & Ringland (*ACM ASSETS*, community survey); Rahim, Hong et al. (2025), *"You Are Not Alone: Designing Body Doubling for ADHD in VR"*, [arXiv:2509.12153](https://arxiv.org/abs/2509.12153) | Community survey formalizes passive co-presence as a widely self-reported ADHD task-initiation aid; `arXiv:2509.12153` (VR, small sample) found human and AI body doubles improved task completion speed and perceived focus vs working solo, while ASSETS 2025 EEG (per design doc, N=26, unread) found no objective gain (preference only). | `preprint` + qualitative `peer-reviewed study` · `low` (AI body-double efficacy; very small samples, VR ≠ chat) | Offer optional opt-in 25-min chat check-in blocks (*"Want a check-in in 25 min?"*); **never force** or treat AI body doubling as clinically proven. |
| **Streaks, shame & Rejection Sensitive Dysphoria (RSD)** | Clinical literature & UX/behavioral syntheses (Octalysis / "what-the-hell effect"); DSM-5 / ICD-11 diagnostic status | **RSD is NOT a formal DSM-5 or ICD-11 diagnosis**; formal clinical literature studies emotional dysregulation in ADHD. No RCT specifically tests shame-free streak UI in ADHD apps; UX literature notes long streaks shift toward loss avoidance and broken chains trigger abandonment. | `blog` / clinical consensus (RSD = non-diagnostic term; streak churn = UX literature) · `low`–`medium` | Low-regret design choice even with modest trial evidence: show rolling **"4 of last 7 days touched"**, let `rest`/`skip` preserve momentum, zero red overdue counters, and keep L0–L3 escalation neutral and action-shrinking (`"Want a 2-min version?"`). |

**Nudge schedule proposal aligned with Owner Rulings (§12 #5–6):**
- **Quiet hours:** Default `02:00–10:00 Europe/Lisbon`, changeable per day via a single chat command (`"quiet 01:00–11:00 tomorrow"` or `"rest day"`).
- **Normal intensity cap:** **≤4–5 planned touches/day** (consistent with Fitz et al. 2019 batching): (1) Morning top-3 check-in (`~10:15`, ≤3 items including 1 low-energy option + who is waiting), (2) up to 2–3 task-start nudges naming the ≤15-min `Next action`, (3) Evening wrap (`~21:00`, what moved + tomorrow's 1-line plan).
- **No-shame ladder (L0–L3 in Week 1; defer L4 human partner):** L0 board only → L1 `+15 min` gentle nudge with `Next action` → L2 `+2 h` propose a smaller 2–5 min step or optional 25-min check-in + state honestly which agent is waiting → L3 next morning re-date/split/delegate/drop with zero guilt language.

---

## 4. Android Delivery (`ntfy` + Chat vs GitHub Mobile) & Self-Host Threshold

- **Claim 4.1 — `ntfy` solves Android Doze and gives 3 one-tap action buttons, with a strict topic-privacy requirement:**
  - **Source:** Official `ntfy` documentation ([docs.ntfy.sh/publish/#action-buttons](https://docs.ntfy.sh/publish/#action-buttons), [docs.ntfy.sh/config/#access-control](https://docs.ntfy.sh/config/#access-control), [github.com/binwiederhier/ntfy](https://github.com/binwiederhier/ntfy)).
  - **Quote / Figure:** `ntfy` supports up to **3 action buttons** per notification (`view`, `http` POST/GET/PUT, Android `broadcast`, `copy`). On Android, **Instant Delivery** runs a lightweight foreground connection (`~0–1%` battery) to bypass Android Doze without Google FCM for self-hosted/F-Droid installs. On public `ntfy.sh`, topics are **publicly readable/writable by anyone who guesses the topic name**; self-hosted servers support `auth-default-access: deny-all` and per-user access tokens.
  - **Security & architecture note:** Owner Ruling #6 approved installing `ntfy`. For action buttons (`Done` / `Snooze 30m` / `Smaller step`) to edit Project #34 safely from Android, `http` button callbacks must hit an **authenticated webhook endpoint** (e.g., Tailscale/WireGuard private LAN endpoint or signed bearer token on the desk control API) — never expose an unauthenticated board-write webhook on the public internet!
  - **Confidence:** `high` | **Evidence level:** `official docs`.

- **Claim 4.2 — When self-hosting Plane CE or Vikunja would beat GitHub Projects v2 (switch triggers):**
  - Owner Ruling #1 settled **GitHub Projects v2** as the platform. Comparing alternatives establishes clear quantitative switch triggers:
    - **Linear:** Free plan caps at **250 active issues / 2 teams** (Basic `$10/user/mo`). At Rogue Play's sprint pace (`T1–T214+` already), the free cap would fill quickly and split truth from GitHub PRs/issues.
    - **Plane CE (`AGPL-3.0`)** & **Vikunja (`AGPL-3.0-or-later`):** Require running self-hosted infrastructure (Plane: Docker + Postgres + Redis + MinIO; Vikunja: single Go binary, Gantt + CalDAV, no native sprints). Switch *only* if the team hits GitHub's `50`-field limit, needs >1 automated repo-import workflow without GitHub Actions, or wants 100% offline/LAN operation free of GitHub rate limits.
    - **Backlog.md (`MIT`) & Beads (`gastownhall/beads`, `MIT`):** Git-backed agent trackers have great CLI ergonomics, **but** separate worktrees diverge until merge, giving the owner no single live view without extra sync plumbing.
  - **Confidence:** `high` | **Evidence level:** `official docs` + `code`.

---

## 5. Licence Verification Matrix (Tools Referenced in Topic 1)

| Tool / Project | Source Repo / URL | Licence (Verified) | Commercial Pipeline & Shipped-Game Status | Notes |
|---|---|---|---|---|
| **GitHub CLI (`gh`)** | [github.com/cli/cli](https://github.com/cli/cli) | **MIT** | **SAFE** (permissive; dev/ops CLI only, never ships in game) | Local `v2.105.0` already installed; needs `project` token scope (`gh auth refresh -s project` by owner). |
| **GitHub MCP Server** | [github.com/github/github-mcp-server](https://github.com/github/github-mcp-server) | **MIT** | **SAFE** (permissive; offline agent bridge) | `projects` toolset is opt-in (not enabled in default server config). |
| **`ntfy` (server + Android)** | [github.com/binwiederhier/ntfy](https://github.com/binwiederhier/ntfy) | **Dual Apache-2.0 / GPL-2.0** | **SAFE** under **Apache-2.0** (external notification service, never ships in game) | Owner approved install (§12 #6). Use self-hosted ACLs (`deny-all`) + auth tokens. |
| **Backlog.md** | [github.com/MrLesk/Backlog.md](https://github.com/MrLesk/Backlog.md) | **MIT** | **SAFE** (permissive) | Not selected (worktree divergence). |
| **Beads** | [github.com/gastownhall/beads](https://github.com/gastownhall/beads) | **MIT** | **SAFE** (permissive) | Not selected (CLI-only, no owner roadmap view). |
| **Plane CE** | [github.com/makeplane/plane](https://github.com/makeplane/plane) | **AGPL-3.0** | External self-hosted tool only (never embed/link in proprietary product) | Heavy Docker stack; fallback only if GitHub limits are hit. |
| **Vikunja** | [github.com/go-vikunja/vikunja](https://github.com/go-vikunja/vikunja) | **AGPL-3.0-or-later** | External self-hosted tool only (never embed/link) | Single Go binary + CalDAV; no sprints. |

---

## 6. Week-1 Build Plan vs. Later (Aligned with `research-phase-roadmap.md` Lane 1.5)

Given the owner's **1-week horizon** (`research-phase-roadmap.md` §2 Lane 1.5 = Day 3 slot, cut-order priority #3 behind Inspect fix & benchmark harness), we recommend a tight **2-stage split**:

| Stage | Deliverable | Effort & Owner | Why Now vs Later |
|---|---|---|---|
| **Week 1 MVP (Day 3)** | 1. Add `Lane`, `Agent`, `Day`, `Next action`, `Now`, `Heartbeat`, `Desk task` fields to Project #34 (owner/Claude).<br>2. Ship stdlib-only `control/src/board/` + `just board-{list,claim,start,beat,block,done,mirror,stale}` (cached field IDs, single aliased `gh api graphql` mutation, local `flock` + comment tie-breaker, unit tests with mocked `gh`).<br>3. One-way idempotent `desk/tasks.json → Project #34` mirror.<br>4. Basic Grok Bot chat routines: morning top-3 + evening wrap honoring `02:00–10:00 Lisbon` quiet hours. | ~0.5–1 day (`Gemini 1` builds CLI/mirror + tests; `Kimi`/`Mistral` review; `Claude` oversees) | Gives live single-pane visibility across all lanes + waiting reviews immediately, with zero new infrastructure or token-exposure risk. |
| **Week 2+ (Defer)** | 1. Self-hosted `ntfy` server + authenticated webhook endpoint (`Done / Snooze 30m / Smaller step` Android buttons, Instant Delivery on Z Fold4).<br>2. Full L0–L3 per-task start-nudge & optional 25-min body-double check-in routines.<br>3. Enable GitHub MCP `projects` toolset for MCP agents.<br>4. Coding-Assistants hub (`CA_GH_PROJECT_NUMBER=34`) & Second-Mind `sync_backlog.py` clients; weekly scorecard; L4 human partner (only if opted in). | ~1–2 days after Week 1 vertical slice lands | Avoids distracting Week 1 from the protected deliverables (Inspect fix, benchmark harness, stitcher gate, playtest, attack clip), while keeping the `ntfy` install ready once the board CLI is stable. |

---

## 7. What Could Not Be Found / Verification Limits

1. **Live Project #34 schema inspection skipped:** No live authenticated `gh project field-list 34` call was run during research (per the brief's rule against authenticated external service calls without explicit go); exact existing single-select option IDs on Project #34 (`Status`, `Priority`, `Size`, `Estimate`) will be inspected when Claude opens Lane 1.5 implementation.
2. **Paywalled / unread full PDFs:** Full texts of Toli et al. (2016), Biederman et al. (2019), Biwer et al. (2023), Patel et al. (2024), Fitz et al. (2019), and `kanban-accountability-design.md`'s cited `PMC13655945` / ASSETS 2025 EEG (`10.1145/3663547.3759743`) / 2025 ADHD break-accommodation (`10.1080/02602938.2025.2547053`) papers were not downloaded (no-download ground rule); key figures were verified from PubMed/publisher abstracts and search summaries, and the two unread 2025 citations from the design doc are explicitly flagged as unverified here.
3. **Evidence gaps in clinical literature:** No peer-reviewed RCT was found specifically testing (a) fixed 25/5 Pomodoro in diagnosed adult ADHD, (b) shame-free vs punitive streak mechanics in adult ADHD productivity apps, or (c) text-chat AI body doubling (the only AI body-double study found, `arXiv:2509.12153`, tested VR physical assembly on a small sample).
4. **Verbatim raw `LICENSE` files:** Licences for `cli/cli`, `github-mcp-server`, `ntfy`, `plane`, `vikunja`, `Backlog.md`, and `beads` were verified via GitHub repo/docs search results rather than downloading raw files to disk; Mistral's cross-check can verify any raw `LICENSE` URL directly if desired.

— **Gemini-A (Fernandes's)**
