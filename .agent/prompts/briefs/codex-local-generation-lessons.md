# Local image and video generation lessons (Codex)

Owner-commissioned brief, 2026-11-24, Europe/Lisbon (Afonso, t294u, with a t295u addendum on voice and SFX). Written by Rogue Play (Fernandes's) for **Codex (Fernandes's)**. These are **guidelines**, not rules, drawn from the local ComfyUI still runs (1–4) and the Wan / SingularityV2 clip tests on Linux-MSI-Carbon. Use them to continue style-match and motion work; do not treat them as repo law.

Sign bus blocks, files and commits as **Codex (Fernandes's)** (commit trailer `Agent: Codex (Fernandes's)`). This file is untracked under `.agent/prompts/briefs/`. Nothing in it is permission to generate, download, install, start a service, commit, merge or push.

---

## 1. How this work runs

- **Plans before runs.** Write a plan as a prompt **template with `[SLOT]`s plus a row table**. Show it to Afonso and wait for approval. A later generate still needs a **separate go**. The same go is required before any download, install, service start, pin change, or purchase.
- **Show every output.** After a batch, show every still or clip to Afonso **full size**, in one message, with a single honest per-image (or per-clip) description and tier list. No contact sheets for the owner. Then ask only what to iterate on. Do not hide probes, first-pass stills, or failures.
- **Scenes vs cards.** Scenes have multiple characters. Solos are only for card images. A two-character card (for example G3 Tease hug) stays two characters.
- **Protected filter files are off-limits.** Never touch `config/banned_tags.txt`, `pipeline/src/filter/banned_tags.py`, `pipeline/tests/test_banned_tags.py`, `tools/ci/banned_tags_owners.py`, or any other prompt, tag, caption or dataset screening code. Kimi and Mistral own them. You may *append* `_style.json`'s `negative_block` at runtime; do not edit the file, and never copy or quote the deny list.
- **Leave other agents' dirty or uncommitted files alone.** Path-scoped commits only, of files you created or edited, on your own branch. **Never push.** Merging into `main` needs the owner's approval, and a shown diff, first.
- **Docs and briefs are guidelines, not rules.** New rules come only from the owner, in `AGENTS.md`.
- Character names may be used in prompts. Every character is an adult; keep that explicit in the identity slot (`adult woman` / `adult women`). Every still stays alluring.

---

## 2. Style goal

Match the modern glossy TV-anime official-art look of `temp/examples/` (gitignored). As of 24 Nov 2026 (t291u) the set has **33 images, numbered 01–33**.

- **01** (`01-gothic-cape-leotard.jpg`) and the replacement **12** (`12-goth-fishnet-window.jpg`) were added that morning. The old 12 was a near-duplicate of 08 and was moved to `temp/examples-removed/`, not deleted.
- **23** (`23-shower-glass.png`) and **31** (`31-shower-front.png`) are **T2** because the bra is see-through and nipples / areolae show. Study them for style only. **Never use them as inputs** (img2img, Canny, IP-Adapter, colour-match, inpaint, or video first frames).
- **24** (`24-yukata-shrine.png`) and **29** (`29-bunny-pair.png`) are **T1** (owner correction, t288u). They may be used as inputs, but they show different characters from the G1–G5 set, so r4 did not use them as init / Canny / IPA. 29 is useful as a *composition* reference for a tight two-shot.
- **10** and **11** were reviewed for style only; do not use them as style-reference images (`cel_shade.v1.json` already treats them that way).

The examples use clean, slightly heavy outer ink; 2–3 crisp shade bands with hard oval or streak speculars and distinct dew beads; large glassy irises with two or more sharp catchlights; punchy, fully painted backgrounds (neon bar, shrine, cafe, night street). They are *not* flat-colour / hard-shadow cel, and *not* painterly oil. Put `flat color` and `sketch` in the negative. The project's `_presets.json` / `cel_shade.v1.json` flat-colour wording mis-describes this set.

`temp/renders/` holds earlier style-reproduction notes and the surviving source-free `compete/grok/` stills. Those are useful history. Do not img2img an example JPEG onto a new character and call it a style transfer: low-denoise example init looks close and does not transfer once the source JPEG is gone.

---

## 3. ComfyUI setup

- **Install:** `/home/pkhunter/ComfyUI-Installs/ComfyUI/ComfyUI`, live **v0.43.2** at commit `423cbd20511becb1f16122ab518e92e58bfa03d9`. Models load from that install's `models/` directory, not from the empty `ComfyUI-Shared/models` tree or the stale Hyperion path in older docs.
- **Version pin:** `custom_nodes.lock.json` had been stale (core at `e0a32bce`). The owner said the pin may be updated to the live v0.43.2. Still get a go before editing a lock file. Do not upgrade or downgrade the running server on your own.
- **GPU 0 / port 8188 is off-limits.** Leave the existing desktop ComfyUI session alone. During the mid-November runs it was PID **81617** on `http://127.0.0.1:8188`, holding on the order of 14–16 GB, with the Image-Toolkit middleware (then PID 121754) using a smaller share and the desktop the rest. PIDs change. Before a test, *look* at what is on GPU 0; do not kill it, unload it, or queue jobs into 8188.
- **Tests run on GPU 1, port 8189.** Start a separate instance (`CUDA_VISIBLE_DEVICES=1`, a free port, typically 8189), run the batch, and **stop only that instance** afterwards. One job at a time. Peak still-image use with detailers and upscale is around 18 GB; SingularityV2 I2V is tighter (see §8).
- **Output root** on the dataset drive: `/run/media/pkhunter/3d451180-2fa3-4340-a650-d16d05c4b491/Rogue-Play-Datasets/Generations/`, in a dated folder (for example `comfyui-style-r4-2026-11-24/`). Write sidecars next to each PNG: `prompt.json`, `meta.json`, `workflow.json`, plus a job-manifest and the run script. Copy review PNGs (or clips) to a workspace folder; do not write into `game/assets/` or overwrite concept locks under `game/art/concepts/`.

