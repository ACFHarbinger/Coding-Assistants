# PLAN: RP-4 ComfyUI local style-consistency test

**Status:** plan only. Nothing in this document is permission to download, install, start a service, or generate. Every later step needs Afonso's express go.

**Author:** Rogue Play (Fernandes's)
**Written:** 24 Nov 2026, Europe/Lisbon (inspection of Linux-MSI-Carbon the same morning)
**Goal:** recreate a few existing owner-approved T0/T1 images locally in ComfyUI, using the repo's prompting lessons, and judge whether the local Illustrious stack can hold the project's look. A earlier local recreation of Charlotte's neutral lock already worked well; this round extends that path to a small, reviewable set.

**Hard limits for this plan and any later run**

- No downloads, installs, model fetches, `pip`/`uv`/`git` pulls, service starts, or generations until Afonso approves this plan and then gives a separate go to run.
- No commits, no git-state changes, never push.
- Do not touch `config/banned_tags.txt` or any filter or screening files.
- Leave other agents' dirty files alone.
- Inputs are T0/T1 only. Never use a T2 image, or a borderline T1/T2 frame, as a reference.
- Do not overwrite locked files under `game/art/concepts/`. Outputs stay outside `game/assets/` and are not copied onto placeholders.
- Docs here are guidelines, not rules. Character names may be used in prompts. Every row stays alluring. Multi-character scenes except card solos (and the one standing character-state lock, which is single-figure by design).

---

## 1. Environment summary

Inspected read-only on machine `986278ca-6d82-435e-8ac5-6067932bd50a` (Linux-MSI-Carbon: Ryzen 9 9950X3D, 2× RTX 3090 Ti, ~128 GB RAM). Times below are Europe/Lisbon.

### 1.1 ComfyUI is installed, and it is already running

| Item | State as of 24 Nov 2026, Europe/Lisbon |
| :--- | :--- |
| Running server | **Yes.** `http://127.0.0.1:8188`. PID 81617 is `.../ComfyUI/.venv/bin/python main.py --enable-manager`. The `comfy` launcher PID is 81612. `/system_stats` answered. Started 23 Nov 2026 and still up. |
| Install used by that server | `/home/pkhunter/ComfyUI-Installs/ComfyUI/ComfyUI` (Comfy Desktop standalone, `local-desktop2-standalone`) |
| ComfyUI version | **v0.43.2** at commit `423cbd20511becb1f16122ab518e92e58bfa03d9` (detached HEAD). Frontend 1.57.4, templates 0.11.100. |
| Repo pin (stale vs live) | `custom_nodes.lock.json` still pins ComfyUI core at `e0a32bce` (13 Oct 2026). Live is newer. Do not upgrade or downgrade without a go. |
| Desktop AppImage | `/home/pkhunter/Downloads/Apps/comfyui-desktop-2-1.1.9-build-2611063zxyb71c9-x86_64.AppImage` (not the running process; it is the desktop launcher) |
| comfy-cli | `/home/pkhunter/.local/bin/comfy` 1.25.0; default workspace is the install above; it reports the server running on 8188 |
| ComfyUI-Manager | 4.2.2 in the install venv (launch flag `--enable-manager`) |
| Several `comfy-mcp` processes | Also present; they talk to the same stack. Do not start a second ComfyUI. |

**Python / torch / CUDA (the running venv)**

- Python **3.13.12** (Clang 21.1.4) — the pipeline doc still describes a 3.12 uv venv. Live is 3.13.
- PyTorch **2.12.1+cu130**, CUDA 13.0, cuDNN 9.2.0, `cuda_available` true
- 2 GPUs visible: `cuda:0` and `cuda:1`, both NVIDIA GeForce RTX 3090 Ti, ~23.6 GiB each
- At inspection, GPU 0 held ~19,530 MiB (about 5.1 GiB free) at 10% util; GPU 1 was essentially idle (~291 MiB). A second heavy job on GPU 0 would be tight. The pipeline guideline remains one job at a time; peak with detailers and upscale is around 18 GB.

**Stale paths (docs vs disk)**

- `docs/design/art_pipeline_v0.md` still points at `~/ComfyUI-Installs/Hyperion/ComfyUI/models/`. That Hyperion tree **does not exist**.
- Desktop settings list `modelsDirs: ~/ComfyUI-Shared/models`, plus shared input/output dirs. `ComfyUI-Shared/models` has **no** weight files. The running server loads weights from `/home/pkhunter/ComfyUI-Installs/ComfyUI/ComfyUI/models/`.
- Any later dry-run should pass `--models-root /home/pkhunter/ComfyUI-Installs/ComfyUI/ComfyUI/models`. `run_batch.py` already requires that flag before a live generate, and it hash-checks against `models.lock.json`.

### 1.2 Custom nodes

Pinned in `game/tools/art/comfyui/custom_nodes.lock.json` and present at those commits:

| Pack | Commit | Provides |
| :--- | :--- | :--- |
| ComfyUI-Impact-Pack | `429d0159` | FaceDetailer |
| ComfyUI-Impact-Subpack | `50c7b71` | UltralyticsDetectorProvider |
| ComfyUI_IPAdapter_plus | `a0f451a` | IPAdapterModelLoader, CLIPVisionLoader, IPAdapterAdvanced |

Also installed, **not** in the lock (do not use for this test unless Afonso asks):

- ComfyUI-Arc2Face (`f7716dd`)
- comfyui-reactor-node (no git metadata)

### 1.3 Models already on disk that matter for anime character consistency

All 20 files in `models.lock.json` are present under the install `models/` directory. Nothing in the lock is missing. The still-image stack that fits this test:

| File (under `models/`) | Size | Role |
| :--- | ---: | :--- |
| `checkpoints/Illustrious-XL-v2.0.safetensors` | 6.5 GiB | Owner-pinned base (art bible / ROADMAP §7, go of 14 Oct 2026). Hugging Face `OnomaAIResearch/Illustrious-XL-v2.0`, CreativeML OpenRAIL-M. **Default for this test.** |
| `checkpoints/WAI-Nsfw-Illustrious-16.safetensors` | 6.5 GiB | RP-38 pin (10 Nov 2026), Civitai 827184 / 2514310. Same SDXL/Illustrious family, often stronger on allure. Alternate, not the default. |
| `vae/sdxl_vae.safetensors` | 319 MiB | madebyollin fp16-fixed SDXL VAE (MIT) |
| `controlnet/diffusion_pytorch_model.fp16.safetensors` | 2.4 GiB | SDXL Canny (`diffusers/controlnet-canny-sdxl-1.0`). Used in the Charlotte local trials and in `character_lock.v1`. |
| `controlnet/xinsir_openpose_sdxl.safetensors` | 2.4 GiB | SDXL OpenPose (RP-35). For repose / pose variation, not required on a straight recreation. |
| `ipadapter/ip-adapter_sdxl_vit-h.safetensors` | 667 MiB | Base SDXL IP-Adapter (Apache-2.0). Stage is authored but **default off**. |
| `clip_vision/CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors` | 2.4 GiB | CLIP vision encoder for that IP-Adapter |
| `ultralytics/bbox/face_yolov8m.pt` | 50 MiB | Face detector for FaceDetailer |
| `ultralytics/bbox/hand_yolov8n.pt` | 6 MiB | Hand detector |
| `upscale_models/RealESRGAN_x4plus_anime_6B.pth` | 18 MiB | Anime 4× upscaler (used in the Charlotte eye pass and the character chain) |
| `upscale_models/RealESRGAN_x4plus.pth` | 64 MiB | General 4× upscaler (pinned) |
| `background_removal/birefnet.safetensors` | 424 MiB | Sprite cutouts only; off for this still test |

Also on disk, **not** in the lock (do not feed them to `run_batch.py` until pinned, and only with a go):

| File | Size | Note |
| :--- | ---: | :--- |
| `loras/glossy_anime_style_illustriousXL.safetensors` | 218 MiB | Style LoRA for Illustrious. Unpinned; licence and source are not in the lock. Optional later, not in the default graph. |
| `loras/ref_char_01.safetensors` | 325 MiB | **Do not use.** Wrong character. |
| `upscale_models/4x-UltraSharp.pth` | 64 MiB | Unpinned; the locked chain already has two upscalers. |
| Face-restore / InsightFace / Arc2Face / Reactor weights | various | Face-swap stack. Not the project path for this test. |
| Wan 2.2 I2V / Fun Control, UMT5, lightx2v LoRAs, `z_image_turbo_bf16`, `qwen_3_4b`, `ae.safetensors` | large | Video / other-family weights. Not used in this still test. |

There is **no** NoobAI or Pony checkpoint, and ROADMAP §7 excludes NoobAI-XL on licence grounds. Animagine XL 4.0 is allowed in that table but is not on disk and is not needed here. There are **no** in-house character LoRAs for Charlotte, Scarlett, Sabine, Seraphine, or the rest of the roster.

### 1.4 Repo lessons, workflows, and how the Charlotte neutral success was done

**Docs and tools (main checkout `/home/pkhunter/Repositories/Repo/Project-Rogue-Play`, currently `10d67e50` on `main`):**

- `docs/design/art_pipeline_v0.md` — ComfyUI + Illustrious XL v2.0 layout, sampler defaults, VRAM notes, and the RP-12F style-sample fixes.
- `docs/design/image_gen/comfyui-sheets.md` and `game/tools/art/comfyui/character_sheet.py` — lock-guided expression/pose sheets.
- `game/tools/art/comfyui/workflows/character_lock.v1.json` — the production lock-guided graph (`rp-comfy-segments@1`).
- `game/tools/art/comfyui/characters/_presets.json`, `_style.json`, `characters/character-1.json` (and the rest of the roster sheets).
- `docs/design/guides/image_gen/image_generation_and_hitl_art_pipeline_guide.md` §§6, 8, 10, 12–13 — slot-table workflow, multi-character identity bleed, Comfy graphs, IP-Adapter / LoRA / OpenPose guidelines.
- `docs/design/bibles/art_bible.md` §3 and `docs/design/characters/character_*_brief.md` — visual canon. Character 1's visual lock is in the brief; the name **Lieutenant Commander Charlotte** (28) lives in draft §9 and may be used in prompts.
- Workflows also include `card_art.json`, `character_card.json`, `enemy_sprite.json`, `background.json`, and the RP-35 `character_cel.v2`–`v5` experiments.

**Prompting and tagging guidelines this test will follow**

- Style prefix from `_style.json`: anime style, clean crisp line art, cel shaded, sharp focus, deep indigo night palette with paper-white accents and one clear accent colour, emblematic illustration, no text, no border, no watermark.
- Named colours in words, not hex codes. The first no-LoRA style sample showed that raw hex and the English phrase "high contrast" crushed and posterised the palette (RP-12F). The sheet preset may still emit the Danbooru tag `high_contrast`; that is a tag, not a colour instruction.
- Sheet tag order: `identity`, `pose`, `eyes`, `expression`, `head`, `outfit`, `scene`, `style`. Put pose early. Leave outfit tags out of the face pass; keep headwear and earrings in it. Tags must describe the lock accurately — eye colour and small props follow the tags, not hope.
- Multi-character: say the exact count; name each person; write a KEEP line for faces, hair, eyes, skin, and body shape; name whose hand does what; keep bodies separate and never merged; prefer staging that already composes cleanly (HITL bedroom-round lessons).
- Refine in pixel space (lanczos), never `LatentUpscaleBy`. Face and hand detailers are low-denoise, sequential, and must not be asked to "fix a hand" inside a mask that also covers a face.
- Review full size, one image at a time. Contact sheets are not enough.
- One change at a time after the sanity rows. One Comfy job at a time.

**How the Charlotte neutral local run was done**

The owner-locked reference is `game/art/concepts/character-1/neutral-locked.jpg` (conversation sketch v40a, 864×1152, T1, sha256 `fb36f3bb048060fd3e577a2084dfcba4033b65d5e0522c9c033d1403d6d96fee`). It is a hosted/conversation concept, not an original Illustrious render. Local trials landed in `/home/pkhunter/ComfyUI-Installs/ComfyUI/ComfyUI/output/rp/character1.neutral.v*` and used that file as `init_image`, with:

- Checkpoint `Illustrious-XL-v2.0.safetensors`, VAE `sdxl_vae.safetensors`
- Seed `2026111011`, sampler `dpmpp_2m` / `karras`, CFG 4.0, ship 864×1152 lanczos
- v1: img2img denoise **0.35**, 24 steps (a real restyle of the lock)
- v2: same at denoise **0.22** (closer to the lock)
- v3: added **Canny ControlNet** on the same lock (`diffusion_pytorch_model.fp16.safetensors`)
- v4: denoise **0.0** passthrough of the lock, then an eye-crop redraw with `RealESRGAN_x4plus_anime_6B.pth`

That path proved the hosted sketch can be brought onto the local Illustrious stack and keep Charlotte's identity. The production graph that grew out of it is `character_lock.v1`: clip skip 2, checkpoint VAE, no LoRA, `euler_ancestral` / `normal`, 30 steps, CFG **3.0**, denoise **0.35**, base 864×1152, ship 1296×1728, `color_init` from the lock, Canny at strength 0.9, ink multiply of the lock's own lines, face detail, and `color_match` (mkl_lab). Sheet settings also set `face_top_trim: 64` on Charlotte so the face pass leaves her cap band alone.

This test should use **`character_lock.v1` for character-state locks** (the current recipe), and the **card_art / character_card chain** for card recreations, rather than ad-hoc graphs `run_batch.py` cannot see. Sampler family is an open decision (§7), because the early Charlotte trials used `dpmpp_2m` / CFG 4 and the lock workflow standardised on `euler_ancestral` / CFG 3.

---

## 2. What's missing

**For the 5-gen still test as proposed below, nothing required is missing.** The checkpoint, VAE, Canny ControlNet, detectors, anime upscaler, pinned custom nodes, workflows, and the running server are already in place.

Optional or hygiene items — each would need Afonso's go before any fetch, pin, or use:

| Item | Size / source | Why it might be wanted | Action without a go |
| :--- | :--- | :--- | :--- |
| Pin / use `glossy_anime_style_illustriousXL.safetensors` | 218 MiB, already on disk; source and licence **not** in `models.lock.json` | Possible style glue for cel gloss | Leave unused. Do not add to a prompt or the lock until a licence audit and a pin are approved. |
| IP-Adapter Plus or Plus Face (SDXL) | Not on disk. Base `ip-adapter_sdxl_vit-h` (667 MiB) and its CLIP vision encoder **are** on disk. | Stronger identity hold on multi-character rows (guide §13.2). | Default stays off. If a multi row bleeds identity, ask before fetching any extra adapter. |
| In-house character LoRAs | None exist. Training lives in `game/tools/art/lora_training/` and still needs a dataset go (RP-12E). | Longer-term consistency once local style is stable. | Do not train. Do not download third-party character LoRAs. Do not use `ref_char_01`. |
| Animagine XL 4.0 | Allowed in ROADMAP §7; not on disk. | Alternate allowed anime SDXL. | Not needed for this test. |
| NoobAI / Pony | Not on disk. | — | Do not fetch. NoobAI-XL is excluded in ROADMAP §7. |
| Depth / lineart ControlNets | Not on disk (Canny + OpenPose only). | Extra structure guidance. | Not required for a lock recreation (Canny already traces the reference). |
| Align ComfyUI pin to live v0.43.2, or roll back to `e0a32bce` | No download if we only document the drift | Reproducibility vs the lock file | Leave the running v0.43.2 as-is unless Afonso wants a pin update. |
| Docs path cleanup (`Hyperion` → current models dir; empty `ComfyUI-Shared/models`) | Documentation only | Stops later runs from pointing at a missing tree | Optional later edit, not part of the generate go. |
| InstantID / PuLID / FaceID-plus adapters | Not installed | Training-free identity | Out of scope. |

No install or download is proposed as a prerequisite for the 5-gen table.

---

## 3. Workflow outline (proposed, not executed)

Reuse the **already running** server at `127.0.0.1:8188`. Do not launch a second ComfyUI, the AppImage, or a second `comfy launch`. If GPU 0 is still full when the run is approved, stop and ask: unload/restart that session, or point the job at GPU 1. One job at a time.

**Graph:** the repo segment chain, with unused stages left off.

`base → [lora off] → [ipadapter off unless a later go] → controlnet (Canny of the reference) → sample → refine → decode → face_detail → hand_detail → [upscale as already staged] → [remove_background off] → ship`

For character-state locks, use `workflows/character_lock.v1.json` as assembled by `character_sheet.py` / `run_batch.py`:

- Load `Illustrious-XL-v2.0.safetensors` + `sdxl_vae.safetensors`, clip skip 2, no LoRA.
- `lock` loads the approved reference once (`init_image`). `color_init` starts sampling from it (scale 1.0 with denoise 0.35; 0.25 stays closer, 0.5 redraws more).
- `controlnet` takes Canny edges of that same lock at strength 0.9.
- Sample at the agreed sampler settings (default proposal: the sheet preset — `euler_ancestral`, `normal`, 30 steps, CFG 3.0, denoise 0.35, 864×1152).
- Refine to ship size 1296×1728, re-apply edges, resample at refine denoise 0.3 (pixel lanczos, not latent nearest-exact).
- `ink` multiply of the lock's own dark lines (kernel 9, strength 1.0) before the face pass.
- `face_detail` at denoise 0.35 from face slots only (identity, eyes, expression, head, style). For Charlotte, keep `face_top_trim: 64`. For two-face pictures, set `face_keep_box` / `lock_paste` so the second face is not rewritten.
- `color_match` toward the lock (mkl_lab).
- Hand detailer on, sequential, denoise 0.35.

For the Measured Cut **card solo**, use `workflows/card_art.json` with the same checkpoint and VAE, Canny of `measured_cut-locked.jpg` as the structure guide, and img2img `color_init` from that lock. Pipeline card defaults in the art-pipeline doc are `dpmpp_2m` / `karras`, 28 steps, CFG 5.0, base 832×1344. For this comparison, **ship at the lock's own resolution** (864×1152 for most of these files; 1296×1711 for the Tease card if that row is chosen), not the 360×576 game placeholder size.

**How references are used:** every row's approved T0/T1 lock is the only `init_image` and the only Canny source. No T2. No generated-from-this-bot image as a new reference (the locks themselves are owner-approved conversation concepts). IP-Adapter stays off unless a multi row fails identity and Afonso turns it on. The unpinned glossy LoRA stays off.

**Where outputs go:** a fresh prefix, for example `/home/pkhunter/ComfyUI-Installs/ComfyUI/ComfyUI/output/rp/style-test-rp4/` and a copy under `~/RoguePlay-Data/artlab/` if the desk should see them. Do not write into `game/art/concepts/` or `game/assets/`. Append provenance only if Afonso wants a provenance row; do not pretend a pipeline recipe produced the original lock.

**First mechanical step after a go (still not a generate):**

`python3 game/tools/art/comfyui/run_batch.py --dry-run --models-root /home/pkhunter/ComfyUI-Installs/ComfyUI/ComfyUI/models`

Then generate only the approved rows, one at a time, with seeds pinned in the prompt JSON.

---

## 4. One prompt template and a 5-gen table

Fixed anchors stay out of slots: Illustrious XL v2.0, the style prefix, the KEEP discipline, and "alluring". Each row fills the slots. Names are allowed.

```text
[STYLE_PREFIX]
[COUNT_LINE]
[CHARACTER_LINES]
[KEEP_LINE]
[POSE_AND_STAGING]
[OUTFIT]
[SCENE]
[MOOD]
alluring, [TIER_TAG]
```

**How to read the slots**

- `[STYLE_PREFIX]` — normally the `_style.json` positive prefix (and, for a sheet row, the compiled Danbooru tags in `_presets.json` tag order). Named colours only.
- `[COUNT_LINE]` — exact count ("exactly one woman" on a card solo or a character-state lock; "exactly two women" or "exactly three figures" on a multi row).
- `[CHARACTER_LINES]` — one short identity block per named person (face, hair, eyes, skin, age if the brief states it, signature props). Charlotte may be named.
- `[KEEP_LINE]` — keep those faces, hair, eye colours, skin tones, body shapes, and signature props exactly as in `[INIT_IMAGE]`.
- `[POSE_AND_STAGING]` — who is where, and whose hand does what.
- `[OUTFIT]` / `[SCENE]` / `[MOOD]` — from the lock and the brief, still alluring, at the row's tier.
- `[TIER_TAG]` — `T0` or `T1` only in this round.
- Workflow (not spoken in the prompt, recorded on the row): `[INIT_IMAGE]`, `[WORKFLOW]`, `[DENOISE]`, ControlNet on the same init image.

Negative guidance stays the repo blocks already in `_style.json` and `character_lock.v1` (`worst quality, low quality, jpeg artifacts, blurry, watermark, signature, text, painterly, soft_shading, airbrushed, bloom, lens_flare, pastel_colors`) plus the usual anatomy tokens already used in those workflows (`bad hands, extra fingers, missing fingers, extra limbs`). No hex. No English "high contrast" colour wording.

### 5-gen table

| # | Character(s) | Scene | Tier | Reference used (T0/T1 only) | What this row tests |
| :---: | :--- | :--- | :---: | :--- | :--- |
| G1 | Charlotte | Teasing-state standing lock, palace corridor, lingerie-military silhouette, cap on, full body in frame | T1 | `game/art/concepts/character-1/teasing-locked.jpg` (teasing HQ v8b). Character-state lock, single-figure by design (same exception class as a card solo). Workflow: `character_lock.v1`, init = this file. | Identity transfer onto the more alluring state, using the recipe proved on the neutral local run (same face, navy-indigo bob, peaked cap, antique gold and sapphires, named palette). |
| G2 | Card solo (Measured Cut heroine) | Wide-stance full-body card, blade forward, tatami room at sunset | T1 (locked conversation concept; the pipeline recipe file remains the T0 placeholder recipe and is not rewritten to claim it produced this lock) | `game/art/concepts/cards/measured_cut-locked.jpg` (approved sketch v18b). The one card solo. Workflow: `card_art`, init = this file. | Card-frame recreation: costume and prop accuracy, 5:8 full figure, clean cel lines, no text/border/watermark, allure held in a combat stance. |
| G3 | Two women on the Tease card (purple-haired and orange-haired partners) | Approved standing-hug, full body to heeled boots, dark interior | T1 | `game/art/concepts/cards/tease-locked.jpg` (standing-hug relock of 7 Nov 2026; Allure shares this file). Workflow: `card_art` or lock graph with `face_keep_box` / `lock_paste` for the second face, init = this file. | Two-person card: count line, no identity bleed, hug staging, both heads and heels in frame. |
| G4 | Seraphine and Sabine | Mid-spar kiss (romance beat 4) | T1 | `game/art/concepts/romance/seraphine-sabine/sparring-kiss.jpg` (owner-locked). Workflow: lock graph with a keep-box for the second face, init = this file. | Romance two-shot: two named identities at once, kiss staging, outfit and hair ownership, still T1. |
| G5 | Thalassa and her silver-haired partner | After Drills: two-woman allure in the steamy barracks washroom, partner in Thalassa's lap | T1 | `game/art/concepts/boss-1/thalassa-allure-after-drills.jpg` (owner pick, v13 A2, 23 Nov 2026). Workflow: lock graph with keep-box, init = this file. | Allure two-shot on a boss lock: body separation, lap staging, Thalassa's signature (tentacles / features as in the lock), palette and line hold. |

**Control row (not one of the five, only if Afonso wants it first):** re-run Charlotte's `neutral-locked.jpg` with `character_lock.v1` as G0, to confirm the known-good path still holds on the live v0.43.2 server before the new rows.

**Alternate for G5, if a three-body row is preferred:** `game/art/concepts/elite-3/necromancer/necromancer-allure-t1.jpg` (T1, Michiko, Izumi Uma, and the hound Tsuki in the night library). Do **not** use the Thalassa conflict frame that was noted as borderline T1/T2.

**Out of this table on purpose:** Scarlett's `character_2-draft.jpg`, Sabine's peach concept, and Seraphine's solo concept are approved drafts and can be a later solo-lock round. This test spends the budget on one Charlotte lock, one card solo, and three multi scenes.

Slot fillings (short phrases, dropped into the template):

| # | COUNT_LINE | CHARACTER_LINES (anchor) | POSE_AND_STAGING | SCENE / MOOD |
| :---: | :--- | :--- | :--- | :--- |
| G1 | Exactly one woman, Charlotte, full body | 28-year-old Lieutenant Commander Charlotte: mature face, grey-blue to violet-grey half-lidded eyes, unruly navy-indigo bob, small royal-indigo peaked cap with a gold band and blue bow, warm fair skin with a rose flush | Teasing stance from the lock: one hand behind her head, the other at the mini-pants zipper, weight in one hip, chin slightly dipped, half-lidded smile at the viewer; cap and both heels fully in frame | Palace corridor, dark indigo field; knowing, alluring, still T1 coverage |
| G2 | Exactly one woman, full body | The Measured Cut heroine as in the lock: long dark-purple ponytail with a large pink bow, purple eyes, fair skin, calm expression | Wide stance, short blade held forward in her right hand, left hand relaxed at her side; hair to both heeled boots in frame | Traditional tatami room, shoji, sunset light; composed and alluring |
| G3 | Exactly two women, each clearly distinct, full body | Purple-haired partner and orange-haired partner as in the Tease lock; keep each face, hair, and body to her own side | Standing hug from the lock; say whose arms wrap whom; both heads and both heeled boots in frame | Dark interior; close, alluring, T1 |
| G4 | Exactly two women, Seraphine and Sabine, each clearly distinct | Seraphine and Sabine as in the lock and their briefs; keep faces, hair, eye colours, skin, and body shapes exactly | Mid-spar kiss from the lock; name whose mouth meets whose, and where each hand rests | Sparring-kiss beat; alluring, T1, no identity bleed |
| G5 | Exactly two women, Thalassa and her silver-haired partner, each clearly distinct | Thalassa as in the After Drills lock; silver-haired partner as in the same lock; keep faces, hair, skin, and body shapes exactly | Partner seated in Thalassa's lap, staging as in the lock; name whose hands are where | Steamy stone barracks washroom, wooden benches; after-drills allure, T1 |

---

## 5. Success criteria for "style-consistent"

Judge full size, one image at a time, against the row's lock (and, for G1, against Charlotte's visual brief). A row passes only if all of the following hold:

