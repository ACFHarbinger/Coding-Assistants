# Short AI Animations Guide

A working reference for short scene clips on Project Rogue Play: image-to-video from locked key art, framing, style lock, and the review loop. It will be updated as this project learns its own lessons, the same way the other art guides are.

This guide sits next to the [Image Generation and HITL Art Pipeline Guide](image_generation_and_hitl_art_pipeline_guide.md), the [Poses and Romance Scenes Guide](poses_and_romance_scenes_guide.md), the [Art Bible](../../bibles/art_bible.md), the [AI Game Development Guide](../ai_game_development_guide.md), and the [AI Game Asset Creation Guide](ai_game_asset_creation_guide.md). Those own stills, game-ready assets, pose language, what may ship, and the broader AI production loop. This one owns motion.

> **This is a guide, not a rulebook.** Everything here is guidance drawn from the linked sources and from this project. Adapt it when results say otherwise. Project rules, where they exist, live outside guide files. Content tiers (T0 / T1 / T2) and what may ship are owned by the [Game Design Document](../../game_design_document.md) and the [Art Bible](../../bibles/art_bible.md); clips follow the same tiers as the stills they come from.

---

## Contents

- [1. How to use this guide](#1-how-to-use-this-guide)
- [2. Keep the clips short](#2-keep-the-clips-short)
- [3. Start from locked key art](#3-start-from-locked-key-art)
- [4. Framing](#4-framing)
- [5. Locking a style](#5-locking-a-style)
- [6. Tools (leads, not locks)](#6-tools-leads-not-locks)
  - [6.1 Edit, don't regenerate: a control ladder for motion](#61-edit-dont-regenerate-a-control-ladder-for-motion)
  - [6.2 Rigged 2D: Live2D, Spine, and Godot's own skeletons](#62-rigged-2d-live2d-spine-and-godots-own-skeletons)
  - [6.3 Frame-by-frame and timing: OpenToonz and Krita](#63-frame-by-frame-and-timing-opentoonz-and-krita)
  - [6.4 3D for anime motion: Blender and Cascadeur](#64-3d-for-anime-motion-blender-and-cascadeur)
  - [6.5 AI with structural control](#65-ai-with-structural-control)
  - [6.6 MCP servers for animation tools](#66-mcp-servers-for-animation-tools)
  - [6.7 Human-in-the-loop examples for motion](#67-human-in-the-loop-examples-for-motion)
- [7. Review loop](#7-review-loop)
- [8. Lessons learned](#8-lessons-learned)
- [9. Sources](#9-sources)

---

## 1. How to use this guide

Use this before a clip round, the same way the stills guide is used before an image round: draft a template, wait for approval, generate, describe honestly, then lock only with the owner's say-so.

The planned use is short clips for story scenes, romance scenes, boss or stage introductions, and other presented moments — not a long film, and not a substitute for in-engine animation of gameplay itself. Where those clips live in a Godot build (player, format, streaming versus packed files) is still an open production choice; this guide covers how to make and accept the clips.

## 2. Keep the clips short

Long-form generated video tends to lose identity, costume, and framing as the clip runs. This project's working preference is a short clip per beat, cut together if a scene needs more than one shot.

Public reference lengths, not a required duration:

- The two [suji_pop](https://x.com/suji_pop/status/2122685661077725332) study clips are about 30 seconds each (30,133 ms and 30,433 ms on the posts themselves).
- The jam asked for a 30–60 second *gameplay trailer*, which is a different object from an in-game scene clip ([jam page](https://itch.io/jam/2026-epic-ai-megajam)).
- Astra's prologue lists three cinematics beside four battles and a final boss. That is a useful scope for a slice: a few presented moments, not a feature-length reel ([Astra](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse)). The public page does not give those clips' lengths.

Prefer one camera idea and one action per clip (a turn, a look, cloth or hair in light, a short walk to the barre). If the scene needs a change of setup, cut to a second short clip rather than asking one generate to cover the whole scene.

## 3. Start from locked key art

Start from a still the owner has already locked — a combat card, an allure still, a portrait, a room — and ask the video model to move that image, rather than inventing the character from a text prompt. Identity holds up better when the face, costume, and palette are already decided in pixels.

This matches how the stills pipeline already works: a favourite image is reused as an edit reference, and a character is not re-rolled from scratch once the look is locked. See the stills guide for reference-image edits.

When the first frame drifts (a hook becomes a hand, a mask becomes a face, a palette shifts), treat that as a failed take, the same way a still that breaks a lock is failed. Re-run from the locked image, or take a later still and edit, rather than "fixing" the character in motion.

A's public how-we-made page records a useful stills prompt habit that also helps clips: if a model keeps applying a default look, rewrite the sentence so it names only what the character does wear, instead of arguing with the default ([A, how we made it](https://html-classic.itch.zone/html/20558925/index.html)).

## 4. Framing

[suji_pop's 2026-11-17 post](https://x.com/suji_pop/status/2122685661077725332) treats unconventional framing as a way to carry emotion in a short anime-style clip. The devices named there:

- A crop that does not show the whole face.
- The figure tucked into a corner, with a lot of empty space around them.
- The figure pushed to the very edge of the frame.

Those are additions to, not replacements for, the project's usual full-body card and portrait framings. A combat card still wants a readable body and weapon; a scene clip can afford a tighter or more off-centre shot, especially once the character is already known from the still.

Write the framing into the template in concrete terms (where the figure sits in the frame, how close the crop is, what the empty space is doing) rather than only naming an emotion.

## 5. Locking a style

The post that clip quotes, [suji_pop on 2026-11-16](https://x.com/suji_pop/status/2122335429072757081), lists the knobs used to lock an anime look the author wanted:

- Hand-drawn outlines.
- Simpler character design.
- Depth of field.
- Removing the rim-light prompt (a light the author no longer wanted).
- Colour grading afterwards in CapCut, described there as cinematic blue plus luminance.

The transferable idea is to change one control at a time, keep a short written style lock, and do a grade after the generate rather than asking the model to finish the look. For this project, the style lock already lives in the art bible and in the stills prompt templates; carry those same terms into the clip prompt, and grade the accepted take rather than re-prompting for colour alone.

Rim light is a project-by-project choice. The lesson is "drop a prompt that is fighting the look," not "never use rim light."

## 6. Tools (leads, not locks)

No tool is locked for this project yet. Public leads:

| Use | Reported tool | Source | Notes |
| --- | --- | --- | --- |
| In-game cinematics | Higgsfield | [Astra AI disclosure](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse) | Method and clip lengths not published on the public page. A jam comment said the cutscenes still "feel" generated; four days was the studio's stated limit on polish. |
| Video batches | Higgsfield Seedance 2.5; MiniMax H3 and H3 Max | [A, how we made it](https://html-classic.itch.zone/html/20558925/index.html) | 86 video outputs were recorded in that team's ledger. Settings, durations, and image-to-video versus text-to-video are not in the summary page. |
| Post grade | CapCut | [suji_pop](https://x.com/suji_pop/status/2122335429072757081) | Used after the generate, for a colour pass. |

Pick a tool in a later approved decision. Until then, record the actual service, model id, and whether the take was image-to-video or text-to-video in the clip's provenance, the same way stills are logged.

### 6.1 Edit, don't regenerate: a control ladder for motion

Image-to-video models re-decide every frame, so a detail that was right in the still can drift, and a requested change can land somewhere else. For moments where the character has to stay exactly on-model, tools that move the *approved pixels* (rather than redrawing them) give much finer control. Roughly from most to least control:

| Approach | What stays fixed | What you control | Good for |
| --- | --- | --- | --- |
| **Rigged 2D** (Live2D, Spine, Godot `Skeleton2D`) | Every drawn pixel of the locked art | Parameters, bones, mesh deforms, timing, curves | Idles, breathing, blinks, talking, hair and cloth sway, card and portrait motion |
| **Frame-by-frame in a 2D animation tool** (OpenToonz, Krita) | Whatever you do not redraw | Each drawing, timing on the exposure sheet, camera | Signature actions, effects, short anime-style cuts |
| **3D with toon shading or Grease Pencil** (Blender, Cascadeur for motion) | Model, camera, lighting setup | Exact poses, keyframes, physics-aware motion, camera moves | Hard actions, consistent angles, motion reference for AI or redraws |
| **AI with structural control** (first/last frame, pose or depth control video, sketch-guided interpolation) | Start and end frames, the pose track | Prompt, strength, which frames are conditioned | In-betweens, short shots that start and end on approved frames |
| **Plain image-to-video** | Only what the model chooses to keep | Prompt, seed | Exploration, mood tests |

A practical pattern: plan the shot with the top rows, and use AI to fill gaps (in-betweens, a background loop, a hair or cloth secondary motion pass) rather than to produce the whole shot. When an AI take is close, fixing the few bad frames in Krita or OpenToonz is usually cheaper and more faithful than another generation.

### 6.2 Rigged 2D: Live2D, Spine, and Godot's own skeletons

All three animate layered parts of a locked illustration, so the art does not change unless someone repaints it. Splitting the locked art into parts is the first step; the [AI Game Asset Creation Guide](ai_game_asset_creation_guide.md#66-layer-decomposition-turning-one-picture-into-editable-parts) covers See-through and Qwen-Image-Layered for a draft split, followed by a human repaint of hidden areas.

| Tool | What it controls precisely | Getting it into Godot | Notes |
| --- | --- | --- | --- |
| [Live2D Cubism](https://www.live2d.com/en/) | Mesh deforms keyed to parameters (head angle, eyes, mouth, breathing), physics for hair and cloth, motion curves | No official or mature Godot 4.7 plugin. [GDCubism](https://github.com/MizunagiKB/gd_cubism) is an unofficial GDExtension, mainly tested on Godot 4.3+ (about 300 stars; last push 2025-04-01), and may need community adaptation for 4.7. The common route is exporting the Live2D animation as a sprite sheet or frame sequence and playing it with `AnimatedSprite2D` | The standard for anime portrait motion, and still a good authoring tool here even when the output ships as frames. Cubism Editor 5.x can auto-generate face deformers and head-angle motion from a well-grouped PSD (reported in [GMO's hands-on](https://recruit.group.gmo/engineer/jisedai/blog/see-through-x-kaggle-x-claude-code/)). SDK release licence needed above a revenue threshold if the Cubism SDK ships in the game ([Live2D](https://www.live2d.com/en/sdk/license/)). |
| [Spine](https://esotericsoftware.com/) | Bones, IK, mesh weights, skins, physics constraints (4.2+), curves | Official, actively maintained [spine-godot](https://esotericsoftware.com/spine-godot) runtime with builds for Godot 4.7.x: a GDExtension (the simpler choice for a standard Godot build) or a custom C++ engine module. Supports all Spine features, including `SpineSprite3D` and `AnimationPlayer` integration through `SpineAnimationTrack` | Spine 4.2 added [native PSD import](https://en.esotericsoftware.com/spine-import-psd) with layer tags. The spine-runtimes `4.3` branch builds the GDExtension and engine module against Godot 4.7.2-stable, and its README says it reads data exported from Spine 4.3.xx, so the editor to pair with it is Spine 4.3. Distributing the runtime needs a Spine licence. |
| Godot `Skeleton2D` + `Polygon2D` | Bones, painted weights, internal vertices; everything keyed in `AnimationPlayer` alongside sounds, shaders, and signals | Built in ([2D skeletons](https://docs.godotengine.org/en/stable/tutorials/animation/2d_skeletons.html), [cutout animation](https://docs.godotengine.org/en/stable/tutorials/animation/cutout_animation.html)) | No extra licence or runtime. Less tooling than Spine or Live2D for face deforms. The docs page was not yet reviewed for 4.7 on 2026-11-18. |

**Choosing among them for this project.** For rigs that run in the engine, Spine (through the official spine-godot runtime) or Godot's own `Skeleton2D` are the safer picks on Godot 4.7. Live2D works well as an authoring tool for portrait motion; exporting its animations as sprite sheets or frame sequences avoids depending on an unofficial plugin, at the cost of larger files and no runtime parameter control (no live eye tracking or blended expressions in-engine). [Inochi2D](https://inochi2d.com/) ([repo](https://github.com/Inochi2D/inochi2d), BSD-2-Clause) is an open-source alternative with its own format (it does not read Cubism files); its Godot plugin is in development and not yet stable, so it is one to watch rather than adopt.

### 6.3 Frame-by-frame and timing: OpenToonz and Krita

- **[OpenToonz](https://opentoonz.github.io/e/)** ([repo](https://github.com/opentoonz/opentoonz)): the open-source studio tool with an exposure sheet (xsheet), vector and raster levels, and an fx pipeline. Version 1.8.0 (June 2026) added screentones, brush stroke replication, OCA import, and improved XDTS exchange ([release notes](https://github.com/opentoonz/opentoonz/releases)). Timing lives in the xsheet, so retiming a cut does not touch the drawings.
- **[Krita animation](https://docs.krita.org/en/user_manual/animation.html)**: timeline, onion skins, and image-sequence render inside the same app used for paint-overs, with the krita-ai-diffusion plugin available for masked fixes on individual frames.
- [Tahoma2D](https://github.com/tahoma2d/tahoma2d) (an OpenToonz-based fork) and [Synfig](https://github.com/synfig/synfig) (vector tweening, GPL-3.0) are alternatives.

A useful split: draw or approve the key drawings, let a model or an assistant tool suggest in-betweens, then clean up and retime in the xsheet or timeline.

### 6.4 3D for anime motion: Blender and Cascadeur

- **Blender Grease Pencil** draws 2D strokes in 3D space; the [Line Art modifier](https://docs.blender.org/manual/en/latest/grease_pencil/modifiers/generate/line_art.html) outlines a 3D scene from the camera and can be baked into editable strokes. A toon-shaded 3D character (EEVEE Shader to RGB plus a colour ramp) with Line Art gives exact poses and camera moves in a cel look. Blender 5.3 was released on 2026-11-10 ([release notes](https://www.blender.org/download/releases/5-3/)).
- **Blender renders as control:** a posed and animated mannequin can be rendered as a depth or pose sequence and used as the control video for a pose-controlled model (§6.5), so the AI follows motion you keyed by hand.
- **[Cascadeur](https://cascadeur.com/)**: physics-assisted 3D keyframe animation with AutoPosing and AI in-betweening. Version 2026.2 (August 2026) added animation layers (alpha), easing controls, BVH import, and a simple built-in MCP server ([release notes](https://cascadeur.com/help/category/319), [CG Channel](https://www.cgchannel.com/2026/08/nekki-releases-cascadeur-2026-2-with-animation-layers/)). The free plan is non-commercial ([Gamedev AI Tools summary](https://gamedevaitools.com/tools/cascadeur/)). Useful as motion reference for hard actions.
- DillonGoo Studios' [Goo Engine](https://www.dillongoostudios.com/gooengine), a Blender fork for anime rendering, is distributed via Patreon; its current version was not confirmed **[unverified]**.

### 6.5 AI with structural control

These keep more of the approved frames than plain image-to-video. All run in local ComfyUI, which means the same seed, workflow file, and provenance habits as stills.

| Tool | Control it adds | Licence | Notes |
| --- | --- | --- | --- |
| [Wan 2.2](https://github.com/Wan-Video/Wan2.2) first-last-frame ([ComfyUI guide](https://docs.comfy.org/tutorials/video/wan/wan2_2)) | The clip starts and ends on two approved stills | Apache-2.0 | Good for a short move between two locked poses. |
| Wan 2.2 Fun Control ([ComfyUI guide](https://docs.comfy.org/tutorials/video/wan/wan2-2-fun-control)) | A pose (OpenPose), depth, or edge video drives the motion from a start image | Apache-2.0 **[check the Fun model card]** | Pair with Blender or `pose_maps.py` skeletons rather than the non-commercial CMU detector. |
| Wan 2.2 VACE workflows | Start/end frames plus a control video; multi-reference encoders | Apache-2.0 **[check the model card]** | Community nodes such as [ComfyUI-WanVideoWrapper](https://github.com/kijai/ComfyUI-WanVideoWrapper) (Apache-2.0, active). |
| [Wan2.2-Animate-14B](https://huggingface.co/Wan-AI/Wan2.2-Animate-14B) | Animates a character image from a motion video | Apache-2.0 | A successor, Wan2.2-Animate-2-14B, appeared on Hugging Face in August 2026; not reviewed here **[unverified]**. |
| [ToonCrafter](https://github.com/Doubiiu/ToonCrafter) | Generative in-betweens between two cartoon keyframes, with optional sketch guidance ([fork](https://github.com/mattyamonaca/ToonCrafter_with_SketchGuidance)) | Apache-2.0 | SIGGRAPH Asia 2024; repo quiet since March 2025. Low resolution (512-class), so treat output as in-between drafts to clean up. |
| [LivePortrait](https://github.com/KlingAIResearch/LivePortrait) | Face motion (expressions, head turns) driven by a video, on a still portrait | Code MIT per repo; GitHub reports no single licence and some dependencies are non-commercial **[check before use]** | Moved to the KlingAIResearch account. Keeps the portrait's pixels better than full video generation. |

A ComfyUI MCP server ([Comfy-Org/comfy-mcp](https://github.com/Comfy-Org/comfy-mcp), AGPL-3.0-or-later or commercial; [artokun/comfyui-mcp](https://github.com/artokun/comfyui-mcp), MIT) lets an agent load these workflows, swap the start and end frames, and queue an approved batch, under the same one-change and owner-approval habits as stills ([stills guide §19](image_generation_and_hitl_art_pipeline_guide.md#19-llm-agents-and-mcp)).

### 6.6 MCP servers for animation tools

*Checked on 2026-11-18. Stars and last push from each repository that day.*

| App | Server | Maintainer | Last push | What it talks to | Licence | Maturity |
| --- | --- | --- | --- | --- | --- | --- |
| Cascadeur | Built-in MCP server (Scripts > MCP > Start script server) ([release notes](https://cascadeur.com/help/category/319)) | Nekki | 2026.2 | Exposes a single `run_script` tool | Proprietary (part of the app) | Official, minimal. |
| Cascadeur | [Karylcode/cascadeur-mcp-plus](https://github.com/Karylcode/cascadeur-mcp-plus) | Karylcode | 2026-10-25 | Builds on the built-in server; poses, keys, AutoPhysics, renders, UI control; Windows, Cascadeur 2026.2 | MIT | Experimental (2 stars). |
| Cascadeur | [gprethesh/cascadeur-mcp](https://github.com/gprethesh/cascadeur-mcp) | gprethesh | 2026-09-15 | Cascadeur Python API; 36 tools; tested on macOS only | MIT | Experimental (10 stars). README says Windows and Linux are unverified. |
| OpenToonz | [konkomaji/opentoonz-mcp](https://github.com/konkomaji/opentoonz-mcp) | konkomaji | 2026-11-15 | OpenToonz 1.8 scenes through files, or live through a bridge plugin; 59 tools; vector levels, xsheet timing, keyframes | MIT | Experimental but well tested for its size (4 stars; 214 tests, 57 against real OpenToonz). |
| Live2D Cubism | Official [External Application Integration API](https://docs.live2d.com/en/cubism-editor-manual/external-application-integration-api/) (WebSocket, default port 22033) | Live2D | Cubism Editor 5.x | Get and set model parameters in the running editor; the user has to tick "Allow" | Proprietary | Official API, not an MCP server; a thin MCP wrapper is straightforward and was shown in [GMO's write-up](https://recruit.group.gmo/engineer/jisedai/blog/see-through-x-kaggle-x-claude-code/). |
| Live2D Cubism | [OranImp/cubism53-native-mcp](https://github.com/OranImp/cubism53-native-mcp) | OranImp | 2026-11-17 | Calls native editor functions in Cubism 5.3.03/5.3.04 on Windows; 84 tools | MIT | Experimental (0 stars, days old). Hooks into the editor's internals, so it may break on any update; check Live2D's editor terms before use **[unverified]**. |
| Spine | [ampersante/spine2d-animation-mcp](https://github.com/ampersante/spine2d-animation-mcp) | ampersante | 2026-06-06 | Converts a part-named PSD into a Spine 4.2 skeleton, atlas, and PNG | MIT | Proof of concept (126 stars). Not validated in the Spine editor per its README. Outputs 4.2 data, while spine-godot reads 4.3 exports; opening the result in the Spine 4.3 editor and re-exporting is the likely path (not tested here). |
| Spine | [UmutFarukDilli/spine-mcp](https://github.com/UmutFarukDilli/spine-mcp) | UmutFarukDilli | 2026-10-25 | Create, edit, validate Spine skeletons | MIT | Experimental (1 star). |
| Blender | [Blender Lab `blender_mcp`](https://www.blender.org/lab/mcp-server/) and [mcp-for-blender](https://github.com/ahujasid/mcp-for-blender) | Blender Foundation; ahujasid | see the asset guide | Python in a live Blender (5.1+ for the official one) | GPL-3.0-or-later; MIT | Official early; established community. Both run model-written code. |
| Godot | [hi-godot/godot-ai](https://github.com/hi-godot/godot-ai) | hi-godot | 2026-11-18 | Live Godot 4.7+ editor, including `AnimationPlayer` and particles | MIT | Established (about 3.6k stars); anonymous telemetry, opt-out. |

Run-code tools in these servers can damage a scene or rig. Working on copies, with the agent's folder kept apart from `game/assets/`, limits that.

### 6.7 Human-in-the-loop examples for motion

These extend the review loop in [§7](#7-review-loop) to the editing tools above. They are illustrations of the split, not a required sequence.

**Example 1: a portrait idle that keeps the locked art pixel-exact (Live2D or Spine)**

| Step | Who | What happens | Handoff |
| --- | --- | --- | --- |
| 1 | Owner | "Nyx's portrait: breathing, blink, slow hair sway, 4-second loop." | One-sentence job |
| 2 | Agent | Runs See-through on the locked portrait for a draft layered PSD; lists layers with problems (missing hidden areas, wrong draw order). | Draft PSD and notes; stops |
| 3 | Artist | Repaints hidden areas under hair and arms; fixes draw order; groups layers for the target tool. | Clean PSD |
| 4 | Animator (or agent with a rigging tool) | Imports into Cubism or Spine; builds deformers or bones. Through the Live2D API (or a Spine MCP), the agent can set parameter values on request ("eyes closed, head 10° right") so the animator checks ranges quickly. | Rig |
| 5 | Agent | Imports into Godot: the Spine skeleton through spine-godot, or the Live2D loop as an exported sprite sheet on an `AnimatedSprite2D`. Records the loop at in-game size. | Capture |
| 6 | Owner | Reviews against the locked still; approves or names one change ("slower sway"). | Lock, or one change |

**Example 2: a short action cut with AI in-betweens and hand cleanup**

| Step | Who | What happens | Handoff |
| --- | --- | --- | --- |
| 1 | Owner | Approves a three-beat action: wind-up, strike, follow-through. | Beats |
| 2 | Animator | Keys the motion on a mannequin in Blender or Cascadeur; renders a pose or depth sequence. | Control video |
| 3 | Artist | Paints the start and end frames from the locked art in Krita. | Two approved frames |
| 4 | Agent | Runs a Wan 2.2 first-last-frame or Fun Control workflow in ComfyUI (via MCP) with those frames and the control video; small batch; saves every take with notes on drift. | Takes; stops |
| 5 | Owner | Picks the closest take. | Pick |
| 6 | Agent | Splits it into frames in an OpenToonz scene or Krita timeline, marks frames where the face, costume, or props drift. | Marked frames |
| 7 | Artist | Redraws or masks-and-fixes only the marked frames; retimes holds on the xsheet. | Clean cut |
| 8 | Agent | Exports, imports into Godot, plays it in the scene where it will be seen. | In-game capture |
| 9 | Owner | Approves in context. | Lock |

The approved frames and the hand-keyed motion bound what the model can change; the person fixes the rest by hand rather than asking for a new take.

## 7. Review loop

Follow the stills loop, with a few clip-specific checks.

1. Draft a template with a locked still as the reference, a target length, a framing note, and the motion you want. Wait for approval before generating.
2. Generate a small batch, not a long reel. Show every take. Describe what is actually on screen, including failures (identity drift, extra limbs, a mask or hook that changed, clothing that slipped a tier, a camera move that was not asked for).
3. Check the take against the locked still: face, body, costume, palette, and any unique props. Check the framing against the template. Check that the motion is short and readable.
4. Grade or cut only after a take is close enough to keep. A colour pass will not restore a lost likeness.
5. Lock only with the owner's approval. A thumbs-up, "okok", "lets do it", or "continue" on a drafted plan is already treated as approval on this project; say so when you take it that way.
6. Keep the still and the clip together in the concept folder once both are locked, and record the model, prompt, source still, and date.

Play the clip as the player will see it, not only in the generator's preview. Cut the Reality's short log is about presentation in motion: a stand-up-to-walk had to be playtested until it read as one movement, and a sequence was too bright for its spotlights to be readable ([Cut the Reality](https://ayayca.itch.io/cut-the-reality/devlog/1779979/cut-the-reality-glass-box-devlog)).

## 8. Lessons learned

Add new rows at the top when a clip round teaches something. The rows below are from public sources, written so they can be reused here.

| Date | Lesson | Source |
| --- | --- | --- |
| 2026-11-18 | Short clips (around half a minute in the study videos) are a workable unit; do not start with long-form video. | [suji_pop, 2026-11-17](https://x.com/suji_pop/status/2122685661077725332), [suji_pop, 2026-11-16](https://x.com/suji_pop/status/2122335429072757081) |
| 2026-11-18 | Start from locked key art and keep the character's stills language in the clip prompt. Name only what is worn or held if a model invents a default look. | Project stills pipeline; [A, how we made it](https://html-classic.itch.zone/html/20558925/index.html) |
| 2026-11-18 | Unconventional framing (face crop, corner placement, edge of frame, empty space) can carry emotion in a short clip. Write it into the template. | [suji_pop, 2026-11-17](https://x.com/suji_pop/status/2122685661077725332) |
| 2026-11-18 | Lock style with a short written list (outline, simple design, depth of field, which lights to drop) and grade after the generate. | [suji_pop, 2026-11-16](https://x.com/suji_pop/status/2122335429072757081) |
| 2026-11-18 | A small number of presented scenes is enough for a slice (Astra: three cinematics in a four-battle prologue). Higgsfield is a reported cinematic tool, not yet a project lock. Public comments can still read those clips as generated if polish is thin. | [Astra](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse), [rate page comment](https://itch.io/jam/2026-epic-ai-megajam/rate/5375705) |
| 2026-11-18 | Motion has to be playtested for readability, not only accepted from a preview window. | [Cut the Reality](https://ayayca.itch.io/cut-the-reality/devlog/1779979/cut-the-reality-glass-box-devlog) |

## 9. Sources

- [suji_pop, 2026-11-17, post 2122685661077725332](https://x.com/suji_pop/status/2122685661077725332)
- [suji_pop, 2026-11-16, post 2122335429072757081](https://x.com/suji_pop/status/2122335429072757081)
- [ASTRA: The Twelve of the Eclipse](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse). The page says a full development log is linked on the jam submission; that log was not reachable from the public rate page on 2026-11-18 (see the [AI Game Development Guide](../ai_game_development_guide.md) §9).
- [A: how we made it](https://html-classic.itch.zone/html/20558925/index.html)
- [Cut the Reality Glass Box](https://ayayca.itch.io/cut-the-reality/devlog/1779979/cut-the-reality-glass-box-devlog)
- [2026 Epic AI MegaJam](https://itch.io/jam/2026-epic-ai-megajam)
- [AI Game Asset Creation Guide](ai_game_asset_creation_guide.md) (layer decomposition, editing tools, full MCP table)
- [Live2D Cubism](https://www.live2d.com/en/); [External Application Integration API](https://docs.live2d.com/en/cubism-editor-manual/external-application-integration-api/); [SDK release licence](https://www.live2d.com/en/sdk/license/); [GDCubism](https://github.com/MizunagiKB/gd_cubism)
- [Inochi2D](https://inochi2d.com/) ([repo](https://github.com/Inochi2D/inochi2d))
- [spine-runtimes 4.3 GDExtension build workflow (Godot 4.7.2 target)](https://github.com/EsotericSoftware/spine-runtimes/blob/4.3/.github/workflows/spine-godot-extension-v4-all.yml)
- [Spine](https://esotericsoftware.com/); [spine-godot](https://esotericsoftware.com/spine-godot); [spine-godot README and licence](https://github.com/EsotericSoftware/spine-runtimes/blob/4.3/spine-godot/README.md); [Spine PSD import](https://en.esotericsoftware.com/spine-import-psd)
- Godot docs: [2D skeletons](https://docs.godotengine.org/en/stable/tutorials/animation/2d_skeletons.html), [cutout animation](https://docs.godotengine.org/en/stable/tutorials/animation/cutout_animation.html)
- [OpenToonz](https://opentoonz.github.io/e/), [releases](https://github.com/opentoonz/opentoonz/releases); [Tahoma2D](https://github.com/tahoma2d/tahoma2d); [Synfig](https://github.com/synfig/synfig); [Krita animation](https://docs.krita.org/en/user_manual/animation.html)
- [Blender 5.3 release notes](https://www.blender.org/download/releases/5-3/); [Line Art modifier](https://docs.blender.org/manual/en/latest/grease_pencil/modifiers/generate/line_art.html); [Goo Engine](https://www.dillongoostudios.com/gooengine)
- [Cascadeur](https://cascadeur.com/); [2026.2 notes](https://cascadeur.com/help/category/319); [CG Channel on 2026.2](https://www.cgchannel.com/2026/08/nekki-releases-cascadeur-2026-2-with-animation-layers/); [Gamedev AI Tools summary](https://gamedevaitools.com/tools/cascadeur/)
- [Wan 2.2](https://github.com/Wan-Video/Wan2.2); ComfyUI guides for [Wan 2.2](https://docs.comfy.org/tutorials/video/wan/wan2_2) and [Fun Control](https://docs.comfy.org/tutorials/video/wan/wan2-2-fun-control); [ComfyUI-WanVideoWrapper](https://github.com/kijai/ComfyUI-WanVideoWrapper); [Wan2.2-Animate-14B](https://huggingface.co/Wan-AI/Wan2.2-Animate-14B)
- [ToonCrafter](https://github.com/Doubiiu/ToonCrafter); [sketch-guidance fork](https://github.com/mattyamonaca/ToonCrafter_with_SketchGuidance); [LivePortrait](https://github.com/KlingAIResearch/LivePortrait)
- MCP: [Comfy-Org/comfy-mcp](https://github.com/Comfy-Org/comfy-mcp); [artokun/comfyui-mcp](https://github.com/artokun/comfyui-mcp); [Karylcode/cascadeur-mcp-plus](https://github.com/Karylcode/cascadeur-mcp-plus); [gprethesh/cascadeur-mcp](https://github.com/gprethesh/cascadeur-mcp); [konkomaji/opentoonz-mcp](https://github.com/konkomaji/opentoonz-mcp); [OranImp/cubism53-native-mcp](https://github.com/OranImp/cubism53-native-mcp); [ampersante/spine2d-animation-mcp](https://github.com/ampersante/spine2d-animation-mcp); [UmutFarukDilli/spine-mcp](https://github.com/UmutFarukDilli/spine-mcp); [Blender Lab MCP](https://www.blender.org/lab/mcp-server/); [mcp-for-blender](https://github.com/ahujasid/mcp-for-blender); [hi-godot/godot-ai](https://github.com/hi-godot/godot-ai)
- [See-through + Cubism + MCP hands-on (GMO, 2026-06-29, Japanese)](https://recruit.group.gmo/engineer/jisedai/blog/see-through-x-kaggle-x-claude-code/)
