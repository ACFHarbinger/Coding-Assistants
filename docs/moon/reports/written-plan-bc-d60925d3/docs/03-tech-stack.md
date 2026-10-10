# 03 — Tech stack: engine options, architecture, mobile, modding, agentic coding

Data date: 2026-10-10. Sources: [08](08-sources.md).

## 1. Engine decision

### 1.1 Options

| Option | Fit for a 2D card roguelike | Fees | Mobile | Agent tooling | Risk | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| **Godot 4.6** (Jan 2026; 4.7 in dev) | Excellent: scene tree, Control nodes for card UI, AnimationPlayer/Tween, shaders, native Linux + Steam Deck | MIT, zero | Android & iOS export built in; 4.6 added Android device mirroring, instrumented tests; Foundation-maintained Google Play Billing, Play Games Services, StoreKit 2 plugins; analytics/ads SDKs weaker (irrelevant for premium) | Strong and growing: GodotPrompter (55 skills), godot-superpowers (33 skills, 15 subagents, hooks), Fennara (MCP: scene tree, diagnostics, screenshots, runtime logs), godot-mcp (16 tools, token-auth), CodexForGodot | Smaller third-party ecosystem; console via partners; GDScript LLM corpus smaller than C# (mitigated by skills + MCP feedback) | **Recommended.** Mega Crit shipped StS2 on it after abandoning Unity |
| **Unity 6** | Excellent; largest 2D ecosystem (DOTween, Spine runtime, UI Toolkit) | Personal free under $200k revenue/funding; Pro required above (+5% price Jan 2026); runtime fee cancelled | Best-in-class SDK coverage; ~48% mobile share | Mature (Unity MCP, huge C# corpus) | Trust/pricing history; heavier builds; splash/licensing admin | Pick only if you already know Unity well |
| **Unreal 5** | Poor fit for 2D card UI; heavy | 5% royalty > $1M | Capable, large builds | Good | Overkill | No |
| **Framework** (MonoGame/FNA, LÖVE, libGDX, Bevy) | Balatro (LÖVE), StS1 (libGDX) prove it; Rust/Bevy fits a sim-first core | Free | You build store/IAP/touch plumbing; iOS via custom toolchains | Weak for engine-ish work; fine for pure logic | Time sink for a micro-team that also wants to learn art; Mega Crit left libGDX for exactly this | Only for the headless rules core, not the game shell |
| **Web-first** (Phaser/PixiJS + Tauri/Electron) | Workable; Spine/PixiJS strong | Free | Via Capacitor; perf and store integration are rough | Excellent LLM corpus | Steam/mobile polish and performance debt | No |

### 1.2 Language choice inside Godot

- **GDScript** for gameplay glue, UI, VFX, tooling scripts: fastest iteration, best editor
  integration, small exports, and the agent skills packs target it first.
- **Rules engine**: start in GDScript with strict static typing. If simulation throughput becomes
  the bottleneck (you will want 10⁵–10⁷ games per balance pass), port the core to **C#** (Godot
  .NET; shared with a plain .NET console simulator) or **Rust via GDExtension (godot-rust)** with
  **PyO3** bindings so the same crate powers the game, a CLI simulator and your Python ML stack.
  Rust+PyO3 is the best fit for an OR/ML person; C# is the lower-friction option. Decide at the
  end of the vertical slice using measured sim throughput, not up front.
- Note: Godot .NET adds ~30–60 MB to exports and does not support web export; Android/iOS .NET
  exports exist but verify the status for your exact version before committing.

## 2. Architecture: simulation-first

The single most important technical decision. Everything in [04](04-ml-and-optimization-opportunities.md)
depends on it.

```
repo/
  core/                 # pure, deterministic rules engine (no Godot imports)
    rules/              # cards, relics, statuses, enemies, intents, map, rewards
    state/              # immutable-ish GameState, Action, Event
    rng/                # seeded, stream-split RNG (card draw / map / rewards / enemy AI)
    content/            # loaders for data files; schema validation
    sim/                # headless runner, agents (random, heuristic, MCTS, learned)
  content/              # cards/*.json|yaml, relics/, enemies/, encounters/, acts/, i18n/
  game/                 # Godot project: presentation, input, audio, save, Steam/mobile glue
    scenes/  ui/  vfx/  shaders/  addons/
  art/                  # source .kra/.blend/.spine + export recipes (see doc 05)
  tools/                # balance dashboards, content linters, atlas packer, LoRA scripts
  tests/                # unit (core), golden-replay, property, sim-regression
  packs/                # built content packs: sfw/, suggestive/, adult/
```

Principles:

