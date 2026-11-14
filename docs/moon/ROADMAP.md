# Project Rogue Play: month-one roadmap

Version 1.7. Owners: **U** (you, 10–15 h/week) and **P2** (second programmer, ≤10 h/week, start date TBD; O2). Weeks are sized for about 22 h of programming; the daily art hour is on top (O6).

Sources are in `docs/archive/moon/` (reports, research, and the Kimi swarm report `reports/roguelike_deckbuilder_plan.agent.final.md`). **[V]** = checked against public sources on 10 October 2026. **[K]** = Kimi swarm figure, not re-checked. **[S]** = my suggestion, not yet decided.

## 1. Decisions this plan builds on

| Topic | Decision |
| --- | --- |
| Game | Anime roguelike deckbuilder, Steam/PC. Mobile is ignored until after 1.0 |
| Engine | Godot **4.7.2**. GDScript client plus a C++ rules core via GDExtension, in `game/` |
| Scope | **36 characters (D9):** 8 full-arc core characters (two squads of 4) plus 28 templated, all shipping at launch, no Early Access. Vertical-slice floor: two characters. Local co-op targeted for the demo; online co-op is a stretch goal |
| Hooks | Start with **(f) adult content as a mechanic**. Try every hook eventually, two throwaway digital prototypes at a time |
| Adult content | Part of the base game's mechanics, explicit content included (§3) |
| AI art | Concept references only, for now (§7) |
| Art practice | About 1 h/day: Drawabox, then Proko, then anime style. Paper first, then Krita with a pen tablet. Little or no outside help |
| Budget | €100–500/month. Paid software is fine within that. No legal or tax planning here |
| Release | Demo first; Early Access only if the demo does well and EA-001 (§9) picks an EA route |
| ML | A research track: build the features, then A/B test and playtest them |

## 2. Decisions I made for you

D1, D3 and D5 are accepted; D2 was replaced at your request; D4's DLC split is superseded by §3.

- **D1. Second hook for month one: (c) the stance-weaving duelist.** Every card has two faces and the stance picks one, so it is exactly the "state that changes what cards do" (f) needs, and it can carry the Allure/Composure tension as a complete hook of its own (§3). It needs only one character, its art cost is low (one character, two states), and a binary state is easy to simulate. (a), (b) and (d) sit beside (f) rather than inside it, and (e) needs two characters, so they are queued (§5).
- **D2. Code layout: everything in `game/`.** The CI path filters (`game/**`) and CMake commands stay pointed at it. The old tower-defense contents may be wiped (they stay in git history), reusing the skeleton: `CMakeLists.txt`, the `.gdextension`, the smoke tests, the ctest targets. New C++ goes in `game/src/cpp/rules_core/`, the harness in `game/src/cpp/rp_sim/`. Throwaway prototypes go in `game/prototypes/pNN_*` and are deleted once their gate is decided.
- **D3. Deck size in month one: 20 cards per prototype:** 12 shared primitives (strike, block, draw, energy, one status) plus 8 hook cards, a 10-card starting deck, 3 enemies and 1 elite. About half a 35–45-card demo character: enough for two small archetypes and real reward choices over a 5–6-fight run, small enough for paper play and the solver.
- **D4. Base rating.** Superseded by §3.
- **D5. Communities in month one: a devlog plus a mailing list, both SFW.** Discord comes later (§8).
- **D6. Two characters early, and co-op on the roadmap.** (Record: `game/docs/decisions/ROSTER-COOP-001.md`; roster size superseded by D9.) A second character from the start keeps the rules, UI and data from being shaped around Charlotte, so character 2 gets **different core mechanics**; later characters may mix the first ones' mechanics. Co-op: party-ready code now, a hot-seat test with hook (e) in month 4, **local 2-player in the demo if achievable**, online co-op as a **stretch goal**. The card audit found about 36 cards missing for a two-character demo.
- **D7. One full stage in the demo; three bosses developed.** Three bosses are built so the three-stage loop can be tested in experiments; failures are dropped and kept only as placeholders. Bosses may own special mechanics. Enemies mix human and non-human themes, and every visual form factor is drafted before one is kept. Canon: [`docs/design/bibles/enemy_bible.md`](../design/bibles/enemy_bible.md).
- **D8. No clean cut of the game; T0 is an asset tag only.** The suggestive encounters are the hook, so mechanics, cards and enemies may depend on them. A clean version for mobile or stricter platforms is not planned: those stores would not take the game anyway, and hedging for a wider audience makes niche games appeal to nobody. **T0** tags assets with no adult content (UI, frames, system text, icons, store and marketing images), because Steam store assets and social media need safe images. Everything else, cards and enemies included, is at least **T1**.
- **D9. A 36-character roster.** (Record: `game/docs/decisions/ROSTER-36-001.md`.) 8 full-arc core characters in two squads of about 4 with deep interactions, plus 28 templated characters that offer new ways to play shared abilities and cards, with a few unique pieces and a much smaller design scope. Cards are shared to hold the card count down. Every character needs a locked concept image. No Early Access; all 36 ship at launch; a public demo is "perhaps". Pair relationship meters stay; the deep pair content is the 6 pairs inside each squad, the rest share bonds by tag or archetype [S]. **Open:** whether the demo is public, which characters are core, squad composition, and how a squad of 4 plays in a fight.

