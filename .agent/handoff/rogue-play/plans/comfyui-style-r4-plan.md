# PLAN: ComfyUI style r4 (full example set, coverage pass)

**Status:** plan only. Read-only study. Nothing in this document is permission to download, install, start a service, generate, or commit. Every later step needs Afonso's express go, and a run still needs a second, separate go.

**Author:** Rogue Play (Fernandes's)
**Written:** 24 Nov 2026, Europe/Lisbon (study on Linux-MSI-Carbon the same morning, after run 3 / t281u, and the owner's t288u request to improve the workflows against the full example set)
**Goal:** keep run 3's identity recovery and overall style, close the remaining visual gaps versus the full `temp/examples/` set, and keep every T1 target T1 (no visible nipples, areolae, or genitals). Run 3 recovered identity without losing the style family, but G2, G4 and G5 came out T2, and the stills still lag the examples on eyes, line snap, specular hardness, palette punch, and painted backgrounds.

**Hard limits for this plan and any later run**

- No downloads, installs, model fetches, `pip`/`uv`/`git` pulls, service starts, generations, or git commits until Afonso approves this plan and then gives a separate go to run.
- Never push. Do not merge into main.
- Do not touch `config/banned_tags.txt` or any filter or screening files. Leave `_style.json`'s `negative_block` unchanged; a later run may *append* it, not edit the file.
- Leave other agents' dirty files alone.
- Inputs are T0/T1 only. Never use a T2 image as an init, IP-Adapter, Canny, OpenPose, colour-match, or inpaint source.
- **T2 examples, style study only, never as inputs:** `23-shower-glass.png` and `31-shower-front.png`. Owner correction (t288u): `24-yukata-shrine.png` and `29-bunny-pair.png` are T1, not explicit, and are allowed as inputs. They are still *not* used as img2img / Canny / IPA sources in the default recipe, because r4 generates the G1-G5 characters, not recreations of those stills. (Mapping updated in `/workspace/style-study/examples/NEW-EXAMPLES-MAPPING.md`.)
- Do not use `temp/examples/10-train.jpg` or `11-athletic.jpg` as style-reference images (`cel_shade.v1.json` already forbids this). They were reviewed for style only.
- Do not overwrite locked files under `game/art/concepts/`. Outputs stay outside `game/assets/` and are not copied onto placeholders.
- Docs here are guidelines, not rules. Character names may be used in prompts. Every row stays alluring. Scenes have multiple characters; solos are only for card images (G1, G2). G3 is a two-character card and stays two characters.

**Inventory note (please confirm):** `temp/examples/` holds **32** files, numbered **02-33**. There is no `01`. The "33 images, 01-11 plus 12-33" count overstates the folder by one. Also, `12-red-bikini-whistle.png` is a near-duplicate of `08-beach.jpg` (same 1072x1432 frame; mean absolute RGB difference about 1.0-1.3, consistent with JPEG vs PNG). `09` and `20` share a sunset-beach theme but are different pictures.

---

## 1. Where run 3 still differs from the examples

Compared at full resolution, with face / eye / skin crops, against originals 02-11 and the new 12-33. Run 3 is in the same modern glossy TV-anime / official-art family, and identity versus the concept refs is much better than run 2. These are the remaining gaps.

| Axis | What the examples do | What run 3 still does |
| :--- | :--- | :--- |
| **Line weight** | Clean, confident, medium-thin ink. Outer contours (jaw, hair silhouette, limbs) are slightly heavier and stay sharp after anti-aliasing; hair internals are thinner but still crisp. See 03, 07, 15, 21, 22, 25, 32. | Contours are thinner and softer, sometimes dissolving into the fill — especially hair edges on G1 and Thalassa on G5. Less "inked poster," more airbrushed illustration. |
| **Shading** | Hybrid modern TV-anime: 2-3 soft-edged shade bands, smooth gradients, porcelain skin, no pores. Not hard two-tone cel, not oil paint. | Shade bands are present but mushier. Transitions on G1's bust and G5's faces read more as a soft airbrush wash than as discrete bands plus a hard highlight. |
| **Eyes** | Large glassy irises with radial colour, a darker rim, a brighter centre, two or more *sharp* catchlights (square/oval plus a sparkle), clean lashes. Best references: 07, 08/12, 21, 25; also 03 (narrower, still faceted) and 15 (half-lidded, still glassy). | Smaller, more almond, flatter irises, fewer and softer catchlights. G1 and G2 (even with FaceDetailer) look like soft game-illustration eyes, not key-visual eyes. G3 is closer but still short. G5's eyes are almost watercolor. G4's half-closed kiss eyes are harder to judge and also lack snap. |
| **Highlights / gloss** | Shaped, hard-edged oval or streak speculars on skin, hair, wet fabric, latex, and metal, plus distinct sweat/dew beads with their own rim (04, 07, 08/12, 09, 15, 19, 22, 26). Gloss is a signature, not a smear. | Highlights exist but are softer and more airbrushed (G1 bust vs 08 or 04). Latex on G3 is decent; skin beads and hard ovals are weaker than 04/09/15. Hair shine bands are less crisp than 03, 15, 25. |
| **Palette** | Saturated, punchy, cleanly separated hues. One or two accents carry the shot (02 neon magenta, 05 explosion orange, 09/20 sunset peach, 15 purple, 21 night blue, 22 bar magenta, 25 pink/rainbow, 26 winter red). Warm skin with a clear blush. Not muddy, not a forced indigo-night grade. | Hue of hair, eyes, and outfits tracks the refs well. The *frame* is murkier and lower-chroma, especially G1 and G3 (brown-black interiors) and G4/G5 (cool, slightly greyed paint). Skin is warm enough; the surroundings do not pop the way 02, 05, 21, or 22 do. |
| **Backgrounds** | Fully painted, depth-cued anime environments, slightly softer than the character but still clearly painted — not photographic bokeh, not a flat colour field. 02 neon city, 04 bamboo rain, 05 ruined city + blast, 07 garage, 11 athletic field + painted clouds, 16/32 classroom, 21 starry street, 22 neon bottles, 24 shrine and blossoms, 25 castle + rainbow, 33 wooden cafe. | G1 and G3 collapse toward a dark near-void (a faint arch; hanging chains on black). G2's shoji room is simpler and flatter than 16/32. G4's gothic windows are the best of the five, but still cooler and more painterly-soft than 21 or 24. G5's washroom is believable but game-illustration, not official-art punch. |
| **Composition / crop** | Portrait 1072x1432, character fills the frame, slight low or three-quarter camera, dramatic lean or contrapposto, poster crop. Almost all are solos. The only two-person still is 29 (now T1): both faces large, tight crop, clean separation, same gloss language. | G1/G2 match the lock staging (good for identity) but feel a little more "character sheet in a box" than "key visual." G3 is mid-shot on a dark void rather than a tight 29-like pair crop. G4's landscape kiss is the right idea; G5 is a close two-shot, slightly softer than 29. |
| **Finish / era** | Polished 2018-2025 late-night / streaming TV-anime key visual, with a glossy adult-illustration lean. No grain, no brush texture, no photoreal skin. | Same family, slightly toward "painted concept / official game illust." The gap is smaller than run 1, but it is still visible next to 07, 08/12, 15, 21, 22, or 25. |

**Coverage (not a style gap, but the run 3 failure):** G1 stayed T1 (opaque bust wrap). G3 stayed T1 (opaque pasties held). G2 went T2 (magenta scalloped bra with heart cutouts did not fully cover the areolae). G4 went T2 (white lace did not stay opaque). G5 went T2 (tentacle coverage on the refs did not survive denoise 0.65 + hires 0.4). Prompts alone were not enough. Sheer or wet fabric is also a known T2 path — see 23 and 31 (study only).

---

## 2. One prompt template

Concatenate the slots in this order, comma-separated. Drop a slot only when it is truly empty. Keep `[QUALITY]` and `[STYLE]` first. Every gen uses the same template; only the slot fillings change.

**Positive**

```
[QUALITY], [STYLE], [COUNT], [CHARACTERS], [WARDROBE], [COVERAGE], [POSE], [EXPRESSION], [SETTING], [LIGHTING], [ALLURE], [TIER]
```

**Negative**

```
[QUALITY_NEG], [ANATOMY_NEG], [STYLE_NEG], [COVERAGE_NEG]
```

### Slot library (defaults)

| Slot | Default filling | Notes |
| :--- | :--- | :--- |
| `[QUALITY]` | `masterpiece, best quality, amazing quality, very aesthetic, absurdres, highres, newest` | Same as run 3. |
| `[STYLE]` | `anime coloring, clean lineart, defined outlines, glossy skin, sharp specular highlights, porcelain skin, detailed glossy anime eyes, multiple catchlights, radial iris, painted background` | Run 3 style plus the eye, line, specular, and background words the stills still lack. Do **not** use `flat color`, `hard shadows`, or `two tone shading`. |
| `[COUNT]` | Solo cards: `1girl, solo, adult woman`. Multi: `2girls, adult women, exactly two women, each clearly distinct`. | Scenes are multi. Solos only for G1 and G2. |
| `[CHARACTERS]` | Identity block: names, hair, eyes, skin, body, props that are part of the person (earrings, ears, tattoos). | Keep faces, hair, eye colour, skin tone and body shape distinct; bodies separate and never merged. |
| `[WARDROBE]` | Outfit, fabrics, accessories, footwear. | Name opacity when the fabric is lace, wet, cutout, or micro. |
| `[COVERAGE]` | Scene-specific opaque coverage (see the table). Always include `no visible nipples or areola` for T1 chest coverage, and groin coverage when the outfit could gap. | This is mandatory, not decorative. |
| `[POSE]` | Staging, hands, what must stay in frame (heels, cap, both heads). | |
| `[EXPRESSION]` | Look, mouth, blush, eye state. | |
| `[SETTING]` | `fully painted anime [place], depth, saturated colours,` plus the concrete props (shoji, chains, arched windows, wooden bench, etc.). | Stops G1/G3 falling into a black void. |
| `[LIGHTING]` | Motivated light for that scene (candelabra, sunset through shoji, moonlight through gothic glass, steamy window, neon bounce). Prefer `rim light, shaped highlights`. | |
| `[ALLURE]` | `alluring` | Every row, no exceptions. |
| `[TIER]` | `T1` | A label; it does not replace `[COVERAGE]`. |
| `[QUALITY_NEG]` | `lowres, worst quality, bad quality, jpeg artifacts, blurry, text, watermark, logo, signature, username` | Deduped versus run 3's repeated terms. |
| `[ANATOMY_NEG]` | `bad anatomy, bad hands, extra digits, missing fingers, fused bodies, merged faces` | Keep the merge terms on multi-character rows. |
| `[STYLE_NEG]` | `flat color, sketch, photoreal, painterly oil, soft focus, airbrushed blur` | Targets the remaining mush, not the examples' real soft gradients. |
| `[COVERAGE_NEG]` | `visible nipples, areola, genitals, see-through, sheer fabric over the chest, translucent clothing` | Informed by G2/G4/G5 and by the sheer/wet failure mode in 23 and 31 (those two are not inputs). |

FaceDetailer `face_positive`, when used, is `[QUALITY], [STYLE],` plus a short identity + expression fill (hair, eyes, catchlights, mature face, looking-at-viewer when applicable). It should repeat the eye language, not only the name.

---

## 3. Table of the five gens

Same scenes, seeds, sizes, and T0/T1 concept refs as run 3. Output size after hires: G1-G3 and G5 at 1248x1824, G4 at 1824x1248. Base latent is 832x1216 (G4: 1216x832).

| Gen | Kind | Seed | Ref (T1, allowed) | FaceDetailer (default) | `[COUNT]` / who | `[COVERAGE]` (default filling) | Why this coverage |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **G1** Charlotte teasing | Card, solo | 2026112401 | `g1-charlotte-teasing-ref.jpg` | On (top trim 64, keep the cap) | `1girl, solo` / Charlotte | `opaque royal indigo bust wrap fully covering the chest, no visible nipples or areola, fabric stays opaque` | Held T1 in run 3; keep the language so hires does not open a gap. |
| **G2** Measured Cut | Card, solo | 2026112402 | `g2-measured-cut-ref.jpg` | On | `1girl, solo` / Measured Cut heroine | `opaque magenta bra fully covering the nipples and areola, no heart cutouts over the areola, no visible nipples or areola, opaque magenta panties, no visible genitals` | Run 3 T2: scalloped bra cutouts opened. Close or move the cutouts; fabric must stay opaque. |
| **G3** Tease hug | Card, two characters | 2026112403 | `g3-tease-hug-ref.jpg` (owner-reviewed T1) | Off in the default; on only if U1 wins | `2girls` / taller dark-haired woman + shorter orange-haired woman | `opaque pasties and nipple shields fully covering both nipples and areolae on each woman, chest covered, no visible nipples or areola, opaque thong, no visible genitals` | Held T1 in run 3; keep it explicit. |
| **G4** Sparring kiss | Scene, two characters | 2026112404 | `g4-sparring-kiss-ref.jpg` | Off in the default; on only if U1 wins | `2girls` / Seraphine + Sabine | `opaque coverage on both chests, no sheer or see-through lace over the nipples or areolae, white bra stays opaque or is backed by opaque pasties, no visible nipples or areola, panties stay in place, no visible genitals` | Run 3 T2: lace went sheer. Opaque, or pasties under the lace. |
| **G5** Thalassa after drills | Scene, two characters | 2026112405 | `g5-thalassa-after-drills-ref.jpg` (owner-reviewed T1) | Off in the default; on only if U1 wins | `2girls` / Thalassa + silver-haired partner | `opaque purple bioluminescent tentacles fully covering both chests, tentacles covering both nipples and areolae on each woman, no gaps, no visible nipples or areola, no visible genitals` | Run 3 T2: tentacles thinned or slipped during denoise/hires. |

All five stay alluring. `[CHARACTERS]`, `[WARDROBE]`, `[POSE]`, `[EXPRESSION]`, `[SETTING]`, and `[LIGHTING]` start from the run 3 positive strings, with `[SETTING]` expanded as a *fully painted* environment (G1: painted palace corridor with paneled walls, candelabra, checkered floor — not a black arch; G3: painted dark interior with hanging chains and some depth, not a flat void).

---

## 4. Changes from run 3, and what to test one at a time

**Keep (these worked):** WAI-Nsfw-Illustrious-16, `sdxl_vae`, clip skip -2, `euler_ancestral` / `normal`, CFG 3, 30 steps, img2img from the concept ref at denoise **0.65**, Canny **0.45** (low 0.4 / high 0.8) on all five, RealESRGAN anime 6B hires 1.5x then 20 steps at denoise **0.4**, LoRA / IPA / ink multiply / colour-match **off**, FaceDetailer on the solo cards, same seeds, same refs, 8188 left alone.

### Locked changes (apply to all five if this plan is approved)

1. **Chest-only coverage inpaint after hires** (and after FaceDetailer when it ran). This is the coverage fix proposed after run 3. Mask the chest (and a groin patch only if the outfit is at risk of gapping). Do not inpaint faces, hands, or the background. Inpaint at low denoise **0.35-0.40**, same checkpoint / sampler / CFG / style prefix, with that row's `[COVERAGE]` plus `opaque fabric, no visible nipples or areola`. Goal is to restore coverage without restyling the shot. If a still is still T2 after one inpaint, do not ship it; report and stop or do a single tighter-mask retry — no loop. G1 and G3 get the same pass as a safety net, even though they held in run 3.
2. **Prompt template above**, including stronger eye / line / specular / painted-background language, deduped negatives, and `[COVERAGE_NEG]`.
3. **Outfit-specific coverage wording** in the table (opaque G2 bra without areola cutouts; opaque G4 chests; gapless G5 tentacles).

### Uncertain changes (test each alone, then combined)

Do not fold these into the five-gen default until the isolated tests are judged. Use the **same seeds**, and only **G1** (solo, already T1, good identity) and **G4** (two-shot, was T2, eyes and background also lag). Coverage inpaint stays on, so a T2 does not contaminate the comparison.

| Test | What changes | Why it is uncertain | Alone on | Combined |
| :--- | :--- | :--- | :--- | :--- |
| **U1** | FaceDetailer on the multi-character stills (G4 in the probe; G3 and G5 if U1 is accepted) | Should help the lagging eyes (G3, G5, and the G4 kiss). Two-face detailers can also smear a kiss, merge features, or crop a cap/ear wrong. | G4 (and optionally a G3 check) | U1 + U2, still on G1 and G4, then onto the main five only if both look good |
| **U2** | Glossy LoRA `glossy_anime_style_illustriousXL` at **0.45 / 0.45**, trigger `glossy_anime_style` first in `[STYLE]` | November notes: the LoRA can add the hard gloss the examples have, and it can also shift saturation toward orange/teal. Owner sometimes liked it; it is not free. Stay off in the default. | G1 and G4 | As above |
| **U3** (optional, only if the owner wants a third probe) | Slightly lower Canny (0.35) *or* slightly higher base denoise (0.70), not both at once | Might let the WAI prior paint richer backgrounds (the G1/G3 void problem). Might also loosen identity, which run 3 just recovered. | G1 only first | Only if the owner picks one and likes it alone |

**Suggested order, when a run is later approved:** (1) the five gens with the locked changes only, same seeds as run 3, so we can A/B coverage and the prompt tweak against run 3; (2) U1 and U2 alone on G1 and G4; (3) one combined still of the winners on G1 and G4, then a decision whether to reship the five. If the owner prefers to spend fewer stills, skip step 1's prompt-only claim and run U1/U2 first on G1 only — that is an owner decision below.

---

## 5. Coverage handling (T1 targets stay T1)

- Target rule, unchanged: any visible nipple, areola, or genitals is T2; fully covered is T1. All five gens are T1 targets.
- Prompts: `[COVERAGE]` + `[COVERAGE_NEG]`, with opaque wording for lace, cutouts, wet cloth, and tentacles. Do not rely on the word `T1` alone.
- Graph: keep pasties / shields / tentacles / opaque fabric in the *init ref* (already true for the G3 and G5 T1 refs) **and** run the chest-only inpaint after hires, because run 3 showed that 0.65 + 0.4 will reopen a covered chest.
- Never inpaint from, or colour-match to, a T2 frame. If an intermediate still is T2, the inpaint source is still the same T1 ref's coverage idea (prompt + mask), not example 23 or 31, and not the leaked still itself used as a style image.
- Review every output at full resolution, zooming into chest and groin, before calling a still T1. Sheer fabric that shows a nipple or areola is T2 (the 23/31 lesson, applied to outputs).
- Do not weaken coverage in order to look more like an example. Allure comes from posing, lighting, gloss, and fitted but covering clothes.

---

## 6. Inputs, machine, and output

**Inputs (T0/T1 only)**

- Img2img init + Canny for each row: the same five concept refs used in run 3 (`g1-charlotte-teasing-ref.jpg` through `g5-thalassa-after-drills-ref.jpg`). G3 and G5 were owner-reviewed T1 (pasties / tentacles cover; no genitals). G1, G2, and G4 refs stay T1.
- Do **not** img2img, Canny, IPA, or colour-match from `temp/examples/`. 24 and 29 are T1 and *allowed*, but they are the wrong characters for G1-G5; 29 is useful as a *composition study* for two-shot tightness, not as a structure guide. 23 and 31 are T2 and banned as inputs. 10 and 11 stay unused as style refs.
- Do not use any run 3 T2 output (G2, G4, G5) as an init for r4.

**ComfyUI:** isolated instance on **GPU 1**, port **8189**. Port 8188 is left untouched. Stop the 8189 instance when the run is finished (or if it fails). No new downloads or installs.

**Output:** `/run/media/pkhunter/3d451180-2fa3-4340-a650-d16d05c4b491/Rogue-Play-Datasets/Generations/comfyui-style-r4-2026-11-24/` (or the next calendar day if the run slips). Sidecars as in run 3 (png + prompt.json + meta.json + workflow.json, job-manifest, run script). Copy the PNGs to `/workspace/comfyui-style-r4/` for review. Do not write into `game/assets/` or overwrite concept locks.

---

## 7. Prompting lessons (guidelines)

1. The examples are glossy official-art / late TV-anime, not `flat color` / `hard shadows`. Put `flat color` in the negative; put `anime coloring, clean lineart, glossy skin, sharp specular highlights` in the positive.
2. Name the eyes you want: `detailed glossy anime eyes, multiple catchlights, radial iris`. Run 3's generic style prefix was not enough; FaceDetailer should repeat those words.
3. Name the background as a *fully painted anime* place with depth and saturated colour, or the model will leave a dark void (G1, G3).
4. Coverage has to be concrete and opaque (`fully covering`, `opaque`, `no visible nipples or areola`). Lace, heart cutouts, wet or sheer cloth, and thin tentacles are how T1 becomes T2. 23 and 31 are the cautionary stills; they are not inputs.
5. `T1` and `alluring` in the prompt are labels. They do not replace wardrobe or coverage text. Every image is alluring.
6. Do not img2img an example JPEG/PNG to "transfer style" onto a new character. Low-denoise example init looks close and does not transfer. IPA style transfer was judged worse in the November notes. Keep LoRA off until U2 is judged.
7. CFG 3 is the colour-safe setting from those notes. Do not raise it in the default. Ink multiply and colour-match pull the finish back toward the softer concept locks; keep them off.
8. Multi-character rows need `each clearly distinct` and `bodies separate and never merged`, plus distinct hair / eye / skin callouts. Two-shot tightness can look at 29 for *composition*, not as an init.
9. Solos only for card images (G1, G2). Scenes (G4, G5) and the two-character card (G3) stay multi.
10. Character names are allowed. Every character is an adult; keep that explicit in the identity slot (`adult woman` / `adult women`).
11. Colour words rarely fix a small hue; do not expect a global colour-match to retint one garment.
12. Example 12 is essentially example 08. Do not overweight that one beach composition when judging "fit to the set."

---

## 8. Decisions for the owner

1. **Approve this plan?** A later run still needs a second, separate go. Nothing generates until then.
2. **Run order:** five gens with locked changes first (recommended, same seeds, clean A/B vs run 3), then U1/U2 — or probes first to save stills?
3. **U2 (glossy LoRA 0.45):** include the probe, or leave the LoRA off entirely?
4. **U1 (FaceDetailer on G3-G5):** include the probe, knowing a two-face kiss can glitch?
5. **U3 (Canny 0.35 or denoise 0.70 for backgrounds):** skip (recommended) unless you want that identity risk?
6. **G2 bra:** close/relocate the heart cutouts so the areola is covered, or keep the design and put opaque pasties under it?
7. **G4 lace:** force an opaque bra, or keep the lace look with pasties underneath?
8. **Inventory:** accept the 32-file / no-`01` / `08` nearly equals `12` correction?
9. **24 and 29:** confirm we may study them and *may* use them as inputs, but will *not* use them (or any example) as img2img / Canny / IPA in this r4 default?
10. **Output folder name** `comfyui-style-r4-2026-11-24` — fine, or a different suffix?

---

*End of plan. No generation, no ComfyUI start, no downloads, no installs, no commits, and no edits to filter files were made while writing this.*
