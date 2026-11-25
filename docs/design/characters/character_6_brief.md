# Character 6 Design Brief — Tsubaki Kurogane

> **Status**: approved by Afonso on 25 Nov 2026 (Europe/Lisbon). Locked: name **Tsubaki Kurogane**; age **26**; long **blue-black** hair in a **high ponytail with a camellia-red ribbon** as her identifier; **fair** skin as in the source; backstory hook **sword master from Michiko's former eastern empire**; preference **rope as a craft, as a switch: she ties and she is tied**; kit **Barracks front-line counter** (Sheath, Guard/Parry, spend-all Draw, Zanshin). **Aurora is Squad 2 member #1**. Open items are marked `TODO(owner)`. Docs hold guidelines.
> **Content tier**: **T1** for everyday sheets, matching the playable squad. Source refs: `pano01`, `pano02`, `ep05_043084`, `ep05_081956` and `ep05_087545` are **T0**. `pano21`, `pano25`, `ep05_599765`, `ep05_700366` and `ep05_684350` are **T2 ⚠** and may be used only as inputs for T2 targets.
> **Who she is**: **Tsubaki Kurogane**, a **26-year-old woman**, a sword master from the eastern empire beyond the Sanctum that Empress Michiko gave up. Tall, composed, dry and a little vain about her form. In a fight she guards, holds her draw, and lets it go in one cut. Squad 2, Barracks Wing.
> **Working visual references**: locks are still to set. Source stills on the box are in `/workspace/rogue-play-design/character-6/source/full/`, with hashes in `SHA256SUMS`: face `ep05_043084ms.png`; profile and ribbon `ep05_081956ms.png`; three-quarter body in practice wear `pano01.png`; ponytail from behind `pano02.png`; T2-only allure silhouette `pano21.png`. Source notes: `character-6-source-notes.md`. Squad context: `/workspace/rogue-play-design/squad-2/roster-gaps.md`.
> **Scope**: visual canon and non-visual material for Playable Character 6, in the unified format (`brief-audit/unified-template.md`). Proposed repo path, once approved: `docs/design/characters/character_6_brief.md`.

---

## 1. Identity card, proportions & bearing

- **Display name**: **Tsubaki Kurogane** (owner, 25 Nov 2026). The given name **Tsubaki** means camellia, and her ribbon is camellia red. The family name **Kurogane** means black steel. The game and the barks use **Tsubaki**, the full given name.
- **Slot**: Playable Character 6. **Squad 2**, alongside Aurora. Recruited through the **Barracks Wing**, fitting her duellist archetype.
- **Stated age**: **26** (owner). Shared ages are fine.
- **Species**: **Human**. The source shows a human ear (`ep05_081956`).
- **Anatomical canon** (from the source): **tall**, close to Charlotte and Seraphine. Very large, heavy bust, narrow waist, wide hips, a large round rear, and full, strong thighs. A fencer's shoulders and forearms, a little more athletic than Charlotte. Same 1:7.5–1:8 ratio as the rest of the roster. Adult, mature face.
- **Bearing**: still and upright, with her weight settled. She moves little and she moves late. Her default look is dry and knowing, as in the wink in `ep05_043084`.

## 2. Hair, face & constant signature features [Tier: T1]

- **Face**: sharp almond eyes with heavy upper lashes, a slim jaw and a straight nose. Composed and adult.
- **Eyes**: violet / lavender-blue (source).
- **Hair**: **long, straight, blue-black with a violet sheen**, falling past the waist (owner). It is worn in a **high ponytail tied with a big camellia-red ribbon**, and that ponytail is her identifier (owner). Loose hair is kept for `defeated` and private scenes. A white head-wrap may be worn in practice scenes. The twin tails from the source lingerie arc are optional allure styling.
- **Skin**: **fair**, as in the source (owner). Warm light in some source frames makes her read tanned. That is lighting; her canon skin is fair.
- **Ears, tail, grafts**: none.
- **Constant tell**: the **camellia-red ribbon**.
- **Keep her apart from the dark-haired women** (Seraphine's braid, Nyxara's blunt-banged black hair, Maelis's navy hair past the hips, Charlotte's navy/indigo bob): the **high ponytail with the ribbon** is what separates her. Keep the ponytail at sprite size in every state except `defeated`.

