# Anime art production

## Contents

- 1. Anime art production
- 2. Start with the game camera
- 3. An art bible is a set of constraints
- 4. Build a reusable character sheet
- 5. Keep the pinned model as baseline
- 6. Parameter experiment: one dial at a time
- 7. Prompt for design, not endless detail
- 8. Read the staged ComfyUI workflow
- 9. Structure before texture
- 10. Control strength is not control timing
- 11. Consistency comes from references and review
- 12. Repair anatomy with a drawn guide
- 13. Paint → generate → paint in Krita
- 14. Create from scratch with CV priors
- 15. LLM + MCP: real tools, bounded edits
- 16. Give the agent an observable task
- 17. LoRA training is a production investment
- 18. Review at delivery size
- 19. A 60-minute production exercise

## 1. Anime art production

Project Rogue Play • artist-led pipelines • T0 teaching examples

- Art direction
- Controlled generation
- Human + agent edits

Anime-only companion. Original vector illustrations are schematics, not approved character designs or generated inference results. Sources checked 6 November 2026.



## 2. Start with the game camera

Design for where the asset will actually appear.

- Portrait: expression and face
- Card: readable action silhouette
- Sprite: stable feet and outline
- Background: quiet gameplay area

Asset classes come from existing repository workflows. Examples are production guidance, not changes to approved scope.



## 3. An art bible is a set of constraints

Lock the visual grammar before increasing output volume.

- Line: controlled contour weights
- Color: limited shared palette
- Light: repeatable cel-shadow shapes
- Design: adult fictional cast

Use the repository art bible as authority. Palette below is an original teaching palette, not a replacement project palette.



## 4. Build a reusable character sheet

Separate identity from pose and expression.

- Front / three-quarter / profile
- Hair silhouette and costume landmarks
- Neutral light and color swatches
- Mark features that must never drift

The diagram is a simplified stylized character, not an age or anatomy reference. Use approved adult designs for production. Review silhouette, costume and proportions; a face embedding alone cannot establish consistency.



## 5. Keep the pinned model as baseline

This repository already chose Illustrious XL v2.0.

- Load exact model hash from lock
- Pair the approved VAE and controls
- Animagine is a comparison candidate
- Do not silently replace production weights

Local evidence: docs/design/art_pipeline_v0.md and game/tools/art/comfyui/models.lock.json. Model card calls the hosted version v2.0-STABLE. Model-card labels do not prove local file identity.

Illustrious XL v2.0: https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0
Animagine XL 4.0: https://huggingface.co/cagliostrolab/animagine-xl-4.0

## 6. Parameter experiment: one dial at a time

Suggested sweep, not a new production preset.

- Steps 20 / 28 / 36
- CFG 4 / 5.5 / 7
- Fixed seed, prompt and canvas
- Then validate winner on new seeds

Use the checked-in workflow as baseline. A possible SDXL-family comparison is DPM++ 2M/Karras; checkpoint-specific alternatives should be evaluated separately. These values are heuristics, not official Illustrious recommendations.

ComfyUI KSampler: https://docs.comfy.org/built-in-nodes/sampling/ksampler

## 7. Prompt for design, not endless detail

Keep stable identity tokens separate from shot variables.

- Identity: hair, costume, adult design
- Shot: gesture, camera, focal action
- Style: line and shadow vocabulary
- Avoid incompatible checkpoint tag dialects

Respect the downloaded model version. Treat prompt templates as versioned data. Generate text-free artwork; labels and card rules belong in the localized UI.

Illustrious XL v2.0: https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0
Animagine XL 4.0: https://huggingface.co/cagliostrolab/animagine-xl-4.0

## 8. Read the staged ComfyUI workflow

Repository JSON is rp-comfy-segments@1, not a raw UI graph.

- Base + adapters
- Control + sample
- Refine + decode
- Finish + ship

Local workflows live under game/tools/art/comfyui/workflows. run_batch.py assembles staged segments. Do not upload this schema as though it were a native exported UI workflow. Optional controls are off by default in card_art.json.



## 9. Structure before texture

Every condition should have one clear responsibility.

- Pose → gesture
- Linework → silhouette
- Depth → overlap
- Reference → appearance

Inspect and repair guides before sampling. Do not assume photographic pose/depth estimators work reliably on stylized anatomy. Verify family compatibility for each adapter.

Krita control layers: https://github.com/Acly/krita-ai-diffusion/blob/main/docs/src/content/docs/control-layers.mdx

## 10. Control strength is not control timing

Illustrative schedules; not measured quality curves.

- Full interval: hold structure
- Early interval: release detail
- Late interval: preserve initial layout

