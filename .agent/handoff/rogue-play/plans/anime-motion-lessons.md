# Anime motion lessons from @genkifine_hero

Research note, 24 Nov 2026, Europe/Lisbon. Guidelines, not rules. Read-only: no model downloads, installs, generations, or commits. Comparison videos from the source post were saved under `/workspace/motion-study/` for review (metadata and official thumbnails only; the videos were not watched).

---

## 1. What the creator posted

Afonso pointed at [this post](https://x.com/genkifine_hero/status/2124771431666049100) by 元気ファイン (@genkifine_hero), posted 23 Nov 2026 at 07:46 Europe/Lisbon. Profile: [x.com/genkifine_hero](https://x.com/genkifine_hero). Circle site: [genkifine.com](https://genkifine.com/) (a production diary for his games and image tests; no H3 video tutorial was found there). The account is not a model author. In a nearby reply he even said the names are confusing and he is not always sure which checkpoint he is on, or whether it is a LoRA.

The post is a same-seed comparison of three **MiniMax H3** finetunes / merges, not Wan, Hunyuan, FramePack, AnimateDiff, LTX, or ToonCrafter. Full text of the note (the short post cuts off before the last sentence):

> 話題の動画モデルの比較やってみた！！
> 女性の動きが得意そうなので、踊りやアクションを検証
>
> ▼比較モデル
> 左：10Eros-Max SingularityV2
> 中：10Eros-Max v1.0
> 右：Sulphur-3 raw（int8）
>
> ▼共通条件
> FL2VA（Firstのみ参照)／Euler 8ステップ／シード同じ／544×960／LoRAなし
>
> SingularityV2は動き激しいけど、プロンプト次第で制御すれば良いので一番普段使いできそうですな！

Translation, in substance: he compared trending video models because they seemed good at women's movement, and tested dance and action. Shared settings: **FL2VA with the first frame only** (no last frame), **Euler, 8 steps**, the **same seed**, **544×960**, **no LoRA**. His own take: SingularityV2 has more intense motion, but is the most usable day to day if you steer it with the prompt.

The next morning (23 Nov 2026, 22:13 Europe/Lisbon) he replied with the model links:

