# Card Authoring Guide

> **Authoritative References**:
> - Effect Grammar & Turn Rules: [`game/docs/rules-v0.md`](../../game/docs/rules-v0.md) (§1, §2, §3, §7, §8)
> - Core Parser & Effect Definitions: `game/src/cpp/rules_core/catalog.hpp` and `catalog.cpp`
> - Prototype Card Specifications: [`docs/prototypes/PAPER-PROTOTYPE-CARDS.md`](../prototypes/PAPER-PROTOTYPE-CARDS.md)
> - Card Schema Validator: `game/tools/validate_cards.cpp` (`rp_validate_cards`)
> - Draft Inspection Tool: [`game/tools/ci/card_check.py`](../../game/tools/ci/card_check.py) (`just card-check`)
> - Stub Generator: [`game/tools/ci/card_new.py`](../../game/tools/ci/card_new.py) (`just card-new`)

---

## 1. Overview & Architectural Boundaries

All cards in **Project Rogue Play** are strictly data-driven JSON files parsed by the deterministic C++20 simulation core (`rules_core`). Card logic must never be embedded in GDScript or engine scene scripts ([`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) §1).

### Key Rules
1. **One rules core (owner, 2026-11-12)**: Card numbers live in `rules_core`. Explicit adult content may be in the Steam/PC base game and may affect gameplay; there is not a second edition. **Every card is tagged T1 (suggestive), owner, 2026-11-12.** This overrides the earlier note that month-one prototype cards stay T0. The tag lives on each `card.*.art` entry in [`game/data/assets/manifest.json`](../../game/data/assets/manifest.json) and shows in the card browser inspector. A card that is later authored as explicit is tagged T2 on its own entry; nothing else changes ([`rules-v0.md`](../../game/docs/rules-v0.md) §5).
2. **Zero Hardcoded Strings**: Player-facing names, descriptions, and dynamic effect text must **never** be hardcoded in the card JSON. They must reference localization keys in [`game/i18n/strings.csv`](../../game/i18n/strings.csv) (`card_check.py:132`).
3. **Deterministic Evaluation**: Card effects evaluate deterministically inside `rules_core::step(state, action)`. Effects must not depend on wall-clock time, system entropy, or unseeded random generators.

---

## 2. Card Schema & JSON Fields

Card JSON files reside in [`game/data/cards/`](../../game/data/cards/) (e.g. `p_a/` or `p_b/`).

```json
{
  "id": "strike",
  "name": "card.strike",
  "cost": 1,
  "text": "card.strike.text",
  "retain": false,
  "art": "card.strike.art",
  "effects": [
    {
      "type": "damage",
      "target": "single_enemy",
      "amount": 6
    }
  ]
}
```

### Top-Level Fields

| Field | Type | Required | Description & Constraints | Citation |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `string` | **Yes** | Unique snake_case identifier matching `[a-z][a-z0-9_]*`. Matches file stem (`strike.json`). | `catalog.cpp:124`, `card_new.py:15` |
| `name` | `string` | **Yes** | Localization key for the card title (format: `card.<id>`). In drafts, `"TODO"` is caught by validator. | `card_check.py:22, 128` |
| `cost` | `integer` | **Yes** | Energy required to play ($[0, \text{INT\_MAX}]$). Negative values are rejected. | `catalog.hpp:127`, `catalog.cpp:443` |
| `text` | `string` | **Yes** | Localization key for the card description (format: `card.<id>.text`). | `card_check.py:23, 128` |
| `retain` | `boolean` | No | Optional. If `true`, the card is not discarded at the end of the turn. Defaults to `false`. | `catalog.hpp:128`, `rules-v0.md` §7 Q3 |
| `art` | `string` | No | Asset manifest ID (format: `card.<id>.art`). If omitted, defaults to `card.<id>.art`. | `card_check.py:86-93` |
| `effects` | `array` | Conditional | Array of effect objects for single-faced cards. Mutually exclusive with `faces`. | `catalog.hpp:129`, `catalog.cpp:455` |
| `faces` | `object` | Conditional | Face definitions for two-faced stance cards (`composure` and `abandon`). | `catalog.hpp:130-133`, `catalog.cpp:465` |

### Two-Faced Stance Cards (`faces`)

For Prototype B (Stance Duelist), cards define two distinct faces corresponding to the active stance ([`catalog.hpp:113-120`](../../game/src/cpp/rules_core/catalog.hpp#L113-L120)):

```json
{
  "id": "weave_strike",
  "name": "card.weave_strike",
  "cost": 1,
  "text": "card.weave_strike.text",
  "faces": {
    "composure": {
      "name": "card.weave_strike",
      "cost": 1,
      "text": "card.weave_strike_composure.text",
      "effects": [
        { "type": "damage", "target": "single_enemy", "amount": 5 },
        { "type": "flip_stance" }
      ]
    },
    "abandon": {
      "name": "card.weave_strike",
      "cost": 1,
      "text": "card.weave_strike_abandon.text",
      "effects": [
        { "type": "damage", "target": "single_enemy", "amount": 8 }
      ]
    }
  }
}
```

---

## 3. Card Families

The game features three distinct card families across the month-one prototypes ([`rules-v0.md`](../../game/docs/rules-v0.md) §1.1, [`PAPER-PROTOTYPE-CARDS.md`](../prototypes/PAPER-PROTOTYPE-CARDS.md)):

```
┌───────────────────────────────────────────────────────────────┐
│                    Shared Primitives (12)                     │
│   Strike, Block, Draw, Energy, Weak, Feint, Parry, Advance,   │
│   Withdraw, Focus, Pressure, Recover                          │
└───────────────┬───────────────────────────────┬───────────────┘
                │                               │
┌───────────────▼───────────────┐┌──────────────▼───────────────┐
│    P-A Allure Hook Cards (8)  ││   P-B Stance Hook Cards (8)  │
│ Tempt, Tease, Hold Back,      ││ Weave Strike, Weave Guard,   │
│ Escalate, Soften, Break Point,││ Pivot, Measured Cut, Lunge,  │
│ Afterglow, Mutual Gaze        ││ Anchor, Tempo, Cross         │
└───────────────────────────────┘└──────────────────────────────┘
```

1. **Shared Primitives (12 Cards)**:
   - Fundamental combat building blocks common to both prototypes.
   - Includes standard attacks (`strike`), blocks (`block`), cantrips (`draw`, `feint`), resource management (`energy`), sustain (`recover`), and debuffs (`weak`).
   - Cites: [`rules-v0.md`](../../game/docs/rules-v0.md) §1.1, §7 Q20.

2. **Prototype A: Allure Hook Cards (8 Cards)**:
   - Interacts with the mutual 0–10 duel meter.
   - Adjusts Allure positively (`tempt`, `tease`, `escalate`) or defensively (`hold_back`).
   - Reads Allure threshold bands (Composure 0–3, Neutral 4–6, Abandon 7–10) or checks whether a climax event has fired (`afterglow`, `break_point`).
   - Cites: [`rules-v0.md`](../../game/docs/rules-v0.md) §3, §7 Q12-15; [`PAPER-PROTOTYPE-CARDS.md`](../prototypes/PAPER-PROTOTYPE-CARDS.md) §2.

3. **Prototype B: Stance Weaving Cards (8 Cards)**:
   - Uses two-faced card layouts (`faces.composure` and `faces.abandon`).
   - Triggers card-driven stance flips (`flip_stance`) to alternate between Composure (defensive focus, +2 block passive) and Abandon (aggressive focus, +2 damage passive).
   - Cites: [`rules-v0.md`](../../game/docs/rules-v0.md) §4, §7 Q16-19; [`PAPER-PROTOTYPE-CARDS.md`](../prototypes/PAPER-PROTOTYPE-CARDS.md) §3.

---

## 4. Effect Grammar Specification

Every card effect is validated against the C++ `EffectType` registry ([`catalog.hpp:26-48`](../../game/src/cpp/rules_core/catalog.hpp#L26-L48)). Unknown effect types fail compilation and CI validation.

### 4.1 Allowed Effect Types

| JSON `type` | C++ `EffectType` | Default Target | Description | Citation |
| :--- | :--- | :--- | :--- | :--- |
| `"damage"` | `Damage` | `single_enemy` | Deals damage evaluated through `amount`. | `catalog.cpp:77` |
| `"block"` | `Block` | `self` | Grants block armor against incoming damage. | `catalog.cpp:81` |
| `"draw"` | `DrawCards` | `self` | Draws $N$ cards from the draw pile into hand. | `catalog.cpp:85` |
| `"energy"` | `GainEnergy` | `self` | Grants immediate energy this turn. | `catalog.cpp:89` |
| `"allure"` | `Allure` | `self` | Increments or decrements the duel meter ($[-10, 10]$). | `catalog.cpp:93` |
| `"flip_stance"` | `FlipStance` | `self` | Inverts active stance, or sets explicit `"stance"`. | `catalog.cpp:97` |
| `"status_damage_mod"` | `StatusDamageMod` | `self` | Percent damage adjustment (e.g. Weak: $-25\%$) for $N$ `turns`. An omitted `target` applies the modifier to the player. An enemy debuff must set `"target": "single_enemy"`. | `catalog.cpp:101`, `default_target` at `catalog.cpp:320` |
| `"status_tick"` | `StatusTick` | `single_enemy` | Turn-based periodic damage applied at phase start. | `catalog.cpp:105` |
| `"heal"` | `Heal` | `self` | Restores HP, capped at encounter starting HP. | `catalog.cpp:109`, `rules-v0.md` §8 |
| `"discard"` | `Discard` | `self` | Discards the last $N$ cards in hand. | `catalog.cpp:113`, `rules-v0.md` §8 |
| `"exhaust"` | `Exhaust` | `self` | Removes this card from combat for the rest of the fight. | `catalog.cpp:117`, `rules-v0.md` §8 |
| `"focus_next_attack"` | `FocusNextAttack` | `self` | Adds $+N$ bonus damage to the next attack played this turn. | `catalog.cpp:121`, `rules-v0.md` §8 |
| `"remove_block"` | `RemoveBlock` | `single_enemy` | Strips up to $N$ block from target enemy. | `catalog.cpp:125`, `rules-v0.md` §8 |
| `"gain_energy_next_turn"`| `GainEnergyNextTurn`| `self` | Adds $+N$ energy at the start of the next turn. | `catalog.cpp:129`, `rules-v0.md` §8 |

### 4.2 Target Modes

Specified via `"target"` ([`catalog.hpp:50-56`](../../game/src/cpp/rules_core/catalog.hpp#L50-L56)):
- `"self"`: The player. This is also the default for `status_damage_mod`.
- `"single_enemy"`: The targeted enemy (default for `damage`, `status_tick`, and `remove_block`). An enemy debuff must set this explicitly. Omitting `target` on Weak applies the modifier to the player, and validation still succeeds.
- `"all_enemies"`: Every enemy currently active in the encounter.
- `"random_enemy"`: Randomly selected active enemy.
- `"front_enemy"`: The foremost enemy in encounter position.

### 4.3 Triggers

Specified via `"trigger"` ([`catalog.hpp:58-63`](../../game/src/cpp/rules_core/catalog.hpp#L58-L63)):
- `"on_play"`: Evaluated immediately when the card is played (default).
- `"on_turn_start"`: Evaluated during round start phase.
- `"on_turn_end"`: Evaluated during end turn phase before discard.
- `"on_threshold_crossed"`: Evaluated when an Allure threshold boundary is crossed.

### 4.4 Amount Formats & State Scaling

An `"amount"` field can be written as a flat integer or as an expression object ([`catalog.hpp:66-70`](../../game/src/cpp/rules_core/catalog.hpp#L66-L70), [`rules-v0.md`](../../game/docs/rules-v0.md) §7 Q7):

```json
"amount": 6
```
```json
"amount": {
  "base": 4,
  "allure_scale": 1,
  "stance_abandon_bonus": 2
}
```

- `base`: Constant integer value.
- `allure_scale`: Added value multiplied by current Allure meter level.
- `stance_abandon_bonus`: Additional value added if the player is in Abandon stance.

### 4.5 Conditions & Combinators

Effects can specify a `"condition"` object ([`catalog.hpp:72-90`](../../game/src/cpp/rules_core/catalog.hpp#L72-L90), [`catalog.cpp:272-318`](../../game/src/cpp/rules_core/catalog.cpp#L272-L318)):

| Predicate | Type | Meaning |
| :--- | :--- | :--- |
| `"stance"` | `"composure"` \| `"abandon"` | Requires active stance to match. |
| `"allure_min"` | integer | Requires Allure meter $\ge N$. |
| `"allure_max"` | integer | Requires Allure meter $\le N$. |
| `"band"` | `"composure"` \| `"neutral"` \| `"abandon"` | Requires Allure to be within band boundaries. |
| `"climax_fired"` | boolean | Checks if Allure 10 climax event occurred this fight. |
| `"no_hit_last_enemy_phase"` | boolean | Player took no HP damage during previous enemy phase. |
| `"any"` | array of conditions | Logical OR: passes if any child condition passes. |
| `"all"` | array of conditions | Logical AND: passes if all child conditions pass. |

---

## 5. End-to-End Workflow: Adding a New Card

Adding a card to Project Rogue Play follows an established, tool-enforced pipeline:

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│  card-new    ├────►│  card-check  ├────►│ strings.csv  ├────►│ Move into    │
│  (Scaffold)  │     │  (Validate)  │     │ (Localize)   │     │ game/data/   │
└──────────────┘     └──────────────┘     └──────────────┘     └──────┬───────┘
                                                                      │
┌──────────────┐     ┌──────────────┐     ┌──────────────┐            │
│  Git Commit  │◄────┤  Godot Smoke │◄────┤ Native CTest │◄───────────┘
│  & Changelog │     │  (Engine)    │     │ & Tool Tests │
└──────────────┘     └──────────────┘     └──────────────┘
```

### Step 1: Scaffold Draft Card with `just card-new`
Generate a schema-compliant card stub and its required translation keys:

```bash
# Print to stdout:
just card-new flurry primitive

# Or write directly to a draft location:
just card-new flurry primitive /tmp/flurry.json
```

Supported family presets: `primitive`, `allure`, `stance`.
`card-new` refuses to overwrite files inside the active catalog (`game/data/`), art tree (`game/art/`), or prompt folders (`game/tools/art/`).

### Step 2: Edit Effects and Numbers
Open the generated draft JSON and fill in costs, target modes, amounts, and effects according to Section 4.

### Step 3: Register Localization Keys in `strings.csv`
Open [`game/i18n/strings.csv`](../../game/i18n/strings.csv) and append translation keys for the card name and text:

```csv
card.flurry,Flurry Strike,Flurry Strike
card.flurry.text,Deal 3 damage twice.,Deal 3 damage twice.
```

### Step 4: Validate Draft Card with `just card-check`
Before moving the draft into the repository catalog, run `card-check`:

```bash
just card-check /tmp/flurry.json
```

`card-check` executes:
1. `rp_validate_cards` binary to verify schema compliance and effect grammar.
2. Translation checks ensuring referenced keys exist and no hardcoded strings are present.
3. Asset manifest check. If art is missing, it reports `art: no art yet` as an informational notice without failing the check.

### Step 5: Place Card in the Catalog
Move the validated JSON into the appropriate catalog directory:
- Shared Primitives: `game/data/cards/p_a/` (also referenced by P-B decks).
- Prototype A Allure Cards: `game/data/cards/p_a/`.
- Prototype B Stance Cards: `game/data/cards/p_b/`.

If adding the card to a playable or test deck, add its `"id"` to the corresponding deck file (e.g. `game/data/decks/p_a_full.json`).

### Step 6: Run Full Validation and Smoke Suites
Verify that the addition preserves all repo invariants:

```bash
# 1. Native CTest suite (ensures rules_core parses catalog cleanly)
just native-test

# 2. Python tool test suites (card strings, manifests, glossary)
python3 -m unittest discover -s game/tests/tools -v

# 3. Headless Godot smoke test
just smoke
```

### Step 7: Owner Actions (What Cannot Be Automated)
Certain steps strictly require human owner decisions:
- **Balance & Numbers Approval**: Final energy costs, damage scaling, and Allure deltas require owner sign-off.
- **Content Tier Classification**: Authorizing whether a card's presentation is T1 (suggestive) or T2 (explicit). Both may appear in the Steam/PC base game, and explicit content may affect gameplay (owner, 2026-11-12). T0 is the tag for neutral assets such as frames, not a card tier (ROADMAP D8); every card is T1 by default (owner, 2026-11-12). The earlier DLC-only T2 rule is superseded.
- **AI Art Model Go-Ahead**: Production art passes via ComfyUI / Illustrious XL require explicit owner execution per model ([`.agent/AGENTS.md`](../../.agent/AGENTS.md) §7).

### Step 8: Document in Changelog
Record the addition under `[Unreleased]` in [`docs/moon/CHANGELOG.md`](../moon/CHANGELOG.md).
