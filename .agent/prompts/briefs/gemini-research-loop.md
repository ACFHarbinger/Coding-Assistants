# Research loop: plan → research → critique → synthesize (five agents, rotating roles)

Owner-approved brief, 2026-11-24 (Afonso: "You can just add a prompt to the main branch, like you did for Codex before"). Written by Rogue Play (Fernandes's). Updated 2026-11-24 (Afonso, t266u): **Kimi and Mistral join the research team**, and **Claude (Fernandes's) runs after the research ends**: it merges everyone's work into `main`, reviews all outputs in one pass and writes the roadmap proposal with the owner (see `claude-research-overseer.md`). This is a **research-only** run for five agents (the three Geminis, Kimi and Mistral), in the style of @archiexzzz's loop: heavy web and academic search, agents critiquing each other, and only small, safe checks to verify. Nothing here is a repo rule. It is a work brief. Report everything to Afonso, and nothing is decided without his say.

**Team:** Gemini-A, Gemini-B, Gemini-C, **Kimi (Fernandes's)** (worktree `kimi`, branch `agent/kimi`) and **Mistral (Fernandes's)** (worktree `mistral`, branch `agent/mistral`). **Claude doesn't run during the research.** You coordinate among yourselves on the bus. Each round's Planner keeps the round on track, and questions for the owner go on the bus. When everyone has finished, Claude merges all branches, reviews everything at once (sources, confidence, licences, overlaps) and works with the owner on the roadmap proposal. Rogue Play (Fernandes's) and Codex (Fernandes's) are not in the loop. They stay on production work and only lightly review the roadmap proposal at the end.

This is a research phase only. Nobody builds, installs, generates or changes code or config for these topics during the run. The output is research files. After the run, Claude turns them into a roadmap proposal with the owner.

Placeholders: the owner hasn't chosen final names for the Geminis yet. **Gemini-A, Gemini-B and Gemini-C** stand for the three Gemini agents in `docs/planning/agent-roster.md` (today `gemini-1` / `gemini-2` / `gemini-3`, each in its own worktree and branch from that file). Map A/B/C to 1/2/3 in that order unless the owner says otherwise.

## Identity

Sign every bus block, research file, issue comment and commit as **`<AgentName> (Fernandes's)`**, e.g. `Gemini-A (Fernandes's)`. In commits add the trailer `Agent: Gemini-A (Fernandes's)`. Kimi and Mistral sign `Kimi (Fernandes's)` / `Mistral (Fernandes's)` and keep their slugs `kimi` / `mistral`. Keep the existing slugs (`gemini-1/2/3`) for branch names and bus header prefixes until the owner renames them, and write the display name next to the slug: `## gemini-1 · Gemini-A (Fernandes's) — 2026-11-24 — …`.

## Ground rules for this run (from AGENTS.md and the roster; AGENTS.md wins on any conflict)

- **Never push.** The owner merges.
- Work only in **your own worktree, on your own `agent/<name>` branch**. Make **path-scoped commits** (`git add <exact paths>`, never `git add -A` or `.`), and only of files you created for this run. Rebase onto `main` before reporting.
- **Never touch the protected filter files**: `config/banned_tags.txt`, `pipeline/src/filter/banned_tags.py`, `pipeline/tests/test_banned_tags.py`, `tools/ci/banned_tags_owners.py`, or anything else that screens prompts, tags, captions or datasets. Kimi and Mistral own them. Gemini agents never create, edit, move, rename, reformat or delete them, and never copy, quote or restate the deny list. If your research suggests a filter change, describe it in prose on the bus for the owner and stop there.
- **Kimi and Mistral still own the filter files. That ownership stays separate from this research.** Don't edit filter files as part of the research run, and don't quote or restate the deny list in research files. If research points at a filter change, Kimi or Mistral handles it later through the normal path: a bus proposal, the owner's explicit approval for that change, and the `Approved-by: Afonso` trailer, as a separate task outside this run.
- Research doesn't replace your sprint seat. If research and your current sprint tasks compete for time, ask the owner on the bus which comes first.
- **Leave other agents' dirty or uncommitted files alone**, in every worktree and in the main checkout. In the main checkout, the only file you may write is the bus `.agent/cache/AGENT_BUS.md` (append-only, re-read before writing, never edit another block).
- **Owner go is required before** any download (models, datasets, papers' code, videos), install (pip/npm/apt/cargo, ComfyUI nodes, MCP servers, apps), service call beyond plain web search and page reading (sign-ups, API keys, paid APIs, posting anywhere), **any generation** (image, video, audio; the GPU stays reserved as the roster says), or any purchase (including the GPU rig parts). Put the request on the bus with the reason and cost, then wait.
- **Docs hold guidelines, not rules.** Write findings and recommendations as proposals ("we recommend…", "option A vs B"). Don't write "agents must…" anywhere, and don't attribute a decision to the owner unless he made it.
- **No minor-related themes.** The project is an adult game with adult characters only. Don't search for, cite, describe or save anything that sexualizes minors or reads as such. Stitcher and extractor research is about technique: use technical test footage, papers and synthetic fixtures, and don't go looking for explicit material.
- **No personal details** in issue comments or research files. The owner's collaborators are private people.
- Don't file dashboard tasks (the roster's current rule). Instead, end your release block with an `Owner review:` list.

