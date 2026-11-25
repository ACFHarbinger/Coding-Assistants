# Run Structure: Project Rogue Play

*A draft of how a run is laid out: stages, map nodes, rest, rewards, and the story beats that sit on that map. It does not replace the enemy bible, the lore bible, or the rules core.*

---

> **Status:** Draft, 2026-11-13. Not a lock. This file gathers what the GDD, the roadmap, the enemy bible, the lore bible, and `rules-v0.md` already say about a run, and puts proposals next to what they leave open. **Numbers marked [H] are hypotheses, not canon.** Open choices are `TODO(owner)` and sit in **Proposal (not canon)** boxes. Fight math, intent cycles, and card values stay in their source files. This document does not decide `HOOK-001`.
>
> **Intended repo path:** [`docs/design/run_structure.md`](run_structure.md).
>
> **Owner decisions this file records, and does not reopen:** explicit adult content is allowed in the Steam/PC base game (2026-11-12); one rest node per stage heals one third of max HP **[H]** (2026-11-10); a stage may have more than one elite, and **Dr. Verity Nightshade** is a random elite encounter (2026-11-12); Allure starts at 0 in every encounter, is a mutual duel meter, uses Composure / Neutral / Abandon bands, and emits Climax at 10 (`game/docs/rules-v0.md` §7–§8); energy banking is reserved for an artifact or relic (rules-v0 Q2). **Owner, 2026-11-13:** every run gets Thalassa's free warning, "I only ever saw one of them," at the stage-1 fight; after her defeat, a post-exam field note tells the capture before stage 3; Scarlett's barks are extra, not a gate. **Owner, 2026-11-13 (elites and later stages):** the Rose-Halo Prelate and Dr. Verity Nightshade can appear as elites after stage 1. How a later-stage roll is made stays open in §3. **Owner, 2026-11-13 (age range):** every character, enemies included, is 18–60. Existing character ages in this file stay. **Owner, 2026-11-18:** encounters may place 1–4 bodies; bosses may rotate per stage (the Circlet Guard rotates with Aster on stage 2); elites may be three pre-placed bodies, with nothing summoned; the Rose-Halo Prelate is 33; the human half of the Latch Pair is the Graft-Pavise Warden (renamed from Warder). Each run picks Aster or the Circlet Guard at random for stage 2; the Guard are Quicksilver Gallery officers. The Necromancer appears on stage 3.

> **Owner decisions 2026-11-24 (home hub; recorded here, not reopened).** **Supersedes** the 2026-11-12 base-game wording above for Steam: T1 ships in the Steam base game, T2 ships as a separate Steam DLC depot, with an off-Steam uncensored backup; scenes are layered slots (mandatory T1 layer plus optional T2 overlay), see [`game_design_document.md`](game_design_document.md) §4 and [`docs/planning/home-base-and-romance-spec-v0.md`](../planning/home-base-and-romance-spec-v0.md) §5.2. The squad's persistent home is **The Annex** (GDD §3.3; "camp" in older text means the Annex). Two persistent hub currencies, **Annex Scrip** (points, win or loss) and **Exam Seals** (wins, for Ascension), are separate from the run-only Conservatory marks of §5.4. Hub save data is `rp-profile@1` (`game/src/cpp/rules_core/profile.hpp`), persisted under `user://profile.json` (`game/scripts/ui/profile_store.gd`, `#182`) alongside validated hub data under `game/data/hub/{annex_wings,capped_power,ascension}.json` (`#175`/`#179`/`#181`). *(Fixes 4 and 6; updated 2026-11-25.)*

**Sources:** [`game_design_document.md`](game_design_document.md); [`enemy_bible.md`](bibles/enemy_bible.md) §2, §4–§6, §13; [`lore_bible.md`](bibles/lore_bible.md) §3, §8, §11; [`../moon/ROADMAP.md`](../moon/ROADMAP.md) D6, D7, §5, §9; [`../../game/docs/rules-v0.md`](../../game/docs/rules-v0.md) §4, §7–§9; [`../prototypes/PAPER-PROTOTYPE-CARDS.md`](../prototypes/PAPER-PROTOTYPE-CARDS.md); the three boss briefs; [`boss_voice_lines.md`](boss_voice_lines.md).

The current digital prototype run — three fights, no rewards, no healing, Allure and stance reset between fights (`rules-v0.md` §9, accepted 2026-10-14 as a prototype default) — is **not** this structure. It can change, and this file is where the full-run shape is drafted.

---

## Table of Contents

