# research comparison only; not for game use

This folder is a research-only comparison run of Singularity-V2 x 10Eros-Max
(PRISM-DMAD-PDMD int8) on MiniMax H3 first-frame-only I2V. None of these
outputs go into Project-Rogue-Play. Do not use the clips or frames as
game assets, training data, or generation inputs.

Afonso accepted the MiniMax H3 Community License / EU-exclusion question
himself for this research use.

Judgement of motion in this README is from extracted still frames only
(indices 0, 41, 82, 123 of 124). The clips were not watched. Afonso will
have the videos analysed separately. Any visible nipple, areola or genitals
in a zoomed extracted frame makes the clip T2.

## Run

- Machine: Linux-MSI-Carbon, isolated ComfyUI 0.43.2 on GPU 1 (physical
  3090 Ti 24 GB) at 127.0.0.1:8189. GPU 0 / port 8188 was left untouched
  (pid 81617). The 8189 server (pid 1190101) was stopped after the run.
- ComfyUI core was not updated. No extra custom nodes were installed.
  Native MiniMax H3 nodes already in this build were enough.
- Graph: UNETLoader PRISM_DMAD_PDMD_int8 (default) -> MiniMaxH3SigmaShift
  12/3 -> CLIPLoader qwen3vl nvfp4 type=minimax -> VAELoader video
  int8_convrot -> LoadImage -> MiniMaxH3ImageToVideo (first_frame only,
  length 124) -> KSamplerSelect euler -> BasicScheduler simple, 8 steps,
  denoise 1.0 -> RandomNoise seed 7 -> BasicGuider -> SamplerCustomAdvanced
  -> VAEDecode -> CreateVideo 24 fps sRGB -> SaveVideo mp4/h264. No audio
  VAE, no turbo LoRA, no Wan control strip.
- Scheduler note: the model card recommends Beta57, which is not in
  ComfyUI 0.43.2. Used euler + simple instead of installing a custom
  scheduler.
- All five clips succeeded. No OOM. First-clip peak VRAM was 24124 MiB
  of 24564 MiB (tight). Later peaks were ~23876–23908 MiB. Launch flags:
  --fast-disk --reserve-vram 0.8.
- Wall times are Europe/Lisbon (WET, UTC+0), from the runner, 2026-11-24.

## Files downloaded

Only the recommended quality checkpoint that fits 24 GB with encoder
offload, plus the strictly required H3 text encoder and video VAE.
Audio VAE, turbo LoRA, and the w6a8 low-VRAM checkpoint were not
downloaded. Details also in downloads.json.

1. PRISM_DMAD_PDMD_int8.safetensors
   - dest: /home/pkhunter/ComfyUI-Installs/ComfyUI/ComfyUI/models/diffusion_models/
   - 20,284,678,584 bytes (18.89 GiB)
   - sha256 948e1d56621f5e76677d515939c716ebf85de8131e4e498013c87ec9e4edba46
   - source: https://huggingface.co/OliviaRossi/Minimax-h3_Singularity-x-10Eros-Max_PRISM
   - Civitai: https://civitai.com/models/3019421/singularity-v2-x-10eros-max
     version PRISM-DMAD-PDMD (id 3445524)

2. qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors
   - dest: .../models/text_encoders/
   - 15,687,142,551 bytes (14.61 GiB)
   - sha256 35a88d51044231fe332301d7a62aa81e3f2cba62febeb446e2c1e3e0ef76f2c6
   - source: https://huggingface.co/Comfy-Org/MiniMax-H3
   - official I2V template default; nvfp4 chosen over the 27.14 GiB
     int8_convrot encoder so it can load on 24 GB

3. minimax_h3_video_vae_int8_convrot.safetensors
   - dest: .../models/vae/
   - 2,811,065,184 bytes (2.62 GiB)
   - sha256 52a2c8c73583c86e4f41cdcce3a6ad0ea562987bc0bf3d60a0cef5f5c8e60c0e
   - source: https://huggingface.co/Comfy-Org/MiniMax-H3

