Status: research, guidelines not rules. Nothing here is decided.

# Transferable Lessons from `vendor/spire-codex` (Slay the Spire 2)

- **Author:** `Gemini-A (Fernandes's)` (`gemini-1`, branch `agent/gemini`)
- **Date:** 2026-11-24
- **Source inspected (read-only):** `vendor/spire-codex` (`ptrlrd/spire-codex` @ `3092ab68`) — parsers, schemas, mechanics notes, and analytics scripts only (zero images, audio, or Spine assets inspected or used).

---

## Executive Summary

- **What `vendor/spire-codex` is:** A PolyForm-Noncommercial reverse-engineering pipeline and community analytics stack around Slay the Spire 2 (Godot 4 front-end + C#/.NET 8 rules DLL), shipping 32 Python parsers, JSON schemas, and a DuckDB analytics lake—not the game's source code. Every claim about StS2's runtime below is **inference**.
- **Where Rogue Play is already ahead:** Keeping rules data-first in JSON inside a pure, synchronous C++20 `rules_core` (`step` + `preview_step` + binary `ReplayLog` + `rp_sim` paired-seed causal ablations) avoids StS2's class-per-entity rigidity and beats observational analytics for card-power testing.
- **Biggest architectural gaps to close next:** (1) decouple reusable enemy definitions from encounters and parse the already-authored `turns` field in `encounter.cpp`; (2) replace hardcoded scalar status fields with a typed `(polarity, stack_mode, decay)` status registry and wire `game/data/relics/relics.json` into `rules_core` via unified synchronous hooks + `ValueProp` flags; (3) add card `type`/`rarity`/`tags`/`keywords`/delta-`upgrade` fields and separate character/shared pools; (4) domain-separate RNG substreams (`Map`, `Encounter`, `Reward`, `Shop`, `Event`, `Combat`, `Flavor`) and stamp a `MetaSnapshot` into replay/run headers so future meta-progression never breaks determinism; (5) log *offered vs. picked/skipped/removed* choices in `.run.json` / Telemetry v2 and adopt Wilson 95% CIs + floor-adjusted lift.
- **Handoff for Claude's meta-economy research:** Section 7 distills StS2's horizontal-only 57-epoch / 8-story timeline DAG, loss-friendly depth-weighted run score, 23 run-end badges, compact A0–A10 ladder, and the mandatory `MetaSnapshot` determinism boundary for C++20 replays.

---

## Top-10 Transferable Lessons

| # | Area | Lesson | Verdict | Effort | Rogue Play Files Touched |
| --- | --- | --- | --- | --- | --- |
| 1 | **Powers & Statuses (Q2)** | Replace hardcoded scalar status fields (`damage_mod`, `tick_amount`, `damage_percent`, `focus_next_attack`) with a unified `StatusDef`/`StatusInstance` registry (`polarity: Buff\|Debuff\|Neutral`, `stack_mode: Counter\|Duration\|Single`, `allow_negative`, `decay`). | **Adopt** | M | `game/src/cpp/rules_core/{catalog.hpp,rules_state.hpp,rules_state.cpp}`, `game/src/cpp/bridge/rules_core_bridge.cpp`, `game/docs/rules-v0.md` |
| 2 | **Cards & Pools (Q1, Q2)** | Add `card_type`, `rarity`, `tags`, unified `keywords`, `can_be_generated_in_combat`, and declarative delta `upgrade` patches to `CardDef`/`CardInstance`; move pool membership into separate character/shared pool JSONs (`CharacterDef`). | **Adopt** | M | `game/src/cpp/rules_core/{catalog.hpp,catalog.cpp,rules_state.hpp,rules_state.cpp}`, `game/tools/ci/{card_check.py,card_new.py}`, `game/data/{cards,relics}/`, new `game/data/{characters,pools}/` |
| 3 | **Turn Flow & Relics (Q2, Q4)** | Generalize `ResolutionBudget`'s bounded FIFO queue into a unified synchronous hook dispatcher (`Relics -> Player Statuses -> Hand/Card Mods -> Enemy Statuses`) with `ValueProp` flags (`Powered`/`Unpowered`, `Blockable`/`Unblockable`, source kind); wire the 12 UI-only relics in `relics.json` into `rules_core`. | **Adopt** | M–L | `game/src/cpp/rules_core/{catalog.hpp,rules_state.hpp,rules_state.cpp,run.hpp,run.cpp}`, `game/src/cpp/bridge/rules_core_bridge.cpp`, `game/data/relics/relics.json` |
| 4 | **Monsters & Intents (Q3)** | Split reusable enemy archetypes from encounter compositions (`enemy_id`), immediately parse the silently ignored `turns` field in `encounter.cpp`, and add an optional deterministic `move_graph` (`move`, `random_branch` with repeat policies, `conditional_branch`) alongside `intent_cycle`. | **Adapt** | M | `game/src/cpp/rules_core/{encounter.hpp,encounter.cpp,rules_state.hpp,rules_state.cpp}`, `game/data/encounters/**/*.json`, new `game/data/enemies/`, `game/scripts/ui/{enemy_card.gd,intent_glyphs.gd}` |
| 5 | **RNG & Determinism (Q6)** | Replace raw `rng.state()` stepping in `fight_seed` (which collides with `run_seed` on fight 0) with domain-tagged mixing per subsystem (`Map`, `Encounter`, `Reward`, `Shop`, `Event`, `Combat`, `Flavor`) and per co-op seat; fold `O->0`/`I->1` on user seed strings and record a composite provenance header (`MetaSnapshot`). | **Adopt** | S–M | `game/src/cpp/rules_core/{rng.hpp,rules_state.hpp,run.hpp,run.cpp}`, `game/scripts/telemetry/telemetry_log.gd`, `game/src/cpp/rp_sim/sim.hpp` |
| 6 | **Run History & Co-op (Q7, Q9)** | Add a schema-versioned `.run.json` summary alongside append-only NDJSON telemetry using a `players[]` multi-seat array from day one, deck-scoped card `instance_id`s, and per-node *offered + picked/skipped/used/removed* records (plus `fatal` vs. `abandoned`). | **Adopt** | M | `game/src/cpp/rules_core/{rules_state.hpp,run.hpp}`, `game/scripts/telemetry/telemetry_log.gd`, `game/tools/telemetry/check_telemetry.py`, `game/docs/telemetry-v1.md` |
| 7 | **Stages, Maps & Rests (Q5)** | Introduce `stage_def` JSONs (weak/normal/elite/boss pools, boss rotation, 8–12 node short-stage invariants), move map progression into C++ `rules_core` (keeping `rp-map@1` as the viewer contract), and model rest sites as prerequisite-filtered option lists with a free pre-menu story slot. | **Adapt** | M | new `game/data/stages/*.json`, `game/data/rest_options.json`, `game/src/cpp/rules_core/run.{hpp,cpp}`, `game/scripts/map/{map_data.gd,run_map.gd}` |
| 8 | **Balance Math & Diagnostics (Q9)** | Replace Wald normal CIs in `analyze_hook001.py` with exact 95% Wilson intervals + optional Bayesian shrinkage; once human playtests run, pair floor-adjusted survival lift and Bradley-Terry choice Elo against `card_impact.py` causal ablations to spot "trap" vs. "sleeper" cards. | **Adopt / Adapt** | S (Wilson) / M (lift+Elo) | new `game/tools/experiments/stats_math.py`, `game/tools/experiments/{analyze_hook001.py,diff_balance.py,diff_pick_skip.py}`, future `game/tools/telemetry/summarize_runs.py` |
| 9 | **Data Diffs & Localization (Q8)** | Add a stdlib git-ref recursive ID-keyed entity diff tool over `game/data/**` and a content-hash build manifest; migrate `strings.csv` from positional `%s`/`%d` to named placeholders (`{damage}`, `{count}`) + a structural placeholder/markup linter before adding a 2nd locale. | **Adopt / Adapt** | S–M | new `game/tools/data/diff_data.py`, `game/tools/assets/check_manifest_ids.py`, `game/i18n/strings.csv`, `game/tools/i18n/{check_card_strings.py,pseudo_loc.py}` |
| 10 | **Meta-Progression DAG (Q7)** | Adapt StS2's spoiler-safe narrative unlock DAG (`expands_timeline`) and zero-inflation tiered run-end badges for Rogue Play's pair relationship meters, side-quests, and compact duo-boss difficulty ladder—never allowing meta state to bypass `MetaSnapshot` in `rules_core`. | **Adapt** | M (post-slice) | `docs/design/{run_structure.md,game_design_document.md}`, handoff to `docs/planning/research/meta-economy/` |

---

## 1. Cards

### How StS2 does it (inferred from `vendor/spire-codex`)
- **Four-axis canonical constructor (`vendor/spire-codex/backend/app/parsers/card_parser.py#L87-L156,L238-L260`):** Each card class invokes a base constructor taking `(cost, CardType, CardRarity, TargetType)`. `CardType` separates active/passive/non-draftable buckets (7 values), `CardRarity` separates progression rarities from generated/status/curse/quest buckets, and `TargetType` includes solo and co-op targets (self, single/all/random enemy, any/all ally, untargeted). Variable or secondary resource costs live on properties (`HasEnergyCostX`, star cost flags) (`#L306-L309,L435-L449`).
- **Typed dynamic variables as single source of truth (`description_resolver.py#L361-L492`, `card_parser.py#L263-L314`):** Numbers live in named typed variable objects (`DamageVar`, `BlockVar`, `PowerVar<T>`, `EnergyVar`, `CardsVar`, calculated vars, plus modifier flags such as unblockable/unpowered). Localization templates pull directly from those named variables so combat math and displayed text never diverge.
- **Declarative delta upgrades (`card_parser.py#L315-L335,L593-L664`):** Upgrades apply deltas to existing variables (`UpgradeValueBy`), adjust cost, and add/remove keywords rather than duplicating card definitions; the same template re-renders with an upgraded flag.
- **Keywords vs. Tags vs. Pools (`card_parser.py#L28-L55,L175-L223,L336-L408,L520-L535`, `data/eng/keywords.json#L1-L37`, `enchantment_parser.py#L29-L88`):** Player-facing rules keywords (7 compact rules: exhaust, innate, ethereal, retain, unplayable, etc.) are separated from semantic `CardTag` hooks used by relics/enchantments, and pool membership lives in external per-character or shared pool registries with explicit `CanBeGeneratedInCombat` and multiplayer-only opt-out flags.

### How Rogue Play does it today
- **Pure JSON effect grammar (`game/src/cpp/rules_core/catalog.hpp#L187-L208`, `catalog.cpp#L445-L515`, `game/docs/rules-v0.md` §3):** Cards are declarative JSON files (`game/data/cards/{p_a,p_b}/*.json`) validated by `rp_validate_cards` and `game/tools/ci/card_check.py`, scaffolded by `game/tools/ci/card_new.py`. Two-faced stance cards (`faces.composure` / `faces.abandon`) are first-class in `CardDef`—cleaner than StS2's template-branching card-type swaps.
- **Gaps:** `CardDef` currently lacks `card_type`, `rarity`, `tags`, pool assignment, upgrade deltas, and co-op ally `TargetMode`s (`catalog.hpp#L51-L57,L198-L208`). Keywords are split awkwardly (`retain` is a boolean on `CardDef`/`CardInstance` while `exhaust` is an `EffectType::Exhaust` in `effects`, `rules_state.cpp#L737-L751`). Card descriptions in `game/i18n/strings.csv` hardcode numeric literals (`check_card_strings.py#L131-L155`), creating silent drift risk whenever balance numbers or modifiers change.

### Lessons
- **Adopt — First-class `card_type`, `rarity`, `tags`, unified `keywords`, `can_be_generated_in_combat`, and external pool files:** Gives draft rewards, relic/enchantment predicates, and multi-character rosters clean metadata without hardcoding a single `color` onto a card.
- **Adopt — Declarative `upgrade` delta blocks in JSON + `CardInstance.upgraded`:** Keep one JSON per card (supporting per-face upgrade deltas for two-faced cards) instead of duplicating files for `+` variants.
- **Adapt — Lightweight named placeholder binding in `strings.csv`:** Bind card descriptions to live `RulesCore` numbers (`{damage}`, `{block}`, `{allure}`) and validate placeholder names in `card_check.py` / `check_card_strings.py`, without adopting SmartFormat's full DSL.
- **Avoid — One compiled class per card:** Rogue Play's JSON grammar + `rp_validate_cards` is strictly superior for determinism, fast C++20 simulation, and rapid balance iteration.

---

## 2. Powers, Statuses, Relics, and Pools

### How StS2 does it (inferred from `vendor/spire-codex`)
- **Unified Power namespace (`vendor/spire-codex/backend/app/parsers/power_parser.py#L17,L93-L183`, `data/eng/powers.json#L1-L45`):** Buffs, debuffs, and passive card-Powers all live in one model family classified by three orthogonal properties: `PowerType` (`Buff`, `Debuff`, `None`), `PowerStackType` (`Counter`, `Single`, `None`), and `AllowNegative` (letting positive and negative stat deltas share one ID). Turn-end decay is an explicit hook (`AfterTurnEnd`, `mechanics_constants_parser.py#L172-L236`).
- **Stateful Relics with shop & pool metadata (`relic_parser.py#L61-L135,L205-L283`, `data/eng/relics.json#L1-L45`):** Relics carry rarity, pool, shop-eligibility (`IsAllowedInShops => false` prevents economy-breaking relics from spawning in shops), rarity-derived merchant price bands, and pickup initialization hooks (`AfterObtained`).
- **Parallel character vs. shared pools (`pool_parser.py#L13-L92`, `potion_parser.py#L50-L97`, `character_parser.py#L163-L258`):** Cards, relics, and potions all resolve pool ownership through parallel per-character and shared pool classes (composed with epoch unlock tables), while `CharacterDef` declares starting HP, gold, energy, deck, and starting relics.
- **Clean split between persistent vs. combat-scoped card modifiers (`enchantment_parser.py#L29-L164`, `keyword_parser.py#L184-L240`, `data/eng/{enchantments,afflictions}.json#L1-L45`):** Deck-persistent positive modifiers (`Enchantments`) are kept separate from turn/combat-only negative modifiers (`Afflictions`) so temporary combat hexes cannot corrupt the persistent deck.

### How Rogue Play does it today
- **Hardcoded scalar status fields (`game/src/cpp/rules_core/rules_state.hpp#L126-L147,L169-L182`, `rules_state.cpp#L479-L495`):** Player and enemy statuses are individual scalars (`damage_mod`, `tick_amount`/`tick`, `damage_percent` + `damage_percent_turns`, `focus_next_attack`, `pending_energy`, `skip_next_intent`, `brace`/`brace_spent`) emitted with magic integer IDs (`0/1/2/4`) in `EventKind::StatusApplied`. `rules_core` has no concept of `Buff` vs. `Debuff`.
- **UI-only relics (`game/data/relics/relics.json#L1-L89`, `game/scripts/ui/{relic_catalog,relic_strip}.gd`):** All 12 relics exist as HUD presentation metadata keyed by `"starting_runs"` with inline English text; `rules_core` has zero relic state or hooks yet (only a `TODO` at `rules_state.cpp#L1298`), even though the 12 defined relics already imply `OnCombatStart`, `OnTurnEnd`, `OnCombatEnd`, `OnCardPlayed` (counter), `OnStanceFlipped`, `OnClimax`, `OnDamageCalc`, and `BeforeStatusApplied` (debuff negation).

### Lessons
- **Adopt — Unified `StatusDef`/`StatusInstance` registry (`polarity`, `stack_mode`, `allow_negative`, `decay_timing`):** Eliminates magic `StatusApplied` codes and lets debuff-negation relics (`hex_ward`) inspect `polarity == Debuff` cleanly without special-case hacks.
- **Adopt — Character + shared pool registries, `CharacterDef`, `shop_allowed`, and i18n keys for relics:** Replace `"starting_runs"` on `relics.json` with character/shared pool JSONs and move relic titles/summaries into `game/i18n/strings.csv` (`relic.<id>`, `relic.<id>.text`).
- **Adapt — Data-driven `RelicInstance {id, counter, triggered}` in `rules_core`:** Reuse Rogue Play's `(trigger, condition, effect)` grammar for most relic triggers, dropping to built-in C++ handlers only for structural overrides (e.g., energy carry-over or debuff negation).
- **Adapt (post-slice) — Keep combat-scoped card hexes separate from deck-persistent card upgrades/mods on `CardInstance`.**
- **Avoid — Inheritance hierarchies for temporary stat modifiers (`Temporary<Stat>Power`):** Represent temporary buffs/debuffs with a generic `duration` / `revert_on_turn_end` field on `StatusInstance`.

---

## 3. Monsters and Intents

### How StS2 does it (inferred from `vendor/spire-codex`)
- **Explicit AI state machines (`vendor/spire-codex/backend/app/parsers/monster_parser.py#L179-L194,L424-L655,L770-L793`):** **Inference:** Monsters construct a `MonsterMoveStateMachine` graph from three primitives: (1) `MoveState` (move ID, execution callback, list of intent objects, deterministic `FollowUpState`, optional `MustPerformOnceBeforeTransitioning`); (2) `RandomBranchState` (weighted transitions with first-class repeat policies: `CannotRepeat`, `UseOnlyOnce`, `CanRepeatXTimes`); and (3) `ConditionalBranchState` (predicate routing on powers, slot, ally count, or phase flags).
- **Compound & multi-hit per-move intents (`monster_parser.py#L288-L366,L1045-L1083,L1310-L1356`, `data/eng/intents.json#L1-L86`):** Moves declare lists of typed intents (compound intents combine naturally, e.g., attack + defend), spanning 12 canonical intent types, with multi-hit counts tracked explicitly (and ascension-scalable).
- **Per-monster ascension overrides & innate passives (`monster_parser.py#L298-L395,L980-L1011,L1139-L1231`, `data/mechanics_pages/enemy-ascension-scaling.md#L8-L13`):** **Inference:** Instead of a single global multiplier, individual HP, damage, hit-count, block, and innate-power properties query named difficulty flags via `AscensionHelper`, and combat-start passives register inside `AfterAddedToRoom()`.
- **Monsters decoupled from Encounters (`encounter_parser.py#L10-L11,L69-L149`, `monster_parser.py#L58-L170`):** Encounter definitions hold `RoomType` (`Monster`/`Elite`/`Boss`), `IsWeak` (early-act pool flag), tags, and a roster of reusable monster IDs.

### How Rogue Play does it today
- **Anonymous inline enemies (`game/data/encounters/stage_1/*.json`, `game/src/cpp/rules_core/encounter.cpp#L116-L209`):** Encounters inline enemy stats without a reusable `enemy_id` and bake `player_hp` into every encounter file; `game/scripts/ui/enemy_card.gd#L7-L12,L93-L101` falls back to positional `DEFAULT_ENEMY_IDS`.
- **Linear cycle + bespoke boss booleans (`rules_state.cpp#L1018-L1028,L1094-L1159`):** Enemies loop `intent_cycle[turn % size]`, while boss mechanics (`brace`, `brace_spent`, `reflect_stance`) are hardcoded flags on `EnemyState` (and currently only populated in `rp_sim/exam.cpp`, not JSON).
- **Good compound/multi-hit UI foundation—plus a live bug found:** `rules_state.hpp#L112-L116`, `intent_glyphs.gd#L40-L79`, and `enemy_card.gd#L35-L75` already handle compound intent steps and `times` multi-hit cleanly. However, `IntentKind` only has 4 real kinds (`Attack`, `Block`, `Weak`, `Charge`), and `encounter.cpp` **silently ignores** the `"turns": 1` field already authored in `verdigris_sabreur.json#L13-L15` and `cord_bound_bailiff.json#L17-L19`, always applying hardcoded `kWeakTurns = 2` (`rules_state.cpp#L1043-L1049`).

### Lessons
- **Adopt — Decouple reusable enemy definitions (`game/data/enemies/*.json`) from encounters (`game/data/encounters/**/*.json`) and remove `player_hp` from encounter JSONs:** Directly unlocks 1–4 body fights, shared mobs, and duo-boss rotations (`docs/design/run_structure.md` §2, §8), and replaces positional fallback IDs in `enemy_card.gd`.
- **Adopt — Parse `turns` immediately in `encounter.cpp` and expand `IntentKind` (`Buff`, `Debuff` with explicit status ID + duration, `Special`):** Fixes the live `verdigris_sabreur` / `cord_bound_bailiff` duration bug and aligns C++ with icons `intent_glyphs.gd` already defines.
- **Adapt — Optional deterministic JSON `move_graph` alongside simple `intent_cycle`:** Keep `intent_cycle` as concise shorthand for teaching-spine mobs, and add an optional `move_graph` (`move`, `random_branch` using `combat_rng` + repeat policies, `conditional_branch` on `player_stance`/`allure_band`/`hp_below_pct`/`ally_count`/`climax_fired`) plus JSON-loaded `innate_passives` so `brace` and `reflect_stance` require zero bespoke C++ flags.
- **Adapt — Named difficulty flags + per-enemy JSON overrides** instead of global % multipliers so GDD §6 duo-boss swaps and targeted tuning coexist cleanly.
- **Avoid — Code-per-monster inheritance trees:** Keep all enemy definitions in deterministic JSON tested by `rp_sim`.

---

## 4. Action Queue and Turn Flow (**Inference**)

> **Epistemic boundary:** Because `vendor/spire-codex` contains no StS2 combat-loop source, every StS2 claim in this section is **inference** drawn from parser-observed method signatures and command call patterns.

### How StS2 appears to do it (**Inference**)
- **Async command facades (`await *Cmd.*`) (`monster_parser.py#L213-L290,L368-L399,L1142-L1185`, `relic_parser.py#L107`, `backend/tests/test_blitz_mode.py#L17`):** **Inference:** Rather than StS1's synchronous FIFO action queue, StS2 appears to execute combat operations via C# `async`/`await` `Task`-returning static command helpers (`PowerCmd.Apply<T>`, `DamageCmd.Attack(...).WithHitCount(...)`, `CreatureCmd.Heal`, `CardSelectCmd`), sequencing animations, triggers, and interactive mid-card choices directly on the async call stack.
- **Explicit `PlayerChoiceContext` guard (`monster_parser.py#L216-L221,L1185-L1190`, `test_blitz_mode.py#L17`):** **Inference:** Commands thread a `PlayerChoiceContext`, passing a `ThrowingPlayerChoiceContext` on non-interactive enemy/setup paths so automated hooks fail loudly if they ever attempt to prompt for blocking player input—an invariant that also protects co-op synchronization and deterministic replays.
- **Broadcast hooks + `ValueProp` modifier flags (`description_resolver.py#L366,L460`, `power_parser.py#L22`, `enchantment_parser.py#L112-L117`, `data/eng/afflictions.json#L1-L45`):** **Inference:** `*Cmd` operations broadcast `Before*`/`Modify*`/`After*` hooks across active powers, relics, enchantments, and afflictions, while `ValueProp` flags (`Unblockable`, `Unpowered`, `Move`) let ticks, HP loss, and non-card damage share one pipeline without falsely triggering attack/block stat modifiers.

### How Rogue Play does it today
- **Pure synchronous `step(state, action, log) -> next_state` (`game/src/cpp/rules_core/rules_state.hpp#L243`, `rules_state.cpp#L1340-L1364`):** Emits compact 13-byte binary `ReplayEvent` records (`#L1366-L1376`) that Godot animates *after* the step finishes, with transactional dry-run rollback on `PlayCard` (`#L949-L994`) and zero-mutation `preview_step` (`rules_core_bridge.hpp#L69`).
- **Bounded FIFO cascade queue (`rules_state.cpp#L14-L62,L374-L457,L804-L863`):** `ResolutionBudget` (`kResolutionQueueCap = 64`, `kMaxNestedResolutions = 16`, `EventKind::ResolutionLimited`) already drains `Trigger::OnThresholdCrossed` hand cascades safely—including preserving Allure = 10 during Climax cascades before resetting to `kClimaxAllure` (5).
- **Scaling gaps:** (1) `apply_zone_triggers` (`#L791-L802`) and `enqueue_threshold_effects` (`#L394-L421`) only scan `state.hand`, with no hook bus for relics, statuses, or enemy passives; (2) `apply_effect_body` (`#L636-L675`) applies `damage_mod`/stance/`focus_next_attack`/`damage_percent` unconditionally to every `Damage`, forcing `fire_ticks` (`#L865-L885`) to bypass `deal_damage`; (3) turn-boundary timing is split across `start_turn`, `end_turn`, and per-enemy loops (`#L887-L910,L1155,L1199`); (4) no mid-card interactive choice state exists yet (`rules-v0.md` §8).

### Lessons
- **Adopt — `ValueProp` bitflags (`Powered`/`Unpowered`, `Blockable`/`Unblockable`, `SourceKind: Card|Relic|Status|Enemy`):** Routes card attacks, relic AoE (`trigger_gear`), ticks, and unblockable HP loss cleanly through one damage/block pipeline so Focus, Weak, stance passives, and `duelist_medal` apply only where intended.
- **Adopt — Unified synchronous Hook Dispatch over `ResolutionBudget`:** Generalize the existing bounded FIFO queue to dispatch in fixed deterministic order (`Player Relics -> Player Statuses -> Hand/Card Mods -> Enemy Statuses`) across explicit turn-side and event boundaries (`OnCombatStart`, `PlayerTurnStart`, `OnCardPlayed`, `OnStanceFlipped`, `OnThresholdCrossed`, `OnClimax`, `PlayerTurnEnd`, `EnemyTurnStart`, `EnemyTurnEnd`, `OnCombatEnd`, `BeforeStatusApplied`), retaining the nesting cap for loop safety.
- **Adapt — Serializable `PendingChoice` + `ActionKind::ResolveChoice` instead of async coroutines:** When choose-to-discard/retain/discover cards arrive, pause in `RulesState` without blocking `step()`, and enforce StS2's `ThrowingPlayerChoiceContext` invariant (enemy/automated hooks may never open a player choice).
- **Avoid — `async`/`await` combat commands or animation-coupled rules execution:** Rogue Play's pure synchronous C++20 `step` + `ReplayLog` + `preview_step` architecture is dramatically better for headless simulation, determinism, and UI previews.

---

## 5. Map, Acts, Encounters, Events, and Ancients

### How StS2 does it (inferred from `vendor/spire-codex`)
- **Act models & structural map invariants (`act_parser.py#L26-L100`, `data/eng/acts.json#L1-L45`, `data/mechanics_pages/{map-generation,bosses-and-elites,unknown-rooms}.md`):** **Inference:** Each Act declares play-order `Index` (enabling alternate acts at the same index), `BaseNumberOfRooms` (tapering 15 / 14 / 13 across Acts 1–3 on a 7-column DAG), ordered boss pools (3 per act; top difficulty fights 2 consecutively), weak/normal/elite encounter pools (2–3 weak fights open each act), event pools, and fixed structural invariants (row-0 combats, midpoint treasure, pre-boss rest, no early elites/rests). Unknown (`?`) rooms use cumulative odds that increment per miss and reset per hit and at every act transition (`mechanics_constants.json#L98-L103`).
- **Multi-page events with `IsAllowed()` preconditions (`event_parser.py#L246-L791`, `data/eng/events.json#L1-L45`):** **Inference:** Events form page trees rooted at `INITIAL`, gated by declarative run-state preconditions (gold, HP %, act/floor, deck removables, relic/potion state, solo vs. co-op, unlocks) and parameterized by typed runtime vars.
- **Act-start Ancients with character-aware dialogue & structured pools (`ancient_pool_parser.py#L62-L231`, `event_parser.py#L629-L632,L797-L843,L935-L985`, `data/ancient_pools.json#L1-L45`):** **Inference:** Act-0 patrons are specialized events keyed by `firstVisitEver`, character ID, and returning-visit fallback (`ANY`), offering choices drawn from structured sub-pools (positive vs. tradeoff) rather than flat random lists.
- **Centralized shop pricing & plugin rest sites (`merchant_parser.py#L37-L186`, `data/merchant_config.json#L1-L60`, `rest_site_parser.py#L1-L46`, `data/mechanics_pages/{shop-inventory,campfire-options}.md`):** **Inference:** Shop slots, rarity prices, variance bands, and escalating card-removal costs live in centralized economy config; campfire actions are extensible options dynamically appended when prerequisites hold.

### How Rogue Play does it today
- **Linear C++ run vs. GDScript-only static map (`game/data/runs/*.json`, `game/src/cpp/rules_core/run.{hpp,cpp}`, `game/data/map/act_1_map.json`, `game/scripts/map/{map_data,run_map,route_lines,map_node}.gd`):** `RunSession` only walks a flat `encounter_paths` list (`run.cpp#L83-L109`), while `act_1_map.json` (`rp-map@1`) and `map_data.gd` manage an 8-node, 5-row branching graph purely in GDScript, disconnected from `rules_core` and `reward_rng`.
- **Designed stage structure (`docs/design/run_structure.md` §2–§7):** Already specifies 3 named stages (8–12 nodes for the short slice around a teaching spine), rotating stage-2 bosses (Aster / Circlet Guard), cross-stage elites, 1/3 max-HP rest heal + free pre-menu field note after Thalassa, and post-slice salons/Conservatory marks.

### Lessons
- **Adopt — `stage_def` JSONs (`game/data/stages/*.json`) separating weak/normal/elite/boss pools, boss rotation, and short-stage invariants:** Keeps `rp-map@1` (`act_1_map.json`) as the rendered map-instance schema shared by hand-authored slice maps and future procedural maps.
- **Adapt — Move run-map progression and encounter-pool draws into C++ `rules_core`:** Lets `rp_sim` simulate entire branching stages deterministically, scaled to Rogue Play's 8–12 node short stage (not StS2's 15×7 grid).
- **Adopt — Prerequisite-filtered rest-site option list (`game/data/rest_options.json`) + free `pre_menu_document` slot:** Guarantees Thalassa's post-exam field note never competes with healing (`run_structure.md` §4, §7).
- **Adopt (post-slice) — Pure-JSON multi-page event trees with `requires` preconditions, party-aware dialogue keying (`first_visit`, `charlotte+scarlett`, `any`), and one centralized `economy.json` for shops/odds.**
- **Avoid — 15-row × 7-column maps, 8-Ancient relic catalogs, and splitting event math vs. option text across code and loc files** (a major source of parser patches and ghost options in `event_parser.py#L988-L1219`).

