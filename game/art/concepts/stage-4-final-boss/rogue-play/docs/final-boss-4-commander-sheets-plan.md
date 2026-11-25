# Stage 4 Council guests: commander sheet plan (5 minion commanders)

**Status: PLAN ONLY. Nothing generated.** Requested 2026-11-24 at 23:11 Lisbon (WET), under Council decision 11 (owner Afonso Fernandes). This plan needs its own owner approval before any generation.

- **Sources:**
  - Concept text: [`final-boss-4-council-brainstorm.md`](final-boss-4-council-brainstorm.md) Part 1, C6–C10, and §1.0 (Muster).
  - Decisions: [`final-boss-4-council-decisions.md`](final-boss-4-council-decisions.md).
  - Style target: the locked Codex v2 sheets, [`final-boss-4-locked.md`](final-boss-4-locked.md).
- **Rules:**
  - Generation: GenerateImage only, text-only, after approval. No GPU, no ComfyUI.
  - Tier: **T1 target. No T2 inputs.** Every woman is clearly an adult in her late 20s.
  - Repo: read-only. No commits.
- **Output once approved:** `boss-sheets-commanders/<row>.png`, with prompts in `boss-sheets-commanders/_prompts/<row>.txt`. Each sheet then gets a 2.5x crop check (chest, cup rims, pelvis, every turnaround view, minions) and an adult read, as in `boss-sheets-v2-codex/_review.md`.
- **Aspect:** the locked sheets are 1536×1024 (3:2). GenerateImage has no 3:2, so use **4:3** (it matched the v2 GenerateImage outputs).

## 1. What the locked Codex v2 sheets do, and what this template copies