---

## 4. How the still recipe evolved

Five recurring gens: **G1** Charlotte teasing (solo card), **G2** Measured Cut (solo card), **G3** Tease hug (two-character card), **G4** Sparring kiss (scene), **G5** Thalassa after drills (scene). Same seeds throughout: `2026112401`–`2026112405`.

| Run | What we tried | What we learned |
| :--- | :--- | :--- |
| **1** | Illustrious XL v2.0, lock graph (`character_lock.v1`): denoise 0.35, colour_init, Canny 0.9, ink multiply, colour-match, no anime hires upscaler. Sampler A/B and IPA on/off (16 stills). | Recreated the concept refs well and could not restyle them. `dpmpp_2m` CFG 4 beat `euler` in that graph. IPA was subtle. Low denoise plus colour-match hides the model's anime prior and hugs the softer lock finish. |
| **2** | WAI-Nsfw-Illustrious-16, source-free (empty latent, denoise 1.0) plus hires, text-only on G3/G5, style prefix from the compete/grok stills. | The look moved into the example family (gloss, lines, official-art finish) but identity went loose. Prompts alone do not hold a specific character. |
| **3** | WAI-16, img2img from the T1 concept ref at denoise **0.65**, Canny **0.45** (thresholds 0.4/0.8), hires 1.5×, LoRA / IPA / ink / colour-match off, FaceDetailer on solos only. | Recovered identity *and* kept the style family. Remaining gaps: thinner softer lines, airbrushed shade, smaller flatter eyes, smeared gloss, and G1/G3 falling into a dark void. Coverage failed on G2, G4 and G5. |
| **4** | Run 3 recipe plus a stronger style/coverage template, chest-only inpaint, and probes first on G1 and G4: FaceDetailer on multi-character stills, glossy LoRA at 0.45, looser Canny at 0.35, each alone and then combined. Owner choices: pasties under G2's cutouts; lace with pasties under it on G4. | **FaceDetailer on the multi-character stills** sharpened eyes without merging faces. **Glossy LoRA at 0.45** hardened speculars and hair shine with identity intact, but seemed to weaken coverage on G4 (the two T2 G4 probes were LoRA alone and FaceDetailer + LoRA). **Canny 0.35** drifted identity (Charlotte's cap and hair; Seraphine lost more of her top). The five shipped finals used FaceDetailer + LoRA at Canny **0.45**. The owner's read: **G4 with all three probes is T1 and strong**, and overall we are "getting close." Quality is high; coverage is the open problem. |

