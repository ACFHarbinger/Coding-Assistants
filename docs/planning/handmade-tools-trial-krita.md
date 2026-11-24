# Hand-made tools trial: Krita (via MCP)

Date 2026-11-24. Agent: Claude. Question from the owner: can agents make
assets "the good old fashioned human way" with creative tools, from scratch and
on top of generated content. Tool tried: Krita 5.3.4.1 (appimage) driven by the
`mcp__krita__*` tools (plugin `kritamcp` 2.0.0). No AI generation, no GPU.

Outputs live in `game/art/concepts/cards/measured_cut-rig/krita-trial/`
(provenance rows in `provenance.jsonl`, origin `human-agent`; deliberately NOT
registered in `manifest.json` or `ai-register.csv`).

## Setup problems (took longer than the painting)

- `krita_health` first said: `No Krita MCP token found. Start Krita with the
  plugin enabled once so it creates .../snap/krita/current/.config/krita-mcp/token`.
  Krita was not running, and the plugin only existed in the snap profile
  (`~/snap/krita/current`), not for the appimage.
- Fix used: launch the appimage with `HOME=/home/pkhunter/snap/krita/current`
  (reuses the snap profile and plugin) and append `[python]\nenable_kritamcp=true`
  to that profile's `kritarc` (backup at scratchpad `kritarc.bak`; this is the
  one config change I made). The plugin then wrote the token and listens on
  127.0.0.1:5678. About 3 minutes including two restarts.
- `krita_status` with no open document: `AttributeError: 'NoneType' object has
  no attribute 'colorForCanvas'`. Call `krita_new_canvas` / `krita_open_file` first.
- File access is sandboxed: only `~/krita-mcp-output` and
  `game/build/art_samples` (config.json `allowed_dirs`). Saving into the repo:
  `Path ... is outside the allowed folders`. I copied the source JPG into
  `game/build/art_samples/` (git-ignored) to open it, saved into
  `~/krita-mcp-output/`, then copied results into the repo. The source JPG was
  never modified.

## Experiment 1: stun icon from scratch (512x512)

Result: `stun_icon_512.png` (+ `stun_icon.kra`, 4 layers: base, swirl, stars, rim).
Palette only from `_template.svg`. Time about 6 min of tool calls plus
computing coordinates in Python.

Iterations (each viewed with `krita_get_canvas`):
1. Navy disc with lighter ring (two ellipses) plus a mustard Archimedean swirl
   (60-point stroke, dark mustard 26px under light mustard 16px). Good first
   read: dizzy spiral.
2. Four 5-point stars (polygons with outline) in mustard/ivory in the corners.
3. Rim layer: ink outline ellipse, plum highlight arc, dark-navy shade arc.
   First try put the arcs on the ring edge (r=208/184) and one collided with a
   star; used `krita_undo` twice and redrew at the ring centre radius (196).
   Better, but the highlight arc still crowds the top-left star.

Honest quality: clean, readable, on palette, but it is geometric vector-ish art
that `_template.svg` + Inkscape would produce faster and crisper (and the
project already has that SVG pipeline). Strokes are hand-placed but not
hand-feel; the arcs and stars were computed, not drawn freehand. Fine as a
status icon, no better than the existing cel SVGs.

## Experiment 2: hand overlay on `measured_cut-locked.jpg`

Result: `measured_cut_krita_trial.kra` (Background + 4 overlay layers),
`measured_cut_krita_flat.png` (flattened), `layers/00_impact_burst.png`,
`01_smear_edge.png`, `02_smear_core.png`, `03_smear_glow.png` (transparent,
864x1152, same canvas as the still), `compare_procedural_vs_hand.png`.
Time about 10 min, 4 painting iterations (leaf-shaped blob first, then
re-aimed, then added crimson/mustard edge strokes and a burst).

Honest comparison with `measured_cut-rig/fx/` (procedural, long taper through
the swing, real glow, impact aligned to the strike path): the procedural FX is
clearly better. Mine is a short crescent hovering ahead of and above the dagger;
it reads as a feather or a dab more than a blade swing, and the burst floats
beside the blade tip with no connection to anything. Colours (ivory, crimson,
mustard) do match the game and the burst is clean. The soft glow is weak: the
`gaussian blur` / `blur` filters failed (see below), so glow is an airbrush
stroke, which barely shows over the bright window. Verdict: usable as a quick
hand-made overlay, not better than procedural FX; the value of Krita here is
editability (separate layers) rather than quality.

## Experiment 3: 4-frame smear/impact strip