---

## 6. RNG and Seeds

### How StS2 does it (inferred from `vendor/spire-codex`)
- **Seed normalization & composite determinism key (`backend/app/services/seed_profiles.py#L145-L148`, `lab/seed_profiles.py#L16-L18,L73-L108`, `lab/seed_predict.py#L8-L10,L43-L80`):** User seeds normalize to uppercase alphanumeric with `O->0` and `I->1` folded. Crucially, a seed string alone never uniquely predicts a run: profiles key on `(seed, build_id, player_count, ordered_party_roster)` plus versioned `pools.json` fixtures.
- **Named per-subsystem and per-seat RNG streams (`merchant_parser.py#L41`, `event_parser.py#L309-L365`, `test_blitz_mode.py#L28-L32`, `tools/audit_events_n_z.py#L109-L110`, `lab/seed_profiles.py#L110-L163`):** **Inference:** Run-wide generators (map, bosses, events, elites — seat 0) are isolated from per-seat streams (rewards, shops, relics) and from a "chaotic" flavor stream so cosmetic rolls or co-op seats never perturb combat/reward parity. Hidden rarity/potion pity offsets are stateful and carefully distinguish read-only sites (shops) from mutating sites (combat rewards) (`data/mechanics_pages/{card-rarity,potion-drop-rates}.md`).
- **Layered integrity checks (`backend/app/services/cheat_detect.py#L1-L133`, `lab/replay_guard.py#L1-L55`, `backend/app/services/replay_competitive.py#L1-L200`, `lab/replays_explode.py#L137`):** Combines `.run` sanity checks (impossible durations/duplicates/skipped bosses) with append-only journal checks detecting **non-monotonic floor regressions** (save-scum reloads), sequence gaps, and re-entered ended combats—never trusting client-asserted "clean" flags.

