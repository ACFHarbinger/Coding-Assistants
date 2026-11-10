# 05 — AI-assisted art pipeline: artist in the driver's seat

Data date: 2026-10-10. Sources: [08](08-sources.md).

## 1. The principle

Coding agents became useful when they stopped being "prompt → file" and became *collaborators
inside the developer's tools*: they read the repo, run the tests, propose a diff, and the human
edits it. The image-generation mainstream is still at "prompt → picture", which is why its
output is interchangeable and why it teaches the user nothing.

The pipeline below applies the coding model to art:

- **The human originates and decides.** Character design, silhouette, pose, composition, colour
  script and the final pass are yours. Models never *invent* a character.
- **Agents operate inside Krita/Blender through MCP**, on your layers, following written recipes,
  producing layered files you edit — not flat PNGs you accept.
- **Everything is reviewable and reversible**: layers preserved, prompts/seeds/models logged,
  diffs visible, human-edit percentage recorded per asset.
- **Autonomy is a ladder you climb deliberately** (§3), exactly like ask → assist → boilerplate →
  feature → autonomous in code.

Three practical consequences: you actually learn to draw (the learning roadmap in
[06](06-art-learning-roadmap.md) is built on the same loop), the work is copyrightable (US
Copyright Office, Jan 2025: human selection, arrangement and modification are protectable;
prompts alone are not), and the Steam/DLsite/EU disclosures are short and true.

## 2. Tool stack

| Layer | Tool | Role |
| --- | --- | --- |
| Painting | **Krita 5.3** (free) | Primary canvas; layers, brushes, animation timeline, Python scripting |
| Diffusion in canvas | **Krita AI Diffusion** (Acly, v1.53 Aug 2026, GPL) | Generate/refine/inpaint/outpaint/upscale on selections and layers; **control layers** (scribble, line art, canny, pose, depth, normals, segmentation); **regions** (per-layer prompts; supported for SD1.5/SDXL/Illustrious); **live painting**; **custom ComfyUI workflows** exposed as Krita UIs via `Krita Output`/`Parameter` nodes; style presets with LoRAs |
| Backend | **ComfyUI** (local, custom server) | Node graphs for every recipe; shared by Krita, scripts and agents; ControlNet aux, IP-Adapter, inpaint nodes, tooling nodes |
| Agent bridge (2D) | **Krita MCP bridge** (`chafamaster2000/krita-mcp`, fork of nanayax3) | Runs inside Krita on the main thread; exposes document/layer ops **and** `krita_ai_*` tools that press the AI Diffusion plugin's own buttons (overview/status, set prompt, set workspace, set regions and control layers, generate, apply) so agent jobs appear in your history like your own |
| 3D blockouts | **Blender 4.x** + **mcp-for-blender** (ahujasid) | Agent builds set blockouts, props and camera setups via `bpy`; renders depth/normal/line passes that drive background generation and perspective-correct props; Grease Pencil for line references; Hyper3D/Hunyuan3D for throwaway props |
| Rigging/animation | Live2D Cubism + **psd2live** (PSD → .cmo3/.moc3, physics, idle, exposes MCP) or Spine + **spine-mcp** / SpineFactory; free **Stretchy Studio** for quick auto-rigs | Turns your layered character paintings into breathing idles and attack poses |
| Vision critique | Any frontier multimodal model (Claude/GPT/Gemini) via the same agent | Anatomy/perspective/value critique, overpaint suggestions as *separate layers*, reference search, style consistency checks |
| Asset ops | Python scripts + agents | Tagging (WD14), export to packs, atlas packing, provenance log, C2PA/IPTC marking |

Hardware (see §7): one NVIDIA GPU with ≥16 GB VRAM; 24–32 GB if you train LoRAs locally.

## 3. The autonomy ladder for art

| Rung | Coding analogue | What the agent/model does | What you do | Where it is allowed |
| --- | --- | --- | --- | --- |
| **0 — Ask** | Chat in the browser | Critique your sketch (proportions, perspective, value grouping), pull references, explain a technique, propose 6 thumbnail compositions as *text* | Everything on canvas | Everywhere |
| **1 — Assist** | Autocomplete | Live-painting preview under your strokes at low strength; inpaint a selection you masked; palette suggestions; "shade this region using my line art as a control layer at strength 0.4" | Lines, forms, composition; accept/reject per region; repaint | Everything except final hero art without a repaint pass |
| **2 — Boilerplate** | Apply a known pattern N times | From your master painting: expression sheet, damage states, palette swaps, 3 rarity frames from your template, background plates from a Blender depth pass, upscales, cleanup of scanned pencils | Design the master; approve the set; fix off-model results | Variants, backgrounds, UI, icons, VFX frames |
| **3 — Feature** | Implement a spec'd feature | Execute a **written recipe** end-to-end via MCP: open template `.kra`, place your design-sheet layers, run the ComfyUI graph for flats → shading → rim light as separate layers, name layers, export per the pack rules, log provenance | Write/choose the recipe; edit the layered result; sign off | Enemy roster, cosmetic variants, codex illustrations |
| **4 — Autonomous** | Nightly chores | Tagging, atlas packing, re-exports after palette changes, upscaling, consistency reports, metadata marking | Review the report | Never for anything that originates a design |