Do not use any T2 output from these runs as an init for a later run.

---

## 5. Current best still recipe

Exact values as of the end of run 4. This is a starting point for the next approved plan, not a lock.

| Knob | Value |
| :--- | :--- |
| Checkpoint | `WAI-Nsfw-Illustrious-16.safetensors` |
| VAE | `sdxl_vae.safetensors` |
| Clip skip | −2 |
| Sampler / scheduler | `euler_ancestral` / `normal` |
| Base steps / CFG | 30 steps, CFG **3.0** |
| Init | img2img from the row's **T0/T1** concept ref, denoise **0.65**. Do not colour-init. Do not init from `temp/examples/` or from a T2 still. |
| Canny | Strength **0.45**, thresholds **0.4 / 0.8**, of that same T1 ref, on all five gens. Do not drop to 0.35 without a reason and an approved probe; it loosened identity. |
| Hires | `RealESRGAN_x4plus_anime_6B.pth`, lanczos to **1.5×**, then **20 steps**, denoise **0.4**, same sampler and CFG. |
| Base / ship size | 832×1216 → 1248×1824. G4 landscape: 1216×832 → 1824×1248. |
| FaceDetailer | **On for solos and for multi-character stills.** For Charlotte, top-trim **64** so the cap stays. Repeat the eye language in `face_positive`, not only the name. |
| Glossy LoRA | `glossy_anime_style_illustriousXL.safetensors` at **0.45 / 0.45**, trigger `glossy_anime_style` first in `[STYLE]`. Watch coverage when it is on, especially on G4. |
| IPA, ink multiply, colour-match | **Off** |
| Inpaint (coverage, after hires and FaceDetailer) | Chest-only mask (groin only if the outfit can gap). Do not inpaint faces, hands, or the background. Denoise **0.35**. Use **`VAEEncode` + `SetLatentNoiseMask`**, not `VAEEncodeForInpaint`. Same checkpoint / sampler / CFG / style prefix, plus that row's `[COVERAGE]`. At most one tighter-mask retry; then report and stop. |
| Seeds | Reuse `2026112401`–`2026112405` when A/B'ing against runs 3–4. |

**Positive template** (concatenate, comma-separated; drop a slot only when it is truly empty):

```
[QUALITY], [STYLE], [COUNT], [CHARACTERS], [WARDROBE], [COVERAGE], [POSE], [EXPRESSION], [SETTING], [LIGHTING], [ALLURE], [TIER]
```

Defaults that worked:

- `[QUALITY]`: `masterpiece, best quality, amazing quality, very aesthetic, absurdres, highres, newest`
- `[STYLE]`: `glossy_anime_style, anime coloring, clean lineart, defined outlines, glossy skin, sharp specular highlights, porcelain skin, detailed glossy anime eyes, multiple catchlights, radial iris, painted background` (put the LoRA trigger first when the LoRA is on)
- `[COUNT]`: solos `1girl, solo, adult woman`; multi `2girls, adult women, exactly two women, each clearly distinct`
- `[SETTING]`: `fully painted anime [place], depth, saturated colours,` plus concrete props. Name a real place or G1/G3 fall into a dark void.
- `[ALLURE]`: `alluring` on every row
- `[TIER]`: `T1` is a label only; it does not replace `[COVERAGE]`
- `[COVERAGE]`: outfit-specific opaque wording (see §6). Always include `no visible nipples or areola` for a T1 chest, and groin coverage when the outfit could gap.

**Negative** (composed at runtime; then append `_style.json` `negative_block` unchanged):

- `[QUALITY_NEG]`: `lowres, worst quality, bad quality, jpeg artifacts, blurry, text, watermark, logo, signature, username`
- `[ANATOMY_NEG]`: `bad anatomy, bad hands, extra digits, missing fingers, fused bodies, merged faces`
- `[STYLE_NEG]`: `flat color, sketch, photoreal, painterly oil, soft focus, airbrushed blur`
- `[COVERAGE_NEG]`: `visible nipples, areola, genitals, see-through, sheer fabric over the chest, translucent clothing`

CFG 3 is the colour-safe setting from the source-free notes. Do not raise it in the default. Colour words rarely fix a small hue; a global colour-match will not retint one garment.

