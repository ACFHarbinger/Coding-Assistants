# Owner Action & Acceptance To-Do List

> **Source of Truth Reference**: Refreshed from `game/docs/ci/RP-26F-AUDIT.md` (removed 2026-11-14 in `a6c87e63`), verified against repository commits up to `4fb7293`, GitHub Issues, and Project 34 governance board.
> **Last Updated**: 2026-11-06 (Round RP-27)
> **Auditor**: Gemini Code Assist

---

## 1. Executive Summary & Gates Status

All technical deliverables across Gates G1, G2, and G3 have been developed, automated, and validated in clean local environments by coding assistants. Full gate sign-offs now require human owner actions (physical paper play, second-machine hardware execution, in-editor subjective acceptance, and human tester sessions) which cannot be performed or fabricated by AI agents.

| Gate | Roadmap Milestone | Technical Status | Board Status | Blocker to Formal Closure |
| :--- | :--- | :---: | :---: | :--- |
| **Gate G1** (#8) | Week 1: Paper rules, skeleton in code, green CI, playable P-A | **PASS (Provisional)** | `In progress` | Awaiting owner paper prototype fights (#2) and in-editor manual play (#14). |
| **Gate G2** (#13) | Week 2: `rp_sim` ≥1k games/min, deterministic replays, digital fight | **PASS (Local)** | `In progress` | Exceeds throughput (690k–709k games/min P-A, 400k–447k games/min P-B). Tool `just replay-check` shipped. Awaiting owner execution on a **second physical desktop**. |
| **Gate G3** (#19) | Week 3: Digital 3-fight runs (P-A/P-B), telemetry parses, EXP-001 logged | **PASS (Technical)** | `Backlog` (Drift) | Fully satisfied in code and documented in [`docs/G3-EVIDENCE.md`](../G3-EVIDENCE.md). Formally open strictly due to dependency on Gate G2 (#13). |
| **Gate G4** (#23) | Week 4: Playtest sessions (cross-play & adult testers), HOOK-001 decision | **READY FOR SESSIONS** | `Backlog` | Playtester pack shipped in [`docs/playtest/`](README.md), first-run notice implemented (`6ca26ac`), bundle collector ready (`1d6a407`). Awaiting live sessions with testers. |

---

## 2. Actionable Owner Tasks (Grouped by Priority)

### Priority 1: Unblock Gates G1, G2, and G3

1. **Second-Desktop Replay Determinism Check (Gate G2, Issue #13)**
   - **Command**: Run `just replay-check` on a second physical desktop machine owned by U.
   - **Artifact**: Commit or attach the generated `replay-check-<host>.json` file.
   - **Impact**: Confirms cross-machine byte-identical replay determinism. Formally closes Gate G2 and unblocks Gate G3.

2. **In-Editor Subjective Manual Acceptance (Issue #14 & #15)**
   - **Reference**: Follow the manual test steps in [`game/docs/ci/OWNER-ACCEPTANCE.md`](../../game/docs/ci/OWNER-ACCEPTANCE.md).
   - **Checks for P-A (Allure)**: Open `res://scenes/battle/grey_box_fight.tscn` in Godot 4.7.2 editor. Verify card hover lift, cursor drag targeting, window/fullscreen toggling, visual layout comfort, and sound absence.
   - **Checks for P-B (Stance)**: Verify two-faced card presentation, instant stance flip readability, drag-targeting on enemy, and layout stability.
   - **Impact**: Closes in-editor acceptance criteria for #14 and #15, enabling formal closure of #14.

3. **Solo Paper Prototype Fights (Gate G1, Issue #2)**
   - **Materials**: Print card cut sheets from [`docs/design/print/print-list.md`](../design/print/print-list.md).
   - **Action**: Play 5 solo fights each with P-A Allure (20 cards) and P-B Stance (20 cards).
   - **Impact**: Resolves the paper prototype deliverable and lifts the "provisional" status from Gate G1 (#8).

---

### Priority 2: Playtest Execution & Distribution Tooling

4. **Conduct Playtest Sessions (Gate G4, Issue #20)**
   - **Materials**: Use the playtester briefing ([`BRIEFING.md`](BRIEFING.md)), session protocol ([`PROTOCOL.md`](PROTOCOL.md)), survey form ([`SURVEY.md`](SURVEY.md)), and consent agreement ([`CONSENT_AND_DATA.md`](CONSENT_AND_DATA.md)).
   - **Action**: Run cross-play (U + P2) and schedule sessions with 3–5 adult external testers.
   - **Collection**: Run `just playtest-bundle` to produce the anonymized distribution package (logs, telemetry JSONL if opted-in, and stripped settings).

5. **Export Template Installation & Windows Toolchain (Issue #21)**
   - **Action**: Install official Godot 4.7.2 export templates (`templates/4.7.2.stable`) on local development/export machines.
   - **Note**: Remote dispatch workflow `.github/workflows/playtest-export.yml` was implemented in RP-27B (`056f6bb`) for Linux; Windows export remains blocked until a Windows cross-compilation toolchain or godot-cpp DLL build pipeline is configured.

---

### Priority 3: Strategic Governance Decisions (#24–#29, #41)

| Issue | Decision Title | Question to Resolve | Next Action |
| :--- | :--- | :--- | :--- |
| **#24** | Decision O2 | Is P2 confirmed, and from which start date? | Sets start date for P2 onboarding (#37) and co-development. |
| **#25** | Decision O6 | Is the daily art hour inside the 10–15 h/week or on top? | Establishes solo development budget and timeline pace. |
| **#26** | Decision O1 | Superseded 2026-11-12: explicit content is in the Steam/PC base game and may affect gameplay. The AO-DLC shape question is not the current model. | Issue #26 was not edited. Owner updates the issue. |
| **#27** | Decision EA-001 | Early Access vs. direct full launch? | Directs marketing lead-up and content scope for launch. |
| **#28** | Decision O4 | Review NoobAI-XL and FLUX.2 [dev] commercial licences. | Scheduled for Month 3 before permitting new base models. |
| **#41** | AI Art Models | Explicit approval per AI model for production art passes. | Allowed models are listed in `docs/moon/ROADMAP.md` §7 and pinned in `pipeline/data/comfyui/models.lock.json`; requires owner approval before running production generation. |

---

### Priority 4: Personal Art Development

6. **Solo Art Practice (Issue #7)**
   - **Action**: Complete Drawabox Lessons 0–2, 250-box challenge, and Krita workspace setup.
   - **Impact**: Establishes hand-drawn traditional fundamentals for character concept and sprite art direction.

---

## 3. Status Drift Audit (Repo Reality vs GitHub Issues vs Project 34)

| Issue | Title | GitHub State | Project 34 State | Working Tree / Commit Reality | Alignment Status |
| :---: | :--- | :---: | :---: | :--- | :---: |
| **#1** | Rules v0 and content tiers | OPEN | In review | `game/docs/rules-v0.md` §5 updated 2026-11-12. Issue not edited. | Content-tier decision affects this issue. Not closed here. |
| **#2** | Paper prototypes P-A & P-B | OPEN | Backlog | Printable cut sheets committed in `docs/design/print/`. | Awaiting owner physical play. |
| **#3** | Keep/wipe review (KEEP-WIPE-001) | CLOSED | Done | Clean skeleton verified; historical wipe recorded. | In agreement. |
| **#4** | Godot pin 4.7.1 → 4.7.2 | CLOSED | Done | Pinned in CI and local runner. | In agreement. |
| **#5** | Rebuild `game/` skeleton | CLOSED | Done | CMake, GDExtension, test suites operational. | In agreement. |
| **#6** | Localization from day one | CLOSED | Done | 240+ keys in `game/i18n/strings.csv`; tests pass. | In agreement. |
| **#7** | Month-one art practice | OPEN | Backlog | Owner traditional drawing track. | Awaiting owner action. |
| **#8** | Gate G1 (Week 1) | OPEN | In progress | Clean local CI passes (4.7.2); MkDocs strict clean (RP-27E). | Provisional; awaiting #2, #14. |
| **#9** | `rules_core` v0 in C++20 | CLOSED | Done | Zero-allocation core, SplitMix64 RNG. | In agreement. |
| **#10** | `rp_sim` headless CLI | CLOSED | Done | Operational with greedy/random policies. | In agreement. |
| **#11** | Godot grey-box fight scene | CLOSED | Done | Closed in RP-25A; verified in clean CI. | In agreement. |
| **#12** | Card JSON schema validator | OPEN | In review | Landed with negative test fixtures (`cfd29e1`). | Ready to close on board. |
| **#13** | Gate G2 (Week 2) | OPEN | In progress | Throughput >690k/min; `just replay-check` shipped. | Awaiting owner 2nd desktop check. |
| **#14** | P-A Allure prototype | OPEN | In review | Grey-box scene, meter, cards, and smokes pass. | Awaiting owner in-editor checklist. |
| **#15** | P-B Stance prototype | CLOSED | Done | 24 cards, stance flip, 3-fight run pass. | In agreement. |
| **#16** | Telemetry: versioned JSONL | CLOSED | Done | Schema-1 logging, opt-in toggle, tests pass. | In agreement. |
| **#17** | EXP-001 Allure decision | OPEN | In review | FINAL pass (+6.33 pp win rate advantage, 30.3% divergence). | Ready to close on board. |
| **#18** | AI concept references (char 1) | OPEN | Backlog | 24 concepts registered in `ai-register.csv`. | Board lag; move to In review / Done. |
| **#19** | Gate G3 (Week 3) | OPEN | **Backlog** | All 3 criteria pass in code (`docs/G3-EVIDENCE.md`). | **Severe board drift**; move to In review. |
| **#20** | Playtests (cross-play & adult) | OPEN | Backlog | Playtester pack shipped in `docs/playtest/`. | Ready for owner sessions. |
| **#21** | Playtester builds & telemetry | OPEN | In progress | Build stamp (`1d6a407`), Linux export (`056f6bb`). | In progress; Windows toolchain open. |
| **#22** | HOOK-001.md decision | OPEN | Backlog | Evaluation scheduled for post-playtest exit. | Scheduled for Week 4 exit. |
| **#23** | Gate G4 (Month-one exit) | OPEN | Backlog | Awaiting playtest sessions and survey scoring. | Scheduled for Week 4 exit. |
| **#24–#29** | Strategic Decisions (O1–O14) | OPEN | Backlog | Strategic decision backlog. | Awaiting owner decisions. |
| **#30** | Epic: Month 2 | OPEN | Backlog | Hook pair 2, EXP-002, MCTS bot, Steamworks. | Future milestone. |
| **#31–#36** | Milestone Epics | OPEN | *Missing* | Absent from Project 34 board. | Team lead to add to Project 34. |
| **#37** | P2 onboarding | OPEN | *Missing* | Absent from Project 34 board. | Team lead to add to Project 34. |
| **#38** | UI: layout brief sign-off | CLOSED | *Missing* | Approved in `docs/design/ui_layout_v0.md`. | Team lead to record on Project 34. |
| **#39** | UI: placeholder art | OPEN | *Missing* | Manifest wired, smokes assert placeholder textures. | Team lead to add to Project 34. |
| **#40** | UI: card browser & settings | OPEN | *Missing* | Filtering, inspector, and audio/graphics settings pass. | Team lead to add to Project 34. |
| **#41** | Art: AI-assisted art pass | OPEN | *Missing* | Control API (`control/`), native desk (`desk/`; the web `dashboard/` was retired in #236), deck tooling. | Team lead to add to Project 34. |

---

## 4. Verification & Autonomy Boundaries

### What Coding Assistants Have Verified & Shipped
- **Native Simulation**: C++20 `rules_core` and `rp_sim` compile without warnings, pass 100% of native CTests, and deterministically simulate >690k games/min on single cores.
- **Engine Presentation**: Godot 4.7.2 loads the GDExtension bridge headlessly, runs 3-fight runs to victory or defeat, renders Allure meters and Stance rails, and handles first-run age notices.
- **Documentation & CI**: MkDocs strict mode builds with **0 warnings** (`4fb7293`). React documentation website builds cleanly. Offline tool suites validate translation keys, card schemas, and telemetry logs.
- **Art Desk & Tooling**: Loopback control service (`control/`), native Qt desk (`desk/`), and slide deck generation pipelines (`docs/deck/`) operate strictly on `127.0.0.1` under T0 review safeguards.

### What Remains Strictly Unverifiable Without Human Action
- Physical execution of paper card fights on real tabletops.
- Hardware determinism checks on distinct physical CPUs/motherboards.
- Subjective human visual comfort, art aesthetic appeal, and game feel in the interactive editor.
- Human playtester engagement, survey responses, and comprehension of game mechanics.
- Legal, financial, and strategic business decisions regarding company formation, Early Access, and hiring.