## 3. Canonical colour palette (named colours only) [Tier: T1]

Details are `TODO(owner)`.

- **Identity accent (owner)**: **camellia red**. This is the ribbon. Keep it as an accent, because crimson is Scarlett's cloth dominant.
- **Cloth dominant**: **ivory white** jacket over **charcoal black** trousers or skirt. This moves her off the source's navy hakama, since navy is Charlotte's.
- **Metal**: a **dark steel** blade (the *kurogane*), a **black lacquer** sheath, and an **antique brass** guard. Brass stays a detail.
- **Rope (owner, t557s4267)**: **undyed natural hemp** for practice and **black silk cord** for intimate scenes (see §9.2).
- **Overdrive glow (open)**: **pale silver-white** cut-lines, or **camellia red**.

## 4. Silhouette & sprite readability (`360×576`)

1. The **high ponytail and ribbon**, a tall vertical signature shape.
2. A **flared trouser or skirt** under a fitted, deep-crossed jacket. It makes a triangle that contrasts with Aurora's compact, short-hemmed shape.
3. The **long sheathed blade** at her hip, held level in Guard.

The ribbon colour and the brass guard can drop to the portrait.

## 5. State-dependent presentation [Tier: T1]


| State | Read |
| :--- | :--- |
| `neutral` | Upright Guard, blade sheathed, ponytail still. Polite and dry. |
| `flustered` | Triggered when someone admires her body rather than her form. A flush across the cheekbones; the ponytail swings as she turns away. |
| `confident` | Hand on the hilt, weight low, a small smile. |
| `teasing` | The wink. Jacket loosened, one hip out, blade resting across her shoulders. A coil of cord may hang from her belt. |
| `climax_adjacent` | The held breath before the Draw: lidded eyes, parted lips, and she stays still. |
| `defeated` | Down on one knee, blade planted, ribbon loose, hair down. |
| Zanshin (overdrive) | Faint cut-lines in the overdrive glow. Ribbon and hair lift as if she has just drawn. |

## 6. Outfit specs [Tier: T1]

Looks are open for locking. Build them from the T0 practice-wear refs with the edit template, changing one thing at a time, once a plan is approved.

- **6.1 Hall kit (everyday / combat)**: an ivory crossed jacket open to a deep V over a black wrap top; a charcoal hakama-style skirt split high at the side; tabi-style socks or bare feet; the ribbon ponytail; the blade at her hip. T1.
- **6.2 Loosened kit (teasing)**: the jacket off one shoulder over a black chest wrap; the skirt tied low; a natural-hemp practice cord at her belt. T1.
- **6.3 Rope study (allure)**: a T1 version is made with black silk cord work over the Hall kit or the chest wrap, keeping full coverage. A T2 version may be built from the source heart lingerie set (`pano21`, `pano25`) recoloured to camellia red and black, with the choker swapped for a ribbon tie. T2 targets only.
- Optional later: a formal court kimono-coat from the empire, for Annex scenes.

## 7. Expression sheet

To do after a face lock. The defaults are in §5.

## 8. Turnaround & colour-key shot list

All still to do: front; back (for the ponytail); both sides (for the blade line); portrait; colour key; and callouts for the ribbon and the cord.

## 9. Non-visual material

### 9.1 Identity and backstory

- **Hook (owner)**: a sword master from **the eastern empire beyond the Sanctum**, the realm Empress Michiko Kawashima deposed herself from (`lore_bible.md` §6.4). This gives Squad 2 a stage-3 thread, the way Thalassa gives Squad 1 a stage-1 thread.
- **Details (`TODO(owner)`)**:
  - She was the imperial court's fencing master, and she was present when the court fell apart around Michiko's revenge.
  - She left when Michiko deposed herself. A blade sworn to the throne had no throne left to serve.
  - She came west and offered her sword to the Conservatory's halls. The Annex's Barracks Wing is where Squad 2 finds her.
  - Open: whether she knew Izumi Uma before Izumi's death, and whether she knows the truth about the dog.
