# Character 7 Design Brief — Melisande

> **Status**: approved by Afonso on 25 Nov 2026 (Europe/Lisbon), in the unified brief format shared with Tsubaki's and Aurora's briefs.
> **Locked by the owner (25 Nov 2026)**: name **Melisande**; age **30**, an adult woman; source inspiration **Hisato Azuma** (*Himawari wa Yoru ni Saku*), a women- and yuri-focused game; role **naval officer and fleet medic**, rank **Surgeon Commander**, of the **Sunward Fleet** and the hospital ship ***Halcyon***, recruited through the **Barracks Wing**; the Squad 2 ranged area healer, with a **copper signal mirror (heliograph)** focus (owner, 25 Nov 2026); chestnut **high ponytail with a hot pink scrunchie**, **pink eyes**, the **slim-waist hourglass** body line, **flat cel-shaded** style; palette **hot pink, deep purple, ivory and copper**; signature **bare purple naval flap collar with ivory stripes**; the **four Codex finals** (§6). **Rich warm bronze-tan skin**, with the four bronze finals (§6).
> **Open items** are marked `TODO(owner)`. Docs hold guidelines.
> **Content tier**: **T1** for everyday sheets and all four finals (§6). Source frames other than the T0 refs are T2 and stay inputs for T2 targets only.
> **Who she is**: **Melisande**, a **30-year-old woman**, a **naval officer and fleet medic** (rank **Surgeon Commander**, Sunward Fleet). She is warm, motherly and teasing, and carries a copper signal mirror, a heliograph that flashes healing light across the whole line. She is the Squad 2 healer, standing behind Tsubaki's blade and Aurora's dye.
> **Working visual references**: finals `game/art/concepts/character-7/naval-collar/codex/n1–n4.png` (Codex, `agent/art-lab` commit `7fb716be`, pending owner merge). Box copies are in `character-7/finals/` with `SHA256SUMS`. Face ref `refs/c7_face_t0.png`; style ref `refs/c7_style_codex.png`. Source notes: `character-7-source-notes.md`. Squad context: [`squad_2_roster_gaps.md`](squad_2_roster_gaps.md).
> **Scope**: visual canon and non-visual material for Playable Character 7. Repo path: `docs/design/characters/character_7_brief.md`.

---

## 1. Identity card, proportions & bearing

