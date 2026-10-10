# 06 — Learning anime-style digital art while shipping

For a programmer with essentially no drawing since high school. Expect 500–1,000+ focused hours to
reach "solid, on-model, publishable with assistance"; 30–90 minutes per day plus production work
counts. The curriculum is "realism-first, stylise strategically" — the approach that practising
anime/manga artists and the main structured curricula (Proko, Drawabox, Marc Brunet's ART School,
the Solo Artist Curriculum) converge on — with one modification: **everything is applied to one
recurring project (your game's cast) from week one**, which is also the advice of those same
teachers for staying motivated.

## 1. Setup

- **Tablet**: a screenless pen tablet is enough to start (Wacom Intuos S, Huion H610 Pro / Inspiroy,
  XP-Pen Deco; $50–$100). Move to a pen display (Huion Kamvas / XP-Pen Artist 13–16", $250–$500;
  Wacom Cintiq if budget allows) once you draw daily; or an iPad + Apple Pencil with Procreate if
  you want to draw away from the desk (Krita also runs on Android tablets; Procreate files round-
  trip as PSD).
- **Software**: Krita (primary; free; your AI plugin lives here), Blender (perspective/props/
  mannequin posing), optionally Clip Studio Paint (the anime industry standard; strong line
  stabilisation, 3D poseable figures, screentones; ~$50 one-time for Pro) — many anime artists use
  CSP for lines and Krita/Photoshop for paint. Start with Krita only.
- **Paper**: keep a sketchbook and a fine-liner. Drawabox is done in ink on paper on purpose.
- **Canvas defaults**: 2000–3000 px, 300 dpi, RGB; a 2–5 px round brush with pressure for lines; a
  hard round + a soft round + one textured brush for paint. Resist brush-pack collecting.

## 2. Curriculum phases (hours are cumulative practice, not calendar)

### Phase A — Lines and forms (≈ first 100 hours)

- Drawabox Lessons 0–2 and the 250 Box Challenge (ink, paper, ghosting, confident lines,
  3D thinking). Do the homework volume; skip the community critique if it slows you.
- Daily warm-up: 10 minutes of lines/ellipses/boxes.
- Game application: silhouette thumbnails for 6 cast candidates; "draw the same character 20
  times" badly. Use rung 0 (vision critique) after each session.

### Phase B — Figure and gesture (≈ hours 100–300)

- Proko Figure Drawing Fundamentals (gesture → landmarks → mannequinisation → proportions),
  Croquis Café / Line of Action timed poses daily (2-minute gestures ×10, one 10-minute).
- Loomis "Figure Drawing for All It's Worth" and "Drawing the Head and Hands" (heads!),
  Michael Hampton for construction, Morpho books for simplified anatomy.
- Marc Brunet's free YouTube series (simplified anatomy, hands/feet, stylised faces) for the
  bridge into stylisation.
- Game application: full-body turnaround (front/¾/back) for the protagonist; 10 enemy
  silhouettes; first in-game placeholder sprites. Start rung 1 (model shades your lines).

### Phase C — Heads, hands, expressions in anime construction (≈ hours 300–450)

- Anime head construction is a *specific system* (eye placement on the cranium, jaw
  simplification, hair as masses with flow lines). Study: Loomis → then "Manga Materials",
  Chommang, Ethan Becker (stylisation, appeal), Sinix (clothing folds and design), and copy
  studies of 3–4 professional anime illustrators whose sub-style you are committing to
  (analyse, do not trace for shipped work).
- Expression sheets for two characters; hands in 30 poses.
- Game application: card portrait set for the first character (hand line art + rung 1 render +
  your repaint). This is the first asset that can ship.

### Phase D — Value, colour, light (≈ hours 450–650)

- Value studies in greyscale from photos and anime screenshots (3-value, then 5-value); colour
  theory via Marco Bucci and James Gurney ("Color and Light"); anime cel-shading as a formal
  system (terminator placement, two-tone + rim, ambient occlusion in cel); gradient maps;
  "render only the face" exercises.
- Krita specifics: clipping masks, colour-blend modes, gradient maps, colour pickers from
  reference, the "paint over a 3-value block-in" workflow.
- Game application: the key art v1; the three rarity card frames; UI palette. Start a style
  LoRA from your 30 best finished pieces and compare: where the LoRA diverges from you is where
  your style is not yet consistent.

### Phase E — Composition, backgrounds, perspective (≈ hours 650–800)

- Perspective (Scott Robertson "How to Draw", Drawabox 3–7 selectively), composition
  (Marcos Mateu-Mestre "Framed Ink"), environment design basics, Blender as a perspective and
  lighting tool (Grease Pencil over blockouts).
- Game application: three act backgrounds via the Blender-blockout recipe (rung 2–3) with
  substantial overpaint; event-scene illustrations.

### Phase F — Production fluency (hours 800+)

- Speed: timed paintings, "90-minute card illustration" drills.
- Animation basics: 12 principles; a hand-drawn impact VFX set; Live2D/Spine rigging of your
  protagonist with psd2live/auto-rig assistance.
- Game application: enemy roster at rung 3 with your repaint pass; adult cosmetic tier (if any)
  — this requires the most anatomical competence, so it comes last.

## 3. Weekly rhythm (while also programming)

| Day | Practice (45–90 min) | Production art (as scheduled) |
| --- | --- | --- |
| Mon | Drawabox/gesture warm-up + fundamentals lesson | Design sheet work |
| Tue | Figure/head study | Rung 1–2 rendering of Monday's lines |
| Wed | Copy study of a target artist (analysis notes) | Repaint pass |
| Thu | Value/colour study | Card/UI batch review |
| Fri | Free drawing of the cast (fun) | Dev-log capture (sketch → final) |
| Sat | Long session: one finished piece | — |
| Sun | Rest or critique session with the vision model; update provenance/learning log | — |

## 4. How the AI tools act as a tutor without doing the work for you

- **Critique, not generation (rung 0)**: upload your sketch; ask for the three largest structural
  errors with explanation and a described fix. Ask it to overlay a simple construction diagram as
  a separate layer, never a finished drawing.
- **Redline with control**: ask the model (Qwen-Image-Edit/ControlNet) to render *your* line art;
  the discrepancies between what you intended and what it rendered show where your lines are
  ambiguous (the same way a compiler shows where your spec was ambiguous).
- **A/B your fundamentals**: draw the pose, then pull a DWPose/depth from a photo reference and
  compare proportions numerically.
- **Deliberate practice generator**: ask for daily prompts targeted at your weakest area from
  your learning log (hands, ¾ heads, foreshortened arms).
- **Never** ship a piece you could not have repainted. If a rung-2 variant comes back off-model
  and you cannot fix it by hand, that is the signal to drop a rung and practise the thing.

## 5. Milestones that gate production

| Milestone | Evidence | Unlocks |
| --- | --- | --- |
| M-A | 250 boxes done; 50 silhouettes | Placeholder art in prototype |
| M-B | Protagonist turnaround that survives a 180° rotation check; 200 gesture drawings | Rung 1 in production |
| M-C | Two expression sheets; 10 card portraits with human faces/hands | First shippable card art; Steam page screenshots |
| M-D | Key art v1; style LoRA v1 that reproduces *your* style | Rung 2 batch production; demo |
| M-E | Three backgrounds; event illustrations | Rung 3 recipes for enemies |
| M-F | Rigged protagonist; VFX set; adult tier (if any) | Early Access art complete |

## 6. Insurance

If by M-D the key art is not at a level you would pay for, commission a contract anime artist for
the key art and the protagonist design sheet ($1k–$5k) and keep learning on the rest. The game's
store page cannot wait for your fundamentals; the enemy roster can.

## 7. Resources list

- Drawabox (free), Proko Figure Drawing Fundamentals ($149 lifetime) and Anatomy, Marc Brunet
  ART School / YouTube (free + paid), Solo Artist Curriculum (free roadmap), New Masters Academy
  (subscription), Vilppu Academy.
- Books: Loomis (Figure Drawing; Heads and Hands), Hampton (Figure Drawing: Design and
  Invention), Morpho series, Gurney (Color and Light), Mateu-Mestre (Framed Ink), Robertson
  (How to Draw), Hogarth (Dynamic Figure Drawing).
- Anime-specific: Manga Materials, Chommang drawing, Ethan Becker, Sinix Design; Japanese "How
  to Draw" (描き方) series on hair/eyes/clothing folds; art books of your 3–4 target
  illustrators.
- Reference: Line of Action, Croquis Café, Posemaniacs, Magic Poser / Blender mannequins,
  your own photo references.
