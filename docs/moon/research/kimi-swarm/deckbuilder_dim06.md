# Dimension 06 — AI-Augmented, Artist-in-the-Loop Art Production for Anime-Style Game Assets

**Mission:** Move beyond one-shot prompt-to-image ("slot machine") generation toward cooperative workflows where human artists and LLM agents co-produce assets via MCP servers (Krita, Blender, ComfyUI, Photoshop) plus control-guided diffusion. Research date: October 2026. Based on 24 independent English web searches.

---

## 1. MCP Servers for Art Tools — What Exists and Works TODAY

### E-01 — blender-mcp exists and works, but is a community project with real limits
- **Claim:** The best-known Blender MCP implementation is `ahujasid/mcp-for-blender` (formerly blender-mcp), an open-source Blender add-on + MCP server that lets Claude and other MCP clients create/modify 3D scenes, with Poly Haven asset integration.
- **Source:** GitHub — ahujasid/mcp-for-blender
- **URL:** https://github.com/ahujasid/mcp-for-blender
- **Date:** repo page viewed ~2025-05-13; still maintained 2026
- **Excerpt:** "Community plugin to control Blender 3D with any LLM of your choice. Not affiliated with the official Blender Foundation. … **Warning:** The `execute_blender_code` tool allows running arbitrary Python code in Blender, which can be powerful but potentially dangerous. Use with caution in production environments. **ALWAYS save your work before using it.** … Complex operations might need to be broken down into smaller steps." [^1^]
- **Context:** It communicates over a simple JSON protocol on TCP sockets. Notably the project was renamed to "mcp-for-blender" and explicitly disclaims Blender Foundation affiliation.
- **Confidence:** High (primary source).

### E-02 — blender-mcp architectural limitations: round-trips, timeouts, brittle node graphs, no rigging
- **Claim:** Bridge-architecture limits are structural: the model only sees what the protocol exposes; long operation chains are slow/token-expensive; heavy operations exceed tool-call timeouts; generated Geometry Nodes/shader graphs are brittle across Blender versions; rigging and weight painting are "not realistically drivable."
- **Source:** Mixar — "Blender MCP: Setup, Limits and the Alternative"
- **URL:** https://www.mixar.app/blender-agent/blender-mcp-guide
- **Date:** 2026-07-15
- **Excerpt:** "the model only sees what the protocol exposes, every operation is a round trip so long passes get slow and expensive, heavy operations can exceed tool-call timeouts, and generated Geometry Nodes or shader graphs are brittle across Blender versions. Rigging and weight painting are not realistically drivable through it." [^2^]
- **Context:** Mixar sells an alternative (agent embedded in-editor), so it has incentive to emphasize weaknesses — but the listed failure modes match the ahujasid README warnings.
- **Confidence:** Medium-High (vendor source, corroborated).

### E-03 — Multiple Krita MCP servers exist (2026), with meaningfully different designs
- **Claim:** At least three Krita MCP bridges exist in 2026:
  (a) `cyyprezz/krita-codex-mcp` — Windows-first, authenticated loopback bridge, native brush/preset-backed painting via Krita's API, capability-based runtime compatibility check, Unity-oriented asset export.
  (b) `nanayax3/krita-mcp` — FastMCP server + Krita plugin (HTTP localhost:5678), direct pixel-manipulation painting (not the native brush engine), cross-platform, MIT.
  (c) `zfd0/krita-canvas-mcp` — wraps Krita LibKis API plus a closed-loop painting agent (VLM predicts strokes against a target image).
- **Sources/URLs/Dates:**
  - https://github.com/cyyprezz/krita-codex-mcp (2026-07-16): "A Windows-first local MCP server that lets Codex inspect and control Krita through a small, authenticated bridge… exposes a small set of cohesive tools" including `krita_state`, `krita_preview`, `krita_canvas`, `krita_edit`, `krita_layers`, `krita_paint_path` ("Pressure-aware line segments through Krita's native `Node.paintLine` API"), `krita_asset` ("Export layer PNGs plus Unity-oriented animation, tileset and named-region packages"). [^3^]
  - https://github.com/nanayax3/krita-mcp (2026-02-26): "This bridge allows Claude (or any MCP client) to create canvases, paint strokes, draw shapes, export images, and more — all inside a running Krita instance. … The plugin paints using **direct pixel manipulation** (not Krita's native brush engine for strokes)." [^4^]
  - https://glama.ai/mcp/servers/zfd0/krita-canvas-mcp (2026-02-22): closed-loop agent "predicts actions stroke-by-stroke based on the target image and canvas snapshot" via Krita LibKis API. [^5^]
- **Context:** This is direct evidence that an artist's Krita canvas can today be an MCP-controllable surface: an LLM agent can read layer trees (with UUIDs), paint strokes with the active preset, manipulate selections, and export game-ready PNG/tileset packages — while the human sees everything live on canvas and can undo.
- **Confidence:** High (primary repos). Caveat: krita-codex-mcp is Windows-first; nanayax3 trades native brush fidelity for reliability.

### E-04 — Aseprite and GIMP MCP servers exist; Photoshop has both community and official Adobe MCP
- **Claim:**
  - `dizzd/aseprite_mcp` (Rust) bridges AI assistants with Aseprite for pixel-art sprites/animations via natural language; needs Aseprite installed locally. [^6^]
  - Community GIMP MCP servers bridge GIMP 3.0 with natural-language editing through Claude Desktop ("create a new canvas, create new layers, add shapes… iterative workflows"). [^7^]
  - Photoshop: community `mikechambers/adb-mcp` (proof-of-concept, UXP plugin + proxy, Photoshop/Premiere/InDesign; "not supported by, nor endorsed by Adobe"); newer `loonghao/dcc-mcp-photoshop` provides a typed MCP Streamable HTTP backend via a Rust broker. [^8^][^9^]
  - Adobe shipped an **official** MCP server "Adobe for creativity" (GA April 2026) at `adobe-creativity.adobe.io/mcp`, bundling 50+ tools across Photoshop, Illustrator, Firefly, Express, Premiere, Lightroom, InDesign, Stock. [^10^]
