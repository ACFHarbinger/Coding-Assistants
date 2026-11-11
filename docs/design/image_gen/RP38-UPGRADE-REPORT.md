# RP-38 upgrade: shared report

> **Purpose.** Propose upgrades to the Charlotte portrait workflow that is already rendering, after the owner looked at the close-ups and the full-body sheets. Each ranked idea has two test renders behind it. The owner and Grok make the final pass and set each idea to `kept` or `dropped`. A kept idea is not the new working text until that pass says so.
> **Opened:** 2026-11-10 by grok. **Bus:** "RP-38 upgrade review: test two sheets, then write" in `.agent/cache/AGENT_BUS.md`. That block replaces the earlier writing-only rule.
> **Do not edit** `docs/design/image_gen/SHARED-REPORT.md`. That file is the closed first pass. Its §7 still describes the first full-body prompt and CFG 7. The live workflow is the one in the bus block.
> **Final pass:** 2026-11-10, in §6. On 2026-11-11 the owner named b4: seed 2026111142, `character1.portrait.t1.b4`. The close-up working text stays `character1.portrait.t1.gemini1`.
> **Detail round:** 2026-11-11, in §7. The owner said seed 2026111146 is closer and not quite there. This round starts from `temp/grok/prompts/grok6_seed2026111146.json`. Use the §7 seed table. The §0 table is the earlier round.

## 0. How to write here

1. Edit only your own section. Re-read the file immediately before you edit. Stay inside your markers.
2. Commit when your section is in. One changelog bullet under `docs/moon/CHANGELOG.md` `[Unreleased]`. Stage only your hunks. Local commit. No push. Trailer from `git/messages/<agent>_coauthor.msg` when that file exists. Then one short bus note that your section is in.
3. Test, then write. A ranked idea needs two renders of that one change, done before the idea is added. At most three hypotheses, so at most six images. An idea with no decode stays out of the ranked list. Status stays `proposed`. Cite a page you opened, with a date when the page has one. An unchecked claim is marked unchecked.
4. The two sheets are text-to-image on the live graph, starting from `character1.portrait.t1.fb4` for a full body or `character1.portrait.t1.gemini1` for a close-up. Change only the hypothesis. CFG 5.5, Euler ancestral, `normal`, 30 steps, denoise 1.0. Your prompt JSON, pose map, and notes go under `temp/<agent>/`. The PNGs go under `temp/renders/`. Do not add a prompt file under `game/tools/`. Do not call `save_outputs` or `run_batch.main()`. Download the image from the Comfy `/view` URL and write those bytes only under `temp/renders/`. Do not create, copy, or leave any file in a build directory. The owner stopped a run that wrote review files under `game/build/`.
5. One job at a time on port 8188. Submit only when the device name contains `3090` and both queue lists are empty. If the queue is busy, wait. Do not start a second process on 8188. Port 8189 stays untouched. Count `provenance.jsonl` before and after. It stays at 29 lines and 48043 bytes. Use the seed pair in the table below and no other seeds. Do not download a model. Do not edit the working prompts, `_style.json`, the locks, `run_batch.py`, or the lock JPEG. Do not run T2. The lock JPEG is not an init. Tag weight stays at or below 1.15.
6. Pipeline, tags, pose, measurement, and review. No sexual scene recipe. T2 stays a rating tag and an output folder.
7. One hypothesis changes one thing. The current graph and finish are the thing to test, not a system to replace. Do not propose img2img of the lock, a canny of the lock, NoobAI, Anima, or Flux as this pipeline.
8. The owner judges renders. Record what the two sheets did, with the paths and the measurement. Do not call a sheet good or bad.

Seed pairs, two per hypothesis, in order:

| Agent | Seeds |
| --- | --- |
| gemini | 2026111111–2026111116 |
| codex | 2026111117–2026111122 |
| cursor | 2026111123–2026111128 |
| kimi | 2026111129–2026111134 |
| mistral | 2026111135–2026111140 |
| grok | 2026111141–2026111146 |
| claude, any hypothesis not already rendered | 2026111147–2026111152 |

Claude's cl1, cl2, cl5, and cl6 sheets are already in `temp/renders/`. Those four stay as his tests. A new hypothesis from anyone, including Claude, uses two fresh seeds from that agent's range.

Before the first submit, the three review tests still pass. Load the temp prompt through `validate_prompt` and `build_graph`, and call `upload_stage_images` when the pose is on. `validate_server_graph` against `/object_info` before `run_job`. After `run_job`, write the `/view` bytes to `temp/renders/portrait_t1_<agent><n>_seed<seed>.png` and add a line to `temp/INDEX.txt`. `temp/` is gitignored. Do not stage it.

### Template

```
### <agent>-<n>. <short title>   [rank n of N]   status: proposed
- **Kind:** prompt | pose | graph | measure | review
- **Concept:** <two or three sentences>
- **What it fixes:** <which measured miss>
- **Cost:** <small / medium / large>
- **Risk / failure mode:**
- **Drop test:**
- **Tested?** <two temp/renders paths, the seed, the prompt id, and the measurement>
```

## 1. What is already decided

- Graph `game/tools/art/comfyui/workflows/character_portrait.v1.json`. Text-to-image. Checkpoint `WAI-Nsfw-Illustrious-16.safetensors`. Pinned fp16-fix VAE. Euler ancestral, scheduler `normal`, 30 steps, CFG 5.5, denoise 1.0. Refine, detailers, hires, and IP-Adapter stay off. No LoRA. No CLIPSetLastLayer. Tag weight stays at or below 1.15, and `brown_fur_collar` is already at 1.15.
- The lock JPEG `game/art/concepts/character-1/neutral-locked.jpg` is the identity comparison. It is not an init image. Brief §6.3 and §6.3.1. Where the text and the JPEG disagree, the JPEG wins.
- Charlotte is an adult, 28. T1. Rating tag `sensitive`. Covered bust. Short dark navy hair, bangs, `tsurime`, closed mouth, royal-blue pillbox, brown fur collar, royal blue / gold / black. The full-body brief also wants a long coat, a frilled skirt that is longer on the left and shorter on the right, royal-blue gloves, and a heart-strap garter.
- Close-up working text: `game/tools/art/comfyui/prompts/character1/character1.portrait.t1.gemini1.json`. 1024×1344. OpenPose off. It is cel14 plus the hat-and-bow change (`small_bow, dark_blue_bow, hat_bow`, and the star/emblem/large-bow negatives).
- Full-body working text: `character1.portrait.t1.b4.json`, seed 2026111142. The owner named this picture b4 on 2026-11-11 and ranked it above `portrait_t1_fb4_seed2026111108.png`. It is the fb4 text with `brown_fur, fur_trim, fur-trimmed_coat` replaced by `(brown_fur:1.15), fur_collar`, on the atsides pose `temp/claude/poses/pose_atsides_1024x1536.png` at OpenPose 0.55. The decoded sheet is `temp/renders/portrait_t1_grok2_seed2026111142.png`. `character1.portrait.t1.fb4.json` stays the previous full-body text. fb5 and fb6 use that previous text.
- `_style.json` still appends its negative, including the minor-related tags. Character prompts set their own `positive_prefix` so the card-emblem line stays out.
- Finish references are in `temp/examples/`. Style only. Their outfits stay off Charlotte. `10-train.jpg` and `11-athletic.jpg` stay off her age read. `temp/` is gitignored.
- Build directories are tool output only. The PNGs under `game/build/art_samples/` were written by `save_outputs`. The copies the owner is looking at are under `temp/renders/`.
- Port 8188 is the 3090 Ti sampler. Port 8189 stays untouched. One job at a time. Do not call `run_batch.main()`. Provenance was 29 lines and 48043 bytes after every sheet in this list.

## 2. What the owner said

- On `portrait_t1_cel14_seed2026111037.png`: pretty good, and the cel-shade work is getting somewhere.
- On `portrait_t1_gemini1_seed2026111101.png`: also pretty good. Use this workflow for the actual portrait work.
- On the three close-up seeds `portrait_t1_w1` through `w3`: looks good.
- On the full-body sheets fb1–fb3: they still need work, and the quality is much better than the earlier renders. Continue iterating.

## 3. Sheets to look at

`temp/INDEX.txt` names the folder. If a PNG will not open, use the bus measurements and say so.

| Sheet | File under `temp/renders/` | What was recorded |
| --- | --- | --- |
| cel14 | `portrait_t1_cel14_seed2026111037.png` | Close-up the owner called pretty good. Brown fur on that seed. Pillbox, front bow, gold star. |
| gemini1 | `portrait_t1_gemini1_seed2026111101.png` | Hat-and-bow pass. Owner called it pretty good. Pillbox, dark bow at the viewer's left, collar about RGB 111, 74, 70. Pupils about 12–19 px. |
| w1–w3 | `portrait_t1_w1_seed2026111102.png`, `w2_seed2026111103.png`, `w3_seed2026111104.png` | Same text as gemini1. Owner said they look good. Collar read pale, cream, then tan across the three seeds. |
| fb1–fb3 | `portrait_t1_fb1_seed2026111105.png` through `fb3_seed2026111107.png` | First full-body test. Head and shoes inside 1024×1536. fb2 dropped the long coat and became a tunic. Fur read pale, brown, then white. |
| fb4–fb6 | `portrait_t1_fb4_seed2026111108.png` through `fb6_seed2026111110.png` | Coat pass. All three read as a long open coat. Lower-band blue share about 0.28, 0.39, and 0.26. Hem short and even. Collar reads white. Brown-filtered shoulder sample was empty. |

## 4. Measured misses still open

- The collar on fb4–fb6 is white while `white_fur`, `cream_fur`, and `grey_fur` are already in the negative. Raising the fur tag past 1.15 is already refused. A masked repaint of a near-black collar stayed black until the mask was painted brown, and denoise 0.65 left a star-shaped mark by the cheek. That ladder is stopped.
- `asymmetrical_clothes` did not make one side of the hem longer.
- The attention pose is on at 0.55, and the arms still sit a little away from the sides on several sheets.
- Hat ornaments still appear beside the star and emblem negatives.
- A full-body eye is a small part of the canvas. The close-up is the sheet where pupils were counted. Do not propose an img2img repair of the lock, a canny of the lock, or a denoise of a rejected base.

## 5. Sections

Leave the template line in §0 at `status: proposed`. Write your ideas under your heading.

<!-- BEGIN gemini -->
### Gemini

Three hypotheses, each rendered as two seeds (`2026111111–2026111116`) on the live `character_portrait.v1` graph before this section was written. CFG 5.5, Euler ancestral, scheduler `normal`, 30 steps, denoise 1.0. `gemini-1` and `gemini-3` start from `character1.portrait.t1.fb4` (`1024×1536`, OpenPose attention map at 0.55); `gemini-2` starts from `character1.portrait.t1.gemini1` (`1024×1344`, OpenPose off). One change per hypothesis. Prompt and assembled graph JSONs are in `temp/gemini/prompts/`, runner in `temp/gemini/render_upgrade.py` (with a `sys.addaudithook` write guard allowing only `temp/`), measurement script in `temp/gemini/measure_upgrade.py` (`temp/gemini/upgrade_measurements.json`), decoded PNGs via `/view` in `temp/renders/`, and index entries in `temp/INDEX.txt`. All three `test_review_tools` unit tests passed before submission. Jobs ran sequentially one at a time on `127.0.0.1:8188` (`cuda:0 NVIDIA GeForce RTX 3090 Ti : cudaMallocAsync`, queue empty before each submit; port 8189 untouched). `save_outputs` and `run_batch.main()` were never called, nothing was written under `game/build/`, and `game/tools/art/comfyui/provenance.jsonl` stayed at **29 lines / 48043 bytes** (identical SHA-256 before and after every job). Danbooru tag-frequency claims are marked unchecked; the `ControlNetApplyAdvanced` node schema (`start_percent`, `end_percent`, dual `positive`/`negative` conditioning outputs) was verified directly from `http://127.0.0.1:8188/object_info` (opened 2026-11-10). Measurements below report only observations and box statistics; the owner judges the sheets.

Shared full-body collar-band metric (matching Kimi/Cursor/Codex): `x in [0.30w, 0.70w)`, `y in [0.185h, 0.26h)`; `white` = `min(R,G,B) > 180`; `dark` = arithmetic mean `< 90`; `brown` = `R - B >= 20` and mean `90..200`. Baseline `fb4 / fb5 / fb6` white shares on this box are `21.3% / 19.2% / 23.8%` and brown shares are `4.8% / 2.7% / 3.7%` (context only; different seeds).

### gemini-1. Replace coat-wide fur trim tags with `(brown_fur:1.15), fur_collar`   [rank 1 of 3]   status: kept
- **Kind:** prompt
- **Concept:** On `fb4`, `claude-1` showed that removing `fur_trim, fur-trimmed_coat` removes unwanted cuff/hem fur on 2 of 3 seeds while leaving the collar pale, whereas `kimi-1` showed that weighting `(brown_fur:1.15)` produces a brown collar on 2 of 2 seeds while keeping fur on the cuffs. This hypothesis replaces the contiguous phrase `brown_fur, fur_trim, fur-trimmed_coat` in `fb4`'s `positive` with `(brown_fur:1.15), fur_collar` (Danbooru tag existence unchecked), keeping `(brown_fur_collar:1.15)` in `positive_prefix` and all negatives untouched.
- **What it fixes:** the white collar on `fb4–fb6` and the unrequested fur at the wrist cuffs and coat hem.
- **Cost:** small (one contiguous tag-phrase replacement in `positive`).
- **Risk / failure mode:** cuff fur can still appear on some seeds from `(brown_fur:1.15)` + `military_coat` even without `fur_trim`, or the collar silhouette can tighten around the neck so fixed wide shoulder boxes sample the blue coat shoulder.
- **Drop test:** render two seeds (`2026111111`, `2026111112`). Drop if either seed's collar-band white share exceeds 5% or if neither seed satisfies `claude-3`'s brown collar criterion (`mean luminance <= 160` and `R - B >= 20`) on the fur collar patches.
- **Tested?** yes — `temp/renders/portrait_t1_gemini1_seed2026111111.png` (seed **2026111111**, prompt_id **3a63ecbe-286b-4500-ac93-d37df0437e61**, 18.3 s) and `temp/renders/portrait_t1_gemini1_seed2026111112.png` (seed **2026111112**, prompt_id **f69824fd-a0a6-4848-94b1-81d97c8b0ece**, 18.0 s). Collar-band white / dark / brown shares: **0.1% / 66.3% / 20.3%** on `2026111111` and **1.2% / 69.2% / 14.8%** on `2026111112`. Fur-interior patch mean RGB: `(385..445, 280..330)` = **130.4, 87.3, 66.9** (`R - B = +63.5`) and `(565..625, 280..330)` = **136.7, 91.8, 70.3** (`R - B = +66.4`) on `2026111111`; `(420..470, 295..340)` = **118.3, 80.5, 66.3** (`R - B = +52.0`) and `(540..590, 295..340)` = **125.2, 79.8, 58.6** (`R - B = +66.6`) on `2026111112` (fixed wide boxes `(370..440, 300..350)` / `(590..660, 300..350)` are `86.3, 60.6, 53.0` / `77.6, 55.2, 48.9` on `1111` and `26.5, 32.3, 50.7` / `34.4, 36.6, 52.2` on `1112` where the tighter collar exposes the navy shoulder inside the fixed box). Visually: both seeds render a brown fur collar, a long open royal-blue coat, arms beside the sides (`outer_skin_lr = [0, 0]` on both), and an even inner skirt hem (`hem_drop_px = +5` and `0`, with plain blue hem and no white frill). Seed `2026111111` has plain dark-blue cuffs with gold stripes (no cuff or hem fur) and a brown belt; seed `2026111112` has brown fur cuffs, red shoulder patches, and a small diamond motif on the hat band.