- **Arc**: the discipline of a held blade, against Michiko's cold domination. Both women stayed in control after a fall. Michiko took control of others; Tsubaki kept control of herself, and she chooses when to hand it over.

### 9.2 Personality, voice, and preferences

- **Personality**: composed, dry, quietly vain about her form, and honest to a fault. She respects the salon's honour custom (guns are fair play; poison is dishonourable), which gives her friction with Scarlett. Warm once trust is earned.
- **Voice (open)**:

| Moment | Voice |
| :--- | :--- |
| `neutral` | Short, level sentences, with a dry joke at the end. |
| `flustered` | Clipped; she changes the subject to technique. |
| `confident` / `teasing` | Slower, a little smug; she names your opening before she takes it. |
| `climax_adjacent` / Zanshin | Barely a whisper, then silence. |
| `defeated` | Formal, and gracious in loss. |

Sample lines and audio are still to write.

- **Preference (owner)**: **rope as a craft, and she switches within it**. She ties, and she is tied.
  - **Tying**: precise, patient and attentive. She checks the cord at every turn. To her it is the same discipline as the blade, aimed at someone she trusts.
  - **Being tied**: her own choice and her own pick of partner. Handing over the stillness she guards all day is the release. She often teaches the partner how to tie her first.
  - **Materials (owner, t557s4267)**: **natural hemp** for practice (drills, teaching, the cord at her belt) and **black silk cord** for intimate scenes. The material shift tells the reader which kind of scene it is.
  - Adult and consensual. A stop is a stop, after the model of Charlotte's rule (`character_2_brief.md` §9.4). Untying is part of the scene, as aftercare.
- **Keeping it hers (overlap guidelines)**:
  - **Cord-Bound Bailiff** (stage-1 mob): her rope is a crimson costume with a mace and a shield, and it is enforcement. Tsubaki's rope is a skill, tied and untied every time. Her natural hemp and black silk keep the two distinct at sprite size.
  - **Circlet Guard**: their lieutenants are "willing and bound" as a unit's loyalty, and "chains off read as trust". Tsubaki uses rope. Her bond is one-to-one and swaps both ways.
  - **Charlotte's command switch**: Charlotte's switch is a feared second self taking the lead. Tsubaki's is a calm, deliberate trade of the cord.
  - **Scarlett**: Tsubaki's rope is about closeness.
  - **Michiko's bound followers**: Michiko's binding is necromantic and cold. Tsubaki's is warm and undone at the end. This contrast is deliberate and can carry stage-3 barks.
- **How it shows**: in `teasing`, a hemp cord at her belt and a knowing look at an ally's wrists. In `climax_adjacent`, the held breath: in a scene this may be her tied and waiting, or her tying and waiting. T1 relies on pose, cord and coverage; T2 is an overlay on the same personality.

### 9.3 Combat kit — Barracks front-line counter (owner shape; numbers open)

The owner approved this shape. Every number below is a placeholder for playtest and assumes a three-energy turn.

- **Weapon**: a long, curved, single-edged blade of dark steel in a black lacquer sheath. A wooden practice sword is the T0 prop.
- **Meter — Sheath (0–5)**. It gains 1 when she plays a Guard card, 1 when she ends a turn without attacking, and 1 when she Parries a hit.
- **Guard / Parry cards**. Each Guard card gives block and sets Parry: the next enemy attack on her, or on the ally she covers, this turn triggers a counter of X.
- **Draw strike (owner shape)**. Spends **all** Sheath on one cut, with damage rising per stack. At full Sheath it ignores block.
- **Overdrive — Zanshin (owner shape)**. After a full-Sheath Draw, for one turn, block she gains also hits the attacker, and the ally she covers takes no damage.
- **Sample cards (to write)**:
  - *Hold the Line*: Guard.
  - *Read the Opening*: Parry, and draw 1.
  - *Kurogane*: a Draw.
  - *Binding Cord* *(optional)*: apply Weak and stop the target's next move. This is a lock, so check it against Charlotte's whip lock.