## 3. Adult content in the base game

There is one Steam/PC game: explicit content may affect gameplay, with no Adults-Only DLC, no mobile content cut and no second presentation to maintain. This supersedes D4, O1, O11 and O14.

- The mechanic lives in the C++ rules core in neutral terms: an **Allure** meter (0–10), a **Composure/Abandon** state, events such as `allure_threshold_crossed`, and cards that read them. Numbers live in `rules-v0.md`.
- Every asset carries a tier tag in a content manifest: **T0** neutral (D8), **T1** suggestive, **T2** explicit. A validator still rejects a T2 asset unless `depot` is `dlc`; it has not been updated.
- **Adult-by-design from day one:** characters are 18–60 with adult proportions, no school settings or minor-coded traits, explicit consent in every scene, and none of the themes on the card networks' prohibited lists.

**Steam constraints:**

- **Early Access and "mature themes" [V].** Since about late August 2025, Valve has rejected Early Access submissions for games with "mature themes", with no published definition. Decision task EA-001 (§9).
- **No links to adult patches on Steam surfaces [K]** since 2017. Matters only if distribution ever moves to an off-Steam patch.
- **AO-flagged apps are geolocked in Germany and China [K].**

## 4. Month one, week by week

Week 1 starts on Monday 12 October 2026. Every gate is checked on the Sunday of its week.

### Week 1 (12–18 Oct): rules on paper, skeleton in code

