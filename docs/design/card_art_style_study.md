# Card Art Style Study: Locked Conversation Concepts (RP-30G)

> **Scope**: Visual analysis of the 20 owner-locked card conversation concepts in [`game/art/concepts/cards/`](../../game/art/concepts/cards/) (#60).  
> **Tier Classification**: **T1 (Suggestive, M-Rated Base Game)** per [`docs/design/art_pipeline_v0.md`](art_pipeline_v0.md) §5.2.  
> **Compliance Rule**: Adult characters only (25+ presentation, mature facial structure and proportions). All minor-related exclusion terms in [`game/tools/art/comfyui/models.lock.json`](../../game/tools/art/comfyui/models.lock.json) (`lora_policy.deny_tags`) and [`game/tools/art/comfyui/prompts/_style.json`](../../game/tools/art/comfyui/prompts/_style.json) remain strictly enforced. `BANNED_STYLE_LORA` stays refused.

---

## 1. Inventory & Coverage Summary

As of Round RP-30, **20 locked card concept JPEGs** reside in `game/art/concepts/cards/` (out of the 28 total prototype cards across Prototype A and Prototype B):

- **Shared Primitives**: **10 of 12 locked** (`strike`, `block`, `draw`, `energy`, `weak`, `advance`, `withdraw`, `focus`, `pressure`, `recover`). Remaining without locked concepts (2): `feint`, `parry`.
- **Prototype A — Allure Hook**: **8 of 8 locked** (`hold_back`, `tempt`, `tease`, `soften`, `mutual_gaze`, `escalate`, `break_point`, `afterglow`). Complete family coverage.
- **Prototype B — Stance Hook**: **2 of 8 locked** (`weave_strike`, `weave_guard`). Remaining without locked concepts (6): `pivot`, `measured_cut`, `lunge`, `anchor`, `tempo`, `cross`.

### 1.1 Per-Card Visual Audit Table

| Card ID | Family | File & Resolution | One-Line Visual Description | Notable Stylistic & Mechanical Features |
| :--- | :--- | :--- | :--- | :--- |
| `strike` | Shared Primitive | `strike-locked.jpg` (720×1280) | Crimson-haired, tan-skinned duelist twisting in a back-turned combat stance, raising a dark katana with red-glinting edge against a starry void. | Strong dorsal S-curve, over-the-shoulder blue-eyed glare, black leather buckle harness, gauntlets, and thigh-high boots. Pairs directly with `block`. |
| `block` | Shared Primitive | `block-locked.jpg` (864×1152) | The same crimson-haired, tan-skinned fighter bracing behind an angled steel-blue kite shield in a wide defensive stance. | Direct character continuity with `strike` (identical hair, blue eyes, tan skin, black leather strap harness, and boots); crisp metallic edge highlights on the shield. |
| `draw` | Shared Primitive | `draw-locked.jpg` (864×1152) | Burgundy-haired woman glancing back over her shoulder with a knowing smile while fanning four ornate dark-backed playing cards trailed by amber sparks. | Dynamic contrapposto pose with one knee lifted; burgundy lace and fine gold body chains; single fishnet stocking on the back leg paired with an unstockinged front leg in strappy heels. |
| `energy` | Shared Primitive | `energy-locked.jpg` (864×1152) | Reddish-brown ponytail duelist cradling a radiant, heart-centered rose-magenta crystal orb in gold filigree against a starfield. | Warm magenta point-light cast from the orb onto the skin and ornate gold-embroidered magenta lace; heart motifs repeated in earrings, choker, garter clasps, and orb core. |
| `weak` | Shared Primitive | `weak-locked.jpg` (864×1152) | Dark-violet short-haired figure reclining on dark navy drapery, bound in heavy iron chains linked to a cracked steel broadsword with crimson down-chevrons. | High-angle top-down perspective; melancholic flushed expression; dark filigree crest on the lower abdomen; cracked weapon visually communicates attack reduction. |
| `advance` | Shared Primitive | `advance-locked.jpg` (864×1152) | Commanding fiery-haired swordswoman striding forward across glowing ember rock, framed by a giant luminous orange diamond geometry. | Full head-to-heel framing; sweeping crimson coat-cape with heavy gold baroque embroidery; ornate black-and-gold longsword; bridges shared damage and Allure/Stance momentum. |
| `withdraw` | Shared Primitive | `withdraw-locked.jpg` (864×1152) | Crimson-haired figure with feline ears stepping forward while a semi-transparent duplicate trails behind her along a sweeping violet arrow. | Visualizes evasion/retreat via a ghosted afterimage and graphic trajectory arrow; black geometric lattice collar, bandeau, and high-gloss thigh boots. |
| `focus` | Shared Primitive | `focus-locked.jpg` (864×1152) | Silver-haired marksman in black-and-gold attire looking over her shoulder while holding a gilded sniper rifle before concentric gold crosshair rings. | Asymmetrical legwear (one thigh-high stocking with gold cross motif, one bare leg with ankle cuff); sharp graphic reticle backdrop; dorsal three-quarter framing. |
| `pressure` | Shared Primitive | `pressure-locked.jpg` (864×1152) | Navy-haired woman in burgundy-and-gold armor boots and trailing cape thrusting an open red-glowing palm toward the camera amid concentric crimson shockwaves. | Foreshortened outstretched hand; radial crimson impact rings and corner shatter bursts filling the dark background; glowing violet eyes. |
| `recover` | Shared Primitive | `recover-locked.jpg` (864×1152) | Golden-blonde cleric in a translucent white-and-gold floor-length vestment and wimple holding an emerald cross staff before a glowing green cross. | High-contrast emerald luminescence and floating crystal shards; sheer ivory fabric draping over the silhouette; serene, restorative demeanor. |
| `hold_back` | P-A Allure Hook | `hold_back-locked.jpg` (864×1152) | Navy-haired woman in royal sapphire-and-gold filigree attire gripping a heavy sapphire-cored iron locking bar tethered by a thick coiled rope around her waist. | Communicates restraint (Composure / negative Allure) via the heavy mechanical bar and taut rope; intricate gold belly chains and diamond-faceted hip hardware. |
| `tempt` | P-A Allure Hook | `tempt-locked.jpg` (720×1280) | Raven-haired woman with emerald eyes and warm bronze skin holding a glowing violet rose, clad in dark thorned vines and a cascading burgundy ruffled train. | Dramatic low-key purple rim lighting; floating violet petals; organic thorn lattice tracing the torso and thighs before flaring into a theatrical floor-length skirt train. |
| `tease` | P-A Allure Hook | `tease-locked.jpg` (864×1152) | Wine-red bob-haired woman with teal eyes playfully showing her tongue behind a crimson folding fan, wrapped in dark thorned vines with fishnet sleeves and stockings. | Shares the thorned-vine motif with `tempt` but shifts the mood from sultry mystery to playful provocation; diamond fishnet restricted to arms and thighs. |
| `soften` | P-A Allure Hook | `soften-locked.jpg` (864×1152) | Muted-rose-haired woman in floral pink lace and draped silk standing before a pale, dissolving heraldic shield outline with a melting rose-petal wing. | Only card with a high-key pastel rose background wash; liquid-dripping petal fabric and fading shield silhouette directly illustrate defensive melting/softening. |
| `mutual_gaze` | P-A Allure Hook | `mutual_gaze-locked.jpg` (864×1152) | Deep-rose-haired woman in burgundy circular-cup drapery and gladiator leg straps standing between two dark duelist silhouettes linked by glowing pink eye-beams. | Narrative staging: two shadowed profiles (one fedora-wearing figure, one long-haired figure) flank the central figure, visualizing the shared duel meter. |
| `escalate` | P-A Allure Hook | `escalate-locked.jpg` (864×1152) | Copper-haired woman in a layered flame-feather skirt ascending a blazing stairway of fire, with vertical measurement ticks etched along the right margin. | Environmental storytelling: the fiery staircase and literal right-edge gauge ticks represent climbing the Allure meter toward Abandon. |
| `break_point` | P-A Allure Hook | `break_point-locked.jpg` (864×1152) | Midnight-haired woman with sharp amber eyes levitating a massive fractured gem—ruby crimson on top, amber gold on bottom—amid flying crystal shards. | Geometric crystal-scale outfit (crimson bandeau, gold mosaic hip sash and heeled boots); the split gemstone visually embodies the threshold fracture (Allure 10 Climax/Break). |
| `afterglow` | P-A Allure Hook | `afterglow-locked.jpg` (864×1152) | Champagne-blonde woman with a thick shoulder braid walking barefoot through sunlit green hill grass in a cream bandeau, olive hip sash, and billowing sheer veil. | Complete tonal departure from the night-void cards: warm golden-hour sunlight breaking through clouds, natural landscape, barefoot relaxation after Climax release. |
| `weave_strike` | P-B Stance Hook | `weave_strike-locked.jpg` (864×1152) | Bicolour crimson-and-sapphire-haired fighter lunging dynamically while unleashing a braided ribbon of intertwined red and blue energy slashes. | Establishes the Prototype B Stance Weaver visual identity: dual-colour hair, black lace bodice with blue lattice under-corset, and criss-cross sapphire/crimson thigh and boot strapping. |
| `weave_guard` | P-B Stance Hook | `weave_guard-locked.jpg` (864×1152) | The same crimson-and-sapphire weaver planted in a wide stance, holding a glowing heater shield woven from intersecting red and blue light ribbons. | Direct twin to `weave_strike`: identical character, face, hair, and lattice outfit, swapping the offensive slash trail for a woven defensive shield. |

---

## 2. Cross-Set Stylistic Analysis

### 2.1 Composition & Framing
- **Vertical Full-Body Dominance**: Eighteen of the twenty concepts use an `864×1152` (3:4) canvas, while the earliest two (`strike`, `tempt`) use `720×1280` (9:16). Sixteen cards frame the figure **full-body from the crown of the hair down to the tips of the heels or toes**, leaving a clean negative-space margin at the top and bottom. Four earlier or close-action cards (`strike`, `block`, `draw`, `tease`, plus knees-up `energy`) crop between the mid-calf and ankle.
- **Full-Bleed Presentation**: None of the twenty images include an illustrated card border or baked-in typography. All artwork runs full-bleed to the canvas edge so that Godot's UI card frame (`card_frame.gd`) can overlay borders, cost gems, and text plates cleanly.
- **Emblematic Backdrop Integration**: Rather than complex perspective rooms, almost every card places a single dominant figure in the foreground against a dark void punctuated by a **large graphic emblem** behind her torso: a glowing orange diamond (`advance`), concentric sniper rings (`focus`), radial shockwaves (`pressure`), an emerald cross (`recover`), a dissolving shield (`soften`), or a stairway of flame (`escalate`).

### 2.2 Character Pose & Gaze
- **Torsion & S-Curve Dynamics**: Poses consistently employ classic anime figure torsion—hips angled one way, ribcage twisted to showcase the silhouette, and shoulders rotated (`strike`, `draw`, `focus`, `weave_strike`). Even stationary stances (`block`, `hold_back`, `break_point`, `weave_guard`) use a wide, weight-shifted contrapposto with one leg stepped forward to create long, sweeping thigh-to-boot lines.
- **Direct Viewer Engagement**: In nineteen of twenty cards (all except `afterglow`, where she gazes warmly toward the rising sun), the character locks eyes directly with the viewer. Expressions are composed, self-assured, and deliberate: a commanding half-smile (`advance`, `break_point`, `draw`), a fierce battle glare (`strike`, `block`, `pressure`, `weave_strike`), or a playful/alluring look (`tease`, `tempt`, `energy`).

### 2.3 Colour Palette & Lighting
- **Deep Cosmic Void vs. Atmospheric Washes**: Fifteen cards sit against a pitch-black or deep-indigo star-speckled night void (`#05050A` to `#0E1020` equivalent in named terms: obsidian night and starfield white). This dark ground acts as a natural contrast foil, making warm skin tones and saturated costume accents pop immediately at thumbnail size.
- **Signature Accent Colour Coding**: Each card is governed by one or two tightly controlled jewel-tone accents:
  - *Ruby Crimson & Burnished Gold*: `advance`, `break_point`, `pressure`, `draw`.
  - *Royal Sapphire & Obsidian*: `hold_back`, `block`.
  - *Dual Sapphire & Crimson (Bicolour)*: `weave_strike`, `weave_guard`.
  - *Amethyst, Magenta & Rose*: `tempt`, `energy`, `mutual_gaze`, `soften`.
  - *Emerald & Ivory*: `recover`.
  - *Amber & Molten Orange*: `escalate`, `afterglow` (paired with meadow green).
  - *Steel Silver & Antique Gold*: `focus`.
- **Lighting Model**: Key lighting is clean and directional from the upper front, paired with strong colored rim lighting driven by the card's magical prop (magenta glow from `energy`'s orb, amber uplight from `escalate`'s lava steps, crimson-gold glow from `break_point`'s gem, neon blue/red arcs on `weave_strike`).

