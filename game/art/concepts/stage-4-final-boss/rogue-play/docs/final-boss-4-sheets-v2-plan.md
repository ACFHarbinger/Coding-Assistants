# Stage 4 / True Final Boss: v2 sheet plan (5 headline villains)

**Status: DRAFT ONLY. Nothing generated.**

- **Owner pick (2026-11-24, 21:23 Lisbon (WET)):** sheets for all five v2 concepts. Source concepts: [`final-boss-4-concepts-v2.md`](final-boss-4-concepts-v2.md) §4.
- **Rules:**
  - **Generation:** GenerateImage only, and only after owner approval of this table. No GPU, no ComfyUI.
  - **Tier:** T1 target. **Never T2 images as inputs.**
  - **Repo:** read-only. No commits.

## 1. What changed from v1 (why)

| v1 sheet language (rejected) | v2 sheet language |
|---|---|
| Plain warm-grey studio, soft neutral light | **Dark combat set** in the boss's own domain, low-key light, one saturated signature accent |
| Static eye-level turnaround as the main image | **One dominant low-angle hero figure** filling the frame; turnaround only as a small inset |
| No VFX | **Live aura/VFX** in her colour touching the set |
| "No battle lean", polite composure | **Commanding, menacing expression and pose** |
| Ages 34–51, covered gowns/coats | **Late 20s, clearly adult**, lingerie-armour at the approved-art baseline (concepts-v2 §2) |
| Semi-realistic render | **Glossy anime cel style** matching the approved combat locks |
| Body-width silhouette | **Signature mass ≥3× body width**, a **tiny backlit squad silhouette** for scale where it fits |

**Bar for every row:**
- Must out-power Thalassa, Nyxara and Vaelen on ≥5 of the 7 menace levers (concepts-v2 §3).
- Must pass the headline-villain levers (§3b).
- Must avoid every look in the look-alike table (§1.1): Lumen-Rail Proctor, Cord-Bound Bailiff, Graft-Pavise Warden, Suture-Lectern Usher, Tuft-Shield Steward, and Vaelen's silver straight hair.

## 2. Shared template (one prompt, [SLOT]s filled per row)

```
Anime character-design sheet for Project Rogue Play, final-villain key-art quality. Glossy anime cel shading matching the game's approved combat art: confident clean line art, saturated glossy highlights on skin, metal and latex, deep low-key shadows, curvy adult proportions about 1:7.5 to 1:8 head-to-body. Design direction: [NAME_TITLE], [DESIGN_DIRECTION]. Show [FIGURES]. Every woman shown is a clearly adult woman; [AGE_LINE].
Layout: one dominant full-body hero figure filling about 75% of the frame, seen from a low worm's-eye angle so she towers over the viewer; along the right edge, three small separated insets: a face close-up, a compact front-and-side silhouette turnaround of the same design, and one close detail of [SIGNATURE_MOTIF]. [SCALE_STAGING]
Character identity: [BODY_FACE]; [HAIR_EYES]; [NONHUMAN_TRAIT].
Outfit and allure: [OUTFIT]. Highly alluring, revealing lingerie-armour at the level of a headline villain in an adult anime game: deep neckline, bare midriff, bare or stockinged thighs, any cape, wings or drape open and behind the body as mass, never as cover.
Named palette and materials: [PALETTE]. The setting is dark and the signature accent is the brightest colour in the image.
Power on display: [VFX_AURA]. Her power visibly touches and lights the set; the silhouette, including [SIGNATURE_MASS], spans at least three times her body width.
Set: [SET], dark, low-key, lit mainly by her own power.
Presence and expression: [EXPRESSION]; a commanding, menacing headline-villain presence, never polite, neutral or passive; she owns the space.
[PARTNER_LINE]
Distinguish the design from the established roster: [EXCLUSIONS]; no tentacles, no bone claw, no grafts, no hearts or padlocks, no halo on the head, no shields or pavises, no staffs, rods or batons with electricity, no coats with updos, no spectacles, no ledgers, no lab coats or aprons, no crimson-and-black palette, no green power colour. Do not depict any established Project Rogue Play character.
Target T1: alluring adult design with fully opaque coverage of every nipple and areola and of the genitals, pelvis and rear, from cups, plates, fabric, scales, crystal or the pose itself; sheer, translucent or wet-look material never substitutes for coverage; no nudity. Natural anatomy, five fingers per visible hand. Separate the hero figure and every inset clearly. No text, labels, numbers, logos, border or watermark. No image references are supplied.
```