- 10Eros-Max SingularityV2 — [civitai.com/models/3019421](https://civitai.com/models/3019421/singularity-v2-x-10eros-max) (HF mirror: [OliviaRossi/Minimax-h3_Singularity-x-10Eros-Max_PRISM](https://huggingface.co/OliviaRossi/Minimax-h3_Singularity-x-10Eros-Max_PRISM))
- 10Eros-Max v1.0 — [huggingface.co/TenStrip/10Eros-Max](https://huggingface.co/TenStrip/10Eros-Max)
- Sulphur-3 — [huggingface.co/SulphurAI/Sulphur-3](https://huggingface.co/SulphurAI/Sulphur-3)

**Uncertain:** which exact SingularityV2 file he used. That Civitai page has several PRISM / PikaFlex / DMAD variants (int8 files on the HF repo are roughly 15–23 GB). He did not name a filename, sampler schedule, shift, or workflow JSON.

### 1.1 Media metadata (not a viewing report)

Three videos are attached. Each is a 1632×960 three-panel (544×3), 10.208 s, 243 frames, 24 fps time base (average 23.80 fps), H.264, no audio track. Official preview thumbnails (T1, suggestive; cleavage and midriff, nothing explicit in the stills):

1. Stage dance, camo crop-top and shorts, cap, long pale hair.
2. Theatrical dance, purple two-piece and veil, gold jewellery, opera house.
3. Sword-ready warrior, blonde, fur-trimmed armour, large sword in a desert stance.

A reply on the thread warned that the third clip may be showing more than the thumbnail. Treat those videos as possibly above T1. Do not use them as generation inputs.

### 1.2 What FL2VA and these models are

**FL2VA** is MiniMax H3's first-and-last-frame-to-video (and audio) mode. "First only" means image-to-video from a single start still, with the last-frame slot empty. Official H3 I2V is documented in [ComfyUI's MiniMax H3 guide](https://docs.comfy.org/tutorials/video/minimax/minimax-h3-native): native target around 1344×768, 24 fps, clips in a 4–15 s range, first frame resized to the canvas **without keeping aspect ratio** (so a mismatched canvas stretches the still). Community guidance for 10Eros-Max v1.0 is a first pass around **0.4–0.6 megapixels**; 544×960 is 0.52 MP, which fits that band.

The three checkpoints are all MiniMax H3 derivatives:

- **Sulphur-3** (FusionCow / SulphurAI) is an uncensored H3 finetune. The author used the **raw int8** file (no RL LoRA), likely `quantized/s3_raw_int8.safetensors` (~19.5–20.9 GB; sources differ slightly). The card's default recommendation is actually `s3.safetensors`, not raw.
- **10Eros-Max v1.0** (TenStrip) merges earlier 10Eros-Max betas with Sulphur-3 on an FL2VA hybrid. The card says it adapts to input images and poses, recommends 8–12 steps, and points at a two-pass workflow: [LokkenJP/TenEros_Max_optimized_learned](https://huggingface.co/LokkenJP/TenEros_Max_optimized_learned/tree/main/SampleWorkFlowTwoPassOptimized). Turbo is baked into several releases, which is why an 8-step Euler run can skip a separate turbo LoRA.
- **SingularityV2 × 10Eros-Max** is a community PRISM merge of Singularity v2 and 10Eros-Max (8-step turbo). Civitai's featured write-up suggests 8 steps, Euler / Beta57, 12/3 shift, no extra turbo LoRA. That shift was **not** stated in the X post, so it is inferred from the model card, not from the author.

Replies and quotes (other people, not the author): several viewers also found SingularityV2 the most dynamic; one long-time user said 10Eros-Max moves cleanly and is easy to use, while Sulphur-3 felt only "so-so" and, in another quote, "slow-mo, as it has been since the first one."

Related, but not this comparison: the author has also written about **P-H3-Image**, a still-image editor in the same family that can change poses from a standing illustration. His pinned post is a sprite-stacking game, not a motion method. A later "I'll definitely use this" reply to @studio_yebisu is about a Japanese voice model (Drama-3), not video.

No Civitai workflow, ComfyUI JSON, or blog with his exact graph was found. The practical recipe is: ComfyUI MiniMax H3 I2V template, swap in one of those checkpoints, first frame only, Euler 8 steps, ~0.5 MP, no LoRA.

---

## 2. How Project-Rogue-Play does clip animation today

Surveyed read-only on Linux-MSI-Carbon, main checkout `/home/pkhunter/Repositories/Repo/Project-Rogue-Play` (main at `0c14b6dd`, dirty only with unrelated agent briefs). Primary sources: `docs/planning/clip-lessons.md`, `.agent/workflows/clip-take.md`, `docs/planning/wan22-cel-prompt-guide.md`, `docs/planning/wan22-motion-guide-options.md`, `docs/planning/video-assets-roadmap.md`, `docs/planning/animation-approach-100.md`, `game/tools/art/comfyui/clip_run.py`, the clip sheets under `game/tools/art/comfyui/clips/`, and take records under `temp/renders/clips/`.

**Standard route** (owner decision 22 Nov 2026, decision 29 in the video roadmap): local **Wan 2.2 14B** fp8 I2V, Apache-2.0, already pinned in `models.lock.json`. Plain image-to-video first. **Fast 4-step** branch first (LightX2V distill LoRAs). The 20-step branch is only for keepers. First-and-last-frame is optional later, and only with an approved end still. Fun Control (pose / motion video) was tried and rejected.

**Typical take:** start from a locked still, short side 480 (so a 864×1152 card becomes **480×640**), **16 fps**, **4.0 s**, **65 frames** (`floor(4 * 16 + 1)`), static camera. A measured-cut idle keeper took about **60 s** of GPU time. Outputs are `.mp4` then looping `.ogv` for Godot.

Sheets already in the repo: measured-cut, strike, sparring-kiss, advance, block. Still examples: `art/concepts/cards/measured_cut-locked.jpg`, `strike-locked.jpg` (T1), `advance-locked.jpg` (T1), `block-locked.jpg` (T1), and `art/concepts/romance/seraphine-sabine/sparring-kiss.jpg`.

### 2.1 Why the clips have been doing poorly

From owner verdicts in `clip-lessons.md` (25 judged takes in the generated table: **1 keep, 3 maybe, 21 reject**) plus later strike-idle promotions on review montages:

- **Large body motion breaks the character.** Asking Wan for a full swing or attack distorted her on both branches: the fast branch went "point-cloud"; the 20-step branch wrecked face and body. Fun Control with a CMU strike guide was waived and still rejected ("terrible quality", awkward start pose). The sprint-25 guideline that followed was: do not ask Wan for large body motion; use it only for subtle loops on the locked still.
- **When motion is small enough to survive, it often has no intent.** Reject tags are dominated by *awkward* (13) and *aimless* (7): the blade wanders, she squats instead of cutting, a step reads as a retreat, the elbow looks dislocated on the backswing. The best attack so far (`step-thrust`) was only a maybe: dynamic, but the grip and body still felt off, and the face did not show effort.
- **Identity and props slip.** A random extra person walked into a parry take. Short daggers grew into long swords when the prompt said "short blade" and asked for a wide arc (cel prompt guide, Takes 1–3).
- **The 20-step branch is not automatically better.** The one measured-cut idle that was kept (`idle-alert`, seed 7, fast, "We finally have a winner!") had its 20-step counterpart rejected as stiff, unnatural arm pumping.
- **Tight prompts can freeze the clip.** "Too still" is a recorded reject; low flicker is not success.
- **Workarounds also stalled.** The 2D cut-out attack rig was later set aside (cut-out quality, not motion design). FX composited over a still idle was rejected because the hand did not travel with the swing.

In short: the current stack can hold a locked still, a static room, and a gentle idle. It has not delivered readable dance, slash, or other full-body action. That is exactly the class of motion the H3 comparison is about.

The video roadmap already reserved **Route C** as a pinned first-and-last-frame model (P1-C1 combat, P1-C2 romance), with an explicit owner-go before any download. FL2VA-first-only is a close cousin of that route: first frame only, no end still required for a first test.

---

## 3. Lessons that transfer

Guidelines, not rules.

1. **The gap looks like the motion model, not only the prompt.** Wan 2.2 14B plus LightX2V 4-step LoRAs is a good identity-preserving idle tool on this art. It has repeatedly failed at the dance and action the H3 finetunes were chosen for. A next experiment is more useful if it changes the generator family (or honestly records that a licensed alternative still cannot do it), rather than adding more Fun Control or 20-step Wan swings.
2. **Start from one strong first frame, and let the video model invent the in-betweens.** The comparison used FL2VA with the first frame only, no pose ControlNet, no last frame, no LoRA. Our Fun Control and unapproved end-still work fought the model and went badly. If a last frame is used later, it would still want an approved end still, as the current Route C plan already says.
3. **Keep the first test close to a known recipe.** Euler, 8 steps, no LoRA, same seed, about 0.5 MP, 24 fps, a few seconds to ten seconds. Iterate after a side-by-side, rather than inventing a hybrid graph on day one. A two-pass latent upscale (the Lokken 10Eros workflow) can wait until a first pass is readable.
4. **Match the still's aspect ratio, do not copy 544×960 blindly.** Official H3 I2V stretches the first frame to the canvas. Our card stills are 3:4 (864×1152), not 544×960 (17:30). A first pass around 0.4–0.6 MP in 3:4 (for example 576×768 or 640×864) would avoid that stretch. 480×640, which Wan uses now, is only 0.31 MP and sits under the H3 community band.
5. **Steer motion intensity with the prompt, not with extra adapters, on the first run.** That is the author's stated reason for preferring SingularityV2. Our own lessons already say tight wording can freeze a clip, and vague wording makes aimless motion. Name the beat (a cut, a step, a breath, a held kiss), lock prop length, and keep the camera still unless a move is asked for.
6. **Judge identity and props as strictly as motion.** A more dynamic model can also warp outfits, blades, and faces. Compare each take to the locked still, not only to "does she move."
7. **Game loops and showcase clips are different jobs.** Our pipeline wants a 4 s, 16 fps, seam-crossfaded `.ogv`. These H3 demos are ~10 s, 24 fps showcases with no loop. A first study can use 5 s at 24 fps (closer to our cells, cheaper than 10 s) and only later decide whether to loop, retarget, or keep H3 for longer presented shots.
8. **Compare fairly, on our stills.** A same-seed strip on someone else's dance still does not tell us whether Measured Cut's dagger, or Seraphine and Sabine, survive. If more than one model is tried, use the same first frame, seed, size, steps, and prompt.
9. **Leave GPU 0 alone unless asked.** On this machine at the time of the survey, GPU 0 (3090 Ti, 24 GB) still held the desktop ComfyUI on port 8188 (~16.4 GB). GPU 1 was almost idle (~0.3 GB used). The box has about 128 GB of system RAM (~85 GB free), which helps if H3 has to stream weights.

---

## 4. What fits 2× 3090 Ti (24 GB), and what is missing

A single 24 GB card can run H3 I2V at ~0.5 MP, but published 3090 measurements sit **tight against the VRAM ceiling** (often ~23–24 GB, with offloading). Typical public figures for ~960×544, 10 s, are on the order of **about 5 minutes** per clip, slower if weights spill to RAM. Two 24 GB cards help if the text encoder can live on one GPU and the diffusion model on the other, or if one card simply stays dedicated (GPU 1) while the other keeps the current ComfyUI session. This was not measured here.

ComfyUI on the machine is **v0.43.2**. Native MiniMax H3 I2V nodes have been in ComfyUI since much earlier (0.30). A jump to 0.44 would only be needed for later H3 helpers (latent upscaler, recast, and similar). That update would still need a separate go. One more uncertainty: Comfy-Org currently prefers `int8_convrot` when PyTorch is built with CUDA 13.0; `fp8_scaled` is the fallback. The 3090 Ti stack's CUDA/PyTorch build was not checked in this pass.

### 4.1 Already on disk (no download)

All under `/home/pkhunter/ComfyUI-Installs/ComfyUI/ComfyUI/models/`, and pinned in `models.lock.json`, Apache-2.0, recorded as ok for commercial use:

| File | Role | Size (on disk) |
| --- | --- | --- |
| `wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors` | Wan 2.2 I2V | 14 GB |
| `wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors` | Wan 2.2 I2V | 14 GB |
| `wan2.2_fun_control_high_noise_14B_fp8_scaled.safetensors` | Fun Control (rejected path) | 14 GB |
| `wan2.2_fun_control_low_noise_14B_fp8_scaled.safetensors` | Fun Control (rejected path) | 14 GB |
| `wan2.2_i2v_lightx2v_4steps_lora_v1_{high,low}_noise.safetensors` | 4-step turbo LoRAs | 1.2 GB each |
| `umt5_xxl_fp8_e4m3fn_scaled.safetensors` | Wan text encoder | 6.3 GB |
| `wan_2.1_vae.safetensors` | Wan VAE | 243 MB |

No MiniMax H3, 10Eros, Singularity, or Sulphur files were found in the ComfyUI model trees.

### 4.2 Would need a download (each one needs Afonso's go)

Plus a **licence decision first** — see §5. Sizes below are from public model cards and pack lists, and may move.

**Always needed for a local H3 I2V run**, from [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) or the same files elsewhere, MiniMax H3 Community License:

| File (typical names) | Role | Approx. size |
| --- | --- | --- |
| `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` (or the int8_convrot encoder) | Text encoder | ~16 GB (nvfp4 figure from secondary write-ups; not re-hashed here) |
| `minimax_h3_video_vae_int8_convrot.safetensors` | Video VAE | ~2.8 GB |
| `minimax_h3_audio_vae_fp32.safetensors` | Audio VAE (H3 graphs often expect it even if the comparison uploads had no audio) | ~0.6 GB |

**One motion checkpoint** (pick; turbo is already baked in the ones the author compared, so a separate 8-step turbo LoRA of ~2 GB is probably unnecessary):

| Checkpoint | Source | Approx. size | Notes |
| --- | --- | --- | --- |
| 10Eros-Max SingularityV2 (int8) | [Civitai 3019421](https://civitai.com/models/3019421/singularity-v2-x-10eros-max) / [OliviaRossi HF](https://huggingface.co/OliviaRossi/Minimax-h3_Singularity-x-10Eros-Max_PRISM) | ~15–23 GB depending on variant | Author's preferred "daily" model. Exact filename uncertain. |
| 10Eros-Max v1.0 (int8 / convrot) | [TenStrip/10Eros-Max](https://huggingface.co/TenStrip/10Eros-Max); int8 reputs include [cicalooo/10Eros-Max-h3-int8-convrot](https://huggingface.co/cicalooo/10Eros-Max-h3-int8-convrot) | fp16 listed around 40 GB in older betas; int8 size not verified this turn | Cleaner motion, less "wild," per some users. |
| Sulphur-3 raw int8 | [SulphurAI/Sulphur-3](https://huggingface.co/SulphurAI/Sulphur-3) `quantized/s3_raw_int8.safetensors` | ~19.5–20.9 GB | The right-hand model in the post. Viewers (and the author, relatively) were less impressed. Optional. |

A minimal SingularityV2 test is therefore on the order of **35–45 GB** of new files, plus a small official I2V workflow JSON. Optional extras: Lokken two-pass workflow (tiny), official 8-step turbo LoRA (~2 GB, only if a non-turbo base is chosen), Sulphur corrector (~8 GB, optional even on Sulphur).

Disk space and time aside, nothing in that list is "already here."

---

## 5. Licence (this is the blocker)

All of the models in the comparison are MiniMax H3 works or derivatives. The [MiniMax H3 Community License](https://huggingface.co/MiniMaxAI/MiniMax-H3/raw/main/LICENSE) (2 Aug 2026) grants rights **only in the Applicable Territory**. **Excluded territories include the European Union**, the UK, South Korea, and the USA. Portugal is in the EU, so the open-weight grant does not cover installing or running those weights here. Sulphur-3 and 10Eros-Max both say they inherit this licence; TenStrip also notes extra community-licence terms from LTX 2.3, Wan 2.2, and Krea 2 for "transferred character."

This is a report of the published text, not legal advice. Afonso should read the licence and the Acceptable Use Policy himself.

MiniMax's own [licence Q&A](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/docs/QA-about-License.md) says two documented paths:

- **Apply for a formal licence** (they point at [platform.minimax.io/h3-license](https://platform.minimax.io/h3-license)), granted only after they review the deployment and safeguards.
- **Use the MiniMax H3 API**, which they describe as globally available, because they keep the safeguards on their side. Cost, adult-content policy, watermarks, and whether that API is actually usable for this project's clips are **unchecked this turn**.

The Wan 2.2 stack already on disk is a different licence (Apache-2.0, with commercial use already recorded in the lockfile). It can keep producing idle loops without this decision. It is also the stack that has been failing at full-body action.

---

## 6. Proposed small test (only after the decisions in §7)

One prompt template, five clips, first-frame only. No T2 inputs. Use the locked still named in each row as the only start image. Camera still unless the motion slot asks otherwise. If the H3 path is not licensed, skip this table and stay on Wan; the lessons in §3.5–3.7 still apply to later Wan idles.

**Proposed defaults** (for approval, not a start order): ComfyUI H3 I2V template on **GPU 1**; **SingularityV2 int8** once a filename is chosen; **Euler, 8 steps, no LoRA**; **24 fps**, **5 s**; canvas **~0.5 MP in the still's aspect** (3:4 for the card stills); same seed across any model that is compared; audio off or discarded; no two-pass upscale on this round. Optionally re-run the same five first frames on Wan 2.2 (existing 4 s / 16 fps / 480×640 fast branch) as a control, knowing the settings are not identical.

### Template

`[STYLE_HOLD], [CAST_AND_IDENTITY], [MOTION], [CAMERA], [PROP_LOCK], [END_POSE]`

| Slot | What it is for | Suggested starting fill |
| --- | --- | --- |
| `[STYLE_HOLD]` | Keep the locked still's anime official-art look | Hold the first frame's line, colour, lighting, and costume; no style change |
| `[CAST_AND_IDENTITY]` | Who is on screen | The character name(s) and the two or three identity locks from that still (hair, eyes, signature accessory) |
| `[MOTION]` | The one beat | See the table. One action, readable intent, no second beat |
| `[CAMERA]` | Stop unwanted pans | The camera stays still |
| `[PROP_LOCK]` | Stop blade / cloth / body drift | Name the prop and its length or placement; "the dagger stays the same length" |
| `[END_POSE]` | Optional, first-frame-only runs can leave this light | Return close to the start stance if the take should loop later |

### Five-clip table

| # | Clip | First frame (locked still only) | `[MOTION]` | What it tests | Notes |
| --- | --- | --- | --- | --- | --- |
| 1 | Measured Cut idle, alert | `art/concepts/cards/measured_cut-locked.jpg` | A living idle: deeper breath, ponytail and blazer sway, a blade glint, a blink; stance, hands, and dagger stay fixed | Identity and style hold on a known Wan keeper | Control. If this drifts, the new model is not ready for harder beats |
| 2 | Measured Cut cut / thrust | same still | A short, readable knife attack or parry that matches the ready stance; no squat, no aimless flourish, no extra person | The beat Wan rejected (awkward, aimless, dislocated swing, prop stretch) | Highest value test |
| 3 | Strike, combat action | `art/concepts/cards/strike-locked.jpg` (T1) | A clear offensive beat with the arm and hand travelling through the swing | A second combat body, after the strike idles were liked | Keep the weapon length locked |
| 4 | Charlotte, teasing idle | `art/concepts/character-1/teasing-locked.jpg` (locked lead still) | Subtle allure motion in the existing pose: breath, hair, cloth; no new wardrobe | Identity on a non-card still, small motion only | Avoids asking for a dance the still does not support |
| 5 | Sparring kiss, held | `art/concepts/romance/seraphine-sabine/sparring-kiss.jpg` | A held two-shot: small shift of weight, hair, and hands; they stay two distinct people | Two-person identity and a romance cell already on a sheet | Harder; skip if the first four already fail identity |

Outputs would go under a new dated folder (decision 8). Each take would be shown full size, with an honest tier, and compared to its locked still. Existing Wan keepers stay in the tree; nothing is overwritten.

---

## 7. Open decisions

Nothing in §6 runs until these are answered, and until any download or API call has an explicit go.

1. **Licence path.** Apply to MiniMax for a formal H3 licence, consider the official API after reading its terms, or stay on the Wan 2.2 stack and treat this note as research only. This is the gate.
2. **If local weights are licensed: which SingularityV2 file** to fetch (the Civitai page has several), and whether to add 10Eros-Max v1.0 or Sulphur-3 raw int8 for a same-seed strip.
3. **Whether to include a Wan 2.2 control** on the same five stills, despite the fps / length / size mismatch.
4. **Canvas:** 3:4 at ~0.5 MP (recommended for our stills) versus a literal 544×960 copy of the post.
5. **Length:** 5 s at 24 fps (proposed) versus 10 s like the post, or 4 s to match current sheets.
6. **Sampler extras:** Euler only, as in the post, versus also trying the model-card 12/3 shift and Euler/Beta57 or Euler/Simple.
7. **GPU 1** for the test (proposed), leaving the running ComfyUI on GPU 0, versus some other split.
8. **Output folder**, and whether a later ComfyUI 0.44 update is in scope (not required for a basic I2V template).
9. **Audio** on, off, or generated and discarded.

No generation, pin, or download should start from this note alone.
