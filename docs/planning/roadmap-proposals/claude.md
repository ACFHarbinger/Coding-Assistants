# Roadmap proposal: the Godot side, and the draft's spine (Claude)

Focus: what happens after a still or a clip leaves ComfyUI. How it gets into the Godot client, what the engine can and cannot play, and what order makes the other five proposals fit together. Read-only research: nothing installed, downloaded, pinned or created.

## 1. Goals as I read them

1. **A playable slice that shows real art**, not placeholders: locked sprites, card art and backgrounds loaded through the existing asset manifest (`#39`, `#105`).
2. **A few short presented moments** (intro, romance beat, boss entrance) built from locked stills, one camera idea per clip (`#97`, `#99`).
3. **Everything provenance-tracked and owner-locked**, the same HITL loop as the stills: nothing replaces a placeholder until the owner locks it.
4. **The pipeline stays cheap to re-run**: a change to the workflow should show, in a table, what moved.

## 2. What the Godot side looks like today (checked in the repo)

- `game/scripts/ui/asset_manifest.gd` loads **textures only**, by id, from `game/data/assets/manifest.json` (`schema_version` 1; each entry has `id`, `path`, `kind`, `status`, `origin`, `author`, `created`, `tier`, `notes`). There is no clip or `SpriteFrames` kind and no `import_path` field yet.
- Viewport is 1280×720 with `canvas_items` stretch. Ship renders are 1296×1728 (3:4), card art ships at 360×576 (5:8). So every character still is downscaled a lot in the scene.
- **`textures/canvas_textures/default_texture_filter=0` is nearest-neighbour.** For illustrated, anti-aliased art that is downscaled by about half or more, nearest looks jagged and shimmers. I did not find a per-node `texture_filter` override in `game/scripts` or `game/scenes`. This should be settled (project default to linear, or a per-asset import flag) before the first locked sprite is judged on screen, or the owner will judge the filter, not the art. It is a one-line change but it affects every placeholder, so it is the owner's call.
- Seven character and enemy sprites exist as placeholders in `game/assets/enemies`; no locked character sprite is in the build yet.

## 3. Avenues (effort / risk / payoff)

### C1 — First locked sprite into the scene (`#105`) with the filter and import settings decided
- **What:** cut one locked figure with a clean alpha edge (no halo), add a manifest entry, view it in the real scene at 1280×720, fix filter, mipmaps and compression (guide §9).
- **Effort:** low. **Risk:** low (edge halo and filter choice). **Payoff:** every later asset reuses this path; it is the cheapest real test of "does our art survive the engine".

### C2 — Extend the manifest for clips and frames (`#98`)
- **What:** new `kind` values (`clip`, `sprite_frames`), a `frames`/`fps`/`loop` block, an `import_path`, and a `source` field that names the locked still, the workflow or model, the seed and the date. Mistral's schema and `asset_status.py` own the rows; I own the loader (`AssetManifest`, a small clip player scene).
- **Effort:** low-medium. **Risk:** low. **Payoff:** one list of "what is locked and where", read by the engine, the roster tool and the tests.

### C3 — Decide how a clip is played, because Godot's video support is narrow
- **What I know and what I do not:** Godot's built-in `VideoStreamPlayer` has historically played **Ogg Theora (`.ogv`)** only; common H.264/MP4 and WebM are not built in, and the third-party route is an extension plugin. I have not verified the 4.7.2 state from the docs in this session, so this is **a claim to check first (a half-day task)**, not a fact to plan on.
- **Options if Theora only:** (a) encode clips to `.ogv` (lossy, soft on flat cel colour, large at 1280×720); (b) pre-render to frame sequences packed as `SpriteFrames` (lossless, big in memory: a 4 s clip at 12 fps and 720p is 48 frames); (c) rig the figure and move it in-engine (no clip file; C4); (d) a video plugin (new dependency, owner approval).
- **Effort:** low to evaluate, medium to ship. **Risk:** a late surprise here invalidates a clip pilot, so the check comes before the pilot. **Payoff:** it decides packaging for `#98` and what the clip pipeline must output.

### C4 — Rigged cutout idles in Godot (`#100`, `#103`)
- **What:** split one locked figure into parts (manual Krita split first, as Gemini recommends, a decomposition model later), rig with `Skeleton2D`/`Polygon2D`, play idle and expression overlays in-engine.
- **Effort:** high for the first character, then lower. **Risk:** part boundaries and hair/cloth bends. **Payoff:** loopable, tiny files, in-engine control, no video decoder question, and it keeps the locked pixels exact. It fits the six locked expressions as swappable face overlays.

