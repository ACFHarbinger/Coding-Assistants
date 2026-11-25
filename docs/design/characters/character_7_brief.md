# Character 7 Design Brief — Melisande

> **Status**: approved by Afonso on 25 Nov 2026 (Europe/Lisbon), in the unified brief format shared with Tsubaki's and Aurora's briefs.
> **Locked by the owner (25 Nov 2026)**: name **Melisande**; age **30**, an adult woman; source inspiration **Hisato Azuma** (*Himawari wa Yoru ni Saku*), a women- and yuri-focused game; role **Sanctum healer/support** with ranged area heals and a **copper sun-mirror** focus; chestnut **high ponytail with a hot pink scrunchie**, **pink eyes**, the **slim-waist hourglass** body line, **flat cel-shaded** style; palette **hot pink, deep purple, ivory and copper**; signature **bare purple naval flap collar with ivory stripes**; the **four Codex finals** (§6). **Rich warm bronze-tan skin**, with the four bronze finals (§6).
> **Open items** are marked `TODO(owner)`. Docs hold guidelines.
> **Content tier**: **T1** for everyday sheets and all four finals (§6). Source frames other than the T0 refs are T2 and stay inputs for T2 targets only.
> **Who she is**: **Melisande**, a **30-year-old woman**, a mirror-priestess of the Sanctum Wing. She is warm, motherly and teasing, and carries a copper sun-mirror that throws healing light across the whole line. She is the Squad 2 healer, standing behind Tsubaki's blade and Aurora's dye.
> **Working visual references**: finals `game/art/concepts/character-7/naval-collar/codex/n1–n4.png` (Codex, `agent/art-lab` commit `7fb716be`, pending owner merge). Box copies are in `character-7/finals/` with `SHA256SUMS`. Face ref `refs/c7_face_t0.png`; style ref `refs/c7_style_codex.png`. Source notes: `character-7-source-notes.md`. Squad context: `squad-2/roster-gaps.md`.
> **Scope**: visual canon and non-visual material for Playable Character 7. Proposed repo path, once approved: `docs/design/characters/character_7_brief.md`.

---

## 1. Identity card, proportions & bearing