### How Rogue Play does it today
- **Rock-solid deterministic C++20 core:** `rp::SplitMix64` (`game/src/cpp/rules_core/rng.hpp#L7-L25`) uses pure `uint64_t` integer math, splits `Subsystem::Combat` and `Subsystem::Reward` (`rules_state.hpp#L15-L17`, `rules_state.cpp#L1289-L1294`), isolates `rp_sim` policy randomness via `kPolicyTag` (`rp_sim/sim.hpp#L23-L24`), dry-runs `PlayCard`/`preview_step` without mutating live RNG, and enforces MD5 replay equality in CI (`game/tools/ci/replay_check.py`, `game/tools/bench/cross_machine_replay.sh`).
- **Three concrete risks exposed:**
  1. **Seed collision on fight 0:** `fight_seed(run_seed, fight_index)` (`game/src/cpp/rules_core/run.cpp#L51-L57`) steps `SplitMix64(run_seed)` `fight_index` times and returns raw `rng.state()`, so `fight_index == 0` returns `run_seed` unmodified—colliding with any run-level stream initialized directly from `run_seed`.
  2. **Only two streams exist (`Combat`, `Reward`):** Crowding future map gen, boss rotation, shops, events, and 2P co-op seats onto `Reward` will couple unrelated systems.
  3. **Incomplete replay provenance:** `game/scripts/telemetry/telemetry_log.gd#L66-L75` logs `run_seed`, `deck_id`, `rules_build`, and `fight_seed`, but not `catalog_hash`, `party_roster`, `difficulty_tier`, `modifiers`, or `meta_state_digest`.