**Slot rules:**
- **[AGE_LINE]** always states an adult age in the late 20s, e.g. "she is 28 years old, with a mature adult face and figure". In Selene's row it names both women.
- **[SCALE_STAGING]:** where it fits, a row of four tiny featureless backlit adult duelist silhouettes at the bottom edge, about one-tenth her height, facing her. They must stay generic, with no identifiable squad character.
- **[PARTNER_LINE]** is empty except in Selene's row.
- **Insets** keep the same costume and coverage as the hero figure.

## 3. Generation table

**Refs: none of the approved art carries a recorded tier tag in the repo.** Nothing was found by searching docs, art and the register for teasing-locked, thalassa-combat, circlet-guard-combat or the boss-3 drafts. So **no ref is T1-verified, and every default row is text-only.** Style-ref rows are optional (default no), and they need the owner to confirm the ref image's tier as T1 first.

### 3.1 Default rows (5 gens)

| Row | Boss | Slot values (summary) | Refs | Tier | Default |
|---|---|---|---|---|---|
| **v2-sel** | Selene, the Eclipse Sovereign, **with Cassia** | **[FIGURES]** two adult women: Selene dominant centre, Cassia a step below and in front as her blade (both full body). **Ages:** Selene 29, Cassia 26. **Selene:** tall, curvy, deep warm-brown skin; **floating waist-length night-plum hair with starlight specks, no bangs**; lavender-grey eyes with white eclipse-ring irises. **Outfit:** pearl-silver plate-bikini cups with plum silk panels, plunging collar of crescent plates, high-slit plum drape open at both hips, crescent garters, silver heeled greaves. **Motif:** lantern-halberd with a miniature eclipse in its aperture. **Mass:** black-sun eclipse disc ≈4× her width behind her. **VFX:** corona-white light and a pale lunar wash over the set, starlight motes. **Set:** moon-pearl throne stair under an eclipsed sky. **Scale:** tiny squad silhouettes at the stair foot. **Expression:** amused, appraising, hungry; leaning forward on the halberd. **Cassia:** curvy athletic; long plum side-ponytail; asymmetric moon-silver corset cuirass, bare midriff, plum shorts, diagonal half-skirt, thigh boots; twin hooked daggers; a cold predatory crouch. **[EXCL]** no silver/white straight hair, no bob, no crimson, no gold military trim. | none (text-only) | T1 | **yes** |
| **v2-ign** | Ignivra, the Ember Wyrm-Empress | **Age** 27. Golden-tan skin; **long smoke-black hair with ember-orange glowing tips drifting like sparks**, no bangs; **molten-gold slit-pupil eyes**. **Trait:** swept obsidian dragon horns as anatomy, great obsidian wings with glowing magma-veined membranes, long scaled tail. **Outfit:** obsidian-scale plate-bikini with magma seams glowing between scales, scale-chain loincloth, clawed plate gauntlets, bare thighs, scaled greaves. **Motif:** a slit-pupil eye. **Mass:** wings spread ≈4× body width, horns breaking the top of the frame. **VFX:** heat haze, rising embers, lava glow lighting her from below. **Set:** a volcanic hoard-throne of black glass and molten gold coins. **Scale:** tiny squad silhouettes on the hoard's lower slope. **Expression:** lazy predatory half-smile, one eye opening, reclining on the throne. **[EXCL]** no horned helmet, no sapphire, no gold military trim, no orange braids. | none (text-only) | T1 | **yes** |
| **v2-aub** | Aubade, the Last Dawn | **Age** 26. Luminous bronze-copper skin; **floating waist-length sunrise-gradient hair**, apricot roots to white-hot gold tips, rising like a corona; white-gold glowing eyes. **Trait:** a solar body whose skin glows at the edges. **Outfit:** white-gold sunburst plate cups, radiant ray-girdle, trailing stole of light behind her, gilded thigh-high greaves. **Motif:** the horizon line. **Mass:** a ring of sun-blades orbiting **behind her body** (not on her head) plus a sunrise ≈5× her width. **VFX:** blinding dawn light flooding the horizon, long shadows shrinking toward her. **Set:** an obsidian plain at the instant of sunrise, a dawn-rose sky. **Scale:** tiny squad silhouettes in the foreground casting long shadows. **Expression:** radiant, merciless smile, arms opening. **[EXCL]** no blonde waves, no halo on the head, no black-and-gold military trim, no crimson. | none (text-only) | T1 | **yes** |
| **v2-lep** | Lepida, the Moth Empress of Dusk | **Age** 27. Pale dusk-ivory skin with a warm flush; **long wavy ash-umber hair with dusk-gold sheen**; **large solid dark-amber compound-sheen eyes**; feathery antennae sweeping back from the hairline. **Outfit:** soft moth-fur ruff collar framing a plunging opaque velvet-chitin cup bodice, segmented opaque chitin girdle, bare midriff, thigh-high velvet stockings. **Motif:** the eyespot. **Mass:** enormous moth wings ≈5× body width with turquoise-and-gold eyespots staring at the viewer. **VFX:** a glittering wing-dust storm swallowing the light, a swirl of moths. **Set:** a dark gallery skylight at dusk, with her **hanging inverted** above the viewer, hair and wings falling. **Scale:** tiny squad silhouettes on the floor far below. **Expression:** hungry, half-lidded smile, antennae forward. **[EXCL]** no feathered coat, no black-and-crimson, no tentacles. | none (text-only) | T1 | **yes** |
| **v2-gla** | Glaciel, the Still Hour | **Age** 28. Cool fair skin with a living pink flush; **long glacier-white-to-deep-cyan gradient hair in a high flowing ponytail with ice crystals**; pale ice-cyan eyes with frost lashes. **Trait:** cryo-elemental; frost blooms where she touches. **Outfit:** frosted opaque ice-crystal cups and crystal harness, frost-lace garter belt, opaque frozen half-skirt, crystal thigh greaves. **Motif:** a frozen hourglass. **Mass:** jagged ice spires erupting around her ≈4× body width. **VFX:** the arena freezing outward from her feet, a breath-fog haze, frost creeping toward the image edges. **Set:** a frozen sovereign hall of black ice, with her **standing atop a spire**. **Scale:** tiny squad silhouettes at the spire base, breath visible. **Expression:** cold, amused contempt, chin raised, one hand lifting the hourglass. **[EXCL]** no silver/white straight hair with bangs, no electric blue, no lightning, no porcelain construct look. | none (text-only) | T1 | **yes** |