1. **Determinism.** Given (seed, action list) the engine reproduces a run bit-for-bit. Split RNG
   into named streams so a card choice does not perturb enemy rolls. This gives you replays,
   daily seeds, bug reports as 2 KB files, golden tests, and valid simulation statistics.
2. **Data-driven content with a small effect DSL.** Cards are data (`cost`, `targets`,
   `effects: [{op: damage, amount: {base: 6, scaling: strength}}]`, `keywords`, `upgrade`),
   validated by a JSON Schema. New effects are added as engine ops, not as per-card code. This is
   what makes LLM-authored content safe (schema + simulator as validators) and what makes mods
   possible without exposing engine internals.
3. **Event log, not callbacks.** The engine emits an ordered event stream (`CardPlayed`,
   `DamageDealt`, `StatusApplied`…). The presentation layer in Godot consumes events and
   schedules animations; the simulator ignores them or aggregates them into metrics. This
   decouples speed of play from animation time and makes headless runs ~1,000x faster.
4. **Agents as first-class citizens.** `Agent.choose(state, legal_actions) -> action`. The same
   interface serves the hint system, the balance harness, bot opponents for testing, and the
   accessibility "auto-play this turn" feature.
5. **Content packs by rating** (see [02](02-distribution-and-monetization.md) §3.2).

## 3. Presentation stack (Godot)

- **UI:** Control nodes + a card scene with shader-based foil/hover effects; theme resource for
  resolution independence; design for 16:9, 16:10 (Steam Deck), 21:9, and 19.5:9 / 4:3 mobile
  from the first screen (anchor-based layouts, a "safe area" node, scalable font sizes).
- **Character animation:** choose one and standardise:
  - **Spine** (Essential $69 / Pro ~$369 one-time; official Godot runtime via GDExtension) —
    industry standard, strongest tooling, AI helpers exist (SpineFactory beta, spine-mcp,
    Genielabs skill).
  - **Live2D Cubism** (free below revenue thresholds; indie ~$100/yr; Godot via community
    GDExtension) — best for anime "illustration-that-breathes" look and for gallery CGs;
    `psd2live` automates PSD → rigged .cmo3/.moc3 and exposes an MCP.
  - **In-engine 2D skeletons/mesh deform (Godot Skeleton2D)** — free, good enough for enemies
    and simple idles; free open-source **Stretchy Studio** auto-rigs see-through PSDs.
  - Recommendation: Live2D or Godot Skeleton2D for party/enemy idles and attack poses; Spine only
    if you want a dedicated animator later. Keep the authoring format as layered PSD/KRA so the
    choice is reversible.
- **VFX:** GPUParticles2D + a small shader library (dissolve, flash, outline, foil); a handful of
  hand-drawn frame-by-frame impact sprites (great practice assets for the art roadmap).
- **Audio:** Godot's bus system is sufficient; FMOD/Wwise only if you hire a sound designer who
  wants them (both free for small indies).
- **Save/cloud:** JSON saves with schema versioning; Steam Cloud; iCloud/Play Games later.
- **Steam:** GodotSteam GDExtension (achievements, cloud, Workshop, rich presence, leaderboards).
- **Mobile:** Compatibility (GLES3) renderer for broad device support; texture compression per
  platform (ETC2/ASTC); touch targets ≥ 44 px; portrait is optional for this genre — Balatro and
  StS mobile are landscape.

## 4. Modding

- Ship Steam Workshop at EA. The content DSL makes "data mods" (new cards/relics/characters
  skins) trivial; script mods via GDScript `.pck` loading with a documented API surface
  (StS2 uses a BaseLib community layer on top of Godot — plan a small official base library
  from day one so the community does not fork yours).
- UGC-enabled games show 75% higher CCU after 2 years and 115% after 5 (GameDiscoverCo/mod.io).
  For a roguelike deckbuilder mods are also an endless source of balance data.
- Adult mods will happen regardless; your policy: not hosted, not blocked, not endorsed.

## 5. Agentic coding setup

The goal is the same ladder you described for art: ask → assist → boilerplate → feature, with the
developer deciding at each rung.

### 5.1 Tooling

