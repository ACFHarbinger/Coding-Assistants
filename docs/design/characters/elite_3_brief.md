# Elite 3 Design Brief — Empress Michiko Kawashima, the Necromancer — DRAFT

> **Status**: in the repo as a working draft, not locked. Open items are marked `TODO(owner)`. Section order follows [`elite_2_brief.md`](elite_2_brief.md) (an elite: no phases, no Brace). New brief: no Necromancer text exists in any doc on `main`; only her key art does. Everything below the art comes from the owner's design sessions (November 2026) or is marked `TODO(owner)` or **Proposal (not canon)**. Fight numbers are proposals checked against `enemy_bible.md` §4 bands, all **[H]**.
> **Content**: Steam/PC base game. Tiers per [`game_design_document.md`](../game_design_document.md) §4: the allure image is tagged T1 by file name. Enemies are at least T1 (`enemy_bible.md` §1). A T2 set is `TODO(owner)`.
> **Visual reference** (approved key art on `main`, [PR #85](https://github.com/ACFHarbinger/Project-Rogue-Play/pull/85), commit `f4d0285`, merge `2d1349b`, 2026-11-17 02:01 Lisbon):
> - [`game/art/concepts/elite-3/necromancer/necromancer-combat.jpg`](../../../game/art/concepts/elite-3/necromancer/necromancer-combat.jpg) — 1280×720, 402062 bytes, sha256 `e086fe22c644514eebb1d2367361537418bd943b6f46f1332816d7f648c12472`. Combat art, conversation lock K-FGa (edit chain E-3a → J-ADb → K-FGa; same file as `/workspace/necro/K-FGa.jpg`).
> - [`game/art/concepts/elite-3/necromancer/necromancer-allure-t1.jpg`](../../../game/art/concepts/elite-3/necromancer/necromancer-allure-t1.jpg) — 1280×720, 351993 bytes, sha256 `a605afd3040168447d7bf1487ddf3ec906ca8277807dfc96ce0d9a69b34c0b9b`. T1 allure, conversation lock P-B3 (same file as `/workspace/necro/P-B3.jpg`).
>
> Approved art is the visual canon for this brief. Neither image is the 5:8 standing master the bible asks for (`enemy_bible.md` §8).
> **Who she is**: a deposed "empress of the dead" — cold, driven by revenge and domination — with two bound followers: Izumi Uma, her undead lady-in-waiting, and her own revived dog as a bone-and-shadow hound. Her register is the cold contrast to the Circlet Guard's warmth ([`boss_4_brief.md`](boss_4_brief.md)) and to the Nyxara–Thalassa devotion.

This file is `elite_3_brief.md` because the art already sits in `game/art/concepts/elite-3/necromancer/` on `main` (PR #85): the Necromancer holds the elite-3 slot, after the Rose-Halo Prelate (elite 1, [`elite_1_brief.md`](elite_1_brief.md)) and Dr. Verity Nightshade (elite 2). No doc uses the number for anyone else, so the numbering is free and consistent.

---

## 1. Age, Proportions & Bearing [Tier: T1]

- **Stated ages**: Michiko `TODO(owner)`; Izumi `TODO(owner)`.
- **Build** (approved art): Michiko tall and statuesque, full bust, narrow waist, curvy hips, long legs. Izumi slighter, with a full bust under a loose kimono. `TODO(owner): heights.`
- **Bearing**: Michiko cold and imperious — chin up, an outstretched commanding hand in combat; languid and untroubled in the library, reading while her servant hangs behind her. Izumi hunched and pleading, a flicker of fear and awareness in an otherwise bound body. The hound low and prowling at Michiko's side.

---

## 2. Hair, Face & Constant Signature Features [Tier: Steam base]

| | Michiko Kawashima | Izumi Uma | The hound |
| :--- | :--- | :--- | :--- |
| **Face** | Japanese; cold, faintly amused half-lidded look; dark lips | Japanese; pale, drawn, frightened, mouth open | Canine skull of bare bone, bared fangs |
| **Hair / coat** | Long black hair, partly gathered high with long loose strands | Long, loose, unkempt black hair | Tatters of dark fur and shadow over a bone frame |
| **Eyes** | Violet in the allure image; not a clear read in combat. `TODO(owner)` | Glowing violet (the mark of the raised) | Glowing violet |
| **Headwear** | A dark gold-and-black spiked crown (worn in combat; discarded on the floor in the allure image) | — | — |

- **Skin**: Michiko fair; Izumi greyish-pale with a dead cast. `TODO(owner)` named tones.
- **Shadow**: her power is mostly jet-black smoke and shadow, with a dark purplish glow only along its edges (owner). Her sleeves and robe hem fray into that smoke.
- **Constant tells**: the crown, the staff, the grimoire, and the hound at her side.

---

## 3. Canonical Colour Palette (Named Colours Only — No Hex) [Tier: Steam base]

- **Michiko**: jet black and deep plum-black cloth, antique gold trim and crests, black lace; jet-black smoke with a dark purple edge-glow.
- **Izumi**: faded ash-white and dove-grey kimono with a muted plum obi; grey-pale skin; violet eyes.
- **Hound**: bone ivory, char black, violet eyes and edge-glow.
- **Ground**: dusk violet-grey sky; dark weathered timber torii; blackened, destroyed gothic spires; stone steps and rubble (combat). A ruined library that mixes Japanese timber and western gothic stone, scrolls and bookshelves, a torii seen through a broken wall at night (allure).

> **Proposal (not canon)** — dominant colour for the 360×576 read. **Recommended:** jet black with antique gold, keeping purple to edges and eyes, so she separates from the Prelate's oxblood and Thalassa's violet flesh.

Note: the combat art carries more purple in the smoke than "edges only" suggests; see §9.6.

---

## 4. Silhouette & Sprite Readability (`360×576`) [Tier: Steam base]

Readable masses in the approved combat image:

1. **Head**: the spiked crown over long black hair.
2. **Staff**: a tall dark staff with a thorned head and a violet gem — her weapon mass.
3. **Robe**: a wide, tattered uchikake-style over-robe with gold circular crests, its sleeves breaking into smoke — the largest mass.
4. **Smoke**: a jet-black plume from her outstretched hand.
5. **Followers**: the low hound and the kneeling, reaching Izumi frame her on either side.

The followers are their own bodies (§9.3), so each needs its own 360×576 sprite; at ship size the crown and robe, the pale kimono, and the low bone silhouette separate them. `TODO(owner): front-facing standing poses for all three.`

---

## 5. Presentation [Tier: T1]

No phases. Presentation changes are one mass and one accent (`enemy_bible.md` §8).

| State | What is decided | What is open |
| :--- | :--- | :--- |
| Combat / idle (K-FGa) | Standing on ruined steps between weathered torii and destroyed gothic spires; staff raised, hand outstretched casting black smoke; grimoire at her hip; the hound prowling at her side; Izumi kneeling, reaching out with a frightened face. | `TODO(owner): front-facing fight pose.` |
| Allure, T1 (P-B3) | Reading a glowing grimoire in a ruined Japanese-western library, wearing only a hooded mage robe that covers her crotch, one hand covering her chest; her crown discarded on the floor; the hound lying beside her; Izumi behind her in a kinbaku face-down suspension. | — |
| Charge / build, `defeated` | Not decided. | `TODO(owner).` |

---

## 6. Outfit Specs [Tier: T1]

### 6.1 Combat body — approved K-FGa

- **Michiko**: black lace bra and briefs with antique gold trim and garter straps; a tattered black-and-plum uchikake-style over-robe with wide sleeves, gold circular crests and a high collar, its hems and sleeves fraying into smoke; black thigh-high boots with gold filigree; the spiked crown; a tall thorned staff with a violet gem; a gem-set grimoire hung at the hip.
- **Izumi**: a faded, torn ash-white kimono with a plum obi, slipping open; long loose hair; glowing violet eyes.
- **Hound**: a skeletal dog of bone and shadow with violet eyes.

### 6.2 Allure — approved P-B3

- **Michiko**: only a hooded dark mage robe with gold and violet embroidery, open, draped over her crotch, her hand covering her chest; barefoot; reclining on the robe on the floor. The crown lies discarded beside her; the staff stands nearby (its head here is a spiked ring with a violet gem; see §9.6).
- **Izumi**: in rope suspension, face-down, wrists and ankles bound, her torn pale kimono hanging open; awake, flushed, violet-eyed.
- **Hound**: lying at Michiko's side, skull resting, violet eyes.

---

## 7. Expression Sheet (Visual Only) [Tier: T1]

| Expression ID | What is decided | Eyes, mouth, body |
| :--- | :--- | :--- |
| Combat | Cold command (K-FGa). | Half-lidded, chin up, dark lips parted. |
| Allure | Untroubled, faintly smiling while she reads (P-B3). | Lowered eyes on the page, soft smile. |
| Izumi | Fear and flickering awareness. | Wide violet eyes, open mouth. |
| `provoked`, `defeated` | Not decided. | `TODO(owner).` |

---

## 8. Turnaround & Colour-Key Shot List [Tier: Steam base]

1. **Shot 01 — Combat key art**: K-FGa, on `main`.
2. **Shot 02 — Allure T1**: P-B3, on `main`.
3. **Shot 03 — 5:8 standing master** (832×1344): `TODO(owner)`.
4. **Shot 04 — Follower masters**: Izumi and the hound as their own bodies (§9.3). `TODO(owner)`.
5. **Shot 05 — Smoke read**: black smoke with purple edge-glow at 360×576 on a near-black ground. `TODO(owner)`.
6. **Shot 06 — T2 set**: `TODO(owner)`, if wanted.

---

## 9. Non-Visual Material — DRAFT

### 9.1 Identity

- **Name**: **Empress Michiko Kawashima**, the Necromancer; a deposed "empress of the dead" (owner). Epithet and fight-card title `TODO(owner)`.
- **Followers** (owner): **Izumi Uma**, her undead lady-in-waiting — human-looking, keeping flickers of awareness; and her own revived dog, now a bone-and-shadow hound. The hound's name is `TODO(owner)`.
- **Backstory** (owner): a shut-in princess who preferred her dog and the study of magic to royal duties. Her parents had the lady-in-waiting kill the dog, and Michiko witnessed it. She killed the lady-in-waiting, raised her, forced the truth from her, killed her parents, and unleashed destruction on the empire — revenge aimed at the empire's rules and traditions themselves, not only at the people who enforced them. She raised the dog too.
- **Register** (owner): cold, revenge and domination; the opposite pole to the Circlet Guard's warmth and the Nyxara–Thalassa devotion.
- **Setting** (art): her ruined empire mixes Japanese and western gothic ruin — dark weathered torii beside destroyed spires.
- `TODO(owner)`: how she fits the three stages (Conservatory, Gallery, Sanctum), where her empire sits in the world, who deposed her and when (the backstory ends with her destroying the empire; "deposed" implies she lost a throne, and how is not on file), and any tie to the Flesh-Smiths or the Twin Sovereigns. The timeline in `lore_bible.md` §8 has no slot for her.

### 9.2 Voice

`TODO(owner)`: a voice table in the style of `boss_voice_lines.md`.

> **Proposal (not canon)** — keep her lines short, formal and contemptuous of rules and ceremony ("Kneel. Your traditions already did."), and give Izumi one broken line that shows the flicker. **Recommended:** write them after her age and stage slot are set.

### 9.3 Kit, intents, and numbers

**Decided (owner):** three separate bodies — Michiko, Izumi Uma and the hound — planted together at the start, like the Sabreur Pair. Nothing is summoned and nothing is revived mid-fight (`enemy_bible.md` §12 drops summons). Each body is independent: no shared HP, no link. Exact numbers are not on file; the owner asked for a provisional set inside the elite bands (`enemy_bible.md` §4: pressure 1.0–1.4 of player HP 40, fight length 5–7 turns, all **[H]**).

> **Proposal (not canon) — numbers for the three bodies.**
> - **Michiko** — HP 32. Cycle: Weak (2 turns) ("Kneel"); Attack 14 ("black tide"); Block 8.
> - **Izumi Uma** — HP 18. Cycle: Attack 4; Block 6 (on herself). Her steps are small and reluctant, matching the flicker of awareness.
> - **The hound** — HP 14. Cycle: Attack 3 ×2; Block 4.
> - **Total HP** 64 (Prelate 45–50, provisional until playtesting; Verity 52), spread so the player chooses a kill order.
> - **Exposure**: with all three standing, 58 by turn 5 (ratio 1.45) and 68 by turn 7 (1.7) — the ceiling for a player who ignores the followers. A typical order (hound down by turn 2, Izumi by turn 4, Michiko by turn 7) gives about 42 (ratio 1.05). Inside the elite band when the player clears the followers; above it when they rush Michiko and eat everything else.
> - **Teaches**: kill order across three readable bodies, and playing through a two-turn Weak. The followers' pressure is small per body but adds up, so threat is read summed across bodies (`enemy_bible.md` §7). Different from the Prelate (compound step and Charge) and Verity (Toxin ticks).
> - **Co-op** (`enemy_bible.md` §7): HP ×1.7 → Michiko 54, Izumi 31, hound 24; Michiko's Attack 14 becomes `all` at 9 each.
> - **Allure**: human elite; Michiko reads rather than baits — cold and unmoved. No phases, no Brace on any body.
> - **Drop tests [H]**: if most runs kill Michiko first and still win easily, raise her HP 32 → 38; if the followers die before acting in more than half of runs, raise them by 4 HP each; if testers do not change play during Weak, cut it to 1 turn.

**Not chosen:** a single-body Michiko with the followers as sprite masses (Option A in the earlier draft). The owner picked three bodies.

### 9.4 Foil and relationships

- **Izumi**: her parents' instrument, now her own — punished, kept, never forgiven. The allure scene shows the domination.
- **The hound**: the one thing she loved, brought back.
- **Contrast** (owner): the Circlet Guard's warm unit and the Nyxara–Thalassa devotion.
- `TODO(owner)`: any tie to the playable cast, the Prelate or Verity.

### 9.5 What this needs from the rules core

Every step uses live intents (multi-hit Attack, Weak, Block). New: a three-body elite plant at 360×576 with three distinct silhouettes (a woman, a woman in pale kimono, a low bone hound), target rules for three bodies (`enemy_bible.md` §3.6), and a new encounter row; none exists.

### 9.6 Still open

1. Ages for Michiko and Izumi (§1); heights; skin tones.
2. Michiko's eye colour (§2).
3. Staff head: thorned head with a violet gem (combat) vs spiked ring with a violet gem (allure).
4. Glow amount: the owner's direction is black smoke with purple only on the edges; the combat art reads more purple. Whether a later edit trims it, or the art stands.
5. Every number for the three bodies (§9.3) — proposals only.
6. Stage slot, run roll, rewards, music.
7. World placement, who deposed her, timeline (§9.1).
8. Hound's name; fight-card title; voice (§9.1, §9.2).
9. 5:8 master and follower masters (§8); T2 set.

### 9.7 Conflicts between repo docs and owner decisions (for a doc-update pass the owner approves)

1. **Absent from every doc** — no Necromancer, Michiko, Izumi or elite 3 in `enemy_bible.md` §4 roster or §2 elites line ("a stage may have more than one" names only Verity and the Prelate), `lore_bible.md` §6 and relationship map, `art_bible.md` §3, `run_structure.md` §3 elite rolls, or the clothing guide cast table. Only the PR #85 art exists.
2. **World and setting** — `lore_bible.md` §2–§3 describe a Conservatory / Gallery / Sanctum world with no empire, torii or Japanese register; her setting would need a place in it.
3. **Summons** — `enemy_bible.md` §12 drops summons; her lore is about raising the dead. The three bodies are planted at the start, so the rule holds.
4. **Violet** — `enemy_bible.md` §6.0 reserves violet kraken flesh for Thalassa and Nyxara; her purple is an edge-glow on smoke and eyes, not flesh, so it fits if the bible names it.
5. **Body layout** — the owner chose three bodies for this elite. `enemy_bible.md` §2 describes the 1–3 layout for mob pairings and the Sabreur Pair, and every elite on file is one body; the rule needs to allow three-body elites explicitly.

**Sources**: the two PR #85 images (viewed); `/workspace/necro/` edit chain (E-3a, J-ADb, K-FGa, P-B3); owner sessions, November 2026; `enemy_bible.md` §1, §2, §3, §4, §6.0, §7, §8, §12; `elite_2_brief.md`; `lore_bible.md` §2, §3, §6, §8; `art_bible.md` §3; `run_structure.md` §3; `game_design_document.md` §4.