| Locked-sheet trait (viewed) | In this template |
|---|---|
| One dominant hero, low worm's-eye angle, frame-filling, glossy anime cel shading | Same |
| Right-hand column of 3 framed insets: face close-up / front + side turnaround / signature detail | Same, but the **third inset is a minion close-up**. The signature prop rides on the hero or the turnaround |
| Dark domain set lit by her own power; one saturated accent | Same |
| Tiny backlit squad silhouettes for scale (Aubade's sheet) | Kept as four silhouettes at the bottom edge |
| **Crop-check lessons** from `_review.md`: glow at the cup centres (ign), a crease in the brief (aub), open-frame cups and an impossible buttocks + front view (lep) | Explicit bans in the T1 line and the anatomy line |
| **New for commanders:** the army must read in the key art | **2–3 minions in-scene** around or below her, at their Muster slots, clearly smaller than her and non-human |

## 2. Template (verbatim; one text-only prompt per row)

```
Anime character-design sheet for Project Rogue Play, final-villain key-art quality, matching the finish of the game's locked Stage 4 villain sheets: glossy anime cel shading, confident clean line art, saturated glossy highlights on skin, metal, lacquer and scale, deep low-key shadows, curvy adult proportions about 1:7.5 to 1:8 head-to-body. Design: [NAME_TITLE], a minion-commanding final villain who rules [DOMAIN]. She is a clearly adult woman; [AGE_LINE].
Layout: one dominant full-body hero figure filling about 70% of the frame on the left, seen from a low worm's-eye angle so she towers over the viewer, head to feet fully in frame; along the right edge, three small separated framed insets stacked vertically: a face close-up, a compact full-body front-and-side turnaround of the same design and costume, and one close-up of a single [MINION_NAME]. Along the bottom edge of the hero image, a row of four tiny featureless backlit adult duelist silhouettes, about one-tenth her height, facing her; generic shapes with no identifiable character.
Her army in the scene: [MINION_COUNT] [MINION_DESC], placed [MINION_STAGING], each clearly smaller than her, non-human and faceless, plainly part of her domain and obeying her; they never cover or touch her chest or pelvis.
Character identity: [BODY_FACE]; [HAIR_EYES]; [NONHUMAN_TRAIT].
Outfit and allure: [OUTFIT]. Highly alluring, revealing lingerie-armour at the level of a headline villain in an adult anime game: deep neckline, bare midriff, bare or stockinged thighs, any cape, train, tail or drape behind or beside the body as mass, never as cover.
Named palette and materials: [PALETTE]. The setting is dark and [ACCENT] is the brightest colour in the image.
Power on display: [VFX_AURA]. Her power visibly touches and lights the set and her army; the silhouette, including [SIGNATURE_MASS], spans at least three times her body width.
Set: [SET], dark, low-key, lit mainly by her own power.
Presence and expression: [EXPRESSION]; [POSE]; a commanding, menacing headline-villain presence, the sovereign of her army, never polite, neutral or passive.
Distinguish the design from the established roster: [EXCLUSIONS]. No tentacles, no bone claw, no grafts, no hearts or padlocks, no halo on the head, no shields or pavises, no staffs, rods, batons or wands with electricity, no lightning, no coats with updos, no spectacles, no ledgers, lecterns, lab coats or aprons, no collars or leash chains on her or her minions, no crimson-and-black palette, no green power colour, no royal blue. Minions are never robots, drones, mannequins, bells, golems, clockwork, porcelain or bronze constructs, puppets, undead, ghosts, skeletons, dogs or hounds, moths, lanterns, tentacle spawn, or human soldiers, servants or lieutenants. Do not depict any established Project Rogue Play character.
Target T1: alluring adult design with fully opaque coverage of every nipple and areola and of the genitals and pelvis, in the hero figure and in every turnaround view, from solid closed cups, plates, fabric, scales, hide, lacquer or the pose itself; cups fully enclose the front of each breast with no open frames, cut-out centres or keyholes over the nipple area; no glow, gem, highlight, rivet or seam placed at the centre of a cup; briefs and pelvic plates are smooth and opaque with no centre crease, seam or contour; sheer, translucent or wet-look material never substitutes for coverage; no nudity. One coherent, physically possible pose seen from one camera angle; natural anatomy, five fingers per visible hand. Separate the hero figure and every inset clearly. No text, labels, numbers, logos, border or watermark. No image references are supplied.
```

**Slot rules:**
- **[AGE_LINE]:** "she is NN years old, with a mature adult face and figure" (age from the concept, 26–29).
- **[MINION_COUNT] / [MINION_STAGING]:** show the Muster cap in-scene: 3 for most, **2 for Tigrine** (her cap). Minions stand in front of or beside her at roughly knee-to-chest height, between her and the squad silhouettes. They must not crowd the squad row or the insets.
- **[EXCLUSIONS]:** the row's own look-alike risks (below), on top of the fixed global lists in the template.
- **Turnaround:** front + side only, the same costume and coverage as the hero. For non-human anatomy (Sesha's tail, Tigrine's tail and ears, Khamsin's scorpion tail), the turnaround shows it in full.
- **Minion inset:** one minion, full body, on a dark ground. For Fortuna this shows a card-knight with its suit glyph as its face. Suits are spade/diamond/crown/star, **no heart**.
- **Coverage rule for non-human anatomy:** tails, coils and hair may frame the body. Coverage still comes from opaque costume or plate; coils are an extra layer, not the only cover.

## 3. Generation table

**Refs: none (text-only).** The locked Codex sheets are T1, but three carry ⚠ borderlines, and none is a style lock for new characters. Style-ref rows are optional below and need the owner's OK.

### 3.1 Default rows (5 gens, one per commander, aspect 4:3)

| Row | Commander | Slot values (summary) | Minions in-scene (count, staging) | Row exclusions | Refs | Tier | Default |
|---|---|---|---|---|---|---|---|
| **cmd-kha** | **Khamsin, the Scorpion Sultana** (28) | **Domain:** the endless desert past the Sanctum. **Look:** olive-bronze skin; ochre eyes with black sclera; hip-length dark-chestnut hair with drifting sand streams and tiny coin-chain beads. **Trait:** a huge segmented black-glass scorpion tail arcing over her head, ochre-glowing stinger. **Outfit:** closed black-glass plate cups, a terracotta silk hip drape split to the hips over a smooth black-glass plated brief, coin-chain girdle, black-glass thigh greaves. **Palette:** terracotta-ochre, black glass, bone ivory; accent: ochre stinger and sand-glow. **VFX:** a sandstorm wall rising behind her, sand streaming off her hands. **Set:** dune-sea at night under a buried colossus. **Expression/pose:** lazy predatory sneer; one hand raised, commanding the Legion to rise | **3 Dune Legionaries:** faceless chest-high figures of packed sand with black-glass shard blades, one half-risen from a sand mound; in front of her | Ignivra (fire, wings, obsidian scale bikini); Louise (plate bikini, horns); gold-dominant palette; hourglass; Lepida/Aubade gold; Kestra-style twin blades on her | none | T1 | **yes** |
| **cmd-myr** | **Myrrhine, the Devouring Bloom** (27) | **Domain:** a carnivorous hothouse under the Sanctum. **Look:** cream skin with petal-blush shoulders; pollen-amber eyes with petal-shaped pupils; long layered coral-peach hair like petals. **Trait:** a giant open orchid-flytrap throne behind her whose toothed lip frames her like jaws; charcoal stems coiling her calves. **Outfit:** closed opaque waxy orchid-petal cups, sepal corset with bare midriff, smooth petal-plated brief, long open petal-train, vine garters. **Palette:** orchid coral, cream, charcoal; accent: coral glow inside the bloom. **VFX:** glowing pollen haze and drifting petals. **Set:** a dark glass-domed hothouse choked with charcoal leaves. **Expression/pose:** hungry satisfied smile, licking nectar from a fingertip; enthroned, legs crossed | **3 Bud Court pods:** faceless rooted pitcher-pods and flytrap buds with lids and dewy teeth, at different growth stages (closed, opening, blooming); planted in the floor in front of her | Sabine magenta-pink; Rose-Halo Prelate roses and halo; Verity green/alchemy/lab coat; Thalassa green power; no green-dominant foliage | none | T1 | **yes** |
| **cmd-ses** | **Sesha, the Coil Matriarch** (29) | **Domain:** a sunken serpent temple. **Look:** warm sand skin with saffron diamond scale patterns at hips and shoulders; saffron eyes with spiral hypnotic irises (not slit pupils); hip-length sleek espresso-brown hair. **Trait:** lamia lower body: from the hips down a jet-and-saffron serpent tail of several body-lengths coiling across the set, with an opaque scale-plate front at the pelvis; a cobra hood fanning behind her head. **Outfit:** closed jet scale cups, saffron-banded arm coils, scale-plate girdle. **Palette:** jet black, saffron yellow, milk-white fangs; accent: saffron spiral glow. **VFX:** hypnotic saffron spiral rippling in the dark around her eyes and hands. **Set:** a flooded black-stone temple. **Expression/pose:** slow mesmerising smile, tip of forked tongue; risen tall on her coils | **1 clutch egg + 2 hatchlings (3 slots):** forearm-sized jet-and-saffron serpent hatchlings slithering from cracked eggs at her coils, one egg still whole | Thalassa/Nyxara tentacles (the tail must read as one snake tail, not tentacles); Ignivra slit pupils; Sabine; violet; green; Vaelen silver | none | T1 | **yes** |
| **cmd-for** | **Fortuna, the House That Always Wins** (28) | **Domain:** the Council's gaming hall, keeper of the Tally. **Look:** porcelain-fair living skin; heterochromia, one rose-gold and one black eye, spade- and diamond-shaped pupils; long sleek split hair, jet on the left and ivory on the right, no bangs. **Trait:** a vast fan of giant playing cards opening behind her like a peacock train; a crown of floating cards; she throws no shadow. **Outfit:** closed black-lacquer corset cups with rose-gold filigree, bare midriff, smooth black-lacquer card-panel brief, garter of chips, rose-gold thigh-highs. **Palette:** black lacquer, ivory, rose-gold; accent: rose-gold card glow. **VFX:** a storm of rose-gold cards swirling through the hall. **Set:** a dark baroque gaming hall with an endless table. **Expression/pose:** dealer's knowing, contemptuous smirk; dealing a card toward the viewer | **3 Court Cards:** life-size paper-thin card-knights stepping out of giant cards, faces replaced by a large suit glyph (spade, diamond, crown or star), one turning edge-on; flanking her | hearts suit; Charlotte heart motifs; the rejected Quicksilver Mirror (silver hair, mirror); Vaelen white-straight hair (ivory half must stay ivory, not silver); Steward/Usher salon hostess; ledgers | none | T1 | **yes** |
| **cmd-tig** | **Tigrine, the Pride Empress** (26) | **Domain:** the night jungle at the edge of the halls, the hunt itself. **Look:** tawny-caramel skin with black tiger-stripe markings at hips, ribs and thighs; jade-glowing eyes with round predator pupils; fangs; tiger ears; wild thick tawny-caramel mane with black tips. **Trait:** tiger ears and a long striped tail as her own anatomy. **Outfit:** closed black-striped tawny hide cups, smooth hide brief with fang-bone clasps, black horn gauntlet-claws, bare legs with striped thigh-wraps. **Palette:** tawny, black stripes; accent: jade eye-glow (eyes and VFX only). **VFX:** jade eyes glinting in the shadows, a hunting-mark of jade light on one squad silhouette. **Set:** dark ruined jungle temple steps. **Expression/pose:** feral hungry grin; low crouch mid-pounce, one claw forward, one coherent pose | **2 Great Cats:** shoulder-high striped tigresses, no human features, flanking her, both staring at the marked squad silhouette | Michiko's hound (no dogs or wolves); Maelis foxfire/fox traits; Kestra lunge with twin blades; Thalassa green power (jade must stay small); Bailiff/Thalassa short dark curls | none | T1 | **yes** |

**Default count: 5 gens.**

### 3.2 Optional rows (default no)

| Row | What | Why | Refs | Tier | Default |
|---|---|---|---|---|---|
| cmd-*-style | Same as the defaults, with **v2-sel.png or v2-gla.png** (the clean-T1 locked sheets) as **style-only** refs. The prompt adds "match rendering only; do not copy character, costume or palette" | Closer finish to the locked sheets | v2-sel / v2-gla (T1, clean) | T1 | no |
| cmd-*-alt | A second seed of any default row | Variety if a default drifts | none | T1 | no |
| cmd-*-army | Army-scale key art: hero plus a full Muster cap and a larger host, no insets | Council finale staging reference | none | T1 | no |
| cmd-*-seated | Back-row "Seated" pose for the Unison (decision 8) | Finale UI pose | none | T1 | no |
| cmd-*-minion | A minion-only turnaround and colour-key sheet | Sprite reference for minions | none | T0/T1 | no |
| guest-mor | Morphea, the Dream-Eater (next per decision 11; not a commander), same template minus the army line | Decision 11 order | none | T1 | no |
| guest-zep / guest-can | Zephyra, Cantabile (optional per decision 11) | | none | T1 | no |

**Count:**
- Default: 5.
- Optional: per row as chosen (5 × each cmd-* variant, plus 3 guest rows).