| Layer | Choice | Notes |
| --- | --- | --- |
| IDE/agent | Cursor and/or Claude Code (terminal) and/or Codex CLI | Claude Code currently has the richest Godot-specific plugin ecosystem (hooks, subagents); Codex loads via `AGENTS.md`; Cursor via rules/skills. Use two: one interactive, one for long autonomous tasks |
| Godot knowledge | GodotPrompter skills (55 skills, Godot 4.3–4.7 idioms) or godot-superpowers (skills + subagents + `gdformat`/`gdlint`/`.tscn` integrity hooks) | Pin to your Godot version; add your own `SKILL.md` for the rules DSL and the event protocol |
| Live engine feedback | Fennara (MCP: scene tree, diagnostics, screenshots, runtime logs, scene validation) or jasonsuhari/godot-mcp (project control, render capture, input injection) | Lets the agent *run* the game and look at it; this is the difference between plausible code and working code |
| Ground truth | Headless test suite (`godot --headless -s`), core unit tests, golden replays, and the simulator | Every agent task ends with "run the tests and a 1,000-game sim; report deltas" |
| Repo conventions | `AGENTS.md`/`CLAUDE.md`/`.cursor/rules` documenting architecture, DSL, naming, "never edit `.tscn` by hand without validation", commit granularity | Agents follow the house style you write down |
| CI | GitHub Actions / Gitea: lint (gdlint), unit tests, headless export smoke, nightly 100k-game sim with balance report artefact | The nightly sim report is read by you *and* by agents at the start of a balance task |

### 5.2 Working rungs

1. **Ask**: design discussions, "how does Godot handle X", rule-text drafting, code review.
2. **Assist**: autocomplete, "write the test for this card", "explain this failing replay".
3. **Boilerplate**: "add an `Exhaust` keyword across engine op, schema, UI tooltip, test, and
   docs following the `Retain` pattern" — a defined architectural pattern applied N times.
4. **Feature**: a spec file (`specs/0007-map-generation.md`) with acceptance tests; the agent
   implements, runs tests + sim, opens a PR; you review and edit. Use OpenSpec-style change
   proposals; keep tasks < 1 day of agent work and verify with the MCP screenshot tools.
5. **Autonomous**: nightly agent runs that *only* do mechanical work: dependency bumps, lint
   fixes, localisation key sync, content-schema migrations, sim-report summaries. Never
   balance changes or player-facing text without review.

### 5.3 Guard-rails that make agents reliable here

- The engine has no Godot dependency, so agents can iterate in milliseconds with plain unit tests.
- Scene files are validated by hooks; agents prefer scripts that build scenes over hand-editing
  `.tscn` where possible.
- Every card/relic has a golden replay and a "power budget" assertion from the simulator.
- "Definition of done" in the spec template: tests, sim deltas within tolerance, screenshot via
  MCP, changelog entry, i18n keys added.

## 6. Mobile strategy (SFW)

- Design for touch from day one: drag-to-play with fallback tap-tap, no hover-only information,
  long-press tooltips, safe-area aware layouts, 1x/2x asset sets.
- Keep a weekly Android export running on a mid-range device from the vertical slice onward;
  iOS from EA onward (needs a Mac or a cloud build service; App Store uploads require Xcode 26).
- Store integrations: Foundation-maintained Godot plugins for Play Billing and StoreKit 2 (only
  needed for cosmetic IAP; a pure premium app needs none), Play Games/Game Center for cloud saves.
- Performance targets: < 150 MB install, < 3 s cold start on a 2021 mid-range phone, 60 fps UI.

## 7. Build & release engineering

- Godot export presets per platform × content pack; a `tools/build.py` that produces
  `steam-sfw`, `gog-full`, `dlsite-full`, `android-sfw`, `ios-sfw` artefacts and the standalone
  `adult_pack.pck`.
- SteamPipe upload scripted; GOG Galaxy pipeline; DLsite manual upload.
- Crash reporting: Sentry (Godot SDK) for desktop/mobile; opt-in telemetry (see doc 04 §5) with
  a clear privacy notice (GDPR/CCPA).
- Localisation: CSV/PO keys from day one; CJK fonts (Noto Sans CJK or a licensed anime-styled
  font) and fallback chains tested in the vertical slice.

## 8. Costs (indicative, 2026)

| Item | Cost |
| --- | --- |
| Godot, Krita, Blender, ComfyUI, GodotSteam | $0 |
| Steam Direct | $100 per app (recoupable) |
| Apple Developer | $99/yr; Google Play $25 once |
| Spine Essential/Pro | $69 / ~$369 one-time (optional) |
| Live2D Cubism Pro (indie) | ~$100/yr (optional) |
| Aseprite (pixel/VFX frames) | $20 (optional) |
| AI coding subscriptions | $20–$200/mo per person depending on usage |
| Sentry / CI | $0–$30/mo at this scale |
| Legal (entities, contracts, content policy review) | $2k–$6k |
| Localisation (CJK, ~30k words, human review of MT) | $3k–$10k |
| Music/SFX (contract) | $3k–$15k |
| Key art / character sheets by a contract artist (optional insurance) | $1k–$5k |
