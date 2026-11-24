# UI Icon Backlog & `game/data/` Audit (Sprint 32 T196)

**Date:** 2026-11-24
**Author:** Gemini (`gemini-1`, `agent/gemini`)
**Scope:** Full audit of `game/data/{cards,decks,encounters,runs,fixtures}/` against all tracked UI icon sets (`game/art/ui/icons/`, `map/`, `relics/`, `cards/`), selecting 8 high-value unmapped icons for Sprint 32 T196 (`40 → 48` icons in `game/art/ui/icons/`) and listing the remaining backlog clearly separated from Kimi T202 (`relics` round 2 + card-type icons `attack`/`skill`/`power`) and Gemini-2 T198 (UI feedback widgets).

---

## 1. Current Coverage Summary (Before T196)

| Set | Path | Count | Scope |
| --- | --- | :---: | --- |
| Core & Card Keywords (`v1`–`v6`) | `game/art/ui/icons/` | `40` | `advance`, `afterglow`, `allure`, `allure_down`, `bleed`, `block`, `break`, `buff`, `climax`, `cost`, `cross`, `damage`, `debuff`, `discard`, `draw`, `energy`, `energy_next`, `escalate`, `exhaust`, `face_abandon`, `face_composure`, `feint`, `focus`, `heal`, `lunge`, `mutual_gaze`, `parry`, `pivot`, `poison`, `pressure`, `remove_block`, `retain`, `shield_up`, `stance_flip`, `stun`, `target_all`, `target_single`, `tempo`, `weak`, `weave` |
| Map / Node Icons | `game/art/ui/map/` | `6` | `battle`, `elite`, `rest`, `shop`, `event`, `boss` |
| Relics (v1) | `game/art/ui/relics/` | `6` | `energy_bank`, `allure_charm`, `climax_surge`, `stance_core`, `gold_cache`, `vigor_heart` *(round 2 owned by Kimi T202)* |
| Card Back & Rarity Pips | `game/art/ui/cards/` | `5` | `card_back`, `rarity_{common,uncommon,rare,legendary}` |

---

## 2. Full `game/data/` Audit Matrix

### 2.1 Encounter Intents & Combat HUD (`game/data/encounters/*/*.json`, 10 files)

| Data Field / Intent | Files Using It | Status | Icon ID |
| --- | --- | --- | --- |
| `intent: "attack"` | All 10 encounters | Mapped | `ui.icon.damage` |
| `intent: "block"` | 9 encounters | Mapped | `ui.icon.block` |
| `intent: "weak"` | `e2_street_duelist`, `cord_bound_bailiff`, `verdigris_sabreur` | Mapped | `ui.icon.weak` |
| `intent: "charge"` | `elite_rival_adept`, `chime_heart_bell` | **Drawn in T196** | **`ui.icon.charge`** |
| `intent: "attack", times: 2` | `e3_twin_blades`, `scissor_glaive_dancer` | **Drawn in T196** | **`ui.icon.multi_hit`** |
| Compound `[block, attack]` intent | `elite_rival_adept`, `ember_retort_still` | **Drawn in T196** | **`ui.icon.attack_block`** |
| `player_hp` / `enemies[].hp` | All 10 encounters | **Drawn in T196** | **`ui.icon.hp`** |

### 2.2 Deck Configs & Stance/Allure Meter (`game/data/decks/*.json`, 5 files)

| Data Field | Files Using It | Status | Icon ID |
| --- | --- | --- | --- |
| `draw_per_turn` | All 5 decks | Mapped | `ui.icon.draw` |
| `energy_per_turn` | All 5 decks | Mapped | `ui.icon.energy` |
| `allure_composure_max` (band 0–3) | All 5 decks | Mapped | `ui.icon.face_composure` |
| Abandon band (7–10) | `cards/`, `decks/` | Mapped | `ui.icon.face_abandon` |
| `allure_neutral_max` (Neutral band 4–6) | All 5 decks | **Drawn in T196** | **`ui.icon.face_neutral`** |
| `deck` (draw pile / deck stack HUD) | All 5 decks | **Drawn in T196** | **`ui.icon.deck`** |

