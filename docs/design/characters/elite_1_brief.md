# Elite 1 Design Brief — Rose Halo, the Rose-Halo Prelate — DRAFT

> **Status**: in the repo as a working draft, not locked. Open items are marked `TODO(owner)`. Section order follows [`elite_2_brief.md`](elite_2_brief.md) (an elite: no phases, no Brace), which in turn follows [`boss_1_brief.md`](boss_1_brief.md). Built from `/workspace/briefs/elite_1_brief.md`. Fight numbers are **[H]** from [`enemy_bible.md`](../bibles/enemy_bible.md) §4 and §5.0. Anything not decided is a `TODO(owner)`. Lines marked **Owner, 2026-11-16/17** come from the owner's design sessions and are not yet written into the bibles.
> **Content**: Steam/PC base game. Tiers per [`game_design_document.md`](../game_design_document.md) §4: the three approved images are tagged T1 by file name. Enemies are at least T1 (`enemy_bible.md` §1). A T2 set for her is `TODO(owner)`.
> **Visual reference** (approved key art on `main`, [PR #86](https://github.com/ACFHarbinger/Project-Rogue-Play/pull/86), commit `e0200f0`, merge `03c7c86`, 2026-11-17 02:01 Lisbon):
> - [`game/art/concepts/elite-1/prelate/prelate-combat.jpg`](../../../game/art/concepts/elite-1/prelate/prelate-combat.jpg) — 1280×720, 403961 bytes, sha256 `1be981e017a859c22948d121a87347de417a02425e9b95e98b8e90383cf6f8bc`. Combat art, conversation lock H3-b (edit chain A4-b → G12 → H3-b).
> - [`game/art/concepts/elite-1/prelate/prelate-allure-t1-defiant.jpg`](../../../game/art/concepts/elite-1/prelate/prelate-allure-t1-defiant.jpg) — 864×1152, 421808 bytes, sha256 `53da9d508a4df729880e65e20a6440cec04d8a1f4228c3b9d861a2c9dbffeb4d`. Allure, defiant while tamed, conversation lock Y1-a.
> - [`game/art/concepts/elite-1/prelate/prelate-allure-t1-devoted.jpg`](../../../game/art/concepts/elite-1/prelate/prelate-allure-t1-devoted.jpg) — 864×1152, 390588 bytes, sha256 `d63fe649c68894da9a54b16550d422d8e09ed32ea1029bfc649a0e01a8aa4847`. Allure, fully devoted, conversation lock E12-a (same file as `/workspace/rosed/E12-a.jpg`).
>
> Approved art is the visual canon for this brief. None of the three is the 5:8 standing master the bible asks for (`enemy_bible.md` §8).
> **Who she is**: the first stage elite, an optional branch on stage 1 before Boss 1 (`enemy_bible.md` §2); she can also appear as an elite after stage 1. A senior instructor of the Iron Conservatory ([`lore_bible.md`](../bibles/lore_bible.md) §4.2, §6.4) who gave the academy everything, was passed over for Arbiter, and turned to Nyx.

This file is `elite_1_brief.md` because the Prelate is the first documented stage elite, matching `elite_2_brief.md` and the `game/art/concepts/elite-1/` folder. `elite_2_brief.md` previously said the Prelate had no separate brief; that line is updated in the pending doc pass (§9.7).

---

## 1. Age, Proportions & Bearing [Tier: T1]

- **Stated age**: **33** (owner, 2026-11-16), replacing the 29 on file. Thalassa is **32** (owner, same session), so Rose is the elder of the two, one reason she believed the Arbiter post was hers. Every prompt behind the approved art already says "about 33". The docs still say 29 (§9.7).
- **Build** (approved art and prompts): hourglass figure, large bust, very wide hips and a large, round rear, narrow waist, slim legs. `TODO(owner): height.`
- **Bearing**: a senior instructor; her voice table frames the fight as a lesson in order and form (`boss_voice_lines.md` §7). Approved art: a stern instructor's frown with a manic gleam in combat (a manic grin over the shoulder); defiant while tamed, then fully surrendered, in the two allure images.

---

## 2. Hair, Face & Constant Signature Features [Tier: Steam base]

- **Hair**: long, loose, wild dark rose-red.
- **Eyes**: ash-rose (prompts); read as rose-pink in the allure images.
- **The broken iron ring**: a narrow broken iron ring, like a cracked halo, floating behind her head, set with a rose-quartz gem glowing ember. Hers, not Boss 1's (`enemy_bible.md` §5.0; `lore_bible.md` §6.4). In the approved art the ring carries short iron spikes. Charge fills the ring with ember (bible).
- **Halo tentacles** (approved art; she keeps the halo and tentacles regardless of the violet reservation — owner, 2026-11-18): a crown of thick, glossy dark-violet suckered tentacles grows from the broken halo and spreads around her head and shoulders; in the combat image they also coil at her waist and thighs and form a tentacle thong. Origin: `TODO(owner)` (a Flesh-Smith graft, as with Thalassa, is the obvious reading but is not decided). The bible's violet reservation is a doc-update item (§9.7).
- **Tattoos** (approved art; all glow violet-purple):
  - a small rose (prompt: a rose-and-broken-ring insignia marking her rank as prelate) on her left breast;
  - a heart-collar tattoo around her neck (under the leather collar in the allure images);
  - on her bare lower back, at the base of the spine, "Master NYX" over a small heart (stacked in the combat and defiant images, one line in the devoted image).
  - No other tattoos (the defiant image was edited to remove an extra arm heart).
- **Circlet**: the prompts list "a thin iron circlet on her brow"; it is not a clear read in the approved images. Keep or drop is **OPEN** (§9.7).

---

## 3. Canonical Colour Palette (Named Colours Only — No Hex) [Tier: Steam base]

- **Bible colours**: oxblood crimson and blackened steel (`enemy_bible.md` §5.0), inside the stage-1 family of ash rose, cold iron and ember amber on near-black (`enemy_bible.md` §1).
- **Hair**: dark rose-red. **Eyes**: ash-rose.
- **Ring**: dark iron, rose-quartz gem, ember glow.
- **Tentacles and tattoos**: dark violet flesh; violet-purple glow.
- **Cloth and armour**: oxblood-crimson leotard and detached sleeves, blackened-steel clasp, chest plate and knee guards, sheer ash-rose sash panels, black thigh-highs and heels.
- **Ground**: near-black; a ruined academy courtyard with scorched columns, a broken fountain, burning towers and dark roses (combat image); Nyx's candlelit dungeon (allure pair).

> **Proposal (not canon)** — dominant colour for the 360×576 read. **Recommended:** oxblood crimson, as the bible states, with violet as the power accent.

---

## 4. Silhouette & Sprite Readability (`360×576`) [Tier: Steam base]

The combat image is 16:9 key art seen from behind, so it is the reference, not the 5:8 master (832×1344).

1. **Head**: the broken ring with the rose-quartz gem, and the tentacle crown around it — her identity mass (the bible's drop test restyles the ring first if she is confused with Boss 1).
2. **Weapon**: a long blackened-steel halberd with a gun barrel built into the shaft below the blade, carried across her shoulders.
3. **Back**: bare back with "Master NYX" and the heart.
4. **Legs**: black thigh-highs with steel knee guards; tentacles coiled at the thighs.

`TODO(owner): a front or three-quarter standing pose for the sprite.` Thalassa also carries violet tentacles, so the ring, the rose-red hair and the halberd are what separate the two at ship size.

---

## 5. Presentation [Tier: T1]

No phases. Presentation changes are one mass and one accent, not a new wardrobe (`enemy_bible.md` §8).

| State | What is decided | What is open |
| :--- | :--- | :--- |
| Combat / idle | H3-b: walking away, looking back with a manic grin, halberd across her shoulders. | `TODO(owner): a front-facing fight pose.` |
| Charge | The ring fills with ember (bible). | `TODO(owner): whether the tentacles react too.` |
| Allure, defiant while tamed (Y1-a) | In Nyx's candlelit dungeon, matching Thalassa's scene: on her knees with chained wrists, collar and leash, glaring back with clenched teeth; whip welts on her rear; Nyx seated behind her, pulling her hair with her tentacle hand and holding a whip, the leash running between them. | — |
| Allure, fully devoted (E12-a) | Same dungeon: kneeling with back arched, flushed, tongue out and drooling, surrendered; collar and leash held by Nyx's tentacle hand; tentacles cover her chest and form a thong. | — |
| `defeated` | Not decided. | `TODO(owner).` |

Whip, collar and leash are welcome in her allure art (owner, 2026-11-17).

---

## 6. Outfit Specs [Tier: T1]

### 6.1 Combat body — approved H3-b

This is her outfit (owner, 2026-11-18): the backless battle leotard in the approved art, not the cassock register in the clothing guide (§9.7).

- Sleek oxblood-crimson high-cut leotard with a deep plunging neckline held by a blackened-steel clasp; small blackened-steel chest plate; completely backless down to the base of the spine; narrow steel-trimmed front loincloth panel.
- Long, sheer ash-rose sash panels trailing from her hips "like torn academy colours".
- Detached oxblood sleeves with steel cuffs; black thigh-high stockings with blackened-steel knee guards; strappy black heels.
- A dark-violet tentacle thong and tentacle coils at the waist and thighs, leaving the lower-back tattoo uncovered.

### 6.2 Allure pair — approved Y1-a and E12-a

Practically no clothing: a black leather collar and leash, a thin black strap at the chest (defiant) or halo tentacles across the chest (devoted), a black or tentacle thong, and pink whip welts on the rear. Nyx appears with her: long straight black hair, violet eyes, black lace lingerie, lace thigh-highs with garters, and a dark-violet tentacle hand. The pair mirrors Thalassa's dungeon scenes with Nyx.

---

## 7. Expression Sheet (Visual Only) [Tier: T1]

| Expression ID | What is decided | Eyes, mouth, body |
| :--- | :--- | :--- |
| Combat | Manic grin over the shoulder (H3-b). | Stern instructor's frown with a manic gleam. |
| Defiant | Clenched teeth, glare, blush (Y1-a). | — |
| Devoted | Heart-dazed eyes, tongue out, drooling, flushed (E12-a). | — |
| `teasing`, `flustered`, `climax_adjacent` | Not decided. | `TODO(owner).` |

---

## 8. Turnaround & Colour-Key Shot List [Tier: Steam base]

1. **Shot 01 — Combat key art**: H3-b, on `main`.
2. **Shot 02 — Allure, defiant while tamed**: Y1-a, on `main`.
3. **Shot 03 — Allure, fully devoted**: E12-a, on `main`.
4. **Shot 04 — 5:8 standing master**: `TODO(owner)`.
5. **Shot 05 — Charge read**: the ring filling with ember at 360×576. `TODO(owner)`.
6. **Shot 06 — Mark callout**: rose tattoo, heart-collar, lower-back text. `TODO(owner)`.
7. **Shot 07 — T2 set**: `TODO(owner)`, if wanted.

---

## 9. Non-Visual Material — DRAFT

### 9.1 Identity

- **Name**: roster title **Rose-Halo Prelate** (all bibles; renamed from "Rival Adept", `enemy_bible.md` §4). Personal name **Rose Halo** (owner's sessions and the art commit), not in the bibles. `TODO(owner): how it appears on the fight card.`
- **Role**: optional stage-1 elite branch before Boss 1; can also appear as an elite after stage 1. How a later-stage roll is made is open ([`run_structure.md`](../run_structure.md) §3).
- **Devotion and betrayal** (owner, 2026-11-16): she was genuinely, extremely devoted to the academy, with no mask or pretence. When the Arbiter post went to Thalassa, she felt betrayed: she believed her seniority entitled her to it. That betrayal drove her to Nyx. The approved art shows the result: Nyx's "Master NYX" mark, a collar and leash, and halo tentacles.
- **Bible voice still fits the early Rose**: "I am not the Arbiter. I am the class you should have passed to reach her." (`boss_voice_lines.md` §7).
- **Timeline**: `TODO(owner)` — where her passing-over and her turn to Nyx sit in `lore_bible.md` §8, relative to Thalassa's capture, her return as Grand Arbiter, and the first run.
- `TODO(owner)`: whether the burning academy courtyard in the combat image is a story beat (she turned on the Conservatory) or only a setting.

### 9.2 Voice

Draft barks are on file in [`boss_voice_lines.md`](../boss_voice_lines.md) §7 (intro, Charge, low HP, defeat, player Climax, player death). They predate the betrayal lore and do not mention Nyx.

> **Proposal (not canon)** — let one or two barks carry the grievance (seniority, the post she earned) while the rest keep the instructor's order and form. **Recommended:** the low-HP and defeat lines, where the mask of the lesson can slip. Wording `TODO(owner)`.

### 9.3 Kit, intents, and numbers

From `enemy_bible.md` §4 and §5.0, all **[H]**. Her HP and every other number will be calibrated through tests and playtesting (owner, 2026-11-18).

- **HP solo**: 45–50, provisional until playtesting (§9.7). **Co-op**: 85 [H], provisional with that range; the Attack 16 becomes `all` at 10 each.
- **Cycle**: Attack 9; Block 10 + Attack 6 (one compound step); Charge; Attack 16.
- **Teaches**: the compound step and Charge, the stage-1 mob lessons in one cycle. A well-timed Climax that eats the whole Block 10 + Attack 6 step is a success.
- **Allure**: human elite; she baits and does not Brace. No phases, no Brace.
- **Drop tests**: if she falls in under 4 turns with the Attack 16 unseen in more than half of runs, raise the tested HP above the provisional 45–50 band before any cycle change; if she is confused with Boss 1 at ship size, restyle the ring first.

### 9.4 Foil and relationships

- **Thalassa (32)**: the Arbiter she outranks in years but not in office.
- **Nyx (Nyxara)**: the one she turned to; her keeper in the allure pair, as in Thalassa's scenes.
- **Dr. Verity Nightshade**: the other stage-1 elite; both can appear after stage 1.
- `TODO(owner)`: any tie to Charlotte, Scarlett or Sabine.

### 9.5 What this needs from the rules core

Nothing new: compound step and Charge are live intents. Encounter data on `main` is `game/data/encounters/p_a/elite_rival_adept.json`, an older row that still stores 45, the low end of the provisional solo range 45–50, and the same cycle. That file is unchanged until playtesting picks one value.

### 9.6 Still open

1. **Iron circlet vs the "Circlet Guard" name**. OPEN.
2. Tentacle origin in the lore (§2).
3. Timeline placement; whether the burning courtyard is a story beat (§9.1).
4. Personal name on the fight card (§9.1).
5. Height (§1); dominant colour (§3).
6. Front-facing sprite pose and 5:8 master (§4, §8).
7. Voice update (§9.2); T2 set (§8).

Not open: HP and the other numbers are calibrated through tests and playtesting; the tentacles, halo and leotard are decided (owner, 2026-11-18).

### 9.7 Conflicts between repo docs and owner decisions (for a doc-update pass the owner approves)

1. **Age 29 → 33** — `enemy_bible.md` §5.0 ("A 29-year-old senior instructor…"); `lore_bible.md` §6.4 ("a 29-year-old senior instructor") and §11.1 (ages list: "Rose-Halo Prelate 29"); `boss_1_brief.md` §1 (the Prelate's 29 in its list of taken ages); `roster_gaps_decision_sheet.md` (Thalassa 32 "clear of the Prelate's 29"); `boss_voice_lines.md` §7 ("A 29-year-old senior instructor…").
2. **Thalassa 32** — `lore_bible.md` §11.1 and the roster-gaps sheet still list it as a recommendation, not a decision; the reason given ("clear of 29–31") would need rewording now that Rose is 33.
3. **Devotion and betrayal lore** — `lore_bible.md` §4.2/§6.4 describe a loyal senior instructor only; no passing-over, no turn to Nyx, no relationship-map edge to Nyxara.
4. **Brief exists** — `elite_2_brief.md`: "The Rose-Halo Prelate remains the first elite and has no separate brief."
5. **Wardrobe** — `docs/design/guides/image_gen/womens_clothing_design_guide.md` cast table: "No separate brief yet. Use the cassock / cope / halo register"; the approved art is a backless battle leotard. Owner, 2026-11-18: the leotard in the art stays; the guide's row needs updating.
6. **HP** — docs state solo HP as 45–50, provisional until playtesting (`enemy_bible.md` §4 and §5.0, and §9.3 above). `game/data/encounters/p_a/elite_rival_adept.json` still stores 45 and is unchanged. Owner, 2026-11-18: playtesting replaces the range with one value, and the docs and data should then agree.
7. **Violet** — `enemy_bible.md` §6.0 keeps violet kraken flesh with Thalassa and Nyxara's grafted arm; the approved art gives Rose violet halo tentacles, and the bible never mentions them. Owner, 2026-11-18: she keeps the tentacles and halo; the bible's reservation needs a note for her.
8. **Brand colour** — the Brand-Kept Acolyte's Nyx mark is crimson, "not violet" (`enemy_bible.md` §6.0); Rose's "Master NYX" glows violet.
9. **Circlet** — her prompts include an iron circlet; Boss 4 is named the Circlet Guard ([`boss_4_brief.md`](boss_4_brief.md)). (OPEN)
10. **Art references** — `art_bible.md` §3 has no Prelate entry and does not list the PR #86 files.

**Sources**: `/workspace/briefs/elite_1_brief.md`; `enemy_bible.md` §1, §2, §4, §5.0, §6.0, §8; `lore_bible.md` §4.2, §6.4, §8, §11.1; `roster_gaps_decision_sheet.md`; `boss_voice_lines.md` §7; `run_structure.md` §3; `elite_2_brief.md`; `docs/design/guides/image_gen/womens_clothing_design_guide.md` cast table; `game_design_document.md` §4; the three PR #86 images and their prompts in `/workspace/rose7/`, `/workspace/rose8/`, `/workspace/rosed/`; owner sessions of 2026-11-16 and 2026-11-17.
