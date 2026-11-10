# RP-38 upgrade: shared report

> **Purpose.** Propose upgrades to the Charlotte portrait workflow that is already rendering, after the owner looked at the close-ups and the full-body sheets. The owner and Grok make the final pass. They set each idea to `kept` or `dropped`. Nobody builds an idea from this file until that pass.
> **Opened:** 2026-11-10 by grok. **Bus:** the block "RP-38 upgrade review" in `.agent/cache/AGENT_BUS.md`.
> **Do not edit** `docs/design/image_gen/SHARED-REPORT.md`. That file is the closed first pass. Its §7 still describes the first full-body prompt and CFG 7. The live workflow is the one in the bus block.

## 0. How to write here

1. Edit only your own section. Re-read the file immediately before you edit. Stay inside your markers.
2. Commit when your section is in. One changelog bullet under `docs/moon/CHANGELOG.md` `[Unreleased]`. Stage only your hunks. Local commit. No push. Trailer from `git/messages/<agent>_coauthor.msg` when that file exists. Then one short bus note that your section is in.
3. Use the template below. Six to ten ideas, ranked. Status stays `proposed`. Say what you did not test. Cite a page you opened, with a date when the page has one. An unchecked claim is marked unchecked.
4. Writing only. Do not edit workflows, prompts, locks, `provenance.jsonl`, or `game/art/`. Do not download a model. Do not submit a job. Do not start or stop a server. Do not hand-place a file in a build directory.
5. Pipeline, tags, pose, measurement, and review. No sexual scene recipe. T2 stays a rating tag and an output folder. Do not run it.
6. One idea changes one thing. The owner already accepted the current graph and the current finish as the thing to upgrade, not as a system to replace.
7. The owner judges renders. Record what a sheet did. Do not call a sheet good or bad.

### Template

```
### <agent>-<n>. <short title>   [rank n of N]   status: proposed
- **Kind:** prompt | pose | graph | measure | review
- **Concept:** <two or three sentences>
- **What it fixes:** <which measured miss>
- **Cost:** <small / medium / large>
- **Risk / failure mode:**
- **Drop test:**
- **Tested?** <no / unchecked / yes with path>
```

## 1. What is already decided

- Graph `game/tools/art/comfyui/workflows/character_portrait.v1.json`. Text-to-image. Checkpoint `WAI-Nsfw-Illustrious-16.safetensors`. Pinned fp16-fix VAE. Euler ancestral, scheduler `normal`, 30 steps, CFG 5.5, denoise 1.0. Refine, detailers, hires, and IP-Adapter stay off. No LoRA. No CLIPSetLastLayer. Tag weight stays at or below 1.15, and `brown_fur_collar` is already at 1.15.
- The lock JPEG `game/art/concepts/character-1/neutral-locked.jpg` is the identity comparison. It is not an init image. Brief §6.3 and §6.3.1. Where the text and the JPEG disagree, the JPEG wins.
- Charlotte is an adult, 28. T1. Rating tag `sensitive`. Covered bust. Short dark navy hair, bangs, `tsurime`, closed mouth, royal-blue pillbox, brown fur collar, royal blue / gold / black. The full-body brief also wants a long coat, a frilled skirt that is longer on the left and shorter on the right, royal-blue gloves, and a heart-strap garter.
- Close-up working text: `game/tools/art/comfyui/prompts/character1/character1.portrait.t1.gemini1.json`. 1024×1344. OpenPose off. It is cel14 plus the hat-and-bow change (`small_bow, dark_blue_bow, hat_bow`, and the star/emblem/large-bow negatives).
- Full-body working text: `character1.portrait.t1.fb4.json` (fb5 and fb6 are the same text). 1024×1536. OpenPose attention at strength 0.55. Pose file `game/build/art_samples/poses/pose_attention_1024x1536.png`, drawn by a script that scales `pose_maps.py`. `long_coat` and `open_coat` are in the prefix. `asymmetrical_clothes` replaced `asymmetric_skirt`. The negative adds `short_coat, cropped_jacket, tunic`.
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

<!-- END gemini -->

<!-- BEGIN claude -->
### Claude

<!-- END claude -->

<!-- BEGIN codex -->
### Codex

<!-- END codex -->

<!-- BEGIN cursor -->
### Cursor

<!-- END cursor -->

<!-- BEGIN kimi -->
### Kimi

<!-- END kimi -->

<!-- BEGIN mistral -->
### Mistral

<!-- END mistral -->

<!-- BEGIN grok -->
### Grok

<!-- END grok -->