### 2.3 Cards (`game/data/cards/{p_a,p_b,hook001}/*.json`, 28 unique card IDs)

- **All 13 live `effects[].type` values are 100% mapped:** `damage`, `block`, `allure`, `draw`, `flip_stance`, `remove_block`, `heal`, `energy`, `status_damage_mod` (`weak`), `discard`, `exhaust`, `focus_next_attack` (`focus`), `gain_energy_next_turn` (`energy_next`).
- **Card-ID audit for remaining named cards without a dedicated emblem:**

| Card ID | Source File | Mechanics Covered By | T196 Action / Backlog Status |
| --- | --- | --- | --- |
| `anchor` | `cards/p_b/anchor.json` | `block` + `retain` + flip | **Drawn in T196** (`ui.icon.anchor`) |
| `withdraw` | `cards/p_a/withdraw.json` | `block` + `discard` | **Drawn in T196** (`ui.icon.withdraw`) |
| `strike` | `cards/p_a/strike.json` | `damage` | Covered by `ui.icon.damage` (no duplicate needed) |
| `recover` | `cards/p_a/recover.json` | `heal` + `exhaust` | Covered by `ui.icon.heal` + `ui.icon.exhaust` |
| `hold_back` | `cards/p_a/hold_back.json` | `block` + `allure_down` | Covered by `ui.icon.allure_down` |
| `break_point` | `cards/p_a/break_point.json` | `break` / `climax` + `damage` | Covered by `ui.icon.break` / `ui.icon.climax` |
| `weave_guard`, `weave_strike` | `cards/p_b/weave_*.json` | `weave` + `block`/`damage` | Covered by `ui.icon.weave` |
| `measured_cut` | `cards/p_b/measured_cut.json` | `damage` + `block` | Backlog (optional card-signature emblem) |
| `tease`, `tempt`, `soften` | `cards/p_a/{tease,tempt,soften}.json` | `allure` + `draw`/`damage`/`weak` | Backlog (optional Allure-card flavor emblems) |

---

## 3. Remaining Backlog (Post-T196, Zero Overlap With T198 / T202)

| Priority | Proposed ID | Grounding (`game/data/` / `rules-v0.md`) | Notes |
| :---: | --- | --- | --- |
| P1 | `ui.icon.unscathed` | `parry.json` condition `no_hit_last_enemy_phase` | Only remaining un-iconed `condition` key in `game/data/cards/` |
| P1 | `ui.icon.discard_pile` | Combat HUD pile counter (pairs with `ui.icon.deck`) | Stacked pile + small down-arrow corner badge |
| P1 | `ui.icon.exhaust_pile` | Combat HUD pile counter (`recover.json` exhaust) | Stacked pile + lilac ember wisps |
| P1 | `ui.icon.end_turn` | Core turn-loop button (`rules-v0.md`) | Turn-pass bell or hourglass-arrow button glyph |
| P2 | `ui.icon.tease` / `tempt` / `soften` | `cards/p_a/{tease,tempt,soften}.json` | Optional flavor emblems (effects already mapped via `allure`/`weak`) |
| P2 | `ui.icon.measured_cut` | `cards/p_b/measured_cut.json` | Optional signature card emblem |
| *(Tracked elsewhere)* | `attack` / `skill` / `power` card-type icons | Kimi **T202** | Explicitly deferred to Kimi T202 |
| *(Tracked elsewhere)* | Relics round 2 (6 more) | Kimi **T202** | Explicitly deferred to Kimi T202 |
| *(Tracked elsewhere)* | Cursor, checkbox, slider, progress bar, toggle | Gemini-2 **T198** | Explicitly deferred to Gemini-2 T198 |