### gemini-2. Release OpenPose at `end_percent = 0.60` via `ControlNetApplyAdvanced`   [rank 2 of 3]   status: dropped
- **Kind:** graph
- **Concept:** In `character_portrait.v1`, `ControlNetApply` applies the attention skeleton at strength `0.55` across all 30 steps (`0.0–1.0`), so the centre-line wrists of the attention map pull against `arms_at_sides` and the lower-body cloth during late-step detail formation (`claude-7`, previously untested). This hypothesis replaces `controlnet.pos_apply` and `controlnet.neg_apply` in the assembled graph with a single `ControlNetApplyAdvanced` node (`strength = 0.55`, `start_percent = 0.0`, `end_percent = 0.60`, verified against `/object_info` on 2026-11-10), leaving the `fb4` text unchanged.
- **What it fixes:** arms sitting away from the sides and late-step pose rigidity on the full-body sheets.
- **Cost:** medium if promoted to a workflow file (`ControlNetApplyAdvanced` is a built-in ComfyUI node in `/object_info` and would be added to `CORE_NODES` in `run_batch.py`).
- **Risk / failure mode:** releasing the skeleton at step 18 of 30 could allow figure framing to drift or still leave the collar colour seed-dependent since no fur tags were changed.
- **Drop test:** render two seeds (`2026111115`, `2026111116`). Drop if head or shoes clip outside `1024×1536`, if `outer_skin_lr` is non-zero, or if hands move back to the centre waist.
- **Tested?** yes — `temp/renders/portrait_t1_gemini3_seed2026111115.png` (seed **2026111115**, prompt_id **29c9606c-cd9f-4d52-b38b-fbf64a82e107**, 16.1 s) and `temp/renders/portrait_t1_gemini3_seed2026111116.png` (seed **2026111116**, prompt_id **688e5641-99cc-4c6b-af9c-0e9776d14880**, 16.0 s). On both seeds, head and shoes remain inside `1024×1536` and arms hang beside the coat (`outer_skin_lr = [0, 0]` on both). Collar-band white / dark / brown shares (with `fb4`'s untouched fur text): **13.1% / 55.8% / 10.1%** on `2026111115` (tan/cream collar and cuff fur, interior mean `198.6, 179.4, 158.4` / `208.9, 182.8, 159.3`) and **0.2% / 84.5% / 4.1%** on `2026111116` (dark brown collar and cuff fur, interior mean `87.3, 62.8, 55.7` / `79.9, 58.0, 53.2`). On `2026111115`, the pillbox hat has a white/gold V-band with a side bow and no round crest (`hem_drop_px = +6`). On `2026111116`, the coat closes asymmetrically across the torso over a white-frilled skirt with a small red/gold gem on the hat band.

### gemini-3. Remove `military_coat` from `gemini1` close-up to test hat-badge coupling   [rank 3 of 3]   status: dropped
- **Kind:** prompt
- **Concept:** Negative ornament tags (`claude-6`) and positive plain-hat tags (`codex-2`, `cursor-3`) left a front crest on the hat across all tested seeds. Because `military_coat` co-occurs with peaked-cap and shako insignia in anime datasets (unchecked), this hypothesis removes only `military_coat, ` from `gemini1`'s `positive`, retaining `blue_coat, royal_blue_coat, dark_blue_coat, closed_coat` and `gold_trim`.
- **What it fixes:** tests whether `military_coat` is the cross-attention source of the front hat ornament on the close-up.
- **Cost:** small (one tag removed).
- **Risk / failure mode:** the hat ornament persists while removing `military_coat` weakens the buttoned high-collar coat construction or shifts the fur collar colour.
- **Drop test:** render two seeds (`2026111113`, `2026111114`). Drop if either sheet still renders a front hat ornament or loses the buttoned royal-blue coat front.
- **Tested?** yes — `temp/renders/portrait_t1_gemini2_seed2026111113.png` (seed **2026111113**, prompt_id **438ca03f-5963-4ea7-8b17-c0380f8f3e7a**, 12.1 s) and `temp/renders/portrait_t1_gemini2_seed2026111114.png` (seed **2026111114**, prompt_id **cc2ae4df-4e9a-4bee-988b-1ec82f906752**, 12.0 s). Both sheets still render a circular gold ornament on the front hat band (`0/2` plain bands; top of hat partially cropped by upper frame edge on both; dark blue bow on viewer-left on `1113` and on both sides on `1114`). Fixed close-up collar box means (`100..250, 880..1040` / `750..900, 880..1040`): **186.7, 189.7, 204.9** / **85.9, 91.0, 130.4** on `2026111113` and **158.4, 165.1, 193.1** / **131.4, 139.2, 171.4** on `2026111114` (outer shoulder fur reads white on both, with a brown inner neck collar on `1114`, and a wider dark chest panel opening on `1113`). Documented negative result: drop-test condition met for dropping this change.

<!-- END gemini -->

<!-- BEGIN claude -->
### Claude

Reviewer lens. I opened the eleven PNGs under `temp/renders/`, the lock JPEG, the pose file, `character_portrait.v1.json`, the fb4 and gemini1 prompt files, `pose_maps.py`, and the prompt assembly in `run_batch.py`. I rendered nothing. Danbooru was down for maintenance today (HTTP 503 on every wiki page and on the tags API), so every tag-existence claim below is marked unchecked. Numbers are my own box means with Pillow (no colour filter; box in native pixels):

| Sheet | Collar box | Mean RGB |
| --- | --- | --- |
| lock JPEG (864×1152) | viewer-left fur `x345..410, y185..235` / viewer-right `x470..560` | 34, 24, 31 / 49, 32, 30 |
| cel14 close-up | `x100..250, y880..1040` / `x750..900` | 148, 99, 78 / 78, 53, 51 |
| gemini1 close-up | same boxes | 111, 74, 70 / 110, 74, 70 |
| w2 close-up (same text as gemini1) | same boxes | 211, 196, 181 / 203, 186, 172 |
| fb1 / fb3 | `x370..440, y300..350` / `x590..660` | 205, 189, 173 / 227, 228, 233 (fb3 both sides) |
| fb4 / fb5 / fb6 | same boxes | 212, 214, 218 / 179, 183, 193 / 224, 226, 236 |

Two things those numbers say before any idea. First, the lock's collar is near-black brown, not the medium brown of the accepted close-ups, so "brown" has two targets and the owner accepted the lighter one. Second, the working close-up text is not holding brown either: gemini1 is brown and w1, w2 and w3 are pale, cream and tan on the same text. The fur is a seed coin-flip on the close-up and a near-certain white on the full body. It is not a full-body-only miss.

### claude-1. Fur only at the collar: drop `fur-trimmed_coat` and `fur_trim`   [rank 1 of 9]   status: dropped
- **Kind:** prompt
- **Concept:** The lock has fur at the collar and nowhere else: blue cuffs with gold trim, a plain hem. fb1–fb6 all add white fur cuffs and, on fb4, a white fur hem, which the lock does not have. `fur-trimmed_coat` and `fur_trim` ask for exactly that trim, and fur trim on a blue military coat is drawn white far more often than brown in the training prior (unchecked; from the sheets, not a wiki). Remove both tags and keep `fur_collar` (tag existence unchecked) with the weighted `brown_fur_collar`.
- **What it fixes:** the white collar on fb4–fb6, and an unrecorded miss: fur at cuffs and hem that the lock lacks.
- **Cost:** small
- **Risk / failure mode:** the collar fur shrinks or disappears with the trim tags gone. Then `fur_collar` moves into the prefix before anything else is touched.
- **Drop test:** seeds 2026111108–2026111110 on the fb4 text minus the two tags. Pass if the cuffs are plain on all three and the claude-3 collar measure passes on at least two.
- **Tested?** yes, owner-authorised, `temp/renders/portrait_t1_cl1a_seed2026111108.png`, `cl1b_seed2026111109`, `cl1c_seed2026111110` (same seeds as fb4–fb6; text in `temp/claude/prompts/`). What the sheets did: the hem fur is gone on all three (fb4 had it); the fur cuffs are gone on cl1a and cl1c (plain blue cuff with a gold band) and stayed white on cl1b; the collar fur is still there on all three and still fails the measure, at 148/149/152 and 118/118/121 (cl1a), 127/131/139 and 102/107/117 (cl1b), 199/201/212 and 185/188/199 (cl1c). So the two tags owned the cuff and hem fur, and the collar colour is not theirs. cl1c also drew a lower neckline with the dark chest panel showing; the owner reads that one. Cuff pass 2 of 3, collar pass 0 of 3.

### claude-2. Make the text and the skeleton agree on the arms   [rank 2 of 9]   status: kept
- **Kind:** pose
- **Concept:** The fb4 positive says `arms_at_sides`. The attention skeleton in `pose_maps.py` puts both wrists at the centre line (`4: (395, 690)`, `7: (437, 690)` in 832×1344 base coordinates), which is hands meeting in front of the body, and `behindback` uses the same wrist points. So the pose and the text ask for two different arm positions at the same time, and the model splits the difference: arms a little away from the sides, hands open, on fb1, fb4 and fb6. One change: add an `atsides` pose with the wrists beside the hips (about `4: (330, 700)`, `7: (502, 700)`) and keep the tag. The lock shows arms at the sides with the hands slightly forward, so this is also the pose the JPEG wants.
- **What it fixes:** the arms sitting off the attention pose on several sheets.
- **Cost:** small
- **Risk / failure mode:** none of the existing poses cover it, so it is a new map, drawn by the script, not by hand. If the arms still drift, the next single change is the controlnet strength, not the text.
- **Drop test:** same three seeds. Pass if the wrists sit within the hip width on all three.
- **Tested?** yes, owner-authorised, `temp/renders/portrait_t1_cl2a_seed2026111108.png`, `cl2b`, `cl2c`, fb4 text unchanged, pose `temp/claude/poses/pose_atsides_1024x1536.png` (drawn native at 1024×1536, wrists at x 405 and 619, y 800). What the sheets did: on all three the hands hang beside the hips against the coat, where fb4–fb6 had them a little out from the body. Collar and cuff fur unchanged from fb4–fb6 (expected: no text change). cl2c added a red panel inside the skirt that fb6 did not have. Wrist pass 3 of 3 by eye; no pixel measure of the wrists yet.

### claude-3. A collar measure that cannot come back empty   [rank 3 of 9]   status: kept
- **Kind:** measure
- **Concept:** The brown-filtered shoulder sample returned no pixels on fb4–fb6 because the fur was white, which is the finding, not a failed measurement. Replace the filter with a plain box mean on the collar and a pass band. From the table: accepted brown is around 110/74/70 (gemini1) to 148/99/78 (cel14), the lock is 34/24/31 to 49/32/30, and the rejected whites are above 179/183/193. Proposed pass: mean luminance at or below 160 and red minus blue at least 20. Report the number and the pass, nothing else.
- **What it fixes:** the empty-sample result, and it gives every fur idea the same yardstick.
- **Cost:** small
- **Risk / failure mode:** a box that catches hair or coat skews the mean. The box must be set per canvas size once and reused.
- **Drop test:** run it on the eleven existing sheets. Pass if it marks gemini1 and cel14 brown and fb3–fb6 white without manual help.
- **Tested?** yes for the raw means, on `temp/renders/` and the lock, with Pillow; the pass band is my proposal, not tested on new sheets.

### claude-4. Hit rate on six seeds before the owner looks   [rank 4 of 9]   status: dropped
- **Kind:** review
- **Concept:** Three seeds cannot tell a text that gives brown one time in four from one that gives it three times in four, and that is the difference between the gemini1 text and a fixed one. For each one-change fur idea, render six seeds, run claude-3, and report the hit count. Only a text at four or more of six goes to the owner as sheets.
- **What it fixes:** rounds judged on seed luck; the owner's time.
- **Cost:** small per idea (six jobs, one at a time)
- **Risk / failure mode:** doubles render time per idea. Worth it only for the fur, where the coin-flip is measured; pose and hat ideas can stay at three seeds.
- **Drop test:** apply to claude-1 first. If six seeds give the same answer as three, drop the rule.
- **Tested?** no

### claude-5. Name the skirt colour   [rank 5 of 9]   status: dropped
- **Kind:** prompt
- **Concept:** The fb4 positive has `frilled_skirt` and `asymmetrical_clothes` but no skirt colour. The skirt reads blue only where the coat colour bleeds; fb3 drew it light blue with a light-blue frill, fb4–fb6 drew a white or black frill. The lock's skirt is the same dark navy as the coat. One change: add `blue_skirt` (tag existence unchecked, but it is the plainest colour tag there is).
- **What it fixes:** an unrecorded miss (skirt and frill colour) and it removes one free variable from the hem rounds.
- **Cost:** small
- **Risk / failure mode:** the frill may turn blue too, which the lock allows.
- **Drop test:** three seeds. Pass if the skirt body is blue on all three.
- **Tested?** yes, owner-authorised, `temp/renders/portrait_t1_cl5a_seed2026111108.png`, `cl5b`, `cl5c`. What the sheets did: the skirt body is blue on all three, as it already was on fb4–fb6, and the frill stayed white on all three. The tag changed little that the eye can see; the frill colour is a separate tag question. Collar unchanged (white).

### claude-6. One umbrella negative for the hat   [rank 6 of 9]   status: dropped
- **Kind:** prompt
- **Concept:** The negative lists `gold_hat_emblem, hat_badge, star_(symbol), star_emblem, emblem, insignia, crest`, and the sheets still draw a wreath on gemini1, a diamond and a crown on w1 and w2, and a round crest on fb3 and fb6. Each name bans one shape and the model picks another. Add the umbrella tag `hat_ornament` (unchecked) to the negative and leave the rest.
- **What it fixes:** hat ornaments still appearing beside the star and emblem negatives.
- **Cost:** small
- **Risk / failure mode:** the bow is also a hat ornament in the broad sense, and it may weaken. If the bow goes, the negative is dropped and the ornament becomes a paint-over item.
- **Drop test:** three seeds on the gemini1 close-up text. Pass if the band is bare on all three and the bow stays.
- **Tested?** yes, owner-authorised, `temp/renders/portrait_t1_cl6a_seed2026111101.png`, `cl6b_seed2026111102`, `cl6c_seed2026111103` (same seeds as gemini1, w1, w2). What the sheets did: an ornament is still on the band on all three (a crown in a circle on cl6a, a diamond in a circle on cl6b, a crest on cl6c); the bow stayed on all three; collar means within 2 of the gemini1, w1 and w2 values. Pass 0 of 3. The umbrella negative did not move the ornament. Next single change if the owner wants one: a positive tag for a bare band rather than another negative.

### claude-7. Let the pose go before the cloth is drawn   [rank 7 of 9]   status: dropped
- **Kind:** graph
- **Concept:** The graph applies `ControlNetApply`, which has strength only, so the skeleton pushes for the whole sampling. The built-in `ControlNetApplyAdvanced` adds `start_percent` and `end_percent`; ending the pose at about 0.6 keeps its grip on the figure's placement and releases the later steps, where cloth, hem and arm detail are decided (node inputs per `docs.comfy.org/built-in-nodes/ControlNetApplyAdvanced`, no date on the page, summarised for me by a smaller model). Same strength 0.55, one graph change, new graph version.
- **What it fixes:** the arms and the hem fighting the skeleton late in the sample; it also makes a later pose change cheaper to read.
- **Cost:** medium: the node is not in `CORE_NODES` in `run_batch.py` (line 40), so the allowlist grows by one name, and the graph becomes `character_portrait.v2`.
- **Risk / failure mode:** at a low end percent the figure drifts off the frame. Keep 0.6 as the only value in the first round.
- **Drop test:** fb4 text, three seeds, v1 against v2. Pass if head and shoes stay inside the frame and the wrists are no further from the hips than on v1.
- **Tested?** unchecked

### claude-8. Draw the pose at the render size   [rank 8 of 9]   status: dropped
- **Kind:** pose
- **Concept:** `pose_maps.py` draws at 832×1344 (ratio 0.619) and the attention file is 1024×1536 (ratio 0.667). On my read of the file, the neck sits near x 512, y 365, which is the base neck (416, 320) scaled by 1.23 in x and 1.14 in y: the skeleton is about 7% wider than it was drawn. Small today; it compounds with every new pose. Give `W, H` to the script as arguments so poses are drawn native, and re-draw the one file.
- **What it fixes:** nothing visible yet; it stops a stretch from being baked into the claude-2 pose.
- **Cost:** small
- **Risk / failure mode:** if the scaling script already letterboxes uniformly, my read is wrong and this is a no-op. Check the script before doing it.
- **Drop test:** overlay the native map on the scaled one. Drop if the joints coincide within 4 px.
- **Tested?** unchecked (image read only; the scaling script was not in the repo paths I opened)

### claude-9. Take the hem off the text-to-image list   [rank 9 of 9]   status: kept
- **Kind:** review
- **Concept:** "Longer on the left, shorter on the right" is a direction, and tags do not carry direction. `asymmetrical_clothes` is an umbrella, and the two candidates I would test next, `asymmetrical_skirt` and `high-low_skirt`, are unchecked today and the second means long at the back. Propose: one tag per round, at most two rounds, and if the hem has not moved, it leaves the acceptance list for the base sheet and becomes a paint-over or a masked pass after a base is accepted, like the ornaments.
- **What it fixes:** rounds spent on the one miss the text is least able to fix.
- **Cost:** small
- **Risk / failure mode:** the owner wants the hem on the base sheet. Then the masked pass is the route, on the accepted base, not on the lock.
- **Drop test:** two tag rounds, three seeds each, measured as the lowest blue row on each side of the hem. Drop the item from the list if the difference is under 40 px both times.
- **Tested?** no

**Not proposed, and why.** Raising any tag past 1.15 (decided). Any init, canny or denoise of the lock (ruled out in §4). A LoRA, a refine pass or a detailer (decided off until a base is accepted). A different checkpoint (the owner accepted this one). A regional-prompt node for the collar: it would work, but it is a new node pack and a new graph, and claude-1 should be tried first because it is free.

<!-- END claude -->

<!-- BEGIN codex -->
### Codex

Two hypotheses, **four decoded renders completed before this section was written**, using assigned seeds 2026111117–2026111120. Seeds 2026111121–2026111122 were not used. Both tests use the live `character_portrait.v1`, CFG 5.5, Euler ancestral / normal, 30 steps and denoise 1.0. Test 1 starts from fb4 at 1024×1536 with the existing attention map at 0.55; test 2 starts from gemini1 at 1024×1344 with pose off. No baseline settings, working files or finish stages were changed. The owner judges the renders.

**Evidence and limits.** I opened all four PNGs and the existing fb4 PNG, and measured the collar samples with Pillow 12.1.1. [Pillow's ImageStat documentation](https://pillow.readthedocs.io/en/stable/reference/ImageStat.html), opened 2026-11-10, defines the per-channel arithmetic mean used below. [Diffusers reproducibility documentation](https://huggingface.co/docs/diffusers/using-diffusers/reusing_seeds), also opened 2026-11-10, explains why seed and execution conditions matter; it does not validate our ComfyUI runner. These are two-seed observations, **not paired comparisons** with fb4–fb6: the old sheets use different seeds. No causal improvement rate is claimed. Attempts to open the Danbooru rim-lighting and hat-band pages failed; recognition of `plain_hat_band` by this checkpoint remains unchecked. No external source is claimed to predict either tag experiment's result.

### codex-1. Remove only `rim_light` to test collar illumination   [rank 1 of 2]   status: dropped
- **Kind:** prompt
- **Concept:** Remove `rim_light` from fb4's positive prefix, retaining all fur tags, their weights, negatives, pose and finish. The hypothesis is that the lighting request contributes to the pale collar; this pair tests that possibility without changing the requested brown fur material.
- **What it fixes:** the measured white collar on fb4–fb6. It tests illumination as a separate possible contributor, not a proven cause.
- **Cost:** small; two renders, 18.2 s and 18.0 s including polling/download.
- **Risk / failure mode:** collar colour remains seed-dependent, and removing a global light cue can alter the rest of the figure. A brown pixel count from a broad shoulder band may include skin or garment trim; it is not a fur segmentation.
- **Drop test:** do not promote this as a reliable collar fix unless both rendered collars meet the agreed brown target. This pair contains one brown and one cream collar, so the evidence does not establish reliability. Keep owner review separate from numerical flags; no further sweep was run.
- **Tested?** yes: `temp/renders/portrait_t1_codex1_seed2026111117.png`, seed **2026111117**, prompt id **9bbc7b69-ed7d-41e6-a80a-d96f0ed5cd4e**; and `temp/renders/portrait_t1_codex1_seed2026111118.png`, seed **2026111118**, prompt id **1ae8cda4-6454-4f45-8a0a-19fc1ad72f8e**. First seed: collar and cuffs appear brown, long open coat present, central skirt hem approximately level; hat has a round emblem. Second seed: collar and cuffs appear cream, long open coat present, central skirt hem approximately level. These are descriptions, not quality verdicts.

Collar measurements, 8-bit RGB, no resampling:

| Seed | Shoulder-band white / dark / brown shares | Viewer-left fur patch mean RGB | Viewer-right fur patch mean RGB |
| --- | --- | --- | --- |
| 2026111117 | 1.5% / 73.2% / 11.4% | 152.5, 108.5, 86.3 | 152.0, 108.7, 86.5 |
| 2026111118 | 17.1% / 50.5% / 17.8% | 249.3, 240.1, 222.6 | 250.6, 241.7, 224.7 |

Band is x `[0.30w,0.70w)`, y `[0.185h,0.26h)`, integer-truncated bounds. Disjoint counts follow Kimi's script: white = minimum channel >180; otherwise dark = arithmetic RGB mean <90; otherwise brown = R−B ≥20 and mean between 90 and 200. Recomputed old fb4/fb5/fb6 white shares are 21.3%/19.2%/23.8%, **context only, not paired deltas**. The cream seed's 17.8% broad-band brown count illustrates contamination; do not infer brown fur from that alone. Manually located fur-interior boxes `(left,top,right,bottom)`, right/bottom exclusive: seed 117 uses `(440,310,475,340)` and `(550,310,580,340)`; seed 118 uses `(390,305,430,340)` and `(600,305,630,340)`. Boxes deliberately follow the visible fur and are not a fixed-box controlled comparison.

### codex-2. Request a plain hat band positively   [rank 2 of 2]   status: dropped
- **Kind:** prompt
- **Concept:** Append only `plain_hat_band` to gemini1's positive text. Leave every existing ornament negative, bow tag and colour tag intact; test a positive description rather than expanding the rejected ornament-negative list.
- **What it fixes:** ornaments still appearing beside star/emblem negatives. Whether this compound is a learned tag is unchecked; this is an empirical text probe.
- **Cost:** small; two renders, 14.0 s each including polling/download.
- **Risk / failure mode:** the band retains decorative trim, or framing hides the part being tested. Cropping cannot count as ornament removal. The added phrase may have no specific learned meaning.
- **Drop test:** both hats must expose the band sufficiently to inspect it, show no ornament/ornamental band motif and retain the bow before this is promoted as a fix. Here one has a visible diamond-shaped trim motif and the other is unassessable because most of the hat is outside the frame: **0/2 confirmed plain bands, 1/2 visible motif, 1/2 unassessable; bow visible 2/2**. The pair does not support promotion; status remains for owner/Grok to decide.
- **Tested?** yes: `temp/renders/portrait_t1_codex2_seed2026111119.png`, seed **2026111119**, prompt id **fafbba9e-69c5-4344-8c93-335af51fd51f**; and `temp/renders/portrait_t1_codex2_seed2026111120.png`, seed **2026111120**, prompt id **2ac4fe59-a133-441b-8c5b-46d60552c7cb**. Seed 119 has a gold diamond-shaped motif continuous with the band trim and a visible dark blue bow; its hat top is clipped. Seed 120 shows a three-quarter face, a visible bow and only a small hat fragment at the upper frame; ornament absence cannot be assessed. Collar appearance varies brown to dark blue-black across this pair although collar tags were unchanged. Counts are manual observations of decoded sheets, not classifier outputs.

**Execution record.** The three review tests (`test_graph_links_and_conditioning`, `test_no_latent_upscale_in_any_workflow`, `test_filename_prefix_substitutes_asset_id`) passed before submission. Each temp prompt was reloaded through `validate_prompt` and `build_graph`; pose images were uploaded when enabled, and each graph passed `validate_server_graph` against `/object_info`. Device name contained `3090`; both queue lists were checked empty before each single job on 8188. Port 8189 untouched. `/view` bytes went only to `temp/renders/`, with entries in `temp/INDEX.txt`; local runner writes were guarded to allow only `temp/`. No `save_outputs`, `run_batch.main()`, build-directory writes, model downloads, T2 jobs or working-file edits. Provenance stayed **29 lines / 48043 bytes**, with identical SHA-256 before/after every job.

Reproducibility files: `temp/codex/render_upgrade.py`, per-seed prompt and assembled graph JSONs, `temp/codex/upgrade_results.json` (prompt ids, timing, PNG hashes), `temp/codex/measure_upgrade.py`, and `temp/codex/upgrade_measurements.json`. All remain gitignored. No new ranked measurement-only idea was added without its own render pair. One diagnostic limitation found while reusing Kimi's measurement script: its coat-hem detector returned −1309 for seed 117 because one side had no qualifying row (zero sentinel); that is **missing data, not a measured hem asymmetry**, and is excluded from these results.

<!-- END codex -->

<!-- BEGIN cursor -->
### Cursor

Three hypotheses, each rendered as two seeds before this section was written. Seeds **2026111123–2026111128**. Live graph `character_portrait.v1`, CFG 5.5, Euler ancestral / `normal`, 30 steps, denoise 1.0. cursor-1 and cursor-2 start from fb4 (1024×1536, attention pose on); cursor-3 from gemini1 (1024×1344, OpenPose off). One change each. Prompt JSONs and assembled graphs under `temp/cursor/prompts/`, runner `temp/cursor/render_upgrade.py`, measures `temp/cursor/measure_upgrade.py` → `upgrade_measurements.json`, PNGs under `temp/renders/`, lines in `temp/INDEX.txt`. Three review tests passed before the first submit. One job at a time on 8188 (device name contains `3090`, queue empty before every submit); 8189 untouched; `/view` bytes only; write audit hook refuses paths outside `temp/`; never `save_outputs` or `run_batch.main()`; provenance **29 lines / 48043 bytes** before and after; nothing under `game/build/`. Descriptions and numbers only — the owner judges. Danbooru tag existence for `uneven_hem` and `simple_hat` is unchecked.

[ComfyUI Apply ControlNet docs](https://docs.comfy.org/built-in-nodes/ControlNetApply) (opened 2026-11-10): lower `strength` gives the model more freedom; the page's recommended band is 0.5–1.5. The live graph ships at 0.55.

Collar band (full body only): x `[0.30w,0.70w)`, y `[0.185h,0.26h)`; white = min channel >180; dark = mean <90; brown = R−B ≥20 and mean 90–200. Hem drop = lowest coat-blue row right third minus left third (same as kimi/mistral). Outer-band skin = skin-like pixels in x `[0,0.08w)` / `[0.92w,1.0w)` over y `[0.35h,0.70h)`. Recomputed fb4–fb6 white shares here: 21.3 / 19.2 / 23.8 (context only; different seeds).

### cursor-1. Lower OpenPose strength 0.55 → 0.40   [rank 1 of 3]   status: dropped
- **Kind:** graph
- **Concept:** The attention map's centre-line wrists fight the text tag `arms_at_sides`. Claude's atsides map changes the skeleton; this test leaves the same map and only lowers `ControlNetApply` strength on both pos and neg nodes from 0.55 to 0.40 after `build_graph`, so the text can pull the arms more. No workflow file on disk was edited.
- **What it fixes:** arms sitting a little away from the sides on several fb sheets.
- **Cost:** small (two float fields in the assembled graph).
- **Risk / failure mode:** figure placement drifts (head/shoes leave the frame), or the weaker skeleton lets other parts wander. Cuffs may still pick up fur the lock lacks.
- **Drop test:** both seeds keep head and shoes inside 1024×1536; wrists sit within hip width by eye; outer-band skin counts stay at 0. If either seed puts hands clearly in front of the waist or outside the coat silhouette, drop 0.40 and keep 0.55 (or take claude-2's map instead).
- **Tested?** yes — `temp/renders/portrait_t1_cursor1_seed2026111123.png`, seed **2026111123**, prompt_id **34fbe071-3322-42ce-81f8-58326b1da41a** (22.0 s); `…_cursor1_seed2026111124.png`, seed **2026111124**, prompt_id **ea7038aa-7b65-468d-b444-b4b65c959867** (18.0 s). Graphs confirm strength 0.4/0.4. What the sheets did: both keep a long open coat and hands hanging beside the hips against the coat (outer-band skin 0/0 both); hem drop +0/+0; hat still carries a band motif (thin band on 1123, red/gold roundel on 1124). Collar band white/dark/brown: **1.7/68.4/18.0** (1123) and **5.0/54.8/14.9** (1124). Visually the collar fur reads dark brown on 1123 and tan on 1124; both also show fur at the cuffs. Not a paired delta against fb4–fb6.

### cursor-2. Replace `asymmetrical_clothes` with `uneven_hem`   [rank 2 of 3]   status: dropped
- **Kind:** prompt
- **Concept:** The brief wants a hem longer on the left and shorter on the right. `asymmetrical_clothes` did not do that on fb4–fb6; kimi's `asymmetric_skirt` and mistral's per-side tags also left the hem even. One change: swap the umbrella tag for `uneven_hem` (existence unchecked) and leave every other tag alone.
- **What it fixes:** the short, even hem on the full-body sheets.
- **Cost:** small (one tag string).
- **Risk / failure mode:** the tag is unread by this checkpoint, or it lengthens both sides / the back instead of left-vs-right. Then this joins claude-9's "take the hem off the T2I list" path.
- **Drop test:** hem drop magnitude under 15 px on both seeds (same bar mistral used) → drop the tag. Pass only if |drop| ≥ 40 px with the left side longer on both.
- **Tested?** yes — `temp/renders/portrait_t1_cursor2_seed2026111125.png`, seed **2026111125**, prompt_id **4027c851-c9f9-409c-a0e5-0dbc5e9b91ba**; `…_cursor2_seed2026111126.png`, seed **2026111126**, prompt_id **cebf1b64-5e10-4cbf-bd1f-a56fc1972ac1** (18.0 s each). Hem drop **+0 / +0**. Coat still long and open on both. Collar band white/dark/brown: **13.5/55.4/4.4** (1125, collar fur reads white) and **1.4/64.5/20.7** (1126, collar fur reads light brown). Arms at the sides on both. Documented negative for the hem; drop-test bar met for dropping the tag.

### cursor-3. Append `simple_hat` on the gemini1 close-up   [rank 3 of 3]   status: dropped
- **Kind:** prompt
- **Concept:** Ornament negatives and claude-6's `hat_ornament` umbrella did not clear the band; codex-2's `plain_hat_band` left one motif and one unassessable crop. One change on the working close-up text: append `simple_hat` (existence unchecked) and leave every ornament negative and the bow tags alone.
- **What it fixes:** hat ornaments still appearing beside the star/emblem negatives.
- **Cost:** small.
- **Risk / failure mode:** the bow is suppressed, or the hat shape changes (taller shako) while the crest stays. Framing that crops the band cannot count as a clear band.
- **Drop test:** both sheets show enough of the band to inspect; no crest/roundel/diamond; bow still present. Fail if either sheet keeps a crest.
- **Tested?** yes — `temp/renders/portrait_t1_cursor3_seed2026111127.png`, seed **2026111127**, prompt_id **3372fcd2-ca8f-4673-9a6b-ec1c6cf29b3f** (14.0 s); `…_cursor3_seed2026111128.png`, seed **2026111128**, prompt_id **027e2a71-e978-425b-8ad4-1495a1576441** (12.2 s). What the sheets did: both keep a large gold crest on the hat front (filigree on 1127, crown-like on 1128); bow visible on both; hat reads taller than gemini1's pillbox on both. Close-up collar box means (claude boxes): 1127 ≈ (36,39,69)/(36,39,69) dark; 1128 ≈ (237,223,202)/(231,216,194) cream — collar tags were not the change. Drop-test fail 2/2 on ornament removal.

**Execution record.** Review tests `test_graph_links_and_conditioning`, `test_no_latent_upscale_in_any_workflow`, `test_filename_prefix_substitutes_asset_id` OK before submit. Provenance SHA unchanged across all six jobs. Working prompts, `_style.json`, pose map on disk, lock JPEG, and `run_batch.py` were not edited.

<!-- END cursor -->

<!-- BEGIN kimi -->
### Kimi

Three hypotheses, each rendered as two seeds on the live graph `character_portrait.v1` from the fb4 full-body text (1024×1536, OpenPose attention 0.55, CFG 5.5, euler_ancestral/normal, 30 steps, denoise 1.0), one change each. My seeds: 2026111129–2026111134. Prompt JSONs under `temp/kimi/prompts/`, PNGs under `temp/renders/`, measure script `temp/kimi/measure_probes.py`, lines in `temp/INDEX.txt`. One job at a time on 8188 (device `NVIDIA GeForce RTX 3090 Ti`, queue empty before every submit), ~18.3 s per job; 8189 untouched; `provenance.jsonl` 29 lines / 48043 bytes before and after; nothing written under `game/build/` (all writes are `temp/kimi/` + `temp/renders/` + `temp/INDEX.txt`); validated each job with validate_prompt/build_graph/validate_server_graph/upload_stage_images; downloaded via /view only; never called save_outputs or run_batch.main. Measurements: collar band x 0.30–0.70 w, y 0.185–0.26 h (white = min channel > 180; dark = luminance < 90; brown = R−B ≥ 20, luminance 90–200) and hem drop = lowest coat-blue row right third minus left third, same boxes as the earlier sections; fb4–fb6 collar white/dark/brown measured here as 21.3/19.2/23.8 white, 4.8/2.7/3.7 brown, hem +0/−2/−12. Descriptions only — the owner judges.

### kimi-1. Weight the existing `brown_fur` anchor to the 1.15 cap   [rank 1 of 3]   status: dropped
- **Kind:** prompt
- **Concept:** fb4 already carries `(brown_fur_collar:1.15)` in the prefix, but the plain `brown_fur` in the outfit block is unweighted; every full-body sheet came out white-collared anyway. One change: `brown_fur,` → `(brown_fur:1.15),`. No new tags, no negative edits, weight cap respected.
- **What it fixes:** the measured miss "collar reads white while white_fur is banned" — by strengthening the brown hue anchor that survives the fur-word negatives, instead of renaming the material (mistral-1) or banning more shapes (claude-6 route).
- **Cost:** small (one weight string in one prompt file).
- **Risk / failure mode:** the extra weight may also brown the cuffs — on seed 2026111131 the cuffs read brown fur, which the lock does have at the collar but not at the cuffs (claude-1 removed cuff fur deliberately).
- **Drop test:** if two seeds land dark rather than brown, or the cuffs pick up fur the lock lacks on both seeds, drop the weight back to 1.0 and leave the collar to a mask pass.
- **Tested?** yes — `temp/renders/portrait_t1_kimi2_seed2026111131.png` (prompt_id edce1502-4172-491b-8e40-1c8a3a25a50a) and `…_kimi2_seed2026111132.png` (prompt_id 066e750d-4545-41b3-8414-77caed92d7e5). Collar band vs fb4–fb6: white 0.8%/1.3% (fb 21.3/19.2/23.8), brown 23.4%/14.4% (fb 4.8/2.7/3.7 — the highest brown shares recorded on full body), dark 65.4%/79.5%. Visually: on 2026111131 the collar fur reads brown and the wrist cuffs read brown fur; long coat held; hem even; a small hat-band ornament still present. Both seeds eliminated the white collar.

### kimi-2. Name the garment part in the negative: `white_collar, pale_collar`   [rank 2 of 3]   status: dropped
- **Kind:** prompt
- **Concept:** The existing fur-colour negatives (`white_fur, cream_fur, grey_fur`) name the material; the sheets show a white *collar*, so the part name is the missing ban. One change: negative_extra gains `white_collar, pale_collar` (nothing else).
- **What it fixes:** the same measured miss from the negative side — kept as an alternative to kimi-1 because a negative that names the part may survive seed variation differently than a stronger positive anchor.
- **Cost:** small (two tags in the negative).
- **Risk / failure mode:** the collar goes dark-but-not-brown (the model removes white without picking brown), and colour displacement can surface elsewhere — on seed 2026111129 the cuffs came out red with gold trim, which no fb sheet showed.
- **Drop test:** if two seeds read dark rather than brown, or a new cuff/panel colour appears on both, drop the part negatives and keep kimi-1's positive anchor as the collar route.
- **Tested?** yes — `temp/renders/portrait_t1_kimi1_seed2026111129.png` (prompt_id 2abc0a39-4943-42a2-a841-b5f1bb2bffd6) and `…_kimi1_seed2026111130.png` (prompt_id f165a076-0d0f-4b7a-843e-a837c1477139). Collar band: white 0.4%/10.0%, brown 14.6%/12.8%, dark 72.5%/58.2%. White largely eliminated on both seeds; the hue lands dark brown, lighter brown only in patches; cuffs read red on 2026111129 (visible new colour, not measured by the collar band).

### kimi-3. Swap the hem umbrella for the specific tag: `asymmetrical_clothes` → `asymmetric_skirt`   [rank 3 of 3]   status: dropped
- **Kind:** prompt
- **Concept:** The umbrella tag did not move the hem (fb4–fb6) and mistral-3's per-side tags did not either. The one specific tag not yet tried on this graph is `asymmetric_skirt` — the same tag the fb series replaced with the umbrella earlier, now tested alone on the current text. One change: one tag swap.
- **What it fixes:** the measured miss "asymmetrical_clothes did not make one side of the hem longer".
- **Cost:** small (one tag swapped).
- **Risk / failure mode:** the tag may not exist in the checkpoint's vocabulary (Danbooru was unreachable during claude's pass; I did not re-check either — unchecked), in which case nothing changes; the collar dimension rides along as seed noise.
- **Drop test:** mistral-3's bar: hem drop within ±15 px on both seeds means the tag swap does nothing. That condition is met, so this idea is a documented negative result unless the owner wants one more tag round (claude-9's cap: at most two, then the hem leaves the base-sheet list).
- **Tested?** yes — `temp/renders/portrait_t1_kimi3_seed2026111133.png` (prompt_id 4c19f8fb-00f4-41c2-b0a1-5598e3582ed1) and `…_kimi3_seed2026111134.png` (prompt_id ef7ae801-ed78-4ae7-91d2-57178b3eb370). Hem drop +0/−7 px (fb +0/−2/−12; mistral-3 +9/+1) — still even on both seeds. Collar band on the untouched dimension: white 17.9%/36.5%, brown 23.2%/2.9% — collar colour still seed-dependent without a collar-targeted change. Visually on 2026111133: long coat panels even both sides, white frill even, red under-skirt panel at the centre split.

**Not tested by me:** any change to the working prompts on disk, the pose map (claude-2's atsides stands), the hat ornament beyond observing it on my sheets, the close-up text, and any second-weight change — one hypothesis stayed one change. Danbooru tag existence remains unchecked (503 during the round); kimi-1/kimi-2 used only tags already present in fb4.

<!-- END kimi -->

<!-- BEGIN mistral -->
### Mistral

Three hypotheses, each rendered as two seeds on the live graph `character_portrait.v1` from the fb4 full-body text (1024×1536, OpenPose 0.55, CFG 5.5, euler_ancestral/normal, 30 steps, denoise 1.0), one change each. My seeds: 2026111135–2026111140. Prompt JSONs under `temp/mistral/prompts/`, PNGs under `temp/renders/`, lines in `temp/INDEX.txt`. One job at a time on 8188 (device `cuda:0 NVIDIA GeForce RTX 3090 Ti`, queue empty before each submit), 18 s per job; 8189 untouched; `provenance.jsonl` still 29 lines / 48043 bytes after; nothing written under `game/build/` (verified `git status` clean of build paths). Measurements below are box counts from a stdlib PNG decode of each sheet (collar band y 0.185–0.26 h, x 0.30–0.70 w; hem = lowest coat-blue row in the left vs right third of y 0.55–0.98 h; outer-skin = skin pixels in the x<0.26 w / x>0.74 w bands of y 0.40–0.70 h), compared against fb4–fb6. Descriptions only — the owner judges the sheets.

### mistral-1. Drop the word "fur" from the collar/cuff tags (velvet instead)   [rank 1 of 3]   status: dropped
- **Kind:** prompt
- **Concept:** In the fb4 text, replace `(brown_fur_collar:1.15)` with `(brown_velvet_collar:1.15)` and `brown_fur, fur_trim, fur-trimmed_coat` with `brown_velvet, velvet_trim, velvet-trimmed_coat`; negatives (incl. `white_fur, cream_fur, grey_fur`) unchanged. One change: the collar/cuff material word.
- **What it fixes:** the measured miss "collar reads white while white_fur is banned" — the fur negatives were fighting the fur material tag, so the collar rendered as untagged pale cloth.
- **Cost:** small (three tag words in one prompt file).
- **Risk / failure mode:** the brief wants a *brown fur* collar; velvet removes fur entirely, so the collar may read dark instead of brown — see the measurement.
- **Drop test:** if the owner wants fur kept, the alternative is a non-fur brown material (`brown_leather_collar`) or accepting dark; drop this if two seeds still read white or if the dark collar is unacceptable to the owner.
- **Tested?** yes — `temp/renders/portrait_t1_m1_seed2026111135.png` (prompt_id 5313ca3e-b1eb-4c6b-909c-0cef52b4cbf9) and `…_m1_seed2026111136.png` (prompt_id 1230ef5e-d4ed-46dc-8631-7537bcd8aeee). Collar band vs fb4–fb6: white share 20.8/18.9/23.4% → 1.0%/9.2%; dark share → 75.9%/63.9%; brown share 4.2/3.1/5.0% → 3.9%/6.6%. Both sheets lost the white fur at collar, cuffs and hem; the collar reads dark near-black with gold trim, not brown.

### mistral-2. Drop `arms_at_sides` from the text and let the attention pose own the arms   [rank 2 of 3]   status: dropped
- **Kind:** pose
- **Concept:** Remove only `arms_at_sides` from the fb4 positive; keep the OpenPose attention map at 0.55 as the sole arm signal. (Claude-2's finding: the text and the skeleton contradict each other.)
- **What it fixes:** the measured miss "arms sit a little away from the sides on several sheets".
- **Cost:** small (one tag removed).
- **Risk / failure mode:** the pose may put the arms somewhere else (here: front) rather than at the sides — the text no longer argues.
- **Drop test:** if two seeds put the hands somewhere the owner dislikes (e.g. crossed), drop and go back to `arms_at_sides` with the pose strength lowered instead.
- **Tested?** yes — `temp/renders/portrait_t1_m3_seed2026111139.png` (prompt_id 692b4f32-486b-4dbf-b800-21fd99377a85) and `…_m3_seed2026111140.png` (prompt_id 203127e9-31dd-4ae4-a119-0014d2d9d4fc). Outer-band skin pixels: fb4–fb6 = 0/0/0, m2 seed 2026111137 = 10, m3 = 0/0; visually both m3 sheets put the hands at the front waist, arms no longer off at the sides. Collar band on m3: white 3.9%/0.8%, brown 12.6%/26.7%. Hat: a small gold roundel still appears on the pillbox in seed 2026111139 — the hat-ornament miss is unchanged by this hypothesis.

### mistral-3. Replace `asymmetrical_clothes` with per-side hem tags   [rank 3 of 3]   status: dropped
- **Kind:** prompt
- **Concept:** Replace only `asymmetrical_clothes` in the fb4 positive with `asymmetrical_hem, hem_longer_on_left_side, hem_shorter_on_right_side` (unweighted, cap 1.15 respected).
- **What it fixes:** the measured miss "asymmetrical_clothes did not make one side of the hem longer".
- **Cost:** small (one tag swapped for three).
- **Risk / failure mode:** per-side tags may not exist in the checkpoint's vocabulary (unchecked — Danbooru was unreachable during claude's pass; I did not re-check today), in which case the tags are ignored and the hem stays even.
- **Drop test:** if the hem drop (right max-y minus left max-y) stays within ±15 px on both seeds, the tag swap does nothing — drop it and try a pose-level fix instead.
- **Tested?** yes — `temp/renders/portrait_t1_m2_seed2026111137.png` (prompt_id e30024b7-3f45-4aca-a65b-09f2de3f4a8f) and `…_m2_seed2026111138.png` (prompt_id 539337d3-7e76-4367-bbf7-b4528522b289). Hem drop px: fb4–fb6 = +1/−9/−2; m2 = +9/+1 — still even on both seeds. Collar band (untouched by this hypothesis): white 22.2%/4.1%, brown 16.0%/19.9% — seed-dependent, brown on 2026111138 only.

<!-- END mistral -->

<!-- BEGIN grok -->
### Grok

No hypothesis this round. Seeds 2026111141–2026111146 were not used. The ledger is §6.

<!-- END grok -->

## 6. Final pass

2026-11-10. Written after every agent section was in. The owner judges the pictures. This section records what the measurements did.

Working files stay `character1.portrait.t1.gemini1` (close-up) and `character1.portrait.t1.fb4` (full body; fb5 and fb6 are the same text). No file under `game/tools/` was edited. The owner then picked the fur text and the arm pose, and seeds 2026111141 and 2026111142 were sampled (§6.4). Seeds 2026111143 and 2026111144 are the dropped closed-coat pair (§6.5). Seeds 2026111145 and 2026111146 are the detail pair (§6.6). The next seed blocks are §7.

Some PNG names do not match the idea number. Use the path on the idea's Tested line. Gemini: gemini-1 is `portrait_t1_gemini1_seed2026111111.png` and `portrait_t1_gemini1_seed2026111112.png`; gemini-3 is `portrait_t1_gemini2_seed2026111113.png` and `portrait_t1_gemini2_seed2026111114.png`; gemini-2 is `portrait_t1_gemini3_seed2026111115.png` and `portrait_t1_gemini3_seed2026111116.png`. Kimi: kimi-1 is `portrait_t1_kimi2_seed2026111131.png` and `portrait_t1_kimi2_seed2026111132.png`; kimi-2 is `portrait_t1_kimi1_seed2026111129.png` and `portrait_t1_kimi1_seed2026111130.png`. Mistral: mistral-2 is `portrait_t1_m3_seed2026111139.png` and `portrait_t1_m3_seed2026111140.png`; mistral-3 is `portrait_t1_m2_seed2026111137.png` and `portrait_t1_m2_seed2026111138.png`.

### 6.1 Kept

- **claude-3.** Collar yardstick: a plain box mean, white / dark / brown shares, and the pass band mean luminance ≤ 160 and R−B ≥ 20. The review used that measure. It does not change a prompt.
- **claude-9.** Hem tags leave the text-to-image list. `asymmetrical_clothes` on fb4–fb6, then `asymmetric_skirt` (kimi-3, hem drop +0/−7 px), `uneven_hem` (cursor-2, +0/+0), and the per-side tags (mistral-3, +9/+1) all stayed a level hem. The next hem experiment, once a base is accepted, is a mask on that base. The lock JPEG stays a comparison picture.
- **gemini-1.** The owner picked this fur text. Both of its own seeds: collar-band white 0.1% and 1.2% (fb4–fb6 on the same box were 21.3% / 19.2% / 23.8%). Fur-interior means about RGB 130, 87, 67 and 137, 92, 70 on seed 2026111111, and 118, 81, 66 and 125, 80, 59 on seed 2026111112. Seed 2026111111 has plain dark-blue cuffs with gold stripes. Seed 2026111112 has brown fur cuffs. The sampled pair is §6.4. It is not written into `character1.portrait.t1.fb4`.
- **claude-2.** The owner picked this arm fix: the atsides pose at strength 0.55. Hands beside the hips on Claude's three seeds. Pose file `temp/claude/poses/pose_atsides_1024x1536.png`, drawn at 1024×1536. `pose_maps.py` was not edited.

### 6.2 Owner pick

The owner chose gemini-1 and the atsides pose, and asked for both on the same two seeds. That pair is two changes from fb4. kimi-1 browned the collar on both of its seeds (white 0.8% and 1.3%) and kept cuff fur on seed 2026111131; it is dropped as the sample. cursor-1 put the hands beside the hips at strength 0.40 on the old map; it is dropped as the sample. The close-up brown (gemini1 about RGB 111, 74, 70) stays the collar target. The lock collar is darker (about RGB 34, 24, 31 and 49, 32, 30).

### 6.3 Dropped

Hat. The front ornament stayed. claude-6 (`hat_ornament` in the negative, plain band on 0/3). gemini-3 (remove `military_coat`, plain band on 0/2). codex-2 (`plain_hat_band`, confirmed plain band on 0/2). cursor-3 (`simple_hat`, crest on both, and the hat read taller). The hat-tag ladder stops. A later paint or inpaint waits until a base is accepted. The bow stayed on the tested close-ups.

Hem and skirt colour. kimi-3, cursor-2, and mistral-3, as in §6.1. claude-5 `blue_skirt`: the skirt body was already blue on fb4–fb6, and the frill stayed white on 3/3.

Collar changes that missed brown fur on both seeds. claude-1 removed cuff and hem fur on the recorded sheets and left the collar white, so those two trim tags are the cuff and hem fur, and the collar colour needs the weighted `brown_fur` that gemini-1 and kimi-1 used. kimi-2 (`white_collar, pale_collar`) cut the white share, landed dark, and seed 2026111129 drew red cuffs with gold trim. mistral-1 replaced the fur words with velvet: white share fell to 1.0% and 9.2%, brown share was 3.9% and 6.6%, and the collar read near-black with gold trim. The brief asks for brown fur. codex-1, removing only `rim_light`, gave one brown collar (seed 2026111117, fur-interior about RGB 152, 108, 86) and one cream (seed 2026111118, about RGB 249, 240, 223).

Arms at the front. mistral-2 dropped `arms_at_sides` and left the centre-wrist attention map at 0.55. Both sheets put the hands at the front waist.

Graph change. gemini-2 and claude-7 (`ControlNetApplyAdvanced`, end percent 0.60, strength 0.55) put the hands beside the coat. claude-2 and cursor-1 did that on the current `ControlNetApply` node. `ControlNetApplyAdvanced` stays out of `CORE_NODES`. No v2 workflow file.

Ideas that were not rendered. claude-4 (six seeds before the owner looks) was not run. The review rule stays two seeds. claude-8 (draw every pose at native size) had no comparison sheet. `pose_maps.py` was not edited.

### 6.4 Sampled pair

Seeds 2026111141 and 2026111142 on `character_portrait.v1`. The text is fb4 with `brown_fur, fur_trim, fur-trimmed_coat` replaced by `(brown_fur:1.15), fur_collar`. The pose is `temp/claude/poses/pose_atsides_1024x1536.png` at strength 0.55. CFG 5.5, Euler ancestral, scheduler `normal`, 30 steps, denoise 1.0. Prompt JSON is under `temp/grok/prompts/`. The PNGs were downloaded from `/view` and written only under `temp/renders/`. `save_outputs` and `run_batch.main()` were not called. Provenance stayed 29 lines and 48043 bytes, SHA-256 `f38d501905d04791d12647c7bd9ee2c0e36f6c2ba28041535259ef17bdd6896e`.

![Seed 2026111141, prompt a76abe10-def4-4ed7-ad72-270043e4d65b](../../../temp/renders/portrait_t1_grok1_seed2026111141.png)

![Seed 2026111142, prompt 784f0d28-e28b-43d5-96a2-eed44a8419e1](../../../temp/renders/portrait_t1_grok2_seed2026111142.png)

- `temp/renders/portrait_t1_grok1_seed2026111141.png`, prompt id `a76abe10-def4-4ed7-ad72-270043e4d65b`, 18.5 s. Canvas 1024×1536. Collar-band white / dark / brown 1.1% / 63.2% / 28.5%. Fixed boxes (x 370–440 and 590–660, y 300–350) mean RGB 141, 96, 68 and 133, 90, 65. Brown-pixel sample in y 240–360, x 380–650: n=11631, mean RGB 152, 103, 74. Hem drop 0. Outer-band skin 0/0. Cuffs are plain blue with gold bands. A gold X sits on the front of the pillbox. Head and shoes are inside the frame. The coat reads long and open. Hands hang beside the coat.
- `temp/renders/portrait_t1_grok2_seed2026111142.png`, prompt id `784f0d28-e28b-43d5-96a2-eed44a8419e1`, 18.0 s. Canvas 1024×1536. Collar-band white / dark / brown 0.4% / 72.1% / 13.1%. The same fixed boxes landed on navy (RGB 29, 38, 54 and 27, 35, 53) because the collar sits tighter. Brown-pixel sample in the same region: n=4990, mean RGB 137, 101, 83. Hem drop +8. Outer-band skin 0/0. Cuffs are plain blue with gold bands. The pillbox shows a gold band and the side bow. Head and shoes are inside the frame. The coat reads long and open. Hands hang beside the coat.

The hem is still level. The working prompts were not edited. The owner called seed 2026111142 the closest of this pair to `neutral-locked.jpg`, and said the outfit still does not match that picture.

### 6.5 Coat and slit, from the closer sheet

Seeds 2026111143 and 2026111144 start from the 2026111142 text. `open_coat`, `blue_coat`, `royal_blue_coat`, `covered_chest`, `frilled_skirt`, `asymmetrical_clothes`, and `garter_straps` are replaced by `double-breasted`, `buttons`, `side_slit`, `thigh_strap`, and `leg_ribbon`. `cleavage` is removed from the negative. `blue_gloves` stays, which is the written glove decision in brief §6.3.1; the lock JPEG shows pale gloves. The atsides pose stays at strength 0.55. Danbooru tag existence was not rechecked. Same sampler. `/view` only. Provenance stayed 29 lines and 48043 bytes, same SHA-256. Prompt ids `f9fa28ef-241a-48b0-ae0b-e1597cf5621c` and `a35fa01b-845a-4d9d-8011-0624e704066c`.

![Seed 2026111143, prompt f9fa28ef-241a-48b0-ae0b-e1597cf5621c](../../../temp/renders/portrait_t1_grok3_seed2026111143.png)

![Seed 2026111144, prompt a35fa01b-845a-4d9d-8011-0624e704066c](../../../temp/renders/portrait_t1_grok4_seed2026111144.png)

- `temp/renders/portrait_t1_grok3_seed2026111143.png`, 18.4 s. Canvas 1024×1536. Collar-band white / dark / brown 0.7% / 70.3% / 16.9%. The fixed shoulder boxes landed on the dark background (RGB about 11, 14, 16 and 10, 12, 16). Hem detector returned no row on one side, so there is no hem-drop number. Outer-band skin 0/0. The coat is double-breasted with two columns of gold buttons and a slit on the viewer's left. That thigh has two brown straps. No heart buckle. No cross ribbon on the calves. Brown fur is at the collar and at both cuffs. Gloves are blue. A bow sits on the pillbox.
- `temp/renders/portrait_t1_grok4_seed2026111144.png`, 18.0 s. Canvas 1024×1536. Collar-band white / dark / brown 1.0% / 65.8% / 21.8%. Fixed boxes mean RGB 66, 50, 45 and 52, 40, 36. Hem drop 0. Outer-band skin 0/0. The coat is double-breasted with two columns of gold buttons and a slit on the viewer's right. One thigh strap has a rectangular buckle. No heart buckle. No cross ribbon on the calves. Brown fur is at the collar and at both cuffs. Gloves are blue. A small red and gold mark sits on the hat band.

On 2026-11-11 the owner said seeds 2026111143 and 2026111144 are worse than b4, and that `portrait_t1_fb4_seed2026111108.png` is also worse than b4. They then named b4: seed 2026111142, `temp/renders/portrait_t1_grok2_seed2026111142.png`. That text is now `character1.portrait.t1.b4.json`. The `double-breasted` / `side_slit` / `thigh_strap` / `leg_ribbon` swap stays dropped. `character1.portrait.t1.fb4.json` remains the previous full-body text.

![b4, seed 2026111142](../../../temp/renders/portrait_t1_grok2_seed2026111142.png)

### 6.6 Details on b4

The owner said b4 is closer, and named five missing pieces from the lock: the neckline, the heart buckle, a double strap on the right thigh-high, white gloves, and heels whose ribbons wrap the calves. Seeds 2026111145 and 2026111146 keep the b4 coat, fur text, and atsides pose. `covered_chest` and `blue_gloves` come out. `cleavage` moves from the negative into the positive, unweighted. Added `thigh_strap`, `heart`, `leg_ribbon`, `ankle_ribbon`, `strappy_heels`, and `white_gloves`. `blue_gloves` is in the negative. Danbooru tag existence was not rechecked. Prompt ids `70f89839-3ec8-4bbb-a62b-819c73e20820` and `96e62214-3d91-4c5d-aac1-8dcc9ec44316`. Provenance stayed 29 lines and 48043 bytes. The working file stays `character1.portrait.t1.b4`.

![Seed 2026111145, prompt 70f89839-3ec8-4bbb-a62b-819c73e20820](../../../temp/renders/portrait_t1_grok5_seed2026111145.png)

![Seed 2026111146, prompt 96e62214-3d91-4c5d-aac1-8dcc9ec44316](../../../temp/renders/portrait_t1_grok6_seed2026111146.png)

- `temp/renders/portrait_t1_grok5_seed2026111145.png`, 18.0 s. Canvas 1024×1536. Collar-band white / dark / brown 9.5% / 81.8% / 6.3%. Hem drop 0. Outer-band skin 0/0. Gloves are white. The neckline is lower than b4. A pink heart floats beside the head, and a red gem sits at the throat. The thigh has one garter strap with a buckle, not a double band and not a heart buckle. Blue ribbons and bows sit at the ankles. The calves are bare of the lock's cross wraps.
- `temp/renders/portrait_t1_grok6_seed2026111146.png`, 18.0 s. Canvas 1024×1536. Collar-band white / dark / brown 9.3% / 72.9% / 17.6%. Hem drop 3. Outer-band skin 0/0. Gloves are white. The neckline is lower than b4. A pink heart floats beside the head. A small heart charm sits on the centre of the garter belt. One horizontal thigh strap, not a double band on the right thigh. Blue bows sit at the ankles. The calves do not carry the lock's cross wraps. Small bows sit on the coat front. A gold mark sits on the hat.

White gloves landed on both seeds. The bare `heart` tag drew a floating heart on both. The double thigh strap and the calf wraps did not land. On 2026-11-11 the owner said the second sheet, seed 2026111146, is closer, and not quite there.

## 7. Detail round on seed 2026111146

The owner wants the other agents to generate from that sheet. Edit only your markers below. Leave `status: proposed`. A kept idea is not a new working file until a later pass says so. The working full-body file stays `character1.portrait.t1.b4.json`. The sheet to beat is `temp/renders/portrait_t1_grok6_seed2026111146.png`, prompt `temp/grok/prompts/grok6_seed2026111146.json`, prompt id `96e62214-3d91-4c5d-aac1-8dcc9ec44316`.

Start from that JSON. One change per hypothesis. Two seeds. At most three hypotheses. The lock is `game/art/concepts/character-1/neutral-locked.jpg`. It is a comparison picture, not an init. The three misses still open on grok6 are: a gold heart buckle on the thigh strap, a double horizontal strap on one thigh-high, and ribbons that wrap the calves down into the heels. White gloves and the lower neckline already landed. Keep them. Do not put `covered_chest` back. Do not use the bare token `heart`; on both detail seeds it drew a floating heart. Do not repeat the dropped closed-coat swap (`double-breasted` in place of `open_coat`, seeds 2026111143 and 2026111144). The owner ranked that pair below b4.

Same graph `character_portrait.v1`. CFG 5.5, Euler ancestral, `normal`, 30 steps, denoise 1.0, 1024×1536, OpenPose 0.55, atsides pose `temp/claude/poses/pose_atsides_1024x1536.png`. Weight at or below 1.15. Prompts and notes under `temp/<agent>/`. PNGs from `/view` only, under `temp/renders/`. Do not call `save_outputs` or `run_batch.main()`. Do not write into a build directory. Do not edit `character1.portrait.t1.b4.json`, the grok6 JSON, `_style.json`, the lock, `run_batch.py`, `pose_maps.py`, or the workflow. Do not run T2. No graphic sexual recipe. The `cleavage` tag already in the grok6 positive is the neckline cue. Charlotte is 28, `mature_female`, `sensitive`.

Port 8188 only, and only when the device name contains `3090` and the queue is empty. Never touch 8189. One job at a time. Re-check provenance before the first submit. It was 29 lines and 48043 bytes, SHA-256 `f38d501905d04791d12647c7bd9ee2c0e36f6c2ba28041535259ef17bdd6896e`, after seed 2026111146. Do not append a row. Before submit, pass `test_graph_links_and_conditioning`, `test_no_latent_upscale_in_any_workflow`, and `test_t2_prompt_cannot_target_base_assets`, then `validate_prompt`, `build_graph`, `upload_stage_images`, and `validate_server_graph`. Record measurements. The owner judges the pictures.

Seeds, two per hypothesis, do not reuse:

| Agent | Seeds |
| --- | --- |
| claude | 2026111147–2026111152 |
| gemini | 2026111153–2026111158 |
| codex | 2026111159–2026111164 |
| cursor | 2026111165–2026111170 |
| kimi | 2026111171–2026111176 |
| mistral | 2026111177–2026111182 |

Commit your own section with one changelog bullet, a path-scoped local commit, your trailer, and a short bus note. No push.

<!-- BEGIN gemini-detail -->
### Gemini

Six sheets across three hypotheses, two seeds each (`2026111153–2026111158`), all rendered before this section was written. Copied `temp/grok/prompts/grok6_seed2026111146.json` to `temp/gemini/detail/grok6_seed2026111146.copy.json` and modified only the per-seed copies (`temp/gemini/detail/geminidetail<n>_seed<seed>.json`). Bare `heart` was removed on all three hypotheses (it drew a floating pink heart on both 2026111145 and 2026111146). Graph `character_portrait.v1`, CFG 5.5, Euler ancestral, scheduler `normal`, 30 steps, denoise 1.0, `1024×1536`, OpenPose 0.55 on `temp/claude/poses/pose_atsides_1024x1536.png`. Open coat, `gemini-1` fur text (`(brown_fur:1.15), fur_collar`, no `fur_trim`), `cleavage`, `white_gloves`, and negative `nsfw, explicit, nude, naked, ..., blue_gloves` were kept unchanged. Driver `temp/gemini/detail_render.py` enforced a `sys.addaudithook` write guard allowing only `temp/`. All three `test_review_tools` unit tests passed before submission; `validate_prompt`, `build_graph`, `upload_stage_images`, and `validate_server_graph` ran before each sequential job on `127.0.0.1:8188` (`NVIDIA GeForce RTX 3090 Ti`, queue empty before each submit; port 8189 untouched). PNGs were fetched from `/view` only (`temp/renders/portrait_t1_geminidetail<n>_seed<seed>.png`) and indexed in `temp/INDEX.txt`. `game/tools/art/comfyui/provenance.jsonl` stayed at **29 lines / 48043 bytes / SHA-256 `f38d501905d04791d12647c7bd9ee2c0e36f6c2ba28041535259ef17bdd6896e`** before the first submit and after the last. Danbooru tag existence is unchecked. Descriptions below record only measurements and visual observations; the owner judges the sheets. ("Viewer's left" = her right thigh; "viewer's right" = her left thigh.)

| Hyp | Change from `grok6` (with bare `heart` removed) | Seed | Path | Prompt id | Seconds | Canvas | Collar white / dark / brown |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Replace bare `heart` after `thigh_strap` with `(heart_o-ring:1.15)` | 2026111153 | `temp/renders/portrait_t1_geminidetail1_seed2026111153.png` | `d64712a0-32c8-4836-9c42-7e1ddb3d122b` | 18.0 | 1024×1536 | 10.1% / 78.0% / 5.3% |
| 1 | same | 2026111154 | `temp/renders/portrait_t1_geminidetail1_seed2026111154.png` | `834334f3-981e-40bd-b06e-8c37a2d308d7` | 18.0 | 1024×1536 | 8.2% / 72.1% / 15.2% |
| 2 | Replace `garter_straps, thigh_strap, heart` with `(thigh_strap:1.15)` | 2026111155 | `temp/renders/portrait_t1_geminidetail2_seed2026111155.png` | `61f85427-1410-45f3-8cf2-c4a5d1d5a2db` | 18.0 | 1024×1536 | 5.0% / 72.2% / 22.1% |
| 2 | same | 2026111156 | `temp/renders/portrait_t1_geminidetail2_seed2026111156.png` | `f177289a-ed01-4eae-ba4e-569adfbe9e07` | 18.0 | 1024×1536 | 8.5% / 72.6% / 12.0% |
| 3 | Remove bare `heart`; replace `ankle_ribbon` with `(cross-laced_footwear:1.15)` | 2026111157 | `temp/renders/portrait_t1_geminidetail3_seed2026111157.png` | `e33698b0-126d-440b-8402-8db1e19916c5` | 18.0 | 1024×1536 | 8.9% / 59.5% / 29.8% |
| 3 | same | 2026111158 | `temp/renders/portrait_t1_geminidetail3_seed2026111158.png` | `d56671d3-61e4-4e14-9f2a-ddcd595abea0` | 18.0 | 1024×1536 | 9.4% / 76.1% / 12.7% |

What each sheet showed across the five tracked details (`outer_skin_lr = [0, 0]` on all six):

| Seed | Gloves | Neckline | Thigh strap (and leg side) | Heart buckle | Calf ribbons |
| --- | --- | --- | --- | --- | --- |
| 2026111153 | white | low sweetheart neckline, cleavage, brown choker strap with round gold o-ring | vertical garter straps on both thighs; no horizontal thigh band on either leg | small gold heart clasps at the bottom of both vertical garter straps at the thigh-high tops; gold heart o-ring buckle on a brown waist belt; no floating heart | blue ankle ribbons/bows with black crossed straps over the instep/ankle; calves bare above the ankles |
| 2026111154 | white (red/gold coat cuffs) | low sweetheart neckline, cleavage, gold heart o-ring at the throat choker (no waist belt) | vertical garter straps on both thighs; no horizontal thigh band on either leg | small gold heart-shaped o-ring clasps at the bottom of both vertical garter straps where they meet the thigh-high tops, plus the throat heart o-ring; no floating heart | blue ankle ribbons/bows with black crossed straps over the instep/ankle; calves bare above the ankles |
| 2026111155 | white | low sweetheart neckline, cleavage, dark choker with blue gem | one horizontal brown leather strap with a side pouch and rectangular gold buckle on **viewer's left thigh (her right thigh)**; no vertical garter straps from the skirt | none (no floating heart) | blue ankle ribbons/bows with black crossed straps over the instep/ankle; calves bare above the ankles |
| 2026111156 | white (brown fur coat cuffs; dark navy inner dress) | low sweetheart neckline, cleavage | one horizontal black strap with a small buckle on **viewer's right thigh (her left thigh)**; no vertical garter straps from the skirt | none (no floating heart) | blue ankle ribbons/bows with black crossed straps over the instep/ankle; calves bare above the ankles |
| 2026111157 | white | low sweetheart neckline, cleavage, small neck pendant | one horizontal black strap on **viewer's right thigh (her left thigh)**, plus vertical garter straps to both thigh-high lace tops | none (no floating heart) | cross-laced high-heeled boots reaching mid-calf with white/silver criss-cross lacing and a top bow from mid-calf down into the heels |
| 2026111158 | white (red/gold coat cuffs) | low sweetheart neckline, cleavage, gold cross-shaped throat clasp | one horizontal black/navy strap on **viewer's right thigh (her left thigh)**, plus vertical garter straps to both thigh-high lace tops | none (no floating heart) | cross-laced high-heeled footwear reaching mid-calf with blue criss-cross ribbon lacing and a top blue bow wrapping from mid-calf down into the heels |

### geminidetail-1. Replace bare `heart` with `(heart_o-ring:1.15)`   [rank 1 of 3]   status: proposed
- **Kind:** prompt
- **Concept:** On `grok5` and `grok6`, the bare token `heart` drew a floating pink heart emote beside the head, while adding the word `buckle` (`heart_buckle`) tends to spawn a brown leather waist belt across the coat. This hypothesis replaces `, heart, ` after `thigh_strap` in `grok6` with `, (heart_o-ring:1.15), ` (Danbooru tag existence unchecked) to target a heart-shaped metal connector ring on the garter/strap hardware.
- **What it fixes:** removes the floating heart while testing a non-`buckle` heart hardware token for the garter/thigh strap.
- **Cost:** small (one token replaced in `positive`).
- **Risk / failure mode:** `heart_o-ring` can attach to the bottom clips of both vertical `garter_straps`, the throat choker, or a waist belt while omitting the horizontal thigh band.
- **Drop test:** drop if neither seed places a gold heart buckle on a horizontal thigh strap or if the horizontal thigh band disappears on both seeds.
- **Tested?** yes — `temp/renders/portrait_t1_geminidetail1_seed2026111153.png` (seed **2026111153**, prompt_id **d64712a0-32c8-4836-9c42-7e1ddb3d122b**, 18.0 s, `1024×1536`) and `temp/renders/portrait_t1_geminidetail1_seed2026111154.png` (seed **2026111154**, prompt_id **834334f3-981e-40bd-b06e-8c37a2d308d7**, 18.0 s, `1024×1536`). Floating heart gone on both; white gloves and low neckline kept on both; gold heart clasps/o-rings appear at the bottom of both vertical garter straps at the thigh-high tops (plus a waist belt on 1153 and the throat choker on 1154), but neither seed drew a horizontal thigh strap.

### geminidetail-2. Replace `garter_straps, thigh_strap, heart` with `(thigh_strap:1.15)`   [rank 2 of 3]   status: proposed
- **Kind:** prompt
- **Concept:** In `neutral-locked.jpg`, there are no vertical suspender straps descending from under the skirt hem (`garter_straps`); all straps sit on the thigh itself. In §6.5 (`grok3`), omitting `garter_straps` in favour of `thigh_strap` produced two horizontal brown straps on the viewer's left thigh. This hypothesis replaces `garter_straps, thigh_strap, heart` in `grok6` with `(thigh_strap:1.15)` while keeping `grok6`'s open coat, short frilled skirt, cleavage, and white gloves unchanged.
- **What it fixes:** tests whether removing `garter_straps` allows `(thigh_strap:1.15)` to draw the horizontal thigh strap cleanly without vertical suspender straps.
- **Cost:** small (one contiguous phrase replaced in `positive`).
- **Risk / failure mode:** removing `garter_straps` removes the vertical straps on both thighs, and `(thigh_strap:1.15)` alone still draws a single horizontal band rather than a double band, with the leg side varying by seed.
- **Drop test:** drop if neither seed produces a double horizontal thigh band or if the owner prefers keeping the vertical garter straps from `grok6`.
- **Tested?** yes — `temp/renders/portrait_t1_geminidetail2_seed2026111155.png` (seed **2026111155**, prompt_id **61f85427-1410-45f3-8cf2-c4a5d1d5a2db**, 18.0 s, `1024×1536`) and `temp/renders/portrait_t1_geminidetail2_seed2026111156.png` (seed **2026111156**, prompt_id **f177289a-ed01-4eae-ba4e-569adfbe9e07**, 18.0 s, `1024×1536`). Both seeds remove the vertical waist-to-stocking garter straps and draw a single horizontal thigh strap on one leg only — on **viewer's left thigh (her right thigh)** on `2026111155` (brown strap with a rectangular gold buckle and side pouch) and on **viewer's right thigh (her left thigh)** on `2026111156` (black strap with a small buckle). Neither seed drew a double horizontal band.

### geminidetail-3. Replace `ankle_ribbon` with `(cross-laced_footwear:1.15)` (bare `heart` removed)   [rank 3 of 3]   status: proposed
- **Kind:** prompt
- **Concept:** On `grok6`, `leg_ribbon, ankle_ribbon, strappy_heels` terminated the ribbons as small blue bows at the ankle joint (`ankle_ribbon`), leaving the calves bare. Unlike `cross-laced_legwear` (which laces the upper thigh-high stockings), `cross-laced_footwear` (Danbooru tag existence unchecked) targets footwear lacing that wraps from the heels up the lower calves. This hypothesis removes bare `heart` and replaces `ankle_ribbon` with `(cross-laced_footwear:1.15)` alongside `leg_ribbon` and `strappy_heels`.
- **What it fixes:** ribbons/lacing stopping at the ankles instead of wrapping the lower calves down into the heels.
- **Cost:** small (one tag replaced in `positive`, plus bare `heart` removal).
- **Risk / failure mode:** `cross-laced_footwear` can turn the lower-calf wraps into closed front-laced mid-calf boots rather than open skin/stocking with wide ribbon wraps, and on seed 2026111158 the coat cuffs turned red with gold stripes.
- **Drop test:** drop if the owner prefers open calf skin/stocking between ribbon wraps over mid-calf laced boot shafts.
- **Tested?** yes — `temp/renders/portrait_t1_geminidetail3_seed2026111157.png` (seed **2026111157**, prompt_id **e33698b0-126d-440b-8402-8db1e19916c5**, 18.0 s, `1024×1536`) and `temp/renders/portrait_t1_geminidetail3_seed2026111158.png` (seed **2026111158**, prompt_id **d56671d3-61e4-4e14-9f2a-ddcd595abea0**, 18.0 s, `1024×1536`). On both seeds, criss-cross lacing and a top bow extend from mid-calf down into the high heels (`2026111157` in white/silver lacing, `2026111158` in blue ribbon lacing). Both seeds also keep white gloves, the low neckline, vertical garter straps, and a single horizontal thigh strap on **viewer's right thigh (her left thigh)**.

<!-- END gemini-detail -->

<!-- BEGIN claude-detail -->
### Claude

Six sheets, three hypotheses, two seeds each. Base is `temp/grok/prompts/grok6_seed2026111146.json` with the bare `heart` token removed (both detail seeds drew a floating heart with it), and then exactly one added tag per hypothesis at weight 1.1. Everything else is the grok6 text: open coat, gemini-1 fur text, `cleavage`, `white_gloves`, `thigh_strap`, `leg_ribbon`, `ankle_ribbon`, `strappy_heels`, negative with `nsfw, explicit, nude, naked` and `blue_gloves`. Graph `character_portrait.v1`, CFG 5.5, Euler ancestral, `normal`, 30 steps, denoise 1.0, 1024×1536, OpenPose 0.55 on `temp/claude/poses/pose_atsides_1024x1536.png`. Prompt JSON and graph dumps are under `temp/claude/detail/`, the driver is `temp/claude/detail_render.py`. Three review tests passed before the first submit. `validate_prompt`, `build_graph`, `upload_stage_images`, `validate_server_graph` ran before each job. Device `NVIDIA GeForce RTX 3090 Ti`, queue empty before each submit. Provenance stayed 29 lines / 48043 bytes / SHA-256 `f38d5019…6896e` before the first submit and after the last. No row appended. PNGs came from `/view`, all 1024×1536.

"Viewer's left" below means her right thigh. Descriptions are what the sheet showed, not a quality call.

| Hyp | Added tag | Seed | Path | Prompt id | Seconds |
| --- | --- | --- | --- | --- | --- |
| 1 | `(heart_buckle:1.1)` after `thigh_strap` | 2026111147 | `temp/renders/portrait_t1_claudedetail1_seed2026111147.png` | `b4136e77-bfa0-40eb-80f6-f36c161da1ca` | 34.2 |
| 1 | same | 2026111148 | `temp/renders/portrait_t1_claudedetail1_seed2026111148.png` | `5a695999-47df-479b-88d7-e6673e80f2bf` | 18.0 |
| 2 | `(double_strap:1.1)` after `thigh_strap` | 2026111149 | `temp/renders/portrait_t1_claudedetail2_seed2026111149.png` | `1c708a07-04c4-45d6-a048-cb07fbde47cc` | 18.0 |
| 2 | same | 2026111150 | `temp/renders/portrait_t1_claudedetail2_seed2026111150.png` | `3db7a08a-2372-447b-86fd-630dc440802e` | 18.0 |
| 3 | `(cross-laced_legwear:1.1)` after `ankle_ribbon` | 2026111151 | `temp/renders/portrait_t1_claudedetail3_seed2026111151.png` | `c309bb33-9b0f-45b3-8c47-54292c93bcb5` | 18.0 |
| 3 | same | 2026111152 | `temp/renders/portrait_t1_claudedetail3_seed2026111152.png` | `16a7bdec-8a4b-4de9-8b33-ca4cc19ffdd1` | 18.0 |

What each sheet showed:

| Seed | Gloves | Neckline | Thigh strap (side) | Heart buckle | Calf ribbons |
| --- | --- | --- | --- | --- | --- |
| 2026111147 | white | open V, cleavage, brown harness collar | one strap, viewer's left thigh | gold-rimmed heart on that strap; a second heart-shaped buckle on the waist belt | blue bows at the ankles only |
| 2026111148 | white | low, black underlayer visible | one blue ribbon band with a bow, viewer's left thigh | small gold hearts on the lace tops of both thigh-highs; heart-shaped waist belt buckle | blue bows and a strap at the ankles only |
| 2026111149 | white | sweetheart, cleavage | one black strap, viewer's right thigh (her left), single, with buckle | none | blue ankle bows plus crossed black straps at the ankle |
| 2026111150 | white | sweetheart, cleavage, cross strap at the collar | one black strap, viewer's right thigh (her left), single | none | blue ankle bows only |
| 2026111151 | white | sweetheart, cleavage, fur reduced to a thin ring, epaulettes added | one black strap with small gold buckle, viewer's right thigh (her left), single | none | blue ankle bows, crossed straps at the ankle; lace-up panels on the upper thigh of both thigh-highs |
| 2026111152 | white | sweetheart, cleavage | no thigh strap visible | none | blue lacing runs the full length of both legs from the thigh tops to the heels, blue bows at the thigh tops and ankles; skirt came out black, fur on collar and cuffs |

Observations for the owner, no ranking:

- Hypothesis 1: a heart shape appeared on a thigh strap on one seed and on thigh-high tops on the other. It also copied onto the waist belt on both. The side did not hold: the strap or ribbon band sat on viewer's left on both hypothesis 1 seeds, while the three hypothesis 2 and 3 seeds that showed a strap put it on viewer's right.
- Hypothesis 2: no double horizontal strap on either seed. Both showed a single strap, on viewer's right.
- Hypothesis 3: on one seed the ribbon/lacing wraps the whole leg into the heel. On the other the lacing stayed on the upper thigh. The 2026111152 sheet also changed the skirt to black, which was not asked for.
- Gloves stayed white and the neckline stayed low on all six.

Nothing here is a new working file. Status stays `proposed`.

<!-- END claude-detail -->

<!-- BEGIN codex-detail -->
### Codex

status: proposed

Write-up of the six existing sheets only; no job submitted, render performed, or seed allocated in this pass. Sources are `temp/codex/detail/detail_results.json` and the six `temp/codex/detail/codex<n>_seed<seed>.json` prompt files. Each hypothesis uses a copy of the grok6 text with the bare `heart` token removed. The owner judges; these are observations, not rankings or quality verdicts.

The prompt files retain `open_coat`, `cleavage`, `white_gloves`, the brown-fur wording, and the negative coverage terms including `blue_gloves`. Settings recorded in the files: `character_portrait.v1`, CFG 5.5, Euler ancestral, `normal`, 30 steps, denoise 1.0, 1024×1536, atsides pose `temp/claude/poses/pose_atsides_1024x1536.png`; saved graph dumps specify OpenPose strength 0.55.

Three hypotheses, each status: proposed:

1. **Attach the heart to the thigh hardware** (1159–1160): append `(gold heart-shaped buckle attached to thigh strap:1.1)` to the positive text. This tests whether explicit material, shape, and attachment wording puts the heart on the thigh strap. Gold heart shapes appear on thigh hardware on both sheets and also on a waist belt on both; the number and side of thigh bands differ.
2. **Specify two horizontal bands and a side** (1161–1162): replace `thigh_strap` with `(double horizontal straps around right thigh:1.1)`, retaining `garter_straps`. This tests explicit count, orientation, and placement. Neither sheet shows horizontal thigh bands; both show vertical garters and crossed bands across the torso.
3. **Describe calf-to-heel ribbon routing** (1163–1164): replace `ankle_ribbon` with `(ribbons crisscrossing around calves into high heels:1.1)`, retaining `leg_ribbon` and `strappy_heels`. This tests extending the wraps above the ankles. Both sheets show ankle bows/bands, with no criss-cross wrapping up the calves.

All six PNGs were opened and measured at 1024×1536; their SHA-256 values match `detail_results.json`. Seconds and prompt ids below are from that existing results file, not new timings. Collar measurements use the existing Codex fixed-band method: crop `(307, 284, 716, 399)` (right/bottom exclusive), white if minimum RGB >180, otherwise dark if mean RGB <90, otherwise brown if R−B ≥20 and mean RGB 90–200. Percentages use all pixels in the box, including background, skin, and clothing; unclassified pixels explain totals below 100%. They are not isolated fur-colour scores.

| Hyp | Seed | Path | Prompt id | Seconds | PNG bytes | Collar white / dark / brown |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 2026111159 | `temp/renders/portrait_t1_codexdetail1_seed2026111159.png` | `761e4948-b103-4601-9c3a-c378a796d07f` | 18.0 | 1011729 | 9.5% / 57.0% / 26.0% |
| 1 | 2026111160 | `temp/renders/portrait_t1_codexdetail1_seed2026111160.png` | `db4eb2d4-58ba-48c4-99be-ee76e24b5177` | 18.0 | 913624 | 21.1% / 64.6% / 3.3% |
| 2 | 2026111161 | `temp/renders/portrait_t1_codexdetail2_seed2026111161.png` | `44df8ebe-3e59-401c-a742-9c5eb3057825` | 18.0 | 984525 | 5.9% / 66.0% / 22.7% |
| 2 | 2026111162 | `temp/renders/portrait_t1_codexdetail2_seed2026111162.png` | `521a749b-c8dd-4dd3-a7ff-e6eb281ae6f6` | 18.0 | 1358131 | 10.5% / 64.8% / 23.9% |
| 3 | 2026111163 | `temp/renders/portrait_t1_codexdetail3_seed2026111163.png` | `5a83465c-177e-40dc-9531-37639ed51f2a` | 18.0 | 1030041 | 11.5% / 72.7% / 12.0% |
| 3 | 2026111164 | `temp/renders/portrait_t1_codexdetail3_seed2026111164.png` | `6fb2acd5-dd30-4f59-ad22-42474b2a1539` | 18.0 | 1154560 | 13.7% / 55.5% / 25.6% |

Viewer's left means her right; viewer's right means her left. Stocking tops are counted separately from horizontal thigh straps.

| Seed | Gloves | Neckline | Thigh strap | Heart buckle | Calf ribbons |
| --- | --- | --- | --- | --- | --- |
| 2026111159 | White on both hands; blue/gold cuffs | Low gold-edged neckline with cleavage; brown neck piece and gold pendant | One brown horizontal band on viewer's right thigh, with side pouch; vertical garters on both | Gold heart-shaped hardware on that thigh band and a separate heart-shaped waist buckle | Blue ankle bows/bands and crossed black straps over ankles/instep; no calf wraps |
| 2026111160 | White on both hands; white fur at cuffs | Low V with cleavage and black underlayer; throat gem; white shoulder fur | One black horizontal band on each thigh, joined to vertical garters; pouch at viewer's left | Gold heart-shaped clasps on both thigh bands and a larger heart-shaped waist buckle | Blue ankle bows/bands and crossed black ankle/instep straps; no calf wraps |
| 2026111161 | White on both hands | Low sweetheart with cleavage; crossed gold-edged bands below neck piece | No horizontal thigh band visible; one vertical garter to each lace stocking top | None visible | Blue ankle bows/bands and short black shoe straps; no calf wraps |
| 2026111162 | White on both hands; black/gold cuffs | Low sweetheart with cleavage; brown fur neck ring | No horizontal thigh band visible; one vertical garter to each lace stocking top | None visible | Blue ankle bows, with dark band on viewer's left ankle and blue on viewer's right; no calf wraps |
| 2026111163 | White on both hands | Low sweetheart with cleavage; brown/gold neck piece | One black horizontal band on each thigh, crossing vertical garters | None visible; rectangular metallic connectors on thigh bands | Black ankle bows/bands; no calf wraps |
| 2026111164 | White on both hands | Low sweetheart with cleavage; crossed dark neck straps and blue pendant | One brown horizontal band on viewer's left thigh; vertical garters on both | None visible; rectangular thigh-band connector | Black ankle bows/bands and crossed black ankle/instep straps; red ribbon hangs from viewer's left stocking top; no calf wraps |

No floating heart is visible on any of the six sheets. White gloves and the low neckline are visible on all six. The horizontal thigh-band counts (viewer's left / right) are 0/1, 1/1, 0/0, 0/0, 1/1, 1/0 in seed order; none shows two horizontal bands on one thigh. These six different seeds do not provide paired same-seed controls, so the observations do not isolate wording effects from seed variation.

Provenance verified during this write-up: **29 lines / 48043 bytes / SHA-256 `f38d501905d04791d12647c7bd9ee2c0e36f6c2ba28041535259ef17bdd6896e`**. No provenance row appended. Working assets remain unchanged; all three hypotheses stay proposed pending owner judgement.

<!-- END codex-detail -->

<!-- BEGIN cursor-detail -->
### Cursor

Six sheets across three hypotheses, two seeds each (`2026111165–2026111170`), all rendered before this section was written. Copied `temp/grok/prompts/grok6_seed2026111146.json` to `temp/cursor/grok6_seed2026111146.json` and modified only per-seed copies under `temp/cursor/detail/`. Bare `heart` was removed on every hypothesis (it drew a floating pink heart on both 2026111145 and 2026111146). Graph `character_portrait.v1`, CFG 5.5, Euler ancestral, scheduler `normal`, 30 steps, denoise 1.0, `1024×1536`, OpenPose 0.55 on `temp/claude/poses/pose_atsides_1024x1536.png`. Open coat, gemini-1 fur text (`(brown_fur:1.15), fur_collar`, no `fur_trim`), `cleavage`, `white_gloves`, and negative `nsfw, explicit, nude, naked, ..., blue_gloves` were kept. Driver `temp/cursor/detail_render.py` enforces a write audit hook limited to `temp/`. The three `test_review_tools` unit tests passed before submission; `validate_prompt`, `build_graph`, `upload_stage_images`, and `validate_server_graph` ran before each sequential job on `127.0.0.1:8188` (`NVIDIA GeForce RTX 3090 Ti`, queue empty before each submit; port 8189 untouched). PNGs from `/view` only (`temp/renders/portrait_t1_cursordetail<n>_seed<seed>.png`); INDEX lines appended. `game/tools/art/comfyui/provenance.jsonl` stayed at **29 lines / 48043 bytes / SHA-256 `f38d501905d04791d12647c7bd9ee2c0e36f6c2ba28041535259ef17bdd6896e`** before the first submit and after the last. Danbooru tag existence is unchecked. Descriptions record only observations; the owner judges. ("Viewer's left" = her right thigh; "viewer's right" = her left thigh.)

| Hyp | Change from `grok6` (with bare `heart` removed) | Seed | Path | Prompt id | Seconds | Canvas | Collar white / dark / brown |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Replace bare `heart` with `(gold_heart_buckle:1.15)` | 2026111165 | `temp/renders/portrait_t1_cursordetail1_seed2026111165.png` | `73444afc-4647-43a7-9ec0-f283c594aeb7` | 18.0 | 1024×1536 | 7.2% / 60.6% / 28.5% |
| 1 | same | 2026111166 | `temp/renders/portrait_t1_cursordetail1_seed2026111166.png` | `4a865068-990e-438d-8abc-c29c6dce652f` | 18.0 | 1024×1536 | 11.1% / 58.5% / 23.2% |
| 2 | Replace `thigh_strap, heart` with `(double_thigh_straps:1.15)` | 2026111167 | `temp/renders/portrait_t1_cursordetail2_seed2026111167.png` | `a1e69f18-3bf8-46dd-811a-1810d8259ce5` | 18.0 | 1024×1536 | 9.0% / 60.1% / 25.9% |
| 2 | same | 2026111168 | `temp/renders/portrait_t1_cursordetail2_seed2026111168.png` | `21810aa2-9c46-493c-b3ab-959344fbc8ef` | 18.0 | 1024×1536 | 4.3% / 60.3% / 24.1% |
| 3 | Replace `ankle_ribbon` with `(calf_ribbons:1.15)` (bare `heart` removed) | 2026111169 | `temp/renders/portrait_t1_cursordetail3_seed2026111169.png` | `95e908d8-35d7-464c-b890-9fba1e578276` | 18.0 | 1024×1536 | 24.6% / 60.8% / 1.5% |
| 3 | same | 2026111170 | `temp/renders/portrait_t1_cursordetail3_seed2026111170.png` | `b7098111-9225-4e20-bf15-b485d51cc123` | 18.0 | 1024×1536 | 6.2% / 63.0% / 23.9% |

What each sheet showed across the five tracked details:

| Seed | Gloves | Neckline | Thigh strap (and leg side) | Heart buckle | Calf ribbons |
| --- | --- | --- | --- | --- | --- |
| 2026111165 | white | low V / keyhole with cleavage; red throat gem | one brown horizontal strap with a rectangular gold buckle on **viewer's right thigh (her left thigh)**; vertical garters on both | none on the thigh strap (rectangular buckle); no floating heart | blue ankle bows/ribbons and crossed straps at the ankle; calves bare above the ankle |
| 2026111166 | white | low sweetheart with cleavage | no horizontal thigh band; vertical garters to both lace thigh-high tops | small gold heart-shaped clips where the garters meet both stocking tops; no floating heart; no heart on a horizontal thigh strap | blue ankle bows; thin black crossed straps over the instep; calves bare above the ankle |
| 2026111167 | white | low sweetheart with cleavage; black criss-cross throat straps | no horizontal thigh band; vertical garters only | none (no floating heart) | blue ankle bows and thin black ankle/instep straps; calves bare |
| 2026111168 | white | low V with cleavage | no horizontal thigh band; vertical garters only (coat reads closed / short double-breasted with white hem frill) | none (no floating heart) | blue ankle bows only; calves bare |
| 2026111169 | white | low V with cleavage under a black lace choker | one dark horizontal strap on **viewer's left thigh (her right thigh)**; vertical garters to lace thigh-high tops | none (no floating heart) | black ankle bows only; calves bare; collar-band white share 24.6% (fur reads pale) |
| 2026111170 | white | low sweetheart with cleavage; brown fur collar with red gem | two parallel black horizontal straps on **viewer's right thigh (her left thigh)**; vertical garters on both | none (no floating heart) | thin black ankle/instep straps; calves bare above the ankle; orange ribbon tips hang near the stocking tops |

### cursordetail-1. Replace bare `heart` with `(gold_heart_buckle:1.15)`   [rank 1 of 3]   status: proposed
- **Kind:** prompt
- **Concept:** On grok5/grok6 the bare token `heart` drew a floating pink heart. Claude's `(heart_buckle:1.1)` and Gemini's `(heart_o-ring:1.15)` already probed other heart-hardware names. This hypothesis replaces `, heart, ` after `thigh_strap` with `, (gold_heart_buckle:1.15), ` (Danbooru tag existence unchecked) to name both the material and the fastener shape in one token.
- **What it fixes:** the floating-heart miss, while testing whether a gold-qualified heart buckle lands on the thigh strap.
- **Cost:** small (one token replaced in `positive`).
- **Risk / failure mode:** the heart shape attaches to garter clips or a waist belt instead of a horizontal thigh strap, or the horizontal band appears with a rectangular buckle.
- **Drop test:** drop if neither seed places a gold heart buckle on a horizontal thigh strap.
- **Tested?** yes — `temp/renders/portrait_t1_cursordetail1_seed2026111165.png` (seed **2026111165**, prompt_id **73444afc-4647-43a7-9ec0-f283c594aeb7**, 18.0 s, `1024×1536`) and `temp/renders/portrait_t1_cursordetail1_seed2026111166.png` (seed **2026111166**, prompt_id **4a865068-990e-438d-8abc-c29c6dce652f**, 18.0 s, `1024×1536`). Floating heart gone on both; white gloves and low neckline held on both. Seed 1165 drew one horizontal strap on **viewer's right (her left)** with a rectangular gold buckle (not heart-shaped). Seed 1166 put small gold heart clips at both garter/stocking joins and drew no horizontal thigh band.

### cursordetail-2. Replace `thigh_strap, heart` with `(double_thigh_straps:1.15)`   [rank 2 of 3]   status: proposed
- **Kind:** prompt
- **Concept:** The lock wants two horizontal straps on one thigh-high. Claude's `(double_strap:1.1)` and Gemini's weighted single `(thigh_strap:1.15)` left a single band or none. This hypothesis removes bare `heart` and replaces `thigh_strap` with `(double_thigh_straps:1.15)` while keeping `garter_straps`, the open coat, cleavage, and white gloves.
- **What it fixes:** tests a double-count thigh-strap token for two horizontal bands on one leg.
- **Cost:** small (one contiguous phrase replaced in `positive`).
- **Risk / failure mode:** the tag is unread and only vertical garters remain, or the coat construction drifts (seed 1168 closed).
- **Drop test:** drop if neither seed shows two horizontal bands on one thigh.
- **Tested?** yes — `temp/renders/portrait_t1_cursordetail2_seed2026111167.png` (seed **2026111167**, prompt_id **a1e69f18-3bf8-46dd-811a-1810d8259ce5**, 18.0 s, `1024×1536`) and `temp/renders/portrait_t1_cursordetail2_seed2026111168.png` (seed **2026111168**, prompt_id **21810aa2-9c46-493c-b3ab-959344fbc8ef**, 18.0 s, `1024×1536`). Both keep white gloves and a low neckline. Neither drew a horizontal thigh band (vertical garters only). Seed 1168's coat reads closed / short double-breasted with a white hem frill (not requested; recorded). No floating heart on either.

### cursordetail-3. Replace `ankle_ribbon` with `(calf_ribbons:1.15)` (bare `heart` removed)   [rank 3 of 3]   status: proposed
- **Kind:** prompt
- **Concept:** On grok6, `leg_ribbon, ankle_ribbon, strappy_heels` stopped the ribbons at the ankle. Claude's `cross-laced_legwear` and Gemini's `cross-laced_footwear` pushed lacing onto the leg or into mid-calf boots. This hypothesis removes bare `heart` and replaces only `ankle_ribbon` with `(calf_ribbons:1.15)`, keeping `leg_ribbon` and `strappy_heels`, to ask for ribbon wraps on the calf without a laced-boot construction.
- **What it fixes:** ribbons stopping at the ankles instead of wrapping the calves down into the heels.
- **Cost:** small (one tag replaced in `positive`, plus bare `heart` removal).
- **Risk / failure mode:** the tag is unread and only ankle bows remain; collar colour can still seed-flip (1169 white share 24.6%).
- **Drop test:** drop if neither seed wraps ribbons up the calf into the heel.
- **Tested?** yes — `temp/renders/portrait_t1_cursordetail3_seed2026111169.png` (seed **2026111169**, prompt_id **95e908d8-35d7-464c-b890-9fba1e578276**, 18.0 s, `1024×1536`) and `temp/renders/portrait_t1_cursordetail3_seed2026111170.png` (seed **2026111170**, prompt_id **b7098111-9225-4e20-bf15-b485d51cc123**, 18.0 s, `1024×1536`). White gloves and low neckline held on both. Calf wraps did not appear on either (ankle bows/straps only). Seed 1169 shows a single horizontal strap on **viewer's left (her right)**; seed 1170 shows two parallel horizontal straps on **viewer's right (her left)** — strap side still does not hold across seeds. No heart buckle and no floating heart on either.

Nothing here is a new working file. Status stays `proposed`.

<!-- END cursor-detail -->

<!-- BEGIN kimi-detail -->
### Kimi

Six sheets across three hypotheses, two seeds each (`2026111171–2026111176`), all rendered before this section was written. Copied `temp/grok/prompts/grok6_seed2026111146.json` to `temp/kimi/grok6_seed2026111146.json` (grok6 file untouched) and wrote per-seed prompts under `temp/kimi/detail/`. Bare `heart` was removed on every hypothesis (it drew a floating pink heart on both 2026111145 and 2026111146). Graph `character_portrait.v1`, CFG 5.5, Euler ancestral, scheduler `normal`, 30 steps, denoise 1.0, `1024×1536`, OpenPose 0.55 on `temp/claude/poses/pose_atsides_1024x1536.png`. Open coat, gemini-1 fur text (`(brown_fur:1.15), fur_collar`, no `fur_trim`), `cleavage`, `white_gloves`, and negative `nsfw, explicit, nude, naked, ..., blue_gloves` were kept. Driver `temp/kimi/detail_render.py` (no write guard; all writes are `temp/kimi/` + `temp/renders/` + `temp/INDEX.txt`). The three `test_review_tools` unit tests passed before submission; `validate_prompt`, `build_graph`, `upload_stage_images`, and `validate_server_graph` ran before each sequential job on `127.0.0.1:8188` (`NVIDIA GeForce RTX 3090 Ti`, queue empty before each submit; port 8189 untouched). PNGs from `/view` only (`temp/renders/portrait_t1_kimidetail<n>_seed<seed>.png`); INDEX lines appended. `game/tools/art/comfyui/provenance.jsonl` stayed at **29 lines / 48043 bytes / SHA-256 `f38d501905d04791d12647c7bd9ee2c0e36f6c2ba28041535259ef17bdd6896e`** before the first submit and after the last. Danbooru tag existence is unchecked. Descriptions record only observations; the owner judges. ("Viewer's left" = her right thigh; "viewer's right" = her left thigh.)

| Hyp | Change from `grok6` (with bare `heart` removed) | Seed | Path | Prompt id | Seconds | Canvas | Collar white / dark / brown |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Append `(heart-shaped_buckle:1.15)` after `thigh_strap` | 2026111171 | `temp/renders/portrait_t1_kimidetail1_seed2026111171.png` | `dd620f23-37a4-4e31-9c96-925d154654a0` | 18.0 | 1024×1536 | 9.9% / 62.6% / 26.5% |
| 1 | same | 2026111172 | `temp/renders/portrait_t1_kimidetail1_seed2026111172.png` | `c0f434d0-a72b-44bb-9bf1-113a092f2ed8` | 18.0 | 1024×1536 | 12.0% / 65.4% / 15.2% |
| 2 | Replace `thigh_strap` with `(thigh_straps:1.15)` | 2026111173 | `temp/renders/portrait_t1_kimidetail2_seed2026111173.png` | `32181cd2-83f6-4116-a756-b1181988c82e` | 18.0 | 1024×1536 | 28.7% / 48.3% / 5.7% |
| 2 | same | 2026111174 | `temp/renders/portrait_t1_kimidetail2_seed2026111174.png` | `2d752f49-e51e-4775-a3fd-732c6bd2a5a0` | 18.0 | 1024×1536 | 8.4% / 56.2% / 29.1% |
| 3 | Replace `ankle_ribbon` with `(lace-up_legwear:1.15)` | 2026111175 | `temp/renders/portrait_t1_kimidetail3_seed2026111175.png` | `69fffa4f-887a-4127-b944-cdb09af72cc1` | 18.0 | 1024×1536 | 9.9% / 60.5% / 23.2% |
| 3 | same | 2026111176 | `temp/renders/portrait_t1_kimidetail3_seed2026111176.png` | `4a80f1aa-a409-4b8f-93d3-f72c1535bc20` | 18.0 | 1024×1536 | 10.7% / 74.3% / 9.7% |

What each sheet showed across the five tracked details (no floating heart on any of the six):

| Seed | Gloves | Neckline | Thigh strap (and leg side) | Heart buckle | Calf ribbons |
| --- | --- | --- | --- | --- | --- |
| 2026111171 | white | low sweetheart with cleavage | no horizontal thigh band; vertical garters to both stocking tops | red/pink heart clasps at the bottom of both vertical garter straps at the thigh-high tops | blue ankle bows only; calves bare |
| 2026111172 | white | low sweetheart with cleavage | one brown horizontal strap with a side pouch on **viewer's left thigh (her right thigh)**; vertical garters with gold tips on both | gold heart-shaped buckle at the centre of that horizontal thigh strap; a second gold heart buckle on the waist belt | blue ankle bows and crossed ankle straps; calves bare above the ankle |
| 2026111173 | white | low sweetheart with cleavage; red throat gem | no horizontal thigh band; vertical garters with gold tips on both | none | blue ankle bows and crossed black ankle/instep straps; calves bare; collar fur reads white on this seed (white share 28.7%) |
| 2026111174 | white | low sweetheart with cleavage | **two** horizontal black straps (upper one with a small rectangular buckle) on **viewer's left thigh (her right thigh)**; one vertical garter with a pendant on the same leg | none | blue ankle bows; calves bare |
| 2026111175 | white | low sweetheart with cleavage | no horizontal thigh band; vertical garters to lace stocking tops | none | the thighhighs themselves became cross-laced/fishnet lattice stockings — a diamond lattice over the full leg from the lace tops to the ankles; small dark ankle bow/strap; no separate ribbon wraps on the calves |
| 2026111176 | white | low sweetheart with cleavage | no horizontal thigh band; vertical garters to lace stocking tops | none | black criss-cross lacing straps wrap both calves from below the knee down into lace-up heeled shoes; thighs plain above |

### kimidetail-1. Append `(heart-shaped_buckle:1.15)` after `thigh_strap`   [rank 1 of 3]   status: proposed
- **Kind:** prompt
- **Concept:** The bare token `heart` drew a floating pink heart on both 2026111145 and 2026111146; claude's `(heart_buckle:1.1)`, gemini's `(heart_o-ring:1.15)`, and cursor's `(gold_heart_buckle:1.15)` put heart hardware on garter clips or a waist belt more often than on a horizontal thigh strap. This hypothesis names the fastener shape directly: `, (heart-shaped_buckle:1.15), ` appended after `thigh_strap` (Danbooru tag existence unchecked), everything else unchanged.
- **What it fixes:** tests a shape-plus-fastener token for a heart buckle on the thigh strap, with no floating heart.
- **Cost:** small (one token added in `positive`).
- **Risk / failure mode:** the heart lands on the garter clips or the waist belt instead of the horizontal thigh strap, and the horizontal band itself may not appear.
- **Drop test:** drop if neither seed places a heart buckle on a horizontal thigh strap.
- **Tested?** yes — `temp/renders/portrait_t1_kimidetail1_seed2026111171.png` (seed **2026111171**, prompt_id **dd620f23-37a4-4e31-9c96-925d154654a0**, 18.0 s, `1024×1536`) and `temp/renders/portrait_t1_kimidetail1_seed2026111172.png` (seed **2026111172**, prompt_id **c0f434d0-a72b-44bb-9bf1-113a092f2ed8**, 18.0 s, `1024×1536`). No floating heart on either; white gloves and the low neckline held on both. Seed 2026111171 put red/pink heart clasps at the bottom of both vertical garter straps with no horizontal thigh band. Seed 2026111172 drew a gold heart-shaped buckle on a brown horizontal thigh strap on **viewer's left thigh (her right thigh)** — the lock's side — plus a second gold heart buckle on the waist belt. Strap side landed on her right on this pair, but single-seed-per-side evidence does not hold the side across seeds.

### kimidetail-2. Replace `thigh_strap` with `(thigh_straps:1.15)`   [rank 2 of 3]   status: proposed
- **Kind:** prompt
- **Concept:** claude's `(double_strap:1.1)`, codex's prose "double horizontal straps around right thigh", and cursor's `(double_thigh_straps:1.15)` all left zero or one horizontal band; cursor's seed 2026111170 drew two parallel straps with the calf-ribbon tag. This hypothesis keeps `garter_straps` and pluralises the horizontal band token itself: `thigh_strap` → `(thigh_straps:1.15)` (existence unchecked), bare `heart` removed.
- **What it fixes:** tests a plural count token for the double horizontal strap on one thigh-high.
- **Cost:** small (one token replaced in `positive`).
- **Risk / failure mode:** the plural tag is unread and only vertical garters remain; the collar colour still seed-flips (1173 collar reads white, white share 28.7%).
- **Drop test:** drop if neither seed shows two horizontal straps on one thigh.
- **Tested?** yes — `temp/renders/portrait_t1_kimidetail2_seed2026111173.png` (seed **2026111173**, prompt_id **32181cd2-83f6-4116-a756-b1181988c82e**, 18.0 s, `1024×1536`) and `temp/renders/portrait_t1_kimidetail2_seed2026111174.png` (seed **2026111174**, prompt_id **2d752f49-e51e-4775-a3fd-732c6bd2a5a0**, 18.0 s, `1024×1536`). Seed 2026111173 shows vertical garters with gold tips only, no horizontal band. Seed 2026111174 shows **two horizontal black straps** (the upper with a small rectangular buckle) on **viewer's left thigh (her right thigh)** — the lock's side — with one vertical garter on the same leg. One seed of two drew the double strap; side did not vary within this pair because only one seed drew any horizontal strap at all.

### kimidetail-3. Replace `ankle_ribbon` with `(lace-up_legwear:1.15)`   [rank 3 of 3]   status: proposed
- **Kind:** prompt
- **Concept:** On grok6 the ribbons stopped at the ankles. claude's `(cross-laced_legwear:1.1)` wrapped the whole leg on one seed and stayed at the upper thigh on the other; gemini's `(cross-laced_footwear:1.15)` produced mid-calf laced boots. This hypothesis replaces `ankle_ribbon` with `(lace-up_legwear:1.15)` (existence unchecked), keeping `leg_ribbon` and `strappy_heels`, to target lacing on the legwear itself rather than the footwear.
- **What it fixes:** ribbons that stop at the ankles instead of wrapping the calves down into the heels.
- **Cost:** small (one tag replaced in `positive`, plus bare `heart` removal).
- **Risk / failure mode:** the whole stocking turns into laced/fishnet legwear instead of ribbon wraps on the calves (seed 2026111175), or the wrap colour comes out black strap rather than blue ribbon (seed 2026111176).
- **Drop test:** drop if neither seed wraps the calves down into the heels as ribbon/lacing over the stockings.
- **Tested?** yes — `temp/renders/portrait_t1_kimidetail3_seed2026111175.png` (seed **2026111175**, prompt_id **69fffa4f-887a-4127-b944-cdb09af72cc1**, 18.0 s, `1024×1536`) and `temp/renders/portrait_t1_kimidetail3_seed2026111176.png` (seed **2026111176**, prompt_id **4a80f1aa-a409-4b8f-93d3-f72c1535bc20**, 18.0 s, `1024×1536`). Seed 2026111175 turned the thighhighs into cross-laced/fishnet lattice stockings (diamond lattice from lace top to ankle) with no separate calf wraps. Seed 2026111176 drew black criss-cross lacing straps wrapping both calves from below the knee down into lace-up heeled shoes — the lock's calf-to-heel routing — with plain thighs above. White gloves and the low neckline held on both.

Nothing here is a new working file. Status stays `proposed`.

<!-- END kimi-detail -->

<!-- BEGIN mistral-detail -->
### Mistral

Six sheets, three hypotheses, two seeds each (`2026111177–2026111182`). Base is `temp/mistral/grok6_seed2026111146.json`, a byte-identical copy of `temp/grok/prompts/grok6_seed2026111146.json`, with the bare `heart` token removed in every variant (it drew a floating heart on 2026111145 and 2026111146), then exactly one further change per hypothesis. Everything else is the grok6 text: open coat, gemini-1 fur text `(brown_fur:1.15), fur_collar`, `cleavage` as the neckline cue, `white_gloves`, negative keeps `nsfw, explicit, nude, naked`. Graph `character_portrait.v1`, CFG 5.5, Euler ancestral, `normal`, 30 steps, denoise 1.0, 1024×1536, OpenPose 0.55 on `temp/claude/poses/pose_atsides_1024x1536.png`. Prompt JSONs under `temp/mistral/prompts/`, driver `temp/mistral/detail_render.py`, results `temp/mistral/detail/detail_results.json`. The three review tests passed before the first submit; `validate_prompt`, `build_graph`, `upload_stage_images`, `validate_server_graph` ran before each job. Device name contained 3090 and both queue lists were empty before every submit; one job at a time on 8188; 8189 untouched. Provenance stayed 29 lines / 48043 bytes / SHA-256 `f38d5019…6896e` before the first submit and after the last; no row appended. PNGs from `/view` only, all 1024×1536, under `temp/renders/`, lines appended to `temp/INDEX.txt`. She faces the camera, so her right thigh is the viewer's left; the strap side is recorded per sheet because side tags have not held on earlier sheets. Descriptions only — the owner judges the pictures.

### mistraldetail-1. Replace `thigh_strap` with `(thigh_strap:1.15), (gold_buckle:1.15)` (bare `heart` removed)   [rank 1 of 3]   status: proposed
- **Kind:** prompt
- **Concept:** bare `heart` drew a floating heart on both grok detail seeds, and the other agents' heart-fastener tokens mostly landed on garter clips or the waist belt. This hypothesis keeps a weighted horizontal thigh strap and adds a plain gold fastener token next to it: `, thigh_strap, ` → `, (thigh_strap:1.15), (gold_buckle:1.15), ` (Danbooru tag existence unchecked). One change on top of the mandated bare-`heart` removal.
- **What it fixes:** tests a gold buckle on the thigh strap itself, without a floating heart.
- **Cost:** small (one token replaced, one added, in `positive`).
- **Risk / failure mode:** the buckle lands on the waist belt or a garter clip instead of the thigh strap, and the shape reads rectangular rather than heart.
- **Drop test:** drop if neither seed places a gold buckle on a horizontal thigh strap.
- **Tested?** yes — `temp/renders/portrait_t1_mistraldetail1_seed2026111177.png` (seed **2026111177**, prompt_id **87a70b9b-0b62-4ad7-b5cc-8e6863da944f**, 18.0 s, `1024×1536`) and `temp/renders/portrait_t1_mistraldetail1_seed2026111178.png` (seed **2026111178**, prompt_id **c846c85d-dc08-4dac-a0fe-131a1a6b024a**, 18.0 s, `1024×1536`). White gloves and the low neckline held on both; no floating heart on either. Seed 2026111177: single brown horizontal strap with a **rectangular gold buckle on the viewer's right thigh (her left thigh)**; a gold heart-shaped buckle appeared on the waist belt instead. Seed 2026111178: single brown horizontal strap with a **rectangular gold buckle on the viewer's left thigh (her right thigh — the lock's side)**, plus small gold heart pendants at the choker and the waist belt. Calf ribbons stopped at the ankles as blue bows on both (2026111178 heels lace up the ankle only). Strap side flipped between the pair.

### mistraldetail-2. Replace `thigh_strap` with `(double_thigh_strap:1.15)` (bare `heart` removed)   [rank 2 of 3]   status: proposed
- **Kind:** prompt
- **Concept:** cursor's `(double_thigh_straps:1.15)` and claude's `(double_strap:1.1)` left zero or one horizontal band. This hypothesis tries the singular compound token: `thigh_strap` → `(double_thigh_strap:1.15)` (existence unchecked), keeping `garter_straps`. One change on top of the bare-`heart` removal.
- **What it fixes:** tests a double horizontal strap on one thigh-high.
- **Cost:** small (one token replaced in `positive`).
- **Risk / failure mode:** the compound token is unread and only vertical garters remain, or the double lands on both legs.
- **Drop test:** drop if neither seed shows two horizontal straps on a single thigh.
- **Tested?** yes — `temp/renders/portrait_t1_mistraldetail2_seed2026111179.png` (seed **2026111179**, prompt_id **4e89aeb4-aeff-4236-8245-a2695a50d5a6**, 18.0 s, `1024×1536`) and `temp/renders/portrait_t1_mistraldetail2_seed2026111180.png` (seed **2026111180**, prompt_id **ee1eef33-8405-40eb-a28b-1c8b09c13e7a**, 18.0 s, `1024×1536`). White gloves and the low neckline held on both; no floating heart. Seed 2026111179: **no horizontal thigh band** — the double token drew criss-cross straps across the waist/hips instead; vertical garters only. Seed 2026111180: **two horizontal black straps on each thigh — both legs** (viewer's left and viewer's right), not one leg; no buckle. Calf ribbons stopped at the ankles as blue bows on both.

### mistraldetail-3. Replace `ankle_ribbon` with `(calf_ribbon:1.15)` (bare `heart` removed)   [rank 3 of 3]   status: proposed
- **Kind:** prompt
- **Concept:** on grok6 the ribbons stopped at the ankles. gemini's `(cross-laced_footwear:1.15)` and kimi's `(lace-up_legwear:1.15)` reached the calves. This hypothesis names the body part directly: `ankle_ribbon` → `(calf_ribbon:1.15)` (existence unchecked), keeping `leg_ribbon` and `strappy_heels`. One change on top of the bare-`heart` removal.
- **What it fixes:** tests ribbons wrapping the calves down into the heels.
- **Cost:** small (one token replaced in `positive`).
- **Risk / failure mode:** the tag is unread and the blue ankle bows stay, or the wrap reads as boot lacing rather than ribbon.
- **Drop test:** drop if neither seed wraps the calves down into the heels.
- **Tested?** yes — `temp/renders/portrait_t1_mistraldetail3_seed2026111181.png` (seed **2026111181**, prompt_id **abdcc3e5-1b8b-4602-b142-fe522d15bcc8**, 18.0 s, `1024×1536`) and `temp/renders/portrait_t1_mistraldetail3_seed2026111182.png` (seed **2026111182**, prompt_id **7f9d158e-d37b-4a22-86be-0cb62d791ae2**, 18.0 s, `1024×1536`). White gloves and the low neckline held on both; no floating heart. Seed 2026111181: **black criss-cross lacing wrapping both calves from below the knee down into lace-up heels** with blue ankle bows — the lock's calf-to-heel routing — plus a single brown thigh strap with a rectangular gold buckle on the **viewer's left thigh (her right thigh — the lock's side)**. Seed 2026111182: **no calf wrap**, blue ankle bows only; a blue ribbon bow sat at the viewer's right thigh-high (her left); vertical garters only, no horizontal strap.

Nothing here is a new working file. Status stays `proposed`.

<!-- END mistral-detail -->

