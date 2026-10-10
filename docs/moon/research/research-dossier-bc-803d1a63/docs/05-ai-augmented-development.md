# 05 — AI-Augmented Development: Code and Art, with the Human Driving

## 0. Operating principles

1. **Same autonomy ladder for code and art.** A developer uses an LLM at four levels: (L0) ask questions in a chat, (L1) generate boilerplate, (L2) implement an already-designed pattern, (L3) build a whole feature the developer then edits. The art pipeline is designed with the same four rungs, and the artist chooses the rung per task.
2. **Nothing ships that a human did not finish.** Every player-facing asset passes through the artist's hands (overpaint, correction, approval) and has a provenance record. This is what keeps you "in the driver's seat" in a verifiable way, keeps the Steam disclosure honest, and is the direct answer to the market signal in `01` §5.6.
3. **Personal models only.** Style and character adapters are trained on your own drawings (and explicitly licensed material if any). No scraped-artist LoRAs in the shipped pipeline. Base models are a tool like a brush engine; the thing that makes the output *yours* is your lineart, your composition, your corrections, and your adapter.
4. **Tools over prompts.** Agents operate the same applications you do (Krita, Blender, ComfyUI, Aseprite, Godot) through MCP, on documents you can open, with undo. Prompt-to-image is one tool among many, used mostly for thumbnails and studies, never as the terminal step.
5. **Disclosure boundary is defined by data flow, not by vibes.** If an asset's pixels came partly from a diffusion model and ship, it is disclosed; if the model only produced reference, critique, layer setup, or a study you redrew, it is not (Valve's January 2026 clarification: efficiency tools are out of scope; content consumed by players is in scope).

## 1. Coding side

### 1.1 Toolset

