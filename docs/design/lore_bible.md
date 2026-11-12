# Lore Bible: Project Rogue Play

*A draft in-world reference for Project Rogue Play, compiled from the design sources listed below. It does not replace those sources.*

---

> **Status:** Draft, 2026-11-12. Not a lock. This file gathers existing canon; it does not invent new facts. Sentences that are not in the sources are marked **inferred**, **proposal**, or **TBD**. Hypothesis numbers from the enemy bible are marked **[H]** and are not lore locks. Visual drafts cited here are design drafts, not final locks. Fight numbers, intent cycles, and card values stay in their source files.
>
> **Owner decisions (2026-11-12):** explicit adult content is allowed in the Steam/PC base game and may affect gameplay; the name **Thalassa** is final; Scarlett's client is an intentional mystery; Aster's employer is the Conservatory; Vaelen and Aster have a canon scientific collaboration and are an additional duo-boss pairing (Nyxara with Thalassa remains the other example); Thalassa's skin is tan; Thalassa's phase 1 is the pistol. The twins' individual epithets stay, and **The Flesh-Smiths** stays as the collective lore name (individual titles on fight cards, collective name in the lore). **Dr. Verity Nightshade** is a random elite encounter; cycle, lesson, age, and other details stay open. How Thalassa is both Grand Arbiter and devoted to Nyxara, and how her capture fits the run, stay open, with proposals below. Draft boss voice lines: [`boss_voice_lines.md`](boss_voice_lines.md) (intended path `docs/design/boss_voice_lines.md`).
>
> **Intended repo path:** [`docs/design/lore_bible.md`](lore_bible.md). Links below are written as if this file lives in `docs/design/`.

**Sources (main, 2026-11-12):**

- [`game_design_document.md`](game_design_document.md)
- [`enemy_bible.md`](enemy_bible.md)
- [`enemy_design.md`](enemy_design.md)
- [`character_1_brief.md`](character_1_brief.md), [`character_2_brief.md`](character_2_brief.md), [`character_3_brief.md`](character_3_brief.md)
- [`boss_1_brief.md`](boss_1_brief.md), [`boss_2_brief.md`](boss_2_brief.md), [`boss_3_brief.md`](boss_3_brief.md)
- [`art_bible.md`](art_bible.md)
- [`boss_voice_lines.md`](boss_voice_lines.md) (draft, changeable)
- [`../moon/ROADMAP.md`](../moon/ROADMAP.md)
- [`../../game/docs/rules-v0.md`](../../game/docs/rules-v0.md)
- [`../../game/docs/decisions/ROSTER-COOP-001.md`](../../game/docs/decisions/ROSTER-COOP-001.md)
- [`../DOCUMENTATION_STANDARDS.md`](../DOCUMENTATION_STANDARDS.md), [`../GLOSSARY.md`](../GLOSSARY.md), repository `README.md`

The Thalassa and Nyxara account, including **Thalassa's Reward**, is the same text in [`enemy_bible.md`](enemy_bible.md) §5.1 and §6.2, [`boss_1_brief.md`](boss_1_brief.md) §9.8, and [`boss_3_brief.md`](boss_3_brief.md) §9.8, with approved scene illustrations under `game/art/concepts/twin-sovereigns/scenes/`. There is no separate scene markdown file.

---

## Table of Contents

