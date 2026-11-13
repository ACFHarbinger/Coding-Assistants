# Project Rogue Play: month-one roadmap

Version 1.7, 10 November 2026 (PT). **Note, 12 November 2026:** D4, D8, §3, O1, O11, and O14. Explicit adult content is allowed in the Steam/PC base game and may affect gameplay. The DLC-only T2 rule is superseded. Owners: **U** (you, 10–15 h/week) and **P2** (second
programmer, ≤10 h/week, start date TBD; see O2 and §4's P2 onboarding). That is about
20–25 h/week combined, so every week below is sized
for roughly 22 hours of programming. The daily art hour is on top of that (see open item O6).

Sources: the eleven plans in `docs/archive/moon/reports/` and `docs/archive/moon/research/`, the merged dashboard
in `docs/dashboard/`, your answers to the 14 decision questions, and (from v1.2) the Kimi swarm
report `docs/archive/moon/reports/roguelike_deckbuilder_plan.agent.final.md` with its research in
`docs/archive/moon/research/kimi-swarm/`. Facts marked **[V]** were checked against public sources on
10 October 2026. **[K]** marks a figure taken from the Kimi swarm files and not re-checked.
**[S]** marks a suggestion of mine that you haven't decided yet.

## 1. Decisions this plan builds on

| Topic | Decision |
| --- | --- |
| Game | Anime roguelike deckbuilder. Desktop (Steam) first. Mobile is ignored until after 1.0 |
| Engine | Godot **4.7.2** (current stable **[V]**). GDScript client plus a C++ rules core via GDExtension, built in the existing `game/` directory |
| Scope | **Target roster: 36 characters (owner, 2026-11-13, D9):** a core cast of **8** full-arc characters (two squads of 4) plus **28** templated characters built from a shared card pool, **all 36 shipping at launch, no Early Access**. Earlier staged ranges (demo 2–3, first paid release 3–5, 1.0 4–6, D6) are superseded as the long-term target; the vertical slice floor of two characters stays. Local co-op targeted for the demo; online co-op is a stretch goal |
| Hooks | Start with **(f) adult content as a mechanic**. Try every hook eventually, two throwaway digital prototypes at a time |
| Adult content | Steam/PC base game: adult content is a gameplay mechanic, and explicit content is allowed in that game and may affect play (owner, 2026-11-12). No separate Adults-Only DLC and no mobile content cut |
| AI art | Concept references only, for now. Models: Illustrious XL, Animagine XL 4.0, SDXL, FLUX.1 [schnell], Apache-2.0 Qwen-Image |
| Art practice | About 1 h/day: Drawabox, then Proko, then anime style. Paper first, then Krita with your pen tablet. Little or no outside help |
| Budget | €100–500/month. Paid software is fine within that. No legal or tax planning in this roadmap |
| Release | Demo first. Early Access only if the demo does well, and only if EA-001 (§9) picks an EA route |
| ML | A research track: build the features, then A/B test and playtest them |

## 2. Decisions I made for you

Status on 10 October 2026: you accepted D1 and D3–D5 and, at that date, the AO-DLC approach in §3. That approach was superseded on 12 November 2026 (§3). D2 was
replaced at your request (all work stays in `game/`).

- **D1. Second hook for month one: (c) the stance-weaving duelist.** *(Accepted.)* Hook (f) needs a
  state on the character that changes what cards do, and stance-weaving is exactly that: every card
  has two faces and the stance picks one. It can carry the Allure/Composure tension in a form that
  is complete as its own hook (§3). It works with **one
  character**, as the demo does; party, relay and lanes (e) need two or more. Art cost is low (one
  character, two states), and a binary state is easy to simulate and search. Forecast (a), the
  puzzles and ledger (b) and probability manipulation (d) sit beside (f) rather than inside it, so
  they are queued for later (§5).
- **D6. Two characters from the start, and co-op on the roadmap.** *(Owner-directed 2026-11-10, answers in O16 on the same day; the ranges are my first estimate [S]. Record: `game/docs/decisions/ROSTER-COOP-001.md`.)* One character risks tuning the rules, UI and data around her. So the plan adds a second character early (concept drafting now, paper cards in month 2–3) and gives each stage a **range** of characters, because the real number depends on what each character costs: demo 2–3, first paid release 3–5, 1.0 4–6. The floor is the commitment; the top is what we reach if the measured cost per character allows. Character 2 gets **different core mechanics** from Charlotte, to test that the rules are not shaped around her. Later characters may mix and match mechanics from the first two or three once those work. **Superseded in part by D9 (2026-11-13): the roster target is now 36.** Co-op: party-ready code now, a hot-seat test with hook (e) in month 4, **local 2-player in the demo if achievable**, and online co-op as a **stretch goal**. The card audit found about 36 cards missing for a two-character demo (see the record). This replaces the "no co-op" non-goal in the historical plan `reports/roguelike_deckbuilder_plan.md` §4.5.
- **D7. One full stage in the demo; three bosses developed.** *(Owner-directed 2026-11-10.)* The demo has one full stage with its boss. Three bosses are developed now, so the full three-stage loop of Slay the Spire and Ship of Fools can be tested in experiments, and the ones that fail the tests are dropped and kept only as placeholders. Bosses may own special mechanics, like a playable character. Enemies mix human and non-human themes, and every visual form factor is drafted before keeping one. The brainstorm is RP-37 (`docs/archive/enemies-SHARED-REPORT.md`), ending in `docs/design/enemy_bible.md`; the draft is `docs/design/enemy_design.md`. This replaces "1 act" with "1 full stage" and keeps three stages as the post-demo target.
- **D8. No clean cut of the game; T0 is an asset tag only.** *(Owner-directed 2026-11-10; closes O8.)* The suggestive encounters are the hook and a selling point, so the game is not designed to work with them removed. Mechanics, cards and enemies may depend on the suggestive layer in text and art. A clean version for mobile or stricter platforms is not a goal: those stores would not take the game, and hedging for a wider audience is how niche games end up appealing to nobody. **T0** stays in the manifest as the tag for assets with no adult content (UI, frames, system text, icons, store-page and marketing images), because Steam store assets and social media need safe images. **Owner, 2026-11-12:** **T1** (suggestive) and **T2** (explicit) may both appear in the Steam/PC base game, and explicit content may affect gameplay. The earlier rule that T2 lives only in a DLC depot, and that T1 and T2 differ only in presentation, is superseded. It dates from when mobile was also a target. There is one game, not a deckbuilder with an optional explicit coat and not two presentations to maintain. A validator check that still rejects a T2 asset unless `depot` is `dlc` was not changed in this documentation pass. **Owner, 2026-11-12:** everything is T1 at minimum except UI elements and the like, so cards and enemies (constructs included) are tagged T1 in the manifest.
- **D9. A 36-character roster: core cast plus templated cast.** *(Owner-directed 2026-11-13. Record: `game/docs/decisions/ROSTER-36-001.md`.)* Aim for 36 characters. Core characters are full-arc and unique; templated characters offer different ways to play existing abilities and cards, with some unique pieces of their own and a much smaller design scope. Cards are shared between characters to hold the card count down, and once the core card pool is solid some characters mix and match existing abilities. Every character, templated ones included, needs a locked concept image. **Later the same day:** 8 core characters in two squads of about 4 with deep interactions, so 28 templated; no Early Access (confirmed); all 36 ship at launch; a public demo is "perhaps". Not decided: whether the demo is public, which characters are core and how each squad is composed, and how a squad of 4 plays in a fight. Pair relationship meters stay; the deep pair content is the 6 pairs inside each squad, and the rest share bonds by tag or archetype [S].
- **D2. Code layout: everything in `game/`.** *(Replaced 2026-10-10 at your request.)* There is no
  separate project. All work happens in the existing `game/` directory, which keeps its name, so
  the CI path filters (`game/**`) and the CMake commands stay pointed at it. Its current
  tower-defense contents may be deleted and rebuilt from scratch (they stay in git history),
  reusing the skeleton where it helps: `CMakeLists.txt`, the `.gdextension`, the GDScript smoke
  tests, the ctest targets and the GDScript-fallback idea. New C++ code goes in
  `game/src/cpp/rules_core/` and the harness in `game/src/cpp/rp_sim/`. Throwaway prototypes go in
  `game/prototypes/pNN_*` and are deleted once their gate is decided. Godot is pinned to 4.7.2 for
  `game/` (CI and local installs move up from 4.7.1 in week 1). The keep/wipe call is a week-1
  task.
- **D3. Deck size in month one: 20 cards per prototype** *(accepted)*: 12 shared primitives
  (strike, block, draw, energy, one status) plus 8 hook cards, a 10-card starting deck, 3 enemies
  and 1 elite. That is about half of a 35–45-card demo character: enough for two small archetypes
  and real reward choices over a 5–6-fight run, small enough for paper play and the solver to
  cover, and P2 can data-drive it in a week. 12 cards (Deck) can't show whether a meter creates
  real choices; 30 (Field) costs a week we don't have.
- **D4. Base-rating target.** *(Accepted 2026-10-10; superseded in part 2026-11-12.)* The October wording kept explicit sexual content out of every base-game file and in a DLC depot. **Owner, 2026-11-12:** explicit adult content is allowed in the Steam/PC base game and may affect gameplay (§3). Adult-by-design rules in §3 are unchanged.
- **D5. Communities in month one: a devlog plus a mailing list, both SFW.** *(Accepted.)* Discord
  comes later (§8).

## 3. Adult content in the Steam/PC base game

**Owner, 2026-11-12.** Explicit adult content is allowed in the Steam/PC base game and may affect gameplay. The earlier rule that T2 lives only in a Steam Adults-Only DLC is superseded. It dates from when mobile was also a target. The game is Steam/PC only. There is one game to support: adult mechanics are part of play, not an optional coat on a normal deckbuilder, and there are not two presentations to maintain.

The October 2026 approach ("one rules core, two presentation tiers", open decision O1, and O11's explicit layer in an AO DLC) is superseded by this note. O14's separate mobile content cut is superseded the same way.

- The mechanic lives in the C++ rules core, in neutral terms: an **Allure** meter (0–10), a **Composure/Abandon** state, events such as `allure_threshold_crossed`, and cards that read them. Explicit content may affect gameplay. This note does not change any number in `rules-v0.md`.
- Every asset carries a tier tag in a content manifest: **T0** neutral (no adult content; an asset tag, not a cut of the game, D8; UI elements and the like only), **T1** suggestive, **T2** explicit. T1 and T2 may both appear in the base game. Owner, 2026-11-12: everything except UI elements and the like is T1 at minimum, cards and enemies included.
- **Adult-by-design rules from day one.** Every character is clearly an adult, in design and in
  text. No school settings and no minor-coded traits. Consent is explicit in every scene. None of
  the themes on the card-network prohibited lists. This applies to the base game.

**Further Steam constraints (added in v1.2; the product split was updated 2026-11-12):**

- **Early Access and "mature themes" [V].** Since about late August 2025, Valve has rejected Early
  Access submissions for games with "mature themes" ("unable to support the Early Access model of
  development for a game with mature themes"), with no published definition. Your release path
  (Early Access only if the demo does well) may therefore not be open to a base game with a
  sexual mechanic. Decision task EA-001 (§9).
- **No links to adult patches on Steam surfaces [K].** Valve has not allowed official discussion
  or links to external adult patches on store pages, hubs or guides since 2017. That matters only
  if distribution ever moves to an off-Steam patch.
- **AO-flagged apps are geolocked in Germany and China [K].** A store-rating fact. It is not a reason to split the game into a base title and an explicit DLC.

## 4. Month one, week by week

Week 1 starts on Monday 12 October 2026. Every gate is checked on the Sunday of its week.

### Week 1 (12–18 Oct): rules on paper, skeleton in code

| Owner | Deliverable |
| --- | --- |
| U | `game/docs/rules-v0.md`: turn structure, effect grammar (target, amount, condition, trigger), Allure meter and stance definitions |
| U | Two paper prototypes, 20 index cards each: **P-A Allure** (f) and **P-B Stance** (c). Five solo paper fights each |
| U | One page: content tiers T0/T1/T2 and the adult-by-design rules (§3) |
| U (done 2026-10-10, #27) | Keep/wipe review of `game/` (Mon–Tue): list what stays (CMake, `.gdextension`, test and CI skeleton) and what goes (tower-defense scenes, sim, assets, levels); record it in `game/docs/decisions/KEEP-WIPE-001.md`, then do the wipe in one commit |
| U (CI pin done in `d46010f`; U's local install open, #28) | Bump the Godot pin from 4.7.1 to 4.7.2: `.github/workflows/godot-game.yml` (download URL and binary name) and U's local install (P2's install moves to P2 onboarding); `game/project.godot` already lists feature `4.7`, so it needs no change |
| U (done 2026-10-12, #29) | Rebuilt `game/` Godot 4.7.2 project on the kept skeleton; `rules_core` builds; one ctest and one GDScript smoke test pass |
| U (done except GUT, #28) | Update the existing `godot-game` CI job (Linux: CMake build, `ctest`, headless Godot smoke) to the new targets; its `game/**` path filters stay as they are. GUT moves to P2 onboarding. Add gdtoolkit (`gdlint`, `gdformat`) and `godot --headless --check-only` on changed scripts |
| U (done 2026-10-12, #30) | i18n from day one: every card and UI string goes through Godot's translation CSV keys, never hard-coded (retrofitting localization later is the expensive path [K]) |
| U (moved from week 3, v1.5, #38) | **Playable prototype P-A Allure:** the 20-card P-A deck as card JSON (12 shared primitives + 8 Allure cards, from the paper deck) passing the validator; Allure meter and threshold events visible in the grey-box fight with T1 placeholder presentation |
| U (new in v1.5, #38) | Win/lose state in the grey-box fight: victory when all enemies are down, defeat at 0 HP, a result screen and a restart button; one headless smoke covering both outcomes |
| U | Krita installed and tablet mapped; Drawabox Lesson 0 and Lesson 1 started (art hour) |

**Gate G1.** Pass: both paper prototypes finish a fight with no rules arguments, `rules-v0.md` is
done, `KEEP-WIPE-001.md` is committed and applied, and CI is green on `game/` with Godot 4.7.2.
GUT is not part of G1 any more (moved to P2 onboarding).
**Playable prototype (v1.5).** G1 also needs P-A to be playable: in the Godot 4.7.2 editor, one
fight with the 20-card P-A deck runs from the first turn to a win or a loss and can be restarted,
with the Allure meter visible. A 3-fight run and P-B stay at G3. If P-A isn't playable by
Sunday, G1 passes on its other items and the playable criterion carries to Wednesday 21 October;
it doesn't push week-2 work out.
**CI fallback (v1.4).** GitHub Actions jobs have failed in about 2 s with no runner and no steps
since 10 October (cause unconfirmed, possibly billing). If Actions is still blocked on Sunday
18 October, G1 can pass **provisionally** on a recorded local run of the same steps as
`godot-game.yml` on Godot 4.7.2 (CMake build, `ctest`, card validator, `gdlint`/`gdformat`,
`--check-only`, headless smokes). Record the commit, Godot version, machine and full output in
`game/docs/ci/LOCAL-RUN-G1.md`. G1 stays marked *provisional* until the first green Actions run
on that commit or a later one; a red remote run reopens it.
**On failure:** if one paper prototype is unplayable, fix its
three worst rules and play three more fights before moving on. If the skeleton isn't building by
Wednesday of week 2, drop the GDExtension for now and write the rules core as plain C++ with a CLI.
Godot can wait a week.

### Week 2 (19–25 Oct): rules core and simulation harness

| Owner | Deliverable |
| --- | --- |
| U | `rules_core` v0 in C++20: data-driven cards (JSON), seeded RNG (one PRNG stream per subsystem), a pure `step(state, action)` API, full replay log |
| U | `rp_sim` headless CLI: `--seed --games --policy`; random and greedy policies; JSONL results |
| U (done 2026-10-30, #35) | Godot grey-box fight scene: hand, energy, enemy intent, play and end turn, all through the GDExtension; verified in Godot 4.7.2 clean-archive CI |
| U (landed `cee0dab`/`13c702e`, negative fixtures in `cfd29e1`, #36) | Card JSON schema plus a validator in CI (unknown effect = fail); verified in clean CI |
| U | Art hour: finish Drawabox Lesson 1 exercises on paper |

**Gate G2.** Pass: `rp_sim` runs **≥1,000 complete games/min on one CPU core** (stretch: 1,000
games per second, the swarm's target for a heuristic bot [K]). Measured on 2026-10-13 (12th Gen Intel(R) Core(TM) i9-12900HX, 1 core via `taskset -c 0`): ~4,200,000–4,578,000 games/min (~70,000–76,300 games/sec); 3-run determinism for greedy and random policies byte-identical via `cmp` (`game/tools/bench/run_g2.sh`).
Review measurement (2026-10-13, same CPU, CPU 0): 4,225,076.6 games/min for the two-card sample (1,000 games, 0.0142 s). Full-deck benchmark (2026-10-30, AMD Ryzen 9 9950X3D, core 0, `nice -n 19`, `G2-RP-25F.md`): 690,450–709,369 games/min on P-A full deck (greedy, 10,000 games, 3 runs sha256 byte-identical). P-B full-deck benchmark (`G2-P-B.md`): 400,000–447,000 games/min (greedy/random, 10,000 games, 3 runs MD5 byte-identical). Replay check tool `just replay-check` shipped in RP-26A (`86c881f`). Raw replay verification on a second physical machine remains pending for the owner.
The same seed gives byte-identical replay logs in three runs on two machines. One digital fight is
playable start to finish. **On failure:** under 1,000 games/min, profile before optimising; the
usual causes are allocation per step or JSON parsed on every game. If the logs aren't
deterministic, stop feature work until they are. Every later experiment depends on it.
The two machines are two of U's desktops (no P2 machine needed). The G1 CI fallback applies to
G2 too: if Actions is still blocked, a recorded local run on 4.7.2 passes G2 provisionally.
G2's "one digital fight playable" is already met by #35 and covered by G1's playable P-A (v1.5).
**Also at G2:** if P2's start date is still TBD, re-plan weeks 3–4 (see P2 onboarding below).

### P2 onboarding (start date TBD; v1.4)

Answer to O2 on 13 October: P2 starts later, date not set. Everything P2 owned in weeks 1–2 is
done by U except two items, which wait for P2's first week:

| Owner | Deliverable |
| --- | --- |
| P2 | Install Godot 4.7.2 locally, build `game/` (CMake, GDExtension) and run the smokes |
| P2 | Add GUT for GDScript unit tests and wire it into `godot-game.yml` (was in #28) |

Weeks 3–4 still list P2 for P-B Stance, telemetry, playtester builds and cross-play. Those don't
fit inside U's 10–15 h/week next to P-A and EXP-001 (about 20 h of extra work). So at G2, if the
date is still TBD, pick one: (a) U builds P-B and the builds while telemetry shrinks to the
events EXP-001 needs, and G3 slips one week; or (b) P-B waits for P2, G3/G4 run on P-A alone,
and the playtest compares P-A with the paper P-B.

**U's hours, weeks 1–2 (v1.4 estimate).** The P2 work that moved to U is mostly done already.
What's left this week is about 1.5 h: the local 4.7.2 install and the recorded local check run.
Checking the Actions/billing settings adds about 0.5 h. Week 1's other open work (paper
prototypes about 4 h, content-tier page about 1.5 h) brings week 1 to about 7.5 h of the
10–15 h. Week 2 is about 5 h: closing #34 (about 2 h), cross-machine determinism (about 1.5 h),
and confirming #35/#36 on remote CI once Actions works (about 0.5 h), plus slack. Use the spare
week-2 hours to start P-A (#38) early, not to pull in more P2 work. The art hour stays on top
(O6).

### Week 3 (26 Oct–1 Nov): both prototypes digital, first experiment

| Owner | Deliverable |
| --- | --- |
| U (landed `d0da7e7`/`2373007`, #38, #43) | P-A Allure: extend the week-1 playable fight to a 3-fight run (the meter, cards and T1 presentation moved to week 1 in v1.5); verified in `run_smoke.gd` and `docs/G3-EVIDENCE.md` |
| U (done 2026-10-30, #39) | P-B Stance: two-faced cards, stance flip, readable stance UI (both faces visible without hover); verified in `p_b_run_smoke.gd` |
| U (done 2026-10-30, #40) | Telemetry: versioned JSONL events (`run_start`, `card_played`, `meter_changed`, `fight_end`) written locally; opt-in toggle in `user://settings.cfg` (#45) |
| U (done 2026-10-30, #41) | **EXP-001** run and written up (§6): FINAL pass (+6.33 pp win rate advantage, 30.3% divergence vs strict probe; `12a4bc7`) |
| U (logged, #42) | 20–30 AI concept references for character 1, logged in the AI asset register (§7): 24 concepts in `game/art/ai-register.csv`, 25 provenance rows |

**Gate G3.** Pass: both prototypes play a 3-fight run digitally, telemetry files parse, and
EXP-001 is logged with a result. All three technical criteria are PASSED locally on Godot 4.7.2 (`docs/G3-EVIDENCE.md`). Gate issue #43 remains open on the board pending cross-machine replay check from #37. **On failure:** if P-A's meter is decorative (EXP-001 fails),
redesign the three weakest Allure cards and rerun before the playtest. Don't playtest a mechanic
the bots say is irrelevant.

### Week 4 (2–8 Nov): playtests and the month-one decision

| Owner | Deliverable |
| --- | --- |
| U + P2 | Cross-play: each plays the other's prototype for 3 runs and writes notes |
| U | Playtest with 3–5 adult friends, both prototypes in counterbalanced order, using the protocol in §6 |
| P2 | Builds for playtesters (Linux and Windows exports); crash and telemetry collection |
| U | `game/docs/decisions/HOOK-001.md`: keep A, keep B, or fuse them (A's meter drives B's stance), plus the month-two pair |
| U | Art hour: Drawabox Lesson 2 started; first paper-to-Krita transfer (scan, trace, clean lines) |

**Gate G4 (month-one exit).** Pass (all of these):

- At least one prototype scores **≥4/5 median on "I wanted another run"** across the testers.
- At least 3 of 5 testers can explain the hook in one sentence without help.
- EXP-001 passes for any prototype that keeps (f).
- No tester reports the adult framing as confusing or off-putting enough to stop playing. Record
  comfort ratings, not just fun.

**On failure:** if neither prototype passes, don't polish them. Write down why in `HOOK-001.md`,
pull the next pair from the queue (§5), and repeat weeks 3–4 with the existing core (about 2
weeks). If (f) fails twice in different forms, take open decision O1(d) to you before a third try.

### Month-one targets (summary)

| Target | Value |
| --- | --- |
| Rules core | Deterministic, data-driven, 20 cards × 2 prototypes, replayable from a seed |
| Harness | ≥1,000 games/min on one core; determinism across 2 machines |
| Experiments | EXP-001 done; EXP-002 designed |
| Playtests | 3–5 adults × 2 prototypes, protocol followed, results in the experiment log |
| Decision | `HOOK-001.md` written; month-two pair chosen |
| Art | About 25 h of practice; Drawabox L1 done; first Krita transfers |
| Spend | ≤ €500 |

## 5. Hook-testing pipeline

Each pair gets two throwaway prototypes on the shared `rules_core`. The first pair takes 4 weeks,
because it includes building the core; later pairs take about 2–3 weeks. (f) stays the adult
layer in every pair unless it fails G4 twice. The question each pair answers is which gameplay hook
works best alongside it.

| Pair | When | Prototypes | Why this order |
| --- | --- | --- | --- |
| 1 | Month 1 | (f) Allure meter · (c) stance-weaving | The most compatible with (f); one playable character (character 2 on paper only, D6) |
| 2 | Month 2 | (g) budgeted route-planning map · (b) optimisation-puzzle encounters + counterfactual ledger | Both use your optimisation research; the map is on the map layer, so it combines with any combat hook |
| 3 | Month 3 | (d) visible probability manipulation · (a) Forecast | Two information hooks, tested together for contrast |
| 4 | Month 4 | (e) lanes / party / two-character relay · (h) ML/optimisation as a hook | (e) needs 2+ characters. With D6 it is also the co-op test: two characters, hot-seat, in `rp_sim` first. (h) needs EXP-002/003 and bot data first |

(h) makes the research track player-facing: card numbers visibly tuned by evolutionary search
over simulated runs (published balance data) plus the post-run coach ("win probability peaked at
78% on floor 22"). It is an overlay that stacks on any combat hook; the A/B is coach on vs. off.
It also stays a research track (§6).

(g) comes from the research file `docs/archive/moon/research/Rogue Play Anime Roguelike Deckbuilder
Plan.md` (orienteering / prize-collecting routing). Winners can stack: one combat hook, one map
hook, plus (f). After pair 4, lock the hook set in `HOOK-FINAL.md` before starting the vertical
slice.

## 6. ML and optimisation research track

The research track runs beside the game and is owned by U. Every feature is an experiment first:
a hypothesis, a bot measurement, then a human A/B test.

**Infrastructure (month one):** the `rp_sim` harness (G2), JSONL telemetry (week 3), and an
experiment log at `game/docs/experiments/EXP-NNN.md`. Each entry records the hypothesis, metric,
seeds, code commit, result, and the decision taken. Load the JSONL into DuckDB/Parquet for
analysis rather than building dashboards. A hosted dashboard (GameAnalytics free tier; official
Godot SDK, MIT, Godot 4.5+ [V]) can come later, but only alongside the local raw log, and not in
month one.

**Bots:** start with greedy and MCTS-lite policies scored on expected HP loss and deck tempo.
Throughput matters more than skill for balance statistics. Try RL (Godot RL Agents, MIT; ONNX
Runtime for inference) only if the heuristic bots demonstrably miss a degenerate strategy.

**EXP-001: is the Allure meter a real decision?** Compare a greedy bot that sees the meter with one
that ignores it, over 10,000 seeded games. **Pass:** the meter-aware bot wins ≥5 percentage points
more often, and its card choices differ in ≥20% of decisions. Otherwise the meter is decoration.

**EXP-002 (designed in month one, run in month two): seed checker.** Use search (beam search or
MCTS over `step`) to label seeds as unwinnable, trivial or interesting. Pass: under 2% unwinnable
seeds at the target difficulty.

**EXP-003 (month two or three): balance regression suite.** A fixed seed grid of about 10,000 bot
runs per build. Diff win-rate and HP-loss distributions against the previous build and flag any
card whose pick-vs-skip win delta moves past a threshold (the metric StS2 community trackers
publish [K]). Pass: the suite runs in CI in under 10 minutes and catches a deliberately broken
card.

**Feature backlog (in rough order):**

| Feature | Technique | First test |
| --- | --- | --- |
| Seed checker | Search over the deterministic core | EXP-002, offline |
| "What would have won" ledger | Counterfactual replay from the decision log | A/B: ledger on vs. off, effect on the replay-intent score |
| Synergy graph | Co-play statistics from bot and human logs; graph layout in the UI | A/B: deck-building time and archetype diversity |
| Run coach (opt-in) | Gradient-boosted trees (XGBoost/LightGBM) over deck, relics, floor, HP and gold, giving win probability per decision; published StS work reached ~73% accuracy against a 61% baseline [K]. Shown as a post-run "eval bar" | A/B: new-player win rate and perceived pressure |
| Adaptive difficulty (visible, opt-in) | Bayesian skill estimate over runs; never hidden rubber-banding | A/B: drop-off after losses; must be labelled in the UI |
| Balancing by optimisation | CMA-ES or Bayesian optimisation on card numbers towards target win rates; NSGA-II (fairness vs. excitement) or MAP-Elites for an archive of diverse viable designs | Bot win-rate spread across archetypes |
| Constraint-based rewards and shops | CP-SAT (OR-Tools) or ASP: energy-curve coverage, synergy prerequisites, no dead picks; no training data needed | Bot and human dead-pick rate |
| LLM text helpers (batch only) | Localization QA and post-run summary text. The LLM narrates numbers from the models; it never judges balance | Human review of flagged strings |

**A/B and playtest protocol:**

- Write down the hypothesis and metric before the session.
- Use a within-subject design with counterbalanced order (half the testers play A first).
- Run 3 runs per condition, then a 5-question survey: fun, replay intent, clarity, comfort with
  the adult framing, and "explain the hook in one sentence".
- Telemetry stays on locally; collect the files after each session.
- The sample is tiny, so report medians, show every data point, and treat results as direction,
  not proof. Bots answer the "is it broken?" questions; humans answer "is it fun?".
- Nothing adaptive runs hidden. Any assist is visible and can be switched off.

**Not worth it at this team size [K]:** generative models trained on our own few hundred cards
(too little data; use search plus the simulator instead), RL against the full engine or bought
playtesting services, LLMs as playtesters (millions of tokens per run) or as balance judges, and
hidden difficulty adjustment.

## 7. Art and AI

**Practice, about 1 h/day (≈7 h/week):**

| Weeks | Paper | Digital (Krita + tablet) |
| --- | --- | --- |
| 1–16 | Drawabox L0–L2 plus the 250-box challenge; the 50% rule (half the time on free drawing) | Calibrate the tablet; trace and clean scanned pages; one 15–20-min gesture warm-up per session |
| 17–34 | Drawabox L3–L5 (organic forms), then Proko figure: gesture, mannequin, proportions | Redo one paper exercise per week digitally; gesture sessions straight in Krita (30 s, 1 min, 5 min); VRoid Studio poses as reference only |
| 35–60 | Proko anatomy; anime style: heads, eyes, hair, then costume | Paint over your own figure drawings; character 1 turnarounds |

v1.2 slows this table to the swarm's evidence [K]: Drawabox alone takes learners 5 months to 2
years, and competent anime illustration is about 700–800 h, so 12–24 months at 1 h/day. Expect
3+ months on gesture before it clicks; weeks 2–6 are the usual quitting window. Keep a practice
log (date, minutes, sub-skill, self-score) and file a baseline drawing now to compare at month 6.
An optional self-review aid that keeps the "no outside help" rule: ask a vision model to critique
a finished page against a fixed rubric (construction, proportion, line quality, value), never to
draw.

Post a weekly practice page to the devlog so the work stays visible. That is the only outside
feedback assumed.

**AI concept references (now):** ComfyUI on one RTX 3090 desktop. Each job runs on one GPU;
NVLink doesn't pool VRAM for a single diffusion model, so use the second GPU for parallel batches.
Allowed models, each with a version and file hash pinned in the register:

| Model | Licence | Note |
| --- | --- | --- |
| Illustrious XL **v2.0** (HF `OnomaAIResearch/Illustrious-XL-v2.0`) | Latest Illustrious licence: the most permissive for commercial use | **Allowed.** It supersedes the older licence (FAIPL-1.0-SD) used only during the v0.1 launch. Resolved by your licence review on 2026-10-10 (O3, closed). Record the exact licence version and URL in the asset register |
| Animagine XL 4.0 (HF `cagliostrolab/animagine-xl-4.0`) | CreativeML OpenRAIL++-M [V] | **Allowed** (2026-10-10, O15). Commercial use OK; use-based restrictions only |
| SDXL base 1.0 | CreativeML OpenRAIL++-M | Use-based restrictions only |
| FLUX.1 [schnell] | Apache-2.0 | |
| Qwen-Image (only releases whose card says Apache-2.0) | Apache-2.0 | Check each release's card |

Excluded for now: **NoobAI-XL** (its licence bans commercial use of outputs) and **FLUX.2 [dev]**
(non-commercial). Review both in month 3 (O4).

**Draw first, AI second [K]:** AI never draws what you are learning to draw. If AI-assisted
assets are ever allowed to ship (not now), the pipeline is your thumbnail and line art first,
then AI colour on your own lines (krita-ai-diffusion with ControlNet line-art), then your
overpaint, keeping the layered files as provenance. Purely AI-generated images can't be
copyrighted in the US, and the process files are also devlog material.

**Rules:** generated images are references and never ship as assets in month one. No prompts
naming living artists or copyrighted characters. Anime LoRAs, including ones trained on adult
NSFW art, are allowed (owner decision 2026-10-14): the base models lack adult anatomy and
context, and Rogue Play is an adult game. A LoRA whose training tags include minors or
minor-coded tags (the deny list in `game/tools/art/comfyui/models.lock.json`) is never used;
`run_batch.py` checks this from the file's own metadata. A LoRA with no known licence may be
used for prototype images only, and every image made with it carries `production_blocker` in
the asset manifest so it can be found and removed before release. Every
reference goes in `game/art/ai-register.csv` (file, model, version, seed, prompt, date, use).

**Steam AI disclosure [V]:** Valve's Content Survey covers AI-generated content that ships and is
consumed by players (art, sound, text, marketing). Coding assistants and other efficiency tools are
out of scope. Live-generated adult sexual content is not allowed. Keep the register from day one.
If any generated pixels, or a close trace of them, reach the build or the store page, disclose it.
When in doubt, disclose.

## 8. Community, store page and wishlists

**Month one: a devlog plus a mailing list, both strictly SFW.**

- **Devlog:** a static site (for example on GitHub Pages) or itch.io devlog posts. Post weekly:
  the rules, the simulation charts, the art practice page. The ML research angle is a story nobody
  else in the genre is telling.
- **Mailing list:** a free tier of Buttondown or MailerLite. Sign-up on every devlog post. Email
  is the one channel no platform can deindex.

Platform rules to plan around (re-check before posting adult material):

| Platform | Rules |
| --- | --- |
| itch.io | Paid adult NSFW pages are still deindexed from browse and search (Aug 2026 [V]). Free NSFW pages are indexed with content warnings. Use it for free SFW builds and devlogs only |
| Reddit | NSFW posts only with NSFW tags, in subreddits that allow them. Most dev subs are SFW-only. Post SFW devlog material to dev and genre subs |
| Discord | Adult content only in age-restricted channels; age-restricted servers are excluded from Discovery. **Later:** open a server at the vertical slice with an 18+ channel for the base game's adult content (owner, 2026-11-12: that content is not a separate DLC) |
| X | Adult media allowed if marked as sensitive; marked media may get less reach. Keep the main account SFW; a separate 18+ account can carry adult art for the base game |

**Where to post SFW material [K]:** genre subs (r/roguelikes, r/deckbuildergames) rather than
dev-promotion subs, whose "supportive" wishlists convert poorly. Anime art travels on X, Bluesky
and Pixiv.

**Steam:** open the Steamworks partner account in month 2–3 (the $100 Steam Direct fee is
recoupable). Open the store page at the vertical slice. Explicit content is part of that base game (owner, 2026-11-12), so there is no separate Adults-Only DLC page to plan.

**Wishlist gates (O5, adopted 2026-10-10 from the Kimi swarm):**

| Gate | Target | On a miss |
| --- | --- | --- |
| Hook test | 1,000 within 90 days of the store page plus the demo | Fix the capsule and page before any spend |
| After Next Fest | 5,000 floor | Don't launch; re-run the demo and creator cycle |
| Launch go/no-go | ≥8,000 go; 5,000–8,000 hold 1–2 months; <5,000 no-go | Hold the date rather than launch low |

The 7,000 floor in one swarm file (`deckbuilder_dim09.md`, the old "Popular Upcoming" rule) is
rejected in favour of the report's 5,000/8,000.

Benchmarks behind the funnel [K]: week-one sales run about 10–15% of launch wishlists; Next Fest
amplifies rather than creates demand (entrants under 1,000 wishlists gained a median of about 322;
demos live months before the fest earned about 2.5× the median); capsule click-through below 2% is
poor and 4% is the level most indies miss.

**Commissioned art (O13, decided 2026-10-10):** commission nothing at first. Evaluate your own
capsule and character art when the store page opens and again before Next Fest. It passes if
the capsule's click-through is ≥2% after about 4 weeks of traffic (Steamworks traffic report,
A/B where possible) and playtesters rate the art ≥3.5/5, with fewer than a third naming it the
weakest part. On a fail, commission the capsule only (about €100–350, one month's budget); if
heroes still fail, commission 2–5 hero pieces (€100–500+ each, spread over several months within
the €500 cap).

## 9. Look-ahead

| Period | Goals |
| --- | --- |
| Month 2 | Hook pair 2. Run EXP-002 (seed checker). First MCTS bot. Steamworks account. Drawabox L2 and the 250-box challenge. Bot-checked content manifest with T0/T1/T2 tags |
| Month 2 | (adds, D6) Character 2 draft brief and paper card list; `RulesState` gets a per-player struct and a `character` field on cards, once the week-3 prototypes are done |
| Month 3 | Hook pair 3. Review the excluded model licences (O4). Character 1 concept sheet locked from your own drawings plus references; character 2 concept draft. First playtest with 5 strangers |
| Month 4 | Hook pair 4. `HOOK-FINAL.md`. Vertical-slice plan (**2 characters**, ~25 cards each, 1 stage). Record hours spent on character 2 to set the ranges. Co-op rules on paper and a hot-seat test of hook (e) in `rp_sim` (D6) |
| Months 5–8 | Vertical slice with 2 characters. Local 2-player co-op, targeted for the demo and kept if the month-4 test passed (D6). Store page. Content manifest keeps T0/T1/T2 tags; explicit content ships in the base game (owner, 2026-11-12). Discord opens |
| Months 5–8, localization | Translation keys exist from week 1. Add a glossary (card names, keywords, statuses per language), pseudo-localization for overflow, CJK fonts (Noto CJK, OFL), and an MT pipeline on open-weight models whose licence allows commercial use, run on the 3090s. Review step: LLM batch QA (§6), then a human pass where needed |
| Demo (~months 9–12 at this pace) | **2–3 characters**, 35–45 cards each (about 36 new cards beyond today's pool, D6), **1 full stage with its boss, and 3 bosses developed for three-stage experiments (D7; `docs/design/enemy_bible.md`)**, **English only**; Next Fest; then the EA-001 decision against §8's gates |
| First paid release / 1.0 | 3–5 characters at the first paid release and 4–6 at 1.0 (D6). Later characters may reuse mechanics from earlier ones. Online co-op is a stretch goal, decided after the demo, because it needs netcode and its own QA |
| Launch | Simplified Chinese, Korean and Japanese (MT plus manual review); paid review only for strings the QA flags |

**EA-001: Early Access vs. full launch (O9).** Compare (b) a full launch by default with (c) an
EA build without the sexual mechanic. Criteria: the current Valve EA practice for mature-themes
games (track public reports; a Steamworks support question once the partner account exists is an
input, not the plan); whether the game without the mechanic is still complete and fun (playtest
it); the extra build and QA cost of maintaining that variant; the EA vs. 1.0 revenue pattern (the
median 1.0 month earns about 40% of the EA month [K]); and the content-survey implications for the
store page. Decide before the store page opens (months 5–8); confirm at the demo.

Calendar estimates assume 20–25 h/week and will move. Re-plan at the end of every month.

## 10. Tooling and monthly budget

| Item | Cost/month | Note |
| --- | --- | --- |
| Godot 4.7.2 (bumped from 4.7.1 in CI and locally), godot-cpp, CMake, Krita, Blender, ComfyUI | €0 | Pin the versions in `game/README.md` |
| GUT, gdtoolkit, godot-mcp (Coding-Solo, MIT) for agent access to the editor | €0 | Pin versions; one editor instance per bridge |
| DuckDB, Parquet, OR-Tools (CP-SAT), XGBoost/LightGBM, Godot RL Agents, ONNX Runtime | €0 | Research track; only when an experiment needs them |
| VRoid Studio (pose reference), krita-ai-diffusion (later, not month one) | €0 | References only until a shipping decision |
| Models: Illustrious XL v2.0, Animagine XL 4.0, SDXL, FLUX.1 [schnell], Apache-2.0 Qwen-Image | €0 | All cleared for commercial use; licence version and URL in the asset register |
| AI coding assistants for U and P2 | €40–80 | The biggest lever at this team size. Work spec-first: you write the spec and the tests, the agent implements, you review every diff. Measure cycle time monthly; measured and felt speed-ups differ [K] |
| Proko premium (from about month 5) | €0–25 | Drawabox is free |
| Domain plus a mailing-list free tier | €1–5 | |
| Steam Direct fee (once, month 2–3) | about €95 once | Recoupable |
| Optional: Aseprite or Clip Studio Paint | €0–10 | Only if Krita gets in the way |
| Electricity for GPU batches | €10–30 | |
| **Total** | **≈ €60–150** typical, ≤ €500 cap | The rest of the cap is headroom for playtest gift cards or one paid course |

## 11. Risks

| Risk | Signal | Mitigation |
| --- | --- | --- |
| (f) is controversial or confusing to testers | Low comfort ratings at G4 | Comfort question in every session |
| Adult mechanics feel bolted on | Testers describe an optional coat on a normal deckbuilder | §3: one Steam/PC game; explicit content may affect play |
| Payment or platform pressure on adult content (itch.io 2025, card networks) | Policy changes | Store and social images stay T0; the mailing list is the owned channel |
| Not enough hours | Gates slip two weeks running | Cut to one prototype per pair; never cut the determinism check |
| Research track eats game time | Experiments with no decision attached | Every EXP ends with a decision; research takes ≤30% of U's hours |
| Art progress feels slow | Skipped practice days | Track sessions, not quality; weekly devlog page; the O13 art evaluation decides any commissions |
| Model licence changes (Illustrious and others) | A model's licence is revised again | O3 closed 2026-10-10 in favour of commercial use; the register records each licence version and URL, so affected outputs can be found and re-checked |
| The kept `game/` skeleton doesn't fit a card game | GDExtension friction in week 1 | Wipe more in `KEEP-WIPE-001.md`; G1 fallback: plain C++ CLI first |
| Steam refuses Early Access for a "mature themes" base game [V] | EA submission rejected | EA-001 decides before the store page opens |
| No marketable hook ("another StS clone") [K] | ~314 deckbuilders shipped in 2026; median ~52 reviews | One-sentence hook test at every gate; test the ML features as hook (h) |
| Balance backlash in a public build (StS2 2026 pattern) [K] | Review score drops after a patch | Beta branch for balance changes; every patch run through EXP-003; publish the data |
| AI-art stigma in the anime community [K] | Accusations; filtered by players | Draw first, AI second; keep process files; disclose plainly |
| Burnout over a multi-year part-time project [K] | Missed gates plus low motivation | Planned pauses are allowed; scope cuts before crunch; fixed card budget per act |
| Mobile stores reject suggestive art [K] | Google Play bans sexually suggestive illustrated poses | Not a current target. There is no mobile content cut (owner, 2026-11-12; O14) |

## 12. Open items

- **O1. Superseded 2026-11-12.** Explicit adult content is in the Steam/PC base game and may affect gameplay (§3). The presentation-only DLC, mechanics DLC, single AO SKU, and re-theme options are not the current model. Issue #50 was not edited.
- **O2. Answered 2026-10-13.** P2 starts later; start date TBD. Weeks 1–2 were re-planned (§4,
  P2 onboarding). Follow-up: set P2's start date (#48 stays open for that).
- **O3. Closed 2026-10-10.** Illustrious XL: your licence review found that the most recent
  licence is the most permissive for commercial use and supersedes the older one used only during
  the v0.1 launch. Illustrious XL is allowed; log the exact licence version and URL in the register.
- **O4.** Review NoobAI-XL and FLUX.2 [dev] licences in month 3.
- **O5. Closed 2026-10-10.** The swarm's wishlist gates were adopted (§8); the 7,000 variant was
  rejected.
- **O6.** Is the daily art hour part of your 10–15 h/week or on top of it? This plan assumes on top.
- **O7. Closed.** The research file behind hook (g) was committed on 2026-10-10 (`7dc892b`).
- **O8. Closed 2026-11-10 (D8).** No clean cut and no mobile build is planned; the game is not
  designed to work with the suggestive layer removed. T0 remains an asset tag only.

From the Kimi swarm review (v1.2), decided on 2026-10-10 (v1.3):

- **O9. Converted to decision task EA-001 (§9).** Full launch by default vs. an EA build without
  the sexual mechanic; decide before the store page opens.
- **O10. Closed.** ML/optimisation is hook (h) in pair 4 (§5) and stays a research track.
- **O11. Superseded 2026-11-12.** The 2026-10-10 AO-DLC model is replaced by §3. Issue #50 was not edited.
- **O12. Closed.** English-only demo; zh-Hans, Korean and Japanese at launch via MT plus review
  (§9).
- **O13. Closed, with an evaluation.** Nothing commissioned first; capsule-only, then heroes, as
  fallbacks (§8).
- **O14. Superseded 2026-11-12.** There is no mobile content cut. The game is Steam/PC only (with O8 and §3). Issue #53 was not edited.
- **O15. Closed.** Animagine XL 4.0 is allowed (§7).

From v1.6 (2026-11-10):

- **O16. Answered 2026-11-10.** Character counts become ranges, to be set by the measured cost per character. Character 2 uses different mechanics; later characters can mix earlier ones. Local co-op is wanted in the demo if achievable. Online co-op stays a stretch goal. Follow-up answered 2026-11-10: character 2 is Scarlett, core mechanic Invitation/Quiet/Heart, `docs/design/character_2_brief.md` §4 (numbers open).
