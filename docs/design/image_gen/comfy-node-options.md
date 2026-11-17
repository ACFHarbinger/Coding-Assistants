# ComfyUI node options for the three open sheet problems

**Date:** 2026-11-17
**Task:** sprint 3 T14 (read-only). The workflow file was not edited.
**Server checked:** `GET http://127.0.0.1:8188/object_info` and `GET /system_stats` on the process whose cwd is `/home/pkhunter/ComfyUI-Installs/ComfyUI/ComfyUI` (ComfyUI **0.43.2**, PyTorch 2.12.1+cu130, NVIDIA GeForce RTX 3090 Ti, about 24 GB VRAM). `/object_info` returned **1276** node classes. Every class name below was present in that response. Model filenames were checked against the loader dropdowns in that same response, and the weight files are on disk under that cwd.

Custom packs loaded by that process: ComfyUI-Impact-Pack 8.28.3, ComfyUI-Impact-Subpack 1.3.5, ComfyUI_IPAdapter_plus 2.0.0, comfyui-reactor-node 0.5.1-a6, ComfyUI-Arc2Face (`f7716ddb`). `object_info` also lists `partner/*` classes. Those call hosted models. This note only uses nodes that run on the local graph.

`character_lock.v1.json` already uses: `CheckpointLoaderSimple`, `CLIPSetLastLayer`, `CLIPTextEncode`, `EmptyLatentImage`, `LoadImage`, `ImageScale`, `ImageScaleBy`, `VAEEncode`, `VAEDecode`, `KSampler`, `Canny`, `ControlNetLoader`, `ControlNetApply`, `SetLatentNoiseMask`, `ImageToMask`, `UltralyticsDetectorProvider` (`bbox/face_yolov8m.pt`), `BboxDetectorCombined_v2`, `FaceDetailer`, `MaskComposite`, `ImpactGaussianBlurMask`, `ImageCompositeMasked`, `ColorTransfer`, `Morphology`, `ImageRGBToYUV`, `ImageInvert`, `ImageBlend`, `SaveImage`. The canny weight is `diffusers/controlnet-canny-sdxl-1.0` (`diffusion_pytorch_model.fp16.safetensors`). The pose weight is `xinsir/controlnet-openpose-sdxl-1.0`. Neither file is a union ControlNet, so `SetUnionControlNetType` cannot turn the canny file into depth or lineart.

`run_batch.py` already allow-lists `IPAdapterModelLoader`, `CLIPVisionLoader`, `IPAdapterAdvanced`, `UltralyticsDetectorProvider`, `BboxDetectorCombined_v2`, `MaskComposite`, `ImageBlend`, and `InvertMask`, and `models.lock.json` already pins `ip-adapter_sdxl_vit-h.safetensors`, `CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors`, and `bbox/hand_yolov8n.pt`. A stage built only from those can be added without a new weight and without a new allow-list entry. `DifferentialDiffusion` and `VAEEncodeForInpaint` are on the server and are **not** in `CORE_NODES` yet.

## Rank

| Rank | Idea | Problems | New weights | Allow-list |
| --- | --- | --- | --- | --- |
| 1 | `face_ref`: IPAdapter style-transfer of the lock into `FaceDetailer` only | (2) crop tip inside the face box | none (files already on disk) | already listed |
| 2 | `repose_ref`: same adapter, attention limited to the pose mask | (1) props and colours redrawn inside a repaint box | none | already listed |
| 3 | `DifferentialDiffusion` on the repose sampler | (1) ghosted limb at the blurred mask edge | none | add `DifferentialDiffusion` to `CORE_NODES` and `OUTPUT_SOCKETS` |
| 4 | Hand-box subtract with `bbox/hand_yolov8n.pt` | (1) only when a box covers a hand that should stay | none | already listed |
| — | Full-resolution difference as a Comfy stage | (3) boots and a single vial | — | do not add a stage |

Starting weights below are guesses for the first test, not tuned values.

## 1. `face_ref` — hold the lock's face while the expression prompt still runs

