# Game Design Document: Project Rogue Play

Scope and schedule live in [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md).

---

## 1. High Concept & Genre

An NSFW, Steam-only, anime-style roguelike deckbuilder. Tactical card combat with two hooks: **adult content as a mechanic** and **stance-weaving duelists**. Mobile waits until after 1.0.

---

## 2. Core Pillars

1. **Stance weaving (hook c):** each card has two faces; the duelist's current stance picks which one resolves (aggression, parries, resource building).
2. **Adult content as a mechanic (hook f):** an **Allure** meter (0–10) and **Composure/Abandon** states in the rules core trigger threshold events.
3. **One game:** explicit content ships in the base game and may affect play. No Adults-Only DLC, no second presentation.
4. **Deterministic simulation:** seeded, data-driven C++20 rules engine, for reproducible replays and fast bot simulation.

---

## 3. Gameplay Mechanics

### 3.1 Combat Flow
- **Turn:** draw, read enemy intents, spend energy on cards or a stance change, end turn.
- **Stance:** switching changes card values, added effects and defence without growing the deck.
- **Allure (0–10):** crossing a threshold emits an event (e.g. `allure_threshold_crossed`) that empowers cards, drains composure, or changes enemy tactics.
- **Relationship meter:** one per pair of playable characters, persistent across runs, filled by fighting together. Thresholds unlock pair combos and story scenes. A full meter plus a pair-specific side-quest unlocks the pair's strongest combos while both are in overdrive. Template pair: Charlotte and Scarlett, whose side-quest is defeating Thalassa ([`character_2_brief.md`](characters/character_2_brief.md) §2.3).

### 3.2 Card & Deck Architecture (Month-One Prototype)
- **Deck:** 20 cards per prototype: 12 shared primitives (Strike, Block, Draw, Energy gain, Status application) and 8 hook cards (stance shifts or Allure actions).
- **Starting deck:** 10 cards.
- **Encounters:** 3 standard enemies and 1 elite per run (5–6 fights).

---

## 4. Content Tiers

Every asset carries a tier tag:
- **T0:** no adult content (UI frames, system text, card frames, icons, store and marketing images). A manifest tag only; there is no T0 cut of the game (ROADMAP D8). Everything else, cards and enemies included, is at least T1.
- **T1 (suggestive):** suggestive poses, flirtation, romance.
- **T2 (explicit):** explicit illustrations and text, in the base game.

A validator still rejects a T2 asset unless `depot` is `dlc`; it predates the base-game decision and has not been changed.

**Characters** are 18–60 with adult faces and proportions. Every scene shows explicit consent. Cute and hot are both pillars, but nothing childlike: no chibi proportions, school settings, schoolchild styling or minor-coded traits.

---

## 5. Scope & Release Targets

- **Demo:** 2–3 characters, 35–45 cards each, 1 full stage with its boss, 3 bosses built for later three-stage experiments ([`enemy_bible.md`](bibles/enemy_bible.md)), English only.
- **Launch:** 36 characters ([ROADMAP](../moon/ROADMAP.md) D9), localized to Simplified Chinese, Korean and Japanese (MT plus review).

---

## 6. Higher difficulty: duo bosses (proposal)

> **Status:** proposal. Not a roadmap item or encounter data, and no numbers are set. The two pairings below are owner decisions; which stages and tiers use them is **TBD**. Fight notes: [`enemy_bible.md`](bibles/enemy_bible.md) §6.3. Story: [`lore_bible.md`](bibles/lore_bible.md).

### Goal

Harder runs change what you fight, not only the numbers (unlike Slay the Spire's stat-scaling ascension).

### Rule

On higher tiers, some or all stage-end bosses become duos of bosses met on lower tiers or earlier stages. Which stages, how many fights, and the tier list are **TBD**.

### Pairings

The Twin Sovereigns, Vaelen and Nyxara, are already a native duo ([`enemy_bible.md`](bibles/enemy_bible.md) §6.2) and could template a two-body boss (**proposal**).

- **Nyxara with Thalassa**, her branded, willing favourite.
- **Vaelen with Aster:** canon scientific collaboration. Aster, a wild PhD employed by the Conservatory, will do anything for knowledge; Vaelen, a disreputable doctor, feeds her findings.

### Open questions

- How do HP and intent pacing work with two bosses?
- Shared phases, or one set each?
- Partner synergy or combo mechanics?
- Different rewards for a duo?
- How are pairings chosen?
- How does a duo stay readable on screen?
