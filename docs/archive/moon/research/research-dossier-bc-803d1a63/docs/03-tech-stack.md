# 03 — Tech Stack Options and Architecture

## 1. Requirements the stack must satisfy

1. Desktop first (Windows/macOS/Linux + Steam Deck), mobile second (iOS/Android, SFW build), consoles optional later.
2. A rules engine that can run **headless, deterministic, and fast** (tens of thousands of simulated runs per hour on a workstation) so that the ML/optimization work in `04` is possible. This is the single most important architectural decision.
3. Content-as-code or content-as-data with strong typing: hundreds of cards/relics/enemies/events authored by one or two people and by coding agents, with tests.
4. Separable content packs (SFW core vs 18+ layer) built by configuration.
5. 2D, high-resolution anime illustration with light rigged animation (Spine/Live2D-style), shader effects, MSDF text with CJK fallback, localisation-first string handling.
6. Tooling that coding agents can drive: a scriptable editor, headless CLI builds, test runner, and an MCP bridge.
7. Zero or near-zero engine cost at the Target revenue band; no "success tax" surprises.

## 2. Engine options

### Option 1 — Godot 4.x (.NET/C#) — recommended default

- Precedent: Slay the Spire 2 is Godot 4 + C# (nodes used only for presentation; all gameplay logic in plain C#; "content-as-code"; a custom engine fork, "MegaDot"; Steam P2P multiplayer layered on later via a "synchronizer" abstraction). Mega Crit de-risked the switch with a game jam (Dancing Duelists) before porting.
- State (Oct 2026): Godot 4.7 stable (18 June 2026). C# supported on Windows/Linux/macOS; **Android and iOS experimental** (iOS export must be done from macOS); **no web export for C#** (GDScript only; a third-party experimental .NET web export exists). Console ports via W4 Games (Switch/PS5/Xbox; C# in beta on Switch and Xbox) or a porting house.
- Cost: MIT, free, no revenue cap.
- Agent tooling: mature MCP ecosystem — `godot-mcp-bridge` (228 tools, live tree editing with undo, DAP step debugger, GDScript LSP, runtime play-testing, Godot 4.5+, stdio so Codex CLI works), `funplay-godot-mcp` (124 tools, 4.2+, .NET-aware), `@minirui/godot-mcp` (52 tools, offline + live modes, 4.6.2+), `niua-godot-mcp` (4.6), `LeanderM99/GodotMCP` (C# editor plugin for .NET projects, 4.6+). Headless CLI export/run exists for CI.
- Strengths for this project: fast iteration (no domain reload), tiny builds, Deck/Linux first-class, open source so you can fix or fork (Mega Crit's main reason), C# gives you the whole .NET ecosystem for the simulation core (System.Numerics, ML.NET-adjacent tooling, Parallel LINQ, Span-based hot paths).
- Weaknesses: C# mobile export is experimental (test early; have a GDScript or Unity fallback plan for the mobile SKU — see §5); text rendering for CJK needs font fallback setup; fewer off-the-shelf 2D rigged-animation runtimes than Unity (Spine has an official Godot runtime; Live2D's Cubism SDK for Godot is community-maintained — verify before committing to Live2D).

### Option 2 — Unity 6 (C#)

- Precedent: Monster Train 1/2, Griftlands, Inscryption, Wildfrost.
- State: Runtime Fee cancelled (Sept 2024). Personal is free under $200K trailing-12-month revenue/funding; Pro is $2,310/seat/year above that (required once you cross $200K). Unity 6.3 LTS supported to Dec 2027. C# exports to iOS/Android/web/consoles are first-class; Unity ships an official MCP server; ad/IAP/analytics SDKs are the deepest on mobile.
- Strengths: lowest-risk mobile and console path; Spine and Live2D both have official, mature runtimes; 2D animation/Timeline tooling; largest talent/contractor pool.
- Weaknesses: slower iteration (domain reload), closed engine (Mega Crit's "dead ends"), licence cost kicks in exactly when you succeed (modest, but real), heavier editor for agent-driven workflows, more community distrust after 2023.
- Pick if: mobile is a near-term certainty, or if you want Live2D specifically.

### Option 3 — Code-first frameworks (MonoGame/FNA, LÖVE, LibGDX, Bevy)

- Precedent: Balatro (LÖVE/Lua, solo), Slay the Spire 1 (LibGDX/Java), many Steam card games on MonoGame.
- Strengths: maximal control, trivially headless simulation, agents are very effective in pure-code projects (no editor state), no engine policy risk.
- Weaknesses: you build the editor, animation tooling, UI framework and mobile/console export yourself or via community libraries; LÖVE/LibGDX mobile and console paths are painful (Mega Crit called LibGDX ports the reason they left it); Bevy (Rust) has fast-moving APIs and thin mobile story.
- Pick if: the team is one programmer who hates editors, the art is static illustration with shader effects only, and mobile is uncertain.

### Option 4 — Hybrid: engine-agnostic C# core + Godot presentation (recommended refinement of Option 1)

Not a different engine, but a discipline: put *all* rules in a plain .NET class library with no Godot references, consumed by (a) the Godot client, (b) a headless simulation CLI, (c) tests, and (d) potentially a Unity client later for mobile/console if Godot's C# mobile export proves inadequate. This is what Mega Crit's "nodes only for visuals" rule achieves; making it a separate assembly enforces it and gives the ML work a clean target.

### Decision matrix

| Criterion (weight) | Godot 4 + C# | Unity 6 | Code-first |
| --- | --- | --- | --- |
| Headless, deterministic sim (5) | 5 (plain .NET lib) | 4 (possible; editor-less test runs are clunkier) | 5 |
| Desktop + Deck (4) | 5 | 4 | 4 |
| Mobile SFW port (4) | 3 (experimental C#; GDScript/Unity fallback) | 5 | 2 |
| Console later (2) | 3 (W4 / porting house) | 5 | 2 |
| 2D anime animation tooling (3) | 3 (Spine official; Live2D community) | 5 | 2 |
| Agent/MCP tooling (3) | 5 | 4 | 4 |
| Cost at Target/Upside bands (3) | 5 | 3 | 5 |
| Iteration speed, 1–3 devs (4) | 5 | 3 | 4 |
| Risk of policy/licence surprise (2) | 5 | 3 | 5 |
| **Weighted total (max 150)** | **132** | **121** | **110** |

## 3. Reference architecture (Option 4 discipline on Godot)

```
repo/
  core/                 # .NET 9 class library. Zero engine deps. Deterministic.
    Rules/              # turn structure, energy, draw/discard/exhaust, status effects
    Content/            # cards, relics, enemies, events as C# records + data attributes
    Effects/            # effect DSL (composable primitives: Damage, Block, ApplyStatus, Draw...)
    Rng/                # seeded, stream-split RNG (per-system streams: map, combat, rewards)
    Sim/                # headless runner, policies (random, heuristic, MCTS), metrics
    Serialization/      # save/replay format (event log + seed = full determinism)
  core.tests/           # xUnit: rules invariants, golden replays, property tests
  sim-cli/              # dotnet tool: run N seeds × policy × content-set → parquet/CSV
  client-godot/         # Godot 4.x .NET project; scenes = presentation only
    Presentation/       # view-model layer that consumes core events
    UI/                 # cards, hand, map, shop, rewards; controller + touch + mouse parity
    Assets/             # imports; content packs mounted at startup
  content-packs/
    base/               # SFW art, VO, strings
    adult/              # 18+ cosmetics; built into a separate PCK; never referenced by core
  tools/
    agents/             # MCP configs, agent skills (Godot, Krita, ComfyUI, Blender)
    pipeline/           # asset pipeline scripts: PSD→atlas, Spine export, LoRA dataset builders
  ml/                   # Python: balancing search, RL/MCTS experiments, telemetry analysis
  docs/
```

Key design decisions:

1. **Event-sourced game state.** Core emits an append-only event stream; the client renders from events; a save is `(seed, event log)`; replays are free; desyncs are impossible by construction; this is also what makes co-op viable later (Mega Crit's synchronizer is exactly this).
2. **Effect DSL, not bespoke card classes.** Cards are data over a small set of composable effect primitives with hooks (OnPlay, OnDraw, OnTurnStart, OnEnemyDeath…). Agents can author new cards reliably against a closed vocabulary; the balancer in `04` can mutate numeric parameters without code changes; localisation templates ("Deal {damage} damage {times} times") fall out naturally.
3. **Split RNG streams** so that changing a card's reward pool does not perturb combat seeds — essential for A/B-ing balance changes over fixed seed sets.
4. **Content packs as PCKs with manifests** (`pack.json`: id, rating, dependencies, override map). The adult pack overrides art/VO keys; the core never knows it exists. Builds for Steam-SFW, Steam+AO-DLC, GOG-18+, mobile are export presets.
5. **Localisation-first strings:** ICU message format, CJK font fallback chain, pseudo-localisation build in CI, string length budgets on card frames.
6. **Input parity:** one input abstraction for mouse, controller, and touch from the first prototype (handheld play dominates this genre).
7. **Telemetry opt-in** with a tiny self-hosted ingest (or PostHog/self-hosted ClickHouse) — see `04`.

## 4. Mobile strategy under Godot

1. Prototype the mobile export in the first month of production (not after launch): build the vertical slice for Android (.NET 9 required) and iOS (needs a Mac). Measure startup, memory, GC pauses with the real card atlas sizes.
2. If experimental C# mobile export is unacceptable at Gate 3 in `07`, fallbacks in order of cost: (a) stay on Godot and pin a fork/patch set (Mega Crit precedent), (b) write the presentation layer for mobile in GDScript calling the C# core via a thin bridge (viable only if core stays engine-agnostic), (c) a Unity client over the same C# core (the architecture above makes this a presentation rewrite, not a game rewrite).
3. UI must be designed portrait-capable or at least landscape-touch-first; Balatro's success on phones is partly its large, finger-sized cards.

## 5. Animation and art-tooling stack

| Need | Tool | Cost (Oct 2026) | Notes |
| --- | --- | --- | --- |
| Painting / illustration | Krita (primary; MCP + AI-diffusion plugin ecosystem) · Clip Studio Paint (optional later for manga-specific tools) | Krita free; CSP ~$50 one-time (Pro) or subscription | Krita is the agent-friendly choice (Python API, LibKis, several MCP servers). |
| Character rigging / idle & attack animation | Spine (Essential $69 / Professional $379, perpetual; Enterprise needed above $500K revenue) · Live2D Cubism PRO for indie ($13.26/mo, $91/yr, 3-year $234) · Stretchy Studio (free, OSS, auto-rig anime PSDs) | — | Spine has an official Godot runtime and is the industry default for game-side 2D rigs; Live2D excels at "VTuber"-style faces but check Godot runtime maturity. Prototype with Stretchy Studio before buying. |
| 3D blockouts / reference / backgrounds | Blender (+ Blender MCP: ahujasid's `mcp-for-blender`, DCC-MCP's `dcc-mcp-blender`, Blender's own experimental MCP server in 5.1+) | free | Used for perspective-correct backgrounds, posed mannequins for reference, and props to paint over; not for shipped 3D. |
| Pixel/UI icons | Aseprite (+ `aseprite-mcp`, 108 tools, headless) | $20 | For UI glyphs, status icons at small sizes. |
| Generative assist | ComfyUI (local) + Krita AI Diffusion plugin (Acly, v1.51, Jun 2026) + ComfyUI MCP (`yutianxiao6/comfyui-mcp` or `artokun/comfyui-mcp`) | free + GPU | See `05`. |
| Text rendering | Godot MSDF fonts with fallback chain (Noto Sans CJK) | free | Mega Crit's one regret was losing TextMeshPro; Godot MSDF is adequate. |
| Audio | FMOD (free under $200K budget) or Godot native audio buses; Reaper for editing | free / $60 | Native is enough for a card game. |
| CI | GitHub Actions: `dotnet test` on core, Godot headless export per platform, pseudo-loc build, sim smoke run | ~free at this scale | Agents rely on CI feedback; keep it under 10 minutes. |

## 6. Hardware

- Dev machine: any modern desktop; for the AI-art and ML work a **24 GB VRAM GPU** (RTX 4090/5090-class) is the comfortable local floor (SDXL/Illustrious LoRA training and Flux inference fit; Qwen-Image-2.1 at 7B fits quantised). 12–16 GB works for SDXL-class models only.
- Alternative: rent (RunPod/Vast/Lambda class, roughly $0.30–$1.00/hour for 24–48 GB cards) for LoRA training and large batch generation; keep inference local on a smaller card.
- A Mac (Mini is enough) is required for iOS export and notarisation regardless of engine.
- Drawing input: see `06`.

## 7. Things to decide early that are expensive to change later

1. Engine-agnostic core assembly boundary (cheap now, impossible later).
2. Event-sourced state + seeded RNG streams (same).
3. Card frame dimensions, text budgets, and portrait aspect ratio (drives every art asset).
4. Content pack manifest and rating separation (drives storefront options).
5. Touch-first UI layout and controller navigation model.
6. String table + ICU formats + CJK fonts.
7. Spine vs Live2D (asset format lock-in; both can be prototyped in a week with Stretchy Studio as the throwaway).
