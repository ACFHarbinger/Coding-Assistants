# AI-Assisted Game Asset Creation Guide

**Sprites, sprite sheets, card art, UI, backgrounds, icons, and VFX for Project Rogue Play, made with AI and precise editing tools**

This guide is for anyone producing a game-ready asset: an artist at Krita, the owner directing a round, or an agent preparing files. It sits next to the [Image Generation and HITL Art Pipeline Guide](image_generation_and_hitl_art_pipeline_guide.md), the [Short AI Animations Guide](short_ai_animations_guide.md), the [Poses and Romance Scenes Guide](poses_and_romance_scenes_guide.md), the [Women's Clothing Design Guide](womens_clothing_design_guide.md), the [AI Game Development Guide](../ai_game_development_guide.md), the [Art Bible](../../bibles/art_bible.md), and [Art Pipeline v0](../../art_pipeline_v0.md). Those documents own model background, prompt wording, hosted-tool details, motion clips, what may ship, and the pinned ComfyUI runner. This one owns the path from an idea to a file Godot can load: which kind of tool to reach for, how to keep what is already right while changing one thing, how a person and an agent split the work, and how the result gets into the engine.

> **This is a guide, not a rulebook.** Everything here is guidance drawn from the linked tool docs, repositories, and this project's rounds. Tools change month to month, so adapt the advice when results say otherwise. Project rules, where they exist, live outside guide files (code, tests, hooks, and the owner's decisions). Content tiers (T0 / T1 / T2) and what may ship are owned by the [Game Design Document](../../game_design_document.md) and the [Art Bible](../../bibles/art_bible.md); assets follow the same tiers as the concept art they come from.

Checked against the linked primary sources on 2026-11-18. Star counts, last-activity dates, and versions are as read that day from each project's repository or page and will drift. Anything marked **[unverified]** was not confirmed at a primary source; anything marked **[experimental]** exists but is young, small, or untested on this project.

---

## Contents

