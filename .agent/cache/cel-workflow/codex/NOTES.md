# Codex: ink structure

Viewed all ten finish references individually; observations concern style only.
- 02-neon-car: thin dark contours, large cool shadow fields, crisp cyan highlights and soft neon glow.
- 03-white-armor-katana: angular gray shadow planes, fine panel contours, compact white highlights.
- 04-rain-bamboo: broad muted shadows, pointed fold shapes, fine outlines and isolated bright droplets.
- 05-explosion: large stepped orange/cream shapes, dark overlap accents, sharply bounded reflections.
- 06-wings: light gray internal lines, broad pale shadow shapes, tapered separations and sparse highlights.
- 07-overalls: broad blue shadow regions, narrow crease lines, discrete bright highlights with little surface texture.
- 08-beach: crisp warm shadow boundaries, pointed hair highlight bands, fine brown contours.
- 09-sunset-shore: broad warm shadow masses, bright rim accents, sparse internal lines against a gradient sky.
- 10-train: pale angular fold shadows, thin contours, sharply separated dark areas and bright highlight patches.
- 11-athletic: red folds form pointed dark wedges; broad shadow bands coexist with fine outlines and small highlights.
Across the set, contour lines and shadow boundaries have different roles; shadows are not all outlined.
Soft background light and occasional gradients coexist with hard foreground shading.

## Graph change
Complete base -> line (optional) -> sample -> decode -> ship graph.
Base uses WAI-Nsfw-Illustrious-16 and sdxl_vae; sampling starts from EmptyLatentImage.
The sole KSampler has literal denoise 1.0; no init image, LoRA, detailer or second sample.
The line stage defaults to false. Enable with stages.line=true only when supplying controlnet_image.
LoadImage -> Canny -> two ControlNetApply nodes, one per conditioning polarity.
Both apply nodes share diffusion_pytorch_model.fp16.safetensors and strength 0.35.
This supplies spatial edge guidance; it does not quantize colors or guarantee ink thickness.
The caller must supply a separate, clean structural drawing at the generation aspect ratio.
Do not use the ten references, a character lock, a draft JPEG or a photograph as that source.
No reference identity, clothing, pose or composition is encoded in this workflow.
Game characters are adults; prompt blocks here contain style terms only, without weights.

## Recommended starting values (not render-tested)
Canny low_threshold=0.40, high_threshold=0.80 on the node's normalized scale.
Start strength=0.35 on both conditioning branches; compare 0.25/0.35/0.45 with a fixed seed.
High strength can freeze source contours, preserve unwanted texture edges, double lines,
and turn lighting boundaries into traced marks instead of letting the model simplify them.
A low threshold admits more texture; an excessive high threshold can drop fine intended lines.
Start 832x1216, 30 steps, CFG 5.0, dpmpp_2m, karras; denoise remains 1.0.
Keep shipping dimensions at the same aspect ratio; ship uses the base graph's Lanczos resize.
SaveImage uses the literal prefix rp/cel_ink; the caller selects the shipping dimensions.
Use a style-only positive_prefix override if the shared prefix fights this finish.
The runner still adds the shared negative block; this file does not change shared settings.
The runner's missing-image check covers controlnet, not line: callers must check the source exists.

## Interface verification
Read live GET http://127.0.0.1:8188/object_info; no POST, upload or generation.
Canny required inputs: image, low_threshold, high_threshold. Output socket order: IMAGE.
ControlNetApply required inputs: conditioning, control_net, image, strength.
ControlNetApply output socket order: CONDITIONING. It has no start/end schedule inputs.
The server marks ControlNetApply deprecated, but it is the runner-whitelisted interface requested.
No unwhitelisted node is needed for this slice.