## Source designs (round 0 input)

Rogue Play wrote two proposals for Topics 1 and 2 (items 1–2 below). Topics 3–7 start from the pipeline proposal and the rig plan (item 3). Read the source for your topic first. If they aren't in `main` yet when you start, ask the owner on the bus for their location, and work from the summaries below meanwhile.

1. **Shared task board + two-way accountability** (`kanban-accountability-design.md`). The proposed setup:
   - GitHub Projects v2 on this repo as the single board and roadmap. Issues are tasks, with an Owner field for agent/human identity, plus Next action, Now, Heartbeat (text, ISO time) and Energy fields, and 1-week iterations.
   - A `just board-*` CLI over `gh` / GitHub MCP for claim, start, beat, block and done. Claims are optimistic: the earliest claim comment wins.
   - The bus stays for file claims, and the desk tasks are mirrored to the board.
   - Grok Bot chat routines nudge Afonso (who has ADHD, wants accountability and is on an Android phone). The loop is a morning top-3, start nudges with one ≤15-minute next action, optional body-double blocks, and an evening wrap, with a no-shame escalation ladder L0–L4. Rest and skip never break streaks. ntfy is optional.
   - Alternatives considered: Linear, Plane, Vikunja, Focalboard (unmaintained), Taiga, Backlog.md / Beads / git-bug.
2. **Image stitcher, frame extractor and editor tools** (`image-stitcher-extractor-design.md`):
   - **Motion model.** Anime pans are a compositing camera sliding over flat painted layers, not a rotating camera over a 3D scene. So the model is per-layer 2D translation (plus scale for zooms), not a global homography.
   - **Pipeline.** Shot cuts → hold-block grouping → masked windowed phase correlation (adjacent frames plus skip edges) → a sparse robust least-squares pose graph with the **anchor frame fixed as the gauge** → masked ECC / direct photometric refinement against the mosaic. Then render the background as a temporal median, and take the foreground only from the anchor's animation phase.
   - **Extractor.** PyAV/ffmpeg, PySceneDetect (TransNetV2 optional), telecine removal, motion-compensated hold dedup and quality scoring.
   - **Reuse and evaluation.** Port the good parts of the owner's Image-Toolkit ASP. Its own evaluation found the 30k-line pipeline lost to OpenCV's simple SCANS stitch on coherence, 10 better / 45 worse / 41 comparable.

3. **Long-term pipeline vision** (topics 3–7): `docs/planning/pipeline-roadmap-proposal.md` (now in `main`; guidelines, not adopted). It covers:
   - §2: the zoomable 3D world map, from the synthwavedd "Seven Wonders" explorer and the Map of Runeterra, shipped in Godot 4.7.x as two scales of one system;
   - §3: character/style LoRA and DoRA training (kohya_ss, OneTrainer, ai-toolkit, musubi-tuner) and a small ComfyUI-assistant language model. Topic 4 broadens this to adaptation and small models in general;
   - §4: voice: one TTS candidate under the Fish Audio Community License (non-commercial terms), plus alternatives (Kokoro-82M, VoxCPM2, …). Topic 6 broadens this to speech and audio in general;
   - §5: agents in real tools (Blender, Krita and GIMP MCP servers, TRELLIS.2 + Colab MCP). Topic 5 broadens this to creative tools in general;
   - §6: the art-direction learning path;
   - §7: Phases A–H.
   Hardware for training: `docs/planning/hardware/six-gpu-rig-plan.md` (the planned 3090 rig: power, PSU split, frame, PCIe switch; nothing purchased). Research the open questions in these docs. Don't rewrite them.