### 2.4 Line & Rendering Style
- **Linework**: Crisp, dark, tapered anime ink lines define outer contours, facial features, hair strands, and intricate costume hardware. Line weight is finest on facial details and heaviest along the outer silhouette and boot/weapon edges.
- **Shading & Surface Materiality**: Hybrid cel-and-soft shading. Skin uses smooth airbrushed gradients over two-tone cel shadows, accented by distinct linear specular highlights along the collarbone, bust curvature, abdomen, and the front plane of the thighs. Metals (gold filigree, sword hilts, shield rims) and leather/latex boots receive high-contrast dark cores with sharp white/gold specular glints.

### 2.5 Costume Detail, Ornament & T1 Staging
- **High-Craft Ornamentation**: Outfits are never plain fabric; they are constructed as layered couture armor and jewelry. Recurring craft elements include:
  - *Metallic Filigree & Scrollwork*: Gold rims along bodice cups, gauntlets, and boot cuffs (`advance`, `hold_back`, `escalate`).
  - *Structural Strapping & Lattice*: Intersecting leather buckle harnesses (`strike`, `block`), woven ribbon lattices (`weave_strike`, `weave_guard`, `withdraw`), and gladiator leg wraps (`mutual_gaze`, `soften`).
  - *Jewelry & Chains*: Fine gold chains linking chokers or bodice cups to navel gems (`hold_back`, `soften`, `draw`), dangling gemstone earrings, and upper-arm cuffs.
  - *Asymmetrical & Split Lower Garments*: High-slit floor-length hip drapes or capes that leave the front of the legs bare down to thigh-high heeled boots (`advance`, `hold_back`, `break_point`, `escalate`, `mutual_gaze`, `soften`).
