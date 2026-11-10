# 06 — Learning Anime-Style Digital Art From (Almost) Zero

Audience: an experienced programmer who last drew in high school and wants to (a) become able to produce shippable anime-style game art, (b) learn digital tools, and (c) learn how to fold AI assistance into the process without skipping the learning. The curriculum is organised by *skill gates* rather than dates; typical self-reported totals for reaching "can draw a consistent stylised character from imagination" are 500–1,000+ focused hours, with realism-first fundamentals being the consensus path among anime/manga professionals.

## 1. Tools

| Item | Recommendation | Cost | Notes |
| --- | --- | --- | --- |
| Software | **Krita** (primary) | free | Same app the agent pipeline uses; brush engine and animation timeline are good; CSP later only if you want manga panelling/screentone/3D-doll features. |
| Optional second app | Clip Studio Paint Pro | ~$50 one-time | Best-in-class line stabilisation and the industry default for anime illustrators; worth it once lines matter to you. |
| Tablet (start) | Screenless pen tablet, medium (Wacom Intuos M / Huion / XP-Pen) | $60–$150 | A week of hand–eye adjustment; good enough for everything in this plan. |
| Tablet (later) | Pen display (Wacom Cintiq/One, Huion Kamvas, or iPad + Apple Pencil with Procreate for sketching on the couch) | $350–$1,100 | Buy only if screenless remains uncomfortable after ~50 hours. |
| Traditional | A4 printer paper, ballpoint/fineliner, a sketchbook | <$30 | Drawabox lessons 1–7 are done in ink on paper on purpose. |
| Reference | Blender (free) for mannequins/props/perspective; Line of Action / Croquis Cafe / Quickposes for timed figure practice; your own phone photos | free | |

## 2. Resources (chosen for structure and critique, not for inspiration)

- **Drawabox** (free): Lesson 0 → 7 plus the 250-box and 250-cylinder challenges. Line control, ellipses, perspective, constructional drawing. Rule: 50% of drawing time must be *for fun* — follow it.
- **Proko**: *Drawing Basics* (two difficulty tiers; perspective, form, value, edges, character design basics) then *Figure Drawing Fundamentals* (~$149 lifetime) and the free anatomy playlists. Downloadable videos.
- **Love Life Drawing / Croquis Cafe / Line of Action**: gesture and figure sessions.
- **Books**: Michael Hampton *Figure Drawing: Design and Invention*; Andrew Loomis *Figure Drawing for All It's Worth* and *Fun With a Pencil* (free PDFs); Scott Robertson *How to Draw* (perspective) and *How to Render* (light/materials); James Gurney *Color and Light*; *Anatomy for Sculptors*.
- **Anime-specific** (after fundamentals): Japanese how-to books on anime head construction and clothing folds (the *How to Draw Manga* technical series is uneven; pick volumes on heads/hands/clothing); study official settei (character model sheets) and key-animation drawings (genga) from shows whose style you like; Marc Brunet's and Hyanna-Natsu-style breakdowns for "realism-to-anime" stylisation; Ethan Becker for anime head/stylisation shortcuts.
- **Communities for critique**: Drawabox's community critique, r/learnart, r/ArtFundamentals, the Proko community; later, anime-art Discords. AI critique (L0) supplements these; it does not replace human eyes.
- **Paid structured options if you want deadlines**: New Masters Academy ($49/month), Vilppu Academy, or a mentorship marketplace later for stylisation.

## 3. The curriculum, by gates

Each gate has a deliverable that feeds the game, so the learning is never disconnected from production. Daily 60–90 minutes of deliberate practice beats weekend binges; add 2–4 hour sessions on weekends.

### Gate A — Mark-making and tools (start)
- Drawabox Lesson 0–2; 250-box challenge started; daily 10-minute warm-ups (lines, ellipses).
- Krita: brushes, stabiliser, layers, blend modes, selections, transform tools, exporting; set up the card template document.
- Deliverable: 20 pages of boxes; a Krita template library; first 10 "studies" docs.
- AI use: none for drawing. Agent sets up templates and keeps a study log.

### Gate B — Construction and perspective
- Drawabox Lessons 3–5 (plants, insects, animals: construction from simple forms); Scott Robertson perspective chapters; Blender used to *check* your perspective guesses.
- Deliverable: 30 constructed prop drawings → these become the first relic/consumable icon sketches.
- AI use: L0 critique of perspective; L1 Blender reference scenes.

### Gate C — Figure, gesture, proportion
- Proko Figure Drawing Fundamentals; 30 days of 30-minute gesture sessions (2-min, 5-min, 10-min poses); Hampton for simplification of forms; Loomis for proportion systems.
- Deliverable: 100 gesture pages; 20 mannequinised figures; first enemy silhouette sheet (silhouette-only, 30 thumbnails).
- AI use: L0 critique against gesture criteria; agent builds timed-practice decks from your own photos/Blender poses.