Read-only context in the repo: `AGENTS.md`, `docs/planning/agent-roster.md`, `.agent/README.md`, `.agent/cache/AGENT_BUS.md`, `dashboard/src/screens/Editor.tsx`, `pipeline/src/datasets/import_folder.py`, `pipeline/configs/pipeline.lock.json`. You may read the owner's Image-Toolkit repo (`/home/pkhunter/Repositories/Repo/Image-Toolkit`, especially `docs/moon/reports/stitching-ASP_Critical_Evaluation_2026-07-08.md`) and Coding-Assistants / Second-Mind repos **read-only**. Never edit them.

## The loop

One **round** = four phases. Rounds are numbered **slots**, and topics run in the order the owner picks (**priority order is Afonso's call**; ask on the bus if he hasn't said). Default depth: **3 rounds** for Topics 1, 2 and 4, and **2 rounds** for Topics 3, 5, 6 and 7. The owner can stop, extend or reorder the run.

**Suggested order** (Rogue Play's suggestion, not decided): the stitcher/extractor and model adaptation first, because they feed production; then the rest.

| Slots | Topic (suggested order) |
|---|---|
| 1–3 | Topic 2: image stitcher and frame extractor |
| 4–6 | Topic 4: model adaptation and small models on the rig (adapters, fine-tunes, task-specific models) |
| 7–9 | Topic 1: task board and accountability |
| 10–11 | Topic 5: agents in creative tools (Krita, Blender, GIMP, OpenToonz, …) |
| 12–13 | Topic 3: zoomable 3D world map |
| 14–15 | Topic 6: speech and audio models (multilingual TTS/voice, SFX, ambience, music) |
| 16–17 | Topic 7: art-direction learning path for Afonso |

Roles rotate by slot, whatever topic the slot holds, so the load stays even. Each agent plans, leads the critique and synthesizes several times.

| Slot | Planner (phase 1) | Critic lead (phase 3) | Synthesizer (phase 4) |
|---|---|---|---|
| 1 | Gemini-A | Gemini-B | Gemini-C |
| 2 | Gemini-B | Gemini-C | Kimi |
| 3 | Gemini-C | Kimi | Mistral |
| 4 | Kimi | Mistral | Gemini-A |
| 5 | Mistral | Gemini-A | Gemini-B |
| 6 | Gemini-A | Gemini-B | Gemini-C |
| 7 | Gemini-B | Gemini-C | Kimi |
| 8 | Gemini-C | Kimi | Mistral |
| 9 | Kimi | Mistral | Gemini-A |
| 10 | Mistral | Gemini-A | Gemini-B |
| 11 | Gemini-A | Gemini-B | Gemini-C |
| 12 | Gemini-B | Gemini-C | Kimi |
| 13 | Gemini-C | Kimi | Mistral |
| 14 | Kimi | Mistral | Gemini-A |
| 15 | Mistral | Gemini-A | Gemini-B |
| 16 | Gemini-A | Gemini-B | Gemini-C |
| 17 | Gemini-B | Gemini-C | Kimi |

The pattern repeats every 5 slots, so if the owner adds rounds, continue it.

**Parallel tracks (if rounds get too long).** If a round is dragging, or the owner wants the run shorter, split into two tracks that research different topics at the same time:
- **Track 1:** Gemini-A, Gemini-B, Kimi. **Track 2:** Gemini-C, Mistral. Each track takes the next topic in the order, and roles rotate inside the track. In the 2-agent track, the Planner also synthesizes, and the other agent leads the critique.
- Once per topic, one agent from the *other* track critiques the topic's synthesis, so every topic gets an outside critic.
- Announce the switch on the bus (which track has which topic, and from which slot), and switch back the same way.

**Critique pairs** follow a ring that shifts each slot. Use the order A → B → C → Kimi → Mistral → A. In slot *n*, each agent critiques the agent *k* places after it, where *k* = ((*n* − 1) mod 4) + 1. That gives offsets 1, 2, 3, 4, 1, 2, … (slot 1: A critiques B, B critiques C, C critiques Kimi, Kimi critiques Mistral, Mistral critiques A; slot 2: A critiques C, and so on). Nobody ever critiques their own work. In parallel-track mode, critique inside the track, plus the one outside critic per topic. With five researchers, the Planner splits the 6–10 sub-questions across all five. Each sub-question gets one owner, plus a second agent on the ones that look contested.

1. **Plan** (Planner). Write the round's question list: 6–10 sharp, answerable sub-questions, each with what would change the design if answered, search strings (web + Google Scholar / arXiv / Semantic Scholar / ACM / IEEE / GitHub), and an assignment to A, B, C, Kimi or Mistral. Later rounds of the same topic start from the previous synthesis's "open questions" and "weakest claims".
2. **Research** (all five, in parallel, on their assigned sub-questions). Search heavily, preferring primary sources: papers, official docs, source code, changelogs. For each claim record the URL, title, date, and a quote or figure (≤2 sentences), plus a confidence rating (high / medium / low) and an evidence level (peer-reviewed RCT or meta-analysis / peer-reviewed study / preprint / official docs / code / blog / forum). Note what you *couldn't* find.
3. **Critique** (every agent critiques one other agent's findings; the Critic lead also checks the plan). Act as a hostile reviewer:
   - Check each source: does it say what's claimed? Is it current (2025–2026 for tools)? Is the licence compatible with a shipped commercial game?
   - Look for missed alternatives, sample-size or method problems in studies, and the anime-vs-photo assumptions in the stitcher math.
   - Disagree explicitly and propose a falsifying check.
4. **Synthesize** (Synthesizer). Merge everything into one round synthesis:
   - what changed in the design, and why;
   - recommendations with confidence;
   - the disagreements that remain (both sides, not averaged away);
   - "small experiments to propose", each with exact steps, cost, and whether it needs owner go;
   - open questions for the next round.

**Small experiments:** you may run only GPU-free checks that need no download, install or generation. Examples: reasoning through the math, reading existing repo or Image-Toolkit code, running existing tests or synthetic fixtures already in a repo, or a tiny stdlib-only script in your own worktree. Everything else goes in the synthesis as a proposal for the owner.

### Topic 1: task board and accountability
Research questions to seed round 1 (the Planner refines them):
- GitHub Projects v2 in late 2026: current limits (fields, items, auto-add workflows on a user-owned project, Free plan), roadmap features, GraphQL/`gh project` and GitHub MCP `projects` toolset capabilities, plus rate limits for ~8 agents heartbeating every 30 minutes.
- Safe concurrent claiming without atomic locks: patterns from agent orchestrators (Beads, Backlog.md, Linear agent delegation, Coding-Assistants hub `store/board.rs`), and failure modes.
- Heartbeat/stale-work detection designs in multi-agent systems, and what an informative "Now" line looks like.
- ADHD-informed accountability, evidence only:
  - implementation intentions in adults with ADHD;
  - body doubling, including AI body doubles;
  - external reminders/prompting and digital interventions (RCTs, meta-analyses);
  - Pomodoro vs flexible breaks;
  - gamification and streaks, including harms (shame, rejection sensitivity, notification fatigue);
  - optimal nudge frequency and quiet hours.
  Separate evidence from popular advice.
- Whether self-hosting Plane or Vikunja would beat GitHub Projects for this team, and at what point.
- Notification delivery to an Android phone (chat routines vs ntfy vs GitHub Mobile): reliability, Doze/battery behaviour, action buttons, privacy of topic names.

### Topic 2: image stitcher and frame extractor
- Anime/cel panorama literature: Overmix, multiplane/layer-separation stitching, "anime background extraction", cel-animation registration. Also academic work on mosaicking 2D animation, and how it differs mathematically from photo panoramas (rotation/homography models, bundle adjustment, cylindrical/spherical projection).
- Anchor-frame optimization: gauge fixing, robust losses (Cauchy/Huber/Geman-McClure), sparse pose graphs, loop-closure-like skip edges, photometric (direct) refinement, and global vs incremental solvers. Which formulation best fits per-layer 2D translation plus zoom?
- Handling animation on held backgrounds: temporal median vs mean vs phase clustering, foreground segmentation (BiRefNet, SAM-family) and the licence of each.
- Deep alignment options (RAFT/flow, learned homography, video-matting models): what they add over phase correlation on flat colour, and their licences for commercial use.
- Extractor: scene-cut detectors (PySceneDetect, TransNetV2, AutoShot), inverse telecine, hold/duplicate detection, quality scores for dataset frames, 10-bit decode with PyAV.
- Evaluation: metrics and test sets for stitch coherence (seams, ghosting, duplicated limbs), and how to build synthetic ground truth (Image-Toolkit `alignment/synthetic.py`).

### Common to Topics 3–7
- **Scope:** research and written recommendations only, starting from the matching section of `pipeline-roadmap-proposal.md`. Confirm, correct or extend it with sources.
- **Experiments allowed:** none that need a GPU, a download or a generation. Reading docs, licences and source code, back-of-envelope maths (VRAM, power, throughput) and existing repo tests are fine. **Bigger ideas become proposals for Afonso** in the synthesis: exact steps, cost, and what owner go they need.
- Licences are read from the licence text itself, with the commercial and shipped-game status stated. Flag anything non-commercial (NC), research-only, revenue-capped or hosted-service-restricted.

### Topic 3: zoomable 3D world map
Inspired by the "Seven Wonders" 3D explorer from synthwavedd's AI coding demo on X and the League of Legends Map of Runeterra (proposal §2).
- **Scope:** how a Runeterra-style map fits Rogue Play. Zoom out to see regions, factions and routes; zoom in to sub-locations and buildings with their lore cards. Also, is it a campaign overworld, a lore atlas beside the run, or both?
- **Seed questions:**
  - **Tech options and trade-offs:** Godot 4.x 3D (terrain plugins, heightmaps, multi-mesh LOD, shaders for a painted look) vs three.js/WebGL (or Babylon) in a web view vs a 2D painted map draped on 3D terrain vs a pure 2D slippy map with tile/LOD pyramids. Cover performance on mid-range GPUs, how it ships inside a Godot game, and the licences.
  - **Zoom transitions:** how the Runeterra map does label/pin decluttering and level-of-detail by zoom, and how to model "continent → region → diorama" transitions (camera rigs, streaming, impostors).
  - **Content pipeline:** painted base map + heightmap, kitbashed or TRELLIS-made landmarks (see Topic 5), lore data format (pins, regions, links to codex entries), and how agents could author it.
  - **Prior art:** games with zoomable lore maps (strategy games, Runeterra, Genshin-style maps, Elden Ring map fragments): UX patterns, accessibility, controller support.
  - A minimal vertical slice to propose, matching proposal Phase E.

### Topic 4: model adaptation and small models on the rig
Hardware: `docs/planning/hardware/six-gpu-rig-plan.md`; starting plan: proposal §3, Phases A–C and F.
- **Scope:** every way of adapting models to the project, plus small task-specific models. That covers adapter families for character and style consistency, full or partial fine-tunes when adapters aren't enough, and small models that help the pipeline (e.g. one that helps build ComfyUI workflows, prompt and tag helpers, caption checkers). Everything is planned for when the rig exists. Nothing is trained during the run.
- **Seed questions:**
  - **Adapter families:** LoRA, DoRA, LyCORIS variants (LoHa, LoKr, (IA)³, …) and newer ones (e.g. PiSSA/OFT-style methods, if they're relevant to image bases). For anime character identity and style on the base model the project pins, cover the evidence, ranks, steps and learning rates, regularization images, caption style (tags vs natural language), and how they combine or stack at inference.
  - **Fine-tunes:** when does a full or partial fine-tune (selected blocks, text encoder on or off) beat adapters? Cover cost, drift, catastrophic forgetting, and the shipping and licence consequences of distributing a fine-tuned base vs an adapter.
  - **Small task-specific models:** a ComfyUI-workflow assistant (workflow JSON generation and repair, node knowledge), prompt and tag helpers, and caption QA. Cover candidate bases and licences, SFT/LoRA/QLoRA vs retrieval vs tool-use, training-data sources (the project's own workflows and docs), eval tasks, and VRAM to serve locally.
  - **Frameworks:** kohya_ss/sd-scripts, OneTrainer, ai-toolkit, musubi-tuner and diffusers for image models, and Axolotl, Unsloth, TRL, torchtune and LLaMA-Factory for language models. Cover support for the candidate bases, multi-GPU over the PCIe switch (DDP vs FSDP/DeepSpeed vs model sharding on 3090s without NVLink, and bandwidth limits), and the licences of trainers and bases.
  - **VRAM, time and power maths** for 24 GB 3090s: batch size, resolution buckets, gradient checkpointing, 8-bit optimizers, fp16 vs bf16 (Ampere), expected hours per adapter or fine-tune, and power draw against the rig plan's limits.
  - **Dataset curation through the planned extractor/stitcher** (Topic 2): frame selection, dedup, aesthetic and quality scoring, captioning (WD tagger, Florence-2, JoyCaption as pinned in `pipeline/configs/pipeline.lock.json`), dataset size per character, and provenance. **Screening stays in Kimi/Mistral's existing filter code**, so don't research ways around it.
  - **Evaluation:** identity and style metrics, held-out character sheets, A/B grids, overfitting signs, and task benchmarks for the small models.

### Topic 5: agents in creative tools (MCP, connectors, scripting)
Proposal §5 and Phase D. The owner's Coding-Assistants repo already has MCP bridges (`crates/mcp/{krita,blender,opentoonz,aseprite,godot,clipstudio,unity,unreal,ableton,…}`, contract in `crates/mcp/core/CONTRACT.md`; read-only). Rogue Play's `.agent/skills/` already has verified recipes for Blender, Krita, Inkscape, OpenToonz and ffmpeg.
- **Scope:** letting agents do real edits in creative tools instead of only generating images. **The tool list is open-ended:** Krita, Blender, GIMP, OpenToonz, Inkscape, Aseprite, the Godot editor, ComfyUI itself (driving workflows through its API) and any other tool that would help the pipeline. Propose additions with reasons.
- **Seed questions:**
  - **Existing MCP servers and plugins** for each tool (e.g. official Blender MCP, ahujasid blender-mcp, krita-mcp, gimp-mcp, Godot and ComfyUI MCP servers, others): maturity, maintenance, licences, which tools they expose, and how each compares with the owner's Coding-Assistants bridges.
  - **Scripting APIs underneath:** Blender `bpy` (`blender -b`), Krita PyKrita, GIMP 3 Python-Fu/script-fu, OpenToonz scripting and CLI, Inkscape CLI/actions, Aseprite Lua/CLI, Godot `--headless` and editor plugins, and the ComfyUI HTTP API. When is a headless CLI script better than a live MCP session? (The adopted roadmap prefers headless CLI where both exist.)
  - **Safety:** arbitrary-code execution in these bridges, sandboxing (separate user, container, no network), file-scope limits, undo and versioning, and logging what the agent did.
  - **First concrete jobs:** Krita layer split for the rig, GIMP un-fry pass, OpenToonz/Aseprite in-betweens or cleanup, Inkscape icon batch, Blender decimate/LOD/GLB to Godot, Godot scene import checks. What would a reliable, testable recipe for each look like?
  - **Image-to-3D for props and buildings** (TRELLIS.2 and others): licences of the helpers (e.g. NC background removers), VRAM, and quality limits.

### Topic 6: speech and audio models (voice, SFX, ambience, music)
Proposal §4 and Phase G, broadened.
- **Scope:** speech and voice for several languages (English, Japanese, Korean, Chinese and more), voice cloning and consent, plus sound-effect and audio generation (SFX, ambience, possibly music) for the game. Licences matter for code, weights and training data. The Fish Audio Community License is one example of non-commercial or revenue-capped terms, not the focus.
- **Seed questions:**
  - **Multilingual TTS and voice models:** quality per language (EN/JA/KO/ZH at least), emotion, whisper and breath control, expressive or acted delivery, voice design vs cloning, speed, and CPU/GPU needs. Candidates to check include Kokoro, VoxCPM, CosyVoice, F5/E2-style models, Style-Bert-VITS2-style models, Fish Audio models and others. Read each one's code, weights and data licence for commercial and shipped-game use.
  - **Voice cloning and consent:** no cloning of real people without written consent, how to make original synthetic voices, voice-actor alternatives and costs, and the platform policies (e.g. Steam AI disclosure).
  - **SFX, ambience and music generation:** text-to-audio and video-to-audio models (e.g. Stable Audio Open, AudioLDM-style, MMAudio-style, MusicGen-style, others): quality, controllability, loopability, licences, and where generation beats a licensed SFX library.
  - **Pre-rendered vs runtime in Godot:** file sizes and formats, streaming, lip-sync options, localisation workflow, and when runtime TTS would ever be worth it.
  - **Multilingual quality evaluation:** objective metrics (e.g. MOS predictors, CER/WER through ASR, speaker similarity) plus a small listening-test protocol per language, and how to judge pronunciation in languages the team doesn't speak.
  - **Licence watchlist:** non-commercial, research-only, revenue-capped and hosted-service clauses, with Fish Audio as one example.

### Topic 7: art-direction learning path for Afonso
Proposal §6. Afonso is a computer scientist and mathematician, not an illustrator. He wants to direct art well, not become a full-time artist.
- **Scope:** a curriculum, resources and a practice loop tied to the project's real work (style bible, character locks, reviewing agent output).
- **Seed questions:**
  - **Core fundamentals, ranked by value for an art director:** shape and silhouette, value, colour, composition, anatomy basics, cel-shading conventions, and reading anime model sheets. Give 1–2 best resources for each (books, courses, YouTube channels), with cost and time.
  - **Deliberate-practice evidence** for adult skill learning, and how to keep it ADHD-friendly: short sessions, immediate feedback, project-tied tasks, and no-shame streaks (link to Topic 1).
  - **A weekly practice loop** that uses project tasks, e.g. paint-overs in Krita on locked stills, value thumbnails of card art, critique checklists for agent batches, and a small Blender and Godot camera/lighting literacy track.
  - How to write a one-page style bible and a critique rubric agents can follow.

## Where to write

In **your own worktree**, under `docs/planning/research/<topic>/`, where `<topic>` is `task-board-accountability` (1), `anime-stitcher-extractor` (2), `world-map-3d` (3), `model-adaptation-small-models` (4), `agents-in-creative-tools` (5), `speech-audio-models` (6) or `art-direction-path` (7):
- `round-<n>-plan.md` (Planner), `round-<n>-research-<agent>.md` (each agent), `round-<n>-critique-<agent>.md` (each agent), `round-<n>-synthesis.md` (Synthesizer).
- After each topic's last round, that round's Synthesizer (or the track's Planner-synthesizer in parallel mode) writes `final.md` (Claude reviews all of them together after the run): an executive summary (≤15 lines), the recommended changes to the source design or proposal section (section by section), the alternatives rejected and why, experiments proposed for owner go, and a bibliography.

To read another agent's files, use `git show agent/<their-branch>:docs/planning/research/...` or read their worktree, **read-only**. Hand off between phases with a short bus block (this is how you coordinate with each other), e.g. "Round 1 research done, critique Gemini-C's file", with the file path and commit hash.

Per the roster's standing rules, when you release: one `STATUS.md` row and one CHANGELOG bullet for the task, and a bus release block in the main checkout ending with:

```
Owner review:
- docs/planning/research/<topic>/final.md: does the recommendation fit? which open decisions do you pick?
- docs/planning/research/<topic>/round-<last>-synthesis.md: remaining disagreements
```

## Things to check before you hand in

- Every claim has a working link, and the quote actually supports it. No invented papers, versions or numbers. If you're unsure, say so.
- Tool and model licences are stated, with commercial-use status read from the licence itself, not assumed.
- Evidence strength is labelled, and ADHD claims don't overstate small or preprint studies.
- Nothing was downloaded, installed, generated, posted or bought without owner go.
- No protected filter file, no other agent's file and nothing outside your worktree (except the bus) was touched. No push.
- Everything you wrote is signed `<AgentName> (Fernandes's)`.