- **URLs/Dates:** lobehub.com/mcp/dizzd-aseprite_mcp (2026-02-25) [^6^]; glama.ai/mcp/servers/integrations/gimp (2026-10-04) + makeuseof.com (2026-08-28) [^7^]; mikechambers.com blog (2025-06-06) [^8^]; github.com/loonghao/dcc-mcp-photoshop [^9^]; innfactory.ai Adobe integration page (2026-08-22) [^10^].
- **Context:** The MCP-for-art-tools ecosystem is broad but uneven: Krita/Blender/GIMP/Aseprite rely on community bridges; only Adobe has vendor-official MCP (2026).
- **Confidence:** High for existence; Medium for production-readiness of community servers (most are individually maintained).

### E-05 — ComfyUI is the most mature agent-controllable diffusion backend, via both HTTP API and many MCP servers
- **Claim:** ComfyUI exposes a JSON "API prompt" workflow format (node-id → {class_type, inputs}) over HTTP/websocket, and multiple MCP servers wrap it: `hernantech/comfymcp` (agent builds workflows node-by-node: discovers nodes, wires connections, validates, queues, monitors), `dseditor/Comfy-MCP` (ComfyUI node integration), `artokun/comfyui-mcp` (108 MCP tools, 22 bundled skills, Agent Panel turning ComfyUI itself into an agent surface), plus hosted options (Comfy Cloud MCP, Wireflow). A 2026 comparison splits the landscape into local-install servers, cloud API layers, and registries.
- **Sources/URLs/Dates:**
  - https://github.com/hernantech/comfymcp (2026-01-03): "Claude handles all the complexity—discovering nodes, building connections, validating the workflow, and monitoring execution." [^11^]
  - https://mcp.film/mcps/comfyui-artokun/ (2026-06-11): "Drive ComfyUI as a live image, video, audio, and workflow workbench from Claude or ChatGPT… The newer Agent Panel turns ComfyUI itself into an agent surface." [^12^]
  - https://www.wireflow.ai/blog/best-comfyui-mcp-tools-in-2026 (2026-08-03): "It is a small service that exposes ComfyUI capabilities as Model Context Protocol tools, so an AI agent can list workflows, set parameters, run a graph, and read the output image without a human clicking through the canvas." [^13^]
  - https://glama.ai/mcp/servers/SwayamJoshi87/comfyui-mcp/tools/create_workflow (2026-09-30): template-based workflow creation including `txt2img, img2img, upscale, inpaint, controlnet, ip_adapter, …` [^14^]
- **Context:** This is the key integration backbone for an MCP-driven art pipeline: an LLM agent can parametrize and execute curated ControlNet/IP-Adapter/LoRA workflows and return images, without the artist leaving Krita/Blender.
- **Confidence:** High.

---

## 2. krita-ai-diffusion (Acly) — Artist-in-Control Generative Plugin

### E-06 — Feature set: inpaint, outpaint, generate, refine, live painting, control layers, upscaling
- **Claim:** The plugin supports: Inpaint (selection-based content replace/remove with text prompts), Outpaint (canvas extension), Generate (SD1.5/SDXL txt2img/img2img), Refine (strength-slider img2img, including painting a crude approximation and refining it), **Live Painting** (AI interprets the canvas in real time), **Control** (guide with sketches/line art, depth/normal maps from images or 3D scenes, pose transfer from snapshots, segmentation maps), resolution-aware scaling, and tiled upscaling to 4K/8K+.
- **Source:** kritaaidiffusion.com (official site)
- **URL:** https://kritaaidiffusion.com/
- **Date:** accessed 2026-10
- **Excerpt:** "**Refine**: Use the strength slider to refine existing image content instead of replacing it entirely. This also works great for adding new things to an image by painting a (crude) approximation and refining at high strength! … **Live Painting**: Let AI interpret your canvas in real time for immediate feedback. … **Control**: Guide image creation directly with sketches or line art. Use depth or normal maps from existing images or 3D scenes. Transfer character pose from snapshots. Control composition with segmentation maps." [^15^]
- **Context:** This is the canonical "artist-in-the-loop" design: the AI operates *on the artist's canvas*, and the artist's own strokes are the primary control signal.
- **Confidence:** High (primary source).

### E-07 — Regional prompts: per-layer text conditioning linked to Krita layers/groups
- **Claim:** Since plugin v1.18.0, "Regions" link text prompts to paint layers or layer groups; coverage = layer opacity; generation produces new layers per region group (non-destructive); a "Root" prompt describes overall composition; Live mode generates only the active region (fast, incremental painting); Refine-region mode uses active-layer coverage as a mask. Regions are explicitly *not* a composition tool — sketch/line/depth control layers should handle composition.
- **Source:** Krita AI Handbook (docs.interstice.cloud/regions) + official YouTube "Regions - Linking Prompts to Paint Layers"
- **URL:** https://docs.interstice.cloud/regions/
- **Date:** accessed 2026-10 (feature added in v1.18.0, ~mid-2024)
- **Excerpt:** "Regions are _not_ a tool for composition. This is a frequent misunderstanding. They constrain text prompts to specified areas… consider using a compositional tool like sketch, lines or depth Control layers. … In live mode… Only the currently active region/layer is generated, along with some padding area around it for context… It allows to successively paint regions with immediate feedback." [^16^]
- **Context:** Exactly the mechanism needed for card art with separately-conditioned character/background/effects regions.
- **Confidence:** High.

### E-08 — Practitioner friction: regional prompts and layer-collapsing UX are not yet seamless
- **Claim:** Real users report regional prompts "never worked for me" without extensive tweaking, and layer merge/collapse behavior in generated results can be confusing ("destructive layers = 1 group mess where 'undo' does nothing"). Successful users converge on SD1.5 models + Line Art/Scribble control using their *own* drawing as the control image.
- **Source:** GitHub Discussion #1823, Acly/krita-ai-diffusion
- **URL:** https://github.com/Acly/krita-ai-diffusion/discussions/1823
- **Date:** 2025-06-12
- **Excerpt:** "Via trial and error I found a pretty optional [optimal] environment with several 1.5 models and specific settings to quickly get what I want while using Line Art and sometimes Scribble (using the original drawing, not some generated controlnet picture that blends 100% in), but regional prompts never worked for me." [^17^]
- **Context:** Calibration caveat: the plugin is the best-in-class HITL tool but requires per-artist tuning; not plug-and-play.
- **Confidence:** High (primary user testimony; single data point, so Medium for generality).