| Owner | Deliverable |
| --- | --- |
| U | `game/docs/rules-v0.md`: turn structure, effect grammar (target, amount, condition, trigger), Allure meter and stance definitions |
| U | Two paper prototypes, 20 index cards each: **P-A Allure** (f) and **P-B Stance** (c). Five solo paper fights each |
| U | One page: content tiers T0/T1/T2 and the adult-by-design rules (§3) |
| U (done, #27) | Keep/wipe review of `game/`, recorded in `game/docs/decisions/KEEP-WIPE-001.md`, then the wipe in one commit |
| U (CI pin done; local install open, #28) | Godot pin 4.7.1 → 4.7.2 in `.github/workflows/godot-game.yml` and U's local install (P2's install is in P2 onboarding) |
| U (done, #29) | Rebuilt `game/` Godot 4.7.2 project on the kept skeleton; `rules_core` builds; one ctest and one smoke pass |
| U (done except GUT, #28) | `godot-game` CI job on the new targets (CMake build, `ctest`, headless smoke), plus gdtoolkit and `godot --headless --check-only` on changed scripts. GUT is in P2 onboarding |
| U (done, #30) | i18n from day one: every card and UI string is a translation CSV key |
| U (#38) | **Playable P-A Allure:** the 20-card deck as validated card JSON; Allure meter and threshold events visible in the grey-box fight with T1 placeholder presentation |
| U (#38) | Win/lose state: victory when all enemies are down, defeat at 0 HP, result screen and restart; one headless smoke covering both outcomes |
| U | Krita installed and tablet mapped; Drawabox Lessons 0 and 1 started (art hour) |

**Gate G1.** Pass: both paper prototypes finish a fight with no rules arguments, `rules-v0.md` is done, `KEEP-WIPE-001.md` is committed and applied, CI is green on `game/` with Godot 4.7.2, and P-A is playable: one fight with the 20-card deck runs from the first turn to a win or loss, can be restarted, and shows the Allure meter. If P-A isn't playable by Sunday, that criterion alone carries to Wednesday 21 October without pushing week-2 work.
**CI fallback.** GitHub Actions jobs have failed in about 2 s with no runner since 10 October (cause unconfirmed, possibly billing). While that lasts, a gate can pass **provisionally** on a recorded local run of the `godot-game.yml` steps on Godot 4.7.2 (CMake build, `ctest`, card validator, `gdlint`/`gdformat`, `--check-only`, headless smokes), recorded in `game/docs/ci/LOCAL-RUN-G1.md` with commit, Godot version, machine and full output. It stays provisional until a green Actions run on that commit or later; a red remote run reopens it.
**On failure:** if a paper prototype is unplayable, fix its three worst rules and play three more fights. If the skeleton isn't building by Wednesday of week 2, drop the GDExtension and write the rules core as plain C++ with a CLI.

### Week 2 (19–25 Oct): rules core and simulation harness

| Owner | Deliverable |
| --- | --- |
| U | `rules_core` v0 in C++20: data-driven cards (JSON), one seeded PRNG stream per subsystem, a pure `step(state, action)` API, full replay log |
| U | `rp_sim` headless CLI: `--seed --games --policy`; random and greedy policies; JSONL results |
| U (done, #35) | Godot grey-box fight scene: hand, energy, enemy intent, play and end turn, all through the GDExtension |
| U (done, #36) | Card JSON schema plus a CI validator (unknown effect = fail) |
| U | Art hour: finish Drawabox Lesson 1 exercises on paper |

**Gate G2.** Pass: `rp_sim` runs **≥1,000 complete games/min on one CPU core** (stretch: 1,000 games/s [K]); the same seed gives byte-identical replay logs in three runs on two of U's machines; one digital fight is playable start to finish (met by #35).
Measured: P-A full deck 690,450–709,369 games/min (`game/docs/ci/G2-RP-25F.md`), P-B full deck 400,000–447,000 games/min (`game/docs/ci/G2-P-B.md`), 3-run determinism byte-identical; `just replay-check` checks replays. **Pending:** replay verification on a second physical machine (owner).
**On failure:** under 1,000 games/min, profile first; the usual causes are allocation per step or JSON parsed every game. If logs aren't deterministic, stop feature work until they are.
**Also at G2:** if P2's start date is still TBD, re-plan weeks 3–4 (below).

### P2 onboarding (start date TBD)

Everything P2 owned in weeks 1–2 is done by U except:

| Owner | Deliverable |
| --- | --- |
| P2 | Install Godot 4.7.2 locally, build `game/` (CMake, GDExtension) and run the smokes |
| P2 | Add GUT for GDScript unit tests and wire it into `godot-game.yml` |

Weeks 3–4 still list P2 for P-B, telemetry, playtester builds and cross-play, which don't fit in U's hours next to P-A and EXP-001. If the date is still TBD at G2, pick one: (a) U builds P-B and the builds, telemetry shrinks to what EXP-001 needs, and G3 slips a week; or (b) P-B waits for P2, G3/G4 run on P-A alone, and the playtest compares P-A with the paper P-B.

### Week 3 (26 Oct–1 Nov): both prototypes digital, first experiment

| Owner | Deliverable |
| --- | --- |
| U (done, #38, #43) | P-A Allure: the playable fight extended to a 3-fight run; `run_smoke.gd`, `docs/G3-EVIDENCE.md` |
| U (done, #39) | P-B Stance: two-faced cards, stance flip, stance UI showing both faces without hover; `p_b_run_smoke.gd` |
| U (done, #40) | Telemetry: versioned JSONL events (`run_start`, `card_played`, `meter_changed`, `fight_end`) written locally; opt-in toggle in `user://settings.cfg` (#45) |
| U (done, #41) | **EXP-001** run and written up (§6): pass (+6.33 pp win rate, 30.3% divergence) |
| U (logged, #42) | 20–30 AI concept references for character 1 in `game/art/ai-register.csv` (§7): 24 logged |

**Gate G3.** Pass: both prototypes play a 3-fight run digitally, telemetry files parse, and EXP-001 is logged with a result. All three pass locally (`docs/G3-EVIDENCE.md`); gate issue #43 stays open until the cross-machine replay check (#37). **On failure:** if EXP-001 fails, redesign the three weakest Allure cards and rerun before the playtest.

### Week 4 (2–8 Nov): playtests and the month-one decision

| Owner | Deliverable |
| --- | --- |
| U + P2 | Cross-play: each plays the other's prototype for 3 runs and writes notes |
| U | Playtest with 3–5 adult friends, both prototypes in counterbalanced order (protocol in §6) |
| P2 | Linux and Windows builds for playtesters; crash and telemetry collection |
| U | `game/docs/decisions/HOOK-001.md`: keep A, keep B, or fuse them (A's meter drives B's stance), plus the month-two pair |
| U | Art hour: Drawabox Lesson 2 started; first paper-to-Krita transfer (scan, trace, clean lines) |

**Gate G4 (month-one exit).** Pass, all of:

- At least one prototype scores **≥4/5 median on "I wanted another run"**.
- At least 3 of 5 testers can explain the hook in one sentence without help.
- EXP-001 passes for any prototype that keeps (f).
- No tester finds the adult framing confusing or off-putting enough to stop playing. Record comfort ratings.

**On failure:** don't polish. Write down why in `HOOK-001.md`, pull the next pair (§5), and repeat weeks 3–4 on the existing core (about 2 weeks). If (f) fails twice in different forms, bring it to you before a third try.

### Month-one targets

| Target | Value |
| --- | --- |
| Rules core | Deterministic, data-driven, 20 cards × 2 prototypes, replayable from a seed |
| Harness | ≥1,000 games/min on one core; determinism across 2 machines |
| Experiments | EXP-001 done; EXP-002 designed |
| Playtests | 3–5 adults × 2 prototypes, results in the experiment log |
| Decision | `HOOK-001.md` written; month-two pair chosen |
| Art | About 25 h of practice; Drawabox L1 done; first Krita transfers |
| Spend | ≤ €500 |

## 5. Hook-testing pipeline

Each pair gets two throwaway prototypes on the shared `rules_core`. The first pair takes 4 weeks (it includes building the core); later pairs about 2–3. (f) stays the adult layer in every pair unless it fails G4 twice; each pair finds the gameplay hook that works best alongside it.

| Pair | When | Prototypes | Why this order |
| --- | --- | --- | --- |
| 1 | Month 1 | (f) Allure meter · (c) stance-weaving | Most compatible with (f); one playable character |
| 2 | Month 2 | (g) budgeted route-planning map · (b) optimisation-puzzle encounters + counterfactual ledger | Both use your optimisation research; the map layer combines with any combat hook |
| 3 | Month 3 | (d) visible probability manipulation · (a) Forecast | Two information hooks, for contrast |
| 4 | Month 4 | (e) lanes / party / two-character relay · (h) ML/optimisation as a hook | (e) needs 2+ characters and doubles as the hot-seat co-op test (D6). (h) needs EXP-002/003 and bot data |

(h) makes the research track player-facing: card numbers visibly tuned by evolutionary search over simulated runs, plus a post-run coach ("win probability peaked at 78% on floor 22"). It stacks on any combat hook; the A/B is coach on vs. off.

(g) comes from `docs/archive/moon/research/Rogue Play Anime Roguelike Deckbuilder Plan.md` (orienteering / prize-collecting routing). Winners can stack: one combat hook, one map hook, plus (f). After pair 4, lock the hook set in `HOOK-FINAL.md` before the vertical slice.

## 6. ML and optimisation research track

Owned by U. Every feature is an experiment first: a hypothesis, a bot measurement, then a human A/B test.

**Infrastructure:** `rp_sim` (G2), JSONL telemetry (week 3), and an experiment log at `game/docs/experiments/EXP-NNN.md` recording hypothesis, metric, seeds, commit, result and decision. Analyse JSONL in DuckDB/Parquet rather than building dashboards. A hosted dashboard (GameAnalytics free tier; official Godot SDK, MIT [V]) can come later, alongside the local raw log.

**Bots:** greedy and MCTS-lite policies scored on expected HP loss and deck tempo; throughput matters more than skill for balance statistics. Try RL (Godot RL Agents, MIT; ONNX Runtime) only if heuristic bots demonstrably miss a degenerate strategy.

**EXP-001: is the Allure meter a real decision?** A greedy bot that sees the meter vs. one that ignores it, over 10,000 seeded games. **Pass:** the meter-aware bot wins ≥5 pp more often and its card choices differ in ≥20% of decisions.

**EXP-002 (designed month one, run month two): seed checker.** Search (beam or MCTS over `step`) labels seeds unwinnable, trivial or interesting. Pass: under 2% unwinnable at the target difficulty.

**EXP-003 (month two or three): balance regression suite.** About 10,000 bot runs per build on a fixed seed grid; diff win-rate and HP-loss distributions against the previous build and flag any card whose pick-vs-skip win delta passes a threshold [K]. Pass: runs in CI in under 10 minutes and catches a deliberately broken card.

**Feature backlog (rough order):**

| Feature | Technique | First test |
| --- | --- | --- |
| Seed checker | Search over the deterministic core | EXP-002, offline |
| "What would have won" ledger | Counterfactual replay from the decision log | A/B: effect on replay intent |
| Synergy graph | Co-play statistics from bot and human logs; graph layout in the UI | A/B: deck-building time and archetype diversity |
| Run coach (opt-in) | Gradient-boosted trees (XGBoost/LightGBM) over deck, relics, floor, HP and gold, giving win probability per decision (published StS work: ~73% vs. a 61% baseline [K]); a post-run "eval bar" | A/B: new-player win rate and perceived pressure |
| Adaptive difficulty (visible, opt-in) | Bayesian skill estimate over runs, labelled in the UI | A/B: drop-off after losses |
| Balancing by optimisation | CMA-ES or Bayesian optimisation on card numbers towards target win rates; NSGA-II (fairness vs. excitement) or MAP-Elites for diverse viable designs | Bot win-rate spread across archetypes |
| Constraint-based rewards and shops | CP-SAT (OR-Tools) or ASP: energy-curve coverage, synergy prerequisites, no dead picks | Bot and human dead-pick rate |
| LLM text helpers (batch only) | Localization QA and post-run summary text; the LLM narrates model numbers, never judges balance | Human review of flagged strings |

**A/B and playtest protocol:**

- Write the hypothesis and metric before the session.
- Within-subject, counterbalanced order (half the testers play A first).
- 3 runs per condition, then a 5-question survey: fun, replay intent, clarity, comfort with the adult framing, and "explain the hook in one sentence".
- Telemetry stays on locally; collect the files after each session.
- The sample is tiny: report medians, show every data point, treat results as direction. Bots answer "is it broken?"; humans answer "is it fun?".
- Every assist is visible and can be switched off.

**Not worth it at this team size [K]:** generative models trained on our few hundred cards (use search plus the simulator), RL against the full engine, bought playtesting services, and LLMs as playtesters or balance judges.

## 7. Art and AI

**Practice, about 1 h/day:**

| Weeks | Paper | Digital (Krita + tablet) |
| --- | --- | --- |
| 1–16 | Drawabox L0–L2 plus the 250-box challenge; the 50% rule (half the time on free drawing) | Calibrate the tablet; trace and clean scanned pages; a 15–20-min gesture warm-up per session |
| 17–34 | Drawabox L3–L5 (organic forms), then Proko figure: gesture, mannequin, proportions | Redo one paper exercise per week digitally; gesture sessions in Krita (30 s, 1 min, 5 min); VRoid Studio poses as reference only |
| 35–60 | Proko anatomy; anime style: heads, eyes, hair, then costume | Paint over your own figure drawings; character 1 turnarounds |

Expect it to be slow [K]: Drawabox alone takes 5 months to 2 years, competent anime illustration about 700–800 h (12–24 months at 1 h/day), gesture 3+ months to click, and weeks 2–6 are the usual quitting window. Keep a practice log (date, minutes, sub-skill, self-score) and file a baseline drawing to compare at month 6. A vision model may critique a finished page against a fixed rubric (construction, proportion, line quality, value), never draw. Post a weekly practice page to the devlog.

**AI concept references (now):** ComfyUI, one job per GPU (NVLink doesn't pool VRAM for one diffusion model; use the second GPU for parallel batches). Allowed models, each pinned by version and file hash in the register:

| Model | Licence | Note |
| --- | --- | --- |
| Illustrious XL **v2.0** (HF `OnomaAIResearch/Illustrious-XL-v2.0`) | Latest Illustrious licence, permissive for commercial use | Allowed (O3). Record the exact licence version and URL in the register |
| Animagine XL 4.0 (HF `cagliostrolab/animagine-xl-4.0`) | CreativeML OpenRAIL++-M [V] | Allowed (O15). Use-based restrictions only |
| SDXL base 1.0 | CreativeML OpenRAIL++-M | Use-based restrictions only |
| FLUX.1 [schnell] | Apache-2.0 | |
| Qwen-Image (Apache-2.0 releases only) | Apache-2.0 | Check each release's card |

Excluded: **NoobAI-XL** (licence bans commercial use of outputs) and **FLUX.2 [dev]** (non-commercial). Review both in month 3 (O4).

**Draw first, AI second [K]:** AI never draws what you are learning to draw. If AI-assisted assets ever ship (not now), the pipeline is your thumbnail and line art, then AI colour on your lines (krita-ai-diffusion with ControlNet line-art), then your overpaint, keeping the layered files as provenance. Purely AI-generated images can't be copyrighted in the US.

**Rules:** generated images are references and don't ship in month one. Anime LoRAs, including ones trained on adult art, are allowed, because base models lack adult anatomy. A LoRA whose training tags hit the minor-coded deny list in `game/tools/art/comfyui/models.lock.json` is never used; `run_batch.py` checks the file's own metadata. A LoRA with no known licence is for prototype images only, and every image made with it carries `production_blocker` in the asset manifest. Every reference goes in `game/art/ai-register.csv` (file, model, version, seed, prompt, date, use).

**Steam AI disclosure [V]:** Valve's Content Survey covers AI-generated content that ships (art, sound, text, marketing); coding assistants are out of scope. Live-generated adult sexual content is not allowed. If generated pixels, or a close trace of them, reach the build or store page, disclose it.

## 8. Community, store page and wishlists

**Month one: a devlog plus a mailing list, both SFW.**

- **Devlog:** a static site (e.g. GitHub Pages) or itch.io posts, weekly: rules, simulation charts, the art practice page. The ML angle is a story nobody else in the genre tells.
- **Mailing list:** Buttondown or MailerLite free tier, sign-up on every post. Email is the one channel no platform can deindex.

Platform rules (re-check before posting adult material):

| Platform | Rules |
| --- | --- |
| itch.io | Paid adult NSFW pages are deindexed from browse and search (Aug 2026 [V]); free NSFW pages are indexed with warnings. Free SFW builds and devlogs only |
| Reddit | NSFW posts need NSFW tags, in subreddits that allow them; most dev subs are SFW-only |
| Discord | Adult content only in age-restricted channels, and age-restricted servers are excluded from Discovery. Open a server at the vertical slice with an 18+ channel |
| X | Adult media allowed if marked sensitive, which may cut reach. Main account SFW; a separate 18+ account for adult art |

**Where to post SFW material [K]:** genre subs (r/roguelikes, r/deckbuildergames), not dev-promotion subs, whose wishlists convert poorly. Anime art travels on X, Bluesky and Pixiv.

**Steam:** open the Steamworks partner account in month 2–3 ($100 Steam Direct fee, recoupable); open the store page at the vertical slice.

**Wishlist gates (O5):**

| Gate | Target | On a miss |
| --- | --- | --- |
| Hook test | 1,000 within 90 days of the store page plus the demo | Fix the capsule and page before any spend |
| After Next Fest | 5,000 floor | Don't launch; re-run the demo and creator cycle |
| Launch go/no-go | ≥8,000 go; 5,000–8,000 hold 1–2 months; <5,000 no-go | Hold the date rather than launch low |

Benchmarks [K]: week-one sales are about 10–15% of launch wishlists; Next Fest amplifies rather than creates demand (entrants under 1,000 wishlists gained a median of about 322; demos live months before the fest earned about 2.5× the median); capsule click-through below 2% is poor, 4% is what most indies miss.

**Commissioned art (O13):** commission nothing at first. Evaluate your own capsule and character art when the store page opens and again before Next Fest. Pass: capsule click-through ≥2% after about 4 weeks of traffic (Steamworks traffic report, A/B where possible), and playtesters rate the art ≥3.5/5 with fewer than a third calling it the weakest part. On a fail, commission the capsule only (about €100–350); if heroes still fail, 2–5 hero pieces (€100–500+ each, spread within the €500 cap).

## 9. Look-ahead

| Period | Goals |
| --- | --- |
| Month 2 | Hook pair 2. EXP-002. First MCTS bot. Steamworks account. Drawabox L2 and the 250-box challenge. Bot-checked content manifest with T0/T1/T2 tags. Character 2 brief and paper card list; `RulesState` gets a per-player struct and cards a `character` field (D6) |
| Month 3 | Hook pair 3. Review excluded model licences (O4). Character 1 concept sheet locked from your drawings plus references; character 2 concept draft. First playtest with 5 strangers |
| Month 4 | Hook pair 4. `HOOK-FINAL.md`. Vertical-slice plan (**2 characters**, ~25 cards each, 1 stage). Record hours spent on character 2. Co-op rules on paper and a hot-seat test of hook (e) in `rp_sim` (D6) |
| Months 5–8 | Vertical slice with 2 characters. Local 2-player co-op if the month-4 test passed. Store page. Discord opens |
| Months 5–8, localization | Add a glossary (card names, keywords, statuses per language), pseudo-localization for overflow, CJK fonts (Noto CJK, OFL), and an MT pipeline on commercially licensed open-weight models on local GPUs. Review: LLM batch QA (§6), then a human pass where needed |
| Demo (~months 9–12) | **2–3 characters**, 35–45 cards each, **1 full stage with its boss, 3 bosses developed (D7)**, **English only**; Next Fest; then EA-001 against §8's gates |
| Launch | All 36 characters (D9). Simplified Chinese, Korean and Japanese (MT plus review; paid review only for flagged strings). Online co-op is decided after the demo, because it needs netcode and its own QA |

**EA-001: Early Access vs. full launch (O9).** Compare (b) a full launch by default with (c) an EA build without the sexual mechanic. Criteria: current Valve EA practice for mature-themes games (public reports; a Steamworks support question is an input, not the plan); whether the game without the mechanic is still complete and fun (playtest it); the cost of maintaining that variant; the EA vs. 1.0 revenue pattern (the median 1.0 month earns about 40% of the EA month [K]); and content-survey implications. Decide before the store page opens; confirm at the demo. D9 currently says no Early Access.

Calendar estimates assume 20–25 h/week. Re-plan at the end of every month.

## 10. Tooling and monthly budget

| Item | Cost/month | Note |
| --- | --- | --- |
| Godot 4.7.2, godot-cpp, CMake, Krita, Blender, ComfyUI | €0 | Pin the versions in `game/README.md` |
| GUT, gdtoolkit, godot-mcp (Coding-Solo, MIT) for agent access to the editor | €0 | Pin versions; one editor instance per bridge |
| DuckDB, Parquet, OR-Tools (CP-SAT), XGBoost/LightGBM, Godot RL Agents, ONNX Runtime | €0 | Only when an experiment needs them |
| VRoid Studio (pose reference), krita-ai-diffusion (later) | €0 | References only until a shipping decision |
| Models (§7) | €0 | Licence version and URL in the asset register |
| AI coding assistants for U and P2 | €40–80 | The biggest lever at this team size. Spec-first: you write the spec and tests, the agent implements, you review every diff. Measure cycle time monthly [K] |
| Proko premium (from about month 5) | €0–25 | Drawabox is free |
| Domain plus a mailing-list free tier | €1–5 | |
| Steam Direct fee (once, month 2–3) | about €95 once | Recoupable |
| Optional: Aseprite or Clip Studio Paint | €0–10 | Only if Krita gets in the way |
| Electricity for GPU batches | €10–30 | |
| **Total** | **≈ €60–150** typical, ≤ €500 cap | Headroom for playtest gift cards or one paid course |

## 11. Risks

| Risk | Signal | Mitigation |
| --- | --- | --- |
| (f) is controversial or confusing to testers | Low comfort ratings at G4 | Comfort question in every session |
| Adult mechanics feel bolted on | Testers describe an optional coat on a normal deckbuilder | §3: explicit content may affect play |
| Payment or platform pressure on adult content (itch.io 2025, card networks) | Policy changes | Store and social images stay T0; the mailing list is the owned channel |
| Not enough hours | Gates slip two weeks running | Cut to one prototype per pair; never cut the determinism check |
| Research track eats game time | Experiments with no decision attached | Every EXP ends with a decision; research ≤30% of U's hours |
| Art progress feels slow | Skipped practice days | Track sessions, not quality; weekly devlog page; O13 decides any commissions |
| Model licence changes | A licence is revised again | The register records each licence version and URL, so affected outputs can be re-checked |
| The kept `game/` skeleton doesn't fit a card game | GDExtension friction | Wipe more (`KEEP-WIPE-001.md`); fallback: plain C++ CLI first |
| Steam refuses Early Access for a "mature themes" game [V] | EA submission rejected | EA-001 decides before the store page opens |
| No marketable hook ("another StS clone") [K] | ~314 deckbuilders shipped in 2026; median ~52 reviews | One-sentence hook test at every gate; test the ML features as hook (h) |
| Balance backlash in a public build (StS2 2026 pattern) [K] | Review score drops after a patch | Beta branch for balance changes; every patch through EXP-003; publish the data |
| AI-art stigma in the anime community [K] | Accusations; filtered by players | Draw first, AI second; keep process files; disclose plainly |
| Burnout over a multi-year part-time project [K] | Missed gates plus low motivation | Planned pauses; scope cuts before crunch; fixed card budget per act |

## 12. Open items

Open:

- **O2.** Set P2's start date (#48).
- **O4.** Review NoobAI-XL and FLUX.2 [dev] licences in month 3.
- **O6.** Is the daily art hour part of your 10–15 h/week or on top? This plan assumes on top.

Closed: **O1, O11, O14** superseded by §3 (issues #50 and #53 not edited). **O3** Illustrious XL allowed (§7). **O5** wishlist gates adopted (§8). **O7** hook (g) research committed. **O8** no clean cut (D8). **O9** became EA-001 (§9). **O10** ML is hook (h) and a research track. **O12** English-only demo; zh-Hans, Korean and Japanese at launch. **O13** commissioning evaluation (§8). **O15** Animagine XL 4.0 allowed. **O16** character 2 is Scarlett with different mechanics (Invitation/Quiet/Heart, [`character_2_brief.md`](../design/characters/character_2_brief.md) §4); co-op per D6.