- **T1 Suggestive Staging (Never Nude)**: The set achieves an unapologetically alluring, glamorous tone by framing the midriff, back, shoulders, décolletage, and outer hips/thighs while maintaining strict opaque coverage over all intimate areas. Trailing capes, side drapes, gauntlets, and tall boots add visual mass and regal authority so the figures read as powerful duelists rather than undressed models.

### 2.6 Recurring Motifs by Card Family
1. **Shared Primitives**: Emphasize **kinetic combat geometry and clear weapon/tool silhouettes**. Background graphics are geometric (diamonds, crosshairs, shockwave rings, directional arrows, crosses) so the player can parse attack, defense, draw, or utility at a glance.
2. **P-A Allure Hook**: Emphasizes **tactile materials and emotional temperature**. Early/Composure cards use cool sapphire, pale rose, and binding/shield motifs (`hold_back`, `soften`); mid-band cards use dark florals, thorns, and crimson silk (`tempt`, `tease`, `mutual_gaze`); high-Allure/Abandon cards erupt into fire and shattering crystal (`escalate`, `break_point`); post-Climax resolves into warm daylight and natural breeze (`afterglow`).
3. **P-B Stance Hook**: Defined by **binary colour symmetry (Sapphire Blue = Composure / Guard, Crimson Red = Abandon / Strike)** woven into the hair, armor, and energy effects (`weave_strike`, `weave_guard`).

