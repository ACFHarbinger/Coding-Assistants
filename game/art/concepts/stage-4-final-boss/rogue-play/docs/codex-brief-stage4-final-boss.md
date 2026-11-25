# Codex handoff — Stage 4 Council, never beatable

**Updated 2026-11-24, following owner Afonso Fernandes's 23:11 Lisbon (WET) approval of ALL 21 Council defaults.** This is a box-only handoff, NOT an implementation order. Do not send, commit or implement this brief without a separate instruction. The pre-Council brief is retained as `codex-brief-stage4-final-boss.pre-council.md` for history only; its rejected cast and unselected policies are obsolete.

## 1. Authority, scope and designs

- Authoritative decision record: `final-boss-4-council-decisions.md` (items 1–21); design detail: `final-boss-4-council-brainstorm.md`.
- **Council is the final boss**, supporting one final encounter (A) and Ascension-sequenced composition (C). No random replacement of the Council by a rejected v1 direction.
- **Never beatable.** No HP victory, hidden victory or true-ending victory. Story reprieves are dialogue/cosmetics only.
- **Locked art:** original Codex v2 sheets `boss-sheets-v2-codex/v2-{sel,ign,aub,lep,gla}.png`. Repo copies verified at `3ab941f7` on `agent/art-lab`, under `game/art/concepts/stage-4-final-boss/codex/`. Do not assume main contains that commit. See `final-boss-4-locked.md` for hashes. **v3 is NOT used.** Preserve the originals, including known T1 borderlines; no automatic art fixes.
- **Cast:** Selene + Cassia, Ignivra, Aubade, Lepida, Glaciel. Cassia belongs to Selene's seat; she is not a sixth founding seat.
- **Guest art planned, not generated/locked:** Khamsin, Myrrhine, Sesha, Fortuna, Tigrine. Morphea next; Zephyra/Cantabile optional. No art generation is part of this implementation handoff.
- Council fiction is approved as **box lore only**. Do not apply lore-bible/run-structure wording edits without separate approval. Scarlett's client, retreat order and Guard employer mysteries are not resolved here; Sesha/Anointed Hand tie is OFF.

## 2. Approved encounter configuration

Numbers explicitly marked [H] are adopted prototype baselines, still to tune, not claims of tested balance.

| Policy | Approved default |
|---|---|
| Composition | A0–3: 3 seats. A4–7: locked 5. A8+: 5 + 1 guest |
| Founding order | Lepida → Ignivra → Glaciel → Selene → Aubade; Aubade always last |
| R3 subsets | A0–1 Lepida/Selene/Aubade; A2–3 Ignivra/Glaciel/Aubade |
| Guest order | Seeded insertion into slot 2 or 4, published on the Council board |
| Seat exits | Resolve depletion OR signature condition unseats her; never enemy-defeat victory |
| Timeout | After 5 seat rounds [H] she Holds as a weakened extra body and the next enters |
| Between seats | Carry HP/deck/hand/exhaust/statuses/Allure/Strain; no heal. Empty published "Takes her Seat" opening step |
| Finale | All seats return; 3 speaking seats per round [H], others present with auras. 4 shared host slots [H] |
| Topples | At 0 finale Resolve a seat leaves speaking rotation for 2 rounds, then re-seats with +25% Resolve [H] |
| Brace | One per seat in solo-phase play, then one Council Brace for the finale; no refresh from a Hold/topple |
| Terminal | Finale round 8 [H] Dawn Verdict; global round-30 hard cap [H] from encounter start |
| Concede | From global round 3 [H], score retained; consumes daily ranked attempt |

The Council deadline replaces the old turn-15 fixture. The longer encounter is explicitly approved. Track global round, local seat round and finale round separately. Define exact boundary/trigger ordering in tests before implementation; no decrement from a card play or individual character action.

### State machine and carried state

Proposed state labels, not existing schema claims: `seat_trial` → next `seat_trial` (prior seat unseated or Holding) → `unison` → terminal `held`.

