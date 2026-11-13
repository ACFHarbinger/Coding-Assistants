# Game Design Document: Project Rogue Play

*Authoritative design specifications for Project Rogue Play, derived from [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md).*

*Content tiers, 2026-11-12 (owner):* explicit adult content is allowed in the Steam/PC base game and may affect gameplay. §2 pillar 3, §4, and §6 record that note.

---

## 1. High Concept & Genre

**Project Rogue Play** is an anime roguelike deckbuilder developed for desktop (Steam) first. The game combines tactical card combat with two complementary gameplay hooks: an **adult content gameplay mechanic** and a **stance-weaving duelist system**.

Mobile platforms (Android/iOS) are dormant and deferred until after the desktop 1.0 release.

---

## 2. Core Pillars

1. **Tactical Stance Weaving (Hook c):** Cards feature two distinct faces. The duelist's active combat stance dictates which face executes, allowing dynamic shifts between offensive aggression, tactical parries, and resource building.
2. **Adult Content as a Mechanic (Hook f):** Character interactions and psychological pressure are modeled mathematically in the rules core via an **Allure** meter (0–10) and **Composure/Abandon** states, triggering tactical threshold events.
3. **One game, adult mechanics included (owner, 2026-11-12):** Explicit adult content is allowed in the Steam/PC base game and may affect gameplay. There is not a separate Adults-Only DLC, and not two presentations of the same deckbuilder. The simulation stays deterministic and data-driven (pillar 4). T0 remains a manifest tag for assets with no adult content.
4. **Deterministic Simulation:** The entire combat rules engine is deterministic, seeded, and data-driven in C++20, supporting reproducible replays and high-throughput bot simulation.

---

## 3. Gameplay Mechanics

### 3.1 Combat Flow
- **Turn Structure:** Player draws cards, assesses enemy intents, spends energy to play cards or change stance, and ends the turn.
- **Stance Dynamics:** Switching stance modifies card values, added effects, and defensive postures without bloating deck size.
- **Allure Meter:** Tracks tactical vulnerability and attraction (0–10). Crossing thresholds emits events (e.g. `allure_threshold_crossed`) that empower certain cards, penalize composure, or alter enemy tactics.
- **Relationship Meter (owner, 2026-11-10):** one per pair of playable characters, persistent across runs. It fills when they fight together; its thresholds unlock pair combos and story scenes, and a full meter plus a pair-specific mini side-quest unlocks the pair's strongest combos when both are in their overdrive at once (for Charlotte and Scarlett the side-quest is defeating Thalassa). First pair and template: Charlotte and Scarlett ([`character_2_brief.md`](characters/character_2_brief.md) §2.3).

### 3.2 Card & Deck Architecture (Month-One Prototype)
- **Deck Size:** 20 cards per prototype:
  - 12 shared primitives: Strike, Block, Draw, Energy gain, Status application.
  - 8 hook cards: Stance-shifting cards or Allure-interacting actions.
- **Starting Deck:** 10 cards.
- **Encounter Scope:** 3 standard enemies and 1 elite encounter per prototype run (5–6 fights total).

---

## 4. Content Tiers & Adult-by-Design Rules

All narrative and visual assets are tagged by content tier:
- **T0 (Neutral asset tag):** assets with no adult content at all: UI frames, system text, card frames, icons, and store-page or marketing images. It is a manifest tag only. **Owner, 2026-11-12: everything else is T1 at minimum, cards and enemies (constructs included) among them.** **There is no T0 cut of the game** (owner decision, 2026-11-10; ROADMAP D8).
- **T1 (Suggestive):** Suggestive poses, flirtation dialogue, and romance themes in the Steam/PC base game.
- **T2 (Explicit):** Explicit illustrations and text in the Steam/PC base game (owner, 2026-11-12). The earlier rule that T2 lives only in a Steam Adults-Only DLC is superseded.

**Explicit adult content is part of play.** It may affect gameplay. The game is Steam/PC only. There is one game to support, not a deckbuilder with an optional explicit coat, and not two presentations to maintain. T0 stays a manifest tag. A validator check that still rejects a T2 asset unless `depot` is `dlc` was not changed in this documentation pass.

### Adult-by-Design Standard
- All characters are clearly adults in design and text.
- Explicit consent is present in all interactions.
- No school settings or minor-coded traits.
- Compliance with platform policies and payment processor standards.

---

## 5. Scope & Release Targets

- **Demo:** 2–3 characters, 35–45 cards each, 1 full stage with its boss, 3 bosses developed for later three-stage experiments (see [`enemy_bible.md`](bibles/enemy_bible.md)), English only.
- **First Paid Release:** 3–5 characters (range set by the measured cost per character).
- **Version 1.0:** 4–6 characters, full localized campaign (Simplified Chinese, Korean, Japanese via MT plus review).

---

## 6. Higher difficulty: duo bosses (proposal)

> **Status:** the higher-difficulty structure is a proposal from Afonso, 2026-11-12. Not a roadmap item, not encounter data, and not a lock. The Vaelen–Aster scientific collaboration, and the two lore-linked pairings below, are owner decisions the same day. Which stages use them is still **TBD**. No difficulty or ascension document exists under `docs/design/`; this section and [`enemy_bible.md`](bibles/enemy_bible.md) §6.3 are the record. Story context is in [`lore_bible.md`](bibles/lore_bible.md). Sentences he did not state are marked **proposal** or **TBD**. No numbers are set.

### Goal

Higher difficulty should change what you fight. Afonso: "in harder difficulty runs, some (or all) end stages have bosses which combine earlier-difficulty bosses, so harder runs aren't just stat changes, which is something I felt was a limitation in games like Slay the Spire." The contrast is with pure stat-scaling ascension in Slay the Spire, where the same fights return and only the numbers move.

### Rule

On higher difficulty tiers, some or all stage-end boss fights become duo fights. A duo pairs bosses the player met on lower tiers or in earlier stages: Afonso's "bosses which combine earlier-difficulty bosses." Which stages do this, and how many of the stage-end fights, is **TBD per tier**. The tier list is **TBD**.

### Template and pairings (proposal)

The Twin Sovereigns, Vaelen and Nyxara, are already a native duo ([`enemy_bible.md`](bibles/enemy_bible.md) §6.2). **Proposal:** that fight could serve as the template for a two-body stage-end boss.

**Lore-linked pairings (owner, 2026-11-12).** Two examples are on file. Which stages, how many fights, and the tier list remain **TBD**. The fight note is [`enemy_bible.md`](bibles/enemy_bible.md) §6.3. Story context is in [`lore_bible.md`](bibles/lore_bible.md).

- **Nyxara with Thalassa**, her branded and willing favourite.
- **Vaelen with Aster.** They have a canon scientific collaboration. Aster, a somewhat wild PhD employed by the Conservatory, is willing to do anything in the search for knowledge. Vaelen, in her work as a less-than-reputable medical doctor, feeds her interesting and useful findings. That collaboration is canon. It does not lock a stage, a difficulty tier, or a move list. Fight ideas for how they might share a battle are proposals in the enemy bible, not a lock.

### Open questions

Questions only. None of these is decided.

- How do HP and intent pacing work when two bosses share the fight?
- Do the two bosses share phases, or does each keep her own?
- Do partners have synergy or combo mechanics?
- Do rewards change for a duo fight?
- How are pairings chosen?
- How does a duo stay readable on screen?