---

## 3. Identified Inconsistencies Across the Set

1. **Multi-Character Anthology vs. Single Protagonist**:
   - Aside from `strike`/`block` (crimson hair, blue eyes, tan skin) and `weave_strike`/`weave_guard` (crimson-and-sapphire hair, violet eyes, tan skin), nearly every card depicts a **different woman** with distinct hair colour (blonde, silver, navy, burgundy, rose, raven, copper, dark violet), eye colour, and skin tone.
   - *Design Implication*: For Month 1 (which features 1 playable protagonist per `ROADMAP.md` §1), the owner should confirm whether the card illustrations represent an anthology of archetypal duelists/techniques (common in deckbuilders where cards depict varied masters) or whether Character 1's canonical palette should anchor one of the recurring designs.
2. **Background Environment Split**:
   - Fifteen cards use the signature black starfield void; three use dark graphic/textured backdrops (`focus`, `weak`, `mutual_gaze`); `escalate` uses a full molten-lava stairwell; and `afterglow` uses a bright daytime pastoral landscape with sky and grass. When framed in a hand fan, `afterglow` and `soften` (light rose background) will contrast starkly with the 18 dark-ground cards.
3. **Canvas Aspect Ratio Variance**:
   - `strike-locked.jpg` and `tempt-locked.jpg` are `720×1280` (9:16, ratio `1:1.78`), whereas the other 18 locked concepts are `864×1152` (3:4, ratio `1:1.33`), and the ComfyUI card workflow ships `360×576` (`1:1.6`). Center-cropping `864×1152` full-body figures to `1:1.6` or fitting them into a card art window requires careful vertical margin planning so crowns and boot heels are not clipped.