Krita control-layer documentation describes start/end ranges over sampling steps. Try strength 0.5/0.75/1.0 only as an experiment; scales depend on implementation.

Krita control layers: https://github.com/Acly/krita-ai-diffusion/blob/main/docs/src/content/docs/control-layers.mdx

## 11. Consistency comes from references and review

A repeated seed is not a character identity system.

- Lock checkpoint and design sheet
- Crop references deliberately
- Keep costume and palette landmarks
- Test several scenes and viewpoints

Reference adapters may copy unintended pose/background. Add LoRA only when reference conditioning plateaus. Suggested LoRA weight sweep 0.4/0.7/1.0; test held-out scenes and failure cases.

Krita control layers: https://github.com/Acly/krita-ai-diffusion/blob/main/docs/src/content/docs/control-layers.mdx
Illustrious XL v2.0: https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0

## 12. Repair anatomy with a drawn guide

Correct geometry before regenerating surface detail.

- Duplicate the source
- Draw the corrected contour
- Inpaint only useful context
- Composite and repaint boundaries

A long negative prompt does not replace a corrected silhouette. Try low/medium edit strength before large changes. Denoise 0.25/0.45/0.65 is an experiment, not a universal repair recipe.

ComfyUI KSampler: https://docs.comfy.org/built-in-nodes/sampling/ksampler

## 13. Paint → generate → paint in Krita

Keep every accepted decision reversible.

- Final paintover
- Accepted patch
- Generated alternatives
- Flats + linework
- Reference + sketch

Suggested layer organization. Krita AI Diffusion integrates generation into the canvas; custom workflows and control layers depend on compatible backend versions. Save the layered master and workflow together.

Krita AI Diffusion: https://github.com/Acly/krita-ai-diffusion
Krita control layers: https://github.com/Acly/krita-ai-diffusion/blob/main/docs/src/content/docs/control-layers.mdx

## 14. Create from scratch with CV priors

The final artwork can contain zero generated pixels.

- Sketch thumbnails by hand
- Use masks or pose as suggestions
- Paint final linework and color
- Ask an LLM to organize and inspect

Computer vision is useful as a selection or geometry assistant. Human correction is essential. Measuring cleanup time prevents automation from becoming extra work.

Krita AI Diffusion: https://github.com/Acly/krita-ai-diffusion
Krita control layers: https://github.com/Acly/krita-ai-diffusion/blob/main/docs/src/content/docs/control-layers.mdx

## 15. LLM + MCP: real tools, bounded edits

Community bridges differ in editor and platform support.

- Discover tool schemas
- Read layer state and preview
- Edit on a new layer
- Inspect, accept or undo

Krita MCP documents native-stack restrictions for pixel/history operations. GIMP MCP requires its editor plugin and server. Repository claims were read; neither bridge was installed or tested for this deck. Do not assume tool names or capabilities.

Krita MCP bridge: https://github.com/thuanlm215/krita-mcp
GIMP MCP bridge: https://github.com/tifyr/gimp3-mcp

## 16. Give the agent an observable task

Example: recolor an accessory, preserve the character.

- Preserve face, linework and silhouette
- Change only the selected accessory
- Return two editable alternatives
- Stop after three failed iterations

Proposed collaboration contract. Include document revision, layer ID, canvas pixel coordinates and an undo transaction in a custom bridge. A successful tool response does not prove a visually correct result.

Krita MCP bridge: https://github.com/thuanlm215/krita-mcp
GIMP MCP bridge: https://github.com/tifyr/gimp3-mcp

## 17. LoRA training is a production investment

Do it only when repeated assets justify the maintenance.

- Curated licensed adult-character data
- Varied poses, framing and backgrounds
- Held-out scenes before training
- Compare identity and prompt freedom

The repository has game/tools/art/lora_training tooling. Use its dataset validator and pinned trainer. Do not invent one learning rate for every adapter family. Detect overfitting via copied backgrounds, costume leakage and reduced pose freedom.



## 18. Review at delivery size

The most detailed candidate may be the least useful.

- Readable silhouette
- Stable design across the set
- Clean lines and alpha edges
- Less human cleanup per accepted asset

Use a fixed set of project briefs. Record seed, model hash, control settings, render time and correction time. No model-quality benchmark was performed for these decks.



## 19. A 60-minute production exercise

Finish one editable asset, not a giant candidate folder.

- 10 min: brief + guide
- 15 min: compare candidates
- 25 min: paint + local repair
- 10 min: review + provenance

Workshop proposal. If the backend is unavailable, do the painting-first route. Do not spend the workshop downloading a model.


