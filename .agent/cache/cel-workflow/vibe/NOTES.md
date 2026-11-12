# cel-workflow / vibe — assembly review (NOTES)

workflow.json is `character_portrait.v1.json` copied forward byte-for-byte; this slice adds no nodes (it is the assembly review of the cel v2–v5 graphs).

## Shading facts read from the ten finish references (style only)

- One clean ink contour per edge, dark near-black line, consistent weight; no sketch doubling, no thick marker outlines.
- Shadows are discrete flat tone blocks with hard vector edges — 1–2 shadow tones per material, no gradient ramps inside skin, hair, or cloth.
- Specular highlights are hard-edged white shapes, not soft glows: glossy armor/paint/fabric (02, 03, 05, 08), crisp droplets on wet skin (04, 07, 09, 10, 11).
- Hair = flat base + large hard-edged shadow masses + one crisp highlight band; eyes = flat iris fill, hard pupil edge, separate white catchlights, heavy dark upper lash line.
- Backgrounds share the cel treatment: flat color fields, hard-edged clouds, rays, neon shapes (02, 05, 06, 08, 11); smooth gradients only as sky color (09), never on the figure.
- Key/rim light render as flat bright bands (02, 03, 06, 09), not soft falloff; saturated palette, form carried by lit-flat vs shadow-flat contrast.

## What this slice changes

Nothing in the graph: WAI checkpoint + sdxl_vae + EmptyLatentImage + CLIP encodes, one KSampler at denoise 1.0 from tokens, VAEDecode, ImageScale to ship size, SaveImage; controlnet and refine default to false.

## Stages in cel v2–v5 that fight flat cel, by mechanism

- img2img of a finished picture: v3-i2i base VAEEncodes `${controlnet_image}` (0.667 scale) and samples at `${denoise}`; v4-pose base does the same with `${init_image}`; v5-refine loads `${init_image}`, RealESRGAN-anime upscale, VAEEncodeTiled, resample at `${denoise}`.
- refine stage (default ON in v2-b2/v3/v4): decode → 1.5x → re-encode → KSampler denoise 0.35–0.4 — re-renders flats soft.
- detailer denoise: face/hand/eye_detail (default ON in v2-b2/v3/v4) run FaceDetailer inpaints at denoise 0.3/0.4/0.22, feather 8, force_inpaint; eye_detail hardcodes a character eye prompt.
- a LoRA: lora stage LoraLoader `${lora_name}` shifts the whole model.
- an IP-Adapter weight that changes the face: ipadapter stage IPAdapterAdvanced weight 0.7 on `${ipadapter_image}`, start 0.0 end 0.9.
- a canny trace of a photo: controlnet in v2-b2/v3-i2i runs Canny (0.4/0.8) on `${controlnet_image}` into the SDXL canny ControlNet at 0.7; v4/v5 controlnet is OpenPose at 0.85 — pose lock, not a shading fight.

## Pipeline order for the other workers' slices

base → line → style → sample → decode → finish → ship

base/sample/decode/ship come from this v1 copy; line, style, and finish are the other slices, between decode and ship, without re-entering the latent as img2img.

## First optional stage for a test, and why the rest stay off

Turn on `controlnet` only (with `pose_image`), strength 0.55 as written: it constrains pose without re-rendering pixels, so flat fills survive. Keep `refine` off — its 1.5x upscale plus denoise 0.4 resample softens cel flats.

## Recommended numbers

- First KSampler: EmptyLatentImage, denoise 1.0, no init image; seed/steps/cfg/sampler/scheduler/width/height from prompt tokens.
- controlnet if enabled: strength 0.55 on positive and negative; prompt weights at or below 1.15, style words only.
- ship: ImageScale lanczos, crop disabled, to ship_width x ship_height.

## Installed but not whitelisted (left out of the JSON; for the finish slice)

Required input names from object_info, output sockets in API order:

- ImageQuantize — required: image, colors, dither; output: IMAGE.
- RescaleCFG — required: model, multiplier; output: MODEL.
- AlignYourStepsScheduler — required: model_type, steps, denoise; output: SIGMAS.
- IPAdapterPreciseStyleTransfer — required: model, ipadapter, image, weight, style_boost, combine_embeds, start_at, end_at, embeds_scaling; optional: image_negative, attn_mask, clip_vision; output: MODEL.
- ControlNetApplyAdvanced — required: positive, negative, control_net, image, strength, start_percent, end_percent; optional: vae; outputs: positive, negative.