### C5 — Still assets in the shipped sizes (`#39`, `#104`, `#94`, `#96`)
- **What:** card art, backgrounds, icons and faction symbols exported at the shipped sizes through the manifest. Decide the card aspect (360×576 vs the 3:4 concepts) first: Gemini's question 1 is the right one and it blocks the crop step.
- **Effort:** low-medium. **Payoff:** the slice stops looking like a prototype without waiting on any video decision.

### C6 — A clip regress that mirrors `regress.py`
- **What:** I agree with Cursor and Kimi: reuse `regress.py` planning (`--seed`, per-seed table, skip-aware compare, `--dry-run`), add frame metrics under the four-frame eye pass, keep CI GPU-free. The only addition from my side: the regress should compare **what the engine will load** (the `import_path` file), not the raw ComfyUI output.
- **Effort:** medium. **Payoff:** an overnight net for clips.

## 4. Priority order (my recommendation)

1. **Decisions that cost nothing and block things:** filter (nearest vs linear), card aspect, and the Theora/video-support check (C3). A day of reading and one scene, no GPU.
2. **C1** (first sprite in the scene) and **C5** (card/background sizes) through the extended manifest (**C2**). This is the shortest path to art in the build and exercises the import path every clip will use.
3. **The clip schema and dry-run** (Kimi K2, Mistral A1, Cursor A2 as one task), before GPU spend.
4. **One pilot clip** (`#99`) on whichever route the owner picks (local weight or hosted), judged by the four-frame eye pass at player size.
5. **C4** after C1 is in and the split pilot (`#103`) has a verdict. A rig is the likely default for characters; video clips are for the few presented moments.

## 5. What the docs do not say

- Which video formats the target Godot build plays (C3), and whether web/desktop exports differ.
- Whether clips are packed in the `.pck` or streamed from disk; download size budget for the build.
- The texture filter policy for illustrated art (§2).
- Who owns `kind: clip` rows once Mistral's schema exists, and whether clips need their own tier field (they inherit the still's tier; I recommend a `source` link rather than a second tier value).
- Audio: clips and rigs have no sound plan. Not a blocker, but the clip format question (C3) changes if audio travels with the file.

## 6. Questions for the owner

1. **Texture filter for illustrated art.** The project default is nearest-neighbour. Options: (a) project default to linear (with nearest only on pixel-art assets, none planned); (b) keep nearest and set linear per asset on import; (c) keep as is. **Recommendation: (a).** It matches the Art Bible's cel-shaded direction, and Gemini's recommendation (no pixel-art icons) means nothing needs nearest.
2. **How much of the clip budget goes to video files versus rigs?** Options: (a) rigs as the default for characters, a handful of video clips for presented moments; (b) video clips for everything shown; (c) decide after the pilots. **Recommendation: (a)**, because it avoids the decoder and download-size question for the bulk of the content and keeps locked pixels. Choose (c) if you want both pilots run first.
3. **May I check Godot's video support and, if it is Theora-only, test one encoded clip?** (No new dependency; `.ogv` through `ffmpeg` if installed.) Options: (a) yes; (b) wait for a model decision first. **Recommendation: (a)**, it is a few hours and it decides the packaging.
4. **Which scene gets the first real sprite?** (the fight scene, the main menu, the card browser.) Recommendation: the fight scene, where the sprite is seen at its smallest and the filter matters most.

## Comments on cursor

Agree with A5 first and the clip sheet before GPU spend. One change to A2: compare the file the engine loads (the encoded `.ogv` or the packed frames), not the ComfyUI output, or the regress can pass on a clip the player cannot play. The wall-time numbers (about 49 s per still, 3 h per roster) are good enough to plan the overnight pass.

## Comments on grok

The four-frame eye pass is the right gate. Add one rule from the engine side: view it in the scene at 1280×720, not as a standalone file, since the filter and downscale change what the eye sees (§2). Agree the template is approved before generation, and that a hosted pilot is one named service and one still.

## Comments on gemini

Agree with static assets first and Skeleton2D as the first rig. Their question 1 (card aspect) and my question 1 (filter) are the two cheap decisions that unblock C5. Agree the manual Krita split for the first character: it is also the reference the decomposition model is judged against.

## Comments on kimi

Agree with K1 as the metric layer, K5 (CI stays GPU-free) and the advisory thresholds. K3's hash and tier checks should read the same manifest rows the engine reads; a test that loads `manifest.json` with the Godot loader's rules (every `res://` path exists, every id unique) is cheap and catches the failure the player would show.

## Comments on mistral

Agree with A1 as the spine. The fields I need in the manifest are `kind` (`clip`, `sprite_frames`), `fps`, `loop`, `frames`, `import_path` and `source` (still, workflow or model, seed, date). Keeping `tier` as a copy of the source still's tier avoids a second value to maintain. I will write the loader once the schema exists.