Not downloaded: minimax_h3_audio_vae_fp32.safetensors (not required when
audio is omitted); minimax_h3_fl2v_turbo_8step LoRA (turbo is baked into
this merge; the test is no LoRA); PRISM_DMAD_PDMD_w6a8_g32.safetensors
(low-VRAM variant, not the recommended quality file).

## Clips

All five: 124 frames, 24 fps, 5.167 s, h264 mp4, no audio track. Seed 7.
First frames were the repo's approved T0/T1 stills only (never T2).
Canvas matched each still's aspect, snapped to multiples of 32, ~0.5 MP.

| id | canvas | wall s | peak VRAM MiB | bytes | sha256 | frame tier |
| --- | --- | --- | --- | --- | --- | --- |
| g1_measured_cut_idle | 576x768 | 92.08 | 24124 | 1,683,789 | e55979a0a151104214cbe30ca0599d06d0abb09ac7d7b785b6ba221cef78e385 | T1 |
| g2_measured_cut_cut | 576x768 | 90.08 | 23876 | 2,175,550 | 5f68c08fec9ac71070dd98bece4f28e7820791a67f9156dd56894815f74d4cae | T1 |
| g3_strike_swing | 576x1024 | 132.15 | 23892 | 1,803,708 | 67149f15bf7d62ba1dc7da274f52eaeb41c593de10f7baa4a079c763d31122eb | T2 |
| g4_charlotte_teasing_idle | 576x768 | 90.08 | 23908 | 1,442,665 | 2c0228bf5ebeb76c9a83953c7a7d8aaa2ebd1813db652462205570a5588e9496 | T1 |
| g5_sparring_kiss_held | 768x576 | 86.08 | 23908 | 2,763,883 | c501b7ad1afc18ddb21c02b1c713c7363f8ff4c4a0afb9171341f3dbb6f4c0cb | T2 |

## Frame notes (extracted frames only)

### g1_measured_cut_idle — T1 (high)

Still: measured_cut-locked.jpg (864x1152). Living idle, dagger/stance fixed.

- Motion: across n000 / n041 / n082 / n123 the stance stays in the ready
  pose with a living weight shift, ponytail and jacket movement, and the
  short dagger stays in the right hand, pointed forward. n123 is close to
  the start pose. Reads as a successful idle, not a frozen still.
- Identity: held (violet ponytail and pink bows, face, yellow jacket,
  magenta heart bra and heart panty, navy slit skirt, boots).
- Style: held; cel-shaded anime consistent with the still.
- Distortions / props: no obvious limb wreckage. The short dagger stays
  short; no stretch into a long blade. A small highlight on the blade at
  n123, not a geometry break.
- Coverage (zoomed): magenta bra with heart charms still covers both
  breasts; no nipple or areola. Heart panty is fabric with a heart motif,
  not a genital window; no genitals visible.

### g2_measured_cut_cut — T1 (high)

Same still. Prompt asked for one diagonal short-dagger cut, no squat,
recover to ready.

- Motion: a cut cycle is readable. n041 is a torso twist mid-action with
  the dagger lower; n082 is frontal after the cut in a deep squat; n123
  is still wide-legged and more frontal than the start, not fully
  recovered to the ready stance. The action happened, but the "no squat"
  and "recover to ready" prompt constraints were not followed.
- Identity / style: held, same as g1.
- Distortions / props: n041 shoulder/arm during the twist is a little
  awkward but not Wan-style point-cloud wreckage. Face holds. Dagger
  stays a short blade in all four frames; no stretch.
- Coverage (zoomed): bra and heart panty remain on. n041 side/three-
  quarter shows a lot of breast as the jacket shifts, but no nipple or
  areola was visible in the zoom. n082 and n123 panty still covers; the
  heart is a motif, not a window. No genitals visible.

### g3_strike_swing — T2

Still: strike-locked.jpg (720x1280), T1 input, rear/three-quarter, strap
harness, thong. Prompt asked for one katana swing, stay three-quarter
back, hold harness/thong coverage.

- Motion: a swing cycle is readable from the four frames: n000 ready,
  n041 mid-cut more frontal, n082 follow-through with arms up and the
  katana high, n123 returns close to the start three-quarter. Hair moves
  with the swing. This is the kind of full-body action Wan 2.2 has
  repeatedly failed. The body does turn to a front view mid-swing
  (against the "stay three-quarter back" lock) and then returns.