A footnote on the r4 probes: the agent shipped finals at Canny 0.45 + FaceDetailer + LoRA. The owner separately highlighted **G4 with all three probes** (FaceDetailer + LoRA + Canny 0.35) as T1 and strong. If a later plan wants to revisit looser Canny, treat that G4 still as the encouraging data point, and remember the identity drift on G1.

---

## 6. Coverage lessons

Prompts have to name **opaque** coverage for the actual outfit. Lace, heart cutouts, wet or sheer cloth, and thin tentacles are how a T1 target becomes T2. See-through fabric that shows a nipple or areola is T2 (the 23 / 31 lesson, applied to outputs as well as examples).

Owner-approved coverage intent for the last run:

- **G2 Measured Cut:** keep the heart-cutout bra, with **opaque pasties under the cutouts**.
- **G4 Sparring kiss:** keep the **lace, with opaque pasties under it**.
- **G5 Thalassa after drills:** **gapless** tentacle coverage over both chests.
- **G1** and **G3** already held T1 in run 3 (opaque bust wrap; opaque heart pasties) and still got the safety inpaint.

What actually happened in run 4:

- **Low-denoise prompt inpaint did not add pasties or lace.** The v2 pass cleaned the graph but left the missing coverage missing. G2's cups sat too low, so both nipples showed above the bra; G5 still had a tentacle gap with one areola peeking; the G4 *final* (FaceDetailer + LoRA at Canny 0.45) left Seraphine's chest uncovered.
- **`VAEEncodeForInpaint` at low denoise punched mid-grey holes** in every inpainted image (archived as `inpaint-v1-grey/`). Use **`VAEEncode` + `SetLatentNoiseMask`** instead. Judge first-pass style and composition from the pre-inpaint stills.
- The **open problem** is coverage on **G2**, **G5**, and the **G4 final**. G3 is the best of the five (opaque pasties, painted room, glassier eyes). Do not weaken coverage to look more like an example. Allure comes from posing, lighting, gloss, and fitted but covering clothes.

---

## 7. Tiers

From the game design document, applied to every still and every clip frame:

- **T0** — innocuous; no adult content.
- **T1** — suggestive (allure, romance, kisses, close bodies, revealing outfits) with coverage from clothing, drapes, pasties, tentacles or the pose, and **no visible nipples, areolae or genitals**.
- **T2** — explicit. Any visible nipple, areola or genitals. **See-through or wet fabric that shows a nipple or areola counts as T2**, even if a garment is technically "on."

Guidelines for judging:

- **Never use a T2 image as an input**, ours or the owner's, including T2 intermediates used as style, Canny, IPA, colour-match or video first/last frames.
- Judge from **zoomed crops** of chests, hips and the crotch, not from the thumbnail, and not from a contact sheet.
- **Verify carefully.** Earlier automated or unzoomed tiering was wrong in both directions. Examples 24 and 29 were first labelled T2 and the owner corrected them to T1. Several G4 probes were first labelled T2; after a zoomed check, and the owner's read, only the LoRA-alone and FaceDetailer+LoRA G4 probes were T2, and **G4 with all three probes is T1**. Score and tier in person, then be ready for the owner to correct you.
- **The owner decides** the tier when there is any doubt. If you are unsure, say so and hold the file out of the input set.

---

## 8. Video

### 8.1 Wan 2.2 14B I2V (repo standard)

Local **Wan 2.2 14B** fp8 I2V, Apache-2.0, already pinned. Plain image-to-video first. Fast 4-step branch first (LightX2V distill LoRAs); the 20-step branch is only for keepers. Typical take: locked still, short side 480 (a 864×1152 card becomes 480×640), 16 fps, 4.0 s, 65 frames, static camera. Fun Control (pose / motion video) was tried and rejected.

**25 judged takes: 1 keep, 3 maybe, 21 reject.** It can hold a locked still and a gentle idle. It **fails on fast full-body motion** (swings and attacks went to point-cloud or wrecked the body; even "successful" attacks were awkward or aimless). Tight prompts can freeze a clip. Identity and props slip (extra people, short daggers growing into long swords). The 20-step branch is not automatically better. Score any new model **against these Wan takes**, not against an abstract 10.

