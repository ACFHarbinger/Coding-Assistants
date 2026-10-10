# Project Rogue Play: month-one roadmap

Version 1.2, 10 October 2026 (PT). Owners: **U** (you, 10–15 h/week) and **P2** (second
programmer, ≤10 h/week). That is about 20–25 h/week combined, so every week below is sized
for roughly 22 hours of programming. The daily art hour is on top of that (see open item O6).

Sources: the eleven plans in `docs/moon/reports/` and `docs/moon/research/`, the merged dashboard
in `docs/dashboard/`, your answers to the 14 decision questions, and (from v1.2) the Kimi swarm
report `docs/moon/reports/roguelike_deckbuilder_plan.agent.final.md` with its research in
`docs/moon/research/kimi-swarm/`. Facts marked **[V]** were checked against public sources on
10 October 2026. **[K]** marks a figure taken from the Kimi swarm files and not re-checked.
**[S]** marks a suggestion of mine that you haven't decided yet.

## 1. Decisions this plan builds on

| Topic | Decision |
| --- | --- |
| Game | Anime roguelike deckbuilder. Desktop (Steam) first. Mobile is ignored until after 1.0 |
| Engine | Godot **4.7.2** (current stable **[V]**). GDScript client plus a C++ rules core via GDExtension, built in the existing `game/` directory |
| Scope | Demo: 1 character. First paid release: 2 characters. 1.0: 3 characters |
| Hooks | Start with **(f) adult content as a mechanic**. Try every hook eventually, two throwaway digital prototypes at a time |
| Adult content | Desktop: a gameplay mechanic in an **M-rated** base game. Explicit layer as a **Steam Adults-Only DLC** (preferred). Later mobile build: cosmetic only, suggestive |
| AI art | Concept references only, for now. Models: Illustrious XL, SDXL, FLUX.1 [schnell], Apache-2.0 Qwen-Image |
| Art practice | About 1 h/day: Drawabox, then Proko, then anime style. Paper first, then Krita with your pen tablet. Little or no outside help |
| Budget | €100–500/month. Paid software is fine within that. No legal or tax planning in this roadmap |
| Release | Demo first. Early Access only if the demo does well |
| ML | A research track: build the features, then A/B test and playtest them |

## 2. Decisions I made for you

Status on 10 October 2026: you accepted D1 and D3–D5 and the AO-DLC approach in §3. D2 was
replaced at your request (all work stays in `game/`).

- **D1. Second hook for month one: (c) the stance-weaving duelist.** *(Accepted.)* Hook (f) needs a
  state on the character that changes what cards do, and stance-weaving is exactly that: every card
  has two faces and the stance picks one. It can carry the Allure/Composure tension in a form that
  is complete without explicit content (which the AO DLC needs, §3). It works with **one
  character**, as the demo does; party, relay and lanes (e) need two or more. Art cost is low (one
  character, two states), and a binary state is easy to simulate and search. Forecast (a), the
  puzzles and ledger (b) and probability manipulation (d) sit beside (f) rather than inside it, so
  they are queued for later (§5).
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
- **D4. Base-rating target.** *(Accepted.)* M-rated base: suggestive art, flirtation and
  romance-coded text, no explicit sexual content in any base-game file. Explicit material lives
  only in the DLC depot (§3).
- **D5. Communities in month one: a devlog plus a mailing list, both SFW.** *(Accepted.)* Discord
  comes later (§8).

## 3. The tension: adult content as a mechanic vs. a separable AO DLC

You chose both "adult content is a gameplay mechanic" and "the explicit layer ships as a Steam
Adults-Only DLC on an M-rated base game". These pull against each other:

1. **The base game must be complete without the DLC.** If the mechanic only makes sense with
   explicit scenes, the base game is a demo of the DLC. Reviewers will say so, and the M rating
   becomes hard to defend.
2. **Steam asks you to disclose all adult content in your builds, even content players can't
   reach [V].** So explicit assets can't hide in the base depot behind a flag. They have to be in a
   separate DLC depot that only owners download.
