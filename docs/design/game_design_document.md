# Game Design Document: Project Rogue Play

*Authoritative design specifications for Project Rogue Play, derived from [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md).*

---

## 1. High Concept & Genre

**Project Rogue Play** is an anime roguelike deckbuilder developed for desktop (Steam) first. The game combines tactical card combat with two complementary gameplay hooks: an **adult content gameplay mechanic** and a **stance-weaving duelist system**.

Mobile platforms (Android/iOS) are dormant and deferred until after the desktop 1.0 release.

---

## 2. Core Pillars

1. **Tactical Stance Weaving (Hook c):** Cards feature two distinct faces. The duelist's active combat stance dictates which face executes, allowing dynamic shifts between offensive aggression, tactical parries, and resource building.
2. **Adult Content as a Mechanic (Hook f):** Character interactions and psychological pressure are modeled mathematically in the rules core via an **Allure** meter (0–10) and **Composure/Abandon** states, triggering tactical threshold events.
3. **One Rules Core, Two Presentation Tiers:** The simulation math, card effects, and win-rates are identical across all editions:
   - **M-Rated Base Game:** Complete suggestive presentation (portraits, dialogue, flirtation framing) meeting mainstream store requirements.
   - **Steam Adults-Only DLC:** Optional presentation pack providing explicit scene variants and illustrations keyed to the same event IDs.
4. **Deterministic Simulation:** The entire combat rules engine is deterministic, seeded, and data-driven in C++20, supporting reproducible replays and high-throughput bot simulation.

---

## 3. Gameplay Mechanics

### 3.1 Combat Flow
- **Turn Structure:** Player draws cards, assesses enemy intents, spends energy to play cards or change stance, and ends the turn.
- **Stance Dynamics:** Switching stance modifies card values, added effects, and defensive postures without bloating deck size.
- **Allure Meter:** Tracks tactical vulnerability and attraction (0–10). Crossing thresholds emits events (e.g. `allure_threshold_crossed`) that empower certain cards, penalize composure, or alter enemy tactics.
- **Relationship Meter (owner, 2026-11-10):** one per pair of playable characters, persistent across runs. It fills when they fight together; its thresholds unlock pair combos and story scenes, and a full meter plus a pair-specific mini side-quest unlocks the pair's strongest combos when both are in their overdrive at once (for Charlotte and Scarlett the side-quest is defeating Thalassa). First pair and template: Charlotte and Scarlett ([`character_2_brief.md`](character_2_brief.md) §2.3).

### 3.2 Card & Deck Architecture (Month-One Prototype)
- **Deck Size:** 20 cards per prototype:
  - 12 shared primitives: Strike, Block, Draw, Energy gain, Status application.
  - 8 hook cards: Stance-shifting cards or Allure-interacting actions.
- **Starting Deck:** 10 cards.
- **Encounter Scope:** 3 standard enemies and 1 elite encounter per prototype run (5–6 fights total).

---

## 4. Content Tiers & Adult-by-Design Rules

All narrative and visual assets are tagged by content tier:
- **T0 (Neutral asset tag):** assets with no adult content at all: UI frames, system text, card frames, icons, constructs, and store-page or marketing images. It is a manifest tag only. **There is no T0 cut of the game** (owner decision, 2026-11-10; ROADMAP D8).
- **T1 (Suggestive):** Base-game M-rated assets (suggestive poses, flirtation dialogue, romance themes). This is the game.
- **T2 (Explicit):** Explicit illustrations and text variants restricted exclusively to the Steam Adults-Only DLC depot.

**The suggestive layer is core, not optional.** Mechanics, cards and enemies may depend on it in text and art, and nothing is designed so that it still works with that layer removed. A clean cut for other platforms (mobile, stricter consoles) is not a goal: it would tie every mechanic to a version of the game nobody is asked to want, and the market it reaches would not buy a suggestive-encounter deckbuilder anyway. Players choose between T1 and T2, with or without nudity, and both play the identical game: T1 and T2 differ only in presentation, never in cards or numbers.

### Adult-by-Design Standard
- All characters are clearly adults in design and text.
- Explicit consent is present in all interactions.
- No school settings or minor-coded traits.
- Compliance with platform policies and payment processor standards.

---

## 5. Scope & Release Targets

- **Demo:** 2–3 characters, 35–45 cards each, 1 full stage with its boss, 3 bosses developed for later three-stage experiments (see [`enemy_bible.md`](enemy_bible.md)), English only.
- **First Paid Release:** 3–5 characters (range set by the measured cost per character).
- **Version 1.0:** 4–6 characters, full localized campaign (Simplified Chinese, Korean, Japanese via MT plus review).
