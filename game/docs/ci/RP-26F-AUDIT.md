# Status Drift Audit: Roadmap, Board, CI Evidence, and Codebase (RP-26F)

> **Audit Context**: Round RP-26 Task 26F (Issues #32, #43)
> **Auditor**: Gemini Code Assist
> **Date**: 2026-10-30
> **Audited Baseline**: Commit `c7bf15b` on branch `main`
> **Sources of Truth Evaluated**:
> - Product Scope & Gates: [`docs/moon/ROADMAP.md`](../../../docs/moon/ROADMAP.md) (v1.5)
> - Change History: [`docs/moon/CHANGELOG.md`](../../../docs/moon/CHANGELOG.md)
> - CI & Benchmark Records: `game/docs/ci/` (`LOCAL-RUN-G1.md`, `G2-P-A.md`, `G2-P-B.md`, `G2-RP-25F.md`, `RP-25A-REVIEW.md`, `OWNER-ACCEPTANCE.md`) and [`docs/G3-EVIDENCE.md`](../../../docs/G3-EVIDENCE.md)
> - Issue Tracking: GitHub Issues (`gh issue list --state all`, 41 issues)
> - Governance Board: GitHub Project 34 (`ACFHarbinger/projects/34`, 30 items)
> - Working Codebase: `game/` C++20 `rules_core`, Godot 4.7.2 presentation layer, test suites

---

## 1. Executive Summary

This audit cross-references all active roadmap commitments against live GitHub board states, historical CI verification records, and the code on `main`.

### Key Conclusions:
1. **Gate G1 (#32) — Provisional / Awaiting Owner Action**: Technical CI checks pass in clean-archive Godot 4.7.2 local runs (`LOCAL-RUN-G1.md`, `RP-25A-CI.log`), but remote GitHub Actions remains unrun/blocked. Issue #32 is correctly `In progress` on the board because owner solo paper fights (#26) and final editor play (#38) require owner physical action.
2. **Gate G2 (#37) — Technical Throughput Met / Cross-Machine Pending**: Single-core throughput is vastly exceeded (690,450–709,369 games/min on full P-A deck; 400,000–447,000 games/min on P-B). Local determinism is verified (sha256/md5 matching across runs). Replay checking tool `just replay-check` shipped in RP-26A. The gate remains `In progress` on the board pending the owner running `just replay-check` on a second physical desktop.
3. **Gate G3 (#43) — Severe Board Drift**: All three technical criteria of G3 are completely satisfied in code and documented in `docs/G3-EVIDENCE.md` (P-A and P-B 3-fight runs pass headlessly, telemetry validates against strict schema, EXP-001 achieved FINAL statistically significant pass). However, on Project 34, #43 is still classified as `Backlog` (inherited from the cross-machine replay dependency of #37). The board status fails to reflect that all G3 deliverables are built and verified.
4. **Completed Deliverables Lagging in Project 34 Tracking**:
   - Issue #39 (P-B Stance Prototype) and Issue #40 (Telemetry) were closed on GitHub during RP-25A and marked `Done` on Project 34, but `ROADMAP.md` §4 Week 3 table still attributes them to "P2" without noting completion.
   - Issue #35 (Godot Grey-Box Fight Scene) is closed on GitHub and `Done` on Project 34, but `ROADMAP.md` §4 Week 2 table still annotated it as "awaiting CI".
   - Issue #36 (Card JSON Schema Validator) is `In review` on Project 34, but negative fixtures and CI automation have fully landed in `cfd29e1` and passed clean-archive CI.
   - Issue #41 (EXP-001) is `In review` on Project 34, but the rerun in RP-25C (`12a4bc7`) finalized the result (+6.33 pp win rate advantage, 30.3% decision divergence vs strict probe) exceeding pre-registered criteria.
   - Issue #42 (Character-1 AI Concepts) is marked `Backlog` on Project 34, even though 24 concepts are tracked in `game/art/ai-register.csv` and 25 provenance rows exist in `game/tools/art/comfyui/provenance.jsonl`.
   - Issues #55–#65 do not exist on Project 34 (the board contains only items #25–#54). Issue #62 was closed on GitHub without ever being added to Project 34.

---

## 2. Status Drift Matrix

| ID | Title / Deliverable | GitHub State | Project 34 | ROADMAP.md Claim | CI Docs / Evidence | Code Reality on `main` | Drift Category | Required Action |
|:---|:---|:---:|:---:|:---|:---|:---|:---:|:---|
| **#25** | Rules v0 and content tiers | OPEN | In review | Week 1: `rules-v0.md` + T0/T1/T2 page | `rules-v0.md` exists in repo | Full rules grammar, content tiers, combat rules committed | Minor board lag | Owner / Team Lead to review and close #25 |
| **#26** | Paper prototypes P-A & P-B | OPEN | Backlog | Week 1: 20 index cards each, 5 solo fights each | Printable cut sheets in `docs/design/print/` | Card definitions drafted; printable cut sheets committed | Alignment | Owner action: physical paper playtests |
| **#27** | Keep/wipe review (KEEP-WIPE-001) | CLOSED | Done | Week 1: Done 2026-10-10 (#27) | `game/docs/decisions/KEEP-WIPE-001.md` | Wipe executed; clean skeleton | **Agreement** | None (Closed) |
| **#28** | CI: bump Godot pin 4.7.1 → 4.7.2 | CLOSED | Done | Week 1: CI pin done; U install open (#28) | `LOCAL-RUN-G1.md`, `RP-25A-CI.log` | Godot 4.7.2 in CI workflow & local runner | **Agreement** | None (Closed; P2 local install moved to #61) |
| **#29** | Rebuild `game/` on skeleton | CLOSED | Done | Week 1: Done 2026-10-12 (#29) | CMake, GDExtension, test suites | Core builds, ctest passes, smokes pass | **Agreement** | None (Closed) |
| **#30** | i18n from day one | CLOSED | Done | Week 1: Done 2026-10-12 (#30) | `game/i18n/strings.csv`, `check_tr_keys.py` | 230+ keys; all player strings localized | **Agreement** | None (Closed) |
| **#31** | Month-one art practice | OPEN | Backlog | Weeks 1–4: Krita setup, Drawabox L0–L2 | N/A | Practice logs/files tracked locally by owner | Alignment | Owner action: Drawabox exercises |
| **#32** | **Gate G1 (Week 1)** | OPEN | In progress | Pass: paper fights, rules-v0, KEEP-WIPE, CI green, P-A playable | `LOCAL-RUN-G1.md`, `RP-25A-CI.log`, `OWNER-ACCEPTANCE.md` | Clean local CI passes (4.7.2); P-A fight smoke passes | Doc & Board alignment | Remains provisional until remote Actions runs; awaits owner editor play #38 |
| **#33** | `rules_core` v0 in C++20 | CLOSED | Done | Week 2: Pure step API, data-driven cards, seeded RNG, replay log | `game/tests/native/rules_core_tests.cpp` | C++20 zero-allocation core, SplitMix64 RNG | **Agreement** | None (Closed) |
| **#34** | `rp_sim` headless CLI | CLOSED | Done | Week 2: `--seed --games --policy`, JSONL output | `game/tests/native/rp_sim_test.cpp` | CLI tool operational with random/greedy policies | **Agreement** | None (Closed) |
| **#35** | Godot grey-box fight scene | CLOSED | Done | Week 2: Landed `f232ad5`, "awaiting CI" | `grey_box_fight_smoke.gd`, `RP-25A-CI.log` | Closed in RP-25A; verified in clean CI | **Roadmap Drift** | Update `ROADMAP.md` to reflect #35 closed & CI verified |
| **#36** | Card JSON schema validator | OPEN | In review | Week 2: Landed `cee0dab`, "awaiting CI" | `test_validate_cards.py`, `RP-25A-CI.log` | Negative fixtures in `cfd29e1`; CI enforced | **Roadmap Drift** | Update `ROADMAP.md`; close #36 on board |
| **#37** | **Gate G2 (Week 2)** | OPEN | In progress | Pass: `rp_sim` ≥1k games/min, deterministic replays, one digital fight | `G2-RP-25F.md` (>690k/min), `G2-P-B.md` (>400k/min), `replay-check` tool | Single-core throughput & determinism verified; `just replay-check` shipped | Roadmap & Board lag | Update `ROADMAP.md` with full-deck benchmarks; awaits owner 2nd desktop check |
| **#38** | P-A Allure prototype | OPEN | In review | Week 1 (moved from Wk 3): playable fight, meter, cards, T1 | `fight_outcome_smoke.gd`, `OWNER-ACCEPTANCE.md` | Full deck, grey-box scene, outcome smoke pass; manual checklist documented | Board lag | Owner editor-play session checklist in `OWNER-ACCEPTANCE.md` |
| **#39** | P-B Stance prototype | CLOSED | Done | Week 3: Listed under "P2" | `G2-P-B.md`, `p_b_run_smoke.gd`, `RP-25A-REVIEW.md` | Closed in RP-25A; 24-card deck, stance flip, 3-fight run pass | **Roadmap Drift** | Update `ROADMAP.md` Week 3 table to reflect #39 closed & verified |
| **#40** | Telemetry: versioned JSONL | CLOSED | Done | Week 3: Listed under "P2" | `docs/telemetry.md`, `telemetry_smoke.gd`, `check_telemetry.py` | Closed in RP-25A; schema-1, opt-in toggle in `236c448` | **Roadmap Drift** | Update `ROADMAP.md` Week 3 table to reflect #40 closed |
| **#41** | EXP-001 (Allure meter decision) | OPEN | In review | Week 3: EXP-001 run and written up | `game/docs/experiments/EXP-001.md`, `docs/G3-EVIDENCE.md` | FINAL pass in `12a4bc7` (+6.33 pp, 30.3% divergence); re-verified | Roadmap & Board lag | Update `ROADMAP.md` with FINAL verdict; close #41 on board |
| **#42** | AI concept references (char 1) | OPEN | Backlog | Week 3: 20–30 concepts logged in AI register | `game/art/ai-register.csv`, `provenance.jsonl` | 24 concepts registered, 25 provenance rows | **Board Drift** | Move #42 to `In review` or `Done` on Project 34 |
| **#43** | **Gate G3 (Week 3)** | OPEN | **Backlog** | Pass: 3-fight runs digital, telemetry parses, EXP-001 logged | `docs/G3-EVIDENCE.md` records all criteria as **PASS** | Digital runs (P-A/P-B), telemetry validation, and EXP-001 FINAL all passing | **Severe Board Drift** | Move #43 from `Backlog` to `In progress` / `In review` on Project 34 |
| **#44** | Playtests (cross-play & adult) | OPEN | Backlog | Week 4: Cross-play and 3–5 testers | `docs/playtest/` (`BRIEFING.md`, `PROTOCOL.md`, `SURVEY.md`, `CONSENT_AND_DATA.md`) | Playtester pack shipped in RP-26E (`c7bf15b`) | Board lag | Ready for owner execution; update board |
| **#45** | Playtester builds & telemetry collection | OPEN | In progress | Week 4: Linux and Windows exports, crash/telemetry collection | `RP-25E-EXPORT-REVIEW.md`, `just playtest-bundle` | Linux export script, opt-in toggle (`236c448`), bundle script (`1bf7005`) | Alignment | In progress; blocked on Godot export templates & Windows toolchain |
| **#46** | `HOOK-001.md` decision | OPEN | Backlog | Week 4: Keep A, keep B, or fuse them | None (scheduled for post-G4 playtests) | Not started | **Agreement** | Scheduled for Week 4 exit |
| **#47** | **Gate G4 (Month-one exit)** | OPEN | Backlog | Month-one exit: median replay ≥4/5, hook explained, EXP-001 pass, no dropouts | `docs/playtest/SURVEY.md` scoring criteria aligned | Awaiting physical playtests | **Agreement** | Scheduled for Week 4 exit |
| **#48–#53** | Decisions O2, O6, O1, EA-001, O4, O8/O14 | OPEN | Backlog | Strategic decision tasks | None | Blocked on owner decisions / future gates | **Agreement** | Owner actions |
| **#54** | Epic: Month 2 | OPEN | Backlog | Hook pair 2, EXP-002, MCTS bot, Steamworks | Seed checker mode landed in `91a29de` | Month 2 milestone | **Agreement** | Future epic |
| **#55–#60** | Epics (Month 3, Hook testing, ML, Vertical slice, I18n, Art) | OPEN | *Not on board* | Multi-month milestone epics | Various | Architectural backlogs | **Board Omission** | Add epics #55–#60 to Project 34 |
| **#61** | P2 onboarding | OPEN | *Not on board* | P2 local setup & GUT | None | Blocked until P2 start date confirmed | **Board Omission** | Add #61 to Project 34 |
| **#62** | UI: owner sign-off on layout brief v0 | CLOSED | *Not on board* | Brief approved 2026-10-14 | `docs/design/ui_layout_v0.md` | Layout brief approved; issue closed | **Board Omission** | Add #62 to Project 34 as `Done` |
| **#63** | UI: wire placeholder art | OPEN | *Not on board* | Assets mapped to components | `screens_smoke.gd`, `asset_manifest.gd` | Art manifest hooked; smoke assertions pass | **Board Omission** | Add #63 to Project 34 (`In review`) |
| **#64** | UI: complete browser and settings | OPEN | *Not on board* | Browser filters, inspector, settings persistence | `screens_smoke.gd`, `OWNER-ACCEPTANCE.md` | Filters, inspector, settings implemented | **Board Omission** | Add #64 to Project 34 (`In review`) |
| **#65** | Art: AI-assisted art pass | OPEN | *Not on board* | Card and enemy art pass via ComfyUI / Illustrious XL | `art_pipeline_v0.md`, models lock | Pipeline verified; LoRA gate tests 10/10 | **Board Omission** | Add #65 to Project 34 (`In progress`) |

---

## 3. Deep-Dive Drift Findings

### 3.1 Gate G1 (#32)
- **Roadmap Claim**: Gate G1 requires: (1) rules-v0.md, (2) two paper prototypes with 5 solo fights, (3) KEEP-WIPE-001 executed, (4) CI green on Godot 4.7.2, and (5) playable P-A fight. If GitHub Actions is blocked, local recorded run passes G1 provisionally.
- **Board Status**: `In progress` on Project 34 and GitHub.
- **Reality on `main`**:
  - `rules-v0.md` and `KEEP-WIPE-001.md` are committed.
  - Godot 4.7.2 local clean-archive CI passed (`LOCAL-RUN-G1.md` at `43cba39`, re-verified in `RP-25A-CI.log` at `91bf9ef`).
  - Headless outcome smoke drives P-A from deal to victory/defeat (`fight_outcome_smoke.gd`).
  - Remaining open: Remote GitHub Actions execution (external runner blocker); owner paper fights (#26); owner manual editor play acceptance (#38 / `OWNER-ACCEPTANCE.md`).
- **Verdict**: The `In progress` / *provisional* status is consistent across docs and board. Roadmap text should simply note that the local CI replay was re-verified at `91bf9ef`.

### 3.2 Gate G2 (#37)
- **Roadmap Claim**: `rp_sim` runs ≥1,000 games/min on one core; byte-identical replay logs across three runs on two machines; one digital fight playable start to finish.
- **Board Status**: `In progress` on Project 34 and GitHub.
- **Reality on `main`**:
  - Throughput: Single-core benchmark on P-A full deck (10,000 games, core 0, `nice -n 19`) achieved **690,450–709,369 games/min** (`game/docs/ci/G2-RP-25F.md`), beating the 1,000 games/min gate by >690×. P-B benchmark achieved **400,000–447,000 games/min** (`game/docs/ci/G2-P-B.md`).
  - Determinism: 3-run identical sha256/md5 reproducibility verified locally.
  - Tooling: RP-26A implemented `just replay-check` (`86c881f`) which runs the recorded P-A cell and outputs `replay-check-<host>.json`.
  - Digital fight playable: Met by `grey_box_fight.tscn` / `fight_outcome_smoke.gd`.
  - Remaining open: Executing `just replay-check` on a *second* physical desktop machine owned by U.
- **Verdict**: G2 remains `In progress` strictly pending owner execution of `just replay-check` on desktop #2. Roadmap text in §4 currently cites old two-card sample benchmark numbers (~4.2M) and must be updated to reference the full-deck benchmarks.

### 3.3 Gate G3 (#43)
- **Roadmap Claim**: Both prototypes play a 3-fight run digitally, telemetry files parse, and EXP-001 is logged with a result.
- **Board Status**: **`Backlog`** on Project 34 and `OPEN` on GitHub.
- **Reality on `main`**:
  - Criterion 1 (Digital 3-Fight Runs): Passed for P-A (`run_smoke.gd`) and P-B (`p_b_run_smoke.gd`, `run_p_b_bench.py`).
  - Criterion 2 (Telemetry Parsing): Passed headlessly (`telemetry_smoke.gd`, `check_telemetry.py`), documented in `docs/telemetry.md`, with opt-in control in `236c448`.
  - Criterion 3 (EXP-001 Result): FINAL result logged in `12a4bc7` (+6.33 pp win rate advantage, 30.3% decision divergence vs strict probe), exceeding pre-registered gate thresholds.
  - Full evidence package assembled in `docs/G3-EVIDENCE.md`.
- **Verdict**: **Major Board Drift**. All technical criteria are completely satisfied on `main`. Codex noted on the bus that #43 stays technically open because it inherits the cross-machine replay dependency from #37. However, marking #43 as `Backlog` on Project 34 misrepresents progress; it should be updated to `In progress` or `In review`.

### 3.4 Workstream Ownership Drift (P2 vs Agent / U)
- In `docs/moon/ROADMAP.md` §4 Week 3 table:
  - Deliverable `P-B Stance` is listed with owner `P2`. In reality, P-B was fully implemented by agents in C++20 `rules_core` and Godot presentation, verified in CI, and closed on GitHub (#39).
  - Deliverable `Telemetry` is listed with owner `P2`. In reality, telemetry logging was implemented by agents (`telemetry_log.gd`), validated by `check_telemetry.py`, and closed on GitHub (#40).
- Roadmap §4 Week 3 table should be factually updated to reflect that these deliverables are complete and closed.

### 3.5 Project 34 Board Omission of Issues #55–#65
- Project 34 (`ACFHarbinger/projects/34`) contains exactly 30 items (#25 through #54).
- Eleven newer issues (#55 through #65) are tracked on GitHub but completely absent from Project 34:
  - #55–#60 (Milestone Epics)
  - #61 (P2 onboarding)
  - #62 (UI Layout Brief Sign-off — CLOSED)
  - #63 (UI placeholder art)
  - #64 (UI screens: card browser & settings)
  - #65 (Art pass)
- Team lead (Claude) should add these items to Project 34 during board sync (RP-26J).

---

## 4. Factual Documentation Corrections Applied in This Pass

The following factual adjustments are applied directly to `docs/moon/ROADMAP.md`:
1. **Week 2 Table**: Updated #35 from "awaiting CI" to "closed 2026-10-30; verified in Godot 4.7.2 clean-archive CI". Updated #36 from "awaiting CI" to "landed with negative fixtures in cfd29e1; verified in clean CI".
2. **Gate G2 Text**: Added authoritative full-deck benchmark measurements (690k–709k games/min on P-A, 400k–447k games/min on P-B), noted RP-26A `just replay-check` tooling, and clarified that cross-machine replay on second desktop remains the only open requirement.
3. **Week 3 Table**: Updated P-B Stance (#39) and Telemetry (#40) to record completion and issue closure on 2026-10-30. Updated EXP-001 (#41) to record the FINAL verified verdict (+6.33 pp win rate advantage, 30.3% decision divergence vs strict probe).
4. **Gate G3 Text**: Cross-referenced `docs/G3-EVIDENCE.md` certifying that all three technical criteria pass locally, with gate closure tied to dependency #37.

---

## 5. Explicit List of Required Owner Decisions & Physical Actions

The following items cannot be performed by agents and require human owner action:

| Target | Specific Required Owner Action | Context / Blocker |
|:---|:---|:---|
| **Gate G2 (#37)** | Run `just replay-check` on a second physical desktop machine and commit/attach `replay-check-<host>.json`. | Resolves two-machine determinism invariant for G2 and unblocks G3. |
| **Prototype A (#38)** | Execute manual acceptance checklist in `game/docs/ci/OWNER-ACCEPTANCE.md` in Godot 4.7.2 editor. | Headless smokes already pass; validates real-cursor hover lift, drag targeting, window mode, placeholder art visual comfort, sound absence. Unblocks closing #38. |
| **Gate G1 (#26, #32)** | Play 5 solo paper prototype fights each for P-A Allure and P-B Stance using printable cut sheets (`docs/design/print/`). | Required for formal, non-provisional Gate G1 closure. |
| **Playtester Builds (#45)** | Install official Godot 4.7.2 export templates (`templates/4.7.2.stable`) and configure Windows export toolchain. | Agents cannot download binaries or export templates per AGENTS.md §7. |
| **Playtest Sessions (#44)** | Conduct cross-play (U + P2) and schedule 3–5 adult testers using the RP-26E playtester pack (`docs/playtest/`). | Agents cannot fabricate playtest data or stand in for human testers. |
| **Strategic Decisions (#48–#53)** | Resolve decisions O2 (P2 start date), O6 (art hour scope), EA-001 (Early Access vs full launch), and O4 (AI model licences). **Owner, 2026-11-12:** O1 (AO-DLC shape) and O8/O14 (mobile content cut) are superseded by explicit content in the Steam/PC base game. Issues #25, #50, and #53 were not edited. | Strategic product governance. |
| **AI Art Models (#65)** | Provide explicit go per model before generating production-ready card/enemy art passes. | Governed by AGENTS.md §7 and art bible §3.3. |