3. **New explicit content after launch has been sent down a separate, reviewed DLC path rather than
   accepted as a patch** (reported for an AO game in Sept 2025 [V]). Plan the explicit content as
   DLC drops from day one.
4. **Balance.** If the DLC changes the numbers, the simulation, the balance and every experiment
   have to run twice.

**Recommended approach: "one rules core, two presentation tiers"** *(accepted 2026-10-10)*. This
keeps both routes open.

- The mechanic lives entirely in the C++ rules core, in neutral terms: an **Allure** meter (0–10),
  a **Composure/Abandon** state, events such as `allure_threshold_crossed`, and cards that read
  them. The rules, numbers and win rates are identical with or without the DLC.
- The **base game** presents those events as complete M-rated content: portraits, flirt lines,
  costume changes, a suggestive scene card. You can understand, enjoy and master the mechanic
  without the DLC.
- The **AO DLC** is a presentation pack keyed to the same event IDs: explicit illustrations, scene
  variants and text variants, in its own depot. It adds no cards and no numbers.
- Every asset carries a tier tag in a content manifest: **T0** clean, **T1** suggestive (base),
  **T2** explicit (DLC only). A CI check fails the build if any T2 file is in the base depot.
- **Adult-by-design rules from day one.** Every character is clearly an adult, in design and in
  text. No school settings and no minor-coded traits. Consent is explicit in every scene. None of
  the themes on the card-network prohibited lists. This applies to the base game and the DLC.

**Open decision O1 (yours):** (a) presentation-only DLC, recommended above; (b) the DLC also adds
mechanics (extra Allure cards or events), which makes it worth more but splits balance; (c) a
single Adults-Only SKU, which is simpler but loses the M-rated base's store reach; (d) re-theme the
mechanic as non-sexual (romance or trust) and keep explicit content purely cosmetic. Prototype A in
week 3 is built so that (a), (b) and (d) are still possible.

**Further Steam constraints (added in v1.2):**