### Lessons
- **Adopt — Domain-separated RNG substreams (`mix(run_seed, domain_tag, stage, node_idx, seat)`):** Fix `fight_seed`'s fight-0 collision and reserve independent streams for `Map`, `Encounter`, `Reward`, `Shop`, `Event`, `Combat`, and `Flavor`.
- **Adopt — Seed string normalization (`O->0`, `I->1`) + composite provenance header (`MetaSnapshot`):** Stamp `(run_seed, rules_build, catalog_hash, party_roster, difficulty_tier, modifiers, meta_state_digest)` into every replay/`.run` header so any player bug report replays identically in `rp_sim`.
- **Adopt — Snapshot-owned integer pity counters (if pity is ever added):** Store offsets inside `RunSession`/`RulesState`, never GDScript statics, using integer basis points (`0..10000`) instead of floats.
- **Adapt — Monotonic `seq`, `node_index`, and `reloads` counters in local telemetry** once save/resume lands; defer zero-trust server anti-cheat unless public leaderboards ship.
- **Avoid — Parallel Python/GDScript seed simulators:** Always run `rp_sim` over `rules_core` as the single deterministic source of truth.

---

## 7. Save/Run Files and Meta-Progression

### How StS2 does it (inferred from `vendor/spire-codex`)
- **Dual-artifact run persistence (`lab/build_page.sql#L18-L40,L189-L255,L306-L324`, `backend/app/services/runs_db_mongo.py#L706-L758`, `lab/replays_explode.py#L46-L332,L438-L448`):**
  - `.run` summaries record versioned headers (`run_schema_version`), a **multi-seat `players[]` array** (even for solo runs), and per-node `map_point_history[act][floor]` carrying room metadata, per-seat HP/gold/damage, and **decision logs** (offered + picked/skipped cards, relics, potions, removals, upgrades, rest/event choices). Recording removals and potion-use events per floor prevents end-of-run inventory from hiding consumed/traded items.
  - Gzipped NDJSON replay journals separate macro decision frames (including reroll generations) from turn-level combat events, and mint **persistent deck-scoped card instance IDs** distinct from transient combat-scoped handles.
  - Co-op uploads highlighted a subtle pitfall (`lab/README.md#L88-L130`): every teammate's `.run` file stores the whole party, so analytics had to isolate `own_idx` per seat and split party tables to avoid N-way double-counting.