- **Squad 2 role**: the front-liner and single-target burst next to Aurora's control into damage.
- **`defeated` recovery**: a Parry that lands, or a full Draw, in line with the other playables.

### 9.4 Relationships, foils, and pair gates

Romance stays optional.

- **Aurora (Squad 2 core pair)**:
  - Tall and still against compact and quick; the dye against the blade.
  - Kit beat: a Draw on a Stained target uses up the Stain for a bigger cut.
  - Hub beat: Aurora dyes Tsubaki's ribbon madder, a chosen, permanent mark. That fits Aurora's preference, and Tsubaki chooses to wear it.
  - Rope beat (optional): Aurora's "chosen display" meets Tsubaki's rope as an adult, consensual pair scene. Pair writing only.
  - **Gate title (open)**: **"First Cut"** or **"Set and Drawn"**.
- **Characters 7 and 8**: to be set once their sources are read. Together with the Aurora pair, they complete Squad 2's six pairs.
- **Squad 1 (cross-squad bonds, Tier B)**:
  - Seraphine: blade against rapier, a rivalry of form.
  - Charlotte: an officer's respect for another officer.
  - Sabine: Sabine wants the blow; Tsubaki gives it only with care.
  - Scarlett: honour against poison, in sharp barks.
- **Aurora's own Squad 1 gates**, including "By Choice" with Charlotte, are folded into the **general cross-squad (Tier B) bonds** (owner, t557s4267), because Aurora is Squad 2 (t554u).
- **Michiko Kawashima (stage-3 elite)**: her personal foil, via the hook in §9.1. Details are open.

### 9.5 What this needs from the rules core

- A Sheath meter capped at 5.
- A Parry trigger on enemy attacks, covering herself or a covered ally.
- A spend-all scaling attack.
- A one-turn Zanshin state.

## 10. Reference policy

- T1 sheets use only the T0 refs: `pano01`, `pano02`, `ep05_043084`, `ep05_081956` and `ep05_087545`.
- The T2 refs (`pano21`, `pano25`, `ep05_599765`, `ep05_700366` and `ep05_684350`) are inputs for T2 targets only.

## 11. Open decisions, and what is already decided

**Still open**

1. **Palette details**: ivory and charcoal cloth; steel, lacquer and brass metal; overdrive glow in silver-white or camellia red (§3).
2. **Aurora pair-gate title**: still undecided (owner, t557s4267): "First Cut" or "Set and Drawn", or another. Trigger numbers are also open.
3. **Kit numbers**: Sheath range and gains, Parry counter X, Draw scaling, Zanshin details, the sample cards, and whether *Binding Cord* is in or out.
4. **Voice**: sample lines and audio (§9.2 registers are defaults).
5. **Backstory details**: her court role, why she left, and any tie to Izumi (§9.1).
6. **Wing**: Barracks (proposed).
7. **Outfit locks**: Hall kit, Loosened kit and the Rope study. Each needs a plan approved before any generation.
8. The WD14 pass on the source folder (planned in `design-pass-1-plan.md` §2).

**Decided (owner, 25 Nov 2026)**

- Name **Tsubaki Kurogane**, and age **26**.
- Human; tall; very large bust and a curvy build (source).
- Long blue-black hair in a **high ponytail with a camellia-red ribbon** as her identifier.
- Violet-blue eyes (source), and **fair** skin.
- Hook: a sword master from Michiko's former eastern empire.
- Preference: **rope as a craft, as a switch**, tying and being tied.
- Kit shape: Barracks front-line counter, with **Sheath**, **Guard/Parry**, a spend-all **Draw** and **Zanshin**.
- **Aurora is Squad 2 #1** (t554u). Her Squad 1 gates, including "By Choice", are general cross-squad bonds (t557s4267).
- Rope materials: natural hemp for practice, black silk cord for intimate scenes (t557s4267).