- [1. Purpose and canon rules](#1-purpose-and-canon-rules)
- [2. World premise and tone](#2-world-premise-and-tone)
- [3. Setting and the stages](#3-setting-and-the-stages)
- [4. Groups and factions](#4-groups-and-factions)
- [5. Playable characters](#5-playable-characters)
- [6. Bosses and other named figures](#6-bosses-and-other-named-figures)
- [7. Relationship map](#7-relationship-map)
- [8. Backstory timeline](#8-backstory-timeline)
- [9. Recurring motifs](#9-recurring-motifs)
- [10. Glossary of in-world terms](#10-glossary-of-in-world-terms)
- [11. Open questions](#11-open-questions)

---

## 1. Purpose and canon rules

This bible is a single place to read the world, the people, and how they connect. Mechanics, card JSON, art-pipeline steps, and fight math stay in their own documents. When those documents already record a conflict, this file reports both sides and does not resolve them.

**Which source wins, when they agree or when a later dated note replaces an earlier one:**

1. **Owner-dated decisions** (a named owner decision with a date) in the character and boss briefs, [`game_design_document.md`](game_design_document.md), [`../moon/ROADMAP.md`](../moon/ROADMAP.md), and the lore sections of [`enemy_bible.md`](enemy_bible.md) are facts unless a later dated note replaces them.
2. **[`../moon/ROADMAP.md`](../moon/ROADMAP.md)** is the authoritative milestone and hook-scope document. **[`game_design_document.md`](game_design_document.md)** is the short authoritative design specification derived from it.
3. **[`enemy_bible.md`](enemy_bible.md)** is the live world, roster, and stage document. [`enemy_design.md`](enemy_design.md) says the bible will replace that draft; several of its placeholder names are already retired in the bible and the briefs.
4. **Visual drafts** (for example Thalassa v85c, Aster v18a, Nyxara v17a, the Twin Sovereigns duo v3d, Sabine v37j) are owner-approved conversation concepts, not final locks, cards, or shipping assets ([`art_bible.md`](art_bible.md) §3.5–§3.9; the matching brief sections).
5. **`[H]`** marks a hypothesis in the enemy bible or a brief. It is not a lore lock and is not repeated here as fact.
6. **Retired fiction stays retired.** The "Starlit Weaver-Duelist" direction for Charlotte ([`character_1_brief.md`](character_1_brief.md) §9.8) and the Lady Séraphine / Quicksilver Mirror identity for Boss 2 ([`boss_2_brief.md`](boss_2_brief.md) §9.7; [`enemy_bible.md`](enemy_bible.md) §6.1 and §12) are not canon.

**When sources conflict and no later owner decision resolves them:** the conflict stays open. See [§11](#11-open-questions). Owner-dated decisions in this file and in [`enemy_bible.md`](enemy_bible.md) dated 2026-11-12 supersede older sentences in other documents. Those documents were brought in line in the same documentation pass. Issues #25, #50, and #53 were not edited.

**Proposal boxes** in this file are not canon. They are at most one or two short suggestions, kept apart from the facts.

Sources: this section's rules are taken from the status lines and conflict notes already in the files named above, and from [`../DOCUMENTATION_STANDARDS.md`](../DOCUMENTATION_STANDARDS.md) ("one source of truth").

---

## 2. World premise and tone

**Project Rogue Play** is an anime roguelike deckbuilder developed for desktop (Steam) first. It pairs tactical card combat with two complementary hooks: adult content as a mechanic, and a stance-weaving duelist system ([`game_design_document.md`](game_design_document.md) §1–§2; `README.md`; [`../moon/ROADMAP.md`](../moon/ROADMAP.md) §1–§2).

The documented world is a set of staged duelling spaces, not a named continent, city, or calendar. Stage 1 is a nocturnal duelling academy and velvet salon. Later stages, developed for three-stage experiments, extend that exam structure ([`enemy_bible.md`](enemy_bible.md) §1; [`../moon/ROADMAP.md`](../moon/ROADMAP.md) D7). Tone: mature anime cel-shaded illustration, formal military and salon manners under pressure, telegraphed duels, and adult relationships written as willing and consensual.

**Allure in the world.** In combat, Allure is a mutual duel meter (0–10) shared by player and opponent, with Composure / Neutral / Abandon bands; reaching 10 emits a Climax or break event ([`../../game/docs/rules-v0.md`](../../game/docs/rules-v0.md) §4 and §7–§8; [`../GLOSSARY.md`](../GLOSSARY.md)). In enemy design, Allure is **poise pressure**: constructs ignore it and teach pure arithmetic; human elites and bosses treat Allure, stance, and Strain as duelling tempo ([`enemy_bible.md`](enemy_bible.md) §1). Whether the Allure hook and the stance hook are kept, dropped, or fused is the unwritten `HOOK-001` decision ([`../moon/ROADMAP.md`](../moon/ROADMAP.md); [`../../game/docs/decisions/ROSTER-COOP-001.md`](../../game/docs/decisions/ROSTER-COOP-001.md)).

### Content tiers

**Owner decision, 2026-11-12:** explicit adult content is allowed in the Steam/PC base game, and adult mechanics may affect gameplay. The earlier rule that T2 lives only in a Steam Adults-Only DLC is **stale**. It dates from when mobile was also a target. The game is now Steam/PC only. There is one game to support, not a deckbuilder with an optional NSFW coat, and not two parallel presentations to maintain.

T0 remains a manifest tag for assets with no adult content (UI, frames, icons, store-page and marketing images). Owner, 2026-11-12: everything else is T1 at minimum, enemies and constructs included. There is still no T0 cut of the game. T1 (suggestive) and T2 (explicit) may both appear in the base game. Adult-by-design guardrails below still apply.

**Same documentation pass, 2026-11-12:** [`game_design_document.md`](game_design_document.md) §4, [`../moon/ROADMAP.md`](../moon/ROADMAP.md) D8, the repository `README.md`, [`../DOCUMENTATION_STANDARDS.md`](../DOCUMENTATION_STANDARDS.md), [`character_2_brief.md`](character_2_brief.md) §1, and the other docs that stated the DLC-only T2 rule were brought in line. Issues #25, #50, and #53 were not edited.

### Adult-by-design guardrails

From [`game_design_document.md`](game_design_document.md) §4:

- All characters are clearly adults in design and text.
- Explicit consent is present in all interactions.
- No school settings or minor-coded traits.
- Compliance with platform policies and payment processor standards.

[`enemy_bible.md`](enemy_bible.md) §1 and [`art_bible.md`](art_bible.md) add: every humanoid or part-human enemy is a clearly adult character (21–35 by design, mature proportions, 1:7.5–1:8 head-to-body); no `chibi`; minor-related negative prompts stay in place; tentacle and bind imagery (Boss 1) is a combat threat in the base game. The Thalassa and Nyxara lore sections require both women to be written as adults, and Thalassa's bond as willing devotion, not coercion ([`boss_1_brief.md`](boss_1_brief.md) §9.8; [`enemy_bible.md`](enemy_bible.md) §5.1).

Sources: [`game_design_document.md`](game_design_document.md) §1–§4; [`enemy_bible.md`](enemy_bible.md) §1; [`../moon/ROADMAP.md`](../moon/ROADMAP.md); [`../../game/docs/rules-v0.md`](../../game/docs/rules-v0.md); [`art_bible.md`](art_bible.md) §1 and §4.

---

## 3. Setting and the stages

The full game is three stages, each ending in a boss. The demo is one full stage with its boss. All three bosses are developed so the three-stage loop can be tested; a boss that fails the bible's evidence tests is dropped to placeholder (owner, 2026-11-10; ROADMAP D7; [`enemy_bible.md`](enemy_bible.md) §2; [`game_design_document.md`](game_design_document.md) §5).

Rest stops exist; **one rest node per stage heals one third of max HP [H]**. Reward nodes give cards. Artifacts and potions are called out as not designed, and as open items for a run-structure document that does not yet exist ([`enemy_bible.md`](enemy_bible.md) §2 and §13). The current digital prototype run (three fights, no rewards, no healing) is a prototype default, not the world structure ([`../../game/docs/rules-v0.md`](../../game/docs/rules-v0.md) §9).

### 3.1 Stage 1 — The Iron Conservatory (demo stage)

A nocturnal duelling academy and velvet salon where officers and courtesan-fencers test poise under pressure against each other and against clockwork sparring constructs. That is why faceless automata and adult duellists share a room. The stage teaches form, Charge, and block discipline ([`enemy_bible.md`](enemy_bible.md) §1).

**Palette:** ash rose, cold iron, ember amber on a near-black ground. Every stage-1 enemy uses that family with one dominant named colour of its own. **Royal blue, navy and gold are Charlotte's and are never an enemy's dominant colour** ([`enemy_bible.md`](enemy_bible.md) §1).

**Documented encounter order:** Sparring Mannequin → Chime-Heart Bell → Verdigris Sabreur → Scissor-Glaive Dancer → Cord-Bound Bailiff, with an optional branch to the Rose-Halo Prelate (elite) → Boss 1, Grand Arbiter Thalassa. A second elite, **Dr. Verity Nightshade**, is a **random elite encounter** (owner, 2026-11-12) and is not a fixed step in that order. Her cycle, lesson, age, and other details stay open ([`enemy_bible.md`](enemy_bible.md) §2 and §5.0).

Thalassa is the Conservatory's chief examiner. The stage-1 fight is an exam she still runs ([`boss_1_brief.md`](boss_1_brief.md) §9.1). How that office sits beside her devotion to Nyxara is not explained; see [§11](#11-open-questions).

### 3.2 Stage 2 — The Quicksilver Gallery

The stage name stays. The lesson stays the **stance exam**. The old "vanity" word on the Gallery belonged to the retired mirror personality and is not carried forward ([`enemy_bible.md`](enemy_bible.md) §1 and §6.1; [`boss_2_brief.md`](boss_2_brief.md) §9.1).

Boss 2 is **Aster Kensington, PhD** (owner, 2026-11-12), the machine boss: a mad scientist and engineer, employed by the Conservatory, who fights with technology, blue electricity, and ground and aerial drones. She replaces Lady Séraphine and the epithet "the Quicksilver Mirror." The silver-haired glass-rapier look, the mercury mirror, and the silver-and-amethyst fencing dress are retired ([`enemy_bible.md`](enemy_bible.md) §6.1; [`boss_2_brief.md`](boss_2_brief.md) §9.7; [`art_bible.md`](art_bible.md) §3.9).

**No stage-2 palette is locked** now that the liquid-silver / smoked-amethyst / alabaster set is retired. Aster's own draft (v18a, not a lock) uses orange hair, a white lab coat, blue electricity, red combat boots, and denim. `TODO(owner):` a stage theme word, if "stance reading" is not the whole Gallery theme ([`boss_2_brief.md`](boss_2_brief.md) §9.6 item 19). This is not a demo fight until the party model exists ([`enemy_bible.md`](enemy_bible.md) §6.1).

### 3.3 Stage 3 — The Sovereign Sanctum

The stage teaches the target exam and the co-op exam. The boss is the **Twin Sovereigns, Vaelen and Nyxara**, already a native two-body fight ([`enemy_bible.md`](enemy_bible.md) §4 and §6.2; [`boss_3_brief.md`](boss_3_brief.md) §9.1). **Names (owner, 2026-11-12):** both the individual epithets and the collective name stay. On fight cards, the individual titles are **Vaelen, the Ivory Reliquary** and **Nyxara, the Obsidian Thorn**. In the lore, the collective name is **The Flesh-Smiths**. The enemy bible's section heading "The Twin Sovereigns" is unchanged as a document heading.

**Look (reconciled in the enemy bible, v1.2).** Two adult women who share a face, in deep crimson / oxblood mixed with black, with neither colour dominating, and **no green** (green is Thalassa's power colour). Nyxara's grafted arm is violet, "Thalassa's, the shared kraken-flesh link" ([`enemy_bible.md`](enemy_bible.md) §6.2; [`art_bible.md`](art_bible.md) §3.8). The old construct-plus-velvet identity is dropped. Individual epithets and the collective name **The Flesh-Smiths** both stay (owner, 2026-11-12). Tether colour is still TBD (not green).

The bible already says the two-target lesson of this fight is the one Thalassa failed, so the player arrives already warned by her. How her capture ties into the run beyond that stays open; see [§11](#11-open-questions).

Sources: [`enemy_bible.md`](enemy_bible.md) §1–§2, §4–§6; [`boss_1_brief.md`](boss_1_brief.md) §9; [`boss_2_brief.md`](boss_2_brief.md) §9; [`boss_3_brief.md`](boss_3_brief.md) §9; [`art_bible.md`](art_bible.md) §3.8–§3.9; [`../moon/ROADMAP.md`](../moon/ROADMAP.md) D7.

---

## 4. Groups and factions

The sources do not define a faction list, heraldry, or political map. The three groupings below are **inferred** from named stages, jobs, and squad references. They are a reading aid, not a lock.

### 4.1 Charlotte's squad — inferred grouping

A military team that includes **Lieutenant Commander Charlotte**, her mentor **Thalassa**, and **Sabine**, who stayed with the wounded on the mission Thalassa was lost on ([`character_1_brief.md`](character_1_brief.md) §9.1; [`character_3_brief.md`](character_3_brief.md) §9.1; [`boss_1_brief.md`](boss_1_brief.md) §9.1). The sources also say "a team that did not know she was alive" left Thalassa for dead. Whether that team is exactly this squad, a larger unit, or both is not spelled out. **Scarlett** is not a prior member; she is recruited after the loss as a temporary stand-in for the missing teammate ([`character_2_brief.md`](character_2_brief.md) §2). Character 3 is an open seat, not Thalassa returned.

### 4.2 The Iron Conservatory — inferred grouping

Stage 1 is a duelling academy and salon. Named roles inside it: Grand Arbiter / chief examiner (Thalassa), a senior instructor (Rose-Halo Prelate), a salon enforcer (Cord-Bound Bailiff), and sparring constructs ([`enemy_bible.md`](enemy_bible.md) §1, §5.0; [`boss_1_brief.md`](boss_1_brief.md) §9.1). **Aster Kensington, PhD**, is employed by the Conservatory (owner, 2026-11-12). [`character_2_brief.md`](character_2_brief.md) §5 notes that a duelling salon has honour rules, and that a suppressed pistol and poison are dishonourable there, which is why the salon's duellists hate Scarlett. No source says whether the Conservatory employs the military squad, reports to the Sovereigns, or is an independent academy.

### 4.3 The Twin Sovereigns / Flesh-Smiths — inferred grouping

**Vaelen** and **Nyxara**, twins, are the pair that captured Thalassa, grafted her tentacles, and branded her. Session notes call them The Flesh-Smiths: Vaelen the surgeon who rebuilds captives' bodies, Nyxara the one who brands and, in the older session wording, breaks captives' minds. With Thalassa the bond is willing devotion, not a breaking ([`boss_3_brief.md`](boss_3_brief.md) §9.1 and §9.8; [`enemy_bible.md`](enemy_bible.md) §5.1 and §6.2). Nyxara has other branded "pets"; the brand binds those others so they cannot rebel. Thalassa is written as the loyal one, and in phase 2 the bind on her does not apply ([`boss_1_brief.md`](boss_1_brief.md) §9.8). No wider Sovereigns organisation (officers, territory, goals) is documented.

**Aster Kensington** is employed by the Conservatory (owner, 2026-11-12) and has a canon scientific collaboration with Vaelen (§6.2, §6.5). **Dr. Verity Nightshade** is a random elite encounter and is not yet placed in a faction group; her cycle, lesson, age, and other details stay open.

Sources: the character and boss briefs and [`enemy_bible.md`](enemy_bible.md) as cited. Group labels in this section are inferred.

---

## 5. Playable characters

Roster intent (owner, 2026-11-10): two characters in the design from the start, so the rules are not shaped around one person; Character 2 uses different core mechanics from Charlotte; later characters may mix mechanics from the first two or three once those work. Demo 2–3 characters, first paid release 3–5, 1.0 4–6 ([`../../game/docs/decisions/ROSTER-COOP-001.md`](../../game/docs/decisions/ROSTER-COOP-001.md); [`../moon/ROADMAP.md`](../moon/ROADMAP.md) D6; [`game_design_document.md`](game_design_document.md) §5).

### 5.1 Lieutenant Commander Charlotte — draft lore, visual canon further along

- **Identity:** 28. A disciplined officer whose cold formality holds in a second self she does not fully trust. She reads as a shy, guarded professional until danger or winning momentum brings the other side out ([`character_1_brief.md`](character_1_brief.md) §9.1). Non-visual material is a draft from an owner brainstorm, not locked.
- **Backstory that is on file:** the peaked cap belonged to a childhood friend who died in front of her. She wears it as a promise and a wound. For now the friend is only *mentioned*, never named or explained (vague on purpose). In that moment of extreme danger her bold side switched on and kept her alive; she is afraid of how natural it feels. **Thalassa taught her.** On the mission before the game starts, Thalassa saved her and was left for dead; Charlotte carries grief and guilt, which is why she freezes when Scarlett demands to know where Thalassa is.
- **Connections:** mentor and foil to Thalassa; recruitment and later relationship with Scarlett, gated on a persistent relationship meter and on defeating Thalassa together; "Field notes" pair gate with Sabine (optional romance after that gate). Royal indigo, navy, and gold are reserved to her.
- **Arc and status:** the uniform is the compromise between the cold officer and the other self leaking through. Her bold self has a consequence in the world: the one time she acted without hesitating, she caught an assassin and then kept her ([`character_2_brief.md`](character_2_brief.md) §2). Kit draft: Arc Whip, plasma pistol, sapphire charges; Strain and Command; Overdrive and Resonance. Visual passes still open include `defeated` and an Overdrive look. The retired "Starlit Weaver-Duelist" fiction stays retired.

### 5.2 Scarlett — draft; owner's concept in §1 is fixed

- **Identity:** a narcissistic, manipulative femme fatale. She seduces people to get them close and kills them before they can touch her. Somewhat germophobic: a single opera glove so she never has to touch people she sees as inferior, which is almost everyone. A very few exceptions may touch her. A red heart tattoo on her lower belly glows when she gains power, the way Charlotte's sapphires do ([`character_2_brief.md`](character_2_brief.md) §1).
- **Arc (owner, 2026-11-10), three beats:** (1) She had a contract on Thalassa, finds Charlotte, and the hit fails when Charlotte's other self catches her **bare** hand and does not kill her; by Scarlett's code that person is an equal. She does not say who hired her. (2) To stay out of jail she stands in for the missing teammate and calls it temporary. (3) She falls for Charlotte and the stated reason for staying becomes Charlotte herself. She ends as an anti-hero: she protects her teammates from anything, does not care about other people, and would let civilians die if her comrades did not tell her not to. She never becomes a goody two-shoes.
- **Charlotte's side:** clipped refusal first; she slowly understands the placement is permanent because of Scarlett's infatuation, and gives ground slowly. After the full meter and the Thalassa side-quest, Charlotte decides to start dating her; Scarlett helps her let go of the guilt. Delivery in a roguelike: one recruitment screen, standing barks, then scenes paced by the relationship meter.
- **Connections:** contract on Thalassa. Who hired her is an **intentional mystery** for now (owner, 2026-11-12): deliberately withheld, not a TODO. The client stays unnamed in barks. Foil and pair template with Charlotte; "Sterile field" pair gate with Sabine. [`character_2_brief.md`](character_2_brief.md) §5 has `TODO(owner): any tie between Scarlett and Aster.` An earlier "taught her" note belonged to the retired mirror personality and is not fact.
- **Status:** Invitation, Quiet, and the Heart are the owner-accepted mechanic shape (2026-11-10); numbers are open. Visual follow-ups remain once §1 is locked.

### 5.3 Sabine — draft; name, age, and gates decided 2026-11-12

- **Identity:** 24. The stitcher who stayed with the wounded on the mission Thalassa was lost on. She kept their names. Charlotte has not heard that list. She joins because this party lets her stand in the way of the hit. She wants the blow, and she closes what it leaves. Literal masochist lane; she does not give orders the way Scarlett does, and she does not carry Charlotte's guilt ([`character_3_brief.md`](character_3_brief.md) §9).
- **Connections:** "Field notes" with Charlotte (she dictates the wounded names; the list does not include Thalassa; after three named intercepts, hits she intercepts for Charlotte stop feeding Strain; optional romance). "Sterile field" with Scarlett (three green-vial clears of Soiled with no touch card; optional romance on Scarlett's offered bare hand). She does not date Charlotte on Scarlett's clock. Beating Thalassa is the Charlotte–Scarlett gate, not hers. She does not replace the mentor or the stage-1 boss.
- **Status:** meter is Stitch; cards are Offer, Close the Wound, and Set the Seam; overdrive is Open. Stitch amounts and the defeated HP threshold stay for playtest. Visual draft v37j is also her Open pose ([`art_bible.md`](art_bible.md) §3.7).

Sources: the three character briefs; [`art_bible.md`](art_bible.md) §3.5 and §3.7; [`../../game/docs/decisions/ROSTER-COOP-001.md`](../../game/docs/decisions/ROSTER-COOP-001.md).

---

## 6. Bosses and other named figures

### 6.1 Grand Arbiter Thalassa, the Iron Tide — draft; demo boss

- **Name (final, owner, 2026-11-12):** **Thalassa** (Greek, the sea; first letter T, distinct from Aster, Vaelen, and Nyxara). The alternatives Ondine, Calypso, and Morwenna are dropped. Title in use: Grand Arbiter. Epithet in the enemy bible: the Iron Tide. The twins' epithets and collective name are decided in §6.3.
- **Who she was:** a military officer, loyal to the death to her old squad; Charlotte's former comrade and mentor; she helped Charlotte overcome her shyness and survive in the real world. On the mission before the game she saved Charlotte. The team, not knowing she was alive, left her for dead.
- **Who took her:** the Twin Sovereigns. She thought she was fighting one, beat that one — **Vaelen**, which no one had ever done — and was struck from behind by **Nyxara**. Vaelen grafted the tentacles. Nyxara branded her "Master NYX."
- **Who she is now:** fully human, tomboyish ex-soldier, with a modest number of violet suckered kraken tentacles from her back (woman-and-kraken hybrid in the roster sense: the tentacles are the non-human part, not a kraken body below the waist). Chief examiner of the Conservatory. Stage-1 and demo boss. Charlotte's foil, and devoted to Nyxara. Any bitterness is toward the squad she believes failed her loyalty, not toward Nyxara. She is the teammate Scarlett was contracted to kill, and the empty seat Scarlett fills. One spoken line on file: "I only ever saw one of them."
- **Why she stayed (owner, 2026-11-12):** Nyxara tended her wounds with extraordinary care and showed a loyalty Thalassa does not believe the squad ever gave her. The leaving is a grievance about a betrayal that did not happen the way she believes; it is not why she stayed. Once she recovered she did not go back. She is willing and devoted. Write her as someone who stays because she wants to. Do not write the bond as coercion, or her as dragged, broken, or fighting the brand.
- **Thalassa's Reward** (design lore only; no numbers and no fight rules; both women are adults; she is eager, willing, and devoted). After missions she completed, Nyxara called a candlelit night her reward. At first Thalassa refused anything sexual. After seeing Nyxara at that play with another pet, she asked to try one night; she then wanted those nights every time she earned them, and became Nyxara's favourite in battle and in the dungeon. Part 2 is the night she gives pleasure back: Nyxara had never liked anyone touching her; Thalassa was the first she allowed to; that night is the true beginning of Nyxara seeing her as a love interest. Approved illustrations (not locks): `game/art/concepts/twin-sovereigns/scenes/thalassas-reward-part-1.jpg` and `thalassas-reward-part-2.jpg`. Over time she grows into a match for the twins, which is why she is a boss and not a kept trophy. Nyxara is incredibly rough with pets who betray her, and surprisingly gentle with those who stay loyal. Thalassa is the loyal one.
- **Foil to Charlotte:** Thalassa taught her the line she holds. Charlotte's danger brought out a second self she is afraid of; Thalassa had a second self forced on her (the remaking) and is not afraid of it. Charlotte carries guilt for a wound she did not cause; Thalassa carries a grievance for a betrayal that did not happen as she believes. The cap on Charlotte's head is a promise kept to the dead. An older foil line put a mantle on Thalassa's shoulders; the enemy bible now follows v85c and the session notes, which give her a cropped tactical or field jacket, not a mantle ([`enemy_bible.md`](enemy_bible.md) §5.1, §12; [`boss_1_brief.md`](boss_1_brief.md) §9.7).
- **Phases, appearance:** two phases, decided. Confirmed change: phase 1, tattoos and brand glow purple/violet; phase 2, they turn red, the same red as Nyxara's, and her tentacles gain a red glow like Nyxara's tentacle arm. That red is Nyxara's trust: full freedom and the power to defeat her opponents, even the freedom to kill Nyxara herself. The bind on other pets stays; on Thalassa it does not. Every other phase-2 appearance change is TBD. **Phase 1 is the pistol** (owner, 2026-11-12): she fights with her own body and the green-flame pistol. That supersedes the earlier session note that put a kraken vehicle in phase 1. Phase 2 remains her own body and a few tentacles, with the confirmed red glow. Whether a kraken vehicle appears in some other form is not decided here.
- **Skin (owner, 2026-11-12):** tan, matching [`art_bible.md`](art_bible.md) §3.6.
- **Status:** exact HP, intents, card rewards, music, and a single age inside 21–35 remain open. Draft voice lines are in [`boss_voice_lines.md`](boss_voice_lines.md). How she is both the Conservatory's Grand Arbiter and devoted to Nyxara stays open; see [§11](#11-open-questions).

### 6.2 Aster Kensington, PhD — draft; stage 2

- **Name (owner, 2026-11-12):** Aster Kensington, PhD. She is a doctor. Short form Aster. Formerly the Lady Séraphine slot. That working name, and "the Quicksilver Mirror," are retired.
- **Who she is:** an original adult character in the 21–35 range (a single age is `TODO(owner)`). Mad scientist and engineer; a somewhat wild PhD, willing to do anything in the search for knowledge (owner, 2026-11-12); cute-plus-hot; big confident grin; commands settled ground and aerial drone designs; fights with technology and blue electricity. Contrast, decided: technology against Thalassa's living kraken tentacles and the Twin Sovereigns' flesh-grafting.
- **Story (owner, 2026-11-12):** her employer is the **Conservatory**. She has a canon scientific collaboration with **Vaelen**: Vaelen, in her work as a less-than-reputable medical doctor, feeds Aster interesting and useful knowledge. No foil between Aster and Charlotte is decided. Any tie to Scarlett remains open ([`boss_2_brief.md`](boss_2_brief.md) §9.4; [`character_2_brief.md`](character_2_brief.md) §5).
- **Status:** the Gallery slot, the Boss 2 number, and the Reflection stance-exam rules stay; look and personality are replaced. Phase pictures, rewards, and music are open. Visual draft v18a is not a lock. Draft voice lines are in [`boss_voice_lines.md`](boss_voice_lines.md).

### 6.3 The Twin Sovereigns, Vaelen and Nyxara — draft; stage 3

- **Names (owner, 2026-11-12):** **Vaelen, the Ivory Reliquary** and **Nyxara, the Obsidian Thorn** (individual titles, used on fight cards). Collective name in the lore: **The Flesh-Smiths**. The enemy bible's section heading **The Twin Sovereigns** is unchanged as a document heading.
- **Who they are (2026-11-12 session and briefs):** original adult women, twins, same face. Vaelen is the tall, stoic surgeon who rebuilds captives' bodies (v9c / duo v3d: silver/white hair, bone claw with scalpel tips and crimson suture thread). Nyxara is the playful sadist (v17a: long black straight hair with blunt bangs, red multi-tail flogger, violet tentacle arm). She is incredibly rough with pets who betray her, and surprisingly gentle with those who stay loyal.
- **Connection to Thalassa:** they captured her. Vaelen is the one she beat; Nyxara struck from behind, branded her, tended her, and shares the willing bond and Thalassa's Reward described in §6.1. Nyxara comes to feel true affection for her. How that capture ties into the run stays open; see [§11](#11-open-questions). Any direct foil or relationship meter with Charlotte or Scarlett is still undecided. Draft voice lines are in [`boss_voice_lines.md`](boss_voice_lines.md).
- **Connection to Aster (owner, 2026-11-12):** Vaelen has a canon scientific collaboration with Aster Kensington (§6.2, §6.5).
- **Status:** the Sovereign Tether and [H] cycles are on file in the bible and are **not** locked by the earlier 2026-11-12 session. Body and palette were reconciled in enemy bible v1.2 (two adult women; no green). Individual epithets and the collective name The Flesh-Smiths both stay (owner, 2026-11-12).

### 6.4 Other named figures

- **Rose-Halo Prelate** — stage-1 elite; a 29-year-old senior instructor in oxblood crimson and blackened steel, with a broken iron ring set with a rose-quartz gem. The ring stays with her; Boss 1 has none ([`enemy_bible.md`](enemy_bible.md) §5.0).
- **Dr. Verity Nightshade** — planned second stage elite (owner, 2026-11-12). A green-haired alchemist-scientist. She is a **random elite encounter** (owner, 2026-11-12), not a fixed step in the documented stage-1 order. Design in progress. Visual draft: `game/art/concepts/nightshade/nightshade-draft.jpg`. Cycle, lesson, age, HP, and other details stay open ([`enemy_bible.md`](enemy_bible.md) §2, §5.0, §13).
- **Stage-1 mobs** (names and lessons only): Sparring Mannequin, Chime-Heart Bell, Verdigris Sabreur (27, human duellist), Scissor-Glaive Dancer (construct), Cord-Bound Bailiff (31, salon enforcer). See [`enemy_bible.md`](enemy_bible.md) §5.0.
- **Charlotte's childhood friend** — mentioned only, never named or explained, on purpose ([`character_1_brief.md`](character_1_brief.md) §9.1).
- **Scarlett's client** — an intentional mystery for now (owner, 2026-11-12). Deliberately withheld, not a TODO. Unnamed in barks.

### 6.5 Duo bosses on higher difficulty — proposal, not a lock

Owner proposal (Afonso, 2026-11-12), recorded in [`game_design_document.md`](game_design_document.md) §6 and [`enemy_bible.md`](enemy_bible.md) §6.3. Not a roster row, not encounter data, and not a roadmap item. No numbers are set. Which stages, how many fights, and the tier list are still **TBD**. The Twin Sovereigns are already a native duo and are **proposed** as the template.

**Lore-linked pairings (owner, 2026-11-12).** Two examples are on file:

- **Nyxara with Thalassa**, her branded and willing favourite (the "Master NYX" brand; the capture and devotion are in §6.1).
- **Vaelen with Aster.** They have a scientific collaboration. Aster, a somewhat wild PhD employed by the Conservatory, is willing to do anything in the search for knowledge. Vaelen, in her work as a less-than-reputable medical doctor, feeds her interesting and useful findings. That collaboration is canon. It does not by itself lock a stage, a difficulty tier, or a move list.

> **Proposal (not canon) — how Vaelen and Aster might fight together.** Ideas only, for later tuning.
>
> 1. Aster's drones tag or "sample" a target; Vaelen's next step spends that sample as a surgical Weak, a graft, or a heavier hit.
> 2. Aster overclocks — more electricity, more drone hits — while Vaelen holds a Block or Brace to keep the experiment standing.
> 3. When one falls, the survivor "finishes the paper": Aster dumps the remaining charge, or Vaelen switches to a heavier cycle. Silhouettes already contrast (machines versus the stoic surgeon), which should help readability.

Open mechanical questions (pacing, phases, synergy, rewards, on-screen readability) stay in [`enemy_bible.md`](enemy_bible.md) §6.3.

Sources: [`enemy_bible.md`](enemy_bible.md) §5–§6 and §13; the three boss briefs; [`art_bible.md`](art_bible.md) §3.6–§3.9; [`game_design_document.md`](game_design_document.md) §6.

---

## 7. Relationship map

Solid lines are decided connections. Dashed lines are documented as open, unnamed, or mentioned-only.

```mermaid
flowchart TB
  subgraph playable [Playable]
    Charlotte[Charlotte]
    Scarlett[Scarlett]
    Sabine[Sabine]
  end
  subgraph bosses [Stage bosses]
    Thalassa[Thalassa]
    Aster[Aster Kensington]
    Vaelen[Vaelen]
    Nyxara[Nyxara]
  end
  Client["Scarlett's client\nintentional mystery"]
  Friend["Childhood friend\nmentioned only"]
  Conservatory[The Iron Conservatory]

  Friend -.->|cap is a promise to the dead| Charlotte
  Thalassa -->|mentor, then stage-1 boss| Charlotte
  Charlotte -->|guilt over the leaving| Thalassa
  Sabine -->|stayed with the wounded on that mission| Charlotte
  Sabine -.->|does not replace mentor or boss| Thalassa
  Scarlett -->|contract on| Thalassa
  Scarlett -->|recruited after the failed hit;\nlater dating if meter and side-quest| Charlotte
  Sabine -->|Field notes gate;\nromance optional| Charlotte
  Sabine -->|Sterile field gate;\nromance optional| Scarlett
  Vaelen ---|twins, shared face| Nyxara
  Vaelen -->|Thalassa defeated her, then was captured| Thalassa
  Nyxara -->|brand, care, willing devotion| Thalassa
  Client -.->|hired; deliberately withheld| Scarlett
  Conservatory -->|chief examiner| Thalassa
  Conservatory -->|employer| Aster
  Vaelen ---|scientific collaboration| Aster
  Aster -.->|no decided foil| Charlotte
```

**Pair meters** (owner, 2026-11-10; shape in [`character_2_brief.md`](character_2_brief.md) §2.3 is a proposal on top of the owner's rule). One meter per pair of playable characters, persistent across runs. It fills when they fight together. Full fighting benefits need the meter full **and** a mini side-quest:

| Pair | Side-quest gate | Romance |
| --- | --- | --- |
| Charlotte and Scarlett | Defeat Thalassa in a run with both in the party | After that gate, Charlotte decides to start dating her. Template for other pairs. |
| Charlotte and Sabine ("Field notes") | Three later fights: Charlotte lets an intercept resolve and speaks a written name | Optional, after the gate. Declining leaves them officer and stitcher. No Thalassa gate. |
| Scarlett and Sabine ("Sterile field") | Three fights: green vial clears Soiled and no touch card is played on Scarlett | Optional, after the gate, on Scarlett's offered bare hand. Declining keeps the refusal joke. |

No relationship meter is decided between the twins and Charlotte or Scarlett, or between Aster and anyone ([`boss_2_brief.md`](boss_2_brief.md) §9.4; [`boss_3_brief.md`](boss_3_brief.md) §9.4).

Sources: [`character_1_brief.md`](character_1_brief.md) §9; [`character_2_brief.md`](character_2_brief.md) §2; [`character_3_brief.md`](character_3_brief.md) §10; boss briefs §9.1 and §9.8.

---

## 8. Backstory timeline

Only the relative order the sources support. Items that are on file but not placed against this sequence sit at the end.

1. **Charlotte's childhood.** A friend dies in front of her. She keeps the cap as a promise and a wound. In that danger her bold side first switches on. The friend stays unnamed on purpose ([`character_1_brief.md`](character_1_brief.md) §9.1).
2. **Mentorship, before the game.** Thalassa teaches Charlotte and helps her overcome her shyness and survive in the real world ([`character_1_brief.md`](character_1_brief.md) §9.1; [`boss_1_brief.md`](boss_1_brief.md) §9.1).
3. **The mission before the game starts.** Thalassa saves Charlotte. A team that does not know Thalassa is alive leaves her for dead. **Sabine** is on that mission as the one who stays with the wounded, and keeps their names; the list she later dictates does not include Thalassa ([`character_1_brief.md`](character_1_brief.md) §9.1; [`character_3_brief.md`](character_3_brief.md) §9.1 and §10.1).
4. **Capture.** The Twin Sovereigns take her. She defeats Vaelen — no one had ever done that — and, wounded, is struck from behind by Nyxara. Vaelen grafts the tentacles; Nyxara brands her "Master NYX" ([`enemy_bible.md`](enemy_bible.md) §5.1 and §6.2; [`boss_1_brief.md`](boss_1_brief.md) §9.1 and §9.8). The sources narrate the leaving and the capture as one arc. They do not separately name the mission's original objective, and they do not give a second date for the capture.
5. **Recovery and staying.** Nyxara tends the wounds and shows loyalty. Once recovered, Thalassa does not return to the squad. She stays because she wants to ([`boss_1_brief.md`](boss_1_brief.md) §9.8).
6. **Thalassa's Reward, then love interest.** After missions she completes, the candlelit nights; refusal, then her request, then the nights she earns, then the night she is first allowed to touch Nyxara. She grows into a match for the twins ([`boss_1_brief.md`](boss_1_brief.md) §9.8). These nights are after she has chosen to stay. They are not dated against Scarlett's recruitment or the player's first run.
7. **Thalassa is missing; Scarlett has a contract on her.** Scarlett does not know about the leaving. She finds Charlotte, demands the target's whereabouts, and the recruitment beats in [`character_2_brief.md`](character_2_brief.md) §2 follow: the failed hit, the temporary stand-in deal, then the obsession paced across runs. Who placed the contract is an intentional mystery (owner, 2026-11-12), deliberately withheld. Whether the contract was placed before or after the mission is not dated.
8. **During playable runs.** Scarlett's "until she comes back" is answered at the end of stage 1, when Thalassa appears as the demo boss, remade and not returning to the seat. If Charlotte and Scarlett are both in the party, that defeat is also their relationship-meter side-quest. The player is later warned, by Thalassa's line, about fighting two Sovereigns ([`enemy_bible.md`](enemy_bible.md) §6.2). How the capture itself is staged in the run stays open; see [§11](#11-open-questions).

**On file, not placed in the order above:** when Aster's collaboration with Vaelen begins, relative to the capture or the run; when Sabine joins the party relative to Scarlett's recruitment (she is not Thalassa's replacement seat, but no join scene is dated); Dr. Verity Nightshade (now a random elite, still undated in the backstory); the phase-2 red glow as a moment in Thalassa's life rather than as a fight-phase tell; which stages or tiers use the duo-boss pairings.

Sources: [`character_1_brief.md`](character_1_brief.md) §9.1; [`character_2_brief.md`](character_2_brief.md) §2; [`character_3_brief.md`](character_3_brief.md) §9–§10; [`boss_1_brief.md`](boss_1_brief.md) §9; [`enemy_bible.md`](enemy_bible.md) §5.1 and §6.2.

---

## 9. Recurring motifs

These are patterns already present in the sources, not a new style guide.

- **Loyalty, leaving, and a betrayal that did not happen as believed.** The squad leaves Thalassa without knowing she is alive. She reads it as a failure of loyalty. Charlotte carries guilt for a wound she did not cause. Nyxara's shown loyalty is why Thalassa stays ([`character_1_brief.md`](character_1_brief.md) §9.1; [`boss_1_brief.md`](boss_1_brief.md) §9.4 and §9.8).
- **Two selves.** Charlotte hides a bold self under a uniform and is afraid of it. Thalassa had a second self forced on her in the remaking, and is not afraid of it. Scarlett performs sex at full volume and hides that almost no one has ever touched her ([`character_2_brief.md`](character_2_brief.md) §5; [`boss_1_brief.md`](boss_1_brief.md) §9.4).
- **Touch, gloves, and whose terms.** Charlotte's sheer left glove and Scarlett's single opera glove are called out as a deliberate team language ([`character_2_brief.md`](character_2_brief.md) §5). Scarlett's arc is the touch rule. Sabine is pleased when Scarlett will not touch her. Nyxara had not liked anyone touching her until Thalassa. Vaelen's draft includes an opera glove opposite the claw.
- **Brands, tattoos, and glow: violet to red.** "Master NYX" is Nyxara's glowing heart brand. In phase 1 Thalassa's tattoos and brand glow purple/violet; in phase 2 they turn Nyxara's red, and the tentacles take a red glow like Nyxara's tentacle arm — trust and freedom, not a tighter bind ([`boss_1_brief.md`](boss_1_brief.md) §9.8). Scarlett's heart tattoo and Charlotte's sapphires also glow with power. Nyxara's draft has a glowing red heart tattoo; Sabine uses silver hearts as costume only ([`character_3_brief.md`](character_3_brief.md) §9.3).
- **Colour claims.** Green is Thalassa's power colour; the 2026-11-12 twin notes forbid green on the twins ([`art_bible.md`](art_bible.md) §3.8). Royal blue, navy, and gold are Charlotte's, never an enemy's dominant colour ([`enemy_bible.md`](enemy_bible.md) §1). Stage 1 sits on ash rose, cold iron, ember amber, and near-black. The twins' session palette is crimson / oxblood and black. Violet tentacles are Thalassa's kraken flesh, including the arm grafted to Nyxara.
- **Stitching and closing wounds.** Sabine's stitch lines, Stitch meter, and vials. Vaelen's claw is wrapped with crimson suture thread, "a mid-surgery look" ([`art_bible.md`](art_bible.md) §3.8). No source says these two facts are one motif; they are listed together only as recurring stitch imagery.
- **Exams and telegraphs.** The Conservatory fight is an exam Thalassa still runs. Aster runs the stance exam. Charge, Brace, and published following steps are how the world shows a promised blow ([`enemy_bible.md`](enemy_bible.md) §3; [`boss_1_brief.md`](boss_1_brief.md) §9.2).
- **Living flesh, grafting, and machines.** The decided contrast among the three bosses: Thalassa's living tentacles, the twins' flesh-grafting, Aster's technology ([`boss_2_brief.md`](boss_2_brief.md) §9.1).
- **The cap and the uniform.** Charlotte's cap is a promise kept to the dead, and a tell (adjusts it when nervous, tips it when confident, lets it slip in Overdrive, holds or reaches for it when defeated). The formal coat is the officer holding the line; loosened pieces are the other self. The enemy bible now follows the v85c jacket, not the older mantle line ([`enemy_bible.md`](enemy_bible.md) §5.1, §12).
- **Candles.** Scarlett's kit includes a candle card (self-inflicted cost to charge the Heart). Thalassa's Reward is candlelit. **No source ties these two uses together.**

Sources: cited in each bullet.

---

## 10. Glossary of in-world terms

Mechanical definitions of Allure, stance, content tiers, and hooks remain in [`../GLOSSARY.md`](../GLOSSARY.md) and [`../../game/docs/rules-v0.md`](../../game/docs/rules-v0.md). This list is for names and terms that appear in the world.

| Term | Meaning in the sources |
| --- | --- |
| The Iron Conservatory | Stage 1. A nocturnal duelling academy and velvet salon. The demo stage. |
| Grand Arbiter | Title in use for Thalassa, chief examiner of the Conservatory. |
| The Iron Tide | Thalassa's epithet in the enemy bible. Her personal name is final. |
| The Quicksilver Gallery | Stage 2. The stage name stays after the mirror personality was retired. |
| The Sovereign Sanctum | Stage 3. |
| The Twin Sovereigns | Vaelen and Nyxara, the stage-3 boss pair. |
| The Flesh-Smiths | Collective name for Vaelen and Nyxara in the lore (owner, 2026-11-12). |
| Ivory Reliquary / Obsidian Thorn | Individual epithets for Vaelen and Nyxara. Used on fight cards (owner, 2026-11-12). |
| Master NYX | Nyxara's brand on Thalassa, written on the body. On other pets it binds them against rebellion. |
| Thalassa's Reward | The candlelit nights after Thalassa's missions, and the later night that begins Nyxara seeing her as a love interest. Design lore only. |
| Field notes | Charlotte and Sabine pair gate: the names of the wounded, written in Charlotte's field book. |
| Sterile field | Scarlett and Sabine pair gate: clearing Soiled without a touch card. |
| Invitation, Quiet, Soiled, the Heart | Scarlett's kit words. Quiet attacks do not break a lure. Soiled is being touched on someone else's terms. |
| Stitch, Offer, Close the Wound, Set the Seam, Open | Sabine's kit words and overdrive. |
| Strain and Command | Charlotte's two meters (danger/stress and winning). Not the same as Allure. |
| Rose-Halo Prelate | Stage-1 elite; senior instructor. Her broken iron ring is hers; Boss 1 has none. |
| Dr. Verity Nightshade | Planned second stage elite; a random elite encounter. Cycle, lesson, age, and other details stay open. |

---

## 11. Open questions

Items resolved by owner decisions dated 2026-11-12 are listed first, then what is still open. The briefs and the other docs named below were aligned in the same documentation pass. Issues #25, #50, and #53 were not edited.

### 11.0 Resolved in this file (owner, 2026-11-12)

| Decision | Notes |
| --- | --- |
| Explicit adult content is allowed in the Steam/PC base game and may affect gameplay. The DLC-only T2 rule is stale. | Recorded in [`game_design_document.md`](game_design_document.md) §4, [`../moon/ROADMAP.md`](../moon/ROADMAP.md) D8, `README.md`, [`../DOCUMENTATION_STANDARDS.md`](../DOCUMENTATION_STANDARDS.md), and [`character_2_brief.md`](character_2_brief.md) §1. Issues #25, #50, and #53 were not edited. |
| The name is **Thalassa**. It is final. Alternatives Ondine, Calypso, and Morwenna are dropped. | Title in use remains Grand Arbiter. |
| Who hired Scarlett is an intentional mystery. Deliberately withheld, not a TODO. | Unnamed in barks. |
| Aster's employer is the Conservatory. | |
| Vaelen and Aster have a canon scientific collaboration and are an additional lore-linked duo-boss pairing. Nyxara with Thalassa remains the other example. | Fight ideas for Vaelen with Aster are a proposal, not a lock. Which stages or tiers use the pairs is still TBD. |
| Thalassa's skin is tan. | [`art_bible.md`](art_bible.md) §3.6 matches. |
| Thalassa's phase 1 is the pistol. | The earlier session note that put a kraken vehicle in phase 1 is superseded. |
| Draft boss voice lines are on file, marked changeable. | [`boss_voice_lines.md`](boss_voice_lines.md) |
| The twins' individual epithets and the collective name **The Flesh-Smiths** both stay. Individual titles on fight cards; collective name in the lore. | [`enemy_bible.md`](enemy_bible.md) §6.2 |
| **Dr. Verity Nightshade** is a random elite encounter. | Cycle, lesson, age, and other details stay open. |

### 11.1 Names, titles, and identity

| Question | Source |
| --- | --- |
| A single age for Thalassa inside 21–35. | [`boss_1_brief.md`](boss_1_brief.md) §9.6 |
| A single age for Aster inside 21–35. The old 30 is not carried forward. | [`boss_2_brief.md`](boss_2_brief.md) §9.6; [`enemy_bible.md`](enemy_bible.md) §6.1 |
| A single age for each twin inside 21–35, and what to do with the 31 in the old Nyxara sentence. | [`boss_3_brief.md`](boss_3_brief.md) §9.6 |

### 11.2 Story holes

| Question | Source |
| --- | --- |
| How Thalassa can be both the Conservatory's Grand Arbiter and devoted to Nyxara. This stays open and may need some changes. Proposals are in the box at the end of this file. | [`boss_1_brief.md`](boss_1_brief.md) §9.1, §9.8 |
| How Thalassa's capture ties into the run beyond the existing warning. This stays open. Proposals are in the box at the end of this file. | [`boss_3_brief.md`](boss_3_brief.md) §9.1, §9.6; [`enemy_bible.md`](enemy_bible.md) §6.2 |
| Any tie between Scarlett and Aster. | [`character_2_brief.md`](character_2_brief.md) §5 |
| Any foil between Aster and Charlotte. | [`boss_2_brief.md`](boss_2_brief.md) §9.4 |
| Dr. Verity Nightshade: cycle, lesson, age, and other details. She is a random elite encounter; those remaining details stay open. | [`enemy_bible.md`](enemy_bible.md) §2, §5.0, §13 |
| Rest-node values, reward values, artifacts, and potions (run-structure document, not yet written). | [`enemy_bible.md`](enemy_bible.md) §2, §13 |
| A stage-2 theme word, if "stance reading" is not the whole Gallery theme now that vanity is retired. | [`boss_2_brief.md`](boss_2_brief.md) §9.6 item 19 |
| Relationship-meter numbers and the order of combo unlocks. Scarlett's full-Heart visual state for Duet. | [`character_2_brief.md`](character_2_brief.md) §6 |
| Whether Charlotte keeps Allure, stance, both, or a fusion (`HOOK-001.md` is not in the tree). | [`../moon/ROADMAP.md`](../moon/ROADMAP.md); [`../../game/docs/decisions/ROSTER-COOP-001.md`](../../game/docs/decisions/ROSTER-COOP-001.md) |

### 11.3 Remaining source conflicts

Resolved in the bibles (not repeated as open): T2 in the base game; Thalassa's jacket not a mantle; Thalassa's tan skin; the pistol in phase 1; Boss 3 as two adult women. The following are still open.

| Conflict | Source |
| --- | --- |
| **Tentacle light.** Session: violet-flaming back tentacles, green as power colour. Bible: violet glow on the tentacles, green flame as the accent. | [`boss_1_brief.md`](boss_1_brief.md) §9.7 |
| **Tether colour.** Not green, exact colour TBD. Older bible text had an emerald-amber line. | [`boss_3_brief.md`](boss_3_brief.md) §9.7; [`enemy_bible.md`](enemy_bible.md) §6.2 |
| **Sovereign Tether and [H] cycles** are stated in the bible; the session left HP, phases, intents, and the two-boss mechanic undecided. | [`boss_3_brief.md`](boss_3_brief.md) §9.3, §9.7; [`enemy_bible.md`](enemy_bible.md) §6.2 |
| **Which sentence owns Aster's one Brace** (§3.5 says phase 2; §6.1 says phase 3). | [`boss_2_brief.md`](boss_2_brief.md) §9.3, §9.6; [`enemy_bible.md`](enemy_bible.md) §3.5, §6.1, §13 |
| [`enemy_design.md`](enemy_design.md) still lists placeholder boss names (Rival Adept, Mirror Duellist) and an outdated "still open" list, while saying the bible will replace that draft. | [`enemy_design.md`](enemy_design.md) §5, §9 |
| Boss 1 and Boss 3 briefs record which §9.7 conflicts the enemy bible v1.3 already reconciled, and which conflicts stay open. | [`boss_1_brief.md`](boss_1_brief.md) §9.7; [`boss_3_brief.md`](boss_3_brief.md) §9.7 |

### 11.4 Voice, presentation, and rewards

Draft voice tables now live in [`boss_voice_lines.md`](boss_voice_lines.md). They are changeable, not locks. Briefs still list empty voice TODOs.

| Question | Source |
| --- | --- |
| Card rewards and music cues for all three bosses. None are decided. | [`boss_1_brief.md`](boss_1_brief.md) §9.3; [`boss_2_brief.md`](boss_2_brief.md) §9.3; [`boss_3_brief.md`](boss_3_brief.md) §9.3 |
| NSFW gameplay hooks for Aster and the twins. Permission in the bible is not a move list. | [`boss_2_brief.md`](boss_2_brief.md) §9.3; [`boss_3_brief.md`](boss_3_brief.md) §9.3; [`enemy_bible.md`](enemy_bible.md) §1 |
| Thalassa teasing and defeated presentations; other phase-2 appearance beyond the red glow; whether a kraken vehicle still appears in some other form. | [`boss_1_brief.md`](boss_1_brief.md) §9.6 |
| Aster phase-3 mass on the v18a body; how drones meet the no-summons rule. | [`boss_2_brief.md`](boss_2_brief.md) §9.3, §9.6; [`enemy_bible.md`](enemy_bible.md) §13 |
| Twin phase pictures, including the survivor read; 360×576 pair layout. | [`boss_3_brief.md`](boss_3_brief.md) §9.6 |
| Manifest tier tags for boss sprites now that T2 may appear in the base game. | [`boss_1_brief.md`](boss_1_brief.md) §9.6; [`boss_2_brief.md`](boss_2_brief.md) §9.6 |
| Named colours still open on jackets, gloves, and grounds, as listed in each brief's "Still open." | [`boss_1_brief.md`](boss_1_brief.md) §9.6; [`boss_2_brief.md`](boss_2_brief.md) §9.6; [`boss_3_brief.md`](boss_3_brief.md) §9.6 |
| Charlotte: which actions speed Strain decay; Overdrive-from-defeated thresholds; exact meter numbers; remaining visual passes; relationships beyond Scarlett and Thalassa. | [`character_1_brief.md`](character_1_brief.md) §9.8 |
| Scarlett: Invitation and Heart numbers; standing neutral look and Heart glow states. | [`character_2_brief.md`](character_2_brief.md) §6 |
| Sabine: Stitch cap, vial amounts, harden amount, defeated HP threshold, and the eight turnaround drawings. | [`character_3_brief.md`](character_3_brief.md) §9.8, §14 |

### 11.5 Duo-boss pairings

Nyxara with Thalassa and Vaelen with Aster are the two lore-linked examples (owner, 2026-11-12). The following stay open.

| Question | Source |
| --- | --- |
| Which stages, on which tiers, become duo fights, and how many of those fights. The tier list is TBD. | [`game_design_document.md`](game_design_document.md) §6; [`enemy_bible.md`](enemy_bible.md) §6.3, §13 |
| How HP and intent pacing work when two bosses share a fight; shared versus separate phases; synergy; rewards; how pairings are chosen; on-screen readability. Fight ideas for Vaelen with Aster are proposals only. | same |

---

## Proposal (not canon)

These are suggestions only. They are not implied as fact and should not be treated as locked.

**How Thalassa can be both Grand Arbiter and devoted to Nyxara** (stays open; may need some changes):

1. She kept the Grand Arbiter title and still administers Conservatory exams after she stayed; the office and the devotion simply coexist.
2. The exam is her manner in the fight — a professional bearing — and the Conservatory allegiance can be rewritten later if the two roles clash.
3. The Conservatory still prints her title, but her authority there now sits in an uneasy arrangement with the Sovereigns, or is not fully known inside the academy.

**How Thalassa's capture fits into the run** (stays open):

1. The only run hook is her warning, "I only ever saw one of them," at the stage-1 fight; the Sanctum pays it off.
2. A rest-node or reward document after the mission's aftermath (a field note, a scar, a name Sabine will not put on her list) points at two enemies without staging a cutscene.
3. Defeating Thalassa in a run unlocks a later map beat or bark set that makes the capture explicit before stage 3, especially if Scarlett is in the party. The contract itself remains a mystery.

Fight ideas for Vaelen with Aster are in §6.5, also marked as proposals.