- **Display name / rank**: **Melisande** (owner, 25 Nov 2026; a healer's name, chosen over sun names). Rank (owner, 25 Nov 2026): **Surgeon Commander Melisande**, the fleet's senior medical officer. Short form **Melisande**: combat, menus and every other character use **Melisande**. **"Mel"** (owner, 25 Nov 2026) belongs to Tsubaki and Aurora, who call her Mel in pair barks and Annex hub scenes once their meter with her reaches "Leaned on" (Threshold 3).
- **Slot**: Playable Character 7. **Squad 2**, with Aurora and Tsubaki. Recruited through the **Barracks Wing** as a serving officer (owner, 25 Nov 2026). Her role fills the healer/support and ranged/AoE gaps in `squad_2_roster_gaps.md`.
- **Stated age**: **30** (owner). She is the oldest of Squad 2 so far.
- **Species**: **Human**.
- **Anatomical canon (owner)**: average height. A **slim waist and a flat, toned stomach**, in an **hourglass** line with a **very large bust**, wide hips and shapely thighs. This replaces the source's soft, heavy build, per Afonso's pass-3 note. Same 1:7.5–1:8 ratio as the roster. Adult, mature face.
- **Bearing**: open and relaxed, with her weight on one hip and a hand often on it. She leans in when she talks. She raises the signal mirror high with a straight arm, the way she would flash a message ship to ship. She carries herself like an officer on deck, and she is the calm centre of a fight.

## 2. Hair, face & constant signature features [Tier: T1]

- **Face**: soft and mature, rounder than Tsubaki's. Large warm eyes and a gentle, teasing smile. Reads late twenties.
- **Eyes (owner)**: **pink**. A warm rose-pink. Passes 3–5 drifted toward red-brown; restate "warm pink eyes" in every prompt.
- **Hair (owner)**: long **chestnut-brown**, past the shoulder blades, with side-swept bangs and long face-framing strands. Worn in a **high ponytail tied with a hot pink scrunchie**. Loose hair is kept for `defeated` and private scenes.
- **Skin (owner, 25 Nov 2026)**: **rich warm bronze-tan** with a sunlit sheen, matte natural shading and clean line edges. She is the first tan-skinned playable (`squad_2_roster_gaps.md` §2). Bronze finals: `game/art/concepts/character-7/bronze/n1–n4_bronze.jpg`.
- **Constant tell (owner)**: the **bare deep-purple naval flap collar with ivory stripes**. It's worn over every outfit.
- **Second tell (owner)**: the **copper signal mirror** focus, a naval heliograph with a sunburst copper rim (owner, 25 Nov 2026; the same copper prop and sunburst silhouette as the locked finals).
- **Keep her apart**:
  - **Tsubaki** has a ponytail too. Hers is blue-black with a red ribbon and sits very high and straight. Melisande's is chestnut, fuller and wavier, with a pink scrunchie.
  - **Seraphine** owns hot pink with white. Melisande pairs hot pink with **deep purple and the striped collar**.
  - **Sabine** owns pink and purple, with green vials. Melisande's collar stripes are ivory, and her metal is **copper**.

## 3. Canonical colour palette (named colours only) [Tier: T1]

- **Identity (owner)**: **hot pink** for lingerie, scrunchie and stockings; **deep purple** for the collar, back bows, garter belt and one-pieces; **ivory** for the blouse, apron, robe and stripes; **copper** for the mirror, clasps, anklet and pendant.
- **Overdrive glow**: warm **rose-gold light** with copper flecks. This is light.
- **Extras in her scenes**: teal and ivory. They should have different hair, in their own outfits.

## 4. Silhouette & sprite readability (`360×576`)

1. The **raised mirror**: a round disc above her head on a straight arm, her signature silhouette.
2. The **striped flap collar**: a square purple shape across the shoulders that reads at sprite size.
3. The **full chestnut ponytail with its pink knot**.
4. Hourglass line, with an open robe or apron framing it.

The stripe count and the copper details can drop to the portrait.

## 5. State-dependent presentation [Tier: T1]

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
| 6.3 | **Battle deck / officer** | Sheer ivory lace sunflower robe worn open, hot pink lace bra and panty, deep-purple lace garter belt on copper rings, deep-purple stockings; signal mirror raised mid-battle on deck | `codex/n3.png` | T1 |
| 6.4 | **Crate / harbour** | Cropped knit with a bra under it, unbuttoned bleached shorts, thigh-highs; seated on a crate (owner: "the original, with bra") | `codex/n4.png` (Codex `7e342560`) | T1 (owner) |


- **Default kit**: 6.3 Battle deck / officer is her combat and default sheet, since it carries the signal mirror and the officer's read on deck. 6.1, 6.2 and 6.4 are Annex and hub looks.
- **Tan pass**: re-render all locked finals with the approved tan once it is chosen, changing skin only (one change per round).

## 7. Expression sheet

To do after the tan lock. Defaults are in §5.

## 8. Turnaround & colour-key shot list

All still to do: front; back (collar flap and ponytail); both sides (the mirror's arm line); portrait; colour key; callouts for the bare flap collar, the mirror and the scrunchie.

## 9. Non-visual material

### 9.1 Identity and backstory

- **Source (owner)**: inspired by Hisato Azuma. Only the look, the warmth and the outfit pieces carry over.
- **Hook**: a **naval officer and fleet medic**. She spent a decade at sea as a ship's surgeon, and she heals the way the fleet signals: with a copper heliograph that catches the sun and flashes it across the line.
- **Details (owner, 25 Nov 2026)**:
  - **Rank**: **Surgeon Commander**, the senior medical officer of her squadron. The title keeps her a naval officer while giving her a medic's rank of her own beside Lieutenant Commander Charlotte.
  - **Fleet and ship**: she served in the **Sunward Fleet**, aboard the hospital ship ***Halcyon*** on the long harbour-to-harbour run, and ran its sick bay for years: the berth everyone came back to after a bad night.
  - **The heliograph**: a fleet signal mirror she rebuilt as a medic's tool. Flashed at a wounded sailor, its light knits wounds and steadies breath, and the whole deck learned to read her flashes as "help is coming".
  - **The collar**: the bare purple naval flap collar with ivory stripes is her service collar from the *Halcyon*. She wears it over everything, and it is her one vanity.
  - She joins Squad 2 because the Annex needs someone who can keep a whole line standing, and because she wants to fight beside the women she patches up.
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
  - Heal all: "Everyone up. Everyone stays standing on my watch."
  - Mirror raised: "Eyes on my signal, girls."
  - To Tsubaki: "You're bleeding again. Of course you are."
  - To Aurora: "Leave a little colour on me too, then."
  - Low HP ally: "Up you get, sailor. You've got more in you."
  - Overdrive: "Zenith. Bask in it."
  - Victory: "Tea. Bath. Then bed. In that order."
  - Defeated: "Go on ahead. I'll catch up."
- **Preference lane (owner, 25 Nov 2026)**: **anal play and rear focus, receiving**. Like the sailors of old who found each other on long voyages at sea, Melisande loves it when her partners play with her rear, here among women. She enjoys being touched, teased and taken there, and she says so with a laugh and a glance back over her shoulder.
  - **Keeping it hers**: it is adult, consensual and enthusiastic. She asks for it, invites it and delights in it, and her partners are adult women she trusts.
  - **How it shows at T1**: pose and rear emphasis with full coverage. Back three-quarter and over-the-shoulder views, hips turned toward the viewer, a hand of hers or a partner's resting on her rear over the fabric of the slit skirt, the shorts or the lace panty. In `teasing`, she glances back over her shoulder and pats her own hip. In `flustered`, a partner's hand on her rear makes her laugh, blush and lean into it. Coverage stays opaque, as in the four finals.
  - **T2 overlay**: the same personality, with explicit anal play where she receives from her partners. T2 sits as an overlay on the T1 sheets and stays inside T2 targets.

### 9.3 Combat kit — fleet-medic ranged support (owner shape; numbers are placeholders)

The owner set the shape: ranged area heals and a copper signal-mirror focus. The light flavour (Dawnlight, Sunlit, Glare, Zenith) is the heliograph's sunlight. Every number below is a placeholder for playtest and assumes a three-energy turn.

- **Focus**: the copper signal mirror (heliograph). A ranged caster at the back line, flashing light the way a ship signals.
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
  - *Polished Copper*: draw 2, gain 1 Radiance (she polishes the heliograph between flashes).
  - *Bask*: AoE cleanse of one debuff.
- **Squad 2 role**: sustain and back-line control next to Tsubaki's front-line counter and Aurora's control into damage.
- **Sabine and Melisande**: Sabine is a **tank-healer** who heals through Stitch, in melee, by taking hits. Melisande is a **ranged area healer** who heals through light.
- **`defeated` recovery**: a full-Radiance *Dawnlight*, or an ally's heal on her, in line with the other playables.

### 9.4 Relationships, foils, and pair gates

The Squad 2 pair-gate titles are owner-decided (25 Nov 2026); romance stays optional. All characters are adult women.

- **Tsubaki (Squad 2 pair). Default gate title: "Sunlit Edge."**
  - The blade that keeps bleeding, and the healer who keeps scolding her.
  - Kit beat: Sunlit plus Draw gives a bigger cut.
  - Hub beat: Melisande tends Tsubaki after rope practice; the fleet medic's care meets Tsubaki's untying.
  - Gate title: the heliograph's Sunlit buff landing on Tsubaki's Draw for the bigger cut.
- **Aurora (Squad 2 pair). Default gate title: "Flying Colours."**
  - Aurora's chosen marks against Melisande's care. Aurora dyes the scrunchie, and Melisande lets the colour stay.
  - Kit beat: Glare on a Stained target.
  - Gate title: naval flag signalling meets Aurora's dye, the colour Melisande proudly keeps on her scrunchie.
- **Character 8**: to be set once her source is read.
- **Squad 1 (cross-squad bonds, Tier B)**:
  - **Sabine**: the two healers. Sabine heals by bleeding, and Melisande stops her every time.
  - **Seraphine**: a friendly rivalry over pink, and over who is more composed.
  - **Charlotte**: two officers and the two oldest women in the squads, from different services. Charlotte came up through special forces and a multi-service task force alongside Thalassa; Melisande spent her years in the Sunward Fleet aboard the *Halcyon* (owner, 25 Nov 2026). The fleet medic patches up the commando.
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

1. **Preference lane presentation**: the T1 rear-emphasis poses and the T2 overlay (§9.2).
2. **Kit numbers and names**: Radiance, Sunlit, Glare, Zenith, sample cards (§9.3).
3. **Voice**: sample lines and audio (§9.2).

**Decided (owner, 25 Nov 2026)**

- Name **Melisande**; age **30**; an adult woman.
- Source inspiration Hisato Azuma.
- Role: **naval officer and fleet medic**, ranged area heals, **copper signal mirror (heliograph)** focus.
- Rank **Surgeon Commander**; the **Sunward Fleet**; the hospital ship ***Halcyon***; her copper mirror as a naval **signal mirror (heliograph)**; recruited through the **Barracks Wing** (§1, §2, §9.1).
- Pair-gate titles: **"Sunlit Edge"** with Tsubaki and **"Flying Colours"** with Aurora (§9.4).
- Short name: Tsubaki and Aurora call her **"Mel"** in pair barks and Annex hub scenes from "Leaned on" (Threshold 3); combat, menus and everyone else use **Melisande** (§1).
- Preference lane: **anal play and rear focus, receiving**, adult, consensual and enthusiastic (§9.2).
- Chestnut **high ponytail** with a **hot pink scrunchie**; **pink eyes**; slim-waist **hourglass**; flat cel-shaded style.
- Palette **hot pink, deep purple, ivory, copper**.
- Signature: **bare purple naval flap collar with ivory stripes**.
- Outfits: the four Codex finals (secretary, apron, battle deck / officer, crate), all T1. File names stay as they are.
- Skin: rich warm bronze-tan (bronze finals n1–n4).