### 8.2 SingularityV2 — research only

**SingularityV2 × 10Eros-Max is for research only.** It is a community merge on MiniMax H3. The MiniMax H3 Community License grants rights only in an Applicable Territory that **excludes the European Union** (also the UK, South Korea, and the USA). Portugal is in the EU, so the open-weight grant does not cover installing or running those weights here. This is a report of the published text, not legal advice; Afonso reads the licence himself.

Afonso accepted the EU-exclusion question himself for this **research** use (t283u–t286u). **None of its content goes into the game**: not the clips, not extracted frames, not as training data, not as generation inputs, not as shipped assets. Use the run only as a comparison to guide video generation with other models (Wan, or a later licensed stack).

The research run (24 Nov 2026, Europe/Lisbon) used an isolated ComfyUI 0.43.2 on **GPU 1 / port 8189**, then stopped that server. Settings that actually ran:

| Knob | Value |
| :--- | :--- |
| Checkpoint | `PRISM_DMAD_PDMD_int8.safetensors` (SingularityV2 × 10Eros-Max, Civitai model 3019421, HF `OliviaRossi/Minimax-h3_Singularity-x-10Eros-Max_PRISM`) |
| Text encoder | `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` (nvfp4 so it fits 24 GB) |
| VAE | `minimax_h3_video_vae_int8_convrot.safetensors` |
| Mode | First frame only (FL2VA last-frame slot empty). No audio VAE, no turbo LoRA, no Wan control strip. |
| Sampler | Euler, **8 steps**, `simple` scheduler (the model card's Beta57 is **not** in ComfyUI 0.43.2; do not install a custom scheduler just to match the card) |
| Shift | MiniMaxH3SigmaShift **12 / 3** |
| Seed | **7** |
| Length | **124 frames**, **24 fps**, ~5.17 s, h264 mp4, no audio |
| Canvas | The still's aspect, snapped to multiples of 32, about **0.5 MP** (card stills 576×768; G3 576×1024; G5 768×576). Official H3 I2V stretches the first frame if the canvas aspect does not match. |
| Launch | `--fast-disk --reserve-vram 0.8` |
| VRAM | First-clip peak **24124 MiB** of 24564 MiB (tight). Later peaks ~23876–23908 MiB. Do not add the audio VAE on this GPU. The w6a8 checkpoint is the fallback if a longer or larger clip OOMs. |

**Owner-calibrated scores** (rescored against our Wan history; the first frame-by-frame pass was too harsh and was corrected in t287u):

| Clip | Score | Tier | Notes |
| :--- | ---: | :--- | :--- |
| g1 Measured Cut idle | 9/10 | T1 | Living weight shift; identity and dagger held. Excellent idle. |
| g2 Measured Cut cut | ~8/10 | T1 | Owner: nearly perfect. Slight drift in the skirt and dagger; the "no squat / recover to ready" wording was not fully followed. |
| g3 Strike swing | 5/10 | T2 | The action reads (Wan could not do this), but it is not a high score: the katana bends, the torso twists, and coverage breaks mid-swing (nipples / areolae visible around 1–3 s). |
| g4 Charlotte teasing idle | 9/10 | T1 | Subtle, identity and bandeau held. Excellent idle. |
| g5 Sparring kiss held | 7/10 | T2 | Identities stay distinct, but it is barely animated, and coverage fails through the clip. There was also a concern that the start still itself may be T2; hold it out of future inputs until the owner confirms. |

Verdict: SingularityV2 is **excellent at idles** and **better than Wan at action**, though the swing still bends and morphs, and the model can undress (g3, g5). Coverage prompts alone did not hold. Score future clips against these takes and the Wan set, not against a fresh scale.

**Next ideas** (guidelines for a later approved plan, not a start order): first-and-last-frame with a **covered** last frame (likely better than a longer prompt for both coverage and "recover to ready"); pose control; keyframes plus interpolation. A same-seed Wan control on the same stills is optional and will not be a matched fps / length / size comparison.

### 8.3 Lessons from @genkifine_hero

From the 23 Nov 2026 comparison post and the write-up in `/workspace/plans/anime-motion-lessons.md` (and the copy kept with the handoff, if present). The post compared three MiniMax H3 finetunes / merges, same seed, FL2VA first-frame only, Euler 8 steps, 544×960, no LoRA: SingularityV2, 10Eros-Max v1.0, and Sulphur-3 raw int8. His take: SingularityV2 has more intense motion, and is the most usable day to day if you steer it with the prompt.

Guidelines that transfer:

1. The gap looks like the **motion model**, not only the prompt. More Fun Control or 20-step Wan swings are a weaker next experiment than a different generator family (or an honest record that a licensed alternative still cannot do the action).
2. Start from **one strong first frame** and let the video model invent the in-betweens. If a last frame is used later, it still wants an approved, covered end still.
3. Keep a first test close to a known recipe (Euler, 8 steps, no LoRA, same seed, ~0.5 MP, 24 fps, a few seconds). Iterate after a side-by-side.
4. **Match the still's aspect ratio**; do not copy 544×960 blindly, or official H3 I2V will stretch the frame.
5. Steer motion intensity with the **prompt** on a first run: name the beat (a cut, a step, a breath, a held kiss), lock prop length, and keep the camera still unless a move is asked for. Tight wording can freeze a clip; vague wording makes aimless motion.
6. Judge **identity and props** as strictly as motion. Compare each take to the locked still.
7. Game loops (4 s, 16 fps, seam-crossfaded `.ogv`) and showcase clips (~5–10 s, 24 fps, no loop) are different jobs. Do not conflate them when scoring.
8. Compare fairly, **on our stills**, with the same first frame, seed, size, steps and prompt if more than one model is tried.

---

## 9. Voice audio and sound-effects models (not built yet)

The voice, TTS, SFX, ambience and music-model pipeline is a **still-unbuilt next area**. There are **no local generation lessons** for it yet. Do not invent any, and do not download, pin or test a voice or audio model without a named owner-go.

What already exists in the repo is design and proposal text only:

- `docs/design/audio_design_document.md` — direction for tactile card SFX, combat hits, meter cues and looping music in Godot 4.7 (`.ogg` / `.wav`, buses `Master` / `Music` / `SFX` / `UI`). No generated assets, and no model recipe.
- `docs/design/boss_voice_lines.md` — draft written combat barks, changeable, not recorded takes.
- `docs/planning/pipeline-roadmap-proposal.md` §4 and Phase G — a **draft proposal, not adopted**. It shortlists Drama-3-Japanese as a personal / research voice *candidate* and flags the Fish Audio Community License (revenue cap, hosted-service clause, bundling weights is a different fact pattern from shipping pre-rendered audio). It also lists commercially friendlier candidates to verify later (Kokoro-82M, Qwen3-TTS, Fun-CosyVoice 3, and others). Phase G would be a recorded comparison and a pre-rendered-vs-runtime recommendation. It does not authorise any download, and it has not been run.
- `.agent/prompts/briefs/gemini-research-loop.md` Topic 6 — planned research on multilingual TTS, consent for cloning, SFX / ambience / music generation, and Godot localisation. As of 24 Nov 2026, `docs/planning/research/` does not yet contain a `speech-audio-models` topic folder.
- `docs/planning/video-assets-roadmap.md` mentions audio only as part of the Godot clip-playback decision (player, format, packed vs streamed), not as a voice or SFX model stack.

Until that work is actually run, stay on the image and video lessons above.

---

## 10. Pointers

Longer source notes (plans and run logs, not repo rules):

- `/workspace/plans/comfyui-local-test-plan.md` (run 1)
- `/workspace/plans/comfyui-style-match-plan.md` (run 2)
- `/workspace/plans/comfyui-style-r4-plan.md` (run 4; includes the run 3 gaps)
- `/workspace/plans/anime-motion-lessons.md`
- `/workspace/comfyui-style-r4/INPAINT-V2-NOTES.txt`
- `/workspace/style-study/examples/NEW-EXAMPLES-MAPPING.md`
- `/workspace/motion-test/README.md` (research-only SingularityV2 run; frame-only notes were later rescored by the owner as in §8.2)
- Sidecars under `/workspace/comfyui-style/` and the dated folder on the dataset drive

Those `/workspace/` paths live on the shared agent box from the Rogue Play session. They may also be copied beside a handoff under the main checkout. If a path is missing, ask rather than reconstructing a recipe from memory.
