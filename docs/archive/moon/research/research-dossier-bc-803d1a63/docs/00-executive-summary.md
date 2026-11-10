# 00 — Executive Summary

Snapshot: 10 October 2026. Details and sources in the numbered documents.

## The situation in six facts

1. **The genre is at an all-time high and an all-time crowded.** Roguelikes grossed ~$400M on Steam in 2025 (+80%) and were heading past $500M in 2026; Slay the Spire 2 did ~$142M in four months of Early Access. Meanwhile "Roguelike Deckbuilder"-tagged releases went 143 → 224 → 316 (2024 → 2025 → late Sep 2026), and the tag's median lifetime gross roughly halved to ~$19K. About 5–8% of entrants reach 1,000 reviews (≈$150K gross) versus ~4% Steam-wide. (`01`)
2. **Anime presentation and an adult layer are both proven multipliers in this exact niche**, with a wide spread: Chrono Ark ~$5–6M (SFW anime), Take Me To The Dungeon ~$1M and Last Evil ~$0.8M (adult anime deckbuilders), Sultan's Game ~$20M (adult-themed card RPG, mostly Chinese audience) — against Tokyo Valkyries (Jul 2026, anime + adult + deckbuilder, $22.99) at ~$25–56K. The formula does not sell itself. (`01`)
3. **Mobile is a second business for this genre, SFW-only by construction.** Balatro has ~$21M on mobile; Slay the Spire ~$13M; the small-team deckbuilder Meteorfall made ~70% of its lifetime revenue on phones. Apple and Google categorically ban explicit content. (`01`, `02`)
4. **Adult distribution has become a compliance project.** Since July 2025: Steam's processor-driven rule 15 and delistings, Steam requiring post-launch NSFW content as reviewed DLC, itch.io's paid-adult deindexing (still in force), Kickstarter's and SubscribeStar's reversals, bank payout blocks over "characters that appear to be minors", and age-assurance law spreading (UK OSA in force, EU recommendation April 2026, ~half of US states). GOG and DLsite are the most adult-committed stores. (`02`)
5. **AI art is now a measurable market signal.** AI-disclosed games are ~31% of 2026 Steam releases but ~10% of Q2 2026 sales; the flops overwhelmingly used AI for visuals; players punish *visible* AI art and ignore invisible tooling. Valve's January 2026 clarification exempts efficiency tools (coding agents, editor automation) and requires disclosure only for player-consumed content. (`01`, `02`)
6. **The tooling you want to build on exists and is mature enough.** Godot 4.7 + C# is the engine Slay the Spire 2 shipped on; there are five+ Godot MCP servers (one with a step debugger and live play-testing); Krita has a 10K-star local-diffusion plugin and three MCP servers; ComfyUI, Blender and Aseprite all have agent-neutral MCP servers; SDXL-class anime models (Illustrious/NoobAI) have the deepest LoRA and ControlNet ecosystems; Qwen-Image-2.1 adds native RGBA and reference-guided editing; published artist-owned LoRA methodologies exist. (`03`, `05`)

## Recommended default path

| Area | Decision | Alternatives kept open |
| --- | --- | --- |
| Product | Premium single-player roguelike deckbuilder; anime presentation; cast designed as unambiguous adults; one sharp mechanical hook validated on paper before code | Co-op later (architecture allows it) |
| SFW/adult split | Two SKUs from one codebase: SFW core (M/PEGI-16–18) + cosmetic-only, separable 18+ content pack | — |
| Adult release | **Option A** (Steam M-rated base + AO cosmetic DLC) built so that **Option B** (SFW on Steam/mobile/console, "18+ Edition" on GOG/DLsite/direct) is a configuration switch; **Option C** (SFW first, adult after launch) as fallback | Specialist publisher (Mango Party/Kagura/Shiravune class) handles DLsite/Fanza + JP |
| Platforms | Steam (+ Deck Verified) → mobile SFW premium ($7.99–9.99) → Switch via W4/porting partner | GOG/Epic SFW listings; Apple Arcade/Netflix after traction |
| Price | $14.99 PC (EA $12.99–14.99); $4.99–9.99 adult cosmetic pack; CN/JP localisation at launch | $19.99 only with Monster Train-level production |
| Engine | **Godot 4.x + C#**, with an engine-agnostic, deterministic, event-sourced rules core (`core/`) and a headless `sim-cli` | Unity 6 if Godot's experimental C# mobile export fails the Phase-1 smoke test; the core survives either way |
| ML/optimization | Offline only: simulation + Bayesian/evolutionary balance search with sensitivity reports in CI; MCTS + small learned policies as a playtester population; CP-SAT for map/encounter generation; opt-in telemetry calibrating the agents; no runtime generative content | Deck-strength estimator, challenge-seed search, text QA |
| Coding agents | Cursor / Claude Code / Codex + `godot-mcp-bridge`; `AGENTS.md` encoding the architecture; CI under 10 minutes; agents own L1–L2 content work against a closed effect DSL | — |
| Art pipeline | Artist-in-the-loop "autonomy ladder" (L0 critique → L1 doc/scene setup → L2 render-my-lineart with a personal style LoRA via ControlNet → L3 drafted variants you overpaint); Krita + Acly plugin + Krita MCP, ComfyUI MCP, Blender MCP, Aseprite MCP; personal style/character LoRAs trained **only** on your own work; provenance manifest per asset; nothing ships un-finished by a human | Contract illustrator for hero pieces if Gate F says so |
| Art learning | Realism-first fundamentals (Drawabox → Proko → heads/hands → value → colour → stylisation), each gate producing real game assets; a style chosen to tolerate imperfection (cel shading, strong silhouettes) | — |
| Team | Start solo through the prototype gate; convert to **you + artist** at the vertical-slice gate if wishlists justify it | Trio with a designer/marketer under a publisher or the Funded budget |
| Budget (cash, ex-salaries) | Lean $9–30K → Standard $25–65K | Funded $70–230K |