**Why this one.** The face pass is `FaceDetailer` on the whole detected box. `sam_detection_hint`, `sam_threshold`, and the other `sam_*` inputs on that node do nothing today: `sam_model_opt` is unwired, and `SAMLoader.model_name` on this server is an empty list (no `models/sams/` directory). There is no installed segmenter that can cut the riding-crop tip out of the box. A low-weight IPAdapter of the lock image biases the face crop toward the lock's pixels, including the thin tip, while `face_positive` still asks for the expression.

**Do not put an attention mask on this one.** `FaceDetailer` samples a crop. An `attn_mask` drawn on the full frame is resized onto that crop, so it no longer means "the face". The crop is already the face. Leave `attn_mask` off.

**Cost.** First run loads CLIP-ViT-H-14 (about 2.4 GB) and the SDXL IP-Adapter (about 0.7 GB) on top of the 6.6 GB checkpoint. Later runs pay one CLIP-vision encode and no extra sampler steps. The 3090 Ti has the headroom; the checkpoint, the vision encoder, and the adapter fit together in 24 GB.

**Stage.** Insert `face_ref` in `pipeline` immediately before `face_detail`. `stage_defaults.face_ref` is false. It must stay **after** `refine`, because a segment that outputs `model` replaces `model` for every later segment. `color_match` and `ship` do not read `model`, so the patch stops at the face pass. Turning the stage off leaves `face_detail` on the base checkpoint, which is what the graph does today.

```json
"face_ref": {
  "required": false,
  "inputs": ["model", "lock_image"],
  "outputs": { "model": "@hold.MODEL" },
  "nodes": {
    "clip_vision": {
      "class_type": "CLIPVisionLoader",
      "inputs": {
        "clip_name": "CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors"
      }
    },
    "ipa": {
      "class_type": "IPAdapterModelLoader",
      "inputs": {
        "ipadapter_file": "ip-adapter_sdxl_vit-h.safetensors"
      }
    },
    "hold": {
      "class_type": "IPAdapterAdvanced",
      "inputs": {
        "model": "${model}",
        "ipadapter": "@ipa.IPADAPTER",
        "image": "${lock_image}",
        "clip_vision": "@clip_vision.CLIP_VISION",
        "weight": "${face_ref_weight}",
        "weight_type": "style transfer",
        "combine_embeds": "average",
        "start_at": 0.0,
        "end_at": 0.45,
        "embeds_scaling": "V only"
      }
    }
  }
}
```

`face_ref_weight` default **0.25**. `weight_type` `style transfer` asks for look, not for the lock's mouth shape. `composition` would fight the expression.

**Test.** Character 3, expressions `smile`, `defeated`, `determined`, seeds 7, 23, and 101, `--stage face_ref=true` against the same grid with the stage off. Pass: the crop stays a thin diagonal at the mouth, and the eyes and mouth still change with the expression. Fail: the tip becomes a paddle, or the face stays on the lock expression. One seed is not enough; the point of the grid is the same one T11 is running.

## 2. `repose_ref` — hold colours inside the repaint, leave the pose to OpenPose

**Why this one.** The repose sampler already has OpenPose (`xinsir_openpose_sdxl.safetensors`) and a noise mask. What it does not have is a reference of the pixels it is allowed to repaint. That is how a glove tag on the other hand, a heart pasty, and a vial get repainted when they fall inside the box. `repose_positive` already fixes the glove case in the prompt. This stage is for the cases the prompt cannot name precisely enough.

`IPAdapterAdvanced.attn_mask` is the right scope here, unlike the face pass. The repose `KSampler` runs on the **full** latent, and the pose mask is in that same frame, so the adapter can be limited to the repaint.

**The switch does not drop in for free.** Segments publish tokens for every later segment. If `repose_ref` outputs `model`, `sample`, `refine`, and `face_detail` all inherit the adapter. The patch has to feed only the repose `KSampler`.

Two ways to keep it default off:

