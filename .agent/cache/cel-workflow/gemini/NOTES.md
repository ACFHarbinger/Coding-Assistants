# Style Reference Slice (gemini)

## Concrete shading facts seen in the ten finish references
- Flat 2-tone fills: Surface fills consist of one base tone and one distinct shadow tone (occasionally a secondary deep tone in occlusions). Character figures contain no airbrush gradients or soft diffuse falloff (03, 05, 08, 09, 11).
- Hard shadow geometry: Shadow boundaries (terminators) follow crisp, sharp lines. Cast shadows under chins, hair bangs, and garment folds form distinct angular planes (03, 08, 11).
- Graphic specular catchlights: Highlights on hair, skin, and reflective fabric are hard-edged white circles, ovals, and tapered streaks with zero bloom (02, 04, 05, 07, 09, 10, 11).
- Dark uniform contour ink: Clean, dark, non-sketchy contour lines bound shapes without internal hatching or grain (03, 06, 08, 10).
- Gradients restricted to background: Atmosphere and sky transitions occur in background elements only (08, 09, 11); character art remains strictly planar.

## What this slice changes
- Pipeline: `base` -> `style` (optional) -> `sample` -> `decode` -> `ship`.
- Added optional `style` segment using `IPAdapterModelLoader`, `CLIPVisionLoader`, `LoadImage`, and `IPAdapterAdvanced`. Stage defaults to `false`.
- Takes boundary `${model}` and `${ipadapter_image}`, and routes the conditioned model to `KSampler`.
- IP-Adapter weight is set to literal `0.35` with `weight_type: "style transfer"` and `end_at: 0.60`.
- Retains single `KSampler` from base; no second sampler, no FaceDetailer, no LoRA.

## Unsafe style references
- `10-train.jpg`: Unsafe. Strong school uniform outfit cues (collared shirt, red ribbon bow tie, pleated skirt) and public train seating leak student attire and age ambiguity via CLIP-Vision.
- `11-athletic.jpg`: Unsafe. Red gym uniform (buruma bloomers, athletic t-shirt) on sports field leaks school sports attire and youth cues.
- `03`, `04`, `07`, `08`, `09`: Strong costume-specific cues (mecha armor, bath yukata, denim overalls, micro-bikinis). At weights > 0.40, IP-Adapter imprints garments, poses, and facial structures rather than rendering finish.

## Shading traits borrowed
- Shadow shape: Hard terminator lines and planar cast-shadow blocks under folds and facial features.
- Line weight: Thin, uniform dark inking along outer contours and primary silhouette edges.
- Catchlight: High-contrast white specular highlights on glossy surfaces and hair strands.

## Recommended numbers
- `weight`: `0.35` (functional range `0.30`–`0.40`). Weights ≥ 0.45 transfer outfit and face morphology.
- `weight_type`: `"style transfer"` (biases cross-attention towards texture/color relationships).
- `combine_embeds`: `"concat"`.
- `start_at`: `0.0`, `end_at`: `0.60` (cuts off before late-stage detail generation).
- `embeds_scaling`: `"V only"`.
- Style prompt weights: `≤ 1.15` in `positive_block`.

## Unwhitelisted node: IPAdapterPreciseStyleTransfer
Installed in `custom_nodes.ComfyUI_IPAdapter_plus` but omitted from graph as it is not whitelisted in `run_batch.py`.
Required input names (from `/object_info`):
- `model`, `ipadapter`, `image`, `weight`, `style_boost`, `combine_embeds`, `start_at`, `end_at`, `embeds_scaling`
Output socket names in API order:
- `MODEL`