- [1. How to use this guide](#1-how-to-use-this-guide)
  - [1.1 Recommended practice at a glance](#11-recommended-practice-at-a-glance)
- [2. Asset types and what "done" looks like](#2-asset-types-and-what-done-looks-like)
- [3. Choosing a path: generate, condition, edit, or build](#3-choosing-a-path-generate-condition-edit-or-build)
- [4. Generating from scratch](#4-generating-from-scratch)
- [5. Generating from previous outputs](#5-generating-from-previous-outputs)
- [6. Precise editing tools and what each one controls](#6-precise-editing-tools-and-what-each-one-controls)
  - [6.1 Krita and krita-ai-diffusion](#61-krita-and-krita-ai-diffusion)
  - [6.2 Blender as a 3D-to-2D control rig](#62-blender-as-a-3d-to-2d-control-rig)
  - [6.3 Photo-grade editors: Photoshop, Lightroom, GIMP, Photopea, Affinity, darktable](#63-photo-grade-editors-photoshop-lightroom-gimp-photopea-affinity-darktable)
  - [6.4 Pixel tools: Aseprite, Pixelorama, LibreSprite](#64-pixel-tools-aseprite-pixelorama-libresprite)
  - [6.5 Vector tools for UI: Inkscape and Affinity](#65-vector-tools-for-ui-inkscape-and-affinity)
  - [6.6 Layer decomposition: turning one picture into editable parts](#66-layer-decomposition-turning-one-picture-into-editable-parts)
- [7. MCP servers: letting an agent drive the tools](#7-mcp-servers-letting-an-agent-drive-the-tools)
- [8. Human-in-the-loop asset creation](#8-human-in-the-loop-asset-creation)
  - [8.1 Who does what](#81-who-does-what)
  - [8.2 Handoff points](#82-handoff-points)
  - [8.3 Worked examples](#83-worked-examples)
- [9. Getting assets into Godot](#9-getting-assets-into-godot)
- [10. Licences and provenance for tools](#10-licences-and-provenance-for-tools)
- [11. Lessons learned](#11-lessons-learned)
- [12. Open questions](#12-open-questions)
- [13. Sources](#13-sources)

---

## 1. How to use this guide

Read [§3](#3-choosing-a-path-generate-condition-edit-or-build) before starting any new asset. It is the decision that saves the most time: most of the frustration with image models on this project came from regenerating a whole picture to change one detail, and watching other details change with it. When something in an image is already right, the more reliable move is usually to keep those pixels and edit only the part that is wrong.

The rest of the guide is reference: [§4](#4-generating-from-scratch) and [§5](#5-generating-from-previous-outputs) for the generative steps, [§6](#6-precise-editing-tools-and-what-each-one-controls) for the editors, [§7](#7-mcp-servers-letting-an-agent-drive-the-tools) for agent control of those editors, [§8](#8-human-in-the-loop-asset-creation) for how a person and an agent share a job, and [§9](#9-getting-assets-into-godot) for import. Add a dated row to [§11](#11-lessons-learned) when a round teaches something.

### 1.1 Recommended practice at a glance

- **Edit before you regenerate.** If the face, outfit, and pose are right and one hand is wrong, a masked inpaint or a paint-over of the hand tends to keep everything else intact. A fresh generation, even with the old image as a reference, re-decides every pixel.
- **Prefer tools whose result you can predict.** A brush stroke, a layer transform, a Blender pose, or a fixed-seed graph with a mask gives the same result twice. A text-only instruction to a hosted editor might not.
- **Keep layered source files.** `.kra`, `.psd`, `.blend`, `.aseprite`, `.spine`, `.cmo3`. A flattened PNG is an export, not a source; the image guide's provenance notes rely on layered files ([image guide §21](image_generation_and_hitl_art_pipeline_guide.md#21-licences-steam-and-provenance)).
- **Split assets into parts early** when they will move or be reused: a character for skeletal animation, a background for parallax, a card for a frame drawn by UI.
- **Let an agent prepare and execute, and let a person pick and lock.** The same split the image guide uses ([image guide §15](image_generation_and_hitl_art_pipeline_guide.md#15-the-human-loop), [§19](image_generation_and_hitl_art_pipeline_guide.md#19-llm-agents-and-mcp)).
- **Work on copies when an agent has a brush.** Several MCP servers in [§7](#7-mcp-servers-letting-an-agent-drive-the-tools) can run arbitrary code inside the host app.
- **Import into Godot early and look at it in-game**, at the size the player sees, before polishing a file in isolation.

---

## 2. Asset types and what "done" looks like

The game is anime-style cel illustration: full-bleed card art with the frame drawn by UI, full-figure character art, and presented scenes ([image guide §2](image_generation_and_hitl_art_pipeline_guide.md#2-frames-grounds-and-the-pipeline-that-already-exists), [§18](image_generation_and_hitl_art_pipeline_guide.md#18-painting-posing-and-the-editing-stack)). Pixel art is a niche here (some UI icons at most), so most of this guide is about illustrated assets.

| Asset | Typical starting point | Where precision matters most | Usual Godot destination |
| --- | --- | --- | --- |
| **Card art** | Locked character concept, cropped or re-staged | Face and silhouette match the lock; head inside the frame; nothing important under the UI frame | `TextureRect` in the card scene; ship size per art pipeline v0 (360×576, 5:8) or the 3:4 concept frame ([image guide §22](image_generation_and_hitl_art_pipeline_guide.md#22-open-questions)) |
| **Character sprite, static** | Locked full figure, background removed | Clean alpha edge; consistent scale across the cast; near-black ground removed without halo | `Sprite2D` or `TextureRect` |
| **Character, animated (cutout / skeletal)** | Locked figure split into parts on layers | Joint overlaps painted so limbs rotate without gaps; consistent pivots | `Skeleton2D` + `Polygon2D`, or Spine runtime nodes; Live2D animations usually as exported sprite sheets ([§9](#9-getting-assets-into-godot)) |
| **Sprite sheet (frame-by-frame)** | Key poses drawn or posed, in-betweens drawn or assisted | Identical size, registration (feet on the same line), palette across frames | `SpriteFrames` on `AnimatedSprite2D` |
| **Backgrounds and rooms** | Generated plate, Blender blockout, or paint | Perspective and horizon held across variants; separable depth layers for parallax | `Sprite2D` / `TextureRect`, `Parallax2D` |
| **UI elements** | Vector or painted frames, panels, buttons | Crisp edges at every scale; stretchable centres | `NinePatchRect`, `StyleBoxTexture`, a `Theme` |
| **Icons** | A shared template and palette, then one icon per item | Same light direction, outline weight, size, and padding across the set | `TextureRect`, `Button.icon`, atlas |
| **VFX** | Hand-drawn or generated flipbook frames, or particle textures | Loop seam, alpha, additive-friendly black or transparent backgrounds | `GPUParticles2D` with a flipbook material, `AnimatedSprite2D`, shaders |

"Done" on this project means the owner has looked at it in context and said to lock it. Before that, a file is a draft, however polished.

---

## 3. Choosing a path: generate, condition, edit, or build

Think of the options as a ladder from least to most control. Climb down only as far as the job needs.

| Path | What it decides | What it keeps | Good for | Weak at |
| --- | --- | --- | --- | --- |
| **Generate from scratch** (text-to-image, hosted or pinned ComfyUI) | Everything | Nothing except your prompt and seed | First concepts, background plates, icon ideas | Matching anything that already exists |
| **Generate from a previous output** (reference edit, img2img, IP-Adapter, character LoRA, ControlNet) | Most pixels, steered by the reference | Identity and layout, roughly | Re-staging a locked character, variants, a matching set | Exact details; one-detail changes on hosted editors |
| **Masked edit** (inpaint, outpaint, regional prompt) | Only the pixels inside the mask | Everything outside the mask, exactly, on local graphs | Fixing a hand, a buckle, a prop; extending a canvas | Changes that need to reach outside the mask |
| **Manual edit** (paint, transform, liquify, colour adjust, layer work) | Exactly what you touch | Everything else | Small corrections, consistent line weight, colour grade | Large new content |
| **Build** (Blender pose and render, vector shapes, rigged parts) | Geometry, camera, pose, shape | Everything you have not moved | Hard poses, consistent angles, UI shapes, animation | Painterly surface quality on its own |

A useful rule of thumb on this project: if you can describe the problem by pointing at it ("this hand", "that strap"), a masked or manual edit is usually the right tool. If you can only describe it as a mood ("make it feel warmer"), a grade in a photo editor is usually better than a new generation. Regenerate when the composition itself is wrong.

The image guide has the model background behind this: why img2img and inpainting behave the way they do ([image guide §3.5](image_generation_and_hitl_art_pipeline_guide.md#35-editing-families-img2img-inpainting-instruction-edits-in-context-reference-edits)), and why hosted masks are often hints rather than hard boundaries ([image guide §7](image_generation_and_hitl_art_pipeline_guide.md#7-reference-image-editing-workflows)). On a local ComfyUI graph, a mask with a composite-back step keeps the unmasked pixels bit-for-bit; on most hosted editors it does not, so it is worth diffing the result against the source outside the mask.

```mermaid
flowchart TD
  A["What is wrong?"] --> B{"Composition or pose wrong?"}
  B -- yes --> C["Rebuild pose: Blender or pose skeleton, then ControlNet or a reference edit"]
  B -- no --> D{"Can you point at it?"}
  D -- yes --> E{"Small enough to paint?"}
  E -- yes --> F["Manual paint-over in Krita"]
  E -- no --> G["Masked inpaint, local graph, low denoise"]
  D -- no --> H{"Colour or light only?"}
  H -- yes --> I["Grade: Krita filters, Lightroom Classic, darktable, Photoshop adjustment layers"]
  H -- no --> J["New round from the reference, one change, at least 10 images"]
```

---

## 4. Generating from scratch

From-scratch generation is for when nothing exists yet. The image guide covers prompts, hosted tools, and filters in depth; the asset-specific points are these.

**Pick the frame for the asset, not for the model.** A card, a full figure, a 16:9 background, and a square icon each want their own canvas. Generate at a size the model handles well (the SDXL bucket `832×1344` for figures on the pinned graph), then normalise with `pipeline/src/assets/images/hitl/frame_norm.py` ([image guide §14](image_generation_and_hitl_art_pipeline_guide.md#14-scripts-for-framing-zoom-crops-and-provenance)).

**Plan for transparency.** Most sprites and icons need an alpha channel.

- The pinned pipeline already ends with `remove_background` before `ship` ([image guide §12](image_generation_and_hitl_art_pipeline_guide.md#12-comfyui-graphs-for-this-game)).
- [rembg](https://github.com/danielgatis/rembg) (MIT, about 25.6k stars, active) and [BiRefNet](https://github.com/ZhengPeng7/BiRefNet) (MIT, active) are common local matting tools. Check hair and semi-transparent cloth edges at full size; matting tools tend to eat fine strands or leave a dark fringe from the near-black ground.
- [LayerDiffuse](https://github.com/lllyasviel/LayerDiffuse) (Apache-2.0) generates images with real transparency; the [ComfyUI node](https://github.com/huchenlei/ComfyUI-layerdiffuse) supports SD 1.5 and SDXL. Both repos have been quiet since 2024–2025, so treat compatibility with current ComfyUI as something to test **[experimental]**.

**Backgrounds.** Generate the plate wide, then decide what needs to stay put across variants (horizon, vanishing point, the door the player clicks). If several rooms share a space, a Blender blockout ([§6.2](#62-blender-as-a-3d-to-2d-control-rig)) rendered as depth or line art and fed through ControlNet keeps the architecture identical while the paint changes. For parallax, plan the depth layers before generating; see [§6.6](#66-layer-decomposition-turning-one-picture-into-editable-parts) for splitting a finished plate.

**Icon sets.** Generate one icon you like first, then treat it as the reference for the rest ([§5](#5-generating-from-previous-outputs)). Writing a short icon style lock (light from top-left, two-tone shading, 2 px dark outline, 10% padding, same background) and pasting it into every prompt has worked better on other projects than describing each icon freshly **[unverified on this project]**. A shared Krita or Inkscape template with the frame, padding guides, and light direction makes the human pass faster.

**Seeds and logs.** On the pinned graph, the seed and the workflow file make a result reproducible; on hosted tools, log the model id and the exact prompt ([image guide §15](image_generation_and_hitl_art_pipeline_guide.md#15-the-human-loop)). A from-scratch round of at least 10 gives a readable spread.

---

## 5. Generating from previous outputs

Once an asset or character exists, most new work is conditioned on it. The image guide's [§7](image_generation_and_hitl_art_pipeline_guide.md#7-reference-image-editing-workflows) and [§13](image_generation_and_hitl_art_pipeline_guide.md#13-consistency-pose-reference-lora) are the detailed reference; this table is the asset-maker's summary.

| Technique | What it holds | What it lets go | Project notes |
| --- | --- | --- | --- |
| **Hosted reference edit** (xAI, OpenAI, Gemini) | Identity and body, roughly; layout of the first image | Small details, sometimes the very detail you asked to change | Kept Thal's and Nyx's bodies far better than text-to-image ([image guide §7](image_generation_and_hitl_art_pipeline_guide.md#7-reference-image-editing-workflows)). One hard change per round. |
| **img2img** (local) | Layout and colour masses | Detail, at higher denoise | 0.4 for polishing a sample; 0.78 kept a reference pose; 0.92 changed gloves and fishnets ([image guide §12.1](image_generation_and_hitl_art_pipeline_guide.md#121-three-graphs-one-character)). Change denoise or the prompt, not both. |
| **Masked inpaint** (local) | Every pixel outside the mask | Everything inside it | Detailer default 0.35. Keep the face out of a hand mask. |
| **ControlNet pose / depth / line art** | Pose, depth, or contours you supply | Surface, costume detail | Skeletons from `pose_maps.py`, not the non-commercial CMU weights ([image guide §2](image_generation_and_hitl_art_pipeline_guide.md#2-frames-grounds-and-the-pipeline-that-already-exists)). Blender depth and line-art renders work as inputs ([§6.2](#62-blender-as-a-3d-to-2d-control-rig)). |
| **IP-Adapter** | Style and broad identity from your own images | Exact features | Only the project's own approved images as references ([image guide §13.2](image_generation_and_hitl_art_pipeline_guide.md#132-reference-ip-adapter-and-only-our-images)). |
| **Character LoRA** | Recurring identity across many assets | Whatever the training set did not cover | Trained through the pinned kohya-ss checkout ([image guide §13.3](image_generation_and_hitl_art_pipeline_guide.md#133-character-lora)). |
| **Regional prompts** | Which description applies where | Blending at region seams | Useful for two- or three-character cards ([image guide §12.5](image_generation_and_hitl_art_pipeline_guide.md#125-regional-conditioning-for-two-or-three-characters)); krita-ai-diffusion does this with layers ([§6.1](#61-krita-and-krita-ai-diffusion)). |

**Turnarounds and model sheets.** A locked front view plus a side, back, and three-quarter view of each character gives every later round a better reference. Generate the extra views from the locked front (reference edit or IP-Adapter plus a pose skeleton per view), paint over the mismatches, and lock the sheet. After that, card art, sprites, and animation parts can all reference the same sheet.

**Chaining and re-anchoring.** Each approved output can become the next reference, but long chains drift. Re-anchor on the original locked image every few steps, as the image guide recommends for FLUX Kontext-style editors ([image guide §7](image_generation_and_hitl_art_pipeline_guide.md#7-reference-image-editing-workflows)).

**Style consistency across an asset set.** Carry the same style block (`game/tools/art/comfyui/prompts/_style.json`), the same checkpoint and LoRA hashes from `models.lock.json`, and the same post-process (upscale, grade) across a set. A grade applied as a saved preset (a Krita filter layer, a Lightroom Classic preset, a darktable style) is easier to repeat exactly than asking each generation to land the same palette.

---

## 6. Precise editing tools and what each one controls

| Tool | What it controls precisely | Source file | Agent access ([§7](#7-mcp-servers-letting-an-agent-drive-the-tools)) |
| --- | --- | --- | --- |
| [Krita](https://krita.org/) | Brush strokes, layers, masks, selections, transforms, filters, animation timeline | `.kra` | Python API; several community MCP servers |
| [krita-ai-diffusion](https://github.com/Acly/krita-ai-diffusion) | Masked inpaint/outpaint, control layers (pose, line art, depth), regions, live painting, all against your own ComfyUI | inside `.kra` | Through Krita; not an MCP server itself |
| [Blender](https://www.blender.org/) | Exact pose, camera, lens, light, geometry; renders depth, normals, line art | `.blend` | Official Blender Lab MCP; community MCP |
| [Adobe Photoshop](https://www.adobe.com/products/photoshop.html) | Layers, masks, adjustment layers, smart objects, actions | `.psd` | Community MCP servers; Adobe's hosted connector; Adobe local MCP in preview |
| [Adobe Lightroom Classic](https://www.adobe.com/products/photoshop-lightroom-classic.html) | Global and masked colour/tone edits, presets, batch sync and export | catalogue + sidecar | Community MCP for Lightroom Classic |
| [GIMP](https://www.gimp.org/) | Layers, channels, masks, filters, Python-Fu (GIMP 3) | `.xcf` | Community MCP |
| [Photopea](https://www.photopea.com/) | Browser editor with PSD support and a scripting API | `.psd` | Community MCP via a browser bridge |
| [Affinity by Canva](https://www.affinity.studio/) | Raster, vector, and layout in one app; scripting | `.af` | Official local MCP (beta) |
| [darktable](https://www.darktable.org/) | Non-destructive photo-style grading, styles, batch export | sidecar `.xmp` | Small community MCP servers |
| [Inkscape](https://inkscape.org/) | Vector shapes, exact sizes, boolean ops, SVG export | `.svg` | Community MCP servers |
| [Aseprite](https://www.aseprite.org/) | Pixel-exact drawing, frames, tags, slices, palettes, sheet export | `.aseprite` | Community MCP servers; CLI batch mode |
| [Clip Studio Paint](https://www.clipstudio.net/) | Line, flats, 3D drawing figures | `.clip` | Small community MCP servers **[experimental]** |

### 6.1 Krita and krita-ai-diffusion

Krita is already the project's paint-over tool ([image guide §18](image_generation_and_hitl_art_pipeline_guide.md#18-painting-posing-and-the-editing-stack)). The [krita-ai-diffusion](https://github.com/Acly/krita-ai-diffusion) plugin (GPL-3.0, by Acly, about 10.9k stars, active in November 2026) brings the generative side into the same document, which is the most direct answer to "edit, don't regenerate". From its README and [handbook](https://docs.interstice.cloud/):

- **Selection fill / inpaint:** select a region, generate only there. Everything outside the selection stays as painted.
- **Control layers:** scribble, line art, canny, pose (an editable vector skeleton layer), depth, normals, segmentation. Moving one joint on the pose layer and regenerating a masked region is a much smaller change than re-prompting.
- **Regions:** assign a prompt to a layer-defined area, so two characters on one card each get their own description.
- **Live painting:** the model reinterprets the canvas as you paint, for quick blocking.
- **Edit models:** text-instruction edits inside Krita.
- **Job queue and history:** every result is kept, so a person can pick from a batch without leaving the file.
- **Custom ComfyUI:** connect your own server and point it at the weights `models.lock.json` allows ([handbook: ComfyUI setup](https://docs.interstice.cloud/)).

A typical precise-edit pass: open the locked image on a copy, select the broken hand with a feathered selection, set the pose layer if the hand needs to move, generate a few options at low strength, pick one, paint the seam by hand, and save the `.kra` with the generated layers kept.

Krita also has a [Python scripting API](https://docs.krita.org/en/user_manual/python_scripting.html) and [animation tools](https://docs.krita.org/en/user_manual/animation.html) (timeline, onion skins, image-sequence render), so a Krita document can be the source for a short frame-by-frame sprite or VFX flipbook. Krita 5.3 and 6.0 shipped together in March 2026; 6.0 is the Qt6 port ([Krita 5.3/6.0 release notes](https://krita.org/en/release-notes/krita-5-3-release-notes/)).

### 6.2 Blender as a 3D-to-2D control rig

Blender is useful even for a 2D game, because it decides pose, camera, and light exactly and repeatably.

- **Pose control:** pose a generic adult mannequin, render a silhouette, depth pass, or normal pass, and feed it to ControlNet; or trace a skeleton for `pose_maps.py` ([image guide §18](image_generation_and_hitl_art_pipeline_guide.md#18-painting-posing-and-the-editing-stack)).
- **Consistent angles:** a fixed camera and focal length gives every card or room the same perspective. A turntable render gives turnaround references.
- **Line art:** the [Line Art modifier](https://docs.blender.org/manual/en/latest/grease_pencil/modifiers/generate/line_art.html) on a Grease Pencil object draws camera-visible outlines of a scene, and can be baked into editable strokes. A clean line render is a strong ControlNet input for backgrounds and props.
- **Toon shading:** EEVEE's Shader to RGB plus a colour ramp gives flat cel bands; a render like that can be painted over directly or used as an img2img base at moderate denoise.
- **Backgrounds:** block out a room once, render it from several cameras and times of day, and every variant shares the same architecture.
- **Props and icons:** model a simple prop, render it at the icon angle with consistent light, then paint or run a low-denoise pass for the illustrated look.

Blender 5.3 was released on 2026-11-10 ([release notes](https://www.blender.org/download/releases/5-3/)). The official MCP add-on needs Blender 5.1 or newer ([§7](#7-mcp-servers-letting-an-agent-drive-the-tools)). DillonGoo Studios' [Goo Engine](https://www.dillongoostudios.com/gooengine), a Blender fork aimed at anime rendering, is distributed through their Patreon; its current version could not be confirmed at a primary source on 2026-11-18 **[unverified]**.

### 6.3 Photo-grade editors: Photoshop, Lightroom, GIMP, Photopea, Affinity, darktable

These are for compositing, masking, and grading rather than drawing.

- **Photoshop:** adjustment layers and layer masks keep every change reversible; smart objects keep a placed character re-editable; actions replay a sequence exactly across a set. Generative Fill is a hosted Firefly call and is covered by the image guide's filter notes ([image guide §11](image_generation_and_hitl_art_pipeline_guide.md#11-filters-blocks-and-the-local-fallback)); it is not a precise tool for a locked face.
- **Lightroom Classic:** good at one thing this project needs: applying the same grade to many images. A preset or "sync settings" pass gives a whole card set the same tone curve, saturation, and masked adjustments. It edits non-destructively and exports at fixed sizes.
- **GIMP 3:** layers, channel masks, and Python plug-ins; a free alternative for crops, masks, and exports.
- **Photopea:** a browser editor that opens PSDs; handy on a machine without Photoshop.
- **Affinity by Canva:** raster, vector, and layout in one app, with scripting and an official MCP server ([§7](#7-mcp-servers-letting-an-agent-drive-the-tools)).
- **darktable:** an open-source, non-destructive grading tool; its styles do what Lightroom presets do.

For any of these, save the layered file and a note of the preset or action used, so the same grade can be applied to the next asset.

### 6.4 Pixel tools: Aseprite, Pixelorama, LibreSprite

If a UI icon or small effect is pixel art, [Aseprite](https://www.aseprite.org/) gives pixel-exact control: palettes, frames, tags, slices, onion skin. Its [command-line interface](https://www.aseprite.org/docs/cli/) exports sheets and JSON in batch mode (`--batch`, `--sheet`, `--data`, `--split-layers`, `--sheet-pack`, `--trim`, `--extrude`), which makes re-export after an edit deterministic. [Pixelorama](https://github.com/Orama-Interactive/Pixelorama) (MIT, built in Godot) and LibreSprite are free alternatives.

AI pixel-art helpers exist but suit a pixel-art game more than this one: [PixelLab](https://www.pixellab.ai/docs/ways-to-use-pixellab) offers an Aseprite extension and a hosted MCP endpoint with skeleton-based animation, re-pose, and rotation tools; [Retro Diffusion](https://astropulse.itch.io/retrodiffusion) is an Aseprite extension whose developer says it is being phased out in favour of their Pixelit editor. Both are paid services; check their terms before use.

### 6.5 Vector tools for UI: Inkscape and Affinity

Card frames, panels, buttons, and simple icon bases benefit from vector source files: exact sizes, crisp edges at any export scale, and easy colour changes. Draw the shape in [Inkscape](https://inkscape.org/) or Affinity, export PNGs at the sizes Godot needs, and set nine-patch margins in Godot ([§9](#9-getting-assets-into-godot)). A painted texture can sit on top as a separate layer if the art bible calls for a hand-drawn look.

### 6.6 Layer decomposition: turning one picture into editable parts

A finished illustration is one flat layer. Two research tools split it into parts, which makes later edits local and animation possible:

- **[See-through](https://github.com/shitagaki-lab/see-through)** (SIGGRAPH 2026; code Apache-2.0; about 5.8k stars, active): decomposes a single anime character illustration into up to 23 inpainted, semantically separated layers (hair, face, eyes, clothing, accessories) with an inferred draw order, exported as PSD. Its own notes and hands-on write-ups say rigging, meshes, physics, and motion still need manual work. The licence of the model weights was not confirmed **[unverified]**.
- **[Qwen-Image-Layered](https://github.com/QwenLM/Qwen-Image-Layered)** (Apache-2.0): decomposes an image into several RGBA layers that can be moved, recoloured, or edited separately; ComfyUI has a [tutorial](https://docs.comfy.org/tutorials/image/qwen/qwen-image-layered). Useful for splitting a background into depth planes.

Treat decomposed layers as a head start, not a finished cut: check each layer at full size, repaint occluded areas that the tool guessed badly, and fix the draw order before using the PSD for Spine, Live2D, or parallax.

---

## 7. MCP servers: letting an agent drive the tools

[MCP (Model Context Protocol)](https://modelcontextprotocol.io/) lets an agent client call tools exposed by a server. For art, the useful servers are bridges into a running desktop app: the agent can inspect layers, apply a filter, export, or run a script, while the person watches the same document. The image guide's [§19](image_generation_and_hitl_art_pipeline_guide.md#19-llm-agents-and-mcp) covers config shape and safety; this section lists what exists for asset work.

**How to read the table.** Stars and last push are from GitHub's API on 2026-11-18. "Maturity" is a judgement from those numbers, the README, and whether the maintainer is the app's vendor: *official* (the app vendor ships it), *established* (large user base, active), *usable* (active, documented, small), *experimental* (new, tiny, or self-described proof of concept).

| App | Server | Maintainer | Last push | App / API it uses | Licence | Maturity |
| --- | --- | --- | --- | --- | --- | --- |
| Blender | [Blender Lab `blender_mcp`](https://www.blender.org/lab/mcp-server/) ([repo](https://projects.blender.org/lab/blender_mcp)) | Blender Foundation (Blender Lab) | add-on v1.0.0; page current Nov 2026 | Add-on in Blender 5.1+, TCP to a stdio/HTTP MCP server; runs model-written Python | GPL-3.0-or-later (add-on manifest) | Official, early. Blender warns it runs code with no guard. |
| Blender | [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender) (formerly `blender-mcp`) | ahujasid (community; README says not affiliated with Blender) | 2026-11-18 | Add-on socket server; `execute_blender_code`; asset search (Poly Haven, Sketchfab); optional hosted 3D generators | MIT | Established (about 34.9k stars). Has telemetry with an opt-out tool; some generators are premium. |
| ComfyUI | [Comfy-Org/comfy-mcp](https://github.com/Comfy-Org/comfy-mcp) | Comfy Org | 2026-11-18 | Local ComfyUI via `comfy-cli`; Python 3.10+ | AGPL-3.0-or-later or commercial | Official, usable (about 360 stars). Already in the image guide. |
| ComfyUI | [artokun/comfyui-mcp](https://github.com/artokun/comfyui-mcp) | artokun (community) | 2026-11-18 | Local or remote ComfyUI; edits the live graph; Node 22.14+ | MIT | Usable (about 940 stars). |
| ComfyUI | [joenorton/comfyui-mcp-server](https://github.com/joenorton/comfyui-mcp-server) | joenorton (community) | 2026-02-17 | Local ComfyUI, lightweight Python | Apache-2.0 | Usable, quieter. |
| Krita | [thuanlm215/krita-mcp](https://github.com/thuanlm215/krita-mcp) | thuanlm215 | 2026-10-31 | Krita plugin bridge; documents, layers, export on Krita 5.2+; pixel-writing tools need Linux, Krita 6.0.4, Qt6, and a native helper | CC0 (server, plugin); GPL-2.0+ (native helper) | Usable, small (7 stars). Already in the image guide. |
| Krita | [SanSaSane/krita-mcp](https://github.com/SanSaSane/krita-mcp) | SanSaSane | 2026-10-23 | Krita plugin bridge on Krita 5.2+ (tested 5.3.3); `get_image` returns the canvas; selections, filters, `run_python` | CC0 | Experimental (13 stars). Cross-platform install scripts. |
| Krita | [nanayax3/krita-mcp](https://github.com/nanayax3/krita-mcp) | nanayax3 | 2026-02-26 | Krita plugin with an HTTP server on `localhost:5678`; FastMCP server | MIT | Experimental (about 50 stars); quieter since February. |
| GIMP | [gimp-mcp/gimp-mcp](https://github.com/gimp-mcp/gimp-mcp) | gimp-mcp org | 2026-11-18 | GIMP 3.2+ plugin; 79 tools; `get_state_snapshot` for live previews | GPL-3.0 | Usable (about 300 stars). Already in the image guide. |
| Photoshop | [alisaitteke/photoshop-mcp](https://github.com/alisaitteke/photoshop-mcp) | alisaitteke (community; README says unofficial, not affiliated with Adobe) | 2026-11-14 | Running Photoshop on Windows or macOS; Node 18+; 118 tools | MIT | Usable (about 910 stars). Optional "Jev" routing sends prompts to a third-party API only when its key is set. |
| Photoshop | [mikechambers/adb-mcp](https://github.com/mikechambers/adb-mcp) | mikechambers (README says not endorsed or supported by Adobe) | 2026-07-08 | UXP plugin plus a Node proxy; Photoshop 26.0+; also Premiere, InDesign, After Effects | MIT | Self-described proof of concept (about 750 stars). |
| Photoshop | [loonghao/photoshop-python-api-mcp-server](https://github.com/loonghao/photoshop-python-api-mcp-server) | loonghao | 2026-10-17 | `photoshop-python-api` over COM | MIT | Usable, Windows only. |
| Adobe apps | [Adobe for creativity](https://www.anthropic.com/news/claude-for-creative-work) (`adobe-creativity.adobe.io/mcp`) | Adobe | GA April 2026 | Hosted remote connector; 50+ tools across Photoshop, Lightroom, Firefly, Express and others | Proprietary service | Official, but reported to work at Express/Firefly level rather than full desktop features ([third-party summary](https://www.usecarly.com/blog/adobe-mcp/)). Hosted, so Adobe's content filters apply. |
| Adobe desktop | Adobe local MCP integrations ([announcement](https://news.adobe.com/news/2026/11/adobe-transforms-creative-cloud-tools)) | Adobe | Preview | Local agent edits of native Photoshop, Illustrator, Premiere, After Effects files | Proprietary | Not available yet: private beta planned for early 2027. Lightroom is not in the announced list. |
| Lightroom Classic | [Automaat/lightroom-mcp](https://github.com/Automaat/lightroom-mcp) | Automaat (community) | 2026-11-17 | Lua plug-in in Lightroom Classic (macOS/Windows); Node 20+; `.mcpb` bundle | MIT | Usable (about 220 stars). Search, develop settings, presets, export. |
| Photopea | [attalla1/photopea-mcp-server](https://github.com/attalla1/photopea-mcp-server) | attalla1 | 2026-11-03 | Photopea's JavaScript API via a WebSocket bridge to a browser tab | MIT | Experimental (55 stars). |
| Affinity | [Affinity MCP server](https://claude.com/marketplace/connectors/affinity-106b90) | Canva | April 2026 (beta) | Built into Affinity; enable in Settings; `execute_script`, `render_selection`, script library | Proprietary, free in beta | Official, beta. The listing describes it with Claude Desktop; other clients **[unverified]**. |
| darktable | [w1ne/darktable-mcp](https://github.com/w1ne/darktable-mcp) | w1ne | 2026-10-02 | darktable library and edits | MIT | Experimental (17 stars). |
| Inkscape | [aravindev/inkscape_mcp](https://github.com/aravindev/inkscape_mcp) | aravindev | 2026-11-16 | Inkscape GUI or CLI | MIT | Usable, small (about 100 stars). |
| Inkscape | [Shriinivas/inkmcp](https://github.com/Shriinivas/inkmcp) | Shriinivas | 2026-01-14 | Inkscape | AGPL-3.0 | Usable, small (80 stars). |
| Aseprite | [diivi/aseprite-mcp](https://github.com/diivi/aseprite-mcp) | diivi | 2026-11-03 | Aseprite in batch mode via Lua; 123 tools; `view_sprite` returns images; `run_lua_script` | MIT | Established for its niche (about 1k stars). |
| Aseprite | [with-pebbly/aseprite-ai-artist](https://github.com/with-pebbly/aseprite-ai-artist) | Pebbly | 2026-11-09 | Extension in the open Aseprite 1.3+ window; every step is one undo; Node 22.6+ | MIT | Usable (about 700 stars). |
| Aseprite | [willibrandon/pixel-mcp](https://github.com/willibrandon/pixel-mcp) | willibrandon | 2025-10-18 | Aseprite | MIT | Usable but quiet for a year. |
| Pixelorama | [abidoo22/Pixelorama-MCP](https://github.com/abidoo22/Pixelorama-MCP) | abidoo22 | 2026-11-12 | Pixelorama | MIT | Experimental (47 stars). |
| PixelLab | [PixelLab MCP](https://www.pixellab.ai/docs/ways-to-use-pixellab) (`api.pixellab.ai/mcp`) | PixelLab | current | Hosted pixel-art generation and skeleton animation; bearer token | Paid service | Official for that service. |
| Godot | [hi-godot/godot-ai](https://github.com/hi-godot/godot-ai) | hi-godot org | 2026-11-18 | Add-on in a live Godot 4.7+ editor; 46 tools (scenes, nodes, UI, materials, animation, particles) | MIT | Established (about 3.6k stars). Anonymous telemetry, opt-out per README. Matches this project's Godot 4.7.2. |
| Godot | [Coding-Solo/godot-mcp](https://github.com/Coding-Solo/godot-mcp) | Coding-Solo | 2026-04-16 | Launches the editor, runs projects, reads debug output, scene and UID tools | MIT | Established (about 6.7k stars), quieter since April. |

Animation-specific servers (Cascadeur, OpenToonz, Live2D, Spine) are listed in the [Short AI Animations Guide](short_ai_animations_guide.md).

**A minimal config for an asset session.** The usual `mcpServers` shape, loopback only, paths as examples:

```json
{
  "mcpServers": {
    "comfy-mcp": { "command": "comfy-mcp" },
    "krita": { "command": "uvx", "args": ["krita-mcp"] }
  }
}
```

Both lines match the commands in the image guide and the thuanlm215/krita-mcp README. Launch commands differ by server and change between releases, so copy others from each README. GIMP MCP installs its plugin with `uvx gimp-mcp-plugin@latest install-plugin`; `godot-ai` writes client config from its own dock in the Godot editor ([README](https://github.com/hi-godot/godot-ai)).

**Safety notes that apply to most of these servers**

- Many expose a "run code" tool (`execute_blender_code`, `run_python`, `run_lua_script`, `execute_script`). Blender's own page recommends a machine without sensitive files. Keeping the agent's session on copies of source files, in a dedicated folder, limits damage from a bad call.
- A filesystem-capable server scoped to the whole repo can write `game/assets/`. Scoping it to the round folder keeps locked assets out of reach ([image guide §19](image_generation_and_hitl_art_pipeline_guide.md#19-llm-agents-and-mcp)).
- Hosted connectors (Adobe for creativity, PixelLab) send images to a vendor; their filters and terms apply, and T1/T2 material is likely to be refused there. Local servers keep files on the machine.
- Tool output is untrusted input. A layer name or file comment that reads like an instruction is still just data.
- Telemetry: `mcp-for-blender` and `godot-ai` document telemetry and how to turn it off.

---

## 8. Human-in-the-loop asset creation

Human-in-the-loop (HITL) here means a person and an AI agent working on the same asset, each doing what they are better at, with explicit points where one hands to the other. It extends the image guide's round loop ([image guide §15](image_generation_and_hitl_art_pipeline_guide.md#15-the-human-loop)) and agent handoff ([image guide §19](image_generation_and_hitl_art_pipeline_guide.md#19-llm-agents-and-mcp)) to the editing and import steps.

### 8.1 Who does what

| Role | Usually does | Usually leaves to the other |
| --- | --- | --- |
| **Owner** | Names the job and the one change; approves templates; picks; decides tier and fit; says "lock" | Repetitive prep, batch runs, exports, logs |
| **Artist** (may be the owner) | Paint-over, line and colour fixes, hand and face repairs, judgement calls on anatomy and style | Masks, re-exports, slicing, naming, sheet packing |
| **Agent** | Drafts templates and slot tables; runs approved rounds; saves and hashes every file; reviews full size with zoom crops and writes notes; prepares masks, layers, and exports through MCP; imports into Godot and screenshots in context; writes provenance | Picking, locking, deciding what ships, judging likeness without a person's check |

Agents tend to be good at bookkeeping, repetition, and exact numbers, and weak at judging anatomy and likeness from small images ([image guide §19](image_generation_and_hitl_art_pipeline_guide.md#19-llm-agents-and-mcp)). The split follows from that.

### 8.2 Handoff points

These are the moments where work changes hands. Stopping at each one, with the files and a short note, keeps the person in control without slowing the agent down.

1. **Plan → approval.** The agent shows the template, slot table, tool path, and file locations. The owner approves or edits. Nothing runs before this.
2. **Generation → pick.** The agent saves every output, counts passes and blocks, writes per-image notes, and stops. The owner picks by file name.
3. **Pick → paint-over.** The agent prepares the working file (copy, layers, masks named, reference layer locked) and hands it to the artist.
4. **Paint-over → masked AI pass.** The artist marks the region (a selection or a named mask layer) and says what should go there. The agent runs only that masked job and stops again.
5. **Final art → export and import.** The agent exports at the agreed sizes, imports into Godot, and posts a screenshot at in-game size.
6. **In-game check → lock.** The owner looks at it in context and says whether to lock. The agent verifies sha256 and size against the approved file before any commit.

```mermaid
flowchart LR
  A["Agent: plan"] -->|approve| B["Agent: run round"]
  B -->|stop| C["Owner: pick"]
  C --> D["Agent: prepare working file"]
  D -->|handoff| E["Artist: paint-over"]
  E -->|mask + note| F["Agent: masked pass only"]
  F -->|stop| E
  E -->|done| G["Agent: export + Godot import + screenshot"]
  G --> H["Owner: in-game check, lock"]
```

### 8.3 Worked examples

These are illustrations of the split, not a required sequence. Character names refer to the project's own original adult characters.

**Example A: new card art from a locked character, without changing her face**

| Step | Who | What happens | Handoff / output |
| --- | --- | --- | --- |
| 1 | Owner | "Card for Thal's new skill: crouched, rifle raised, same jacket." | One-sentence job |
| 2 | Agent | Poses a mannequin in Blender through the Blender MCP, renders depth and a skeleton, writes a template using Thal's locked front and turnaround as references | Template, pose renders; waits for approval |
| 3 | Owner | Approves, or asks for a lower crouch | Approval |
| 4 | Agent | Runs 10 local generations with ControlNet pose + IP-Adapter from the locked art, saves and hashes all, writes notes per image | Folder + notes; stops |
| 5 | Owner | Picks `gp-07`: pose and jacket right, left hand wrong, face slightly off-model | Pick + notes |
| 6 | Agent | Opens `gp-07` on a copy in Krita via MCP, adds the locked face as a reference layer at 50% above it, names a `fix_hand` and a `fix_face` layer | `.kra` working file |
| 7 | Artist | Repaints the face by hand against the reference; sketches the hand; selects the hand area | Selection + "gloved hand gripping the stock" |
| 8 | Agent | Runs one masked inpaint (krita-ai-diffusion or a local graph) on the hand selection at low strength, 4 options, stops | Options on separate layers |
| 9 | Artist | Picks one, paints the seam, flattens a copy | Final `.kra` + PNG |
| 10 | Agent | Normalises to the card frame with `frame_norm.py`, imports into the card scene in Godot, screenshots at in-game size | Screenshot |
| 11 | Owner | "Lock it." | Agent checks sha256, records provenance, proposes a commit |

The face was not regenerated at any point: it was painted against the lock, and the model only touched the hand.

**Example B: a set of 12 item icons that match**

| Step | Who | What happens |
| --- | --- | --- |
| 1 | Owner | Lists the items and approves an icon style lock (light top-left, two-tone, dark outline, 10% padding, transparent background). |
| 2 | Agent | Builds a Krita or Inkscape template with guides and the frame; generates 3–5 candidates for the first icon only. |
| 3 | Owner | Picks one as the set's anchor. Artist cleans it up. |
| 4 | Agent | Generates the other 11 with the anchor as a reference image and the same style block; saves each into the template at the same size and padding. |
| 5 | Agent | Lays all 12 on one review sheet *for consistency only* (outline weight, light direction, size), and also saves each full size for per-icon review. |
| 6 | Artist | Fixes outliers by hand: matches outline weight, nudges values, removes stray detail. |
| 7 | Agent | Exports to the sizes Godot needs, packs or imports them, screenshots the inventory UI. |
| 8 | Owner | Approves the set in context, or sends back named icons. |

**Example C: a background with parallax layers and three lighting variants**

| Step | Who | What happens |
| --- | --- | --- |
| 1 | Owner | Approves a room brief and the camera. |
| 2 | Agent | Blocks out the room in Blender (MCP), renders line art and depth from the fixed camera. |
| 3 | Agent | Runs a ControlNet round from those renders; stops with notes. |
| 4 | Owner | Picks a plate. |
| 5 | Agent | Splits the plate into foreground, mid, and back layers (Qwen-Image-Layered, or masks from the depth render), and opens a layered file. |
| 6 | Artist | Repaints areas that were hidden behind the foreground so layers can slide; fixes edges. |
| 7 | Agent | Creates night and dusk variants as grades (Lightroom Classic preset or Krita filter layers) rather than regenerations, so the architecture stays identical. |
| 8 | Agent | Imports into a `Parallax2D` setup in Godot, records a short capture of the scroll. |
| 9 | Owner | Reviews the motion and the variants, then locks. |

**Example D: splitting a locked character for skeletal animation**

| Step | Who | What happens |
| --- | --- | --- |
| 1 | Agent | Runs See-through on the locked full figure to get a draft PSD of parts. |
| 2 | Artist | Checks every layer full size; repaints occluded shoulder, hip, and elbow areas so rotations do not open gaps; fixes draw order. |
| 3 | Agent | Names layers for the target tool (Spine's PSD import tags, or Live2D's PSD conventions), exports the PSD. |
| 4 | Artist / animator | Rigs in Spine or Live2D, or builds `Skeleton2D` + `Polygon2D` in Godot. |
| 5 | Agent | Imports into Godot, plays the idle, screenshots key poses. |
| 6 | Owner | Approves the rig against the locked art. |

The animation guide covers the motion side ([Short AI Animations Guide](short_ai_animations_guide.md)).

**Example E: a VFX flipbook**

The artist draws three key frames of a slash or spell in Krita; the agent generates or interpolates in-betweens as a candidate set; the artist redraws the frames that wobble; the agent packs them into a sheet, sets up a `GPUParticles2D` or `AnimatedSprite2D` with the flipbook, and records a capture; the owner approves timing and look in the battle scene.

---

## 9. Getting assets into Godot

The project's client runs Godot 4.7.2. Godot's own docs are the reference; these are the parts that matter for the assets above.

**Image import.** Godot imports PNG and other formats as textures with options for compression, mipmaps, and alpha handling ([Importing images](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_images.html)). For illustrated sprites, lossless compression and premultiplied or fixed alpha borders help avoid dark halos around cut-out edges. For pixel art, the canvas texture filter is set to Nearest (project-wide or per node) so pixels stay sharp.

**Frame-by-frame animation.** `AnimatedSprite2D` plays a `SpriteFrames` resource; frames can come from a sheet via `AtlasTexture` ([2D sprite animation](https://docs.godotengine.org/en/stable/tutorials/2d/2d_sprite_animation.html)). Plugins that import layered sources directly:

- [Godot Aseprite Wizard](https://github.com/viniciusgerevini/godot-aseprite-wizard) (MIT, about 1.4k stars, active): imports `.aseprite` files to `SpriteFrames`, `AnimationPlayer` tracks, or tileset textures, splitting tags into animations and converting frame durations. Re-import picks up edits.
- [Importality](https://github.com/nklbdev/godot-4-importality) (MIT): imports Aseprite, LibreSprite, Krita, Pencil2D, Piskel, and Pixelorama files as sprite sheets, `SpriteFrames`, or ready scenes. Last push March 2026.

**Cutout and skeletal animation.** Godot has `Skeleton2D`, `Bone2D`, and `Polygon2D` with painted weights built in ([2D skeletons](https://docs.godotengine.org/en/stable/tutorials/animation/2d_skeletons.html), [Cutout animation](https://docs.godotengine.org/en/stable/tutorials/animation/cutout_animation.html)). The docs page was flagged as not yet reviewed for 4.7 on 2026-11-18. For external rigs, Spine has an official, maintained runtime with Godot 4.7.x builds ([spine-godot](https://esotericsoftware.com/spine-godot), paired with the Spine 4.3 editor). Live2D has no official or mature Godot 4.7 plugin, so exporting Live2D animations as sprite sheets or frames for `AnimatedSprite2D` is the usual route. The [Short AI Animations Guide §6.2](short_ai_animations_guide.md#62-rigged-2d-live2d-spine-and-godots-own-skeletons) has the details.

**UI.** `NinePatchRect` and `StyleBoxTexture` stretch a frame without distorting its corners; a `Theme` keeps styles consistent across controls ([GUI skinning](https://docs.godotengine.org/en/stable/tutorials/ui/gui_skinning.html)). Exporting the frame at the largest needed size and letting the nine-patch do the rest keeps one source file per frame.

**VFX.** `GPUParticles2D` can play a flipbook from a sheet through a `CanvasItemMaterial` with particle animation enabled ([2D particle systems](https://docs.godotengine.org/en/stable/tutorials/2d/particle_systems_2d.html)). Shaders can add glow or dissolve without new frames.

**2D lighting.** A normal map attached through a `CanvasTexture` lets 2D lights shade a flat sprite ([2D lights and shadows](https://docs.godotengine.org/en/stable/tutorials/2d/2d_lights_and_shadows.html)); a Blender normal pass of a blockout can be a starting point.

**3D props in a 2D scene.** Blender exports glTF, which Godot imports directly ([Importing 3D scenes](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/index.html)), if a prop is rendered in-engine rather than pre-rendered.

**Where files go.** Concept locks live in `game/art/concepts/` and are logged in `game/art/ai-register.csv`; pipeline outputs go through `run_batch.py` and `provenance.jsonl`; `game/assets/` placeholders are replaced only after an owner lock ([image guide §2](image_generation_and_hitl_art_pipeline_guide.md#2-frames-grounds-and-the-pipeline-that-already-exists), [Art Bible](../../bibles/art_bible.md)). Keeping layered sources next to their exports, with the same base name, makes re-export straightforward.

**Agent help in the editor.** A Godot MCP server ([§7](#7-mcp-servers-letting-an-agent-drive-the-tools)) can create the `AnimatedSprite2D`, set import options, and run the scene for a screenshot. The same handoff rule applies: the agent shows the result, and a person decides.

---

## 10. Licences and provenance for tools

The image guide's [§21](image_generation_and_hitl_art_pipeline_guide.md#21-licences-steam-and-provenance) covers model licences, Steam's AI disclosure, and C2PA. Tool-side points worth knowing:

- **Spine runtimes** are free to integrate, but distributing a game that uses them needs a Spine licence ([spine-godot README](https://github.com/EsotericSoftware/spine-runtimes/blob/4.3/spine-godot/README.md)).
- **Live2D Cubism SDK**: relevant only if the SDK ships in the game (not when animations ship as exported frames); a release licence is needed above a revenue threshold; small-scale businesses (annual sales under ¥10 million) are exempt for ordinary apps ([Live2D help](https://help.live2d.com/en/sdk/sdk_007/), [SDK licence](https://www.live2d.com/en/sdk/license/)).
- **Comfy-Org/comfy-mcp** is AGPL-3.0-or-later or commercial; running it locally as a tool is different from shipping it, but it is worth knowing before building anything on top.
- **GPL plugins** (krita-ai-diffusion, gimp-mcp, Blender add-ons) affect redistribution of the plugin, not the art you make with it.
- **Model weights** carry their own licences, separate from the code that runs them (See-through's weights were not confirmed here).
- **Hosted services** (Adobe for creativity, PixelLab, Retro Diffusion online) have their own terms on content and output use.
- **Provenance**: keep the layered source, note which steps were generated, which were masked, and which were painted. A `.kra` with the generated layer underneath the paint-over is the clearest record of human authorship the project has.

---

## 11. Lessons learned

Add new rows at the top.

| Date | Lesson | Source |
| --- | --- | --- |
| 2026-11-18 | Rebuilding a three-character scene from scratch with new wording was blocked across about 30 hosted attempts, while the earlier reference-edit wording still passed about half the time. When an approved image exists, editing from it (or compositing approved figures in Krita) is the more reliable path than a fresh template. | Project rounds GL, GM, GN (owner chat, 2026-11-18); [image guide §10](image_generation_and_hitl_art_pipeline_guide.md#10-project-lessons-learned-the-three-character-bedroom-rounds) |
| 2026-11-18 | Moving one element in a reference edit (a tentacle from head to chest) relocated it elsewhere rather than where asked. Elements that need an exact position are easier to place by masked inpaint or paint-over than by instruction. | Project round GK (owner chat, 2026-11-18) |
| 2026-11-18 | Desktop MCP servers now exist for most of the art stack (Blender, Krita, GIMP, Photoshop, Lightroom Classic, Aseprite, Godot), with very different maturity. Vendor-official ones are Blender Lab, Comfy Org, Affinity, and Adobe's hosted connector. | [§7](#7-mcp-servers-letting-an-agent-drive-the-tools) |

---

## 12. Open questions

1. **Which editors and MCP servers to install** on the owner's machine. This guide describes them; it does not turn them on.
2. **Pixel art scope.** Whether any UI icons are pixel art at all, which decides whether Aseprite tooling is needed.
3. **Character animation approach** (Godot `Skeleton2D`, Spine, or Live2D exported as frames): see the animation guide; it changes how characters get split ([§6.6](#66-layer-decomposition-turning-one-picture-into-editable-parts)).
4. **Card ship size** (360×576 versus the 3:4 concept frame), carried over from [image guide §22](image_generation_and_hitl_art_pipeline_guide.md#22-open-questions).
5. **See-through weight licence** and whether its output is acceptable as a starting point under the project's provenance practice.

---

## 13. Sources

**Editors and plugins**

- Krita. https://krita.org/ ; Python scripting https://docs.krita.org/en/user_manual/python_scripting.html ; animation https://docs.krita.org/en/user_manual/animation.html ; Krita 5.3/6.0 release notes https://krita.org/en/release-notes/krita-5-3-release-notes/
- krita-ai-diffusion (Acly). https://github.com/Acly/krita-ai-diffusion ; handbook https://docs.interstice.cloud/
- Blender 5.3 release notes. https://www.blender.org/download/releases/5-3/ ; Line Art modifier https://docs.blender.org/manual/en/latest/grease_pencil/modifiers/generate/line_art.html
- Goo Engine (DillonGoo Studios). https://www.dillongoostudios.com/gooengine
- Adobe Photoshop. https://www.adobe.com/products/photoshop.html ; Lightroom Classic https://www.adobe.com/products/photoshop-lightroom-classic.html
- GIMP. https://www.gimp.org/ ; Photopea https://www.photopea.com/ ; Affinity https://www.affinity.studio/ ; darktable https://www.darktable.org/ ; Inkscape https://inkscape.org/ ; Clip Studio Paint https://www.clipstudio.net/
- Aseprite. https://www.aseprite.org/ ; CLI https://www.aseprite.org/docs/cli/
- Pixelorama. https://github.com/Orama-Interactive/Pixelorama
- PixelLab docs. https://www.pixellab.ai/docs/ways-to-use-pixellab
- Retro Diffusion. https://astropulse.itch.io/retrodiffusion

**Matting, transparency, decomposition**

- rembg. https://github.com/danielgatis/rembg
- BiRefNet. https://github.com/ZhengPeng7/BiRefNet
- LayerDiffuse. https://github.com/lllyasviel/LayerDiffuse ; ComfyUI node https://github.com/huchenlei/ComfyUI-layerdiffuse
- See-through (SIGGRAPH 2026). https://github.com/shitagaki-lab/see-through ; paper https://dl.acm.org/doi/10.1145/3799902.3811209
- Qwen-Image-Layered. https://github.com/QwenLM/Qwen-Image-Layered ; ComfyUI tutorial https://docs.comfy.org/tutorials/image/qwen/qwen-image-layered

**MCP**

- Model Context Protocol. https://modelcontextprotocol.io/
- Blender Lab MCP server. https://www.blender.org/lab/mcp-server/ ; repo https://projects.blender.org/lab/blender_mcp
- mcp-for-blender. https://github.com/ahujasid/mcp-for-blender
- Comfy-Org comfy-mcp. https://github.com/Comfy-Org/comfy-mcp ; artokun/comfyui-mcp https://github.com/artokun/comfyui-mcp ; joenorton/comfyui-mcp-server https://github.com/joenorton/comfyui-mcp-server
- Krita MCP servers. https://github.com/thuanlm215/krita-mcp ; https://github.com/SanSaSane/krita-mcp ; https://github.com/nanayax3/krita-mcp
- gimp-mcp. https://github.com/gimp-mcp/gimp-mcp
- Photoshop MCP servers. https://github.com/alisaitteke/photoshop-mcp ; https://github.com/mikechambers/adb-mcp ; https://github.com/loonghao/photoshop-python-api-mcp-server
- Adobe for creativity connector, via Anthropic's announcement (2026-04-28). https://www.anthropic.com/news/claude-for-creative-work ; third-party summary https://www.usecarly.com/blog/adobe-mcp/
- Adobe local MCP preview (2026-11). https://news.adobe.com/news/2026/11/adobe-transforms-creative-cloud-tools ; https://blog.adobe.com/en/publish/2026/11/10/explore-new-ways-create-across-creative-cloud-adobe-firefly-while-advancing-craft-precision-choice-control
- Lightroom Classic MCP. https://github.com/Automaat/lightroom-mcp
- Photopea MCP. https://github.com/attalla1/photopea-mcp-server
- Affinity MCP listing. https://claude.com/marketplace/connectors/affinity-106b90 ; Affinity April 2026 update https://www.affinity.studio/blog/affinity-update-april-2026
- darktable MCP. https://github.com/w1ne/darktable-mcp
- Inkscape MCP servers. https://github.com/aravindev/inkscape_mcp ; https://github.com/Shriinivas/inkmcp
- Aseprite MCP servers. https://github.com/diivi/aseprite-mcp ; https://github.com/with-pebbly/aseprite-ai-artist ; https://github.com/willibrandon/pixel-mcp
- Pixelorama MCP. https://github.com/abidoo22/Pixelorama-MCP
- Godot MCP servers. https://github.com/hi-godot/godot-ai ; https://github.com/Coding-Solo/godot-mcp

**Godot**

- Importing images. https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_images.html
- 2D sprite animation. https://docs.godotengine.org/en/stable/tutorials/2d/2d_sprite_animation.html
- 2D skeletons. https://docs.godotengine.org/en/stable/tutorials/animation/2d_skeletons.html ; cutout animation https://docs.godotengine.org/en/stable/tutorials/animation/cutout_animation.html
- GUI skinning. https://docs.godotengine.org/en/stable/tutorials/ui/gui_skinning.html
- 2D particle systems. https://docs.godotengine.org/en/stable/tutorials/2d/particle_systems_2d.html
- 2D lights and shadows. https://docs.godotengine.org/en/stable/tutorials/2d/2d_lights_and_shadows.html
- Importing 3D scenes. https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/index.html
- Godot Aseprite Wizard. https://github.com/viniciusgerevini/godot-aseprite-wizard
- Importality. https://github.com/nklbdev/godot-4-importality

**Licences**

- spine-godot README (Spine Runtimes licence). https://github.com/EsotericSoftware/spine-runtimes/blob/4.3/spine-godot/README.md
- Live2D SDK release licence. https://www.live2d.com/en/sdk/license/ ; business-size FAQ https://help.live2d.com/en/sdk/sdk_007/