- Put the three loader/apply nodes **inside** a new segment `repose_ref` that is a copy of `repose` plus the adapter on that copy's sampler, and have it output `lock_image`. `character_sheet.build_prompt` currently forces `stages["repose"] = True` whenever a pose is set (after the pose patch is merged), so both segments would run and the limb would be repainted twice. The one-line change is to force `repose` only when the pose did not set `repose_ref`. A pose under test then carries `"stages": {"repose_ref": true}` and the old poses stay on `repose`.
- Or teach `build_graph` a fallback: `repose_ref` outputs a new token `repose_model`, the repose sampler reads `${repose_model}`, and a missing token resolves to `${model}` while the stage is off.

Both are in `character_sheet.py` / `run_batch.py`, which this task does not edit. The node wiring itself is:

```json
"clip_vision": {
  "class_type": "CLIPVisionLoader",
  "inputs": { "clip_name": "CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors" }
},
"ipa": {
  "class_type": "IPAdapterModelLoader",
  "inputs": { "ipadapter_file": "ip-adapter_sdxl_vit-h.safetensors" }
},
"hold": {
  "class_type": "IPAdapterAdvanced",
  "inputs": {
    "model": "${model}",
    "ipadapter": "@ipa.IPADAPTER",
    "image": "${lock_image}",
    "clip_vision": "@clip_vision.CLIP_VISION",
    "attn_mask": "@soft.MASK",
    "weight": "${repose_ref_weight}",
    "weight_type": "style transfer",
    "combine_embeds": "average",
    "start_at": 0.0,
    "end_at": 0.6,
    "embeds_scaling": "V only"
  }
}
```

The repose `KSampler` then takes `"model": "@hold.MODEL"` instead of `"${model}"`. `@soft.MASK` is the blurred pose mask already built in `repose`. Default `repose_ref_weight` **0.35**. OpenPose stays on `repose_positive` at `pose_strength` 0.8. If the hand stops moving, the weight is too high or `weight_type` has slipped to `composition`.

**Cost.** Same load as `face_ref`. One extra vision encode per pose. No extra steps. Off by default, so current pose reports stay comparable.

**Test.** Character 2 `left_hand_on_thigh` and Character 3 `left_arm_on_bed`, `--report --max-drift 6`, compared with the contacts in `temp/renders/character_sheet/gemini/character-2-poses-v4/` and `character-3-poses-v5/`. Pass: the moved hand is still bare, the candle glove and the crop stay put, the harness and both vials stay, the arm has actually moved. Fail: the limb sticks, or a pasty/vial still recolors. Drift under 6 with a stuck limb is a fail.

## 3. `DifferentialDiffusion` — make the blurred pose mask a real denoise gradient

`SetLatentNoiseMask` plus `ImpactGaussianBlurMask` feathers the **composite**. The sampler still treats the mask as a hard region unless the model is patched with `DifferentialDiffusion` (`experimental`, input `model`, optional `strength` default 1.0, output `MODEL`). That patch is what makes a gray mask mean "denoise this much". It is the right tool for the ghost fingertips Gemini saw on the blur edge of `left_arm_raised`. It does not know what a pasty or a vial is.

Wire it on the repose sampler only: `DifferentialDiffusion` takes `${model}` (or `@hold.MODEL` if rank 2 is on) and the `KSampler` takes `@diff.MODEL`. Same default-off problem as rank 2, same two fixes. Add the class to `CORE_NODES` and `OUTPUT_SOCKETS` (`("MODEL",)`).

**Cost.** No weights, no extra steps.

**Test.** Character 3 `left_arm_raised` with the patch on and off. Look at the old fingertip marks on the thigh. Pass: the ghosts are gone and the harness is unchanged. Fail: the feather turns into a smear.

## 4. Hand boxes — only for a hand that should not move

`UltralyticsDetectorProvider` on this server offers exactly two files: `bbox/face_yolov8m.pt` (already used) and `bbox/hand_yolov8n.pt` (5.9 MB, pinned, unused by `character_lock`). `BboxDetectorCombined_v2` turns the second into a mask. `MaskComposite` with `operation` `subtract` (the node is already in the graph for the face trim; its options include `subtract`) can cut those boxes out of the pose mask.

