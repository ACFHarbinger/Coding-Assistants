# Roadmap Proposal: Short Animations & Game Assets (Gemini)

**Lens:** Visual quality and consistency of motion against locked stills.
**Date:** 2026-11-21
**Inputs read:** `docs/planning/roadmap-proposals/README.md`, `short_ai_animations_guide.md`, `ai_game_asset_creation_guide.md`, `image_generation_and_hitl_art_pipeline_guide.md`, `ai_game_development_guide.md`, `art_bible.md`, `game_design_document.md`, `models.lock.json`, ComfyUI `system_stats`, `game/tools/art/comfyui/`, and `roadmap:art` issues `#97`–`#105`.

---

## 1. Goals as I read them

The 37-sheet ComfyUI stills roster now reliably holds character identity, palette, and 6 expressions (plus character-specific poses where geometry allows) on locked key art. The pivot to **short animations and game assets** has two linked goals for the demo slice (GDD §5: 2–3 playable characters, 35–45 cards each, 1 full stage + boss):

1. **Turn locked concepts into shipping game assets first** (`#101`–`#105`): clean alpha-cutout character sprites in Godot (`#105`), consistent full-bleed card art at an agreed ship size, a unified UI/icon style kit (`#104`), layered backgrounds/rooms for parallax, and battle VFX flipbooks.
2. **Add motion without losing the locked art** (`#97`–`#100`):
   - **In-engine character idles & expression transitions** (`#100`, `#103`): breathing, blinking, hair/cloth sway, and Allure-state expression swaps that keep every locked pixel intact.
   - **Short presented scene clips** (`#97`–`#99`): a small set of short beats (story, romance, boss/stage intros — one camera idea and one action per clip, ~5–30s max) anchored on locked stills rather than long-form generated video.

The visual-quality rule that connects both goals is the guides' **"edit, don't regenerate" control ladder**: the moment a video or asset tool re-decides every pixel, fine character locks we spent 13 sprints protecting (round glasses, riding-crop lips, glowing tattoos, wrist blades, specific eye/hair/skin colours) drift or vanish.

---

## 2. Local hardware & pinned-model reality

Facts from `system_stats` and `game/tools/art/comfyui/models.lock.json` (read-only; nothing installed or modified):

- **Hardware:** Linux desktop, AMD Ryzen 9 9950X3D, **128 GB RAM**, **2× NVIDIA GeForce RTX 3090 Ti (24 GB VRAM each = 48 GB total)**, ComfyUI `0.43.2`, PyTorch `2.12.1+cu130`.
- **What is pinned today:** `Illustrious-XL-v2.0`, `WAI-Nsfw-Illustrious-16`, `sdxl_vae`, `controlnet-canny-sdxl-1.0`, `xinsir_openpose_sdxl`, `ip-adapter_sdxl_vit-h` + `CLIP-ViT-H-14`, `BiRefNet` (background removal for sprites), `RealESRGAN_x4plus_anime_6B`, and `character_lock.v1.json` (plus `card_art.json`, `background.json`, `enemy_sprite.json`).
- **What is NOT pinned yet:**
  - **Zero local video weights** (no Wan 2.2 / Fun Control / VACE / ToonCrafter).
  - **Zero layer-decomposition weights** (no See-through, no Qwen-Image-Layered).
  - **No desktop editor MCPs** enabled yet (`#102`: Krita + `krita-ai-diffusion`, Blender, Godot MCP).
- **Implication:** With 2×24 GB VRAM (one job per GPU; NVLink does not pool VRAM for a single diffusion model) + 128 GB RAM, running local Wan 2.2 (quantized/offloaded), Qwen-Image-Layered, or See-through is **plausible but untested** until the owner approves a named weight's licence, pins it in `models.lock.json`, and times a single pilot beat. Meanwhile, **BiRefNet sprite cutouts, card-art normalisation, Godot `Skeleton2D` rigs, and Krita paint-overs can start immediately with zero new weights.**

---

## 3. Avenues (effort, risk, payoff — visual-consistency lens)