The rule of thumb: **nothing climbs a rung until you have done it by hand at the rung below at
least a few times.** That is both a quality gate and the learning mechanism.

## 4. Model choices (open weights, local)

| Need | Model | Notes |
| --- | --- | --- |
| Primary anime base, biggest ecosystem | **Illustrious XL v2.0** (SDXL-based, 1536 native) | 200k+ LoRAs; booru-tag prompting; regions/ControlNet/IP-Adapter all supported in Krita; CreativeML-OpenRAIL-M licence |
| Deeper niche/adult tag coverage, stronger contrast | **NoobAI-XL** (Illustrious fine-tune; eps and v-pred) | Uncensored by default; Illustrious LoRAs mostly compatible; shifts toward NSFW on neutral prompts, so use for the adult tier only |
| Cleaner licence, cleaner SFW default | **Animagine XL 4.0** | Smaller LoRA pool |
| Next-gen anime base | **Anima** (CircleStone Labs × Comfy Org; 2B DiT, Qwen text encoder, 16-ch VAE; Base/Aesthetic/Turbo) | Natural-language + booru prompts; improved lighting/backgrounds; young LoRA ecosystem; Krita added Anima segmentation control in v1.53 |
| Alternative next-gen | **Neta Lumina** (Apache-2.0, Lumina-Image-2.0, Gemma encoder) | Strong prompt comprehension, multilingual; slower; no LoRA/negative prompts yet |
| Instruction editing / pose & angle changes while keeping identity | **Qwen-Image-Edit-2511** (+ union ControlNet LoRA) or **Flux Kontext dev** | Qwen: multi-image, re-shoot from new angle, Apache-2.0; ~24 GB fp8, ~14 GB Q4, 8 GB Q2. Kontext: ~11 GB fp8 |
| Structural control | ControlNet union / Anytest for Illustrious; DWPose; depth/normal from Blender | The backbone of "my lines, model's rendering" |
| Identity/style transfer | IP-Adapter (SDXL family); **your own style LoRA** | Train on 30–80 of your finished pieces once you have them; retrain each milestone |
| Upscale/cleanup | anime-tuned ESRGAN variants, Krita's tiled upscale | |
| Tagging | WD14 / CL tagger | Library search and dataset captions |

Decision: start on **Illustrious** (ecosystem, Krita regions support), evaluate **Anima** each
quarter, use **Qwen-Image-Edit** for re-posing and angle changes, and keep the adult tier on
**NoobAI** with the same style LoRA.

## 5. Recipes per asset type

Each recipe is a markdown file in `art/recipes/` plus a ComfyUI workflow JSON with Krita
placeholder nodes; the agent reads the recipe, you own the inputs.

### 5.1 Character (hero) — rungs 0–2 only

1. **You**: thumbnails → silhouette sheet → design sheet (front/¾/back, palette, props) on paper or
   Krita. Vision model critique between each step (rung 0).
2. **You**: clean line art for the key pose. Scan/ink in Krita.
3. **Model (rung 1)**: flats + base shading as *separate layers* via line-art control at strength
   0.5–0.7 and your style LoRA; regions for skin/hair/cloth with per-region prompts.
4. **You**: repaint faces, hands, materials; adjust values; final edge control. Faces and hands are
   always human-finished.
5. **Model (rung 2)**: expression sheet and damage/victory variants via Qwen-Image-Edit with the
   finished key as reference + DWPose; you fix off-model frames.
6. **Export**: layered `.kra` kept; PSD for rigging; provenance entry (§8).

### 5.2 Enemy roster — rungs 2–3

Design sheets by you (fast, loose); recipe executes rendering; you do a 20–40% repaint pass per
enemy. Budget: bosses get the hero treatment.

### 5.3 Cards (illustrations + frames) — rungs 1–3

- Frames: one rarity template painted by you; variants by recipe.
- Illustrations: thumbnail by you; render by recipe with the character LoRA/IP-Adapter for
  on-model characters; repaint pass scaled by card rarity (commons 10%, rares 50%+).
- Consistency: a nightly report (rung 4) computes palette ΔE against the character palette and
  flags drift.

### 5.4 Backgrounds — rungs 2–3 with Blender

Agent blocks out the set in Blender (MCP), sets the camera, renders depth/normal/line passes;
recipe generates the plate with depth+line control and your style LoRA; you overpaint focal
areas and fix perspective errors. Parallax layers come from the same scene split by depth bands.

### 5.5 UI/icons — rungs 2–4

Your icon language (stroke, corner radius, palette) in a template; batch generation + vector
cleanup; the agent exports at 1x/2x/3x.

### 5.6 VFX — hand-drawn first

Frame-by-frame impact/slash/sparkle sprites are ideal learning exercises and look better
hand-drawn at this size; models help only with cleanup/upscale.

