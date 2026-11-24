# Project Rogue Play — pipeline and world-map proposal

**Status:** draft proposal / guidelines only. Not adopted. Not repo rules.  
**Date:** 2026-11-24 (Europe/Lisbon).  
**Scope:** a zoomable 3D lore map, character and style adapters, a small ComfyUI-assistant model, a voice-model candidate, agent work in real art tools, and a short art-direction learning path.  
**Hard stop:** this document does not authorise any download, install, pin, fine-tune, training run, or service signup. Those still need an explicit owner-go that names the file, tool, or model.

This proposal does **not** replace the adopted 2026-11-21 video and assets roadmap (`docs/planning` / the Phase 0–4 table already agreed). That plan still leads: clip schema and audits, the six-cell video pilot, then art in the build, then a `Skeleton2D` rig. The ideas below are later or parallel lanes. Where the two overlap (world map `#96`, editors and MCPs `#102`, 3D character production already deferred), this text suggests how they might grow, not a new binding order.

---

## 1. Why this exists

The owner’s 2026-11-24 note asked for four pipeline ideas, plus a practical way for a computer scientist / mathematician to direct art without becoming a full-time illustrator:

1. A zoomable 3D world map for exploration and navigation: zoom out for general lore and placement, zoom in for sub-locations and buildings and their lore. Visual references: [@synthwavedd’s Seven Wonders explorer](https://x.com/synthwavedd/status/2125018875217547382) and the [League of Legends Map of Runeterra](https://map.leagueoflegends.com/en_US).
2. Training and fine-tuning: character and style LoRAs (or DoRAs), and a small language model to help with ComfyUI workflow development.
3. Drama-3-Japanese GGUF as a *voice candidate*, with the Fish Audio licence flagged for a shipped game, plus commercially licensable alternatives.
4. Agents working through connectors in Krita, Blender, GIMP (and similar), not only image generation — in the spirit of [@hajimetwi3’s TRELLIS.2 + Colab MCP + Blender cleanup](https://x.com/hajimetwi3/status/2123427115479781842).

The adopted roadmap already says in-engine import is for evaluation until an owner lock, prefers headless CLI over MCP where both exist, and keeps a broad MCP install programme as an owner-gated later choice (`#102`). Those guidelines still apply here.

---

## 2. Reference studies

### 2.1 [@synthwavedd](https://x.com/synthwavedd/status/2125018875217547382) — “The New Seven Wonders of the World”

The public post (2026-11-24 00:09 UTC) is a Claude Opus 5.6 vs Opus 5.5 coding comparison. The attached image is a six-panel capture of an interactive 3D explorer titled **The New Seven Wonders of the World**. It is the right *interaction* model for Rogue Play’s map, even though the post itself is not a game-art tutorial.

**What it shows**

- A shared ocean with seven landmark islands in one composition: Chichen Itza, Machu Picchu, Christ the Redeemer, the Colosseum, Petra, the Taj Mahal, and the Great Wall. Labels float above each site. A bottom bar lets the viewer jump between landmarks.
- The same world under two lighting looks (a brighter daylight pass and a warmer sunset pass).
- Zoomed-in building views: a lore sidebar on the Colosseum (Rome, Italy, built c. 70–80 CE, height and area figures) and on the Taj Mahal (Agra, India, 1632–1653, dimensions).
- A close orbit of the Colosseum that reads as architecture, not a postcard.
- Machu Picchu with an on-screen control card: drag to orbit, scroll to zoom, right-click to pan, double-click to focus a spot, plus a High / Low quality toggle.

**What tooling the post actually states**

- The experience is attributed to **Claude Opus 5.6** generating (and still iterating on) the demo; a reply shows **Opus 5.5** attempts on the *same prompts*, at clearly lower fidelity.
- Further outputs “along with the corresponding code” were pointed to the author’s Discord, not published in the thread.
- The public posts do **not** name the 3D library (Three.js, Babylon, Godot, or otherwise). From the UI alone it is a real-time orbit-camera explorer with LODs or quality tiers, not a still render and not a slippy 2D tile map.

**What is worth stealing (as a design pattern, not as code to copy)**

- One continuous 3D space that stays readable at continent scale and at building scale.
- Landmark-to-landmark jumping plus free camera orbit.
- A persistent lore card that updates with the focused site (name, region, date or era, a few concrete facts, maybe a dimension).
- A quality / performance toggle from day one.
- Lighting as a first-class mood, not an afterthought.

This is a *diorama* map: readable toys in space, not a GIS globe. That is a better default for a stylised anime roguelike than a photogrammetry-earth stack.

### 2.2 [Map of Runeterra](https://map.leagueoflegends.com/en_US)

Riot’s Explore Runeterra (2018–2019, still on Universe) is the right *information* model: lore has a place in the world, and zooming changes what you can learn.

**How it works** (from Riot’s UX writeups and the support FAQ, not from running the live WebGL app in this draft):

- Built as a **React + WebGL** experience: image tiling, a dynamic height map, custom shaders, and interactive audio. It needs a WebGL-capable browser and is built for desktop and mobile.
- Two-pane UI: a **map viewport** and a **content panel**.
- Players **pan and zoom**. Different content is revealed **per zoom level** (locations, landmarks, champions, art, event pins). The map was tested as feeling empty when only a few pin types were visible at a far zoom.
- **Region / faction borders stay visible at every zoom.** At a close zoom, borders are also drawn into the map tiles themselves, so players can see where a territory starts and ends.
- Pins are modular. A rollover shows a short description, type, and often an image or champion avatar. A click expands the content panel with location history, region attributes, related champions, stories, and concept art.
- Art POIs can open a **full-screen gallery modal**. Grouped galleries also live in the content panel, so lore can be tied either to a specific building or to a wider region (for example a mountain range, not only a city).
- The point of the product was spatial context: stories, champions, and events stop floating in a wiki and sit on the land.

**What is worth stealing**

- Zoom-dependent layers (world lore at altitude, building and street lore up close).
- Borders or region colour that never fully disappear, so placement stays legible.
- A content panel fed by data, not by text painted onto the mesh.
- Art galleries as first-class map content, which fits Rogue Play’s locked stills and later clips.
- A scalable pin schema so new regions can be added without rebuilding the viewport.

**What not to copy blindly**

- It is a 2.5D painted / height-mapped *web* atlas, not a 3D diorama you walk around. The Seven Wonders demo is closer to the *feel* the owner described; Runeterra is closer to the *lore system*.
- Cesium / 3D Tiles stacks exist for Godot, but they are built for real-Earth streaming. A fictional stylised world does not need that dependency.

### 2.3 A combined map proposal for Rogue Play

Treat the map as **two scales of one system**, shipped in Godot (the project already targets Godot 4.7.x), not as a separate web app:

| Scale | Feels like | Player learns | Suggested representation |
| --- | --- | --- | --- |
| World / continent | Runeterra at altitude | Faction placement, routes, climate, “why these regions sit next to each other” | Stylised heightmap or painted terrain, region tints, borders always on, sparse pins |
| Region / site | Seven Wonders close-up | A city, fortress, tavern, or dungeon and the stories inside it | A 3D diorama (kitbashed or image-to-3D, then cleaned), orbit camera, lore card, optional interior shell |
| Building / room | Colosseum interior / Taj Mahal steps | A specific sub-location, NPC hook, or card-unlock lore | Swap or stream a higher-LOD shell, or a staged still / short clip inside the content panel |

Suggested data, not art, as the source of truth: a lore pin is a record (id, region, zoom band, short blurb, long entry, linked characters, linked stills or clips, unlock rules). The 3D scene only visualises it.

A practical first vertical slice is **one region diorama + the zoomed-out continent plate**, not the whole world. The already-planned world-map *stills* work (`#96` in the adopted assets phase) can be the continent plate and the first lore thumbnails. 3D replaces a region only after that plate exists and the pin schema is agreed.

---

## 3. Training and fine-tuning

The consistency problems in recent stills (hair length drift, outfit swap, glove count, tattoo placement, “fashion belt” instead of a harness) are exactly what a **character LoRA** and a **style LoRA** are for. A small **ComfyUI-assistant LM** is a separate, later bet: it helps write and debug workflows, it does not replace locked references.

### 3.1 Character and style adapters (LoRA / DoRA)

**Proposal:** once the local ComfyUI run is pinned and stable, train adapters *on that same base checkpoint*, not on a random public model. One style adapter for the project look; one character adapter per locked heroine (Charlotte, Scarlett, then the wider roster). Outfit-specific adapters only if the base character adapter keeps dragging clothes along with the face.

**Data, realistically**

- Character: about **15–30** clean, varied stills is the usual sweet spot. More than that only helps if every image is clearly the same person. One off-model frame teaches a second face.
- Variety matters more than count: face close-ups, 3/4, full body, a few lighting setups, and at least a couple of outfit or pose changes so the trigger does not glue one costume to the name.
- Captions should describe the *scene* (pose, setting, lighting), not the face, hair, or other traits the trigger is meant to own. Give each character a unique trigger token.
- Style: a broader set (tens to low hundreds) of locked project stills, captioned for composition and medium, so the adapter learns line, colour, and rendering — not a single character.
- Keep a held-out eval sheet (same prompts and seeds, with and without the adapter) and save mid-training checkpoints. The last step is often not the best.

**Hardware, realistically** (ballpark, not a bench)

| Base | Comfortable VRAM | Tight but reported workable |
| --- | --- | --- |
| SDXL LoRA at ~1024px | 12–16 GB | 8–10 GB with batch 1, gradient checkpointing, 8-bit or Adafactor |
| FLUX-class LoRA | 24 GB | 16 GB with block swapping; ~12 GB only with aggressive offload |
| Newer “Z-Image”-class trainers | check the trainer’s current notes; 24 GB is the safe planning number | 16 GB may work in a documented low-VRAM profile |

A single character LoRA is usually minutes to a couple of hours on a 24 GB card, not a multi-day run. Dataset cleanup is the slow part.

**Tools (candidates, not a pick)**

| Tool | Link | Why it is on the list |
| --- | --- | --- |
| kohya_ss (GUI around kohya-ss/sd-scripts) | https://github.com/bmaltais/kohya_ss · https://github.com/kohya-ss/sd-scripts | Best-documented character-LoRA path; regularisation images; huge community recipes for SDXL |
| OneTrainer | https://github.com/Nerogar/OneTrainer | Broadest **DoRA** support among the three; masked training; many current-architecture options |
| ostris ai-toolkit | https://github.com/ostris/ai-toolkit | Often first to support newer bases; used in public writeups for recent non-SDXL LoRAs |
| musubi-tuner (kohya-ss) | https://github.com/kohya-ss/musubi-tuner | Worth a look if the pinned local base is a newer architecture that sd-scripts does not cover yet |

**DoRA** (Weight-Decomposed Low-Rank Adaptation) is a LoRA variant that splits magnitude and direction. It is worth a side-by-side on the *same* dataset once a first LoRA is known-good, not as the first experiment. OneTrainer is the most mature DoRA option of the three today; claims that it “always wins” should be treated as unproven until this project runs the same data and seeds on two trainers.

**Guidelines**

- Licence-check the base checkpoint and every training image before a run. Game-shippable adapters need a shippable base.
- Pin trainer version, base hash, captions, and hyperparameters next to the adapter, in the same spirit as `game/tools/art/comfyui/models.lock.json`.
- Start with one character (the one with the tightest lock and the worst drift), not the whole roster.
- Do not train on T2 or blocked images, and do not scrape random web art into a character set.

### 3.2 A small language model to assist ComfyUI development

**Proposal:** a local coder-instruct model, fine-tuned on *this* repo’s workflows, node graphs, error logs, and “what broke / how we fixed it” notes. Use it as a helper that emits or patches workflow JSON, suggests node substitutions, and explains validator failures. It should not be a general chatbot and it should not be a prerequisite for shipping the game.

**Candidate bases** (all need a licence pass at pick time):

- Qwen2.5-Coder 7B or 14B, or a current Qwen3 / Qwen3.5 small coder if the licence is acceptable when chosen.
- A small Llama or Gemma instruct model only if the licence fits a shipped tool (Llama terms are more restrictive than Apache).
- Prefer 7B-class first. 14B is a quality bump if the 24 GB card has headroom; 32B+ is unnecessary for this job.

**Data, realistically**

- Start collecting from Phase A: every successful ComfyUI workflow, the prompt/seed table, and the error + fix when a graph breaks.
- Unsloth’s public guidance is roughly: a few hundred high-quality examples can already move an instruct model; **300–1,000** clean triples is a sensible first target; 1,000+ if training a base model. Ten sloppy dumps will not beat fifty curated ones.
- Format as instruction jobs: “here is a graph and a goal / error, produce a patched workflow or a diagnosis.”

**Tools and hardware**

- [Unsloth](https://github.com/unslothai/unsloth) + QLoRA is the default proposal: 7B 4-bit fine-tunes fit in well under 16 GB; 14B 4-bit is commonly reported in the 8–16 GB range depending on context length. A 24 GB card is comfortable.
- Export to GGUF for local use beside ComfyUI.
- Alternatives if Unsloth does not cover the chosen base: Axolotl, or plain Hugging Face TRL / PEFT.

**Guidelines**

- Build the corpus first, train later. Until there are real project graphs, a stock Qwen-Coder with the ComfyUI docs in context is enough.
- Never put secrets, account tokens, or other people’s private images into the training set.
- Evaluate on held-out broken graphs, not on “it sounds confident.”

---

## 4. Voice: Drama-3-Japanese and shippable alternatives

**Candidate (personal / research only until a lawyer or the owner says otherwise):** Drama-3-Japanese, a Japanese fine-tune of Fish Audio Drama 3, with community GGUF packs discussed by [@studio_yebisu](https://x.com/studio_yebisu/status/2125018509386408435). Upstream model: [Aratako/Drama-3-Japanese](https://huggingface.co/Aratako/Drama-3-Japanese). Upstream base: [fishaudio/drama-3](https://huggingface.co/fishaudio/drama-3).

Useful properties for romance and character lines: emotion tags, whispers and sighs, caption-based delivery, and optional clone-from-reference. That is why it is an attractive *candidate*.

### 4.1 Licensing flag (read this before any download)

Drama-3-Japanese inherits the **[Fish Audio Community License, Version 1.0](https://huggingface.co/fishaudio/drama-3/blob/main/LICENSE)** (dated 13 October 2026 on the published text). This is **not** Apache or MIT.

In plain language, as of that text (this is not legal advice; re-read the licence before any use):

- Research and non-commercial / personal / evaluation use is allowed, free of charge.
- A limited **community commercial** licence exists only while **you and your affiliates’ annual gross revenue stays under USD 500,000**. Crossing that threshold requires notifying Fish Audio and obtaining a separate written licence.
- **Any hosted service** — TTS, voice generation, voice cloning, inference API, SDK, or website that offers the model as a service — needs a **separate written licence from Fish Audio, regardless of revenue**.
- Shipping a game that **bundles the weights** (or a fine-tune, or a GGUF derivative) to players is distribution of the materials / derivative works. That is a different fact pattern from “we synthesise audio ourselves and only ship the `.ogg` files.” Do not assume the community commercial clause covers a boxed or Steam build that includes the model.
- The licence also restricts using the materials to impersonate a real person without consent.

**Recommendation:** keep Drama-3-Japanese on a shortlist for *private* voice tests and line exploration only. Do not treat it as the shipping voice stack. If a shipped game needs runtime TTS, pick a permissively licensed model (below) or a commercial API with a contract. If the game only needs pre-rendered lines, synthesise under a licence that allows that use, ship the audio, and keep the model off the disc until counsel agrees otherwise.

Independent listings of **full** Drama-3 GGUFs are often in the mid-teens to mid-twenties of gigabytes; community claims of a ~9.1 GB Japanese pack running about 4× real time on a 16–24 GB GPU should be re-checked at owner-go time, including whether that pack is the Japanese fine-tune or a more aggressive quant of the base model. Drama 3 is a large MoE (about 35B, a few billion active); plan VRAM conservatively.

### 4.2 Commercially friendlier alternatives (still verify at pick time)

Licence text changes. Re-read the card the day a model is pinned. Voice-cloning any real person still needs consent, whatever the weight licence says.

| Model | Licence (as commonly documented in late 2026) | Why it is a candidate |
| --- | --- | --- |
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | Apache-2.0 | Tiny, CPU-capable, preset voices, easy to bundle. No cloning. Good for placeholder VO and UI voice. |
| [Qwen3-TTS](https://github.com/QwenLM) (0.6B / 1.7B class) | Apache-2.0 | Cloning from a short reference, streaming, commercial-friendly on current cards. Strong default if a character voice must be consistent. |
| [Fun-CosyVoice 3](https://github.com/FunAudioLLM/CosyVoice) | Apache-2.0 | Cloning, streaming, multilingual. Another shippable-leaning option. |
| [VoxCPM2](https://huggingface.co/openbmb) (OpenBMB) | Apache-2.0 | Cloning plus describe-a-voice; about 8 GB VRAM reported. Heavier than Kokoro. |
| [Chatterbox](https://github.com/resemble-ai/chatterbox) (Resemble) | MIT | Cloning; check current maintenance (public notes in 2026 mentioned a retirement / Nano line). |
| [Orpheus TTS](https://github.com/canopyai/Orpheus-TTS) | Apache-2.0 **plus** Llama 3.2 terms | Expressive, but the Llama terms need a product-fit check. |
| [Pocket TTS Japanese](https://huggingface.co/takuma104/pocket-tts-ja-cc) (if Japanese lines are required) | CC BY 4.0 (attribution) | A commercially usable Japanese local option with credit. Quality and English coverage need a listen test. |

Higgs TTS 3, F5-TTS, XTTS-v2, and several “research-only” cards (including some MIT-licensed Microsoft VibeVoice weights) are poor shipping candidates even when the code looks open. Skip them for a paid build unless the current card clearly allows it.

**Guideline:** evaluate Drama-3-Japanese and one Apache/MIT model on the same short script (a calm line, a whispered line, a strained combat line). Keep the comparison notes. Do not download either until owner-go.

---

## 5. Agents in real tools (MCP and scripting bridges)

The owner’s point stands: generation alone will not get consistent game art. Layer splits, colour un-fry, retopo, UV, export, and map kitbashing belong in editors. [@hajimetwi3](https://x.com/hajimetwi3/status/2123427115479781842) (2026-11-19) is a useful existence proof, and also a quality warning.

### 5.1 What that post actually did

Hajime connected **ChatGPT Work** to **Google’s official Colab MCP** (`https://colaboratory.googleapis.com/mcp`, OAuth through a Google Cloud web-app client). He then ran **image-to-3D** and posted two pictures: the source illustration, and a screenshot of a **GLB** produced by **TRELLIS.2 + Codex (GPT-6.2 Astra Max) + a very simple Blender cleanup**. He says the quality is still not really there, and that more cleanup would be needed. The long post is a five-step Colab MCP setup; listing CPU runtime specs does not start a GPU.

For Rogue Play, the transferable pattern is: **generate a mesh from a locked still, then let an agent clean it in Blender**, not “one-click game-ready assets.” TRELLIS.2 ([microsoft/TRELLIS.2](https://github.com/microsoft/TRELLIS.2), weights [TRELLIS.2-4B](https://huggingface.co/microsoft/TRELLIS.2-4B)) is MIT-licensed and can emit a textured GLB with PBR. Practical caveats:

- Plan on **24 GB VRAM** for a comfortable local run (Microsoft’s card says at least 24 GB; Colab L4-class notebooks exist for experiments).
- Raw meshes often have holes, messy topology, and poor game LODs. Cleanup, decimation, and UVs are mandatory.
- Some default pipelines pull **non-commercial** helpers (RMBG-2.0 is CC BY-NC; NVIDIA nvdiffrast has a restrictive licence). A shipping pipeline should use MIT-clean alternatives and must not quietly depend on NC tools.
- This is a promising path for **landmarks, props, and map buildings**. It is a poor first path for hero character meshes (3D character production is already deferred in the adopted roadmap, and the posted GLB quality matches that caution).

### 5.2 MCP servers and plugins that exist today

All of the following execute privileged actions, often **arbitrary Python**, inside a desktop app. They should run on a machine or VM without sensitive files, with backups, and only after owner-go. Prefer a **headless CLI** when one exists (already a guideline on `#102`).

| Tool | Project | Link | What it can do today |
| --- | --- | --- | --- |
| Blender (official) | Blender Lab `blender_mcp` | https://www.blender.org/lab/mcp-server/ · https://projects.blender.org/lab/blender_mcp | Lightweight official server. Scene and file summaries, screenshots, renders, bundled API / manual search, and Python execution. Aimed at understanding and carefully changing existing files. Needs **Blender 5.1+**. Foundation warning: no safety guards on executed code. |
| Blender (community) | ahujasid `blender-mcp` / `mcp-for-blender` | https://github.com/ahujasid/blender-mcp · https://github.com/ahujasid/mcp-for-blender | The widely used “agent builds and imports things” server. Run Python, inspect the viewport, import assets (often including Poly Haven). Works on older Blender (3.0+ reported). Better first choice for TRELLIS GLB cleanup if the workstation is not yet on 5.1. |
| Krita | SanSaSane `krita-mcp` | https://github.com/SanSaSane/krita-mcp | PyKrita plugin plus a stdlib MCP server. Documents, layer stacks, draw, filters, selection, export, `get_image` so the agent can *see* the canvas, and `run_python`. Fits the already-planned manual layer split for `Skeleton2D`. Krita 5.2+ (developed against 5.3). |
| GIMP | `gimp-mcp` | https://github.com/gimp-mcp/gimp-mcp | GIMP 3.2+ plugin. About 79 editing tools, live `get_state_snapshot` previews, region zooms, export. A natural fit for colour un-fry, levelling, and batch cleanup of oversaturated stills. |
| Inkscape | several community servers | https://github.com/sandraschi/inkscape-mcp (headless) · https://github.com/aravindev/inkscape_mcp (live document) | Useful later for faction marks, map icons, and UI vectors. Not needed for the first map slice. |
| Google Colab | official Colab MCP | https://colaboratory.googleapis.com/mcp (setup as in the Hajime post) | Remote GPU notebooks (e.g. a TRELLIS trial) without a local 24 GB card. Extra OAuth surface; keep it off any machine that holds the private art lock if a tighter isolation option exists. |

Animux’s writeup at https://www.animux.org/guide/md/software/ai-agents.md is a decent independent snapshot of the same four desktop bridges.

**Proposed first uses, if `#102` is opened**

1. **Krita:** layer splits and expression overlays for the first rig (already in adopted Phase 3).
2. **GIMP:** un-fry / colour-match passes on locked stills that went through too many img2img hops, without re-generating the pose.
3. **Blender (community MCP, then official if/when on 5.1):** import a TRELLIS or kitbashed landmark, decimate, scale to metres, name objects, bake a simple LOD, export GLB into Godot.
4. Only then, optional Colab MCP for heavier image-to-3D experiments.

Agents should propose the edit in plain language, then perform it, then show a screenshot or export — the same “explain before you touch” habit already attached to the rig tickets.

---

## 6. Art-direction learning path (for a CS / maths owner)

The goal is not to become the illustrator. It is to become a reliable art director: to write a style bible, to reject drift, and to tell an agent *what* to change in Krita or Blender.

A short, practical path, meant to run in parallel with the phases below (roughly a few focused evenings per module, not a degree):

1. **A one-page style bible.** Line weight, palette (including what “too saturated / deep-fried” looks like), camera height, anatomy stylisation, and a list of *invariants* per lead character (hair length and colour, eye colour, signature marks, which glove, what must never change). This is the document adapters and reviewers will be scored against.
2. **Silhouette, value, and colour, not rendering polish.** Learn to squint-test a still: does the character read in one-bit silhouette? Are values stepped, or is everything mid-contrast mush? A useful start is Ctrl+Paint’s fundamentals and a short colour / light course (Marco Bucci or similar). The recent oversaturated stills are a colour-management problem as much as a prompt problem.
3. **Model sheets before hero shots.** Demand turnarounds and expression sheets for every locked character *before* more romance or combat keyframes. This is also the LoRA dataset.
4. **A written critique checklist.** Hair length, outfit lock, glove count, tattoo placement, extra fingers, text glyphs, nipple / coverage rules already in force, background typography. Use it on every batch. Taste can stay with the owner; typo-like drift should be mechanical.
5. **Briefing practice.** For each new still or map beat: one sentence of intent, three invariants, one reference pack, and what the model is *not* allowed to “improve.” That skill transfers directly to agent MCP work.
6. **Just enough Blender to review, not to model.** Object scale, apply transforms, see a wireframe, judge triangle count, understand UVs and a simple material, export GLB. Enough to accept or bounce an agent cleanup.
7. **Just enough Godot 3D to review the map.** Camera boom, lighting, LODs, click-to-pin, and “does this still read at 1080p on a mid-range GPU.”
8. **Colour pipeline literacy.** Working in a known colour space, avoiding repeated JPEG / over-sharpen loops, and using a GIMP or Krita un-fry pass instead of another generation when the pose is already right.

Optional later: a beginner sculpt or retopo tutorial, only when a landmark actually needs a human pass. Skip general “learn to draw from the ground up” programmes unless the owner wants them; they are not required to direct this pipeline.

---

## 7. Suggested phases and dependencies

Nothing in this table starts a download. “Owner-go” means the owner names the tool or model and says to proceed.

```
Phase A  Local ComfyUI foundation
   │
   ├──────────────► Phase B  Dataset + style bible          (learning path modules 1–5)
   │                     │
   │                     ▼
   │                Phase C  Character / style LoRAs        (needs A + B)
   │                     │
   ▼                     │
Phase D  Editor bridges (Krita → GIMP → Blender)            (owner-go; aligns with #102)
   │                     │
   └──────────┬──────────┘
              ▼
         Phase E  Map vertical slice (continent plate + one 3D region)
              │
              ├─────────► Phase F  ComfyUI-assistant SLM     (needs a real workflow corpus from A–C)
              │
              └─────────► Phase G  Voice evaluation          (parallel; shipping path ≠ Drama-3)
                                  │
                                  ▼
                             Phase H  Scale (more regions, more adapters, pre-rendered VO)
```

### Phase A — Local ComfyUI foundation (first)

**Depends on:** the existing ComfyUI layout and lockfile conventions; owner-go for any new model pin.  
**Shows:** a reproducible local graph that can take a locked reference and emit a still under the project seed / manifest rules.  
**Why first:** every adapter, eval grid, and later assistant model needs one pinned base and one honest local run. Hosted generation can continue for exploration, but training against a model the project cannot run is wasted work.  
**Out of scope:** training, MCP installs, map meshes.

### Phase B — Dataset and style bible (can overlap with A)

**Depends on:** locked stills already in the art register; the owner’s invariants.  
**Shows:** a captioned character folder, a style folder, a one-page bible, and a held-out eval prompt sheet. No training yet.  
**Why here:** data quality decides LoRA quality. This is also where the learning path starts.

### Phase C — Character and style LoRAs (or a DoRA comparison)

**Depends on:** A (pinned base + local run) and B (clean data). Owner-go names the trainer and the base.  
**Shows:** one character adapter and one style adapter, each with an eval grid against the held-out sheet. Optional same-data DoRA rerun on OneTrainer.  
**Guideline:** train Charlotte or Scarlett first (whichever currently drifts more), not both at once.

### Phase D — Editor bridges (owner-gated, may start after A)

**Depends on:** owner-go for each app; isolates the workstation; aligns with adopted `#102` and the “CLI before MCP” guideline.  
**Shows:** one real edit in each approved tool (a Krita layer split or a GIMP un-fry of a locked still; later a Blender GLB cleanup).  
**Order:** Krita (rig path) → GIMP (colour path) → Blender (map path). Colab MCP only if a local 24 GB TRELLIS run is not available and the owner wants a remote trial.

### Phase E — Map vertical slice

**Depends on:** a pin / lore schema; the continent still from the assets-phase world map work (`#96`) or a new owner-approved plate; Phase D’s Blender bridge if 3D landmarks are in the slice; style consistency from C if generated textures are used.  
**Shows, in Godot:**

1. A zoomable continent view with region tints, borders that stay visible, and a few lore pins that open a content panel.
2. One region that, past a zoom or “enter site” threshold, becomes a Seven Wonders-style 3D diorama with orbit, a quality toggle, and a lore card for two or three buildings.
3. Lore stored as data, with hooks for later unlock rules.

**Guideline:** kitbash or block out the first diorama by hand (or with very simple primitives) before relying on TRELLIS. Use image-to-3D as a building generator once the camera and pin UX already feel good. Do not start with Cesium or a planet-sized tile pipeline.

### Phase F — ComfyUI-assistant SLM (optional, later)

**Depends on:** a few hundred real workflows and failure notes from A–C. Owner-go for the base model and Unsloth (or equivalent).  
**Shows:** a local GGUF that can patch or explain a held-out broken graph better than the stock instruct model.

### Phase G — Voice evaluation (parallel after A, shipping decision later)

**Depends on:** owner-go to download a named model; a short test script of adult character lines; a licence re-read on that day.  
**Shows:** a recorded comparison of Drama-3-Japanese (personal / research) against one Apache or MIT model, plus a written recommendation for *pre-rendered lines* vs *runtime TTS*.  
**Does not show:** weights committed to the game, or a shipped voice feature.

### Phase H — Scale

**Depends on:** whatever E–G actually proved.  
**May include:** more region dioramas, more character adapters, pre-rendered VO for romance and map rumours, icon work in Inkscape, and only then any discussion of runtime TTS under a clean licence.

---

## 8. Open questions for the owner (not blockers for this draft)

- Is the first map slice a **campaign overworld** (travel, unlocks, run setup) or a **codex / lore atlas** that sits beside the run? The UX is similar; the Godot integration is not.
- Should 3D region entry be a camera dive in the same scene, or a hard switch to a diorama scene? Dive is closer to the Seven Wonders demo; a switch is cheaper to ship.
- Which lead character should have the first LoRA?
- Is Japanese VO actually required, or was Drama-3-Japanese only an expressive-English-and-tags candidate? That choice changes the shortlist.
- Where should MCP run (the GPU workstation, a dedicated art VM, or not on a machine that holds mail / vault / private locks)?

---

## 9. Sources

- Owner request, 2026-11-24, and prior thread on Drama-3-Japanese as a candidate beside the local ComfyUI run.
- Adopted video and assets roadmap, 2026-11-21 (phase order, `#96` world-map stills, `#102` editors / MCPs, 3D characters deferred, CLI-before-MCP guideline, owner-go rule).
- [@synthwavedd, 2026-11-24](https://x.com/synthwavedd/status/2125018875217547382), plus author replies comparing Opus 5.5 on the same prompts and pointing to Discord for code.
- [Map of Runeterra](https://map.leagueoflegends.com/en_US); [Explore Runeterra FAQ](https://support-leagueoflegends.riotgames.com/hc/en-us/articles/360001672968-Explore-Runeterra-FAQ); UX writeups by [Vivianette Ocasio](https://www.vivianetteocasio.com/explore-runeterra), [Craig Parkinson](https://craig-parkinson.com/project/runeterra), and [Tyler Lahaie](https://www.tylerlahaie.com/riot-interactive-map-of-runeterra).
- [@hajimetwi3, 2026-11-19](https://x.com/hajimetwi3/status/2123427115479781842); [microsoft/TRELLIS.2](https://github.com/microsoft/TRELLIS.2); [TRELLIS.2-4B](https://huggingface.co/microsoft/TRELLIS.2-4B).
- [@studio_yebisu on Drama-3-Japanese GGUF packs](https://x.com/studio_yebisu/status/2125018509386408435); [Aratako/Drama-3-Japanese](https://huggingface.co/Aratako/Drama-3-Japanese); [Fish Audio Community License 1.0](https://huggingface.co/fishaudio/drama-3/blob/main/LICENSE).
- Blender Lab MCP, ahujasid blender-mcp, SanSaSane krita-mcp, gimp-mcp, Inkscape MCP servers, Unsloth, kohya_ss, OneTrainer, and ai-toolkit — links in the tables above.

---

*End of proposal. No files were trained, installed, or downloaded for production use in the course of writing this draft (public documentation and the public X posts were read only).*