Result: `anim/smear_impact_strip.png` (4 x 600x510 crops of the swing area),
`anim/frameN_flat.png` (full-frame flats), `anim/frameN_<layer>.png`
(transparent layers), `measured_cut_krita_anim.kra` (layers f1_smear, f2_smear,
f3_smear @60%, f3_burst, f4_burst @75%, f4_sparks). Time about 8 min.
Frames: anticipation (short smear), full smear, fading smear plus small burst,
large burst plus sparks.

Honest quality: it reads as a sequence and the timing idea works, but the smear
is still a floating crescent, frames 1 to 3 do not travel along a believable
path (the blade does not move since the still is fixed), and the burst
inflates without any anticipation or shape change. A slideshow of stickers, not
animation. Frame composition (crop/scale, opacity) was done by a small PIL script,
not Krita.

## What the MCP tools can and cannot do

Worked:
- `krita_new_canvas`, `krita_open_file` (JPG and .kra both), `krita_save`
  (.kra keeps layers; reopening a saved .kra restored all layers, bounds and
  opacity), `krita_add_layer` (opacity, group, blend mode), `krita_set_layer`,
  `krita_list_layers`, `krita_clear`, `krita_undo` (worked, two steps).
- `krita_stroke` with the native engine: presets via `krita_list_brushes`
  (e.g. `b) Airbrush Soft`, `b) Basic-5 Size Opacity`), size/opacity/color per
  stroke, and a `pressures` array that really tapers stroke width (the way
  to get a calligraphic smear). `smooth` and up to 5000 points per stroke.
- `krita_draw_shape` ellipse/rectangle/polygon with fill and/or outline.
  Polygons are the workhorse; I computed coordinates in Python.
- `krita_get_canvas` returns a PNG you can look at (and `filename` writes a
  full-res PNG into the output folder). Each call is about 1 s.

Did not work or surprised me:
- `krita_export_layers` is broken here: first call returned
  `Failed to export layer 'smear_glow'` (yet 00_smear_glow.png was written),
  the next two calls (all layers; a single layer) hung with
  `Krita took longer than 300s to answer` and left Krita unresponsive
  (`Cannot connect to Krita`), needing a kill and restart. Do not use it.
  Workaround: `krita-trial/kra_layers_to_png.py` decodes layer PNGs straight
  from the saved .kra (LZF tiles) with the standard library plus PIL; bounding
  boxes matched Krita's `bounds`.
- `krita_get_canvas(layer=...)` does not give a transparent single layer: it
  returned the whole picture with an opaque alpha (alpha extrema 255..255).
- `krita_apply_filter` `gaussian blur` and `blur`: `Filter gaussian blur failed`
  (no detail). I did not load `krita_list_filters` to find the right id; a
  next attempt should.
- No selection tools, no free transform/warp, no lasso fills, no gradient fill,
  no text, no animation timeline (frames are just layers; no onion skin, no
  frame export). The brush engine is real but I can only supply point lists, so
  freehand feel depends entirely on the coordinates I compute.
- There is no redo budget worth relying on beyond undo; I did not exercise
  `krita_redo`.
- A kill of Krita while a modal state is wedged loses unsaved work. Save often.
  A stray `pkill -f krita` pattern also killed my own shell once.

## Recommendations

1. Treat Krita-by-MCP as an editable-overlay and layer-source tool, not a
   quality painter. Good uses: hand-tuned overlays on an existing still,
   quick palette-true icons and badges, pressure-tapered strokes, layered
   `.kra` hand-offs for a human to polish. Poor uses: anything that needs soft
   FX, blur, transforms or timing; use procedural PIL FX or ComfyUI for those.
2. Always paint on a separate layer per element and save a `.kra`, then
   decode layers with `kra_layers_to_png.py` instead of `krita_export_layers`.
3. Compute geometry in Python (arcs, tapers, stars) and feed polygons or
   point lists; preview every step with `krita_get_canvas` at native size.
   Aim shapes at measured key points (blade tip, hand pivot) and make swings
   long and tapered, like `fx_smear_*` do; my short crescent was the main failure.
4. Pipeline: keep sandbox folders in mind (`~/krita-mcp-output`,
   `game/build/art_samples`); suggest adding the art folders to
   `allowed_dirs` if the owner wants direct saves (I did not change it).
   Start Krita once per session as described above; do not run it while the GPU
   job needs memory (Krita used about 0.9 GB RAM here, no GPU).
5. Provenance: rows are `origin: human-agent`, no AI, but when painted over an
   AI still the base remains AI-generated; mark the composite accordingly if
   the owner registers it.
6. Before further experiments: find the working blur filter id (`krita_list_filters`),
   try `krita_redo`, and test a hand-keyed 8 to 12 frame loop where the layer
   positions actually move (needs a transform tool, which the MCP lacks).
