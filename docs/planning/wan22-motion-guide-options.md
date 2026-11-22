# Wan 2.2 Motion-Guide Options (Pose / Depth Video Control, T106)

**Date:** 2026-11-22
**Scope:** Research and recommendation only — **zero downloads, zero installs, zero GPU runs**.
**Local environment verified live via `comfy-mcp` (`server_info`, `nodes`, `search_models`, `search_templates`, `get_template`):**
- **ComfyUI:** `v0.43.2` (commit `423cbd20`, local `http://127.0.0.1:8188`)
- **Hardware:** NVIDIA GeForce **RTX 3090 Ti (24 GB VRAM)**, AMD Ryzen 9 9950X3D, **128 GB RAM**
- **Already pinned & on disk (`models.lock.json`, all Apache-2.0):**
  - `diffusion_models/wan2.2_i2v_{high,low}_noise_14B_fp8_scaled.safetensors` (`14.3 GB` each)
  - `vae/wan_2.1_vae.safetensors` (`254 MB`)
  - `text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors` (`6.74 GB`)
  - `loras/wan2.2_i2v_lightx2v_4steps_lora_v1_{high,low}_noise.safetensors` (`1.23 GB` each)
  - `clip_vision/CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors` (`2.53 GB`)

---

## 1. Recommendation at a Glance

**Recommended route: `Wan 2.2 14B Fun Control` (gallery template `video_wan2_2_14B_fun_control`, core node `Wan22FunControlToVideo`).**

Why it wins for Project Rogue Play right now:
1. **Zero custom nodes required:** `Wan22FunControlToVideo` is already built into our local ComfyUI `v0.43.2` (`requires_custom_nodes: []`), and `video_wan2_2_14B_fun_control` is an official Foundation gallery template.
2. **Permissive license:** Upstream `alibaba-pai/Wan2.2-Fun-A14B-Control` and Comfy-Org repacks are **Apache-2.0** (commercial use allowed).
3. **Directly consumes T107 procedural pose videos:** Takes a black-background OpenPose/DWPose skeleton video (`control_video`) + our locked still (`ref_image`), so **no CMU non-commercial OpenPose preprocessor weights** are needed — matching our SDXL OpenPose policy in `models.lock.json`.
4. **Fits our 24 GB RTX 3090 Ti identically to our existing Wan 2.2 I2V pipeline:** Same dual-expert 14B FP8 scaled architecture (`14.3 GB` per expert; one expert in VRAM at a time, ~16–19 GB peak at `480×640 × 65` frames, fast high/low swap in 128 GB system RAM).
5. **Reuses our existing pinned VAE, UMT5-XXL text encoder, and 4-step LightX2V LoRAs:** Only **2 new files** (`~28.6 GB` total) need owner approval and download.

*Lightweight fallback (only if disk budget is tight before committing 28.6 GB):* `Wan 2.2 5B Fun Control` (`video_wan2_2_5B_fun_control`, `~11.4 GB` total across 2 files, Apache-2.0, zero custom nodes), at the cost of weaker 2D anime cel fidelity and fine hand/dagger control than 14B.

---

## 2. Candidate Comparison Matrix (Live-Checked Against Local ComfyUI `v0.43.2`)