---

## 3. Control-Guided Generation

### E-09 — ControlNet Lineart/Anime-Lineart directly supports sketch-to-image and lineart colorization
- **Claim:** ControlNet 1.1 Lineart (`control_v11p_sd15_lineart`) and Anime Lineart (`control_v11p_sd15s2_lineart_anime`) enable: generating finished images faithful to user-drawn line art; colorizing lineart in multiple anime rendering styles ("anime-style coloring, galge-style coloring, thick coloring"); texture transfer; illustration↔photo conversion. Preprocessors: lineart_coarse / realistic / standard / lineart_anime / lineart_anime_denoise.
- **Source:** kindanai.com ControlNet 1.1 Lineart guide; openlaboratory.com model page
- **URLs:** https://kindanai.com/en/controlnet-lineart-anime-lineart/ (2023-10-17); https://openlaboratory.com/models/control-sd15-lineart/
- **Excerpt:** "ControlNet Anime Lineart enables the coloring of lineart, including anime-style coloring, galge-style coloring, and thick coloring. By switching models, it allows for greater flexibility in the coloring process." [^18^] "The principal application of ControlNet SD 1.5 Line Art is the generation of images that precisely adhere to the compositional constraints set by line drawings… user-provided or algorithmically extracted line art serves as a blueprint or guide for generating illustrations, concept art, or visualizations." [^19^]
- **Context:** The style2paints lineage (lllyasviel's sketch colorization research) matured into ControlNet lineart models; this is the production-standard sketch→color path in 2026 (SD1.5/SDXL/Flux variants).
- **Confidence:** High.

### E-10 — IP-Adapter (+FaceID) is the standard reference-based character-consistency tool; LoRA for durable consistency
- **Claim:** Consistent-character workflows combine a base image, ControlNet (e.g., Canny/OpenPose for structure/pose) and IP-Adapter FaceID Plus v2 to copy a face from a reference across angles; ComfyUI modular workflows (segmented prompts, conditioning concat, staged face→body→outfit construction) are documented. For durable, reusable identity, practitioners train a character LoRA (10–30 captioned images, Kohya sd-scripts, ~12GB VRAM for SDXL, rank 32–64, 1–3h on a 24GB card) — including on one's *own* art, which sidesteps training-data ethics issues.
- **Sources/URLs/Dates:**
  - https://stable-diffusion-art.com/consistent-character-view-angle/ (2024-08-25): "We will use IP-adapter Face ID Plus v2 to copy the face… it can accurately transfer the face to different viewing angles." [^20^]
  - https://learn.runcomfy.com/create-consistent-characters-with-ipadapter (2024-01-21): face-first reference, pose control network, outfit iteration. [^21^]
  - https://localaimaster.com/blog/image-lora-training-local-guide (2026-06-20): "You only need 10-30 captioned images… a character LoRA trains on as few as 10 good images… SDXL LoRA needs about 12 GB of VRAM minimum (16 GB comfortable)." [^22^]
  - https://www.qwe.edu.pl/tutorial/stable-diffusion-lora-training-beginners-guide/ (2026-05-21): Kohya_ss local vs cloud tradeoffs. [^23^]
- **Context:** IP-Adapter = fast, session-level consistency; LoRA = asset-level consistency across the whole production. For an original IP, training LoRAs on the studio's own approved art is both the best consistency lever and the cleanest legal/ethical posture.
- **Confidence:** High.

### E-11 — LayerDiffuse: native transparent + multi-layer generation from any SD1.5/SDXL checkpoint (incl. anime)
- **Claim:** LayerDiffuse (Lvmin Zhang et al., arXiv 2402.17113) encodes alpha into the latent manifold ("latent transparency"), letting pretrained diffusion models generate transparent single images or coherent foreground/background layer pairs (FG→BG, BG→FG, joint generation), implemented for SD WebUI Forge and ComfyUI; user study: 97% preferred native transparency over generate-then-matting; trained with a human-in-the-loop data collection scheme; demonstrated with anime checkpoints (animaPencilXL).
- **Source:** arXiv:2402.17113; GitHub lllyasviel/sd-forge-layerdiffuse
- **URLs:** https://arxiv.org/abs/2402.17113 (2024-02-27); https://github.com/lllyasviel/sd-forge-layerdiffuse
- **Excerpt:** "any latent diffusion model can be converted into a transparent image generator by finetuning it with the adjusted latent space… applications like foreground/background-conditioned layer generation, joint layer generation… A user study finds that in most cases (97%) users prefer our natively generated transparent content over previous ad-hoc solutions." [^24^]
- **Context:** Directly relevant to game assets: character sprites with alpha, and layer-separated FG/BG for parallax or card frames. Limitation: SD1.5/SDXL-era tech; Flux-era successors exist (see E-12).
- **Confidence:** High.

### E-12 — PSD/layered output: OmniPSD (2025-26) and RunDiffusion Image-to-Layers
- **Claim:** OmniPSD (Show Lab NUS + Lovart AI, arXiv 2512.09247, CVPR 2026 workshop) is a Flux-based diffusion-transformer framework for **text-to-PSD generation** (layered PSD with background/foreground/text in one pass via 2×2 RGBA grid) and **image-to-PSD decomposition** (iterative extract→erase with Flux-Kontext LoRAs + RGBA-VAE), producing editable PSDs with alpha. Commercially, RunDiffusion ships an "Image-to-Layers" workflow exporting layered PSD files via auto-segmentation (Oct 2025).
- **Sources/URLs/Dates:** https://arxiv.org/html/2512.09247v1 (2025-12-10) [^25^]; https://github.com/showlab/OmniPSD [^26^]; https://www.rundiffusion.com/introducing-image-to-layers-a-rundiffusion-exclusive-workflow-with-psd-export (2025-10-31) [^27^].
- **Excerpt (OmniPSD):** "Given a textual description, OmniPSD generates a layered PSD representation directly from text… Each generated layer is then decoded by the shared RGBA-VAE to recover transparency and alpha information, producing semantically coherent, editable, and compositional layers." [^25^]
- **Context:** Bridges the last gap between flat AI output and professional layered game-art files. Anime-character-specific decomposition is not the focus (poster/design domain), but the technique generalizes.
- **Confidence:** High for existence; Medium for fitness to anime game sprites today.

### E-13 — PaintsUndo: simulating the human drawing process (lineart→color keyframes)
- **Claim:** Paints-UNDO (lllyasviel, July 2024) generates plausible digital-painting process sequences (sketch→color→shade) from a single image, and can interpolate from an external human sketch toward a finished image ("given a sketch and a finished image, generate intermediate frames"; "insert a lineart and color directly on top of it").
- **Sources:** AICU translation of official README; GitHub lllyasviel/Paints-UNDO; zhihu writeups.
- **URLs:** https://corp.aicu.ai/en/paints-undo20240709 (2024-09-05); https://github.com/lllyasviel/Paints-UNDO [^28^]
- **Context:** Niche but philosophically on-mission: a model trained on *human painting behavior* rather than final images — a foundation for stroke-level co-production and provenance demonstrations (process videos as evidence of human authorship).
- **Confidence:** High for existence; Medium-Low for production utility (research-grade, 10–12.5GB VRAM, slow).

---

## 4. Anime-Specific Models: 2025–2026 State of the Art & Licensing

### E-14 — The 2026 anime stack: Illustrious lineage dominates; Animagine 4.0 is the clean-license option; Pony retains deepest LoRA library
- **Claim:** Lineage map (primary-source-corroborated):
  - **Animagine XL 4.0** (Cagliostro Research Lab, Jan 2025): retrained from SDXL 1.0 on 8.4M anime images (cutoff 2025-01-07), license **CreativeML Open RAIL++-M** — commercial use permitted. [^29^]
  - **Illustrious XL** (OnomaAI): v0.1 (2024-09) → v1.0/1.1 (2025-03) → v2.0 (2025-04); Fair AI Public License 1.0-SD — generated images usable commercially, but the model itself may not be monetized as a service; reproduces named characters/artist styles via tags without LoRA. [^30^]
  - **NoobAI XL** (Laxhar Lab): Illustrious fine-tune on Danbooru (~13M images incl. e621), Epsilon + V-Pred variants; FAIPL-1.0-SD with a **commercial prohibition** on the model/derivatives — the "licence trap" for commercial pipelines. [^31^]
  - **Pony Diffusion V6 XL**: modified FAIPL-1.0-SD banning monetized inference hosting without written permission; still the largest LoRA ecosystem; requires CLIP skip 2 and score-tag boilerplate. [^32^]
  - 2026 newcomers: **Anima** (Civitai July 2026, ~2.9B params, CircleStone Labs Non-Commercial license with explicit carve-out: "The non-commercial restriction applies only to the Model, and not to Outputs"); WAI-illustrious-SDXL as community daily driver. [^33^]
- **URLs/Dates:** prompthero.com/ai-models/animagine-xl-4-0-download (model card) [^29^]; note.com/kazuya_bros model comparison (2025-05-19) [^30^]; localaimaster.com/blog/best-local-anime-image-model (2026-09-27): "NoobAI XL 1.1 — fair-ai-public-license-1.0-sd. Carries a **commercial prohibition** and an **open-source-derivative requirement**." [^31^]; offlinecreator.com Pony license breakdown (2026-09-06): "You are not permitted to run inference of this model on websites or applications allowing any form of monetization… This applies to any derivative models or model merges." [^32^]; localaimaster + checkthat.ai (2026-07-16) for Anima [^33^].
- **Context:** For a commercial anime-styled deckbuilder: base model choice is a licensing decision first and a quality decision second. Animagine XL 4.0 (Open RAIL++-M) or Illustrious (FAIPL, images OK) are viable bases; merges inherit the *most restrictive* parent license — audit every checkpoint's actual license file.
- **Confidence:** High for license texts (quoted from cards); Medium for "best model" rankings (SEO-content sources).

### E-15 — Training your own LoRA on your own art is cheap, mature, and legally cleanest
- **Claim:** Kohya sd-scripts is the standard trainer (FluxGym/bmaltais GUI/ComfyUI-FluxTrainer wrap it); SDXL LoRA needs ~12GB VRAM min; 10–30 captioned images suffice; ~1e-4 LR; rank 32–64 (SDXL); 1–3h on 24GB. Result is a portable .safetensors usable in Krita-AI-Diffusion, ComfyUI, Forge.
- **Source:** localaimaster.com LoRA guide (2026-06-20)
- **URL:** https://localaimaster.com/blog/image-lora-training-local-guide
- **Excerpt:** "Kohya's sd-scripts is the standard image-LoRA trainer… 10-30 captioned images is enough. Quality and variety beat quantity." [^22^]
- **Context:** A style LoRA trained exclusively on the studio's own contracted artwork solves character consistency AND eliminates third-party training-data provenance risk for the studio-specific layer (base model risk remains).
- **Confidence:** High.

---

## 5. Human-in-the-Loop Production Workflows & Productivity Evidence

### E-16 — Documented studio practice: "generate closer, not more"; img2img over sketches; artists finish by overpaint
- **Claim:** A 2025 game-art pipeline practitioner guide prescribes: style locks (codified brushwork/values/palette per biome) before prompts; image-to-image over text-only ("Run sketches/grayboxes through guided masks to preserve silhouette, perspective, and focal points"); seed discipline and version branching; low-fidelity blocking first; "Artists overpaint/photobash/paint back to final."
- **Source:** ixiegaming.com — "Expanding Creativity with AI: The Future of Game Art Pipelines"
- **URL:** https://www.ixiegaming.com/expanding-creativity-with-ai/
- **Date:** 2025-09-10
- **Excerpt:** "**Image-to-image over text-only.** Run sketches/grayboxes through guided masks to preserve silhouette, perspective, and focal points. … **Low-fidelity first.** Block values/shapes; raise fidelity only for shortlisted routes. Artists overpaint/photobash/paint back to final." [^34^]
- **Context:** Matches the academic finding (below) that professionals integrate AI into *selected stages* rather than end-to-end replacement.
- **Confidence:** Medium-High (practitioner blog, single source).

### E-17 — Academic literature: professionals adopt AI stage-wise; gains in speed but homogenization risk
- **Claim:** A 2025–26 review of generative-AI impact on professional artists finds commercial illustrators/designers/animation professionals "increasingly utilize AI to generate concept sketches, develop reference materials, explore colour palettes, and automate repetitive production tasks"; AI-assisted animation "significantly reduces production time and lowers operational costs, enabling smaller studios and independent creators" (Chakraborty 2024); but scholars caution about cultural homogenization, flooding of markets, and AI output lacking "artistic intention, emotional nuance, and contextual understanding."
- **Source:** IJSSRR journal — "Impact of Generative AI on Freelance and Professional Artists"
- **URL:** https://ijssrr.com/journal/article/download/3536/2472/
- **Date:** 2025–2026 (cites Tsao et al. 2025)
- **Excerpt:** "professional artists often demonstrate greater willingness to integrate AI into selected stages of their creative process rather than viewing it solely as a replacement technology." [^35^]
- **Confidence:** Medium-High (peer-reviewed venue, but a narrative review rather than a controlled productivity experiment; no rigorous quantified time-savings study for game concept art was found — a genuine evidence gap).

### E-18 — Ethical HITL case study: hand-traced AI outputs + opt-in training data + transparency = market success
- **Claim:** A documented indie visual-novel case ("Starlight Café," Tokyo) recovered from an AI-backlash crisis by: partnering with a 12-illustrator collective licensing work via opt-in portal; adopting opt-in-only training packs; implementing a HITL workflow where "every AI output was hand-traced in Clip Studio Paint by a contracted illustrator, then composited with custom lighting and texture overlays"; and publishing an ethics manifesto with prompt logs and revision histories — selling 14,000 copies in month one (3× projection) with 92% positive reviews.
- **Source:** alibaba.com product-insights article
- **URL:** https://www.alibaba.com/product-insights/how-to-ethically-source-ai-generated-anime-character-assets-for-indie-games.html
- **Date:** 2026-02-28
- **Excerpt:** "Players don't hate AI. They hate being lied to. When we showed our receipts, they became collaborators." [^36^]
- **Confidence:** Medium (commercial content-marketing venue; case study unverifiable independently, but consistent with known community dynamics — treat as illustrative, not definitive).

---

## 6. Legal & Platform Constraints

### E-19 — Steam: January 2026 policy rewrite — disclosure for player-consumed AI content; dev tools exempt; live-gen needs guardrails
- **Claim:** Valve's January 2026 Steam AI disclosure update: disclosure required for AI-generated content players consume (in-game art, audio, narrative, localization, store/community/marketing assets); AI dev tools used for "efficiency gains" (code assistants, ideation) are explicitly exempt; live-generated content requires disclosure + described guardrails + a new Steam Overlay player-report button for illegal AI content; non-compliance risks store removal. ~8,000 Steam games disclosed AI use in H1 2025 (8× all of 2024); 20–26.5% of June 2026 Next Fest demos carried disclosures. Enforcement remains self-report with no automated detection; one analysis found disclosing games average 53% fewer reviews (stigma effect).
- **Sources/URLs/Dates:**
  - https://tech-insider.org/steam-ai-disclosure-2026/ (2026-07-28) [^37^]
  - https://www.remio.ai/post/steam-ai-disclosure-policy-updated-efficiency-tools-now-exempt (2026-01-19): "developers are required to detail the 'guardrails' they have in place." [^38^]
  - https://tbreak.com/steam-ai-disclosure-policy-update-developers/ (2026-07-06): table — pre-generated assets: disclose; live-generated: disclose + safeguards; background tools: no disclosure. [^39^]
  - https://www.llamagriffin.com/Data/SteamNextFestJune2026/part-2.html: "voluntary, unenforced, and buried at the bottom of the store page." [^40^]
  - https://legalmoveslawfirm.com/steam-ai-policy/ (2026-03-05): "No bright-line rule exists for heavily human-edited AI content… If substantial AI-generated material remains recognizable in the final product, disclose… Keep the original AI output, your revision history, and the final version." [^41^]
  - https://sinfulshadows.com/news/... (2026-06-22): 53%-fewer-reviews stigma statistic. [^42^]
- **Context:** For this project: AI-assisted, human-overpainted card art that ships in-game is disclosable in the conservative reading; there is no published human-edit threshold, so document the editorial process and disclose. Also note adjacent regulations: South Korea AI game labeling law (March 2026) and EU AI Act full enforcement 2026-08-02.
- **Confidence:** High on policy content (multiply corroborated); Medium on the 53% stigma figure (single analyst).

### E-20 — US Copyright Office: human authorship required; prompts alone insufficient; human modification/arrangement protectable; Thaler settled
- **Claim:** The settled 2026 position: (1) Purely AI-generated output is uncopyrightable (public domain — competitors can copy it). (2) Prompts alone, however detailed, do not confer authorship ("more like instructions to a commissioned artist"). (3) AI-*assisted* works are protectable to the extent of documented human creative contribution — selection, arrangement, modification, overpainting. (4) Registration requires disclosing and disclaiming non-de-minimis AI content (March 2023 guidance, 88 Fed. Reg. 16190). (5) First AI-assisted image registration granted Jan 30, 2025 ("A Single Piece of American Cheese"). (6) Thaler v. Perlmutter: D.C. Cir. affirmed March 2025; **Supreme Court denied certiorari March 2, 2026** — human-authorship requirement is settled law. (7) Part 3 report (May 2025) covers training-data fair use, still litigated (Andersen, Bartz, Kadrey).
- **Sources/URLs/Dates:**
  - https://www.shumaker.com/insight/copyright-protection-for-ai-created-works… (2026-07-27): "given current technology, 'prompts alone do not provide sufficient human control to make users of an AI system the authors of the output.'" [^43^]
  - https://www.fastcopyrightfiling.com/articles/copyright-registration-for-ai-assisted-works (2026-09-30): "On March 2, 2026 the Supreme Court declined to hear Thaler v. Perlmutter, leaving the human-authorship rule in place." [^44^]
  - https://drodio.com/the-slide-rule-moment… (2026-01-10): first AI-assisted registration Jan 30, 2025. [^45^]
  - https://nolanlabs.io/blog/can-you-use-ai-in-a-film (2026-10-01): "a film that includes AI-generated special effects or background artwork is copyrightable… an artist marks the region, chooses between versions and finishes the comp. That selection and finishing is the human authorship." [^46^]
  - https://skill.re/learn/ai-governance-l2/… (2026-06-10): "The defensive move is to ensure every commercial-value AI output carries documented human creative contribution sufficient to qualify the work as AI-assisted rather than AI-only." [^47^]
- **Context:** This is the strongest legal argument FOR the artist-in-the-loop pipeline: substantial human sketching, selection, and overpainting is precisely what converts uncopyrightable AI output into protectable AI-assisted work. Documentation (layered files, revision history, prompt logs) is the evidence.
- **Confidence:** High.

### E-21 — Japanese artist community backlash: structural, sustained, and design-relevant
- **Claim:** Key documented events: (a) Nov 2022 — NovelAI/Mimic backlash among anime/manga artists; Pixiv added AI-filtering tags; a Japanese artist had to post software layer screenshots to disprove AI-use accusations; major VTuber agencies banned AI fan art. Japan's 2018 copyright amendment permits ML scraping without permission, limiting legal recourse and intensifying community norms-based enforcement. (b) May 2023 — Pixiv ToS revision: prohibited repeatedly posting works imitating a specific creator's style; addressing unauthorized scraping for training. (c) March 2025 — GPT-4o "Ghiblification" viral trend; Miyazaki's "insult to life itself" stance recirculated; (d) 2025 — X/Twitter ToS allowing AI scraping triggered a Japanese illustrator exodus to Misskey/Pixiv; (e) Jan 2026 — new human-only platform TEGAKI launched with AI completely banned and process-verification approvals (itself ironically built with AI).
- **Sources/URLs/Dates:**
  - https://www.niemanlab.org/2022/11/ai-generated-art-sparks-furious-backlash-from-japans-anime-community/ (2022-11): "'I do think that a lot of Japanese people would consider [anime] art a kind of export… Finding the capabilities of the [NovelAI] model… it can be scary.'" [^48^]
  - https://automaton-media.com/en/nongaming-news/20230511-18820/ (2023-05-11): "they will prohibit acts such as repeatedly posting works which are generated in the style of a particular creator." [^49^]
  - https://www.financialexpress.com/trending/studio-ghibli… (2025-03-30): Miyazaki "insult to life itself." [^50^]
  - https://medium.com/@unsignedint/how-x-became-embedded-in-japans-digital-and-social-fabric (2025-04-01): illustrator exodus over AI scraping ToS. [^51^]
  - https://80.lv/articles/pixiv-without-ai-slop… (2026-01-16): TEGAKI launch. [^52^]
- **Context:** For an anime-styled commercial product: (1) never train on or mimic a named living artist's style; (2) prefer models/LoRAs trained on own or opt-in data; (3) expect AI-accusation culture — retain process evidence (Krita .kra files, timelapses, PaintsUndo-style process videos); (4) anticipate that visible AI disclosure carries a measurable market stigma among anime-core audiences.
- **Confidence:** High for events (primary/reputable coverage); Medium for strategic inferences.

---

## Synthesis — Staged Artist-in-the-Loop Pipeline with MCP Integration Points

**Design principles (evidence-backed):** the AI pass must operate *on the artist's own lines* (E-06, E-16); every AI output gets human overpaint (E-16, E-18, E-20); process documentation is both a copyright asset (E-20) and a community-trust asset (E-21, E-18); model choice is a licensing decision (E-14); Steam disclosure for shipped player-facing AI-assisted art is the conservative, honest posture (E-19).

### Stage 0 — Setup & governance
- Base model: **Animagine XL 4.0** (Open RAIL++-M, commercial-safe) or **Illustrious XL v1.x** (FAIPL — outputs commercially usable; no monetized hosting) (E-14). Audit the license file of every checkpoint/merge (E-14).
- Train a **studio style LoRA + per-character LoRAs** on the studio's own contracted art via Kohya sd-scripts (10–30 images per LoRA; rank 32–64; SDXL, ~12GB VRAM) (E-15). This is the primary consistency and provenance instrument.
- Tooling: Krita + krita-ai-diffusion (Acly) with local ComfyUI backend; Blender for 3D layout/props; Aseprite if pixel-art elements needed.
- MCP layer: Claude/Codex client connected to (a) **krita-codex-mcp** (or nanayax3/krita-mcp) for canvas control, (b) a **ComfyUI MCP server** (comfymcp / artokun comfyui-mcp) for parametrized workflow execution, (c) **mcp-for-blender** for 3D, (d) filesystem MCP for asset versioning (E-01–E-05).

### Stage 1 — Concept & thumbnails (human-led, AI-assisted ideation)
- Artist sketches thumbnails in Krita. LLM agent via Krita MCP reads the canvas (`krita_state`, `krita_preview`), proposes composition variants in text, and queues **img2img at low denoise** through ComfyUI MCP to explore palettes/moods — never overwriting the artist's layer (new layers per result, as regions do) (E-03, E-05, E-06).
- Guardrail: text-only "slot machine" txt2img is used *only* here, for mood boards, and its output never ships unmodified (E-16, E-20).

### Stage 2 — Human sketch → line art (human-authored structure)
- Artist draws the full sketch and clean line art on dedicated layers. This human-authored structure is the copyright-bearing core (E-20) and the control signal for everything downstream (E-09).
- Agent assist (optional): Blender-MCP blocks out complex props/perspective in 3D; depth/normal renders are exported and used as ControlNet control layers in Krita (E-01, E-06).

### Stage 3 — AI-assisted ink/color pass (control-guided, region-prompted)
- **Live Painting mode** for rapid iteration: artist blocks rough colors, AI refines in real time (E-06).
- **Regions**: link per-layer prompts — character region (with character LoRA), background region, effects region; Root prompt for global cohesion (E-07).
- **Control layers**: the artist's own line art via Lineart/Anime-Lineart ControlNet keeps drawing fidelity; IP-Adapter FaceID keeps the face on-model against the approved character sheet; character LoRA locks identity (E-09, E-10).
- Agent role via MCP: batch-generate variants at fixed seeds ("seed discipline"), organize results into named layer groups, run upscale passes, log prompt/seed/settings metadata to the project repo (E-05, E-16). Artist selects and rejects — selection itself is documented human authorship (E-20).

### Stage 4 — Human polish (the non-negotiable stage)
- Artist overpaints: faces/hands, design-critical details, edge control, color-script adjustments; composites the best AI passes. Every asset receives substantial human modification — this is what makes the final art copyrightable (E-20), stylistically coherent (E-17), and community-defensible (E-21).
- Agent assist: Krita MCP for mechanical work — selections, fill/clear, palette swaps, correction filters, tileset/animation exports (`krita_asset`) (E-03).

### Stage 5 — Game-ready export & provenance
- Export layered sources: keep .kra masters; where useful, use **LayerDiffuse**-style FG/BG separation or **OmniPSD/RunDiffusion Image-to-Layers** to produce layered PSD/RGBA for downstream compositing (E-11, E-12).
- Export runtime assets (PNG atlases, Unity packages) via Krita MCP asset tools (E-03).
- Provenance pack per asset: original sketch, AI-pass layers, final overpaint, prompt/seed log, model+license manifest. Serves copyright registration (E-20), Steam disclosure text (E-19), and community trust (E-18, E-21).

### Compliance checklist
1. Steam AI disclosure text drafted for shipped player-facing assets; no runtime live-generation → no guardrail certification needed (E-19). Prepare for EU AI Act Article 50 marking (Aug 2026) and Korea labeling law (E-19).
2. License manifest: base model license + every LoRA/merge license archived; no NoobAI/FAIPL-restricted checkpoints in commercial hosting (E-14).
3. No named-artist style imitation anywhere in prompts/LoRAs (Pixiv norm; E-21).
4. Copyright registration strategy: claim human-authored elements; disclose AI content in "Material Excluded" (E-20).

### Key risks / open gaps
- Community MCP servers (Krita/Blender/GIMP) are individually maintained; pin versions, keep a manual fallback (E-01–E-04).
- krita-ai-diffusion Regions have a learning curve; budget artist onboarding time (E-08).
- No rigorous quantified productivity study for HITL game-art pipelines was found — gains are documented qualitatively (E-16, E-17); measure internally (time-per-card vs. baseline).
- Steam disclosure carries a measurable stigma penalty (E-19) — mitigate with transparency-forward messaging and visible process evidence (E-18).

---

## Sources

[^1^]: GitHub — ahujasid/mcp-for-blender — https://github.com/ahujasid/mcp-for-blender
[^2^]: Mixar — Blender MCP: Setup, Limits and the Alternative (2026-07-15) — https://www.mixar.app/blender-agent/blender-mcp-guide
[^3^]: GitHub — cyyprezz/krita-codex-mcp (2026-07-16) — https://github.com/cyyprezz/krita-codex-mcp
[^4^]: GitHub — nanayax3/krita-mcp (2026-02-26) — https://github.com/nanayax3/krita-mcp
[^5^]: Glama — Krita Canvas MCP by zfd0 (2026-02-22) — https://glama.ai/mcp/servers/zfd0/krita-canvas-mcp
[^6^]: LobeHub — Aseprite MCP Server (2026-02-25) — https://lobehub.com/mcp/dizzd-aseprite_mcp
[^7^]: Glama — GIMP MCP Servers (2026-10-04) — https://glama.ai/mcp/servers/integrations/gimp ; MakeUseOf (2026-08-28) — https://www.makeuseof.com/mcp-servers-turned-claude-into-desktop-automation-tool-these-apps-prove/
[^8^]: Mike Chambers — adb-mcp (2025-06-06) — https://www.mikechambers.com/blog/post/2025-06-06-exploring-ai-integration-with-adobe-photoshop-indesign-and-premiere-pro/
[^9^]: GitHub — loonghao/dcc-mcp-photoshop — https://github.com/loonghao/dcc-mcp-photoshop
[^10^]: innFactory — Adobe MCP integration (2026-08-22) — https://innfactory.ai/en/services/companygpt/integrations/adobe/
[^11^]: GitHub — hernantech/comfymcp (2026-01-03) — https://github.com/hernantech/comfymcp
[^12^]: mcp.film — ComfyUI MCP by artokun (2026-06-11) — https://mcp.film/mcps/comfyui-artokun/
[^13^]: Wireflow — ComfyUI MCP: 9 Servers and Tools Compared for 2026 (2026-08-03) — https://www.wireflow.ai/blog/best-comfyui-mcp-tools-in-2026
[^14^]: Glama — comfyui-mcp create_workflow tool (2026-09-30) — https://glama.ai/mcp/servers/SwayamJoshi87/comfyui-mcp/tools/create_workflow
[^15^]: Krita AI Diffusion official site — https://kritaaidiffusion.com/
[^16^]: Krita AI Handbook — Regions — https://docs.interstice.cloud/regions/
[^17^]: GitHub Discussion #1823 — Acly/krita-ai-diffusion (2025-06-12) — https://github.com/Acly/krita-ai-diffusion/discussions/1823
[^18^]: kindanai.com — ControlNet 1.1 Lineart/Anime Lineart (2023-10-17) — https://kindanai.com/en/controlnet-lineart-anime-lineart/
[^19^]: Open Laboratory — ControlNet SD1.5 Line Art — https://openlaboratory.com/models/control-sd15-lineart/
[^20^]: Stable Diffusion Art — Consistent character from different angles (2024-08-25) — https://stable-diffusion-art.com/consistent-character-view-angle/
[^21^]: RunComfy Learn — Create Consistent Characters with IPAdapter (2024-01-21) — https://learn.runcomfy.com/create-consistent-characters-with-ipadapter
[^22^]: localaimaster — Train an Image LoRA Locally (2026-06-20) — https://localaimaster.com/blog/image-lora-training-local-guide
[^23^]: qwe.edu.pl — SD LoRA Training Beginner's Guide (2026-05-21) — https://www.qwe.edu.pl/tutorial/stable-diffusion-lora-training-beginners-guide/
[^24^]: Zhang et al. — LayerDiffuse, arXiv:2402.17113 (2024-02-27) — https://arxiv.org/abs/2402.17113 ; https://github.com/lllyasviel/sd-forge-layerdiffuse
[^25^]: Liu/Song et al. — OmniPSD, arXiv:2512.09247 (2025-12-10) — https://arxiv.org/html/2512.09247v1
[^26^]: GitHub — showlab/OmniPSD — https://github.com/showlab/OmniPSD
[^27^]: RunDiffusion — Image-to-Layers with PSD Export (2025-10-31) — https://www.rundiffusion.com/introducing-image-to-layers-a-rundiffusion-exclusive-workflow-with-psd-export
[^28^]: AICU — Paints-Undo release coverage (2024-09-05) — https://corp.aicu.ai/en/paints-undo20240709 ; https://github.com/lllyasviel/Paints-UNDO
[^29^]: Animagine XL 4.0 model card — https://prompthero.com/ai-models/animagine-xl-4-0-download
[^30^]: note.com/kazuya_bros — Animagine vs Illustrious/NoobAI comparison (2025-05-19) — https://note.com/kazuya_bros/n/n84fa6fe9360b?hl=en
[^31^]: localaimaster — Best Local Anime Image Model: Illustrious vs NoobAI (2026-09-27) — https://localaimaster.com/blog/best-local-anime-image-model
[^32^]: offlinecreator — Pony Diffusion V6 XL Download & License (2026-09-06) — https://offlinecreator.com/download/pony-diffusion-v6-xl-download
[^33^]: checkthat.ai — Best Stable Diffusion Models 2026 (2026-07-16) — https://checkthat.ai/answers/what-are-the-best-stable-diffusion-models
[^34^]: ixiegaming — Expanding Creativity with AI: Game Art Pipelines (2025-09-10) — https://www.ixiegaming.com/expanding-creativity-with-ai/
[^35^]: IJSSRR — Impact of Generative AI on Freelance and Professional Artists — https://ijssrr.com/journal/article/download/3536/2472/
[^36^]: Alibaba product-insights — Ethically Sourcing AI Anime Assets (2026-02-28) — https://www.alibaba.com/product-insights/how-to-ethically-source-ai-generated-anime-character-assets-for-indie-games.html
[^37^]: tech-insider.org — Steam AI Disclosure 2026 (2026-07-28) — https://tech-insider.org/steam-ai-disclosure-2026/
[^38^]: remio.ai — Steam AI Disclosure Policy Updated (2026-01-19) — https://www.remio.ai/post/steam-ai-disclosure-policy-updated-efficiency-tools-now-exempt
[^39^]: tbreak — Steam updates AI disclosure policy (2026-07-06) — https://tbreak.com/steam-ai-disclosure-policy-update-developers/
[^40^]: Llama & Griffin — Steam Next Fest June 2026 AI Disclosure Report — https://www.llamagriffin.com/Data/SteamNextFestJune2026/part-2.html
[^41^]: Legal Moves Law Firm — Steam AI Policy (2026-03-05) — https://legalmoveslawfirm.com/steam-ai-policy/
[^42^]: sinfulshadows — AI Capsule Art on Steam (2026-06-22) — https://sinfulshadows.com/news/ai-capsule-art-is-poisoning-steams-storefront-the-scale-the-stigma-and-why-valve-wont-let-you-escape-it
[^43^]: Shumaker — Copyright Protection for AI-Created Works (2026-07-27) — https://www.shumaker.com/insight/copyright-protection-for-ai-created-works-what-your-business-needs-to-know-2/
[^44^]: fastcopyrightfiling — Copyright Registration for AI-Assisted Works (2026-09-30) — https://www.fastcopyrightfiling.com/articles/copyright-registration-for-ai-assisted-works
[^45^]: drodio — The Slide Rule Moment (2026-01-10) — https://drodio.com/the-slide-rule-moment-when-better-tools-threatened-real-work/
[^46^]: Nolan Labs — Can you use AI in a film? (2026-10-01) — https://nolanlabs.io/blog/can-you-use-ai-in-a-film
[^47^]: skill.re — AI Output Copyright / IP Strategy (2026-06-10) — https://skill.re/learn/ai-governance-l2/ai-output-copyright-generated-content-ip-strategy/
[^48^]: Nieman Lab — AI-generated art sparks furious backlash from Japan's anime community (2022-11) — https://www.niemanlab.org/2022/11/ai-generated-art-sparks-furious-backlash-from-japans-anime-community/
[^49^]: Automaton West — pixiv ToS revision on AI misuse (2023-05-11) — https://automaton-media.com/en/nongaming-news/20230511-18820/
[^50^]: Financial Express — Studio Ghibli/ChatGPT trend (2025-03-30) — https://www.financialexpress.com/trending/studio-ghibli-godfather-net-worth-2025-did-chatgpt-affect-hayao-miyazakis-million-dollar-empire/3793063/
[^51^]: Medium — How X Became Embedded in Japan's Digital Fabric (2025-04-01) — https://medium.com/@unsignedint/how-x-became-embedded-in-japans-digital-and-social-fabric-78c410f325d3
[^52^]: 80.lv — TEGAKI human-only platform launch (2026-01-16) — https://80.lv/articles/pixiv-without-ai-slop-but-with-ai-code-new-japanese-platform-faces-backlash-soon-after-release