- Approved finale trigger: **all seats unseated**. A timed-out seat that Holds is NOT an unseat. Do not quietly award an unseat on timeout; the no-finale-at-cap path remains possible. If the owner wants guaranteed finale entry, seek a separate ruling.
- Keep Holding seats targetable so they can later be unseated, but determine their body/action cap explicitly (see §8). No silent violations of the approved 3-speaker finale policy.
- Speed reduces returned Resolve; use the brainstorm's placeholder return formula only with a defined clamp and round index.
- Seat Scars (persistent pressure) and one-shot Trophies carry into the finale; read the seat table in brainstorm §2.4. Award each once. Founding signature mechanics are design targets, not evidence their supporting engine features exist.
- First Founding implementation has **no summons**. Lepida's swarm may be domain/VFX or a non-body meter; if implemented as spawned bodies it requires the same summon prerequisites as guests.

## 3. Terminal safety, rewards and persistence

**Introduce/extend typed `held`**, separately from ordinary `win`, `loss` and simulation timeout. Every Council termination—party down, concession or deadline—is `held` with its reason. Reaching zero Resolve on the last active body cannot call generic enemy-victory logic. Terminal policy must withstand execute, DOT, reflection, counters, simultaneous death, infinite action loops and immunity. Do not rely on Attack 999 or a large HP pool. No mechanics may survive the declared terminal.

- No actions/events/score mutations after terminal; settlement is immutable and idempotent.
- `event:stage4_first_defeat` fires once on first held result, even early party down.
- Membership flags: `tfb_seat:<id>`, `tfb_unison`, `tfb_story:<beat>`. Numeric bests live in a versioned profile extension, NOT unbounded `meta_unlocks` strings.
- **Seal policy approved:** one for unseating ≥ceil(seat_count/2), plus a one-time first-Unison Seal per Ascension band. These are independent exam rewards, never boss victories. Existing `ProfileState.wins` backs Seals; inspect migration/UI semantics rather than blindly incrementing a career-win counter.
- Reinforcement assists: one use per resident per encounter/run, not per seat. Louise redirects a Mark/Muster; exact target/substitution ordering is a fixture TODO. No personal lore tie invented.
- Story rewards: dialogue/cosmetic reprieves only. No rejected Aurelia card-sale/debt or Client identity mechanics.
- Scrip amounts and whether base Seal threshold rewards repeat on every qualifying run remain explicit economic parameters to settle; no invented payouts.
- Unlock timing (first stage-3 clear including A0 versus Hall L3) was NOT one of the 21 choices: remains unresolved. Do not gate score viewing and first encounter access as if they were the same decision.

## 4. Guest commanders and Muster prerequisites

Read `docs/design/characters/boss_4_brief.md` and `enemy_bible.md` again before implementation. The Guard is 1–4 PRE-PLACED women, not a summon boss. Its command link remains a proposal; do not assume it is implemented.

Enemy-bible rule 10 prerequisites: fixtures for phases, Brace, stance table and link. Only then enable guest summons, with approved grammar:

1. **Telegraph:** Muster visible as next step one turn ahead. Bodies arrive at enemy-turn end, act from the following turn.
2. **Indices:** 3 fixed host slots per commander [H], lowest free first. Full slots convert Muster to that commander's authored Rally, never overflow. Tigrine caps at 2. Finale uses 4 shared slots; define arbitration before enabling multi-commander queues.
3. **Climax:** skipped Muster is cancelled, not deferred. A Braced Muster resolves. Every living unbraced minion skips normally.

No already-published intent may be rewritten by a threshold or new arrival. Commanders: Khamsin (sand/mounds), Myrrhine (growing buds), Sesha (egg/serpent brood), Fortuna (Court Cards), Tigrine (great-cat pride). Names/visuals are planned, not locked. New statuses start as existing-lever prototypes. Fortuna's top-discard copy is A8+ only; never execute arbitrary player scripts as enemy card effects.

## 5. Score and leaderboards (approved direction, not an existing service)

Use brainstorm §2.6 as the approved [H] baseline: seat points + speed + condition + capped rout points + finale entry + capped effective Resolve damage with round multiplier + topples + survival + marks, scaled by Ascension/modifier. Integer/fixed-point arithmetic, explicit rounding, saturation and caps. No points for excess damage, post-terminal events or repeated rewards. Specify ambiguous coefficients before implementation, do not disguise them as approved exact numbers.