- [1. Purpose and canon rules](#1-purpose-and-canon-rules)
- [2. Act and stage layout](#2-act-and-stage-layout)
- [3. Map node types](#3-map-node-types)
- [4. Rest-node actions](#4-rest-node-actions)
- [5. Reward flow](#5-reward-flow)
- [6. Allure and Composure/Abandon in run pacing](#6-allure-and-composureabandon-in-run-pacing)
- [7. Thalassa's warning and the post-exam field note](#7-thalassas-warning-and-the-post-exam-field-note)
- [8. Duo-boss slotting](#8-duo-boss-slotting)
- [9. Vertical Slice (Planned Month 4, Built Months 5–8)](#9-vertical-slice-planned-month-4-built-months-58)
- [10. Open owner choices](#10-open-owner-choices)

---

## 1. Purpose and canon rules

This bible is a single place to read how a run is built: the three stages, the node types on the map, what a rest and a reward do, how Allure and stance reset or carry, where Thalassa's warning and field note land, how higher-difficulty duos might be slotted, and what the vertical slice (planned Month 4, built Months 5–8; [§9](#9-vertical-slice-planned-month-4-built-months-58)) is allowed to contain.

1. **Fight rules stay in the enemy bible.** Intent cycles, Brace, phases, pressure bands, and co-op scaling are not restated here as new facts. They are cited.
2. **Lore stays in the lore bible.** This file only places story beats on the map.
3. **`[H]` is not a lock.** Any count, heal fraction, price, or floor length proposed here is a hypothesis. The first human playtest and the simulator own the numbers, as in [`enemy_bible.md`](bibles/enemy_bible.md) §2 and §9.
4. **`TODO(owner)` stays open** until a dated owner decision. Proposal boxes are at most one or two short options, with a recommended pick, and are not implied as fact.
5. **The prototype default is a prototype.** `rules-v0.md` §9's three-fight, no-reward, no-heal run is the current digital default. The paper run (three standard enemies and one elite, five to six fights; ROADMAP D3 and the GDD §3.2) is the month-one hook test. Neither is the world structure.
6. **`HOOK-001` is not decided here.** Whether Charlotte keeps Allure, stance, both, or a fusion waits on playtests. This file describes how the two hooks, as they stand in rules-v0, interact with run pacing.

---

## 2. Act and stage layout

**Full game (owner, 2026-11-10; ROADMAP D7; [`enemy_bible.md`](bibles/enemy_bible.md) §2; [`game_design_document.md`](game_design_document.md) §5):** three stages, each ending in a boss. All three bosses are developed so the three-stage loop can be tested; a boss that fails the enemy bible's evidence tests is dropped to placeholder.

**Demo:** one full stage with its boss. That stage is **The Iron Conservatory**, and the boss is **Grand Arbiter Thalassa**.

**Documented stages:**

| Stage | Name | Lesson | Boss | Notes |
| --- | --- | --- | --- | --- |
| 1 (demo) | The Iron Conservatory | Form, Charge, block discipline; the exam that gathers every mob lesson | Grand Arbiter Thalassa, the Iron Tide | Documented encounter order in the enemy bible §2. Optional elite branch to the Rose-Halo Prelate. **Dr. Verity Nightshade** is a random elite, not a fixed step. After the boss, the post-exam field note (§7). Both elites can also appear after stage 1 (owner). |
| 2 | The Quicksilver Gallery | Stance exam | Aster Kensington, PhD, rotating with the Circlet Guard | Mob pool drafted in [`enemy_bible.md`](bibles/enemy_bible.md) §6.0 (names, ages, and HP **[H]**). The stage name stays. Vanity is retired. A stage theme word is still `TODO(owner)`; proposals are in [`lore_bible.md`](bibles/lore_bible.md) §11.2 and [`boss_2_brief.md`](characters/boss_2_brief.md) §9.6. The Circlet Guard is a rotating stage-2 boss, not a replacement for Aster; "Boss 4" is a design number, not a fourth stage ([`boss_4_brief.md`](characters/boss_4_brief.md)). Each run picks Aster or the Circlet Guard at random (owner). The contrast is deliberate: a squad of four women against one woman and her machines. The Guard are Quicksilver Gallery officers, and the lieutenants are both willing and bound. The Prelate and Verity can appear as elites here (owner). Not a demo fight until the party model exists. |
| 3 | The Sovereign Sanctum | Target exam and co-op exam | The Twin Sovereigns, Vaelen and Nyxara (The Flesh-Smiths) | Mob pool drafted in [`enemy_bible.md`](bibles/enemy_bible.md) §6.0, including the unlinked Latch Pair (Graft-Pavise Warden and Hook-Latch Retriever). Already a native two-body boss fight. The player arrives already warned by Thalassa (§7). The Necromancer (Elite 3) appears on this stage (owner). The Prelate and Verity can appear as elites here (owner). |

**Documented stage-1 encounter order** ([`enemy_bible.md`](bibles/enemy_bible.md) §2): Sparring Mannequin → Chime-Heart Bell → the Sabreur Pair (Verdigris Sabreur + Thrall) → Scissor-Glaive Dancer → Cord-Bound Bailiff → Ember-Retort Still, with an optional branch to the Rose-Halo Prelate (elite) → Boss 1. Encounters may place 1–4 bodies, with distinct silhouettes (a construct beside a human, never two of the same shape). The 1–4 cap is a guideline; owner decisions take precedence. That order is the teaching spine. It is not, by itself, a floor count.

**Pressure bands [H]**, from the enemy bible, for orientation only: mob 0.5–0.9, elite 1.0–1.4, boss 2.2–3.0 (unmitigated exposure ÷ player HP 40). Fight length targets [H]: mob 3–5 turns, elite 5–7, boss 8–12. One rest node per stage exists to answer the projected stage exposure.

`TODO(owner): how long a full-game stage is, and how the documented order sits on a branching map.`

> **Proposal (not canon).** Two options. Counts are **[H]**.
>
> 1. **A short branching map around the teaching spine.** About 8–12 nodes per stage, including rest, rewards, an elite branch, and the boss. The documented mobs are the pool and the first-run order; some fights may pair two bodies, as the bible already allows. The demo and the Month 4 slice can ship this shape.
> 2. **A longer, Slay-the-Spire-like act**, around 15+ floors, with mobs repeating and stepping up. Heavier content load. Better as a post-slice question.
>
> **Recommended:** option 1 for the demo, the slice, and the first three-stage tests. Option 2 can be revisited after the slice is in playtesters' hands.

> **Why defeated bosses and elites return each run (fix 5, owner decision 2026-11-24).** Once a boss or elite is defeated and recruited to the Annex (Verity, Aster, the Circlet Guard, the Cord-Bound Bailiff), later runs show them as **sparring examiners**: they test the squad methodically to prepare it for a **True Final Boss**, an endgame threat the squad is not yet meant to beat. In-run barks swap to examiner lines. Higher Ascension (unlocked with Exam Seals) means the examiners hold nothing back, and may pair up as the GDD §6 duo bosses. The True Final Boss is the **owner's own design** (with Codex and Grok Bot; owner, 2026-11-24) and is not designed here. Thalassa's confirmed staged guest-to-resident Annex arc is recorded in [`lore_bible.md`](bibles/lore_bible.md) §6.1.

---

## 3. Map node types

The node types below are the genre set this run needs. Fight, elite, rest, reward, and boss are already implied by the enemy bible and the owner's rest-node note. Shop, treasure-as-distinct-from-reward, and event are not designed in those sources.

| Node | What the sources already say | Open |
| --- | --- | --- |
| **Fight** | Standard mob encounter, one to four bodies with distinct silhouettes. Stage-1 pool is the named mobs in the enemy bible §2 (the Sabreur Pair is two bodies). Stage-2 and stage-3 pools are drafted in [`enemy_bible.md`](bibles/enemy_bible.md) §6.0 (names, ages, and HP **[H]**). The Latch Pair is a two-body fight (Graft-Pavise Warden and Hook-Latch Retriever) and stays unlinked until the twins' mechanic is confirmed (owner). The Circlet Guard may plant 1–4 bodies. | How often a multi-body fight appears. **[H]** |
| **Elite** | A stage may have more than one elite (owner). Stage 1 has the Rose-Halo Prelate as an optional branch, and **Dr. Verity Nightshade** as a **random elite encounter**, not a fixed step. Elites may be up to three pre-placed bodies; **Empress Michiko Kawashima, the Necromancer**, appears on stage 3, the Sanctum: a three-body elite (Michiko, Izumi Uma, and the hound planted together, nothing summoned). Visual draft on file; compact entry in [`enemy_bible.md`](bibles/enemy_bible.md) §5.0; brief: [`elite_2_brief.md`](characters/elite_2_brief.md). Her age is **40** (owner). The kit shape is owner-confirmed. HP and cycle amounts stay open. **Owner, 2026-11-13:** the Prelate and Verity can appear as elites after stage 1. | How a later-stage (or same-stage random) roll is made. `TODO(owner)` below. |
| **Event** | Not designed. | Whether the slice or the full game has events. `TODO(owner)` below. |
| **Rest** | "The stage has them." **One rest node per stage heals one third of max HP [H]** (owner). | Other rest actions, and the post-exam field note's seat. See [§4](#4-rest-node-actions) and [§7](#7-thalassas-warning-and-the-post-exam-field-note). |
| **Shop** | Not designed. Energy banking is reserved for an artifact or relic (rules-v0 Q2), which implies a relic economy later. | Currency, stock, and whether the Month 4 slice includes a shop. See [§5](#5-reward-flow). |
| **Treasure / reward** | "Reward nodes give cards as planned" ([`enemy_bible.md`](bibles/enemy_bible.md) §2). Boss card rewards are still `TODO(owner)` in each brief. | Pick size, rarity, artifacts on treasure vs elite vs boss. **[H]** |
| **Boss** | One stage-end boss per stage, as in §2. Higher-difficulty runs may replace some or all of those with duos ([§8](#8-duo-boss-slotting)). | Duo tiers, rewards. |

`TODO(owner): how a later-stage elite roll is made for the Rose-Halo Prelate and Dr. Verity Nightshade.` The Necromancer appears on stage 3.

> **Owner, 2026-11-13:** both can appear as elites after stage 1. That part is decided and is not reopened. What stays open is how a given run rolls them on those stages (and how Verity's random roll works on stage 1).
>
> **Proposal (not canon).** She is a second stage elite alongside the Prelate, and is not a fixed step on stage 1.
>
> 1. **A second optional elite branch, also available on later stages.** When a run rolls her in, the map can offer her in addition to the Prelate. A run may take one, both, or neither, depending on the path. The same shape can be reused on stages 2 and 3 for either elite. This matches "a stage may have more than one elite" and the later-stage decision.
> 2. **A random substitution.** When she is rolled, she replaces either a late fight or the Prelate slot for that run. Simpler maps, but a player can be denied the Prelate, and "more than one elite" is weaker.
>
> **Recommended:** option 1. The vertical slice ([§9](#9-vertical-slice-planned-month-4-built-months-58)) may omit her entirely. The slice is still stage 1 only, so later-stage availability does not change that recommendation.

`TODO(owner): whether event nodes exist, and when.`

> **Note (fix 3, proposed, applied on the owner's blanket approval 2026-11-24).** `game/data/map/act_1_map.json` already contains `event` and `shop` nodes. Treat them as **UI-wiring prototype fixtures** (issue `#39`), not as a design decision: the Month 4–8 slice recommendation (no shop, no currency, no events in the slice, §5.4 and §9) stays intact until the full-game economy turns on.

> **Proposal (not canon).**
>
> 1. **A small Conservatory event pool in the full game** (**[H]** six to eight salon events: an honour question, a rumour, a document). Some may touch Allure as flavour, not as a second combat. The slice can ship with none, or with two.
> 2. **No events until after the slice.** Rest and reward nodes carry the story that is already decided (the field note).
>
> **Recommended:** option 2 for the slice, with option 1 as the full-game shape.

---

## 4. Rest-node actions

**Canon (owner):** rest stops are a staple of the genre and the stage has them. **One rest node per stage heals one third of max HP [H].** The first human playtest overrides Kimi's exposure projection; the fraction stays a hypothesis.

Some characters will have abilities or cards that heal or protect ([`enemy_bible.md`](bibles/enemy_bible.md) §2). Those are kit, not rest actions. Recover is already a shared primitive that heals in a fight and exhausts ([`../prototypes/PAPER-PROTOTYPE-CARDS.md`](../prototypes/PAPER-PROTOTYPE-CARDS.md)).

The post-exam field note ([§7](#7-thalassas-warning-and-the-post-exam-field-note)) is a rest-or-reward document. It must not compete with the heal, and it must not become a cutscene.

`TODO(owner): what else, if anything, a rest node offers besides the [H] one-third heal.`

> **Proposal (not canon).**
>
> 1. **The heal is the only guaranteed action.** A second optional action (upgrade one card, or remove one card) may be added later. On the post-Thalassa rest, the field note is a free read that does not replace the heal.
> 2. **A short menu: Heal one third [H], Smith (upgrade one card), or Train (remove one card) — one pick.** On the post-Thalassa rest, the field note is presented first, free, and does not spend the pick.
>
> **Recommended:** option 2, with the field note as a free pre-menu read on that particular rest. The story is not traded for HP. Menu costs and whether Smith and Train ship in the Month 4 slice stay **[H]** and may be deferred ([§9](#9-vertical-slice-planned-month-4-built-months-58)).

> **Micro-beat slot (fix 7, owner decision 2026-11-24).** A rest node may carry a **free pre-menu micro-beat** of 3–6 lines, skippable (for example *Field notes*, *Marginalia*, after-boss check-ins, Thalassa's post-exam field note). It never costs the Heal / Smith / Train pick. Full threshold and date scenes live in the Annex hub (Parlour and venues), not on the map: see [`docs/planning/home-base-and-romance-spec-v0.md`](../planning/home-base-and-romance-spec-v0.md) §5.1 and [`character_3_brief.md`](characters/character_3_brief.md) §10.

**How many rests.** The owner said one rest node per stage. That is the baseline. A post-boss rest, to hold the field note in a stage-1-only demo, can be that same one rest, placed after Thalassa, or a short extra node that does not add a second heal. `TODO(owner): whether the post-exam rest is the stage's one rest, moved after the boss, or an extra node with no second heal.`

> **Proposal (not canon).**
>
> 1. **The stage's one rest sits after the boss** in the demo and in the slice, so the field note and the heal share a node. Mid-stage recovery then comes from kit, potions (if any), and the [H] reward flow. Mid-stage rest can return when stages get longer.
> 2. **One mid-stage rest with the heal, and a post-boss node that only presents the field note** (no second heal). The "one rest per stage" heal is respected; the field note has a dedicated seat.
>
> **Recommended:** option 2. It keeps mid-stage recovery, which is why the rest was added, and it still gives the field note a home in a stage-1-only build.

---

## 5. Reward flow

**Already on file.** Reward nodes give cards. Boss card rewards are still `TODO(owner)` in each boss brief. Character kits may heal or protect. Run objects — artifacts (relics) and potions (consumables) — "give further help; those systems are not designed here" ([`enemy_bible.md`](bibles/enemy_bible.md) §2, §13). Rules-v0 Q2 already reserves **energy banking** for an artifact or relic. The open follow-up in rules-v0 §7 is "the energy-banking artifact or relic list."

Nothing in the sources names a currency, a shop stock, a potion list, or a pick-size. All of the following are **[H]** and `TODO(owner)`.

### 5.1 Cards

`TODO(owner): reward pick size, and when a card reward is offered.`

> **Proposal (not canon).** Numbers are **[H]**.
>
> 1. **Pick 1 of 3 cards** after each fight, with a modestly better pool after an elite and a boss-specific pool after a boss (the briefs' open card-reward TODOs). A skip is allowed. This is the genre default and matches "reward nodes give cards as planned."
> 2. **Cards only at dedicated reward / treasure nodes and at the boss**, not after every fight. Fewer, heavier choices. Fights pay currency instead, if a shop exists.
>
> **Recommended:** option 1 for the full game and for the slice, so an 8–12-node stage already makes a deck.

### 5.2 Artifacts / relics

`TODO(owner): whether artifacts exist in the Month 4 slice, and what the first pool is.`

> **Proposal (not canon).**
>
> 1. **A small pool ([H] 8–12) in the full game.** One artifact from a treasure node per stage, one from an elite, one from a boss, all **[H]**. The first named relic is the energy-banking artifact already reserved by rules-v0 Q2. No artifact is designed as a number in this file.
> 2. **Defer the pool until after the slice**, except that the energy-banking relic may appear as a single test object if the owner wants Q2 exercised.
>
> **Recommended:** option 2 for the slice, with the energy-banking relic allowed as a single test object. Option 1 is the full-game shape.

### 5.3 Potions / consumables

`TODO(owner): whether potions exist in the slice, and what they do.`

> **Proposal (not canon).**
>
> 1. **A small consumable set in the full game** (**[H]** three to five: a heal potion that is weaker than a rest, a block potion, an Allure-delta potion that does not start a fight at Climax). Capacity **[H]** two held at a time. Found at elites, shops, or rare rewards.
> 2. **No potions in the slice.** Kit and the one-third rest heal [H] carry recovery until the pool is designed.
>
> **Recommended:** option 2 for the slice, option 1 as the full-game shape. No potion number is a lock. A potion must not bypass Thalassa's one-Brace Climax lesson.

### 5.4 Currency and shops

`TODO(owner): whether a run currency and shop nodes exist, and when.`

> **Proposal (not canon).**
>
> 1. **Conservatory marks** (salon script) as a run-only currency. Shop nodes sell cards, potions, and occasionally an artifact. Prices are **[H]** and not set here. Flavour fits stage 1 and can extend to later stages without a new economy.
> 2. **No shop and no currency in the Month 4 slice.** Card rewards are the economy. Shops arrive after the slice, with Conservatory marks as the flavour if option 1 is then picked.
>
> **Recommended:** option 2 for the slice. Option 1 for the full game, when a shop is wanted.

---

## 6. Allure and Composure/Abandon in run pacing

**Already decided (rules-v0 §7–§8, 2026-10-12 and 2026-10-13):**

- Allure is a mutual duel meter, integer 0–10, and **starts at 0 in every encounter**. Items or character abilities can raise it at the start of a fight.
- Bands are tiered: Composure, Neutral, Abandon. Paper values (0–3 / 4–6 / 7–10) are paper-test figures, not restated here as locks.
- Reaching 10 emits Climax: every living enemy skips its next intent once, and the meter becomes 5. `climax_fired` is a **fight-level** flag and stays set for that fight.
- Stance names are thematic (Composure / Abandon). Switching is card-driven. Each stance has an innate passive. **Starting stance** is a fixed primary stance, or chosen in a loadout; **whether the loadout exists is still open** (rules-v0 Q17).
- Between fights in the prototype: player HP carries over; block, energy, Allure, stance, and piles reset; the deck is unchanged; there are no rewards and no healing (`rules-v0.md` §9).

**What that already means for a full run.** Because Allure starts at 0 in every encounter, the meter does not carry from fight to fight. A rest does not need to "clear" Allure. Climax is a per-fight resource. Thalassa's fight is "the one fight where Climax is refused once" ([`enemy_bible.md`](bibles/enemy_bible.md) §5.1): that lesson is inside her fight, around one announced Brace, and is not a run-long lock on Climax.

Aster's Gallery exam reads the stance the player ended their last turn in ([`enemy_bible.md`](bibles/enemy_bible.md) §6.1). The **opening** stance of that fight depends on Q17 (fixed primary, or a loadout). It does not depend on the previous fight, unless the owner later decides stance persists.

`TODO(owner): whether stance resets at each fight start, and whether a loadout exists (rules-v0 Q17).`

> **Proposal (not canon).** This does not decide `HOOK-001`.
>
> 1. **Stance resets at each fight start**, to the fixed primary (Composure, as in the paper default) or to a loadout pick if a loadout is later added. This matches Allure starting at 0 every encounter, and keeps Aster's exam fair: she reads how you weave in *this* fight, not what the last hallway left you in.
> 2. **Stance persists across a stage**, and resets at stage boundaries (or at a rest). Opening stance at Aster then becomes a run choice. It makes Q17's "persistent stance" fork real, and it makes the Gallery exam partly about map path.
>
> **Recommended:** option 1, until a loadout exists. If a loadout is added, it chooses the opening stance of every fight, and still does not carry mid-fight stance from the previous encounter.

If `HOOK-001` later fuses Allure and stance, the between-fight rule should stay "start each fight clean": Allure at 0, stance at the default or loadout. Fusion would then be an in-fight relationship, not a run-long meter that a rest has to manage.

Relationship meters are a different layer: they are **persistent across runs** ([`game_design_document.md`](game_design_document.md) §3.1; [`lore_bible.md`](bibles/lore_bible.md) §7) and are not reset by this pacing.

---

## 7. Thalassa's warning and the post-exam field note

**Owner, 2026-11-13.** Canon. Recorded in [`lore_bible.md`](bibles/lore_bible.md) §8 and §11.0, [`enemy_bible.md`](bibles/enemy_bible.md) §5.1, §6.2, and §13, [`boss_1_brief.md`](characters/boss_1_brief.md) §9.1, and [`boss_3_brief.md`](characters/boss_3_brief.md) §9.1.

1. **The warning is free.** Every party, in every run, hears Thalassa's line "I only ever saw one of them" at the stage-1 fight. It is not gated on who is in the party, and it is not a document. Draft voice lines, changeable, are in [`boss_voice_lines.md`](boss_voice_lines.md).
2. **The field note is earned by defeating her.** After the exam, a rest-node or reward document tells the two-target capture before stage 3: she beat Vaelen, which no one had ever done, and, wounded, was struck from behind by Nyxara. It is text, in-world, not a cutscene, and not a captured or distressed portrait (`boss_1_brief.md` §5 still forbids that art).
3. **Scarlett's barks are extra, not a gate.** If Scarlett is in the party, additional barks may colour the same beat (the contract was on this woman) without naming the client. Who hired Scarlett stays an intentional mystery. Charlotte and Scarlett together still spend that defeat on their relationship-meter side-quest, which is already canon and is a different gate.
4. **Do not reuse Sabine's withheld name-list** as the two-Sovereigns tell. That absence is already about grief and the empty seat ([`lore_bible.md`](bibles/lore_bible.md) §5.3, §8).
5. **The Sanctum is the combat payoff.** Stage 3 remains the fight that teaches the two-target lesson she failed.
6. **The demo can still hold the note.** In a stage-1-only build, the document appears on the post-boss rest (or reward) even if stage 3 is not in that build, and it still pays off later.

`TODO(owner): which node presents the field note, whether it is kept in the run inventory, and the exact text.`

> **Proposal (not canon).** The decision above already says "a rest-node or reward document." This only places it.
>
> 1. **A free pre-menu read on a post-boss node** ([§4](#4-rest-node-actions) option 2): mid-stage rest for the heal, post-boss node for the note, no second heal. The note is kept as a readable inventory object for the rest of the run, so a player can review it before the Sanctum.
> 2. **A reward-node document** in the post-boss reward, instead of or beside the card pick. Same inventory keep. Slightly easier to miss if the player is looking at cards.
>
> **Recommended:** option 1. Exact wording is a later writing pass and is not drafted as canon here. A one-paragraph placeholder, marked draft and changeable, can sit with the voice lines when the owner wants one.

The field note is not a captured scene, not a flashback illustration, and not a new fight. Nyxara-with-Thalassa, as a later duo ([§8](#8-duo-boss-slotting)), can assume the player who has beaten Thalassa has had a chance to read it.

---

## 8. Duo-boss slotting

**Already on file, not a lock on tiers.** The rule, pairings and TBD tier list are in [`game_design_document.md`](game_design_document.md) §6; fight notes in [`enemy_bible.md`](bibles/enemy_bible.md) §6.3.

**Template (proposal in those files):** the Twin Sovereigns are already a native duo and could serve as the template.

**Lore-linked pairings (owner):**

- **Nyxara with Thalassa**, her branded and willing favourite. The already-entangled halls (owner) make this pair natural: she is not moonlighting against her employer.
- **Vaelen with Aster**, a scientific collaboration. Fight ideas for how they might share a battle are proposals in the enemy bible and the lore bible, not a lock.

Open mechanical questions (HP and intent pacing, shared versus separate phases, synergy, rewards, on-screen readability) stay in those files. This section only asks where the pairs sit on a run.

`TODO(owner): which stages, on which tiers, become duo fights.`

> **Examiner fiction (fix 5, owner decision 2026-11-24).** Duo tiers are the Annex examiners "taking the gloves off" on higher Ascension, in preparation for the True Final Boss (the owner's own design with Codex and Grok Bot; not designed here). See §2.

> **Proposal (not canon).** The tier list itself stays TBD. This is only a slotting shape.
>
> 1. **Stage 3 stays the native Twin Sovereigns on every tier.** On the first higher-difficulty tier that uses duos, stage 1's end can become Nyxara with Thalassa, and stage 2's end can become Vaelen with Aster. Harder runs change who you fight, not only the numbers. The twins remain the template and the Sanctum payoff.
> 2. **Only stage 3 becomes a different duo on higher tiers**, and stages 1 and 2 stay solo with numeric pressure. Smaller content load, but it does less of what the GDD contrast with pure stat-scaling asked for, and it spends the lore pairs in the one slot that is already a duo.
>
> **Recommended:** option 1, when a tier list exists. The vertical slice ([§9](#9-vertical-slice-planned-month-4-built-months-58)) has no duos: it is one stage and Thalassa solo.

---

## 9. Vertical Slice (Planned Month 4, Built Months 5–8)

*Fix 10 (proposed, applied on the owner's blanket approval 2026-11-24): Month 4 is the plan; the slice is built in Months 5–8, see [`production_roadmap.md`](production_roadmap.md) §3.*

**From the roadmap** ([`../moon/ROADMAP.md`](../moon/ROADMAP.md) §5 and §9): after hook pair 4, lock the hook set in `HOOK-FINAL.md` **before** starting the vertical slice. Month 4 itself is the plan: **2 characters**, about **25 cards each**, **1 stage**, hours on character 2 recorded to set the roster ranges, and co-op rules on paper plus a hot-seat test of hook (e) in `rp_sim` (D6). Months 5–8 are the slice execution, with local 2-player co-op targeted for the demo if the month-4 test passed. The later demo (D7) is 2–3 characters, 35–45 cards each, one full stage with its boss, and three bosses developed for three-stage experiments.

This section proposes a **content scope** for that one-stage slice. It is not a schedule, and it does not start the slice before `HOOK-FINAL.md`.

`TODO(owner): the slice's node graph, its two characters, and which of the systems in §3–§8 it includes.`

> **Proposal (not canon).** Counts are **[H]**.
>
> 1. **Iron Conservatory only, Charlotte and Scarlett, a short branching map.** The two characters are the first pair; their relationship meter and the Thalassa side-quest are already designed. About 25 cards each, as the roadmap says. Node graph **[H]:** the stage-1 mobs as the fight pool, on a short branching map in the option-1 shape of [§2](#2-act-and-stage-layout); one optional Rose-Halo Prelate branch; one mid-stage rest (the [H] one-third heal); two card-reward nodes; Thalassa as the boss; a post-boss node that presents the field note and does not give a second heal ([§4](#4-rest-node-actions) option 2, [§7](#7-thalassas-warning-and-the-post-exam-field-note)). **Out of the slice:** Verity (or at most a single test roll), shops, currency, the potion pool, the full artifact pool (the energy-banking relic may appear as one test object), event nodes, stage 2, stage 3, and duo bosses. The three bosses remain developed for experiments, but only Thalassa is fought in the slice. Co-op hot-seat is the month-4 `rp_sim` test, not a requirement of this map.
> 2. **The same stage and pair, but with a shop, Conservatory marks, and a small potion and artifact pool already in.** Heavier, and it forces economy numbers before `HOOK-FINAL.md` and before the first full-stage playtest of the spine.
>
> **Recommended:** option 1. It tests the teaching spine, the rest heal, card rewards, the warning, the field note, and the Charlotte–Scarlett gate, which is what a one-stage slice has to prove. Economy systems can follow in months 5–8 or after, in the full-game shapes recommended in [§5](#5-reward-flow).

The slice is still "one full stage with its boss" in the D7 sense, not the three-fight prototype. Winning Thalassa wins the slice run. A loss ends the run. HP carries from fight to fight. Allure starts at 0 each fight. Stance follows [§6](#6-allure-and-composureabandon-in-run-pacing).

---

## 10. Open owner choices

The most important picks, in one place. Recommendations are not locks. Fight-number TODOs in the briefs are not repeated.

| # | Choice | Section | Recommendation |
| --- | --- | --- | --- |
| 1 | Stage length and how the documented order sits on a branching map | [§2](#2-act-and-stage-layout) | Short branching map, about 8–12 nodes **[H]**, around the teaching spine |
| 2 | How a later-stage (or stage-1 random) elite roll is made for the Prelate and Verity. That they *may* appear after stage 1 is decided (owner). | [§3](#3-map-node-types) | A second optional elite branch, also available on later stages; omit Verity from the vertical slice |
| 3 | Rest menu, and whether the post-exam node is the stage's one rest or an extra node with no second heal | [§4](#4-rest-node-actions) | Short menu (heal, upgrade, or remove — one pick); mid-stage rest for the heal; post-boss node for the field note, no second heal |
| 4 | Card picks, artifacts, potions, currency, and shops — especially what the vertical slice includes | [§5](#5-reward-flow) | Pick 1 of 3 cards **[H]** after fights in the slice; defer shops, potions, and the artifact pool (energy-banking relic allowed as one test object) |
| 5 | Whether stance resets at each fight start, and whether a loadout exists (rules-v0 Q17). `HOOK-001` stays a playtest decision. | [§6](#6-allure-and-composureabandon-in-run-pacing) | Stance resets each fight, to a fixed primary or a later loadout; Allure already starts at 0 each encounter |
| 6 | Field-note node and whether the note is kept in inventory; exact text is a later writing pass | [§7](#7-thalassas-warning-and-the-post-exam-field-note) | Free pre-menu read on the post-boss node; kept as a readable inventory object |
| 7 | Which stages, on which tiers, become duo fights | [§8](#8-duo-boss-slotting) | When a tier list exists: stage 3 stays the native twins; on the first duo tier, stage 1 can be Nyxara with Thalassa and stage 2 Vaelen with Aster. No duos in the slice. |
| 8 | Vertical slice (planned Month 4, built Months 5–8) node graph and included systems | [§9](#9-vertical-slice-planned-month-4-built-months-58) | Conservatory, Charlotte and Scarlett, short map, Prelate optional, mid-stage rest, card rewards, Thalassa, post-boss field note. No shop, no Verity required, no stages 2–3 |

Identity-level roster gaps (ages, palettes, ties, theme word, tentacle light, tether colour) are not run-structure choices. They live in [`lore_bible.md`](bibles/lore_bible.md) §11, in the boss briefs, and in the companion `roster_gaps_decision_sheet.md`.
