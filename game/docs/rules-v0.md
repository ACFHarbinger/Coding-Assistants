# rules-v0 — Core Rules and Grammar Specification

Status: APPROVED — owner answers recorded 2026-10-12 (section 7). Implement from this file; the answers override the drafter's options.

**Content tiers, 2026-11-12 (owner):** §4.1 and §5. Explicit adult content is allowed in the Steam/PC base game and may affect gameplay. The DLC-only T2 rule is superseded. No number in this file was changed.

**Context & Scope Authority:**
This document defines the baseline game rules, effect grammar, and mechanic definitions for Project Rogue Play.
All contents are derived strictly from [`docs/moon/ROADMAP.md`](../../docs/moon/ROADMAP.md) v1.3 (§1, §2, §3, §4) and the kept skeleton documented in [`KEEP-WIPE-001.md`](decisions/KEEP-WIPE-001.md).
Any mechanic, number, or rule not established in the roadmap is marked for owner decision and collected in [Section 6: Open questions for the owner](#6-open-questions-for-the-owner) under GitHub issue #25.

---

## 1. Overview and Month-One Prototype Scope

As defined in [`docs/moon/ROADMAP.md` §1 and §2](../../docs/moon/ROADMAP.md#L14-L63):
- **Genre & Platform:** Anime roguelike deckbuilder for desktop (Steam) first.
- **Architecture:** Pure deterministic C++20 simulation core (`rules_core`) without Godot dependencies, with Godot 4.7.2 presentation client via GDExtension (`RulesCore`).
- **Encounters & Scope for Month One (D3):**
  - **Characters:** 1 playable character for the month-one prototypes. The demo plan is now 2–3 characters ([`ROADMAP.md` §1 and D6](../../docs/moon/ROADMAP.md)); rules code should not assume a single player (`ROSTER-COOP-001`).
  - **Deck Size:** 20 cards per prototype ([`ROADMAP.md` §2 D3](../../docs/moon/ROADMAP.md#L52-L57)).
    - 12 shared primitives: Strike, Block, Draw, Energy, one status primitive (Weak), plus Feint, Parry, Advance, Withdraw, Focus, Pressure and Recover (Q20, locked 2026-10-13).
    - 8 hook cards: specific to Prototype A (Allure) or Prototype B (Stance).
  - **Starting Deck:** 10 cards ([`ROADMAP.md` §2 D3](../../docs/moon/ROADMAP.md#L53)).
  - **Encounter Structure:** 3 enemies and 1 elite encounter over a 5–6 fight run ([`ROADMAP.md` §2 D3](../../docs/moon/ROADMAP.md#L53)).
  - **Prototypes:**
    - **P-A Allure:** Tests Hook (f) (adult content as a gameplay mechanic).
    - **P-B Stance:** Tests Hook (c) (stance-weaving duelist).

---

## 2. Turn Structure

Combat flow combines the grey-box fight scene specification ([`docs/moon/ROADMAP.md` §4 Week 2, line 156](../../docs/moon/ROADMAP.md#L156)) and deck parameters ([`docs/moon/ROADMAP.md` §2 D3, lines 52–57](../../docs/moon/ROADMAP.md#L52-L57)):

### 2.1 Established Elements from Roadmap
- **Hand:** Player holds an active hand of cards drawn from their deck.
- **Energy:** Player has energy to spend on playing cards.
- **Enemy Intent:** The combat scene exposes telegraphed enemy intents.
- **Player Phase:** Player plays cards by spending energy and may trigger actions.
- **End Turn:** Player triggers end of turn, which transitions the game state and advances the turn counter in `rules_core`.

### 2.2 Turn Lifecycle & Unresolved Rules
1. **Round Start / Draw Phase:**
   - Draw cards from draw pile into hand.
   - Starting hand size and cards drawn per turn: TBD (owner) — see Question 1.
   - Energy replenishment and pool behavior: TBD (owner) — see Question 2.
2. **Player Action Phase:**
   - Player plays available cards matching energy costs and conditions.
   - Enemy intents remain telegraphed during player decision-making.
3. **Turn End Phase:**
   - Player triggers `EndTurn` action.
   - Hand discard timing (whether unplayed cards are discarded or retained): TBD (owner) — see Question 3.
   - Defense/Block expiration timing (whether block clears at round start, turn end, or persists): TBD (owner) — see Question 4.
4. **Enemy Action Phase:**
   - Enemy executes telegraphed intent(s).
   - Execution order across multiple enemies (sequential vs simultaneous): TBD (owner) — see Question 5.

---

## 3. Effect Grammar

Card effects and rules transitions are evaluated deterministically in C++20 `rules_core`.
The effect grammar components are defined in [`docs/moon/ROADMAP.md` §4 Week 1, line 133](../../docs/moon/ROADMAP.md#L133) as `(target, amount, condition, trigger)`.

### 3.1 Grammar Component Matrix

| Component | What it means | Roadmap source line | Open questions |
| --- | --- | --- | --- |
| `target` | Identifies the entity or set of entities to which the effect is applied (e.g. self, single enemy, all enemies). | [`docs/moon/ROADMAP.md:133`](../../docs/moon/ROADMAP.md#L133) (Week 1); see also [§2 D3, line 53](../../docs/moon/ROADMAP.md#L53) (3 enemies, 1 elite). | Target selection modes across encounters: TBD (owner) — see Question 6. |
| `amount` | The numerical magnitude or evaluation expression of the effect (e.g. damage points, block points, cards drawn, energy gained, meter delta). | [`docs/moon/ROADMAP.md:133`](../../docs/moon/ROADMAP.md#L133) (Week 1); [§2 D3, line 52](../../docs/moon/ROADMAP.md#L52) (primitives); [§3, line 84](../../docs/moon/ROADMAP.md#L84) (Allure 0–10). | Static integers vs dynamic scaling expressions: TBD (owner) — see Question 7. |
| `condition` | A state prerequisite or boolean predicate evaluated against `rules_core` state that must be satisfied for the effect (or card face) to execute. | [`docs/moon/ROADMAP.md:35-37`](../../docs/moon/ROADMAP.md#L35-L37) (stance picks face; Allure/Composure tension); [`§3, line 84-86`](../../docs/moon/ROADMAP.md#L84-L86) (Composure/Abandon; cards that read them); [`§4, line 133`](../../docs/moon/ROADMAP.md#L133). | Permitted condition expression grammar: TBD (owner) — see Question 8. |
| `trigger` | The lifecycle event or execution timing that initiates the evaluation of the effect (e.g. on card play, on turn start/end, or when a threshold event fires). | [`docs/moon/ROADMAP.md:85`](../../docs/moon/ROADMAP.md#L85) (`allure_threshold_crossed`); [`§4, line 133`](../../docs/moon/ROADMAP.md#L133); [`§4, line 156`](../../docs/moon/ROADMAP.md#L156) (`play and end turn`). | Trigger timing lifecycle in v0: TBD (owner) — see Question 9. |

### 3.2 Card Primitives & Hook Cards (D3)
As specified in [`docs/moon/ROADMAP.md` §2 D3, lines 52–57](../../docs/moon/ROADMAP.md#L52-L57), each 20-card prototype deck comprises:
- **12 Shared Primitives** (roadmap D3 gives the count and names five: strike, block, draw, energy, one status):
  - `Strike`: Deals damage to target entity.
  - `Block`: Adds defensive guard against incoming damage.
  - `Draw`: Draws card(s) from draw pile into hand.
  - `Energy`: Grants combat energy to the current turn pool.
  - `Status`: Applies one shared status primitive effect. Specific status definition: TBD (owner) — see Question 10.
  - The other seven shared primitives (Q20, owner accepted 2026-10-13): Feint, Parry, Advance, Withdraw, Focus, Pressure and Recover. Costs and effects are locked as listed in [`docs/prototypes/PAPER-PROTOTYPE-CARDS.md`](../../docs/prototypes/PAPER-PROTOTYPE-CARDS.md#shared-primitives-12---used-by-both-p-a-and-p-b).
- **8 Hook Cards:**
  - In Prototype A (Allure): 8 cards reading or modifying the Allure meter and threshold states ([`ROADMAP.md` §4 Week 3, line 171](../../docs/moon/ROADMAP.md#L171)).
  - In Prototype B (Stance): 8 two-faced cards interacting with the stance flip mechanism ([`ROADMAP.md` §4 Week 3, line 172](../../docs/moon/ROADMAP.md#L172)).
- **Card Text & Localization:**
  - All card text, keywords, and player-facing strings must use translation keys in [`game/i18n/strings.csv`](../i18n/strings.csv); no hard-coded player-facing text in C++ or GDScript ([`ROADMAP.md` §4 Week 1, line 140](../../docs/moon/ROADMAP.md#L140)).

---

## 4. Allure Meter and Stance Definitions

### 4.1 Allure Meter (Hook f)
Established in [`docs/moon/ROADMAP.md` §3](../../docs/moon/ROADMAP.md) and [§4 Week 3](../../docs/moon/ROADMAP.md):
- **Core Principle:** The adult mechanic lives in the C++ `rules_core`. **Owner, 2026-11-12:** explicit content is part of the Steam/PC base game and may affect gameplay. The earlier sentence that rules and win rates are identical with or without an explicit DLC is superseded. The range below is unchanged.
- **Range:** Integer scale bounded from `0` to `10`.
- **States:** A binary character psychological/tactical state designated `Composure / Abandon`.
- **Events:** Emits discrete state events, notably `allure_threshold_crossed` and `meter_changed` ([`ROADMAP.md` lines 85, 173](../../docs/moon/ROADMAP.md#L85-L173)).
- **Card Interaction:** Cards read the meter value and test for composure/abandon state conditions.
- **Open Rules for Allure Meter:**
  - Starting Allure value at combat start: TBD (owner) — see Question 11.
  - Threshold values for `allure_threshold_crossed` and state transitions: TBD (owner) — see Question 12.
  - Meter adjustment direction and turn decay behavior: TBD (owner) — see Question 13.
  - Boundary consequences at 0 and 10: TBD (owner) — see Question 14.
  - Entity ownership of meter (player vs enemy vs shared duel meter): TBD (owner) — see Question 15.

### 4.2 Stance-Weaving System (Hook c)
Established in [`docs/moon/ROADMAP.md` §2 D1, lines 34–41](../../docs/moon/ROADMAP.md#L34-L41) and [§4 Week 3, line 172](../../docs/moon/ROADMAP.md#L172):
- **Core Principle:** The duelist possesses a binary combat state that changes card functionality without inflating deck size.
- **Two-Faced Cards:** Every card has two faces; the active stance determines which face evaluates.
- **Interface Requirement:** Both faces must be visible in the Godot UI without requiring hover inspection ([`ROADMAP.md` §4 line 172](../../docs/moon/ROADMAP.md#L172)).
- **Potential Fusion (Month-One Gate G4 / HOOK-001):** The Allure meter may drive the duelist's stance in a combined system ([`ROADMAP.md` §4 line 189](../../docs/moon/ROADMAP.md#L189)).
- **Open Rules for Stance System:**
  - Names of the two binary stances: TBD (owner) — see Question 16.
  - Default starting stance at encounter start: TBD (owner) — see Question 17.
  - Stance transition mechanism and action cost: TBD (owner) — see Question 18.
  - Passive stance modifiers (if any): TBD (owner) — see Question 19.

---

## 5. Content Tiers and Adult-by-Design Rules

Citing [`docs/moon/ROADMAP.md` §3](../../docs/moon/ROADMAP.md):

### 5.1 One rules core
- **One simulation:** The C++ `rules_core` is the only rules implementation. Replays stay byte-identical for the same seed. **Owner, 2026-11-12:** there is not a second presentation whose install leaves the numbers unchanged. This note does not change any number in this file.
- **Event-Keyed Presentation:** Presentation layers bind to neutral `rules_core` event IDs (e.g. `allure_threshold_crossed`).

### 5.2 Content Tiers (T0 / T1 / T2)
Every visual and narrative asset must carry a tier tag in the project content manifest:
- **T0 (Neutral asset tag):** assets with no adult content: core UI frames, system text, card layout frames, icons, store-page and marketing images. A manifest tag only. **Owner, 2026-11-12: everything else is T1 at minimum, cards and enemies (constructs included) among them.** There is no T0 cut of the game and no rule or card is designed to work with the suggestive layer removed (owner, 2026-11-10; ROADMAP D8).
- **T1 (Suggestive):** Flirtation and romance-coded text, suggestive character portraits, costume adjustments, and suggestive scene cards in the Steam/PC base game.
- **T2 (Explicit):** Explicit illustrations, scene variants, and text in the Steam/PC base game. Explicit content may affect gameplay (owner, 2026-11-12). The earlier rule that T2 is an Adults-Only DLC and adds no cards, no mechanics, and no numerical differences is superseded.
- **Enforcement:** A validator check that rejects a T2 asset unless `depot` is `dlc` is still in the tree. This documentation pass does not change that check.

### 5.3 Adult-by-Design Standard (Roadmap §3)
All assets and narrative content must adhere to these mandatory standards from day one:
1. **Adult Characters Only:** Every character is clearly an adult in visual construction and narrative lore.
2. **No Minor Coding:** Strictly no school settings, school uniforms, or minor-coded visual/personality traits.
3. **Explicit Consent:** Consent is unambiguous and explicit in every scene and narrative interaction.
4. **Payment & Platform Policy Compliance:** Strict prohibition of any theme or imagery on payment processor or card-network prohibited lists (Mastercard/Visa mature content standards).

---

## 6. Open questions for the owner

This section numbers every design item marked above. **The Option A / Option B choices are the drafter's proposals, not roadmap content.** The roadmap does not decide these items. Where an option contains a number (for example, a starting Allure value), that number is a proposal too.

The roadmap was checked for the names of cards, enemies and stances; none are given here beyond those the roadmap uses.

1. **Starting hand size and per-turn draw count**
   - Option A: Fixed draw count per turn from draw pile (e.g. draw N cards each turn; discard pile reshuffled into draw pile when empty).
   - Option B: Draw-to-hand-capacity (draw cards at turn start until hand reaches N cards).

2. **Energy allocation and carry-over per turn**
   - Option A: Fixed energy reset per turn (energy replenishes to base pool each turn; unspent energy is lost).
   - Option B: Energy banking (unspent energy carries over into subsequent turns up to a defined cap).

3. **Hand discard timing at end of turn**
   - Option A: Mandatory end-of-turn discard (all unplayed cards in hand are discarded when player triggers `EndTurn`).
   - Option B: Hand retention (unplayed cards are retained in hand into the next turn).

4. **Block / defense expiration timing**
   - Option A: Round start expiration (block clears at start of player turn before cards are drawn).
   - Option B: Round end expiration (block clears at end of round after all enemy intents execute).

5. **Enemy intent resolution order**
   - Option A: Sequential resolution (enemies execute their telegraphed actions one by one in encounter order).
   - Option B: Simultaneous resolution (all enemy actions resolve in a unified enemy combat step).

6. **Target component selection modes**
   - Option A: Explicit targeting modes (`Self`, `SingleEnemy`, `AllEnemies`, `RandomEnemy`).
   - Option B: Positional targeting modes (`Self`, `FrontEnemy`, `AllEnemies`).

7. **Amount component calculation format**
   - Option A: Flat integer constants only in v0 card definitions.
   - Option B: Formula expressions supporting state scaling (base amount plus dynamic scaling from Allure meter or stance).

8. **Condition component evaluation grammar**
   - Option A: Simple equality and threshold checks (`Stance == X`, `Allure >= threshold`, `State == Composure|Abandon`).
   - Option B: Composite boolean expressions combining stance and meter conditions with logical `AND` / `OR`.

9. **Trigger component lifecycle timing**
   - Option A: Strictly `OnPlay` for v0 cards (effects evaluate immediately when the card is played).
   - Option B: `OnPlay` plus passive lifecycle triggers (`OnTurnStart`, `OnTurnEnd`, `OnThresholdCrossed`).

10. **Shared status primitive definition**
    - Option A: Damage modifier status (e.g. multiplier or flat adjustment to damage dealt or received).
    - Option B: Turn-based periodic tick status (e.g. damage applied at turn start or turn end).

11. **Initial Allure meter value at combat start**
    - Option A: Starts at 0 (minimum baseline) at the beginning of each encounter.
    - Option B: Starts at 5 (neutral midpoint of the 0–10 scale) at the beginning of each encounter.

12. **Allure threshold values and Composure/Abandon transitions**
    - Option A: Single binary midpoint threshold (Allure below threshold is Composure; at or above threshold is Abandon).
    - Option B: Tiered bands (lower band is Composure, middle band is Neutral, upper band is Abandon).

13. **Allure meter adjustment direction and turn decay**
    - Option A: Explicit deltas only (Allure increases or decreases solely via card effects and enemy actions; no passive decay).
    - Option B: Passive turn decay (Allure decays by 1 toward baseline each turn end).

14. **Allure boundary consequences at 0 and 10**
    - Option A: Hard clamp (meter is clamped within [0, 10] with no automatic combat termination).
    - Option B: Climax/Break event (reaching 10 emits a special threshold event triggering composure loss or encounter climax).

15. **Allure meter entity ownership**
    - Option A: Player-owned meter (tracks player's composure and tactical vulnerability).
    - Option B: Mutual duel meter (a single shared tension meter representing the duel dynamic between player and opponent).

16. **Binary Stance naming convention**
    - Option A: Tactical combat stances (e.g. Stance 1 / Stance 2, or Offensive / Defensive).
    - Option B: Thematic duelist stances reflecting Hook (f) (e.g. Composure / Abandon).

17. **Default starting stance at encounter start**
    - Option A: Fixed primary stance (player always starts combat in Stance 1).
    - Option B: Persistent stance (player begins in whichever stance combat ended previously, or chosen in loadout).

18. **Stance switching mechanism and cost**
    - Option A: Card-driven flip (playing specific cards or specific faces triggers the stance flip).
    - Option B: Dedicated player action (player may spend energy or use a free action once per turn to switch stances).

19. **Passive stance properties**
    - Option A: Pure card-face selector (stances have no passive stat modifiers; they only determine which card face executes).
    - Option B: Innate passive stat modifier (each stance applies an innate passive modifier to damage dealt or block gained).

20. **Remaining shared primitives (7 of 12)**
    - The roadmap (D3) names five of the twelve shared primitives. The owner decides the other seven, or the count changes.
    - Option A: Keep 12 and name the rest here before week 2.
    - Option B: Reduce the shared set and state the new count in D3 (a roadmap change).
    - **Resolved 2026-10-13:** Option A. The seven are Feint, Parry, Advance, Withdraw, Focus, Pressure and Recover (see §7, row 20).

---

## 7. Owner decisions (2026-10-12)

The owner's answers. Where an answer says "Both", the rule supports both forms and the card or character chooses.

| # | Question | Decision |
| --- | --- | --- |
| 1 | Starting hand and draw count | A: fixed draw count per turn from the draw pile |
| 2 | Energy carry-over | A: energy resets each turn. B (banking) is available through an artifact or relic |
| 3 | End-of-turn discard | A: unplayed cards are discarded, except cards with a retain ability (innate or added) |
| 4 | Block expiration | Same as 3: block timing follows the card and retain rules; default is A (round start) |
| 5 | Enemy resolution order | A: sequential, in encounter order |
| 6 | Target modes | Both, depending on the card and character |
| 7 | Amount format | B: formula expressions with state scaling |
| 8 | Condition grammar | Both: simple checks and AND/OR combinations |
| 9 | Trigger timing | B: `OnPlay` plus passive triggers (`OnTurnStart`, `OnTurnEnd`, `OnThresholdCrossed`) |
| 10 | Shared status primitive | Both: damage modifier and turn-based tick |
| 11 | Initial Allure | Starts at 0 in every encounter. Items or character abilities can raise it |
| 12 | Allure thresholds | B: tiered bands (Composure, Neutral, Abandon) |
| 13 | Allure adjustment and decay | Both: explicit deltas, and passive decay where a rule or item provides it |
| 14 | Boundary at 0 and 10 | B: reaching 10 emits a climax or break event |
| 15 | Allure ownership | B: a mutual duel meter shared by player and opponent |
| 16 | Stance names | B: thematic names reflecting hook (f), e.g. Composure / Abandon |
| 17 | Starting stance | A (fixed primary stance), or chosen in the loadout. **Open: decide whether the loadout exists** |
| 18 | Stance switching | A: card-driven flip (specific cards or faces trigger the flip) |
| 19 | Passive stance properties | B: each stance has an innate passive modifier |
| 20 | Remaining 7 shared primitives | A: **resolved 2026-10-13.** Feint, Parry, Advance, Withdraw, Focus, Pressure and Recover, with the costs and effects in `docs/prototypes/PAPER-PROTOTYPE-CARDS.md` |
| 21 | Enemy block lifetime | Block is removed at the start of the owning side's next turn, unless another effect keeps it. Player block clears at the start of the player's turn. Enemy block granted during the enemy phase survives the player's turn and clears at the start of the enemy's next turn |

Open follow-ups: the loadout (17) and the energy-banking artifact or relic list (2). Q20 was resolved on 2026-10-13.

## 8. Prototype decisions (owner approved 2026-10-13)

- Heal restores the player's HP and stops at the encounter's starting HP.
- Discard n discards the last n cards in hand. The paper rule lets the player choose; the prototype does not.
- Exhaust removes that card from the fight. It does not enter the discard pile.
- FocusNextAttack n adds n to the next Damage effect this turn, then is spent. Unused focus clears at end of turn.
- RemoveBlock n reduces one enemy's block, expiring block first, then retained block.
- GainEnergyNextTurn n adds n energy on the next turn start, after the usual reset, then clears.
- climax_fired is a fight-level flag, set when Allure reaches 10, and it stays set. It is part of the snapshot.
- no_hit_last_enemy_phase is set at the end of each enemy phase. It is false when the player's HP decreased during that phase. It starts true.
- Climax/Break: when Allure reaches 10, every living enemy skips its next intent once, and the meter becomes 5. Reaching 10 emits `Climax`; the skip emits `IntentSkipped`; the drop emits `MeterChanged`.
- Weak is `status_damage_mod` with `turns`. The amount is a percent (Weak is -25, so 25% less) for that many of the actor's turns. A flat mod without `turns` is unchanged. An enemy `weak` intent applies that same Weak to the player.
- Enemy `intent_cycle` is a list of steps indexed by the fight turn and looping. A step is one action or a list of actions (`attack`, `block`, `weak`, `charge`). `times` repeats an action, so Attack 5×2 is one attack action with `times` 2. A single `intent` with no cycle still repeats every turn.

## 9. Run structure (prototype)

Accepted by the owner as the prototype default on 2026-10-14; it can change later. A P-A run is three fights in order (E1 Sparring Partner, E2 Street Duelist, E3 Twin Blades) from one run seed. Each fight's seed is derived from that run seed and the fight index through SplitMix64, so one seed replays the whole run.

Between fights: player HP carries over; block, energy, Allure, stance and piles reset; the deck is the same 24 cards; there are no rewards and no healing. A loss ends the run. Winning the third fight wins the run.