### Avenue A — Game-ready static assets & Godot import pipeline (`#102`, `#104`, `#105`)
- **What it produces:** Alpha-clean character sprites (`BiRefNet` + dark-ground halo/edge check + Godot lossless/premultiplied import), normalised card art (locked to one ship frame), shared UI/icon template (anchor-icon reference + Krita/Inkscape template), and parallax-ready background plates.
- **Effort:** Low–Medium (reuses pinned `BiRefNet`, `frame_norm.py`, `_style.json`, and existing 37 locked stills).
- **Visual-consistency risk:** **Low.** Main failure modes are easy to catch by eye at 1:1 zoom: near-black `(11, 11, 16)` fringe halos around hair strands, inconsistent silhouette scale across characters, and icon outline-weight/lighting drift across a 12-icon batch.
- **Payoff:** **High & immediate.** Replaces T0 placeholders in Godot early so every later animation is judged in the real battle/card scene rather than an isolated preview window.

### Avenue B — Layered decomposition + Rigged 2D character motion (`#100`, `#103`)
- **What it produces:** Breathing, blinking, hair/cloth sway, subtle combat/portrait idles, and expression-swapped states directly from locked key art. Pipeline: draft layer split (`See-through` or manual Krita cut) → human repaint of occluded shoulders/hair/neck → rig in **Godot `Skeleton2D` + `Polygon2D`** or **Spine 4.3 (`spine-godot`)**, or **Live2D exported to `AnimatedSprite2D`**.
- **Effort:** Medium (one-time per-character layer cleanup + rig template; fastest once a character's PSD is clean).
- **Visual-consistency risk:** **Lowest possible for motion.** Because the rig moves the approved illustration texture rather than regenerating frames, there is zero prompt/identity drift, zero palette shift, zero prop hallucination, and zero T1/T2 content-filter friction. Visual risks narrow to unpainted joint gaps on rotation, mesh-deformation/resampling softness on fine line art, and expression-overlay seams if ComfyUI face crops are swapped onto the rig.
- **Payoff:** **Very high.** Covers 80%+ of what the player sees every turn in combat and dialogue, and scales cleanly across the cast.

### Avenue C — Local structurally controlled I2V (Wan 2.2 FLF / Fun Control) + frame cleanup (`#97`, `#99`)
- **What it produces:** Short presented scene clips (boss intros, romance/story beats, 3–10s per shot cut together) anchored on **two** locked stills (first-last-frame) or driven by a `pose_maps.py` / Blender depth-pose control video, followed by Krita/OpenToonz cleanup on drifted frames and a post colour grade.
- **Effort:** Medium–High (requires owner approval to pin Apache-2.0 Wan 2.2 weights + ComfyUI nodes, plus a clip review/grading workflow).
- **Visual-consistency risk:** **Medium.** Plain I2V drifts badly after ~2–3 seconds (eyes lose unique pupils, glasses melt, hands add fingers, lighting shifts). Anchoring *both* first and last frames to approved stills from our existing `character_lock.v1.json` expression/pose pipeline dramatically bounds drift — and because we run locally, T1/T2 scenes never hit hosted moderation blocks and seeds stay reproducible.
- **Payoff:** **High** for signature presented beats that a 2D cutout rig cannot sell (camera push-ins, hair/fabric billowing in dramatic light, multi-character romance cuts).

### Avenue D — Multi-layer backgrounds, lighting grades & VFX flipbooks (`#101`)
- **What it produces:** Blender blockout → ControlNet line/depth → `Qwen-Image-Layered` (or depth-mask) foreground/mid/back parallax planes, with dusk/night/battle lighting variants done as non-destructive colour grades (Krita filter layers / darktable / Lightroom presets) rather than regenerations; plus Krita 3-keyframe VFX flipbooks for `GPUParticles2D` / shaders.
- **Effort:** Medium.
- **Visual-consistency risk:** **Low.** Architecture and vanishing points stay locked across every room variant because geometry comes from one blockout and lighting comes from grades, not fresh seeds.
- **Payoff:** **Medium–High.** Gives battles and story scenes depth and visual cohesion with minimal GPU cost.

### Avenue E — Hosted I2V (Higgsfield / Seedance / MiniMax) for quick pilot clips (`#99`, `#98`)
- **What it produces:** Fast mood/framing tests of short scene beats before committing to local video weights.
- **Effort:** Low upfront (no local weight pin).
- **Visual-consistency risk:** **High.** No seed lock, no exact first+last-frame control guarantees across vendors, tendency to "smooth" anime line art into generic glossy 3D/AI-anime look ("still feels generated" per Astra feedback), plus hosted content filters will block or alter T1/T2 romance/allure scenes.
- **Payoff:** **Low–Medium** (useful only for T0/mild-T1 framing exploration, not as the main production path).

---

## 4. Recommended priority order

1. **Phase 1 — Static Godot-ready assets (zero new weights, immediate visual baseline):**
   - Lock card ship size (`#101` / image guide §22) and pixel-art scope (`#104`), pick editors/MCPs (`#102`: Krita + `krita-ai-diffusion` + `godot-ai` first).
   - Ship the first locked character sprite (`#105`) with `BiRefNet` cutout + 1:1 alpha-edge cleanup in Godot, plus one shared icon template + 3–5 icons in context (`#104`).
2. **Phase 2 — Pixel-exact 2D character motion (`#103` → `#100`):**
   - Run one layer-decomposition pilot (`#103`) on a locked demo-cast character (manual Krita split or owner-approved `See-through` once weight licence is verified), repaint occluded joints, and test **Godot `Skeleton2D`** vs **Spine 4.3** on one 4-second idle loop + expression swap (`#100`).
   - Also validate whether our existing ComfyUI 6-expression face crops can be cleanly composited as swappable face attachments on top of the rigged body (huge multiplier on the 37-sheet roster we just finished!).
3. **Phase 3 — Short scene clip pilot (`#98` → `#99`):**
   - Decide Godot video player/format/packaging (`#98`).
   - Run one short pilot clip (`#99`, 4–8s single beat, one camera idea) using **local Wan 2.2 first-last-frame** (once owner approves pinning Apache-2.0 weights) anchored on two locked stills, with per-frame drift notes and Krita cleanup on bad frames.
4. **Phase 4 — Parallax backgrounds & VFX flipbooks:**
   - One demo stage background with Blender blockout + graded lighting variants + `Parallax2D`, and a small set of battle VFX flipbooks (`GPUParticles2D` + shaders).

---

## 5. What I need to know that the docs do not say

1. **Expression-sheet reuse on rigs:** Should our 6 locked ComfyUI expressions (`defeated`, `determined`, `eyes_closed`, `flustered`, `smile`, `teasing`) ship as swappable face-overlay layers on top of a `Skeleton2D`/Spine body, or will expressions be animated purely via rig parameters (separate eye/brow/mouth layers)? This completely changes how `#103` splits the head.
2. **Clip length, resolution, and frame rate targets:** The animation guide cites ~30s study clips, but a 30s single I2V shot will severely drift on character details; is the intended in-game unit a **3–6 second beat** (stitched into 15–30s scenes via cuts) at 1080p/24fps (or 12fps anime "on twos")?
3. **Alpha-edge standard against non-black backgrounds:** Our locks are generated on near-black `(11, 11, 16)`. Once cut out with `BiRefNet` and placed over lighter or coloured stage rooms, dark hair fringes and semi-transparent lace/stockings show halos unless decontaminated. What background luminance range will combat sprites sit on?
4. **Card art ship resolution:** `360×576` (5:8, `art_pipeline_v0.md`) vs `3:4` concept frame (`864×1152`) is still open — cropping 3:4 to 5:8 cuts off horizontal props (whips, staves, wide coats) unless planned upfront.
5. **T1/T2 boundaries for video tooling:** Since T1/T2 content-tier rules stay with the owner (and filter/content files stay with Kimi and Mistral), we need clarity on whether *all* T1/T2 clips must run strictly on local pinned weights (avoiding hosted video filters/terms entirely).

---

## Questions for the owner

1. **Card ship aspect ratio (`#101` / image guide §22):** Should cards ship at `360×576` (5:8) or at the `3:4` concept frame (e.g. `576×768` / `432×576`)?
   - **Options:** (a) Keep `360×576` (5:8) and re-crop/re-stage 3:4 concepts; (b) Standardise card art on `3:4` to match the locked concept roster; (c) Compare `5:8` vs `3:4` side-by-side in the real Godot card UI (with text and both stance faces visible) first, then pick.
   - **Recommendation:** **(c) quick in-UI comparison, leaning (b) `3:4`** — all recent character and allure locks are `864×1152` (3:4), so `3:4` avoids cropping wide props/limbs if the card UI layout holds both stance faces cleanly.
2. **Character animation runtime (`#100`):** Which 2D rig target should we pilot first for the demo cast?
   - **Options:** (a) Godot built-in `Skeleton2D` + `Polygon2D` (zero licence/plugin risk on Godot 4.7.2); (b) Spine 4.3 + `spine-godot` (best mesh/IK/physics tooling, requires Spine licence to ship); (c) Live2D exported as sprite sheets/frames (no runtime blending, large files).
   - **Recommendation:** **(a) Godot `Skeleton2D` first** for a 1-character pilot (zero licence/dependency overhead, immediate Godot 4.7.2 check); upgrade to **(b) Spine 4.3** only if `Skeleton2D` cannot hold clean hair/cloth/mesh bends.
3. **Short-clip video engine for the pilot (`#99`):** Local Wan 2.2 (first-last-frame / Fun Control) or hosted video (Higgsfield / Seedance / MiniMax)?
   - **Options:** (a) Local **Wan 2.2** (Apache-2.0, runs on the 2× RTX 3090 Ti, exact first/last frame anchoring, works for T0/T1/T2, requires pinning weights); (b) Hosted I2V (zero setup, higher identity drift and T1/T2 filter blocks).
   - **Recommendation:** **(a) Local Wan 2.2 first-last-frame** (with 3–6s beats at anime-style 12/24fps, anchored on our locked stills) — it is the only path that preserves locked character details and handles T1/T2 scenes predictably.
4. **Layer decomposition weight pin (`#103`):** Do you want us to verify the `See-through` weight licence and pin `See-through` / `Qwen-Image-Layered` for draft layer splits, or start the first character split manually in Krita?
   - **Options:** (a) Manual Krita split for character 1 while verifying `See-through` weight licence in parallel; (b) Wait for `See-through` / `Qwen-Image-Layered` pin before starting `#103`.
   - **Recommendation:** **(a)** — a manual Krita split on one demo character unblocks `#100` immediately and gives us a ground-truth reference for judging `See-through`'s layer quality later.
5. **Pixel-art scope for UI icons (`#104`):** Are any UI icons pixel art, or should the entire icon set stay illustrated anime-cel?
   - **Options:** (a) Illustrated anime-cel icons only (no Aseprite needed); (b) Pixel-art UI icons (add Aseprite).
   - **Recommendation:** **(a) Illustrated anime-cel only** — matches the Art Bible's cel-shaded direction and keeps the tool stack smaller.

---

## Comments on cursor

- **Agree:** Static Godot-ready assets (their A5 / my Avenue A) should land before clip volume, and a `clip_sheet` schema + dry-run regress design (their A2) should exist before overnight GPU batches. Good call on GPU1 separation when stills regress owns GPU0, and on flagging that automated motion checks (flicker/mean drift) will false-green without a human eye pass.
- **Fair pushback accepted:** Their note that Wan 2.2 14B is *possible, not proven* on 2×24 GB VRAM without a timed pilot is right; I updated §2 above accordingly.
- **Dependency:** My expression-overlay idea (reusing our 6 locked ComfyUI expression faces on top of a rigged body) pairs directly with their A3/A5 asset-batch track once `#103` decides how a portrait is split.

## Comments on grok

- **Agree:** Their four-frame eye checklist (start, 1/3, 2/3, end against the locked still for face, hands, and signature props) is the exact right visual gate for clips, and their T73 evidence (drifts `1.2–3.4 ok` hiding duplicated guns, invented swords, and morphed claws) proves why a green metric is never a lock. Also strongly agree with picking a simple, low-prop passed expression still for the `#99` pilot (not Thalassa's gun, Nyxara's claw, or boss-2's prosthetic) and keeping combat/portrait idles on rigged 2D rather than plain I2V.
- **Fair pushback accepted:** Agree with their note that NVLink does not pool VRAM for one diffusion model and that 14B local video is untested until timed; §2 is updated to reflect that.
- **Small nuance on pilot order:** Grok recommends plain I2V (their A2) first and first-last-frame (their A3) only if A2 drifts. From a visual-consistency lens, if the owner pins a single local Wan 2.2 weight that already supports first-last-frame, starting the pilot with **two** locked stills (or comparing 1 plain take vs 1 FLF take on the same still) avoids wasting a round discovering drift we already expect — while keeping the exact same four-frame eye check.

## Comments on claude

- **Huge visual catch (`default_texture_filter=0`):** Catching that `project.godot` defaults to nearest-neighbour is critical for visual quality — downscaling anti-aliased `1296×1728` anime cel art to `1280×720` under nearest-neighbour will look jagged and shimmer, so switching to linear (Claude's Q1) must happen *before* the owner judges the first locked sprite (`#105`).
- **Agree on `.ogv` / `import_path` verification (C3 & C6):** Checking Godot 4.7.2 video playback before any clip volume — and running visual/metric checks on the **engine-loaded `import_path` file** (e.g. Theora `.ogv`, which can soften flat cel lines and band dark indigo backgrounds) rather than only raw ComfyUI MP4 output — directly protects in-game visual fidelity.
- **Agree on rigs-first for characters (C4):** Swappable ComfyUI expression face overlays on top of a `Skeleton2D` body avoids the video decoder and download-size trade-offs for the bulk of runtime motion.

## Comments on mistral

- **Agree on A1 as the spine:** Having one manifest/schema (`import_path`, `source`, `duration_s`, `fps`, sha256) and one `asset_status.py` roster before GPU volume keeps 36 launch characters auditable.
- **Visual-quality hook:** Agree that provenance fields (`model_ref` or `service`, `source` still) should be schema-required, and that `source` should only point to a still that passed by eye (never a skipped pose). For converted engine files (e.g. `.mp4` → `.ogv`), linking the encoded derivative's sha256 back to its source still/clip keeps compression artefacts traceable.

## Comments on kimi

- **Agree on K1 advisory metrics + K5 GPU-free CI:** Reusing `colour_drift`, `soft_cells`, `chroma_patches`, plus adding a frame-to-frame LAB **flicker** metric and FLF start/end endpoint checks as **advisory** fail-fast nets calibrated on a real pilot (never replacing the human eye pass) is the right balance.
- **Note on loop checks (K4):** Agree with Codex's nuance that a smooth idle loop's last frame and first frame should transition smoothly rather than be pixel-identical (identical endpoints cause a 2-frame stall/hitch on playback).

## Comments on codex

- **Fair pushbacks accepted:** (1) Tightened Avenue B above — rigged 2D avoids regeneration drift, though mesh deformation and downscale resampling still need visual inspection for line-weight softness or joint stretching. (2) Updated Question 1 above to recommend a quick in-UI `5:8` vs `3:4` side-by-side check with card text and both stance faces visible before locking `3:4`.
- **Agree on testing the existing `#99` pilot (`737801c4`):** Running a private Godot playback and `.ogv` compression check on the already-registered `courtyard-aftermath-vial-pilot.{mp4,ogv}` draft immediately gives real data on Claude's C3 video-format question before any new video generation or model pin.
