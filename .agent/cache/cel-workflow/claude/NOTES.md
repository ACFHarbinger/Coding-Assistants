# Sampler slice: hard cel (claude)

Slice: KSampler configuration only. Base, sample, decode, ship copied from
character_portrait.v1.json. No ControlNet, IP-Adapter, upscaler, detailer, LoRA, init image.
KSampler inputs are ${seed} ${steps} ${cfg} ${sampler} ${scheduler} ${denoise}; nothing hardcoded.
Changed vs portrait graph: dropped the controlnet and refine segments; replaced
positive_block (empty) and negative_block with style-only words for flat shading and clean line.

## What I saw in the ten images (style only)
- Skin, cloth and hair are flat fills with 1 shadow tone. Shadow edges are hard
  and shaped (08, 09, 11, 06 cast-shadow shapes on skin and dress); no soft airbrush ramps on figures.
- Specular is hard-edged white blobs/teardrops with clean edges (04, 05, 07, 08, 09, 10, 11),
  glossy latex/vinyl as flat bands (02, 05). Not blended glow.
- Contour is thin, tight, and dark-toned (often a darker shade of the fill, not heavy black),
  unbroken at silhouette and along hair strands (03, 06, 08, 10). Interior lines sparse.
- Hair is clumped into sharp-tipped strands with a few hard highlight shapes (06, 08, 10, 11).
- Smooth gradients exist only in the backgrounds: sky ramps (08, 09, 11), bokeh/neon (02, 03),
  explosion flats with hard-edged light/dark cloud lobes (05). Figures stay flat even there.
- Texture/noise is absent in fills; stains and wet marks are flat shapes (07, 09).
- All ten read as one finish family (glossy hard specular, saturated flats). I could
  not test which checkpoint made them.

## Recommendation (untested; I did not queue anything)
- Checkpoint: keep WAI-Nsfw-Illustrious-16. Reason: no image points to the other
  base; hard glossy specular and saturated flats are what this checkpoint family is tuned for.
  Illustrious-XL-v2.0 is the neutral fallback if WAI flats look oversaturated.
- steps 30 (28-34 range). Enough to settle edges; more adds nothing to flats.
- cfg 6.0 (5.5 baseline). Reason: flats and hard shadow shapes need firmer prompt
  adherence; low CFG gives the soft, gradient-prone look the images avoid. Stay under 7 to avoid
  burnt saturation/crunchy edges.
- sampler_name dpmpp_2m. Reason: ancestral samplers (euler_ancestral) re-inject noise each step, leaving
  grain in fills; deterministic multistep converges to cleaner flats and sharper line. Fallback: euler.
- scheduler karras. Reason: spends more steps at low sigma where line and edge detail resolve.
  Fallback: normal (baseline) or sgm_uniform.
- denoise 1.0. Seed from the prompt.
- A/B plan for the owner's runs: baseline (5.5 / euler_ancestral / normal / 30) vs
  (6.0 / dpmpp_2m / karras / 30) on the same seeds. Judge fill noise and line breaks.

## Left out of JSON (installed, not whitelisted); names from /object_info
- RescaleCFG: required inputs `model` (MODEL), `multiplier` (FLOAT, default 0.7, 0.0-1.0).
  Outputs in API order: MODEL. Would sit between ckpt.model and KSampler.model; helps
  when CFG above ~6 oversaturates. Try multiplier 0.7.
- AlignYourStepsScheduler: required inputs `model_type` (COMBO: SD1, SDXL, SVD),
  `steps` (INT, default 10), `denoise` (FLOAT, default 1.0, 0.0-1.0).
  Outputs in API order: SIGMAS. Needs SamplerCustom/SamplerCustomAdvanced, which
  are also not whitelisted, since KSampler takes no sigmas. So not usable here.

## Available KSampler options (object_info)
Samplers include euler, euler_ancestral, dpmpp_2m, dpmpp_2m_sde, dpmpp_3m_sde, heun, uni_pc, res_multistep.
Schedulers: simple, sgm_uniform, karras, exponential, ddim_uniform, beta, normal, linear_quadratic, kl_optimal.

## Open
Nothing here is verified by a render. Sampler choice alone will not supply the contour; if
line stays soft, that needs a slice outside this one.
