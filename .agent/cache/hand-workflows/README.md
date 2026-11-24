<div align="center">

# Hand-edit workflow staging

[![ComfyUI](https://img.shields.io/badge/ComfyUI-local-1769aa)](https://github.com/comfyanonymous/ComfyUI)
[![PyTorch](https://img.shields.io/badge/PyTorch-inference-ee4c2c?logo=pytorch&logoColor=white)](https://pytorch.org/)
[![OpenCV](https://img.shields.io/badge/OpenCV-compositing-5c3ee8?logo=opencv&logoColor=white)](https://opencv.org/)
[![MediaPipe](https://img.shields.io/badge/MediaPipe-landmarks-0097a7?logo=mediapipe&logoColor=white)](https://github.com/google-ai-edge/mediapipe)

</div>

Local hand-repair experiments for Scarlett’s bare hand on Charlotte’s sleeve. The dated trials below record working graphs and rejected edits. The repository pins describe staged components, including some outside the tested graphs.

## Research and workflow credits

| Source | Contribution to these experiments |
| --- | --- |
| [HandRefiner paper](https://arxiv.org/abs/2311.17957) and [authors’ code](https://github.com/wenquanlu/HandRefiner) | Depth-conditioned SD 1.5 inpainting and control-strength comparison. Our ComfyUI graph adapts their method. |
| [Mesh Graphormer](https://github.com/microsoft/MeshGraphormer) and [ComfyUI auxiliary preprocessors](https://github.com/Fannovel16/comfyui_controlnet_aux) | Hand meshes rendered to depth from the original crop and reference photograph. |
| [ControlNet paper](https://arxiv.org/abs/2302.05543), [Xinsir SDXL pose weights](https://huggingface.co/xinsir/controlnet-openpose-sdxl-1.0) and [OpenPose Studio](https://github.com/andreszs/comfyui-openpose-studio) | Earlier pose-guided SDXL trials. |
| [AnimeFix](https://github.com/ExMikuPro/AnimeFix-Workflow) and [Impact Pack](https://github.com/ltdrdata/ComfyUI-Impact-Pack) | AnimeFix inspired the detailer comparison implemented with Impact Pack. |
| [HanDiffuser (CVPR 2024)](https://arxiv.org/abs/2403.01693) and [HandBooster (CVPR 2024)](https://arxiv.org/abs/2403.18575) | Research background on 3D hand conditioning and contact poses. |
| [Krita transform tools](https://docs.krita.org/en/reference_manual/tools/transform.html) and [Krita AI Diffusion selection fill](https://docs.interstice.cloud/selections/) | Inspired the artwork cutout and separate final compositing mask. Local tests use OpenCV and Pillow. |
| [HandFixer](https://github.com/Xiangyu-CAS/HandFixer) | Candidate FLUX Fill comparison. Requires a separate model stack. |

## Repositories

- AnimeFix-Workflow: https://github.com/ExMikuPro/AnimeFix-Workflow.git @ 4caa3dd4d3a0ccb84a6696f52af5a6a6facdbb44
- ComfyUI-AutomaticCFG: https://github.com/Extraltodeus/ComfyUI-AutomaticCFG.git @ 55b8302f7268fa8e6b630fdbe3fd46294b92a819
- ComfyUI-Detail-Daemon: https://github.com/Jonseed/ComfyUI-Detail-Daemon.git @ 3394e44afea04ed0188fb37b21f0d9952469766b
- ComfyUI-Inspire-Pack: https://github.com/ltdrdata/ComfyUI-Inspire-Pack.git @ 04ed6f2abcbc34ccce9f3bb12b4e1e5bd286d6f6
- ComfyUI-KJNodes: https://github.com/kijai/ComfyUI-KJNodes.git @ 187868f53a7d9df007dbfe85891dab41453f7933
- ComfyUI_Comfyroll_CustomNodes: https://github.com/Suzie1/ComfyUI_Comfyroll_CustomNodes.git @ d78b780ae43fcf8c6b7c6505e6ffb4584281ceca
- ComfyUI_smZNodes: https://github.com/shiimizu/ComfyUI_smZNodes.git @ fa16c4dca9068706966728376e5d3ecad92f7a91
- ComfyUI_tinyterraNodes: https://github.com/TinyTerra/ComfyUI_tinyterraNodes.git @ 15411635b1d49794372e730091654521e3155dce
- cg-use-everywhere: https://github.com/chrisgoringe/cg-use-everywhere.git @ 61e7bb9399b5f3cac9b1ff9a1197c5abc45edf21
- comfyui-openpose-studio: https://github.com/andreszs/comfyui-openpose-studio.git @ f61ac04cb65a325568584837cd4205431648c7cc
- comfyui_controlnet_aux: https://github.com/Fannovel16/comfyui_controlnet_aux.git @ c2655d2970d810d8a3d71deed204cdf416b66132
- efficiency-nodes-comfyui: https://github.com/jags111/efficiency-nodes-comfyui.git @ 4579b7d6076b2870998a08f5d37883fbc8261ff2
- rgthree-comfy: https://github.com/rgthree/rgthree-comfy.git @ bc48c6aaeca87bedbc14245d89f9bc6be37a630e

## Model SHA-256

- control_sd15_inpaint_depth_hand_fp16.safetensors: 944b74b8ed3701117ffe5550026bbff2c8616f1c92b1bb2fee00e5349ff46256
- graphormer_hand_state_dict.bin: b78081d105dc730c179eb0e2366bea999ceb4363070bb3aa1ae31fcf878a8a41
- hrnetv2_w64_imagenet_pretrained.pth: 41ed675bcd1f4f4b62a49bad64901f08f8b67ed744b715da87738f926dae685c
- sd-v1-5-inpainting.ckpt: c6bbc15e3224e6973459ba78de4998b80b50112b0ae5b5c67113d56b4e366b19

## Validation and limits

- OpenPoseStudio, MeshGraphormer-DepthMapPreprocessor and MaskDetailerPipe were registered in an isolated ComfyUI instance; no complete inpainting workflow or full AnimeFix workflow was run.
- MeshGraphormer successfully produced a depth map of the owner-supplied hand photo. Its implementation uses bundled MANO model files. The official MANO licence limits use to non-commercial scientific research, non-commercial education or non-commercial artistic projects, and restricts commercial output. Treat the map and any derivative outputs as research pending the owner’s licence decision.
- HandRefiner SD1.5 ControlNet and an SD1.5 inpainting checkpoint are staged. The checkpoint is a pickle-based .ckpt; the three depth weights include pickle-based .bin/.pth files. Loading third-party pickle files carries code-execution risk even when a publisher hash matches.
- The AnimeFix repository, its 10 additional listed custom node repositories, and several Python packages are staged. They are not all linked into the isolated runtime, not all transitive dependencies or model weights are installed, and the complete AnimeFix graph is untested.
- tinyterraNodes startup contains code that may remove a ComfyUI web-extension directory. Keep it unlinked until an isolated copy of ComfyUI and its paths are audited.
- The isolated Python target contains packages installed with --no-deps, so import success is not evidence that every transitive dependency is present.
- The original reference photograph is present under runtime/input and its generated depth map under runtime/output. These are local research artefacts, not game assets.

## Reference landmarks research

MediaPipe detected 21 landmarks in the owner-supplied reference photograph, labelling the hand `Left`. `reference-hand-landmarks.json` preserves the normalized detection. An initial rotation-and-scale alignment maps the photo wrist and middle fingertip onto the scene; `aligned-reference-landmarks-preview.png` shows the result. The yellow thumb extends away from the sleeve, so this is an exploratory alignment rather than an approved pose or a validated OpenPose rendering. Detector handedness and mirror conventions need owner review. No model generation occurred in this step.

The owner confirmed that the yellow thumb should be on the side shown in the exploratory scene alignment. `reference-hand-openpose.json` expresses the 21 aligned landmarks in the 768×768 hand-crop coordinates as OpenPose-style hand data. The mapping uses the photo's detected landmarks and a rotation/scale transform; the map has not yet been rendered through OpenPose Studio or validated as suitable conditioning. No generation was run.

## Three-method comparison attempt

Owner approved two attempts for each of OpenPose, HandRefiner and an AnimeFix-style detailer. On 2026-11-24 the first isolated start on port 8189 failed because the port was already occupied. An isolated server started on 8191 and rendered the initial OpenPose JSON as an all-black image, so the map needs correction and validation. The server then stopped unexpectedly. GPU 1 was observed at 23,856 MiB and 100% utilization, with another process using 23,578 MiB. No image-edit generation was submitted; no other process was touched. The full AnimeFix graph is not yet installed or validated. The three-method comparison remains pending.

## Sleeve reconstruction trial

The original crop and a sleeve reconstruction ran through the same OpenPose
graph with the same expanded mask, pose map, prompt and seed 23. The original
crop retained the old hand silhouette. With the silhouette erased, the model
extended the sleeve and ended the forearm without drawing a hand. Both outputs
changed nearby trim or chain details within the wider edit area. No edit was
selected. See `comparison-sleeve-seed23.jpg` and
`graph-validation/sleeve_trial.py` for the comparison and preparation steps.

## Painted guide trial

The pose-derived hand was painted onto the reconstructed sleeve and submitted
to the OpenPose graph with seed 23 and denoise 0.55 on CPU. The resulting hand
remains a flat silhouette with clipped fingertips. The reused mask does not
fully cover the new hand position, so this is not a valid test of whether a
properly masked painted guide can be refined. The painted guide and workflow
are saved as runtime/input/painted-hand-guide.png and
graph-validation/openpose-painted.json.

## Full guide mask trial

Expanded the mask around the painted silhouette and reran seed 23 at denoise
0.55. The output remains flat with truncated fingertips. A later measurement
showed the preceding mask already covered 99.6% of painted pixels on average,
so the earlier attribution to incomplete mask coverage was unsupported.
The revised mask covers 100%. The image and graph remain research artifacts.

## HandRefiner inpainting conditioning

Compared the earlier seed-23 graph with an InpaintModelConditioning graph,
using the same prompt, mask, crop, reference depth, denoise and control
strength. The new graph ran on CPU. It produced a hand with dark, malformed
fingers and distorted the cuff and torso. The thumb did not resolve on the
desired side. This result is not a keeper. The independent CPU/GPU backends
may also introduce numerical differences, so this is a practical comparison,
not a strictly controlled numerical experiment.

## GPU HandRefiner at control strength 0.55

Reran the inpainting-conditioning graph with seed 23 and denoise 0.75, changing
ControlNet strength from 0.70 to 0.55 and executing on GPU 0. The result still
has dark distorted fingers and fails to place a distinct thumb correctly.
Since both strength and CPU/GPU backend changed, this does not isolate either
factor. Saved as runtime/output/trial-handrefiner-gpu-strength055_00001_.png.

## Matched depth inputs and artwork cutout

The three GPU 0 runs share seed 23, denoise 0.75 and the same prompt and mask. Both depth controls used strength 0.55. The original-depth render retained a smooth wrist and skin and is an owner-review candidate. The external photo depth moved the fingers and introduced dark overlaps. The no-control render had a hooked digit. This single-seed comparison shows sensitivity to the depth input.

- [Depth previews and initial placement](intermediate-depth-artwork.jpg)
- [Matched outputs](depth-test.jpg) and [original-depth scene preview](runtime/output/original-depth-scene-preview.png)
- [Cutout and attempted landmark warp](cutout-stages.jpg). The warp fractured fingers. The simple flip retained nail detail.
- [Wrist seam composite](runtime/output/cutout-seam-composite.png). A bright join remains and the thumb is close to the fingers.

[Original-depth seeds 23, 24 and 25](original-depth-seeds.jpg). Seed 25 has the clearest nail detail, while seed 23 is a useful baseline. All three keep roughly the original finger layout and the thumb on image-left. HandFixer was deferred after the owner selected the original-depth direction.

## Seed 23 calibration (prepared before sampling)

The [alignment preview](seed23-calibration.jpg) shows the original depth contour over the selected output. The image-right upright digit has no corresponding tip in the contour. The proposed depth edit adds a short image-right thumb while retaining the original four depth lobes. Its placement is an art-direction hypothesis.

All three prepared graphs share seed 23, strength 0.55, denoise 0.75 and the approved prompt. Each uses the core ImageCompositeMasked node to blend the decoded edit back into the original crop. The raw baseline differed by an average 3.44 channel levels (out of 255) across the 397,152 pixels outside the editable area. A [baseline composite preview](seed23-composite-preview.png) was computed from the saved output.

1. [Baseline](graph-validation/seed23-baseline-composite.json) uses the original depth and full control duration.
2. [Local thumb](graph-validation/seed23-local-thumb.json) changes only the depth input relative to baseline, aside from output naming. Inspect handedness, extra digits and cuff contact.
3. [Early release](graph-validation/seed23-early-release.json) uses the original depth and ends control at 75% of the schedule to test surface detail. Timing rationale: [Krita AI Diffusion control layers](https://docs.interstice.cloud/control-layers/). This setting is experimental.

No diffusion samples from this calibration batch have been generated.

## Seed 23 calibration results

[Three results](seed23-calibration-results.jpg) ran on GPU 0 using the same seed, prompt, masks and compositor. The local depth thumb did not generate a distinct thumb in the target position. Ending depth control at 75% subtly changed the fingers and shading, with no convincing anatomy correction. The baseline remains the clearest of the three. These are crop comparisons and have not been promoted as full-scene assets.

## Seed 23 localized second pass

The [HandRefiner inference code](https://github.com/wenquanlu/HandRefiner/blob/main/handrefiner.py) masks source conditioning and supplies depth separately. [Krita selection fill](https://docs.interstice.cloud/selections/) describes separating context from the edit and final blend. We adapted these ideas by starting from the selected composite, masking the unwanted upright digit and desired thumb together, then compositing onto that same baseline. The preceding mask already gave the changed depth region 96.4% mean edit weight.

[Four matched runs](redraw-sweep.jpg) crossed sampler denoise 0.75/1.0 with depth strength 0.55/0.95. Seed, text, mask, edited depth, sampler and device were fixed. At 0.75 the upright digit persisted even as a thumb appeared. Both 1.0 outputs show four fingers and an image-right thumb. At 0.55 the thumb is broader and rounded; at 0.95 it is slimmer. Both need surface detail. All four exactly preserve baseline RGB pixels where the second-pass mask is zero. Single seed and crop only. Graphs are under graph-validation/redraw-d*-c*.json.