### 5.7 Adult cosmetic tier

Same recipes, same characters, NoobAI base, separate `art/adult/` tree, separate pack export,
never mixed into SFW training datasets or shared control images. Policy in
[02](02-distribution-and-monetization.md) §3.1 applies to every generation prompt as well.

## 6. Agent operating procedure (what a rung-3 job looks like)

```
Task: enemy "Lantern Wisp" render per recipe R-ENEMY-03
Inputs: art/enemies/lantern_wisp/design_sheet.kra (by human), palette.json
Steps (agent via Krita MCP + ComfyUI):
  1. krita: open template enemy_template.kra; import design sheet layers; verify canvas 2048x2048
  2. krita_ai: set style "house-illustrious-v3" (base + style LoRA 0.8); control layer = line art @0.6
  3. krita_ai: regions {body: "...", lantern: "..."}; generate flats; apply to layer "gen/flats"
  4. krita_ai: shading pass (strength 0.45) → "gen/shade"; rim light → "gen/rim"
  5. krita: run action "name_layers_per_convention"; save .kra; export preview.png
  6. vision: compare preview vs design sheet; list deviations
  7. log: provenance.jsonl append {asset, model, loras, seeds, prompts, strengths, agent, time}
Output: layered .kra + preview + deviation list. Human: repaint pass, approve, mark edit %.
```

Agents never flatten layers, never overwrite human layers (`human/*` is read-only to tools), and
never export to `packs/` — only the approval script does.

## 7. Hardware and runtime

| Budget | GPU | What it enables |
| --- | --- | --- |
| Value | RTX 5070 Ti 16 GB ($749 MSRP) | All SDXL/Illustrious/Anima work, control stacks, Qwen-Edit Q4; LoRA training at 512–768 px with gradient checkpointing |
| Balanced | used RTX 3090/4090 24 GB | Comfortable SDXL LoRA training; Qwen-Edit fp8 |
| Comfortable | RTX 5090 32 GB ($1,999 MSRP) | Flux/Qwen fp16, multi-ControlNet batches, LoRA training without compromises, video models for VFX experiments |
| Alternative | Cloud GPU by the hour for training only | Keep inference local for latency and privacy |

Also: 64 GB RAM, fast NVMe (models are 6–20 GB each), Linux or Windows (ComfyUI prefers CUDA;
ROCm is partial). A pen tablet (see [06](06-art-learning-roadmap.md)).

## 8. Provenance, disclosure and law

- **Provenance log** (`art/provenance.jsonl`): per asset — human source files, models and LoRAs
  with hashes, prompts, seeds, control inputs, agent recipe id, human-edit estimate, approver,
  date. This single file produces: the Steam content-survey paragraph, DLsite's "partial AI
  use" declaration, the artbook's process pages, and evidence of human authorship for copyright
  registration.
- **Steam** (Jan 2026 update): efficiency tooling (coding assistants etc.) need not be disclosed;
  AI-generated content that ships and is consumed by players (art, audio, text, localisation,
  store assets) must be described. Pre-generated content is reviewed like any other content; no
  live generation (and live-generated AO sexual content is prohibited outright). Draft statement:
  "Character designs, line art, key illustrations and final paint passes are hand-made by our
  artist. Diffusion models running locally were used, under the artist's direction and on the
  artist's drawings, for rendering assistance, variant generation and background plates; all such
  assets were manually edited and approved. No content is generated at runtime."
- **US Copyright Office (Part 2, Jan 29 2025)**: outputs are protectable only where a human
  determined sufficient expressive elements — human-authored elements perceptible in the output,
  creative selection/arrangement, or modifications. Prompts alone do not suffice. The layered
  workflow above is designed to meet this; register key art and the game as a whole.
- **EU AI Act Art. 50** (from 2 Aug 2026; marking obligations for existing systems deferred to
  2 Dec 2026, watermark interoperability to Feb 2027): providers of generative systems must mark
  outputs machine-readably; deployers must label deepfakes. For a game studio using local tools
  the practical step is to embed C2PA/IPTC "AI-assisted" metadata in exported marketing images
  and keep the provenance log; artistic works have a lighter labelling duty than deepfakes.
- **Model licences**: Illustrious/NoobAI (OpenRAIL-M: commercial OK, use restrictions),
  Anima (check CircleStone's licence at adoption), Neta Lumina/Qwen (Apache-2.0), Flux Kontext
  dev (non-commercial without licence — avoid for shipped assets unless licensed). Record the
  licence per model in the provenance log. Do not train LoRAs on other artists' work.
- **Training data for your LoRA**: your own paintings only. This also makes the style yours.

## 9. Learning value

Every rung is designed to teach. Rung 0 critiques are a free tutor; rung 1 forces you to supply
good line art and composition because the model amplifies whatever structure you give it; rung 2
reveals which parts of a design are load-bearing (the parts that break when varied); rung 3 makes
you write recipes, i.e. articulate your own process. The roadmap in
[06](06-art-learning-roadmap.md) sequences this against fundamentals.