| Route | Official Gallery Template | Core Node in `v0.43.2`? | Custom Nodes Needed | New Model Files & Sizes | License | 24 GB 3090 Ti Fit | Composes with Start Still + Static Room? | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **1. Wan 2.2 14B Fun Control** | `video_wan2_2_14B_fun_control` | **Yes** (`Wan22FunControlToVideo`) | **None** (`[]`) | `wan2.2_fun_control_high_noise_14B_fp8_scaled.safetensors` (`14.3 GB`) + `wan2.2_fun_control_low_noise_14B_fp8_scaled.safetensors` (`14.3 GB`) = **`28.6 GB`** | **Apache-2.0** | **Yes** (same ~16–19 GB peak as current Wan 2.2 I2V FP8) | **Good (with caveat §3):** `ref_image` injects as `reference_latents`, `control_video` drives pose/depth/edge; aligns cleanly when T107 frame 0 matches `measured_cut-locked.jpg` | **RECOMMENDED** |
| **2. Wan 2.2 5B Fun Control** | `video_wan2_2_5B_fun_control` | **Yes** (`Wan22FunControlToVideo`) | **None** (`[]`) | `wan2.2_fun_control_5B_bf16.safetensors` (`~10 GB`) + `wan2.2_vae.safetensors` (`~1.4 GB`) = **`~11.4 GB`** | **Apache-2.0** | **Easy** (~12–15 GB peak) | Same `ref_image` + `control_video` wiring; noticeably softer anime linework and hand detail than 14B | **Fallback** (low disk test) |
| **3. Wan 2.2 14B Animate** | `video_wan2_2_14B_animate` | **Yes** (`WanAnimateToVideo`) | **3 packs** in template: `ComfyUI-segment-anything-2`, `comfyui-kjnodes`, `comfyui_controlnet_aux` *(only needed if extracting pose/SAM2 from live video)* | `Wan2_2-Animate-14B` FP8 (`~14–16 GB`) + `WanAnimate_relight_lora_fp16.safetensors` + `clip_vision_h.safetensors` (`2.5 GB`, or alias existing CLIP-ViT-H) | **Apache-2.0** | **Tight/Yes** (single 14B FP8 + CLIP Vision + LoRA) | Built for live-actor transfer (`pose_video` + `face_video` + optional `background_video` + `character_mask`); expects a facial driving crop we don't have from T107 skeletons | **Skip for now** (wrong input paradigm) |
| **4. Wan Animate 2 (Distilled)** | `video_wan_animate2_distilled` | **Yes** (`WanAnimate2ToVideo`, `WanAnimate2Cache`) | **None** (`[]`) | `wan_animate_2_distill_int8_convrot.safetensors` (`16.7 GB`) + `clip_vision_h.safetensors` (`2.5 GB`) + `Wan2_1_VAE_bf16.safetensors` (or reuse `wan_2.1_vae.safetensors`) | **Apache-2.0** | **Yes** (int8 ~18–20 GB; `WanAnimate2Cache` uses ~12.5 GB system RAM, fine on 128 GB) | **Poor fit:** takes a **raw RGB driving video** (not OpenPose skeletons) and explicitly **regenerates a fresh background & camera motion from the prompt** — breaks our static locked room | **Reject** (breaks room lock & skeleton input) |
| **5. Wan 2.1 VACE 14B** *(and Wan 2.2 VACE-Fun)* | `video_wan_vace_14B_v2v` *(Wan 2.1 only; no Wan 2.2 VACE template in gallery)* | **Yes** (`WanVaceToVideo`) | **None** for Wan 2.1 template; **Kijai `ComfyUI-WanVideoWrapper`** typically needed for Wan 2.2 VACE-Fun | Template asks for `wan2.1_vace_14B_fp16.safetensors` (**`34.7 GB`** fp16!) + optional `Wan21_CausVid_14B_T2V_lora_rank32.safetensors` | **Apache-2.0** | **Poor in fp16** (34.7 GB overflows 24 GB VRAM → heavy CPU offload); fp8 repack fits but drops to **Wan 2.1** base quality | Good multi-control (`control_video` + `control_masks` + `reference_image`), but Wan 2.1 regresses cel-shading quality vs Wan 2.2 and Wan 2.2 VACE-Fun lacks native gallery template support | **Defer** (revisit only if Fun Control fails) |

---

## 3. How `Wan22FunControlToVideo` Composes with Our Start Still (Verified in Local ComfyUI Source)

Inspecting `Wan22FunControlToVideo` in our local install (`/home/pkhunter/ComfyUI-Installs/ComfyUI/ComfyUI/comfy_extras/nodes_wan.py`, lines 123–186) reveals an important detail that affects how we build the workflow and score takes:

- **`control_video` (`IMAGE` batch of `length` frames):** Scaled to `(width, height)`, VAE-encoded, and placed into the first `latent_channels` half of `concat_latent` across all frames. This is where Kimi's T107 procedural OpenPose/DWPose skeleton sequence (or silhouette/depth video) plugs in.
- **`ref_image` (`IMAGE`, single frame — our locked still `measured_cut-locked.jpg`):** Scaled to `(width, height)`, VAE-encoded, and appended to `positive` and `negative` conditioning as **`reference_latents`**.
- **Critical caveat — `start_image` is NOT exposed in the node schema:** Although `Wan22FunControlToVideo.execute()` has an internal `start_image=None` parameter that would hard-mask frame 0 (`mask[:, :, :start_image.shape[0] + 3] = 0.0`), `define_schema()` in ComfyUI `v0.43.2` only exposes `ref_image` and `control_video`.
  - **Consequence:** Unlike `Wan22ImageToVideoLatent` or `WanFirstLastFrameToVideo`, frame 0 of a Fun Control output is guided strongly by `ref_image` + `control_video[0]`, **not pixel-clamped to `measured_cut-locked.jpg`**.
  - **Mitigation:**
    1. T107 (`pose_motion.py`) derives frame 0's skeleton joints directly from `measured_cut-locked.jpg` so `control_video[0]` aligns spatially with `ref_image`.
    2. Use the exact same room/wardrobe anchor sentence in the positive prompt (`Same woman and same room. Flat 2D anime cel shading... The camera stays still.`).
    3. Score frame-0 drift against `measured_cut-locked.jpg` in `clip_metrics` so any background shift or frame-0 pop is caught immediately before owner review.
    4. If frame-0 parity ever drifts too far in Fun Control, **FLF (`wan22_flf2v.api.json`) with an owner-approved Krita Pose-3 end still** remains our pixel-clamped fallback — the two routes complement each other.

### Workflow Slot Mapping (for Cursor T108 / future `wan22_fun_control.api.json`)