- **Early Access and "mature themes" [V].** Since about late August 2025, Valve has rejected Early
  Access submissions for games with "mature themes" ("unable to support the Early Access model of
  development for a game with mature themes"), with no published definition. Your release path
  (Early Access only if the demo does well) may therefore not be open to an M-rated base with a
  sexual mechanic, even with the explicit layer in a separate DLC. This is open item O9.
- **No links to adult patches on Steam surfaces [K].** Valve has not allowed official discussion
  or links to external adult patches on store pages, hubs or guides since 2017. That matters only
  if O1 ever moves to an off-Steam patch.
- **AO-flagged apps are geolocked in Germany and China [K].** One more reason to keep the base app
  M-rated and the AO material in DLC.

## 4. Month one, week by week

Week 1 starts on Monday 12 October 2026. Every gate is checked on the Sunday of its week.

### Week 1 (12–18 Oct): rules on paper, skeleton in code

| Owner | Deliverable |
| --- | --- |
| U | `game/docs/rules-v0.md`: turn structure, effect grammar (target, amount, condition, trigger), Allure meter and stance definitions |
| U | Two paper prototypes, 20 index cards each: **P-A Allure** (f) and **P-B Stance** (c). Five solo paper fights each |
| U | One page: content tiers T0/T1/T2 and the adult-by-design rules (§3) |
| U + P2 | Keep/wipe review of `game/` (Mon–Tue): list what stays (CMake, `.gdextension`, test and CI skeleton) and what goes (tower-defense scenes, sim, assets, levels); record it in `game/docs/decisions/KEEP-WIPE-001.md`, then do the wipe in one commit |
| P2 | Bump the Godot pin from 4.7.1 to 4.7.2: `.github/workflows/godot-game.yml` (download URL and binary name) and both of your local installs; `game/project.godot` already lists feature `4.7`, so it needs no change |
| P2 | Rebuilt `game/` Godot 4.7.2 project on the kept skeleton; `rules_core` builds; one ctest and one GDScript smoke test pass |
| P2 | Update the existing `godot-game` CI job (Linux: CMake build, `ctest`, headless Godot smoke) to the new targets; its `game/**` path filters stay as they are. Add GUT for GDScript unit tests, gdtoolkit (`gdlint`, `gdformat`) and `godot --headless --check-only` on changed scripts |
| P2 | i18n from day one: every card and UI string goes through Godot's translation CSV keys, never hard-coded (retrofitting localization later is the expensive path [K]) |
| U | Krita installed and tablet mapped; Drawabox Lesson 0 and Lesson 1 started (art hour) |

**Gate G1.** Pass: both paper prototypes finish a fight with no rules arguments, `rules-v0.md` is
done, `KEEP-WIPE-001.md` is committed and applied, and CI is green on `game/` with Godot 4.7.2.
**On failure:** if one paper prototype is unplayable, fix its
three worst rules and play three more fights before moving on. If the skeleton isn't building by
Wednesday of week 2, drop the GDExtension for now and write the rules core as plain C++ with a CLI.
Godot can wait a week.

### Week 2 (19–25 Oct): rules core and simulation harness

| Owner | Deliverable |
| --- | --- |
| U | `rules_core` v0 in C++20: data-driven cards (JSON), seeded RNG (one PRNG stream per subsystem), a pure `step(state, action)` API, full replay log |
| U | `rp_sim` headless CLI: `--seed --games --policy`; random and greedy policies; JSONL results |
| P2 | Godot grey-box fight scene: hand, energy, enemy intent, play and end turn, all through the GDExtension |
| P2 | Card JSON schema plus a validator in CI (unknown effect = fail) |
| U | Art hour: finish Drawabox Lesson 1 exercises on paper |

**Gate G2.** Pass: `rp_sim` runs **≥1,000 complete games/min on one CPU core** (stretch: 1,000
games per second, the swarm's target for a heuristic bot [K]).
The same seed gives byte-identical replay logs in three runs on two machines. One digital fight is
playable start to finish. **On failure:** under 1,000 games/min, profile before optimising; the
usual causes are allocation per step or JSON parsed on every game. If the logs aren't
deterministic, stop feature work until they are. Every later experiment depends on it.

### Week 3 (26 Oct–1 Nov): both prototypes digital, first experiment

| Owner | Deliverable |
| --- | --- |
| U | P-A Allure in `rules_core`: meter, 8 Allure cards, threshold events, T1 placeholder presentation |
| P2 | P-B Stance: two-faced cards, stance flip, readable stance UI (both faces visible without hover) |
| P2 | Telemetry: versioned JSONL events (`run_start`, `card_played`, `meter_changed`, `fight_end`) written locally |
| U | **EXP-001** run and written up (§6) |
| U | 20–30 AI concept references for character 1, logged in the AI asset register (§7) |

**Gate G3.** Pass: both prototypes play a 3-fight run digitally, telemetry files parse, and
EXP-001 is logged with a result. **On failure:** if P-A's meter is decorative (EXP-001 fails),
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
| 1 | Month 1 | (f) Allure meter · (c) stance-weaving | The most compatible with (f); one character |
| 2 | Month 2 | (g) budgeted route-planning map · (b) optimisation-puzzle encounters + counterfactual ledger | Both use your optimisation research; the map is on the map layer, so it combines with any combat hook |
| 3 | Month 3 | (d) visible probability manipulation · (a) Forecast | Two information hooks, tested together for contrast |
| 4 | Month 4 | (e) lanes / party / two-character relay | Needs 2+ characters, which only matters for the first paid release |

(g) comes from the research file `docs/moon/research/Rogue Play Anime Roguelike Deckbuilder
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
naming living artists or copyrighted characters, and no style LoRAs trained on them. Every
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
| Discord | Adult content only in age-restricted channels; age-restricted servers are excluded from Discovery. **Later:** open a server at the vertical slice with an 18+ channel once DLC content exists |
| X | Adult media allowed if marked as sensitive; marked media may get less reach. Keep the main account SFW; consider a separate 18+ account at the DLC stage |

**Where to post SFW material [K]:** genre subs (r/roguelikes, r/deckbuildergames) rather than
dev-promotion subs, whose "supportive" wishlists convert poorly. Anime art travels on X, Bluesky
and Pixiv.

**Steam:** open the Steamworks partner account in month 2–3 (the $100 Steam Direct fee is
recoupable). Open the store page at the vertical slice, with an M-rated survey for the base game.
The DLC page comes later, with its own AO survey.

**Provisional wishlist targets [S]** (suggestions, not your decisions; review after the page has
been live for 6 weeks):

| Milestone | Suggested target |
| --- | --- |
| 6 weeks after the store page opens | 1,000 (shows that the hook and art read) |
| Before Next Fest with the demo | 5,000 |
| "The demo did well" (the gate for Early Access) | ≥10,000 wishlists **and** median demo playtime ≥45 min **and** ≥80% positive demo feedback |
| Below that | Skip EA; keep building towards a finished launch |

Benchmarks behind the funnel [K]: week-one sales run about 10–15% of launch wishlists; Next Fest
amplifies rather than creates demand (entrants under 1,000 wishlists gained a median of about 322;
demos live months before the fest earned about 2.5× the median); capsule click-through below 2% is
poor and 4% is the level most indies miss. The swarm's own gate numbers differ from mine; see O5.

## 9. Look-ahead

| Period | Goals |
| --- | --- |
| Month 2 | Hook pair 2. Run EXP-002 (seed checker). First MCTS bot. Steamworks account. Drawabox L2 and the 250-box challenge. Bot-checked content manifest with T0/T1/T2 tags |
| Month 3 | Hook pair 3. Review the excluded model licences (O4). Character 1 concept sheet locked from your own drawings plus references. First playtest with 5 strangers |
| Month 4 | Hook pair 4. `HOOK-FINAL.md`. Vertical-slice plan (1 character, ~25 cards, 1 act) |
| Months 5–8 | Vertical slice. Store page. Depot split rehearsed (base vs. DLC, T2 check in CI). Discord opens |
| Demo (~months 9–12 at this pace) | 1 character, 35–45 cards, 1 act; Next Fest; then the EA decision against §8's gate |

Calendar estimates assume 20–25 h/week and will move. Re-plan at the end of every month.

## 10. Tooling and monthly budget

| Item | Cost/month | Note |
| --- | --- | --- |
| Godot 4.7.2 (bumped from 4.7.1 in CI and locally), godot-cpp, CMake, Krita, Blender, ComfyUI | €0 | Pin the versions in `game/README.md` |
| GUT, gdtoolkit, godot-mcp (Coding-Solo, MIT) for agent access to the editor | €0 | Pin versions; one editor instance per bridge |
| DuckDB, Parquet, OR-Tools (CP-SAT), XGBoost/LightGBM, Godot RL Agents, ONNX Runtime | €0 | Research track; only when an experiment needs them |
| VRoid Studio (pose reference), krita-ai-diffusion (later, not month one) | €0 | References only until a shipping decision |
| Models: Illustrious XL v2.0, SDXL, FLUX.1 [schnell], Apache-2.0 Qwen-Image | €0 | All cleared for commercial use; licence version and URL in the asset register |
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
| (f) is controversial or confusing to testers | Low comfort ratings at G4 | Comfort question in every session; O1(d) as a fallback |
| The base game feels like a DLC demo | Testers ask "where's the rest?" | §3: complete T1 presentation, identical rules |
| Payment or platform pressure on adult content (itch.io 2025, card networks) | Policy changes | Keep everything SFW in public; DLC only on Steam; the mailing list as the owned channel |
| Not enough hours | Gates slip two weeks running | Cut to one prototype per pair; never cut the determinism check |
| Research track eats game time | Experiments with no decision attached | Every EXP ends with a decision; research takes ≤30% of U's hours |
| Art progress feels slow | Skipped practice days | Track sessions, not quality; weekly devlog page |
| Model licence changes (Illustrious and others) | A model's licence is revised again | O3 closed 2026-10-10 in favour of commercial use; the register records each licence version and URL, so affected outputs can be found and re-checked |
| The kept `game/` skeleton doesn't fit a card game | GDExtension friction in week 1 | Wipe more in `KEEP-WIPE-001.md`; G1 fallback: plain C++ CLI first |
| Steam refuses Early Access for a "mature themes" base game [V] | EA submission rejected | Settle O9 before the demo; plan a full launch as the default |
| No marketable hook ("another StS clone") [K] | ~314 deckbuilders shipped in 2026; median ~52 reviews | One-sentence hook test at every gate; make the ML features visible (O10) |
| Balance backlash in a public build (StS2 2026 pattern) [K] | Review score drops after a patch | Beta branch for balance changes; every patch run through EXP-003; publish the data |
| AI-art stigma in the anime community [K] | Accusations; filtered by players | Draw first, AI second; keep process files; disclose plainly |
| Burnout over a multi-year part-time project [K] | Missed gates plus low motivation | Planned pauses are allowed; scope cuts before crunch; fixed card budget per act |
| Mobile stores reject suggestive art [K] | Google Play bans sexually suggestive illustrated poses | Only matters after 1.0; see O14 |

## 12. Open items

- **O1.** AO-DLC shape: presentation-only (recommended), mechanics DLC, a single AO SKU, or
  re-theme (§3).
- **O2.** Is P2 confirmed, and from which date? Week 1 assumes P2 starts on 12 Oct.
- **O3. Closed 2026-10-10.** Illustrious XL: your licence review found that the most recent
  licence is the most permissive for commercial use and supersedes the older one used only during
  the v0.1 launch. Illustrious XL is allowed; log the exact licence version and URL in the register.
- **O4.** Review NoobAI-XL and FLUX.2 [dev] licences in month 3.
- **O5.** Wishlist and demo-success targets in §8 are my suggestions. Confirm or replace them;
  the swarm proposes 1,000 wishlists within 90 days of page plus demo, 5,000 as the floor after
  Next Fest, and ≥8,000 as the go for Early Access.
- **O6.** Is the daily art hour part of your 10–15 h/week or on top of it? This plan assumes on top.
- **O7. Closed.** The research file behind hook (g) was committed on 2026-10-10 (`7dc892b`).
- **O8.** Does the later mobile build reuse the M-rated base (cosmetic only, suggestive) unchanged,
  or need its own T0/T1 cut? Decide after 1.0.

New in v1.2 from the Kimi swarm review. Nothing below changes an accepted decision until you
answer:

- **O9.** Steam refuses Early Access for "mature themes" [V]. Keep EA as the demo-success option
  and test it with Valve early, make a full launch the default, or launch the M-rated base without
  the sexual mechanic in EA?
- **O10.** The swarm makes the ML features (simulator-balanced cards, post-run coach) the marketed
  hook. Keep them a research track, add them to the hook queue, or market them now as the hook
  beside (f)?
- **O11.** The swarm wants a strictly SFW base with adult content cosmetic-only and capped below
  AO. That conflicts with your M-rated base, mechanic-level adult content and AO DLC. Keep yours,
  or move towards the swarm's?
- **O12.** Localization: the swarm says zh-Hans, Korean and Japanese at launch (about $4–15k).
  English only until the demo, zh-Hans store page first, or all three at launch?
- **O13.** The swarm commissions capsule art and 2–5 hero characters (about $5–10k). Fits
  €100–500/month only over many months. Commission the capsule only, the capsule plus heroes, or
  nothing?
- **O14.** The swarm says no suggestive art on any mobile build (Google Play rules). Keep your
  mobile "cosmetic, suggestive" plan for review after 1.0, or switch to fully SFW mobile now?
- **O15.** Add Animagine XL 4.0 (CreativeML OpenRAIL++-M, commercial use allowed [V]) to the
  allowed models?