Subtracting **every** detected hand also cuts out the hand the pose is supposed to erase, which leaves the old hand in place. Use it only on the box that paints the new location, and leave the box that covers the old hand alone. It cannot see a crop, a vial, or a pasty: there is no segmentation weight for those. `SegmDetectorCombined_v2` needs a `SEGM_DETECTOR`, and the only ultralytics files here are bbox models.

**Cost.** One small detect, negligible next to the sampler.

**Test.** A Character 2 pose area widened on purpose so it covers the candle hand, with and without the subtract. Pass: the candle hand and its glove stay, and the other hand still moves. Fail: the candle hand is frozen in a case where it was supposed to move, which means the subtract hit the wrong box.

## 5. Recolours the 27×36 grid misses — no generation stage

Cursor's T9 measurement stands: threshold 15 on a 27×36 grid catches the elite-2 flask and misses boss-2's boots and Character 3's single vial, and a lower threshold fires on faces first. Nothing installed turns that into a better automatic check.

- `ImageCompare` is in `/object_info` and its only input is a socketless `IMAGECOMPARE` widget. It does not run in an API graph.
- `ImageHistogram` returns histogram widgets, not a number the runner can fail on.
- `ImageBlend` with `blend_mode` `difference` is a real pixel op and is already allow-listed (the ink stage uses `multiply`). The sheet checker already has both PIL images. A Comfy stage that blends them and saves a third picture repeats that, at full resolution, without a node that emits a CIELAB delta. The fix is a finer or single-cell rule in `colour_patches`, which T9 already asked for, not a new stage.
- `RemoveBackground` plus `birefnet.safetensors` separates the figure from the backdrop. It does not compare boot colour.
- `SAMLoader` cannot cut out a boot or a vial. Its dropdown is empty.
- `CLIPSegDetectorProvider` is registered and raises: the Impact Pack source looks up a `CLIPSeg` class, that class is not in `/object_info`, and the provider's own error text says the CLIPSeg extension is missing. Using it would be an install, which this pass does not do.

## Leave these out

- **ReActor** (`ReActorFaceSwap`, `inswapper_128.onnx`, restore models `GFPGANv1.4.pth` and `codeformer-v0.1.0.pth`). A swap pastes the lock face over the result and flattens the expression. `ReActorMaskHelper.sam_model_name` is an empty list, same missing SAM weights.
- **Arc2Face** (`Arc2FaceUNetLoader`, `Arc2FaceImg2ImgGenerator`, the 3.3 GB UNet under `models/arc2face_checkpoints/`). It is a different UNet, not the Illustrious checkpoint the sheet graph samples.
- **`SetUnionControlNetType`.** The installed canny and OpenPose files are single-purpose. The type list (`depth`, `segment`, `tile`, …) does not apply to them.
- **`InpaintModelConditioning`.** It appends inpaint channels for an inpaint checkpoint. The sheet checkpoint is a standard Illustrious file. `VAEEncodeForInpaint` (gray-fills the masked pixels, `grow_mask_by` default 6) would help old-hand ghosts and would also throw away a prop you hoped would survive inside the mask. Rank 3 covers the ghost case with less damage. Neither class is allow-listed.
- **LoRAs** `ref_char_01.safetensors` and `glossy_anime_style_illustriousXL.safetensors`, **`z_image_turbo_bf16.safetensors`**, and **`qwen_3_4b.safetensors`.** Different stacks or a style change. They do not answer these three problems.
- **Upscale weights** (`4x-UltraSharp.pth`, the two RealESRGAN files). Already a separate path. They do not protect a prop inside a mask.

## What this pass did not do

No workflow edit, no `run_batch.py` edit, no install, no download, no model-lock change. Ranks 1 and 2 are the ones worth a default-off stage. Rank 1 can be wired as its own segment with the runner as it is. Rank 2 needs the one-line pose-stage change, or a token fallback, before it can stay off for every current pose.