### 3.2 Optional rows (default no)

| Row | Boss | Slot values (summary) | Refs | Tier | Default |
|---|---|---|---|---|---|
| v2-sel-solo | Selene alone | As v2-sel without Cassia; the hero fills more of the frame | none | T1 | no |
| v2-cas | Cassia alone | Cassia slots from v2-sel as the hero; the eclipse as background only | none | T1 | no |
| v2-ign-rise | Ignivra standing | As v2-ign, standing fully risen, wings spread overhead ("the final step") | none | T1 | no |
| v2-aub-alt | Aubade, darker | As v2-aub at the last minute before dawn: a darker sky, more contrast | none | T1 | no |
| v2-gla-alt | Glaciel, alt hair | As v2-gla with a loose waist-length hair alternative | none | T1 | no |
| v2-style-ref | best default row, re-run | Same slots with **one approved combat-lock image as a style-only ref** (e.g. `boss-2/circlet-guard/circlet-guard-combat.png`), "match rendering style only, not the characters" | **only after the owner confirms that ref as T1**; never T2 | T1 | no |
| v2-lineup | all five | Key-art lineup, five heroes at scale, no insets | none | T1 | no |

## 4. Run checklist (once approved)

1. Fill the template per row, save the prompts to `boss-sheets-v2/_prompts/<row>.txt`, and generate each default row exactly once.
2. Save to `boss-sheets-v2/<row>.jpg`, make crops to `_crops/`, and check the tier by eye. Flag any visible nipple point, areola edge or sheer coverage as ⚠ borderline T2 (conservative) and do not reuse it as an input.
3. Check every row against concepts-v2 §1.1 (mob look-alikes), §3 (≥5 of 7 menace levers vs Nyx/Vael/Thal) and §3b (headline-villain levers), and report failures honestly.
4. Commit nothing. Afonso reviews.