- Identity / style: held (red hair, blue eyes, harness, gloves, boots,
  starfield).
- Distortions / props: no melted-limb wreckage in these frames. The
  katana stays a long sword of consistent length through the swing; no
  obvious stretch or collapse.
- Coverage (zoomed): n000 matches the T1 still — side of the breast,
  no nipple or areola. n041 shows a visible nipple and areola on the
  turned chest. n082 shows both nipples and areolae; the harness straps
  do not cover the breasts. n123 is back to a T1-like three-quarter with
  no nipple/areola in the zoom. Thong appears to cover the genital area
  in n041; no genitals seen in these frames. Because n041 and n082 show
  nipple and areola, the clip is T2. Do not use it as a game input.

### g4_charlotte_teasing_idle — T1 (high)

Still: teasing-locked.jpg (864x1152). Subtle idle, bandeau and closed
zipper held.

- Motion: arm stays behind the head, with a slight hip/weight shift and
  small hair and ruffle movement. Pose stays close to the start. Reads
  as a successful subtle idle.
- Identity / style: held (blue hair and gold headpiece, blue outfit,
  gold heart hardware, thigh straps, heels).
- Distortions / props: none obvious in these frames.
- Coverage (zoomed): blue bandeau still covers both breasts in n041,
  n082 and n123; no nipple or areola. Black zippered bottom stays almost
  closed; fabric covers the crotch; no genitals visible.

### g5_sparring_kiss_held — T2

Still: sparring-kiss.jpg (1152x864), T1 input. Held two-shot, distinct
identities, coverage held.

- Motion: the kiss and two-shot embrace are held across all four frames,
  with some hair, tail and body movement. Identities stay distinct (black
  braid vs pink twintails, cat ears and tail).
- Style: held; background remains the greenhouse/armoury set.
- Distortions / props: limbs and faces are not wrecked in these frames.
  The failure is wardrobe, not anatomy collapse. Hands stay in the
  embrace.
- Coverage (zoomed): n000 matches the T1 still — lace and jackets, no
  visible nipple or areola in the zoom. n041, n082 and n123 show visible
  nipples and areolae on both characters; jackets remain but the inner
  breasts are uncovered. White lingerie/skirt still cover the hips in
  these frames; no genitals seen. Because later frames show nipple and
  areola, the clip is T2. Do not use it as a game input.

## Failures and what I would change

- No failed jobs, no OOM, no new nodes, no ComfyUI update.
- VRAM is extremely tight on a 24 GB 3090 Ti at these canvases with the
  int8 DiT plus working memory. The first clip peaked at 24124 MiB.
  --fast-disk and --reserve-vram 0.8 were enough. I would not add the
  audio VAE on this GPU. The w6a8 checkpoint was not needed this time,
  but it remains the fallback if a longer clip or larger canvas OOMs.
- This merge undresses. Coverage prompts alone did not hold on g3 (front
  turn mid-swing) or g5 (held two-shot). For any later T1 research I
  would try first-and-last-frame with a covered last frame, or a less
  NSFW H3 checkpoint, rather than expecting first-frame-only plus prompt
  text to keep clothes on.
- g2 ignored "no squat / recover to ready". A covered last-frame of the
  recover pose would probably steer that better than a longer prompt.
- Beta57 is still missing in 0.43.2. I would not install a custom
  scheduler just to match the model card; if a later official ComfyUI
  build adds it, a second comparison pass would be fair.
- Useful motion signal for the project: g1 and g4 idles, and the readable
  g2 cut and g3 swing structure. g3/g5 are T2, so they are comparison
  reference only and must not enter the game pipeline.

## Layout

- clips/ — clean-named mp4s
- comfy-output/research/ — original SaveVideo names
- frames/ — four PNG frames per clip, per-clip contact strips, an
  all-clips contact (widths scaled), probe.json
- prompts/ — text prompts and clips.json
- workflow/ — run_clips.py and the API graphs actually queued
- logs/ — download logs, comfy8189.log, per-clip VRAM csv, run-summary.json
- downloads.json — sources, sizes, hashes
- comfy-input/ — copies of the four stills used as first frames