When the owner approves downloading the Fun Control weights, exporting `video_wan2_2_14B_fun_control` to `game/tools/art/comfyui/clips/workflows/wan22_fun_control.api.json` maps cleanly onto our existing `clip_run.py` pattern:
- `LoadImage` (template node `145`) → `measured_cut-locked.jpg` → `Wan22FunControlToVideo.ref_image`
- `LoadVideo` (template node `158`, or `LoadImage` batch) → T107 procedural pose video (`"control_video": path`) → `Wan22FunControlToVideo.control_video`
- `UNETLoader` high/low (template nodes `101`, `102`) → `wan2.2_fun_control_{high,low}_noise_14B_fp8_scaled.safetensors`
- Optional 4-step fast branch: wire our already-pinned `wan2.2_i2v_lightx2v_4steps_lora_v1_{high,low}_noise.safetensors` via `LoraLoaderModelOnly` for fast 4-step tests (`~2–3 min`), and bypass for 20-step keepers (`~10–15 min`). *(Verify empirically on the first test take whether the I2V lightx2v LoRA preserves Fun Control adherence cleanly; if 4-step weakens pose following, run 20-step standard directly.)*

---

## 4. Exact Owner Approval Checklist (Nothing Downloaded Yet)

To enable **Wan 2.2 14B Fun Control** locally, the owner needs to approve **only these 2 model files** (zero custom nodes, zero ComfyUI core update required):

1. **`diffusion_models/wan2.2_fun_control_high_noise_14B_fp8_scaled.safetensors`**
   - Source: `Comfy-Org/Wan_2.2_ComfyUI_Repackaged` (`split_files/diffusion_models/...`), upstream `alibaba-pai/Wan2.2-Fun-A14B-Control`
   - Size: **~14.3 GB** (`~14,296,064,656` bytes)
   - License: **Apache-2.0** (commercial use permitted)
2. **`diffusion_models/wan2.2_fun_control_low_noise_14B_fp8_scaled.safetensors`**
   - Source: `Comfy-Org/Wan_2.2_ComfyUI_Repackaged` (`split_files/diffusion_models/...`), upstream `alibaba-pai/Wan2.2-Fun-A14B-Control`
   - Size: **~14.3 GB**
   - License: **Apache-2.0** (commercial use permitted)

**Total new disk space:** `~28.6 GB` (pin both sha256s in `game/tools/art/comfyui/models.lock.json` after download).
**Custom nodes to install:** **None** (0 packs).
**ComfyUI core update:** **Not required** (`v0.43.2` already passes `get_template` `local_check` for all nodes in `video_wan2_2_14B_fun_control` — the only 2 errors reported were the 2 missing safetensors files above).
**Pre-generation gate:** Owner approves T107's procedural `upright-slash` / `upright-thrust` motion preview strips first, then gives `--owner-go` for the first 1-seed Fun Control test take.

---

## 5. What Could Go Wrong (Risk Register)

| Risk | Why it happens | How we detect & mitigate it |
| --- | --- | --- |
| **1. Dagger disappears, floats, or grows into a sword** | OpenPose/DWPose skeletons encode **body & hand joints**, not rigid props. Fun Control knows where the wrist moves, not the blade's length or angle. | Keep explicit blade-length wording in the prompt (*"small pocket dagger shorter than her hand"*); test T107's **silhouette variant** (where the short dagger silhouette can optionally be drawn attached to the fist) if skeleton-only drifts; verify blade-to-hand ratio (`~1.3×` fist) on `f0`/`peak`/`f64` crops. |
| **2. Identity or background drift on frame 0** | `Wan22FunControlToVideo` injects `ref_image` via `reference_latents` rather than pixel-locking frame 0 (§3). | Ensure T107 frame 0 matches `measured_cut-locked.jpg` joint coordinates; check frame-0 LAB delta vs lock; keep static-camera room anchors in prompt. |
| **3. Stiff / robotic "stick-figure" motion or cel-line flicker** | Linearly interpolated procedural skeletons can look mechanical; 4-step LightX2V LoRA may fight Fun Control conditioning and raise flicker p95. | T107 uses ease-in/ease-out curves + hip/shoulder follow-through; compare 4-step vs 20-step on seed 7 if fast branch flickers (`p95 > 5.0`) or ignores the skeleton. |
| **4. Extra limbs or sleeve/skirt tangling** | Fast cross-body arm sweeps pass the right arm in front of the torso/bust, which can confuse 2D skeletons (no depth ordering). | Test `upright-slash` vs `upright-thrust` with clear joint separation; if cross-body occlusion tangles the arm, fall back to T107's silhouette/depth-style guide or FLF with an owner-approved Krita end still. |
| **5. 4-step I2V LoRA mismatch on Fun Control weights** | Our pinned LightX2V LoRAs were distilled on `wan2.2_i2v`, not `wan2.2_fun_control`. | Many ComfyUI users apply them successfully, but if pose adherence drops or artifacts appear on seed 7 fast, run the 20-step standard branch (no LoRA) as the true test before blaming Fun Control. |