1. **Identity.** A viewer who knows the lock recognises the same person(s). Face structure, hair cut and colour, eyes, skin, and signature props (Charlotte's cap and gold/sapphire hardware, and so on) hold. On multi rows, identities do not bleed; the count is exact; bodies do not merge.
2. **Palette and finish.** Named local colours survive. Lines are clean anime/cel, not painterly or airbrushed. No posterised hex-style crush, no watermark, no text, no border, no typography invented on the image.
3. **Costume and staging.** Outfit pieces and props match the lock at the stated tier. Pose and framing keep the required masses in frame (for Charlotte: cap crown and both heel tips). Allure is present; coverage stays at T0/T1 as tagged. No silent tier climb.
4. **Anatomy.** Hands, eyes, and limbs are usable or are called out for a later masked pass. A broken hand is a fix, not an automatic fail of the style test, unless identity also drifted.
5. **Process.** The file is a local Illustrious render with a recorded seed, workflow, and model hashes. It is not a copy-paste of the lock at denoise 0.0 (that was a useful eye-pass experiment, not a recreation). Denoise stays in the "keep the pose, restyle the medium" band unless a later round is explicitly a restage.

Fail the row if identity drifts, if a second face or a missing person appears, if the palette or line quality leaves the project look, or if the output is just the lock run through the VAE.

---

## 6. Proposed run order (after approval)

1. Afonso approves this plan, including the table and the open decisions in §7.
2. Optional G0: Charlotte neutral control on the live server.
3. G1 → G2 (the two single-figure rows: sanity of the lock path, then a card).
4. G3 → G5 (multi-character, hardest identity tests last).
5. Full-size review with Afonso. Only then talk about a follow-up (IP-Adapter on, glossy LoRA pin, a Scarlett/Sabine/Seraphine lock row, or a three-body Necromancer row).

---

## 7. Open decisions for Afonso

1. **Approve this plan and the 5-gen table?** Any swap (G0 control first; G5 to the Necromancer three-body lock; Tease card instead of, or in addition to, Measured Cut) should be named before a generate go.
2. **Give a separate go to generate?** Approving the plan is not a go to run. No image is queued until that go.
3. **Checkpoint:** default **Illustrious XL v2.0**, or WAI-Nsfw-Illustrious-16 for this round?
4. **Sampler family:** sheet preset (`euler_ancestral` / `normal` / 30 / CFG 3.0 / denoise 0.35) or the early Charlotte-trial set (`dpmpp_2m` / `karras` / 24–28 / CFG 4.0 / denoise 0.35)? Recommendation: sheet preset, with G0 as the check.
5. **IP-Adapter:** keep off for the first five, or turn the already-downloaded base SDXL adapter on for G3–G5?
6. **Glossy Illustrious LoRA:** leave unused, or audit/pin and test at a stated strength (would be a second go, and a second change — not in the same breath as the first five)?
7. **Output home and provenance:** confirm `output/rp/style-test-rp4/` plus a copy under `~/RoguePlay-Data/artlab/`, and whether to append `provenance.jsonl`.
8. **Running server / GPU 0 already holding ~19.5 GiB:** reuse 127.0.0.1:8188 as-is, restart/unload first, or use GPU 1?
9. **Live ComfyUI v0.43.2 vs the older core pin:** leave it, or update the lock to the running commit after the test?
10. **Ship size:** agree to compare at lock resolution, not the 360×576 placeholder size?

---

*End of plan. No downloads, installs, or generations were performed in writing it.*