- Deterministic payload: seat order/results/rounds/condition flags, finale reached/rounds/topples, minion counts, score terms, total, termination reason, seed/daily ID, Ascension/party/modifiers and content versions.
- **Local first:** versioned per-profile bests and last 20 runs, keyed by Ascension, seat set and party model; Fortuna's Tally on Annex Exam Board. Online later, opt-in.
- **Steam later:** all-time by Ascension band; daily shared seed and first attempt ranked; weekly; friends; modded/debug separate unranked. Solo/co-op/party model separate. No live uploads now.
- Store score/breakdown, seats/order/finale/termination, run setup/deck/artifacts, build/content/rules versions, input replay/hash, duration/date; Steam display name as public identity. No art/scene content.
- Online trust: verifier re-simulates from trusted setup, computes score itself, pins versions and verifies first-attempt eligibility. Client hashes/signatures alone do NOT prove honest play. Offline logs queue for verification, not automatic ranked trust. Seed/account/start authority for daily attempts must be specified before claiming anti-cheat completeness.
- Brainstorm §2.8 also lists a minimum real time per round. **Recommendation for owner review (not a decision):** treat it as an abuse signal only, not as validity proof, because it can penalise fast legitimate play. Deterministic legality and impossible-score caps are the validity checks.
- Archive boards after balance versions; never compare incompatible content hashes. Bots/EXP-002 never submit. Top entries replay-verified; flagged entries reviewable.

## 6. EXP-002 and acceptance tests

Explicit `unwinnable_by_design:true` + validated Council terminal policy, restricted to authorized Stage 4 content. Report excluded encounters/counts separately. Stages 1–3 reachability remains in the ordinary denominator; don't relabel ordinary failures or simulation timeouts.

Tests required when implementation is authorized:
1. Legacy win/loss and prototype runs unchanged, or version replay changes explicitly.
2. Never-win property under zero Resolve, executes, overflow, simultaneous deaths, poison, reflection, immunity and action loops; terminal takes precedence over generic victory.
3. Boundary clocks at seat 5, finale 8, global 30, and concede 3; no extra action after terminal. Global cap preempts an incomplete Council.
4. Holds are not unseats; all-unseated trigger, simultaneous unseats, entry-step publication and late Hold unseat tested.
5. Seeded guest placement deterministic; R3/R5/R6 boundary tiers; Cassia counted correctly; no missing IDs or overlapping bands.
6. Brace tokens conserved (not reset by transition/topple). Climax/Muster skip and priority fixtures.
7. Minion indices/caps/rout/mounds/buds/target rules, full-slot Rally and finale arbitration (only once summons enabled).
8. Score term caps, fixed-point rounding, no overkill/farming/first-mark career bias; replay yields identical total.
9. Seal threshold ceil rounding and first-Unison one-time reward; resume/duplicate settlement cannot duplicate flags/currency.
10. Score-spread experiment: per-seat unseat rates, nondegenerate finale reach, no one dominant strategy, zero survival beyond deadline. Targets/sample sizes remain config hypotheses.
11. Single fight_end/run_end, held UI never victory, correct Annex return, migration compatibility.
12. Local record isolation and content-version keys; later online replay tamper/restart/daily-eligibility/offline/modded checks without enabling real submissions in tests.

## 7. Patch map: existing paths found, then proposed additions

**These existing files/directories were confirmed read-only. Reopen them before edits; ownership and layout may change.** Only touch what is necessary:

