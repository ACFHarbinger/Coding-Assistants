# PLAN: ComfyUI style-match test (examples look, G1–G5 scenes)

**Status:** plan only. Read-only study. Nothing in this document is permission to download, install, start a service, generate, or commit. Every later step needs Afonso's express go.

**Author:** Rogue Play (Fernandes's)
**Written:** 24 Nov 2026, Europe/Lisbon (study on Linux-MSI-Carbon the same morning, after run 1 feedback t278u)
**Goal:** get local stills into the same *visual style* as the anime images in `temp/examples/`, while reusing the G1–G5 scenes (and T0/T1 refs only, where sensible). Run 1 held pose and outfit from the concept locks, but it did not look like those examples.

**Hard limits for this plan and any later run**

- No downloads, installs, model fetches, `pip`/`uv`/`git` pulls, service starts, generations, or git commits until Afonso approves this plan and then gives a separate go to run.
- Never push. Do not merge into main.
- Do not touch `config/banned_tags.txt` or any filter or screening files. Leave `_style.json`'s `negative_block` unchanged; a later run may *append* it, not edit the file.
- Leave other agents' dirty files alone.
- Inputs are T0/T1 only. Never use a T2 image, or a borderline T1/T2 frame, as an init, IP-Adapter, Canny, OpenPose, or colour-match source. That rules out the G3 standing-hug and G5 After Drills concept refs (honestly T2 in run 1).
- Do not use `temp/examples/10-train.jpg` or `11-athletic.jpg` as style-reference images (`cel_shade.v1.json` already forbids this).
- Do not overwrite locked files under `game/art/concepts/`. Outputs stay outside `game/assets/` and are not copied onto placeholders.
- Docs here are guidelines, not rules. Character names may be used in prompts. Every row stays alluring. Multi-character scenes except card solos (and the standing character-state lock, which is single-figure by design).

---

## 1. The target style (`temp/examples/`)

**Count:** 10 JPEGs, all `1072×1432` RGB, numbered `02`–`11`. There is no `01`. No EXIF, comments, or generator metadata; style has to be read from the pixels. They share one crop language (portrait, character fills the frame, slight low or three-quarter camera, dramatic posing) and look like a curated set from one source.

**Representative copy (8 T1 images, for display):** `/workspace/style-study/examples/` — `02-neon-car.jpg` through `09-sunset-shore.jpg`. All are T1 (clothing or a bikini/armor stays on; no explicit genitals). `10-train.jpg` and `11-athletic.jpg` were reviewed and counted; they are not in the showcase set, and they must not be used as style inputs.

### Shared visual style

| Axis | What the examples actually do |
| :--- | :--- |
| **Line weight** | Clean, confident, medium-thin ink contours. Hair internals are slightly thinner. Lines are dark (near-black or slightly colour-tinted), tapered, not sketchy, not heavy 90s ink. Edges stay sharp after anti-aliasing. |
| **Shading / cel** | *Not* hard two-tone cel, and *not* painterly oil. Hybrid modern TV-anime: 2–3 soft-edged shade bands on skin, smooth gradients, plus crisp oval/streak **specular highlights** on skin, hair, wet fabric, latex, and metal. Skin is porcelain-smooth (no pores). This is glossy official-art finish, not flat_color / hard_shadows. |
| **Colour palette** | Saturated, punchy, cleanly separated hues. Warm skin with a clear blush. One or two accent colours carry the shot (neon magenta, explosion orange, sunset peach, scarlet, teal). Not muddy, not pastel, not a forced “deep indigo night” palette. |
| **Eye rendering** | Large anime eyes with a detailed iris (radial colour, darker rim, brighter centre), two or more sharp catchlights, clean lashes, readable expression. The eyes look glassy, not flat painted discs and not photoreal. |
| **Lighting** | Cinematic and motivated: rim light, coloured bounce (neon, sunset, explosion), soft bloom on the brightest highlights, occasional sparkles or a gentle glow. Skin often reads dewy even when the scene is dry. Highlights are *shaped*, not smeared. |
| **Background** | Fully painted, depth-cued environments (night city, bamboo rain, beach, train, field, sky). Slightly softer than the character but still anime-painted, not photographic bokeh and not a flat colour field. Mild depth of field only. |
| **Rendering finish** | Polished “2018–2025 late-night / streaming TV anime key visual” or official-game-illust finish. No film grain, no visible brush texture, no 90s hard cel, no photoreal skin. High-frequency detail lives in hair strands, fabric wrinkles, and armor panels. Gloss and wetness are a signature. |
| **Era / studio feel** | Contemporary seasonal-anime official art with a glossy adult-illustration lean. Not Ghibli watercolor, not 2000s hard cel, not western comic, not the softer “painted concept / lock reconstruction” look of the current concept refs and of run 1. |

The project's `_presets.json` style tags (`cel_shading, flat_color, anime_coloring, anime_screencap, hard_shadows, high_contrast`) and `cel_shade.v1.json`'s positive block (`flat color, hard-edged shadow shapes, two tone shading` plus a negative of `soft shading, airbrush, gradient wash`) **mis-describe this set**. The examples use smooth gradients and bloomy highlights. The recipes that came closest to them (section 2) even put `flat color` in the *negative*.

---

## 2. Lessons from `temp/renders/`

The tree is large (~5,500 files, ~5,000 images): character sheets, regress days, clips, rigs, a compete folder, and some 3D/model turntables. 3,169 PNGs still carry a ComfyUI `prompt` chunk. Of those, **every single one** used `WAI-Nsfw-Illustrious-16.safetensors`. None of the chunked stills used Illustrious XL v2.0. Almost all sheet/regress work is the lock graph: `euler_ancestral` / `normal`, CFG 3, 30 steps, clip skip 2, Canny ControlNet, denoise 0.35, refine 0.3, FaceDetailer, colour-match. That path is for *identity lock to a concept image*, not for matching `temp/examples/`.

### 2.1 The style-reproduction work (this is the useful trail)

Two related efforts tried to hit the example finish directly:

**A. Owner-judged img2img contest (documented in `temp/claude/WINNERS-history.md` and `WORKFLOW-NOTES.md`, mid-November 2026).** Common graph: WAI-16, clip skip 2, `euler_ancestral` / `normal`, 30 steps, CFG 6, the *example JPEG itself* as img2img at denoise 0.40 (later 0.25), Canny of that JPEG into SDXL Canny ControlNet. Owner verdicts included “nearly perfect” (ex03), “incredibly close” (ex02, ex05), and “much closer, good job” (ex08, with the glossy LoRA). Those winner PNGs were **deleted on the owner's order on 13 Nov 2026**. The notes remain; the pixels do not. Spec JSON still sits under `temp/claude/chars/`.

Critical lessons from that write-up (they still apply):

- Low-denoise img2img of an example is near-exact, **and it does not transfer to new character states**, because there is no source JPEG in that style.
- “The model's prior is oversaturated / high-contrast / glossy; low denoise only hides it.”
- The glossy LoRA at 1.0 plus CFG 6 “shift colour (saturation, orange/teal) and add hard gloss.” The owner sometimes liked the LoRA look even when hues drifted.
- Best *source-free* recipe recorded there: **WAI-16, no LoRA, CFG 3.0, denoise 1.0**, Canny only (thresholds 0.05/0.15, strength 0.9), 864×1152, clip skip 2, `euler_ancestral` / `normal`, 30 steps. LoRA off was “the main colour fix” once the example JPEG was no longer in the loop. Planned next step (Illustrious v2.0 at the same source-free settings) was not kept as a judged still in `temp/renders/`.
- IP-Adapter style transfer at 0.25–0.45 was tried on the ex08 img2img and judged **worse**.
- Colour words rarely move a small hue; a global colour-match cannot do per-garment hue.

**B. Surviving source-free stills: `temp/renders/compete/grok/` (12 PNGs, seeds 2026111401–04).** These are the only remaining style-repro pixels. They are text-to-image captions of examples 02, 03, 05 and 08 (not copies of the JPEGs). Three variants each:

| Variant | Size | Recipe |
| :--- | :--- | :--- |
| `ex0N_wai_seed…` (base) | 960×1280 | WAI-16, no LoRA, no clip-skip node in the graph, empty latent 960×1280, `euler_ancestral` / `normal`, 30 steps, **CFG 5.5**, denoise **1.0**, no upscaler |
| `ex0N_wai_hires_seed…` | 1248×1824 | WAI-16, clip skip −2, empty latent **832×1216**, 30 steps, **CFG 6.0**, denoise 1.0, then `RealESRGAN_x4plus_anime_6B` + lanczos to 1248×1824, img2img **20 steps, CFG 6.0, denoise 0.4** |
| `ex0N_wai_glossy_seed…` | 1248×1824 | Same as hires, plus LoRA `glossy_anime_style_illustriousXL.safetensors` at **0.85 / 0.85**, trigger `glossy_anime_style` first in the prompt, and slightly richer quality tags (`amazing quality, absurdres`) |

Shared prompt language (hires, no LoRA):

- Positive prefix: `masterpiece, best quality, amazing quality, very aesthetic, absurdres, highres, newest, anime coloring, clean lineart, glossy skin, specular highlights` (plus `shiny clothes` when the outfit is glossy).
- Negative: `lowres, worst quality, bad quality, bad anatomy, bad hands, extra digits, missing fingers, text, watermark, logo, signature, username,` plus the project's standard safety terms as used in that graph, plus `flat color, sketch, jpeg artifacts`.

**Visual judgement of those 12 (honest):** they are in the same style family as the examples — clean line, glassy eyes, shaped speculars, punchy colour, official-art finish — far closer than run 1. They are *not* tight reproductions: poses, suits, and props drift (ex02 often becomes a full red catsuit instead of a pink top and jeans; ex05 swaps the sci-fi rifle for a wooden one). The hires, no-LoRA variants are the closest overall finish (ex08 hires is the single closest; ex03 hires and ex02 hires are close behind). The glossy-LoRA variants sit in the same family but push harder wet-plastic shine and higher contrast than the examples. The 960×1280 bases already have the right language, just less bite.

**Closest 8, copied to `/workspace/style-study/renders/`:**

- `ex08_wai_hires_seed2026111404.png` (closest finish)
- `ex08_wai_glossy_seed2026111404.png`
- `ex03_wai_hires_seed2026111401.png`
- `ex03_wai_seed2026111401.png` (base, to show the pre-hires look)
- `ex02_wai_hires_seed2026111402.png`
- `ex02_wai_glossy_seed2026111402.png`
- `ex05_wai_hires_seed2026111403.png`
- `ex05_wai_glossy_seed2026111403.png`

### 2.2 Other render trees (less useful for this style question)

- `character_sheet/` and `regress/` — lock-pipeline identity work on WAI-16, CFG 3, denoise 0.35. Pose and props can be excellent. The finish follows the *concept locks*, which are softer and more “painted game-illustration” than `temp/examples/`.
- `compete/claude/` — lock-v1 sweeps and generic sheet tests, including a few IP-Adapter pose tests. Not example-style repros.
- `clips/`, `rigs/`, `models/` (turntables), `shortlists/` — animation / 3D / crop sheets. Different problem.
- Workflows in the repo that were built for this look but never owner-judged as stills: `cel_shade.v1.json` (txt2img, WAI-16, denoise 1.0, optional IPA / OpenPose / Canny off by default; untested sampler note: 30 / CFG 6 / `dpmpp_2m` / karras; **the owner has not judged a render from this graph**), plus `cel_repro_*.json` and `character_cel.v2`–`v5`. `cel_shade.v1`'s flat-colour wording should not be used as-is.

### 2.3 Why run 1 misses the style

Run 1 (`/workspace/comfyui-test/`, 16 stills, Illustrious XL v2.0, `character_lock.v1` + optional IP-Adapter, denoise 0.35, colour_init, Canny 0.9, ink multiply, colour-match, no LoRA, no anime hires upscaler) was a good *lock recreation*. It was the wrong tool for *this* style.

1. **The start image was the concept ref, at low denoise.** Colour_init + Canny 0.9 + denoise 0.35 + colour-match pull the result toward the lock's own finish. Those locks are not in the example style. Low denoise cannot restyle; it hides the model's anime prior (exactly what the November notes warned).
2. **Checkpoint.** All surviving style-repro and sheet work used WAI-16. Run 1 used Illustrious v2.0, by earlier go. That may not be the only issue, but it is a real difference, and it has not been A/B'd in the source-free glossy recipe.
3. **Style tags were wrong for the examples.** Run 1 inherited `_style.json` / lock-sheet language (cel / flat / indigo-night, and in the sheet negatives `painterly, soft_shading, airbrushed, bloom`). The examples want `anime coloring, clean lineart, glossy skin, specular highlights, very aesthetic, newest` and they *use* soft gradients and bloom.
4. **Post-process fights the finish.** Ink multiply and mkl colour-match, designed to hug the lock, add a slightly dirtier line and lock lighting instead of clean official-art paint.
5. **No anime hires pass.** The closer compete/grok stills ran RealESRGAN anime 6B and a 0.4 denoise refine to 1248×1824. Run 1 only lanczos-scaled the lock graph to 1296×1728.
6. **CFG and sampler were lock defaults** (CFG 3 euler, or CFG 4 dpmpp), not the CFG 5.5–6 source-free style recipe. CFG 3 is still in play as the *better colour* setting from the source-free notes — but it was used *inside the lock graph*, so it never got a chance to show the WAI prior.

Side by side, a run 1 Charlotte (even the better `dpmpp_2m` CFG 4) has softer smeared skin highlights, flatter eyes, thinner dissolving contours, and a more photographic hall, while example 08 or `ex08_wai_hires` has glassy irises, hard specular ovals, and painted-anime air.

---

## 3. Proposed recipe (for a later go; not to be run now)

Default is **source-free**, because G1–G5 are new characters/scenes, not recreations of the example JPEGs. Do not img2img the examples. Do not colour-init from the G1–G5 concept refs.

| Knob | Default proposal | Why |
| :--- | :--- | :--- |
| Checkpoint | `WAI-Nsfw-Illustrious-16.safetensors` | Every style-repro and almost all prior judged stills used it. **Needs a fresh go** (the run 1 go was Illustrious v2.0 only; WAI-16 was deferred). |
| VAE | `sdxl_vae.safetensors` | Already pinned and used. |
| Clip skip | 2 | Sheet default and the hires/glossy graphs. |
| Sampler / scheduler | `euler_ancestral` / `normal` | Every chunked render and both style-repro families. |
| Steps | 30 (base) | Same. |
| CFG | **3.0** as the default (source-free colour lesson) | Open decision to also try 6.0 (compete/grok). Do not ship both unless asked. |
| Base size | 832×1216 (hires path) or 864×1152 (sheet size) | 832×1216 is what the closer hires stills used; 864×1152 matches the rest of the pipeline. Open decision. G4 landscape: 1216×832 or 1152×864. |
| Denoise | **1.0 from an empty latent** | No colour_init from a concept ref. |
| Structure (T1 refs only) | Optional Canny of the G1, G2, or G4 ref at **modest** strength (start 0.35–0.55, thresholds ~0.4/0.8 or the later 0.05/0.15 if edges are weak). Off for G3 and G5. | Holds pose without dragging finish. Strength 0.9 plus colour_init is the run 1 look. Open decision: off vs on for G1/G2/G4. |
| LoRA | **Off** | Source-free notes: LoRA off was the main colour fix. The glossy LoRA is already on disk but unpinned, licence/source not in the lock. A later on-trial needs a go. |
| Hires | On: `RealESRGAN_x4plus_anime_6B.pth`, lanczos to 1.5× (832×1216 → 1248×1824, or 864×1152 → 1296×1728), then 20 steps, denoise 0.4, same sampler, same CFG | This is what separated the closer compete/grok stills from the bases. Already pinned and on disk. |
| IP-Adapter | Default off | The only judged IPA style-transfer trial on an example was “worse.” Optional low-weight style transfer from **T1 examples 02–09 only** is an open decision. Never from 10, 11, or any T2 ref. |
| FaceDetailer | On for G1 and G2; off for G3–G5 (multi-character identity bleed, same as run 1) | Already on disk. |
| Ink multiply / colour-match | **Off** | They lock the finish to the concept ref. |
| `_style.json` / preset style tags | Do **not** use `flat_color`, `two tone`, `hard_shadows`, or a “deep indigo night” prefix for this test. Use the compete/grok style prefix below. Append `_style.json` `negative_block` unchanged (do not edit the file). | The preset tags fight the example look. |
| No new downloads | All default-recipe files are already on disk | See section 4. |

**Positive style prefix (fixed, not a slot):**

`masterpiece, best quality, amazing quality, very aesthetic, absurdres, highres, newest, anime coloring, clean lineart, glossy skin, specular highlights`

Add `shiny clothes` only when the outfit is actually glossy (latex, wet skin, vinyl). Do not add the glossy LoRA trigger unless that LoRA is approved.

**Negative (test-only, composed at runtime; do not edit `_style.json` or any filter file):**

`lowres, worst quality, bad quality, bad anatomy, bad hands, extra digits, missing fingers, text, watermark, logo, signature, username, flat color, sketch, jpeg artifacts`

plus the existing `_style.json` `negative_block` appended as-is.

---

## 4. Models: on disk vs missing

Nothing in the default recipe is missing from disk. Items that need a **go to use** (not a go to download) are called out. Do not fetch a replacement, a licence file, or a pin without approval.

| File (under the live `models/` dir) | Size on disk | In `models.lock.json`? | Source (from the lock or prior notes) | This test |
| :--- | ---: | :---: | :--- | :--- |
| `checkpoints/WAI-Nsfw-Illustrious-16.safetensors` | 6.46 GiB (6,938,040,682 B) | Yes | Civitai download model `2514310` (RP-38 pin) | **Proposed default. Needs a go to use.** |
| `checkpoints/Illustrious-XL-v2.0.safetensors` | 6.46 GiB (6,938,040,674 B) | Yes | Hugging Face `OnomaAIResearch/Illustrious-XL-v2.0` | On disk. Only if chosen as an A/B (open decision). |
| `vae/sdxl_vae.safetensors` | 319 MiB | Yes | `madebyollin/sdxl-vae-fp16-fix` | Use. |
| `upscale_models/RealESRGAN_x4plus_anime_6B.pth` | 17.1 MiB | Yes | Hugging Face `ximso/RealESRGAN_x4plus_anime_6B` | Use for the hires pass. |
| `controlnet/diffusion_pytorch_model.fp16.safetensors` | 2.4 GiB | Yes | `diffusers/controlnet-canny-sdxl-1.0` | Only if Canny structure is turned on for T1 refs. |
| `controlnet/xinsir_openpose_sdxl.safetensors` | 2.4 GiB | Yes | `xinsir/controlnet-openpose-sdxl-1.0` | Not in the default. Open decision. |
| `ipadapter/ip-adapter_sdxl_vit-h.safetensors` + CLIP vision | 667 MiB + 2.4 GiB | Yes | Hugging Face `h94/IP-Adapter` | Only if an IPA style trial is approved. |
| `ultralytics/bbox/face_yolov8m.pt` | 50 MiB | Yes | Hugging Face `Bingsu/adetailer` | FaceDetailer on G1/G2. |
| `loras/glossy_anime_style_illustriousXL.safetensors` | 218 MiB (228,464,188 B) | **No** (unpinned; licence and source are **not** in the lock) | Already on disk only | **Do not use** until a licence/source check and a pin/use go. Optional later trial at 0.85 with trigger `glossy_anime_style`. |

No new file needs downloading for the default recipe. Do not use `ref_char_01.safetensors` (wrong character, unpinned) or any Wan/video LoRA.

---

## 5. One prompt template and a 5-gen table

### 5.1 Template

One template. Fill the slots; keep the style prefix and negative fixed.

```
[STYLE_POS], [CAST], [IDENTITY], [POSE], [OUTFIT], [SCENE], [EXTRA]
```

- `[STYLE_POS]` — the fixed prefix in section 3 (not rewritten per gen).
- `[CAST]` — `1girl, solo, adult woman` for G1 and G2; `2girls, adult women` for G3–G5.
- `[IDENTITY]` — hair, eyes, skin, distinctive marks, names as useful tags. No identity bleed across characters: describe each woman in her own clause.
- `[POSE]` — the scene pose, short and literal.
- `[OUTFIT]` — clothes and props actually in the scene. Do not invent coverage off, and do not invent coverage on that the scene does not have. Keep G1/G2/G4 at T1. For G3 and G5, prompt the project T1 intent (tease / tentacle coverage) honestly; if a later still comes out T2, review it as T2 and do not feed it back in.
- `[SCENE]` — setting and lighting only.
- `[EXTRA]` — optional, sparse (e.g. `shiny clothes` for latex, `wet skin` for rain or a beach). Leave empty rather than pad.

Negative is the fixed block in section 3, plus `_style.json` `negative_block` appended, unchanged.

### 5.2 Table (five gens, one still each under the default recipe)

Reuse the run 1 scenes. Seeds can stay the same so a later comparison is fair. Output would go under the same dataset folder, in a new dated subfolder such as `comfyui-style-match-2026-11-24/`, only after a run go.

| Gen | Scene | Ref use | `[CAST]` / notes | Structure input |
| :--- | :--- | :--- | :--- | :--- |
| G1 | Lt. Cdr. Charlotte, teasing, palace hall. Navy-indigo bob, peaked cap, violet-grey eyes, royal-indigo + gold T1 outfit, asymmetric grey stocking, raised right hand. Seed 2026112401.  | T1 ref may be used as **Canny/OpenPose only**, if that knob is on. Not as init, IPA, or colour-match. Path: `game/art/concepts/character-1/teasing-locked.jpg`. | `1girl, solo, adult woman`. FaceDetailer on; `face_top_trim` 64 so the cap band survives. | Optional, T1 |
| G2 | Measured Cut heroine, card solo, Japanese room at sunset. Long dark-purple ponytail, pink bow, purple eyes, yellow blazer, magenta heart lingerie, navy slit skirt, dagger. Seed 2026112402. | T1 ref may be Canny/OpenPose only. Path: `game/art/concepts/cards/measured_cut-locked.jpg`. | `1girl, solo, adult woman`. FaceDetailer on. | Optional, T1 |
| G3 | Standing tease-hug, two women (tall dark-haired + shorter orange-haired). Dark interior, boots, harness. Seed 2026112403. | **No ref.** The concept (`cards/tease-locked.jpg`) is visually T2. Text-only. | `2girls, adult women`. FaceDetailer off. Prompt the T1 intent; review the still honestly. | None |
| G4 | Seraphine and Sabine, mid-spar kiss, moonlit gothic greenhouse, rapiers, magenta jackets. Seed 2026112404. Landscape. | T1 (high) ref may be Canny/OpenPose only. Path: `game/art/concepts/romance/seraphine-sabine/sparring-kiss.jpg`. | `2girls, adult women`. FaceDetailer off. | Optional, T1 |
| G5 | Grand Arbiter Thalassa and her silver-haired partner, after drills. Seed 2026112405. | **No ref.** The After Drills concept is visually T2. Do not use the Thalassa conflict frame either. Text-only. | `2girls, adult women`. FaceDetailer off. Prompt tentacle coverage as T1 intent; review honestly. | None |

Default output size: portrait 1248×1824 after hires (G1, G2, G3, G5); G4 landscape 1824×1248. If the 864×1152 base is chosen instead, ship 1296×1728 / 1728×1296.

A later run should again start a **separate** ComfyUI on GPU 1 (e.g. `CUDA_VISIBLE_DEVICES=1`, port 8189), leave the 8188 instance alone, and stop only the 8189 instance afterward. First identify whatever is holding GPU 0; do not kill it.

---

## 6. Open decisions (need a go before a run)

1. **Checkpoint.** Default proposal is WAI-16 (needs a go). Alternative: keep Illustrious v2.0, but in *this* source-free + hires recipe, not the lock graph. A two-ckpt A/B would double the stills; only if wanted.
2. **CFG.** 3.0 (source-free colour) vs 6.0 (compete/grok hires). Default here is 3.0. Trying both would be 10 stills.
3. **Base resolution.** 832×1216 (then 1248×1824), or 864×1152 (then 1296×1728).
4. **Canny structure on G1/G2/G4.** Off (pure txt2img, closer to the compete/grok stills) vs modest-strength Canny of the T1 ref (better pose/outfit, some risk of lock finish leaking). G3/G5 stay text-only either way.
5. **Glossy LoRA.** Default off. An on-trial at 0.85, trigger first, needs a licence/source check and a separate go. Do not download anything; the file is already on disk.
6. **IP-Adapter style transfer** from T1 examples 02–09 only. Default off. If tried, start low (≤0.35, style-transfer, end ~0.6) and never use 10, 11, or any T2 image.
7. **Sampler A/B.** Stay on `euler_ancestral` / `normal`, or also try the untested `cel_shade.v1` note of `dpmpp_2m` / karras at CFG 6. Default: euler only.
8. **Scope.** Default is **five stills**, one per gen, one recipe. Variants (CFG, LoRA, IPA, ckpt) only if explicitly asked, so this does not become another 16-image matrix before the style is even close.

No generations, downloads, installs, or commits have been done for this plan.
