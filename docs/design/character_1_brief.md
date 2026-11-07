# Character 1 Design Brief: The Starlit Weaver-Duelist (RP-30H)

> **Scope**: Canonical character design brief for Playable Character 1 (#55, #60), derived from the visual synthesis in [`docs/design/card_art_style_study.md`](card_art_style_study.md).  
> **Content Tier Tag**: **T1 (Suggestive, M-Rated Base Game)** across all sections, outfits, expressions, and turnaround views ([`docs/design/art_pipeline_v0.md`](art_pipeline_v0.md) §5.2).  
> **Compliance & Safety Mandate**: Character 1 is a **28-year-old adult woman** with mature facial bone structure, statuesque adult proportions (1:7.5 to 1:8 head-to-body ratio), and commanding bearing. All minor-related exclusion terms in [`game/tools/art/comfyui/models.lock.json`](../../game/tools/art/comfyui/models.lock.json) (`lora_policy.deny_tags`) and [`game/tools/art/comfyui/prompts/_style.json`](../../game/tools/art/comfyui/prompts/_style.json) apply without exception. No school uniforms, juvenile props, or youthful-coded framing. `BANNED_STYLE_LORA` remains permanently refused. All outfits are glamorous, alluring, and revealing while maintaining strict opaque coverage (never nude).

---

## 1. Concept & Role in the Duel [Tier: T1]

Character 1 is an aristocratic arena duelist and master of psychological blade-work who treats single combat as an intimate, high-stakes performance. Rather than relying on brute heavy armor, she commands the spacing and tempo of a fight through deliberate emotional and martial escalation:

- **In Prototype A (Allure Hook)**: She weaponizes presence, composure, and theatrical provocation. Every guarded parry (`hold_back`, `soften`) and calculated advance (`tempt`, `tease`, `escalate`) draws her opponent into an intoxicating rhythm along the shared Allure duel meter until their guard shatters at the Climax/Break threshold (`break_point`).
- **In Prototype B (Stance Hook)**: She embodies the binary discipline of the **Weaver** (`weave_strike`, `weave_guard`), flowing seamlessly between icy, impenetrable **Composure** and blazing, relentless **Abandon**.
- **Visual Unification**: Replacing the early fully-buttoned T0 coat proposals in `game/art/concepts/character-1/`, this brief aligns Character 1 directly with the owner's 20 locked card concepts—anchoring her look in the **Starlit Couture Duelist** lineage of `advance`, `weave_strike`, `weave_guard`, `strike`, `block`, and `hold_back`.

---

## 2. Adult Age, Proportions & Bearing [Tier: T1]

- **Stated Age**: **28 years old**.
- **Anatomical Canon**: Tall, statuesque 7.5-to-8-head anime figure matching the locked concepts for `advance`, `weave_guard`, and `hold_back`. Broad, poised shoulders; a full, sculpted bust; a defined, athletic waist and ribcage taper; long, powerful legs; and generous hip-to-thigh curvature.
- **Bearing**: Unhurried, regal, and self-possessed. Even when taking damage or operating at high Allure, she carries herself like an experienced swordmaster who owns the arena floor.

---

## 3. Body Language & Signature Gaze [Tier: T1]

- **Postural Torsion**: Her default arena stance and portrait poses use a pronounced contrapposto S-curve—weight settled into one hip, torso slightly rotated to display both the weapon arm and the open waist/hip silhouette, and legs planted in a wide, stable duelist base (`block`, `weave_guard`).
- **Signature Gaze**: Half-lidded, unblinking eye contact directed straight at the viewer/opponent, paired with a slight, knowing corner-smile (`draw`, `break_point`). Her chin is held either slightly raised in aristocratic challenge (`advance`) or tilted over an exposed shoulder in an inviting dare (`strike`, `focus`).

---

## 4. Silhouette & Sprite Readability (`360×576`) [Tier: T1]

To ensure instant readability at the shipped `360×576` standing sprite resolution and against dark arena backgrounds, her outer silhouette is built from four distinct, non-overlapping masses:

1. **Crown & Hair Mass**: Voluminous, waist-length flowing hair that sweeps outward behind her shoulders, creating a clear, dynamic upper-body halo without obscuring her neck and collarbone line.
2. **Cinched Core & Open Midriff**: A narrow, unobstructed waist profile between the structured bust bodice and high-cut hip hardware, allowing the background starlight to pass cleanly between her torso and trailing arms/cape.
3. **Sweeping Split Mantle / Hip Drapes**: Floor-length fabric panels that flare outward from the back of the shoulders or outer hips (`advance`, `hold_back`), framing her bare legs in a dramatic A-line triangle.
4. **Planted Stiletto Sabatons**: Knee-to-thigh-high armored heeled boots set apart on a flat horizontal ground plane, providing a crisp baseline footprint for the `enemy_sprite` BiRefNet alpha cutout pipeline.

---

## 5. Canonical Colour Palette (Named Colours Only — No Hex) [Tier: T1]

Per [`docs/design/art_pipeline_v0.md`](art_pipeline_v0.md) (§"Fixes from the first no-LoRA style sample", item 4), all colours are specified in descriptive natural language rather than hex codes to prevent palette posterisation:

- **Skin Tone**: **Warm Sunlit Bronze-Tan** with soft peach subsurface warmth and linear ivory specular highlights (matching `strike`, `block`, `advance`, `weave_strike`, and `weave_guard`).
- **Primary Hair Colour**: **Deep Crimson-Garnet** with **Midnight Sapphire** under-strands that catch the light according to her active state (uniting `strike`/`advance`'s fiery crimson with `weave_strike`/`weave_guard`'s bicolour locks).
- **Eye Colour**: **Luminous Royal Violet** with a **Burnished Gold** inner iris ring.
- **Base Outfit Neutrals**: **Obsidian Night Leather**, **Starlight Paper White** inner lace accents, and **Smoked Gunmetal** structural buckles.
- **Metallic Trim & Jewelry**: **Burnished Antique Gold** filigree and **Polished Steel Silver** blade edges.
- **State Accent — Composure / Guard**: **Royal Sapphire Blue** and **Cool Starlight Cyan**.
- **State Accent — Abandon / Allure Escalation**: **Molten Ruby Crimson**, **Fiery Amber-Orange**, and **Velvet Rose-Magenta**.

---

## 6. Hair & Facial Sculpture [Tier: T1]

- **Facial Structure**: Mature, chiseled anime facial geometry—high cheekbones, a slender and defined jawline tapering to a firm chin, a longer adult nasal bridge, and full, softly glossed lips. Eyes are almond-shaped and sharp-cornered with thick dark upper lashes, avoiding large rounded neotenous eye shapes.
- **Hair Architecture**: Long, layered waves reaching past the hips, parted with swept-back bangs that frame the temples while leaving her eyebrows and violet eyes completely visible. Two braided side-locks are clasped near the temples with small gold filigree cuffs.

---

## 7. Three Outfit Directions (All Tier T1 — Revealing, Intricate, Never Nude)

Each direction below is designed at **Tier T1**: unapologetically sexy, alluring, and very revealing (plunging necklines, bare midriff, open back, high-cut hips, exposed thighs), balanced by museum-grade ornament, layered drapery, and complete opaque coverage over bust cups and lower intimates.

### Direction A: "The Astral Weaver" (Lace, Leather Harness & Bicolour Lattice) [Tier: T1]
*Derived from [`weave_strike`](../../game/art/concepts/cards/weave_strike-locked.jpg), [`weave_guard`](../../game/art/concepts/cards/weave_guard-locked.jpg), [`strike`](../../game/art/concepts/cards/strike-locked.jpg), and [`block`](../../game/art/concepts/cards/block-locked.jpg).*

- **Upper Bodice**: A plunging black Chantilly-lace underwire brassiere reinforced by an intersecting obsidian leather buckle harness that crosses beneath the bust and over the traps to a high lace-and-gold choker. A delicate V-shaped sapphire-and-crimson ribbon lattice drops just below the sternum, leaving the entire midriff, obliques, and lower back bare.
- **Hips & Lower Body**: High-cut black lace and leather bikini-cut bottoms rode high on the pelvic crest, secured by twin buckled hip straps and vertical garter straps descending to the thighs.
- **Drape & Layering**: Two sheer, gold-edged midnight-indigo silk side-ribbons hang from the rear hip buckles to the calves, fluttering behind the legs without covering the front thigh silhouette.
- **Arms & Footwear**: Fingerless elbow-length obsidian leather gauntlets laced with crossed sapphire and crimson cords; thigh-high heeled leather boots topped with scalloped black lace cuffs and woven diamond lattice panels.
- **Visual State Shifts (Presentation Only)**:
  - *P-A Allure Bands*: In **Composure (0–3)**, the ribbon lattices and weapon edge glow cool Royal Sapphire; in **Neutral (4–6)**, sapphire and crimson interweave equally; in **Abandon (7–10)**, the lattice blazes Molten Ruby with rising ember sparks and a flushed skin sheen.
  - *P-B Stances*: **Composure** illuminates the sapphire weave and projects a faint geometric hex-guard aura along her forearm; **Abandon** ignites the crimson weave with trailing slash ribbons from her blade hilt.

### Direction B: "The Sovereign Flame" (Baroque Gold Filigree & Split Imperial Mantle) [Tier: T1]
*Derived from [`advance`](../../game/art/concepts/cards/advance-locked.jpg), [`break_point`](../../game/art/concepts/cards/break_point-locked.jpg), and [`escalate`](../../game/art/concepts/cards/escalate-locked.jpg).*

- **Upper Bodice**: A minimal, deeply scooped ruby-crimson velvet and faceted-crystal bandeau cup set rimmed in raised antique gold scrollwork. The cups are joined at the center cleavage by a taut gold chain bearing a dangling fleur-de-lis pendant, held by thin gold shoulder chains and a sculpted gold collar necklace.
- **Hips & Lower Body**: High-cut crimson-and-gold mosaic hip brief featuring a faceted star-knot clasp at the left hip and gold filigree garter chains.
- **Drape & Layering**: A dramatic, floor-length open crimson-and-obsidian coat-cape (`advance`) with structured gold-embroidered pauldrons. The mantle is worn off-the-shoulder or pinned only at the collarbone so the entire torso, stomach, and hips remain completely exposed in front while a regal baroque-embroidered train sweeps to the ground behind her.
- **Arms & Footwear**: Articulated crimson-and-gold vambraces over long opera gloves; knee-high faceted gold-and-crimson stiletto sabatons with pointed V-cuffs.
- **Visual State Shifts (Presentation Only)**:
  - *P-A Allure Bands*: In **Composure (0–3)**, the mantle hangs draped closer to her shoulders and the chest gem gleams cool amber; in **Neutral (4–6)**, the coat flares open off the shoulders; in **Abandon (7–10)**, the hem of the coat-cape radiates living flame-feather light (`escalate`) and the central pendant pulses bright ruby-gold.
  - *P-B Stances*: **Composure** renders the inner cape lining and filigree in cool silver-sapphire; **Abandon** shifts the lining and filigree to blazing molten gold and crimson.

### Direction C: "The Velvet Thorn" (Jeweled Body Chains, Floral Lace & High-Slit Silk) [Tier: T1 — Owner Selected for Initial Trial]
*Derived from [`hold_back`](../../game/art/concepts/cards/hold_back-locked.jpg), [`tempt`](../../game/art/concepts/cards/tempt-locked.jpg), [`draw`](../../game/art/concepts/cards/draw-locked.jpg), and [`mutual_gaze`](../../game/art/concepts/cards/mutual_gaze-locked.jpg). Selected by the owner (2026-11-07) as the first direction to test.*

- **Upper Bodice**: An ornate deep-burgundy and midnight-blue embroidered lace demi-cup brassiere encrusted with small faceted sapphires and dark rosebuds. Twin fine gold chains drape from the lower inner rim of each cup down the bare abdomen to a teardrop gemstone navel ornament (`hold_back`, `soften`).
- **Hips & Lower Body**: A V-front velvet hip girdle centered with a large diamond-cut jewel clasp above a floor-length, dual-slit silk hip skirt (`hold_back`, `mutual_gaze`). The skirt slits open all the way to the upper hip bones on both sides, leaving both legs completely bare from hip to ankle except for a narrow central silk panel.
- **Drape & Layering**: Organic dark-metal thorn vines with small velvet rose petals twine asymmetrically around one shoulder and down one bare thigh (`tempt`, `tease`).
- **Arms & Footwear**: One bare arm adorned with an upper-arm gold floral cuff and a fingerless lace glove (`draw`); the other arm in a sheer dark silk sleeve. Footwear consists of high-heeled gladiator sandals with crisscross burgundy-and-gold studded straps wrapping up to mid-thigh (`mutual_gaze`).
- **Visual State Shifts (Presentation Only)**:
  - *P-A Allure Bands*: In **Composure (0–3)**, the silk panels hang still in deep sapphire-indigo and the rose buds are closed; in **Neutral (4–6)**, the silk shifts to rich burgundy and petals begin to unfurl; in **Abandon (7–10)**, floating rose petals and luminous magenta motes drift upward around her hips and shoulders (`tempt`, `mutual_gaze`).
  - *P-B Stances*: **Composure** highlights the geometric gold chains and sapphire hip jewel; **Abandon** illuminates the thorned vine motifs in glowing rose-crimson.

---

## 8. Expression Sheet Specification (Six States — All Tier T1)

All expressions are designed for portrait cards, dialogue overlays, and combat state feedback at **Tier T1** (expressive, romantic/duel-charged, never explicit):

| Expression ID | Combat / Meter Context | Eyebrows & Eyes | Mouth & Breathing | Blush & Surface Cues | Head & Shoulder Tilt |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `neutral` | Fight start, Band 0–3 Composure, idle guard | Relaxed, level brows; calm, piercing half-lidded violet gaze focused dead-center. | Closed lips with a subtle, serene curve at the corners; steady breath. | Clean warm bronze skin; crisp collar and shoulder highlights. | Chin level, neck upright, shoulders squared. |
| `teasing` | Playing Allure/Draw cards (`tease`, `tempt`, `draw`) | One brow arched high; eyes narrowed in a playful, sidelong crescent glint. | Knowing smirk or slight playful parting of the lips (optional folding-fan prop near cheek). | Faint warm rose tint across the cheekbones. | Head tilted 10° toward the raised shoulder; chin slightly dipped. |
| `confident` | High-damage attacks, Stance flip to Abandon (`advance`, `weave_strike`) | Sharp, angled brows; wide, luminous iris ring with fierce predatory focus. | Commanding, self-assured smile showing a hint of upper teeth. | Bright rim-light glint along the jawline and collarbone. | Chin lifted high, looking slightly down the bridge of her nose at the enemy. |
| `flustered` | Taking heavy unblocked hit, or mid-high Allure tension (Band 5–7) | Brows drawn together and slightly upturned; eyes widened with wavering pupil highlights. | Lips parted in a caught breath; teeth lightly biting the lower lip. | Distinct warm coral-rose blush across the cheeks, bridge of the nose, and upper chest. | Head turned slightly aside, one shoulder drawn up defensively. |
| `climax_adjacent` | Allure Band 8–10 (`break_point`, `escalate`) / Climax threshold | Softly furrowed, heavy brows; half-closed, misty violet eyes glowing with inner gold light. | Parted lips, warm exhaled breath, expression of intoxicating duel euphoria and release. | Deep rose flush across cheeks, collarbone, and shoulders; subtle beads of exertion sheen on skin. | Head tilted back slightly, throat and collarbone arch highlighted, hair lifting in warm updraft. |
| `defeated` | Battle loss (`battle.outcome.loss`) or post-Climax exhaustion | Lowered, fatigued brows; eyes cast downward or half-shut. | Soft, rueful sigh; composure broken but dignity intact. | Scuff marks on cheek and shoulder; weapon lowered; cape/hair disheveled (outfit remains fully intact and non-nude). | Chin dropped toward chest, shoulders slumped forward in a kneeling or leaning rest. |

---

## 9. Turnaround & Colour-Key Shot List [Tier: T1]

When the owner executes the Character 1 reference generation pass in ComfyUI (`character_card` workflow, `832×1344` base → `360×576` shipped), the reference sheet suite should cover the following eight canonical shots:

1. **Shot 01 — Front Full-Body Orthographic (Neutral / Composure)**: Symmetrical standing pose from hair crown to boot heels, sword held vertically at her side, showing exact front bodice, midriff, hip hardware, and boot proportions.
2. **Shot 02 — Three-Quarter Combat Stance (Primary Arena Sprite Pose)**: Weight-shifted contrapposto facing right (or left for player side), blade readied, cape/drapes flaring to establish the canonical `360×576` silhouette.
3. **Shot 03 — Side Profile Orthographic**: Clean 90° profile verifying bust-to-ribcage projection, lumbar arch, heeled boot posture, and hair volume clearance.
4. **Shot 04 — Rear Full-Body Orthographic (Dorsal View)**: Back view showcasing the open-back strap/harness geometry (`strike`, `focus`), rear hip-drape attachment, and cape embroidery with hair parted or swept aside for callout clarity.
5. **Shot 05 — Colour Key A (Composure / Guard State)**: Three-quarter full-body lit by cool Royal Sapphire and Starlight White rim lighting against the obsidian starfield.
6. **Shot 06 — Colour Key B (Abandon / High-Allure State)**: Three-quarter full-body lit by warm Molten Ruby and Burnished Gold uplighting with rising ember motes.
7. **Shot 07 — Upper-Body Portrait & Ornament Callout**: Waist-up close-up detailing facial sculpture, violet-gold eyes, choker/earring hardware, and bodice filigree.
8. **Shot 08 — Weapon & Shield Pairing Callout**: Isolated views of her signature gold-hilted crimson-and-sapphire longsword (`advance`, `weave_strike`) and woven lattice kite shield (`block`, `weave_guard`).

---

## 10. Open Questions for the Owner

1. **Primary Outfit Selection**: Which of the three T1 outfit directions should be locked as Character 1's default arena costume for Month 1 (**Direction A: Astral Weaver**, **Direction B: Sovereign Flame**, or **Direction C: Velvet Thorn**)?
   - *Update (2026-11-07)*: Owner selected **Direction C: "The Velvet Thorn"** as the first direction to trial.
2. **Protagonist vs. Card Anthology Identity**: Should all 28 cards eventually depict Character 1 in varied outfits/poses, or should the card catalog remain an anthology of distinct adult duelists with Character 1 anchored specifically to the Crimson/Sapphire Weaver-Duelist look (`strike`, `block`, `advance`, `weave_strike`, `weave_guard`)?
3. **Hair Colour Lock**: Do you prefer her canonical hair to be **solid Fiery Crimson** (`strike`, `block`, `advance`) or **Bicolour Crimson-and-Sapphire** (`weave_strike`, `weave_guard`), or should the sapphire locks appear dynamically when entering Composure/Stance mode?