- **Agentic IDE/CLI:** Cursor (IDE + cloud agents), Claude Code, Codex CLI. Use at least one CLI agent so it can run in CI/automation and be given skills.
- **Godot MCP:** `godot-mcp-bridge` (richest: live tree edits with undo, DAP step debugging, GDScript LSP, runtime play-testing, 228 tools, 4.5+, stdio) as the primary; `funplay-godot-mcp` or `LeanderM99/GodotMCP` if you want a .NET-native editor plugin. Keep tool surfaces small by default (the bridge's default surface is ~17% of its tools precisely to save context).
- **Repo conventions for agents:** `AGENTS.md`/`CLAUDE.md` at root with the architecture rules from `03` (core has no engine refs; effect DSL vocabulary; event sourcing; RNG streams; test commands), plus `.cursor/rules` or skills for: "author a card", "add an enemy", "add a status effect", "write a golden replay test", "run balance report".
- **CI as the agent's teacher:** `dotnet test` + golden replays + sim smoke + pseudo-loc + headless export in under ten minutes. Agents are only as reliable as the feedback loop.

### 1.2 Where agents are reliably good in this codebase

| Rung | Task | Notes |
| --- | --- | --- |
| L0 | Rules questions, API lookups, "how does Godot handle X on iOS" | Cheap; verify anything platform-specific against docs. |
| L1 | Scene/node boilerplate, view-models, serialisation code, test scaffolds, localisation table plumbing, export presets | High yield. |
| L2 | New card/relic/enemy against the effect DSL with tests and golden updates; new status effect following an existing pattern; UI panel that mirrors an existing one | This is the bulk of content work; design the DSL so this is boring. |
| L3 | A whole subsystem (shop, event system, daily challenge) to a written spec, then reviewed | Works when the spec is tight and the core is engine-free; keep PRs small enough to actually read. |

Keep humans on: core rules architecture, RNG/determinism, the effect DSL design, anything touching the adult content pack routing, store integrations, and the final review of every balance change.

### 1.3 Automation that runs without you

- Nightly: sim population over golden seeds → balance report; card-text lint against DSL; localisation length checks; export smoke builds.
- On PR: the same, scoped to changed content.
- Agents can be allowed to open "balance proposal" PRs from the optimizer's suggestions (`04` §2) for you to accept or reject.

## 2. Art side: the artist-in-the-loop pipeline

### 2.1 The autonomy ladder for art

| Rung | Coding analogue | Art equivalent | Who holds the pen |
| --- | --- | --- | --- |
| **L0 — Ask** | Chat Q&A | Vision model critiques your sketch (proportion, perspective, value structure), explains a technique, builds reference boards, generates *throwaway* thumbnails to discuss composition | You draw; the model talks |
| **L1 — Boilerplate** | Scaffold files | Agent sets up Krita documents (size, DPI, card-safe-area guides, layer stack template, named groups per card part), batch-exports atlases, builds Blender scenes with camera/perspective grids and posed mannequins for you to draw over, generates palette swatches from your colour script | Agent does the chores; you draw |
| **L2 — Implement a designed pattern** | Implement a pattern you specified | You produce lineart + flat colour callouts; agent runs a *fixed, versioned* ComfyUI workflow (ControlNet-lineart + your style LoRA + regional prompts) to propose flats/shading/rendering **as new layers under your lineart**, in your document; you accept per layer, overpaint, and finish | You own structure; model proposes rendering; you finish |
| **L3 — Whole feature, then edit** | Agent builds a feature; you edit | From your character sheet and composition thumbnail, agent produces a full first pass (several variants) using your character LoRA and style LoRA, places them in a Krita doc with layers split (line/flat/shade/light via LayerDiffuse or Qwen-Image RGBA), and queues them for your overpaint/approval; used for variant-heavy, low-stakes assets (enemy palette swaps, background props, 12 versions of a status icon) | Model drafts; you art-direct and finish |

Rule of thumb for which rung: the more a player will stare at it, the lower the rung. Hero/character splash art and card illustrations live at L0–L2 (you draw them; the model helps render and iterate). Backgrounds, props, variants, icons, and marketing mock-ups can live at L2–L3.

### 2.2 Toolchain

| Layer | Choice | Why |
| --- | --- | --- |
| Painting host | **Krita** | Free, Python-scriptable (LibKis), and the only painting app with a mature local-diffusion plugin **and** several MCP servers. |
| In-app generative assist | **Krita AI Diffusion (Acly)**, v1.51 (Jun 2026): inpaint/outpaint, live painting, ControlNet, IP-Adapter, regional prompts; backends: Illustrious/SDXL, Flux 2, Z-Image, SD1.5; runs on a local or remote ComfyUI | This is the "render my lineart in my style" tool at L2. |
| Agent access to Krita | **`krita-cli` / Krita MCP** (54 tools: canvas, layers, strokes, selections, batch, rollback, command history) for interactive automation; **`dcc-mcp-krita`** (16 typed tools, authenticated, no arbitrary Python, exports with SHA-256 for Godot import validation) for pipeline/CI use | Two servers because interactive and pipeline needs differ (breadth vs safety). |
| Generation backend | **ComfyUI** with **ComfyUI MCP** (`yutianxiao6/comfyui-mcp`: agent-neutral, workflow versioning/validation/queue, ships an agent skill; or `artokun/comfyui-mcp`: 178 tools, sidebar agent) | Workflows are JSON in git; agents run *named* workflows with parameters rather than improvising graphs. |
| 3D reference | **Blender + Blender MCP** (`ahujasid/mcp-for-blender`, `dcc-mcp-blender`, or Blender's experimental built-in MCP in 5.1+) | Posed mannequins, perspective grids, prop blockouts, lighting studies → rendered as reference/underlay layers into Krita. Not shipped. |
| Icons | **Aseprite + `aseprite-mcp`** (headless; layers/frames/palettes/export) | Status icons, UI glyphs at 24–64 px. |
| Rigging | **Spine** (official Godot runtime) or **Live2D**; **Stretchy Studio** (free OSS, DWPose auto-rig of layered anime PSDs) for prototyping; **PSD2Live** / **SpineFactory** for auto-rigging from a single illustration | Auto-rig, then hand-fix joints; the agent can do the layer separation and PSD prep. |
| Animation assist (experimental) | **AniDoc** (CVPR 2025, reference-based lineart-sequence colourisation), **ToonCrafter** (keyframe interpolation, 16 frames @ 512×320) | Only for short VFX/portrait loops; both are research-grade; budget time to fail. |
| Models (anime) | **Illustrious XL** (tag-driven, 200K+ LoRAs, clean linework) and/or **NoobAI-XL v-pred** (deepest character knowledge, shares the Illustrious LoRA ecosystem); **Animagine XL 4.0** as a cleaner out-of-box alternative | SDXL-class anime models are still the best fit for Danbooru-tag control and ControlNet maturity in 2026; they run on 8–12 GB VRAM. |
| Models (special tasks) | **Flux 2** for hands/text/complex compositions; **Qwen-Image-2.1** (7B, native RGBA transparency, up to 10 reference images, mask/annotation-guided local edits, LoRA via DiffSynth) for layer extraction, identity-preserving edits, and transparent asset generation | Keep "both workflows", as experienced users do. |
| Transparency / layer split | **LayerDiffuse** (SDXL) or Qwen-Image RGBA; Krita's own colour-to-alpha for lineart | Needed so generated proposals land as editable layers rather than flattened images. |
| Adapters | Personal **style LoRA** (your rendering) + per-character **character LoRAs** (from your own turnarounds); trained with kohya/sd-scripts or OneTrainer locally, or ai-toolkit on a rented GPU | See §2.4. |
| Provenance | `asset-manifest` (JSON sidecar per shipped asset: author, source files, rungs used, models/adapters + hashes, human-finish flag) | Drives the Steam disclosure text automatically and your own policy. |

### 2.3 Concrete workflows per asset type

**Card illustration (≈300 at 1.0; the highest-volume, highest-visibility asset).**
1. You: 3–5 thumbnail compositions on paper or in Krita (L0: vision critique on silhouette/readability at card size).
2. Agent (L1): creates the Krita doc from the card template (frame safe areas, 2× export size), places your chosen thumbnail as an underlay, optionally renders a Blender mannequin at the chosen camera as another underlay.
3. You: lineart + flat-colour callouts (a few strokes per region).
4. Agent (L2): runs `card_render_v{N}.json` in ComfyUI (ControlNet-lineart from your line layer, regional prompts from your callouts, your style LoRA at 0.6–0.8, seed logged), returns 2–4 candidates as layer groups (flat/shade/light split) under your lineart.
5. You: pick, overpaint, fix hands/faces/materials, final lighting pass. Approve → agent exports via `dcc-mcp-krita` with hash into `content-packs/base/cards/`, writes the manifest, opens the PR.

**Character splash + adult variant.**
Same as cards but held to L0–L1 for the base pose and face (your drawing), with L2 used for costume/material rendering. The adult variant is a *costume/lighting* variation in the same document (separate layer groups); never generated from scratch so the character stays on-model. Export routes the variant layers to the adult pack only.

**Enemy sprites + rigs.**
L2 for the illustration; agent separates layers for rigging (naming convention per Spine/Stretchy Studio), auto-rigs, renders a contact sheet of idle/hit/attack; you fix joints and curves. Palette variants are L3.

**Backgrounds.**
Blender blockout (agent, from your sketch) → render depth/normal → L2/L3 paint-over with your style LoRA using depth ControlNet → your paint-over for focal areas and atmosphere.

**UI/icons/VFX.**
Icons L2/L3 in Aseprite via MCP from your reference glyph set. VFX: hand-painted spritesheet keys + optional ToonCrafter inbetweens, then shader work in Godot.

**Marketing (capsule, trailer stills, store banners).**
L1/L2 only, final painting by you; players and press look here first and AI tells are punished hardest.

### 2.4 Personal adapters: method

- **Style LoRA**: 20–40 of your finished pieces (grow it as you improve; retrain per milestone — "style v1/v2/v3" is also a learning log). Vary subject, composition, palette, lighting; caption the *content*, not the style; fixed validation prompts and seeds before training; test for leakage (does it force one face, one palette?). The BLK-Assist paper (2026) documents this exact artist-owned, consent-based setup (rank 16–32 LoRA, LayerDiffuse for transparent assets, hybrid upscale).
- **Character LoRAs**: 15–30 of your own turnaround/expression-sheet images per character on clean backgrounds; trigger token + descriptive captions for pose/outfit; same base model as generation.
- **Base model choice** is a bias you accept; keep it in the manifest. Train SDXL-family adapters for Illustrious/NoobAI and, separately, Qwen-Image adapters if you adopt it — they are not interchangeable.
- **Bootstrapping problem** (you have no corpus yet): for the first months, there is no style LoRA. Work at L0–L1 plus plain ControlNet-lineart rendering with a *generic* base and heavy overpaint, and treat it as studies; the first style LoRA comes from your first ~20 finished studies. This is intentional: the model should learn from you, not the other way round.

### 2.5 The harness you will build yourself

Off-the-shelf MCP servers give you tools; you need a thin orchestration layer that encodes *your* rules. Roughly 1–2K lines of Python plus agent skills:

- `art` skill: knows the card/character/background workflows above as steps, the Krita template library, the named ComfyUI workflows, and the manifest schema. Exposes commands like `art new-card <id>`, `art render --rung L2 --candidates 3`, `art export <doc>`.
- Review step: side-by-side candidate sheets rendered to a local web page (or just PNG contact sheets) with accept/reject per layer group; writes the decision into the manifest.
- Checkpointing: `.kra` snapshots before every agent action (Krita MCP has rollback/command history; use it) so an agent mistake is one undo away.
- Guardrails: agents may not flatten, may not write to `content-packs/` directly, may not run a workflow not in the registry, and must attach seeds/model hashes to every candidate.
- CI: manifest completeness check (no asset ships without `human_finished: true` and a source `.kra`), licence check on every model/adapter referenced.

### 2.6 Failure modes and mitigations

| Risk | Mitigation |
| --- | --- |
| "The AI look" — glossy rendering, melted hands, inconsistent faces across 300 cards | Lineart and faces are always yours; style LoRA retrained from your work; fixed workflows; a visual bible with hard rules on line weight, rim light, palette |
| Style collapse of a LoRA trained on a small, early corpus | Retrain per milestone; keep adapter weight ≤0.8; prefer ControlNet-from-your-lines over txt2img |
| Base-model bias leaking (e.g. default anime face) | Character LoRAs; IP-Adapter from your own sheet; strong negative prompts; manual correction is a feature not a bug |
| Disclosure ambiguity | Manifest-driven: the disclosure text is generated from the manifests; publish a short "how our art is made" page |
| Tool churn (MCP servers, models) | Pin versions in `tools/agents/`; workflows as versioned JSON; one tool per job; re-evaluate at each gate only |
| Agent damages a document | Snapshots + rollback; agents never flatten/export to final paths |
| Time sink building tooling instead of the game | Cap harness work to what the next milestone needs; the `07` roadmap places the harness build inside the prototype phase deliberately |

## 3. Using the same stack to learn (bridge to `06`)

- L0 as a tutor: upload studies; ask for critique against specific criteria (gesture line, head construction, value grouping), then redraw. Ask for *exercises*, not corrections.
- L1 for study logistics: agent assembles reference boards from your own photos/Blender renders, builds timed-practice sheets, tracks the study log.
- Overpaint studies in reverse: have the model render your lineart (L2), then **you** paint the same piece from scratch and compare — the model's output is a target to beat and an analysis object, not a shortcut.
- Keep a hard separation between "study" documents (anything goes, nothing ships) and "production" documents (manifest rules apply).