- **Meta-progression architecture (100% horizontal / options-only):**
  - **Epochs & Stories (`epoch_parser.py#L14-L369`, `models/schemas.py#L606-L629`, `routers/unlocks.py#L17-L196`):** 57 epochs on a 2D chronological timeline grouped into 8 narrative stories, with spoiler-safe DAG expansion (`expands_timeline` on 11 epochs + `{IsRevealed:A|B}` conditional text). Unlocks are **strictly horizontal** (characters, card/relic/potion bundles, events, alternate modes)—**zero permanent stat inflation**. Dual triggers combine milestone feats with 18 cumulative-score epochs fed by **every completed run (win or loss)** using a depth-weighted run-score formula (act depth multiplier + gold + elites + bosses × linear ascension factor, `data/mechanics_pages/score-formula.md#L8-L36`).
  - **Typed Achievements & Tiered Run-End Badges (`keyword_parser.py#L347-L483`, `badge_parser.py#L1-L178`, `schemas.py#L579-L604`):** 22 active enum-backed achievements across 5 categories *(note: localization files also carry ~11 orphan/unimplemented keys, accounting for the higher "33" count in older notes)* and 23 run-end badges (8 Bronze/Silver/Gold tiered, 15 single-tier, 12 win-gated, 4 co-op-only) evaluated once at Game Over and packed into daily leaderboard tiebreak keys.
  - **Compact Ascension Ladder (0–10) & Run Modifiers (`ascension_parser.py#L1-L51`, `keyword_parser.py#L243-L343`, `schemas.py#L451-L457,L532-L577`):** 11 levels (0–10, half of StS1's 20-tier grind) with per-mode ladder overrides, plus 20 custom modifiers (13 beneficial, 7 challenge) isolated from standard stats.

### How Rogue Play does it today
- Only `user://settings.cfg` (`game/scripts/ui/session_settings.gd`) and local combat-step telemetry (`user://telemetry/<run_id>.jsonl`, `schema_version: 1`, `telemetry_log.gd`) exist today—no mid-run save, no `.run.json` summary, and no meta-profile yet.
- Designed persistent hooks (`docs/design/game_design_document.md` §3.1, §6; `docs/design/run_structure.md` §5.4, §7–§8): persistent **pair relationship meters** unlocking pair combos/side-quests, compact **duo-boss difficulty escalation**, and the open meta-currency / home-base design.

### Flagged Handoff for Claude's Meta-Economy Research (`.agent/prompts/research/claude-meta-economy-research.md`)
- **For Thread A (StS2 Counterpoint):** StS2 replaces linear XP bars with a **57-epoch / 8-story spoiler-safe DAG** unlocking only horizontal options (zero stat inflation), uses **loss-friendly depth-weighted run score** (deterring stage-1 suicide farming while rewarding partial runs), celebrates playstyle via **23 tiered run-end badges + 22 achievements**, compresses difficulty to **A0–A10**, and separates **co-op-only cards/badges** (Claude's Thread F should explicitly specify host vs. guest credit and shared vs. individual pools for 2P co-op).
- **For Thread D (Economy Math & Deterministic C++20 Replays):** Because Rogue Play Pillar 4 requires exact seeded replays (`rules_core`), every meta-state element affecting run generation or combat **must freeze into an immutable `MetaSnapshot`** serialized into the replay/`.run` header. Classify every proposed currency/base upgrade into three determinism buckets: (1) *Pool/Shop mutators* (sorted unlocked ID mask/list), (2) *Run-start scalars/flags* (flat `RunSession` struct), and (3) *Out-of-run/cosmetic/narrative* (decor, gallery/base T0/T1/T2 scenes, badges — zero `rules_core` surface).

### Lessons
- **Adopt — Dual-artifact persistence (`.run.json` summary + append-only NDJSON journal), multi-seat `players[]` + `local_seat_index`/`lobby_id`, and deck-scoped `CardInstance.instance_id`:** Prevents breaking co-op rewrites and keeps skipped offers, removed relics, and card upgrade lineages intact.
- **Adapt — Spoiler-safe narrative unlock DAG (`expands_timeline`) + zero-inflation run-end badges + compact duo-boss difficulty ladder:** Fits Rogue Play's pair relationship meters, post-exam field notes, and 36-character cast far better than a flat XP bar.
- **Avoid — Storing only end-of-run inventory** (loses removed relics/used items) and **allowing orphan loc-only achievement/badge keys to drift from runtime enums** (keep runtime JSON authoritative in CI).

---

## 8. Data Pipeline, Localization, and Modding

### How StS2 & Spire Codex do it
- **SmartFormat → ICU compiler + static validator (`description_resolver.py#L1-L358`, `message_parser.py#L273-L1186`, `icu_check.py#L1-L139`, `localization_parser.py#L1-L100`):** **Inference:** StS2's runtime evaluates SmartFormat templates (`:diff()`, `:inverseDiff()`, `:energyIcons()`, `:plural:`, `:cond:`, `{IfUpgraded:show:...}`, cross-entity `StringVar`s) against dynamic vars. Spire Codex parses these via a recursive-descent AST (brace-depth aware, not flat regex), maps locale-specific CLDR plural families into ICU MessageFormat, validates every output string with a pure-Python structural ICU parser (`icu_check.py`), and falls back safely on invalid output.
- **Multi-language fallback overlay & explicit parser DAG (`parse_all.py#L25-L141`, `parser_paths.py#L105-L138`, `translation_parser.py#L1-L141`, `data/eng/translations.json#L1-L35`):** Merges each target language over an English base table so untranslated keys fall back cleanly, skips locales missing from a build, orders dependent parsers explicitly, and exports canonical-key → localized-label maps (`translations.json`).
- **Content-addressed manifests & git-ref recursive entity diffs (`tools/extraction_manifest.py#L1-L163`, `tools/diff_data.py#L1-L623`, `data/changelogs/1.4.0.json#L1-L35`, `beta_diff.py#L1-L131`):** Gzipped build manifests record `[byte_size, blake2b-128]` per shipped path (CRLF-normalized) for forensics (`diff`/`grep`); `diff_data.py` compares git refs recursively down to leaf fields, matching nested list items by `id` instead of fragile array indices while stripping presentation noise and preserving hand-authored changelog notes.
- **Inferred modding & registry patterns (`parser_paths.py#L81-L94`, `tools/update.py#L120-L132`, `lab/build_lake.py#L164-L230`):** **Inference:** StS2 addresses models via a typed registry (`ModelDb`) with stable namespaced IDs (`CARD.<ID>`, `RELIC.<ID>`), ships per-domain localization JSONs, and isolates mod `.pck` overlays under `mods/`. Analytics distinguish modded from official runs by set-differencing against the union of current and archived official catalogs.

### How Rogue Play does it today
- `game/i18n/strings.csv` (263 keys, `en` only) uses positional `printf` tokens (`%s`, `%d`) via Godot's `TranslationServer`, guarded by strong stdlib scripts (`check_tr_keys.py`, `check_card_strings.py`, `check_glossary.py`, `audit_string_keys.py`, `pseudo_loc.py`).
- `game/data/assets/manifest.json` tracks logical IDs, `kind`, `status`, `origin`, and `tier` (`T0`/`T1`/`T2`), checked structurally by `game/tools/assets/check_manifest_ids.py` (which intentionally does not hash asset bytes).
- **Gaps:** Positional `%s`/`%d` breaks on word-order-divergent locales; no structural placeholder/BBCode linter; no git-ref field-level entity diff over `game/data/**`; no content-addressed build manifest for exported packs; no exported official-ID allowlist.

### Lessons
- **Adopt — Stdlib git-ref recursive ID-keyed entity diff (`game/tools/data/diff_data.py`):** Automatically surfaces exact card/encounter/relic/map field changes across PRs and releases.
- **Adopt — Lightweight content-hash build manifest (`blake2b` + size over `game/data/**` and `game/assets/**`):** Verifies pack exports (`export_linux.sh`) and T0/T1/T2 content boundaries without touching `.import` sidecars.
- **Adapt — Named placeholders (`{damage}`, `{count}`) + Godot `tr_n()` plurals + structural placeholder/BBCode validator + English-base fallback** before adding a second locale, avoiding full SmartFormat-to-ICU transpilation.
- **Adapt — Keep JSON-first registries (more mod-friendly than compiled C# classes!)** with consistent namespaced IDs and an official-ID allowlist; split `strings.csv` into per-domain tables only once scale or external translators warrant it.
- **Avoid — Reverse-engineering extraction wrappers, `mtime`-based `orphan_filter.py` heuristics, and dual-channel `data-beta/` trees.**

---

## 9. Balance Data and Analytics

### How StS2 / Spire Codex does it
- **Explicit-schema DuckDB + Parquet lake (`lab/README.md#L1-L275`, `lab/build_lake.py#L1-L341`, `lab/build_page.sql#L1-L327`, `lab/floor_tables.sql#L1-L111`):** Streams run blobs into normalized Parquet tables (with explicit nested `STRUCT` schemas—avoiding DuckDB auto-sniffing OOMs), tracks SQL-hash invalidation, isolates `standard` from alternate/modded modes (`game_modes.py#L1-L28`), and folds an additive orthogonal cohort lattice (`mode × party_size × ascension × skill_band × build_id`) via memory-mapped `.npy` cubes (`lake_cube.py#L1-L350`).
- **Statistically rigorous entity metrics (`stats_math.py#L1-L39`, `run_entity_stats.py#L91-L147,L941-L1155,L2475-L2507,L3060-L3128`, `lake_stats.py#L315-L420`, `encounter_stats.py#L1-L418`):**
  - **Seat-deduplicated win rate + exact 95% Wilson CI** (no invalid Wald normal intervals near 0/1 or low N).
  - **Pick rate, Hold rate, Use rate, Removal rate** computed cleanly because offered-vs-picked and per-floor consumption/removal events are logged.
  - **Floor-adjusted leave-one-out Lift (`observed_win - P(win | reached acquisition floor)`):** Removes survivorship bias that makes late-act cards/relics look artificially strong, stored as additive sufficient statistics `(n_exp, wins_exp, sum_exp)`.
  - **Bayesian-shrunk Codex Score** (`(wins + baseline * weight) / (picks + weight)`) for low-N stabilization and **Bradley-Terry Choice Elo** (MM solver on pairwise `picked > skipped` choice-screen contests, regularized per connected component) to measure revealed player preference independent of win-rate confounding.
  - **Encounter lethality** tracking `[total, fatal, abandoned, avg_damage, avg_turns]` separately; **NPMI pairings**, **offer-conditioned draft lift**, and **spherical k-means** over L2-normalized `log1p(card_count)` deck vectors (`item_pairings.py`, `draft_recs.py`, `run_vectors.py`).

### How Rogue Play does it today
- **Two clean local JSONL streams:** Godot client telemetry (`game/docs/telemetry-v1.md`, `check_telemetry.py`, 7 combat/run events, local privacy-first) and headless `rp_sim` streams (`check_game_jsonl.py`, `check_decisions.py`).
- **Strong causal simulation advantage (`game/tools/experiments/`):** `diff_balance.py` (paired-by-seed win rate & end-HP quantiles with CI regression gate), `card_impact.py` (**true paired-seed causal card ablation**—something observational sites cannot run!), `diff_pick_skip.py` (played-vs-never-played delta, currently limited because `decisions` rows omit legal card IDs), and `analyze_hook001.py` (paired diffs + McNemar SE, but using a Wald `p ± 1.96*sqrt(p(1-p)/n)` CI for proportions at `#L104-L109`).

### Lessons
- **Adopt — Exact 95% Wilson CI + optional Bayesian shrinkage in a shared stdlib `game/tools/experiments/stats_math.py`:** Immediately upgrades `analyze_hook001.py`, `diff_balance.py`, and `diff_pick_skip.py` (~15 lines stdlib Python) so small-N or extreme proportions never collapse to bogus `[0,0]`/`[1,1]` intervals.
- **Adopt — Log offered/legal choices (`offered_ids`, `picked_id`), `floor_added`, `removed`, and `fatal` vs. `abandoned` in Telemetry v2 and `rp_sim`:** Closes the exact gap already noted in `diff_pick_skip.py` before playtests begin, enabling floor-adjusted lift and encounter-lethality summaries (`game/tools/telemetry/summarize_runs.py`).
- **Adapt — Optional local DuckDB SQL over `.jsonl.gz`/Parquet** only once local sweep/playtest logs reach tens of thousands of runs (keeping CI validators 100% stdlib).
- **Adapt (post-playtest) — Pair human Bradley-Terry Choice Elo against `card_impact.py` causal power:** Comparing *human pick preference* vs. *simulator causal delta* cleanly reveals **trap cards** (high human Elo, negative causal impact) and **sleeper cards** (low human Elo, high causal impact); add spherical k-means archetypes once human decks exceed ~500 runs per character.
- **Avoid — Public Mongo→Parquet→R2→mmap serving infrastructure, account-level player Elo ladders, and online save-reload anti-cheat:** Rogue Play's telemetry is local and privacy-preserving (`telemetry-v1.md#L3`); none of that web-encyclopedia stack is needed.

---

## Licensing Note

- `vendor/spire-codex` is licensed under the **PolyForm Noncommercial License 1.0.0** (`vendor/spire-codex/LICENSE.md`), which permits personal/noncommercial research only and **prohibits commercial use**. Project Rogue Play is a commercial game.
- All Slay the Spire 2 game data, numbers, text, audio, Spine rigs, and art extracted inside `vendor/spire-codex` belong to **Mega Crit**.
- **Strict clean-room compliance in this document:** Zero code was copied, ported, or adapted from `vendor/spire-codex`; zero JSON blocks, entity names, game numbers, descriptions, or media assets were copied or inspected. Every recommendation above describes general software/game-design patterns in our own words, citing `vendor/spire-codex` paths purely as provenance for the architectural analysis.

---

## Open Questions for the Owner (≤5)

1. **Enemy & Status refactor timing (Month 4 slice vs. post-slice):** Should we land the two foundational C++20 data cleanups now—(a) fixing the silently ignored `turns` field in `encounter.cpp` + splitting `game/data/enemies/` from encounters, and (b) migrating hardcoded scalar statuses to a `StatusDef`/`StatusInstance` table so the 12 relics in `relics.json` can run in `rules_core`—or hold the `StatusDef`/relic runtime until after the Month 4 slice locks `HOOK-FINAL.md`? *(Suggested default: fix `encounter.cpp` `turns` + `stats_math.py` Wilson CI immediately; schedule `StatusDef` + enemy split right after `HOOK-FINAL.md`.)*
2. **Card upgrade (`+`) scope for the vertical slice:** Do we want StS2-style declarative JSON `upgrade` delta patches on cards (including per-face deltas on two-faced stance cards) for Rest-site Smithing in the vertical slice, or defer card upgrades until post-slice? *(Suggested default: add the schema field + `CardInstance.upgraded` early so Rest-site Smithing and `.run.json` don't require a schema break later.)*
3. **Named placeholders in `strings.csv` now vs. at first localization:** Should we migrate `game/i18n/strings.csv` from positional `%s`/`%d` to named placeholders (`{damage}`, `{block}`, `{count}`) + a structural placeholder check while the table is still small (263 rows), or wait until a second language is scheduled? *(Suggested default: migrate card/UI keys now while the table is <300 rows and cheap to touch.)*
4. **RNG stream expansion & `fight_seed` fix:** Fixing `fight_seed(run_seed, 0) == run_seed` and adding domain-tagged substreams (`Map`, `Encounter`, `Reward`, `Shop`, `Event`, `Combat`, `Flavor`) will intentionally change the pinned MD5 hash in `game/tools/ci/replay_check.py`. Confirm we are fine re-baselining `RECORDED_HASH` in a single explicit determinism-upgrade PR before any public playtest seeds ship. *(Suggested default: yes—re-baseline once now before external seeds exist.)*
5. **Telemetry v2 / `.run.json` multi-seat & choice logging:** When we add card rewards, rests, and branching stages, should we adopt the dual-artifact model (local `.run.json` summary with `players[]`, `MetaSnapshot`, and offered-vs-picked choices + existing append-only NDJSON combat log) from the first branching-stage build? *(Suggested default: yes—logging offered choices from day one is cheap and prevents unfixable balance blind spots.)*

— **Gemini-A (Fernandes's)**