### Gate D — Heads, hands, expression (where anime lives or dies)
- Loomis head → anime head construction (eye line, jaw simplification, hair as masses); hands as box+wedge+cylinders; expression sheets.
- Deliverable: 50 heads from imagination at three angles; 100 hands; one protagonist expression sheet. This is the first *production* asset candidate.
- AI use: L0; L1 reference boards from official settei you are studying (studies only, never trained on, never shipped).

### Gate E — Value, light, materials
- Proko/Gurney light and form; value grouping; notan; material studies (cloth, metal, skin, hair) in greyscale.
- Deliverable: 20 greyscale paintings of your own characters; a value key for card art (background/midground/figure separation that reads at thumbnail size).
- AI use: L0 critique of value structure; **first L2 experiments**: your lineart rendered by a generic base via ControlNet, then you paint the same piece; compare and critique both.

### Gate F — Colour and anime rendering
- Gurney colour; limited palettes; cel shading vs soft shading; rim light conventions; line-weight hierarchy; "painterly anime" vs flat; decide the game's rendering style and write the visual bible.
- Deliverable: 20 finished colour pieces (characters + props) in the chosen style → this is your **style LoRA v1 dataset** (see `05` §2.4) and the first batch of shippable card illustrations.
- AI use: L2 becomes production-grade now that an adapter trained on *your* work exists; L3 for palette variants.

### Gate G — Character design and consistency
- Turnarounds (front/side/back/¾), costume design language, silhouette tests, colour scripts across the cast; adult-variant costume design within the same sheets (see `02` §1 design constraints: adult body types and faces, unambiguous).
- Deliverable: complete model sheets for the first playable character and the first act's enemies; character LoRAs trained from these sheets.
- AI use: L2/L3 with your character LoRAs; vision critique for off-model drift across a batch.

### Gate H — Production fluency
- Speed: a finished card illustration at the game's spec in a bounded session; a splash in a few sessions; backgrounds via Blender blockout + paint-over.
- Deliverable: the vertical slice's full art set; the visual bible is final; the pipeline from `05` is routine.
- AI use: whatever rung each asset class calls for; your overpaint is always the last step.

### Gate I — Animation basics (optional, parallel to production)
- Timing/spacing, squash & stretch, anticipation; Spine/Live2D or Stretchy Studio rigging; short loops (idle, hit, attack); VFX sheets.
- Deliverable: rigged protagonist and three enemies.
- AI use: layer separation, auto-rig first pass, AniDoc/ToonCrafter experiments on short sequences.

## 4. How AI fits the learning without replacing it

- **Critique, not correction.** Ask the model for *what* is wrong and *why* (proportion, construction, value grouping), then fix it yourself. Never paste a corrected image over your study.
- **Reference synthesis.** Models are good at producing lighting setups, pose references, and material close-ups to study from; this is the modern equivalent of a photo library (keep these out of training sets).
- **Beat-the-machine studies.** Have the model render your lineart; paint your own version; compare. You learn rendering decisions by seeing a plausible alternative and arguing with it.
- **Study logs and spaced repetition.** Agent keeps a log of what you drew, flags neglected fundamentals, and schedules revisits (hands every week, perspective every two weeks).
- **Timebox tooling.** It is very easy for a programmer to spend a month on the harness instead of drawing. The roadmap in `07` caps tooling time per phase.

## 5. Milestones that tell you it is working

1. You can construct a box, cylinder and figure from imagination at arbitrary angles without reference (Gate C).
2. Your heads at three angles are recognisably the same character (Gate D).
3. A card illustration reads clearly as a thumbnail in greyscale (Gate E).
4. A stranger in a critique community identifies your pieces as the same artist (Gate F) — this is also when a style LoRA stops collapsing.
5. The adult variant of a character is unmistakably the same adult character (Gate G).
6. You can produce a shippable card at spec in a predictable number of hours (Gate H).

## 6. Honest expectations

- Fundamentals are slow and the first hundred hours feel like they produce nothing; the deliverables above exist so that the game still moves.
- Your art will be weaker than your code for a long time. Design around it: strong silhouettes, limited palettes, heavy UI framing, animation and VFX doing visual work, and a style that tolerates imperfection (chunky lines, flat cel shading) rather than a polished soft-shaded look that exposes every error.
- If, at Gate F, the art is not converging toward shippable, the plan in `07` includes the budget line for a contract illustrator for hero pieces while you keep doing cards, props, and backgrounds. That is a normal outcome, not a failure of the plan.