| Existing path | Expected responsibility to inspect |
|---|---|
| `game/src/cpp/rules_core/rules_state.hpp`, `rules_state.cpp` | authoritative state/outcomes, transition ordering and serialization |
| `game/src/cpp/rules_core/encounter.hpp`, `encounter.cpp` | parse/validate Stage 4 metadata and terminal policy |
| `game/src/cpp/rules_core/run.hpp`, `run.cpp` | run routing and held termination; preserve old prototype runs |
| `game/src/cpp/rules_core/profile.hpp`, `profile.cpp` | idempotent first-defeat flag / versioned extension only if separately approved |
| `game/src/cpp/rules_core/hub.hpp`, `hub.cpp` | config parsing/unlock/reward policies; inspect rather than duplicate |
| `game/src/cpp/rp_sim/sim.hpp`, `sim.cpp`, `main.cpp` | result string currently win/loss/timeout, beam search and reports; held is not public win |
| `game/data/hub/ascension.json`, `capped_power.json`, `annex_wings.json` | existing ladder/hub interfaces; preserve existing values and caps |
| `game/data/runs/stage_1_run.json`, `p_a_run.json`, `p_b_run.json` | regression baselines; do not silently append final encounter |
| `game/data/map/act_1_map.json` | UI prototype map, not a Stage 4 production map |
| `game/tools/experiments/run_exp002.sh`, `check_game_jsonl.py` | seed-check/report validation and outcome denominators |
| `game/tools/telemetry/check_telemetry.py` | existing outcome validation |
| `game/scripts/telemetry/telemetry_log.gd` | currently terminal detection explicitly win OR loss; extend once, no repeated event |
| `game/docs/telemetry-v1.md`, `docs/telemetry.md` | actual transport contract can document held, distinct from canon edits |
| `game/docs/experiments/EXP-002.md`, `game/docs/sim-games.md` | report the explicit exemption, not rewrite the old target |
| `game/test/native/{rules_core_test,run_test,profile_test,hub_test,rp_sim_test,validator_test}.cpp` | native regression and new fixtures |
| `game/test/native/CMakeLists.txt` | only if adding a new native test target |
| `game/test/tools/{test_run_exp002,test_check_game_jsonl}.py` | Python experiment regressions |
| `game/test/fight_outcome_smoke.gd`, `game/test/telemetry_smoke.gd`, `game/test/annex_camp_smoke.gd` | held/UI/telemetry/camp integration |

**Proposed new paths, subject to current repo layout:**
- `game/data/hub/stage_4.json` for mode/unlock/reward/deadline config.
- `game/data/encounters/stage_4/council.json` plus seat/guest definitions using current schema conventions (proposed, not existing paths). The rejected v1 cast is not the production roster.
- Small native fixture(s) under `game/test/native/fixtures/`.
- A score-spread report/check under `game/tools/experiments/`, with a short experiment doc. Discover current experiment numbering before assigning one.

There is no complete Stage 4 encounter, map or run-end implementation on the read snapshot. Inspect bridge/UI consumers by searching outcome comparisons; they were not exhaustively mapped here. Do not invent paths for them or scatter hardcoded IDs.


## 8. Explicit remaining implementation decisions

These do not reopen the 21 defaults; they prevent silent invention at their boundaries:
- Entry/unseat/old published-step priority; accumulated Holding-seat count and action budget before the finale (1–4 is only a guideline).
- Signature thresholds and fallback if HOOK-001 or party support is absent; 2-vs-4 party model, Mark redirection specifics.
- Precise fixed-point score coefficients, per-round damage cap, repeat marks vs career-first marks, normalization by seat count/party/seed; per-seed board partitioning.
- Summon arbitration with several commanders, rout counting vs farming, one-round terrain expiry, exact Rally values.
- Runtime unlock timing, Scrip payout, base Seal repeat policy and schema migration.
- Online authority/service implementation and daily restart/offline trust; Steam alone does not provide custom replay verification hosting.

## 9. Working rules / delivery

Read current repo `AGENTS.md` and coordination bus before any later authorized work. Inspect current checkout/dirty files and claim only the needed paths. No repo edits are authorized by this brief now. Do not send this brief anywhere.

For future authorized implementation: no push/merge/reset/rebase or others' changes; commits only if separately approved. Never touch `config/banned_tags.txt` or any filter/prompt/caption/screening file or hook. No GPU/ComfyUI, never ports/processes 8188/81617/1478740. No Downloads/Data or dataset writes, installs/downloads/services/generations without approval. Adult content only, T1 base; no explicit prose needed. Run only scoped lightweight tests. Report diff paths, actual test results, hypotheses and remaining decisions honestly. No canon edits or new art locks by implication.