- **Display name**: **Melisande** (owner, 25 Nov 2026; a healer's name, chosen over sun names). The game and the barks use **Melisande**. A short form such as "Mel" is allowed in close-friend barks only.
- **Slot**: Playable Character 7. **Squad 2**, with Aurora and Tsubaki. Recruited through the **Sanctum Wing** (owner: Sanctum role; it fills the Sanctum gap in `roster-gaps.md`).
- **Stated age**: **30** (owner). She is the oldest of Squad 2 so far.
- **Species**: **Human**.
- **Anatomical canon (owner)**: average height. A **slim waist and a flat, toned stomach**, in an **hourglass** line with a **very large bust**, wide hips and shapely thighs. This replaces the source's soft, heavy build, per Afonso's pass-3 note. Same 1:7.5–1:8 ratio as the roster. Adult, mature face.
- **Bearing**: open and relaxed, with her weight on one hip and a hand often on it. She leans in when she talks. She raises the mirror high with a straight arm. She is the calm centre of a fight.

## 2. Hair, face & constant signature features [Tier: T1]

- **Face**: soft and mature, rounder than Tsubaki's. Large warm eyes and a gentle, teasing smile. Reads late twenties.
- **Eyes (owner)**: **pink**. A warm rose-pink. Passes 3–5 drifted toward red-brown; restate "warm pink eyes" in every prompt.
- **Hair (owner)**: long **chestnut-brown**, past the shoulder blades, with side-swept bangs and long face-framing strands. Worn in a **high ponytail tied with a hot pink scrunchie**. Loose hair is kept for `defeated` and private scenes.
- **Skin (owner, 25 Nov 2026)**: **rich warm bronze-tan** with a sunlit sheen, matte natural shading and clean line edges. She is the first tan-skinned playable (`roster-gaps.md` §2). Bronze finals: `game/art/concepts/character-7/bronze/n1–n4_bronze.jpg`.
- **Constant tell (owner)**: the **bare deep-purple naval flap collar with ivory stripes**. It's worn over every outfit.
- **Second tell (owner)**: the **copper sun-mirror** focus.
- **Keep her apart**:
  - **Tsubaki** has a ponytail too. Hers is blue-black with a red ribbon and sits very high and straight. Melisande's is chestnut, fuller and wavier, with a pink scrunchie.
  - **Seraphine** owns hot pink with white. Melisande pairs hot pink with **deep purple and the striped collar**.
  - **Sabine** owns pink and purple, with green vials. Melisande's collar stripes are ivory, and her metal is **copper**.

## 3. Canonical colour palette (named colours only) [Tier: T1]

- **Identity (owner)**: **hot pink** for lingerie, scrunchie and stockings; **deep purple** for the collar, back bows, garter belt and one-pieces; **ivory** for the blouse, apron, robe and stripes; **copper** for the mirror, clasps, anklet and pendant.
- **Overdrive glow**: warm **rose-gold light** with copper flecks. This is light.
- **Extras in her scenes**: teal and ivory. They should have different hair, in their own outfits.
- **Open note (owner chose this palette, flagged)**: **hot pink overlaps Seraphine** (hot pink / white / pale pink) and **pink + purple overlaps Sabine**. Mitigations proposed in §2. `TODO(owner)`: confirm the overlap is accepted, or move one tone (for example plum instead of deep purple, or raspberry instead of hot pink).

## 4. Silhouette & sprite readability (`360×576`)

**

1. The **raised mirror**: a round disc above her head on a straight arm, her signature silhouette.
2. The **striped flap collar**: a square purple shape across the shoulders that reads at sprite size.
3. The **full chestnut ponytail with its pink knot**.
4. Hourglass line, with an open robe or apron framing it.

The stripe count and the copper details can drop to the portrait.

## 5. State-dependent presentation [Tier: T1]

**

| State | Read |
| :--- | :--- |
| `neutral` | Mirror held low at her hip, hand on her other hip, a warm smile. |
| `flustered` | Triggered when someone takes care of *her*. A flush, the mirror raised to hide her face, a laugh. |
| `confident` | Mirror up, light gathering, chin raised. |
| `teasing` | A wink and a lean-in, one finger on the collar's edge. |
| `climax_adjacent` | Lidded eyes, lips parted, the mirror's glow soft and close, the light on her skin. |
| `defeated` | Kneeling, mirror face-down, hair loose, scrunchie in her hand. |
| Overdrive | A rose-gold halo behind her; the ponytail and collar lift in the light. |

## 6. Outfit specs [Tier: T1]

**Locked (owner): the four Codex finals.** Every one has the bare purple flap collar, the pink scrunchie and pink eyes. All four are **T1**, checked at 2x on cups and groin: opaque lace, full coverage.

| # | Final | Look | File | Tier |
| --- | --- | --- | --- | --- |
| 6.1 | **Secretary / captain's cabin** | Knotted ivory blouse over a deep-purple lace bra, black slit pencil skirt, black stockings on copper garter clasps, purple heels, brass spyglass; perched on a chart table | `codex/n1.png` | T1 |
| 6.2 | **Apron / galley** | Frilled ivory apron over a hot pink lace bra, big deep-purple back bow, hot pink thigh-highs, ivory heels; copper tray of mugs | `codex/n2.png` | T1 |
| 6.3 | **Priestess / battle deck** | Sheer ivory lace sunflower robe worn open, hot pink lace bra and panty, deep-purple lace garter belt on copper rings, deep-purple stockings; sun-mirror raised mid-battle | `codex/n3.png` | T1 |
| 6.4 | **Crate / harbour** | Cropped knit with a bra under it, unbuttoned bleached shorts, thigh-highs; seated on a crate (owner: "the original, with bra") | **⚠ pending commit; see note** | T1 (owner) |

**⚠ Note on 6.4**: commit `7fb716be` holds `n1–n4`, but **`n4.png` is the rope-ladder swimsuit** (a deep-purple one-piece with a sunflower back cut-out, copper anklet and white cap). The crate/harbour image is a separate still. Either the crate final still has to be committed, or the ladder shot is the fourth final. `TODO(owner)`: confirm which, and the file path. The ladder shot is also T1 at 2x (opaque, side bust only).

- **Default kit**: 6.3 Priestess is her combat and default sheet, since it carries the mirror and the Sanctum read. 6.1, 6.2 and 6.4 are Annex and hub looks.
- **Tan pass**: re-render all locked finals with the approved tan once it is chosen, changing skin only (one change per round).

## 7. Expression sheet

To do after the tan lock. Defaults are in §5.

## 8. Turnaround & colour-key shot list

All still to do: front; back (collar flap and ponytail); both sides (the mirror's arm line); portrait; colour key; callouts for the bare flap collar, the mirror and the scrunchie.

## 9. Non-visual material

### 9.1 Identity and backstory

- **Source (owner)**: inspired by Hisato Azuma. Only the look, the warmth and the outfit pieces carry over.
- **Hook**: a **mirror-priestess of the Sanctum**. Her order tends the copper sun-mirrors that once lit the Sanctum's halls, and catching light and handing it on is their sacrament.
- **Details`)**:
  - She ran the Sanctum's infirmary for years, the one everyone came back to after a bad night.
  - The sailor collar is from her years as a **ship's healer** on the harbour run. She kept it when she came ashore, and it is her one vanity.
  - She joins Squad 2 because the Annex needs someone who can keep a whole line standing, and because she is tired of only patching women up, and wants to fight beside them.
- **Arc**: she looks after everyone, and learns to let someone look after her.

### 9.2 Personality, voice, and preferences

- **Personality**: warm, teasing, a little bossy about rest and food, and unflappable under fire. She calls the squad "my girls" fondly, as an adult among adults. Under the warmth she's lonely, and she holds tight to the people she heals.
- **Voice registers**:

| Moment | Voice |
| :--- | :--- |
| `neutral` | Easy, warm, with a joke at the end. |
| `flustered` | Laughs it off, then goes quiet and sincere. |
| `confident` / `teasing` | Slow and playful; she names what you need before you ask. |
| `climax_adjacent` / Zenith | Soft, close, almost a hum. |
| `defeated` | Still comforting others: "I'm fine. You first." |

- **Sample lines**:
  - Select: "Hold still, darling. Let the light do the work."
  - Heal all: "Everyone up. Nobody falls on my watch."
  - Mirror raised: "Look at me, not at them."
  - To Tsubaki: "You're bleeding again. Of course you are."
  - To Aurora: "Leave a little colour on me too, then."
  - Low HP ally: "No, no, you're not done. Not yet."
  - Overdrive: "Zenith. Bask in it."
  - Victory: "Tea. Bath. Then bed. In that order."
  - Defeated: "Go on without me. I'll catch up."
- **Preference lane`)**: **aftercare as ritual, with body worship**. She bathes, oils and tends a partner slowly after a hard fight or a scene, and finds her own release in giving that care fully. The flip side: being worshipped in turn undoes her, which is her `flustered` trigger.
  - This is an unclaimed lane in `roster-gaps.md` §3.
  - **Keeping it hers**: it is adult, consensual and mutual, offered as care and attention.
  - **How it shows**: in `teasing`, a hand on an ally's shoulder and an offer to "look at that properly later". T1 relies on pose, warmth and coverage; T2 is an overlay on the same personality.

### 9.3 Combat kit — Sanctum ranged support (owner shape; numbers are )

The owner set the shape: ranged area heals and a copper sun-mirror focus. Every number below is a placeholder for playtest and assumes a three-energy turn.

- **Focus**: the copper sun-mirror. A ranged caster at the back line.
- **Meter — Radiance (0–5)**: +1 per heal card, +1 when an ally at low HP is healed, and +1 at turn end if every ally is still standing.
- **Area heals (owner shape)**:
  - *Dawnlight*: heal all allies X.
  - *Catch the Light*: heal one ally 2X and give her block.
- **Sunlit**: a healed ally is Sunlit for one turn. Her next attack gains +1, which ties into Tsubaki's Draw and Aurora's Stain.
- **Glare**: blind one enemy (its next attack misses), as a ranged area debuff. Check against Charlotte's lock so it stays a miss.
- **Overdrive — Zenith**: at full Radiance, for one turn every ally heals at the start of each of her turns, and the first ally who would drop stays at 1 HP.
- **Sample cards**:
  - *Dawnlight*: AoE heal.
  - *Catch the Light*: single heal and block.
  - *Glare*: blind.
  - *Polished Copper*: draw 2, gain 1 Radiance.
  - *Bask*: AoE cleanse of one debuff.
- **Squad 2 role**: sustain and back-line control next to Tsubaki's front-line counter and Aurora's control into damage.
- **Sabine and Melisande**: Sabine is a **tank-healer** who heals through Stitch, in melee, by taking hits. Melisande is a **ranged area healer** who heals through light.
- **`defeated` recovery**: a full-Radiance *Dawnlight*, or an ally's heal on her, in line with the other playables.

### 9.4 Relationships, foils, and pair gates

All ; romance stays optional. All characters are adult women.

- **Tsubaki (Squad 2 pair)**:
  - The blade that won't stop bleeding, and the healer who won't stop scolding her.
  - Kit beat: Sunlit plus Draw gives a bigger cut.
  - Hub beat: Melisande tends Tsubaki after rope practice; aftercare meets Tsubaki's untying.
  - **Gate title (open)**: "Held Light" or "Patched Up".
- **Aurora (Squad 2 pair)**:
  - Aurora's chosen marks against Melisande's care. Aurora dyes the scrunchie, and Melisande lets the colour stay.
  - Kit beat: Glare on a Stained target.
  - **Gate title (open)**: "Colour and Light".
- **Character 8**: to be set once her source is read.
- **Squad 1 (cross-squad bonds, Tier B)**:
  - **Sabine**: the two healers. Sabine heals by bleeding, and Melisande stops her every time.
  - **Seraphine**: a friendly rivalry over pink, and over who is more composed.
  - **Charlotte**: respect between the two oldest women in the squads.
  - **Scarlett**: the touch rule against the healer's hands; a careful, gloved truce.

### 9.5 What this needs from the rules core

- A Radiance meter capped at 5.
- A party-wide heal target type.
- A one-turn Sunlit buff.
- A miss-next-attack status (Glare).
- A stay-at-1-HP save.

## 10. Reference policy

- T1 sheets use the T0 refs only: `refs/c7_face_t0.png`, `refs/c7_sweater_upper_t0.png` and `refs/c7_body_casual_t0.png`, plus the style ref `refs/c7_style_codex.png` (T1, WD14-cleared).
- Locked finals `n1–n4` can serve as identity refs once merged.
- **WD14 status**: the source folder (121 images) was run on CPU: 0 vetoed.

## 11. Open decisions, and what is already decided

**Still open**

1. **Palette overlap** with Seraphine and Sabine: accept it, or move a tone (§3).
2. **Bronze finals**: locked 25 Nov 2026 (n1–n4); in `game/art/concepts/character-7/bronze/`.
3. **Fourth final**: crate/harbour or rope-ladder, and its committed path (§6 note).
4. **Backstory details**: the mirror-priestess order and the ship's-healer years (§9.1).
5. **Preference lane**: aftercare-as-ritual and body worship (§9.2).
6. **Kit numbers and names**: Radiance, Sunlit, Glare, Zenith, sample cards (§9.3).
7. **Pair-gate titles** with Tsubaki and Aurora (§9.4).
8. **Voice**: sample lines and audio (§9.2).
9. Short-name use ("Mel").

**Decided (owner, 25 Nov 2026)**

- Name **Melisande**; age **30**; an adult woman.
- Source inspiration Hisato Azuma.
- Role: **Sanctum healer/support**, ranged area heals, **copper sun-mirror** focus.
- Chestnut **high ponytail** with a **hot pink scrunchie**; **pink eyes**; slim-waist **hourglass**; flat cel-shaded style.
- Palette **hot pink, deep purple, ivory, copper**.
- Signature: **bare purple naval flap collar with ivory stripes**.
- Outfits: the four Codex finals (secretary, apron, priestess, crate), all T1.
- Skin: rich warm bronze-tan (bronze finals n1–n4).