## Decision matrices (condensed)

**Engine** (weighted, max 150): Godot 4 + C# **132** · Unity 6 121 · code-first frameworks 110. Godot wins on cost, iteration speed, headless simulation and agent tooling; Unity wins on mobile/console certainty and 2D animation runtimes. (`03` §2)

**Adult release architecture:**

| | A: Steam AO DLC | B: Split edition (GOG/DLsite/direct) | C: SFW-first |
| --- | --- | --- | --- |
| Operational complexity | Low | High | Lowest |
| Exposure of main revenue to processor action | Medium | Low | None at launch |
| Adult audience at launch | High | Medium | None |
| Mobile/console compatibility | Fine (base app is SFW) | Fine | Fine |
| Compliance burden on you | Low (Steam age-gates) | Medium (GOG/DLsite) → High (direct: age-assurance vendor, adult processor) | Low |
| Best for | Cosmetic nudity/ecchi | Explicit content, or if A is rejected | Solo dev with no marketing bandwidth |

**Mobile route:** App Store/Play premium SFW (the only one with meaningful reach) ≫ EU alternative iOS marketplaces / Android APK (adult-capable, niche, growing identity requirements) > mobile web (would require a non-C# presentation layer).

## Gates that decide whether to continue

- **Gate 0:** the hook survives strangers and a paper prototype.
- **Gate 1:** the ugly prototype is re-played voluntarily; the simulator hits throughput targets; a mobile export runs.
- **Gate 2:** 3,000+ wishlists in ~6 weeks from a live page; demo median session ≥25 min; adult architecture and publisher decision made against current policy.
- **Gate 3:** ≥15K wishlists (≥25K preferred) before a $14.99 EA launch; Next Fest top quartile among deckbuilder demos.
- **Gate 4 (1.0):** telemetry-verified balance bands; ≥85% positive; adult layer live on its chosen channel; mobile UI pass done.

## What makes this plan different from "another deckbuilder"

- The rules core is a simulator first and a game second, which turns balancing 300 cards with two people into a CI job and makes mobile/console/co-op presentation rewrites rather than game rewrites.
- The adult layer is a content pack with a manifest, so the volatile part of the business can change storefronts without touching the game.
- The art pipeline is designed so that the thing players look at is yours by construction, with the model doing rendering and variants from your lines and your adapter — which is simultaneously the honest-disclosure position, the anti-"AI look" position, and the way you actually learn to draw.
- Every phase ends with a number you can fail, so a bad outcome is a decision at a gate rather than a launch-day surprise.

## Immediate next actions (the first two weeks of Phase 0)

1. Write the two-page concept and the one-sentence hook; run three paper sessions.
2. Lock the cast's adult-by-design rules and the SFW/adult boundary in writing.
3. Create the repo skeleton from `03` §3 with `AGENTS.md`, CI, and the headless `core/` project; wire `godot-mcp-bridge` and one CLI agent.
4. Install Krita + Acly plugin + ComfyUI; pull Illustrious or NoobAI; set up the card template document; do Drawabox Lesson 0 and buy the tablet.
5. Open a Steam partner account (so the page can go live the moment the slice exists); read the current Content Survey and rule 15 text yourself.
6. Start a comparables spreadsheet from `01` and refresh it at every gate.
