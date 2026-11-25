# Game Design Document: Project Rogue Play

Scope and schedule live in [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md).

---

## 1. High Concept & Genre

Tactical card combat with two hooks:

- **(f) Allure meter:** a mutual duel meter whose thresholds change what cards and enemies do (`game/docs/rules-v0.md` §7–§8).
- **(c) Stance weaving:** each card has two faces and the duelist's stance picks which resolves.

`game/docs/decisions/HOOK-001.md` decides whether the two stay separate or fuse; `HOOK-FINAL.md` locks the final hook set ([ROADMAP](../moon/ROADMAP.md) §5). *(Fix 1, proposed, applied on the owner's blanket approval 2026-11-24.)*

**Hub and romance design inspiration (owner decision 2026-11-24).** The persistent hub follows a Hamlet-style model (two currencies, small capped power, a multi-room upgradable hub, vendors, character-unlock buildings, romance unlocks), expanded with the multi-room upgradable hub of *Ship of Fools* (Tendrils) and romance venues (Annex & Courtship). Free-grid base placement in the style of *Fallout 4* and *The Riftbreaker* is parked as a post-launch stretch only. Research: [`docs/planning/research/meta-economy/`](../planning/research/meta-economy/final.md) and [`docs/planning/research/romance/`](../planning/research/romance/final.md); spec: [`docs/planning/home-base-and-romance-spec-v0.md`](../planning/home-base-and-romance-spec-v0.md).

---

## 2. Core Pillars

1. **Stance weaving (hook c):** each card has two faces; the duelist's current stance picks which one resolves (aggression, parries, resource building).
2. **Allure as tactical risk (hook f):** the mutual Allure meter and its Composure / Neutral / Abandon bands turn flirtation into a resource to manage, not decoration.
3. **Persistent bonds and an upgradable Annex hub:** pair relationship meters and a multi-room home base carry progress between runs (§3.1, §3.3).
4. **Deterministic simulation:** seeded, data-driven C++20 rules engine, for reproducible replays and fast bot simulation. A replay is the canonical `rp-replay-header@1` record (seed, `rules_version`, `content_version`, `snapshot_hash` and the frozen `rp-profile@1` persistent profile, see `game/src/cpp/rules_core/profile.hpp` and `game/docs/rules-v0.md` §9), because `relationship >= n` cards make a seed alone insufficient. *(Fix 11, resolved by #163 and #167, applied on the owner's blanket approval 2026-11-24.)*

*(Pillars renumbered 1–4, Fix 1, proposed, applied on the owner's blanket approval 2026-11-24.)*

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

### 3.3 The Annex (home hub)

*Owner decision 2026-11-24 (Hamlet-style hub; romance Option 3 "Annex & Courtship", with full platonic parity).* "Camp" in older briefs means **The Annex**, the squad's persistent home between runs (in the vertical slice, a T0 camp screen: Command Table plus Parlour pair-meter board and Gallery). It is a multi-room upgradable hub with vendors, character-unlock buildings and romance unlocks. It uses two persistent currencies, separate from the run-only Conservatory marks: **Annex Scrip** (`points`, paid on a win and on a loss) and **Exam Seals** (`wins`, which unlock Ascension). Permanent power is small and capped, about +20–25% at a maxed hub (starting loadout plus room and decor comfort), offset by a steeper Ascension ladder; every number is **[H]** pending `rp_sim`. Save data is `rp-profile@1` (`game/src/cpp/rules_core/profile.hpp`), persisted atomically under `user://profile.json` (`game/scripts/ui/profile_store.gd`, `#182`), validated against hub data under `game/data/hub/{annex_wings,capped_power,ascension}.json` (`#175`/`#179`/`#181`), and surfaced in the T0 Annex camp screen (`game/scenes/ui/annex_camp.tscn`, `#176`/`#185`). Full design: [`docs/planning/home-base-and-romance-spec-v0.md`](../planning/home-base-and-romance-spec-v0.md) §2–§4. *(Fix 6, resolved by #163, #167, #175–#185; updated 2026-11-25.)*

---

## 4. Content Tiers

Every asset carries a tier tag:
- **T0 (safe for work):** no adult content. Used for the UI, menus, icons, environments and other innocuous assets. These stay T0 even though characters and cards start at T1.
- **T1 (highly suggestive):** alluring poses, flirtation, romance, kisses, close bodies, revealing outfits and lingerie, with coverage from clothing, drapes or the pose itself. No nudity.
- **T2 (fully explicit):** everything in T1, plus full nudity and explicit sexual content between consenting adult characters, including strap-ons and other toys, and kinks such as BDSM.

**Distribution (owner decision 2026-11-24, supersedes the 2026-11-12 base-game wording).** Every scene is built as a layered slot: a mandatory T1 layer plus an optional T2 overlay on the same composition, so a missing T2 layer never blocks meters, unlocks or Annex Scrip. On Steam, T1 ships in the base game; T2 ships as a separate Steam DLC depot, with an off-Steam uncensored backup. Rationale and store rules: [`docs/planning/steam-adult-dlc-research.md`](../planning/steam-adult-dlc-research.md); layered slots: [`docs/planning/home-base-and-romance-spec-v0.md`](../planning/home-base-and-romance-spec-v0.md) §5.2. *(Fix 4.)*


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