4. **Genre & Setting Anachronisms**:
   - Seventeen cards share a cohesive high-fantasy duelist aesthetic (swords, shields, staves, crystal orbs, silk drapes, filigree armor). Two cards depart from this setting: `focus` features a modern/sci-fi scoped sniper rifle, and `withdraw` features kemonomimi feline ears.

---

## 4. Honest Age-Appearance Assessment & Owner Flags

Per the Round RP-30 binding ground rules, every figure has been visually inspected for adult maturity (target: 25+ adult women with mature facial bone structure, defined cheekbones, adult head-to-body ratios of 1:7.5 to 1:8, and confident adult bearing):

- **Unambiguously Mature Adult Figures (18 of 20)**:
  - `strike`, `block`, `draw`, `energy`, `advance`, `focus`, `pressure`, `recover`, `hold_back`, `tempt`, `tease`, `soften`, `mutual_gaze`, `escalate`, `break_point`, `afterglow`, `weave_strike`, and `weave_guard` all depict tall, statuesque adult women (7.5–8 heads tall) with mature facial proportions, defined jawlines, narrowed/confident adult eye geometry, and self-possessed posture.
- **Flagged for Owner Review (2 of 20)**:
  1. **`weak-locked.jpg` (`Weak`) — Flagged (Soft/Round Facial Proportions)**: While the body proportions are full-figured and adult, the reclining character's face features a noticeably shorter mid-face, larger rounded eyes set lower on the head, and a softer, more neotenous facial contour than the rest of the cast, combined with a submissive reclining pose. It does not use juvenile clothing tropes, but the facial structure reads closer to late-teens/early-twenties than the 25+ duelist standard of `advance` or `break_point`.
  2. **`withdraw-locked.jpg` (`Withdraw`) — Minor Flag (Facial Roundness & Kemonomimi Styling)**: The figure has a tall adult body, but the combination of a rounder anime face, shorter chin, and pink cat ears reads slightly younger and more "cute-styled" (~20–22) than the sharp, regal late-twenties presentation of `weave_strike` or `hold_back`.

---

## 5. Synthesis & Canonical Rules for Downstream Briefs (30H–30J)

All subsequent design briefs ([`character_1_brief.md`](character_1_brief.md), `enemy_designs_brief.md`, and `card_frame_brief.md`) must anchor to the following five visual pillars established by this study:

1. **The "Starlit Couture Duelist" Aesthetic**: High-contrast dark backgrounds (deep indigo/obsidian night) paired with razor-sharp anime ink linework, warm luminous skin shading, and museum-grade metallic filigree (burnished gold, steel silver, faceted gems).
2. **Mature 25+ Proportions & Bearing**: Statuesque 7.5-to-8-head figure canon, sculpted cheekbones, longer adult nasal bridge, composed gaze, and commanding martial posture (modeled after `advance`, `weave_strike`, `hold_back`, and `break_point`).
3. **Layered Reveal Construction (T1)**: Outfits combine small, structured upper-body armor/bodice pieces and high-cut hip hardware with sweeping, ankle-length open capes, side drapes, armored gauntlets, and thigh-high heeled boots—balancing dramatic skin exposure with unmistakable silhouette weight and zero nudity.
4. **Chromatic State Signalling**:
   - *Neutral / Shared*: Burnished Gold, Obsidian, and Crimson Steel.
   - *Composure / Guard*: Royal Sapphire, Midnight Navy, and Silver-White.
   - *Abandon / Escalation / Strike*: Fiery Crimson, Molten Amber, and Deep Burgundy/Rose.
5. **Head-to-Toe Vertical Framing Margin**: Compositions must preserve 8–10% breathing room above the hair crown and below the boot heels so full-body figures sit cleanly inside card frames and arena sprite bounds without clipping.
