# Rogue Play: Anime Roguelike Deckbuilder Plan

Oct 10, 2026 · @Afonso Cruz Fernandes

Build a Godot 4 deckbuilder on a deterministic Rust rules core, made distinctive by a budgeted route-planning map drawn from your orienteering research. Launch SFW on Steam with adult cosmetics as a separate pack, and treat the adult-friendly stores as the main adult channel.

- **Market:** the genre makes the biggest indie hits (Slay the Spire 2 sold about 5.2M copies in its first month), but only 5.1% of 2025 deckbuilders reached 1,000 reviews. A unique mechanical hook and art identity are mandatory.
- **Distribution:** Steam for the SFW base game; Johren, Nutaku and DLsite for uncensored editions; SFW-only mobile later. Steam and itch.io tightened adult rules in 2025, so the adult pack must never be in the base build.
- **Stack:** Godot 4 client, Rust core shared via gdext (game), PyO3 (ML) and WASM (TypeScript tools).
- **Your edge:** a balance lab of RL agents and Bayesian optimisation, solver-curated seeds and maps, and a coach mode.
- **AI workflow:** agents at the right autonomy level for code; for art, AI acts only on structure you drew, with BlenderMCP and a Krita MCP doing the mechanical steps.
- **Art learning:** an 18-month path where every phase ships assets into the game.
- **First 3 months:** Rust core and simulator, grey-box prototype of the routing map, start Drawabox and daily gestures.

## Market: the genre is huge at the top and crowded in the middle

Roguelike deckbuilders produce the biggest indie hits on Steam, but in 2025 only about 5% of new ones reached 1,000 reviews, and that rate is falling as release volume climbs. The opportunity for a small team is a sharp hook plus an underserved audience, not "another Slay the Spire".

**Steam overall** ([How To Market A Game, Jan 2026](https://howtomarketagame.com/2026/01/27/what-the-hell-happened-in-2025/))

| Year | Steam releases | Share reaching 1,000 reviews |
| --- | --- | --- |
| 2025 | 20,282 | 2.99% |
| 2024 | 18,239 | 2.44% |
| 2023 | not given | 2.56% |
| 2022 | 12,304 | 2.74% |

**Roguelike deckbuilders specifically**

- 2025: 212 released on Steam, 11 reached 1,000 reviews (5.1%), down from 6.71% in 2024 ([How To Market A Game](https://howtomarketagame.com/2026/01/27/what-the-hell-happened-in-2025/)). That is still roughly 1.7x the all-Steam hit rate, so the genre outperforms the average release.
- Roguelike as a broad tag climbed from #10 (16 hits) in 2024 to #6 (22 hits) in 2025. "Sexual Content" was #7 with 21 hits out of 1,846 releases (about 1.1%), which matters for the adult cosmetic angle below.
- Commentators now call this "peak roguelite": volume rising, hit rate dropping, and middle-of-the-pack roguelites greenlit now may face a colder market in 2027 to 2028 ([Spawn Point Marketing](https://spawnpointmarketing.substack.com/p/roguelite-fatigue-is-brewing-on-the)).

**Reference hits**

| Game | Year | Result |
| --- | --- | --- |
| [Slay the Spire 2](https://frvr.com/blog/slay-the-spire-2-sales-best-selling-steam/) (Early Access) | Mar 2026 | About 5.2M copies and about $108M in its first month (Alinea estimate); peak above 570,000 concurrent players, about 5x the previous genre record ([Spawn Point](https://spawnpointmarketing.substack.com/p/roguelite-fatigue-is-brewing-on-the)) |
| Vampire Crawlers | Apr 2026 | Over 1M copies in week one, about 20,000 peak concurrent |
| Mewgenics | Feb 2026 | Set the genre concurrency record that StS2 broke |
| [Balatro](https://mobilesyrup.com/2025/01/21/balatro-5-million-copies-sold-update/) | 2024 | 5M copies by Jan 2025, solo developer, strong mobile port |

**Revenue reality for a first game.** VG Insights averages are about $120k lifetime for a debut, $168k for a second and $209k for a third; about 300 Steam games earned over $1M in 2025; and published games were 4x more likely than self-published ones to reach $200k ([VoxBooster roundup](https://voxbooster.com/blog/indie-game-statistics-2026/)).

**Forecast (inferred, not sourced).** Expect 2026 to 2027 to bring more releases riding the StS2 wave, with the hit rate likely sliding toward 4%. The 2026 megahits mostly come from teams with an existing audience. What still breaks through: a new mechanical twist (Balatro's poker scoring, Vampire Crawlers' survivors crossover), a strong visual identity, or a community niche bigger players ignore. An anime cel-shaded look with optional adult cosmetics targets exactly such a niche, which is your best structural advantage.

## Distribution and the SFW / adult split

Ship one SFW base game on mainstream stores and keep every adult cosmetic in a physically separate content pack that is never in the SFW build. Since mid-2025, payment processors (Visa, Mastercard, Stripe, PayPal) have pushed stores to tighten adult rules, so the adult pack is the part of the business most exposed to policy change and should be designed as optional revenue, not the core.

**What changed in 2025** (verify again before launch; these rules are moving)

- **Steam, July 2025:** added a rule against content that may violate payment processors' standards, with "certain kinds of adult only content" named, followed by a delisting wave of fetish-themed titles ([Notebookcheck](https://www.notebookcheck.net/Steam-tightens-adult-content-rules-after-pressure-from-payment-giants.1059462.0.html)).
- **Steam, Sept 2025:** a developer was told Valve "doesn't allow post-launch NSFW content" for an already-reviewed app; new adult content has to go through DLC with its own review, while bug fixes stay allowed ([Automaton](https://automaton-media.com/en/news/games-on-steam-can-no-longer-be-updated-with-nsfw-content-post-launch-but-valve-isnt-the-problem-developer-says/)). Other reports say even adult DLC on existing games is being blocked ([GamesMarket](https://www.gamesmarket.global/en/games-and-products/harder-crackdowns-valve-reportedly-banning-dlc-with-adult-content-fbf35e7902b48bfb2acb040625d8bd12)).
- **Steam Early Access:** Valve says adult games are reviewed case by case with no blanket ban, but developers got conflicting answers ([Notebookcheck, Oct 2025](https://www.notebookcheck.net/Steam-denies-banning-all-NSFW-games-from-early-access-after-requests-from-payment-processors.1146431.0.html)).
- **itch.io, July 2025:** deindexed all adult content, suspended Stripe payments for 18+ content, and will require creators to confirm content meets their processor's rules ([itch.io](https://itch.io/updates/update-on-nsfw-content)).
- **Google Play** bans sexually suggestive poses and nudity in apps, even minimally clothed ([policy](https://support.google.com/googleplay/android-developer/answer/9878810)). Apple's rules are similar (from memory, not re-checked). Mobile builds must be SFW only, and must not contain hidden adult assets.

**Platform options**

| Platform | Role | SFW base | Adult pack | Store cut | Notes |
| --- | --- | --- | --- | --- | --- |
| Steam | Primary desktop launch, wishlists, demos, Next Fest | Yes | Only as DLC submitted with the launch review; risky post-launch | 30% (25% / 20% above $10M / $50M) | Most of your revenue; do not risk the base app for the adult pack |
| Johren | Adult-friendly PC store for anime games | Yes | Yes, full content | Approximate, ask | Good for an uncensored edition of the whole game |
| Nutaku | Adult browser / PC / Android store, publisher, 50M+ users ([TheGamer](https://www.thegamer.com/nutaku-50-million-users/)) | Optional | Yes | Publishing deals | Has its own Android store, the only mobile route for adult cosmetics |
| DLsite / FANZA | Japanese adult storefronts | Optional | Yes | Approximate 30 to 50% | Large JP audience; needs JP localisation and JP censorship rules |
| itch.io | Prototypes, jam builds, playtests | Yes | Discouraged since 2025 | Developer-chosen | Fine for SFW demos and devlogs |
| GOG / Epic | Secondary PC stores | Yes | No (Epic) / limited (GOG) | 30% / 12% | Add after Steam for reach |
| Patreon / Fanbox / SubscribeStar | Supporter funding, art packs | Dev builds | Patreon restricts explicit; SubscribeStar, Fanbox allow | 5 to 12% | Funds development; Fanbox suits the JP anime audience |
| Google Play / App Store | Mobile phase two | Yes, SFW only | No | 15% under $1M/yr | Premium price or premium plus cosmetics; no gacha needed |
| Switch / consoles | Later port | Yes | No | Approx. 30% | Through a porting publisher |

**Recommended setup.** Build the adult cosmetics as an engine-level content pack (separate asset bundle, separate depot), so each storefront build is assembled from flags. That gives three SKUs from one codebase: Steam SFW plus optional adult DLC submitted at launch, an uncensored edition on Johren / Nutaku / DLsite, and a SFW mobile build. If Steam rejects the DLC, the other storefronts still carry it with no rework.

## Tech stack

Recommendation: Godot 4 for the client, with the game rules in a headless Rust crate that Godot, Python and the browser all call. Slay the Spire 2 itself moved from Unity to Godot ([IGN via Lemmy](https://lemmy.dayl.in/post/241267)), which settles whether Godot can carry a top-tier deckbuilder.

| Option | Language | Strengths for you | Weaknesses | Verdict |
| --- | --- | --- | --- | --- |
| **Godot 4 + Rust core (gdext)** | GDScript / C# for UI, Rust for rules | Free, MIT, small exports, desktop + Android + iOS; StS2 precedent; [godot-mcp](https://mcpservers.org/de/servers/Coding-Solo/godot-mcp) lets agents run the project and read errors; Rust practice on the part that benefits from speed | Two languages; gdext bindings add build complexity | **Recommended** |
| Godot 4, GDScript or C# only | GDScript / C# | Fastest to a playable prototype; one language | Simulation for RL is slower; you need a separate Python port of the rules | Good fallback if Rust slows you down |
| Unity 6 | C# | Biggest asset store, mature mobile and console pipelines, many card-game templates | Licensing trust issues since 2023; heavier editor; no Rust learning | Choose only if a console publisher demands it |
| [Bevy](https://bevy.org/news/) (0.20, Oct 2026) | Rust | Pure Rust ECS, great for the simulator itself | No stable editor, breaking releases every \~4 months, UI and mobile tooling still young | Use for the core crate's ideas, not the client |
| Web: TypeScript + PixiJS, wrapped by Tauri / Capacitor | TypeScript | Matches your dashboard learning goal; instant web demos; one codebase for desktop and mobile | Steam Deck and mobile performance need care; Spine / Live2D licences | Strong second option, especially for a browser demo |

**Art runtime choices.** For anime cel-shaded characters you can go 2D (Krita paintings animated with Spine 2D or Live2D, both paid licences) or 3D toon-shaded models from Blender rendered in Godot with an outline plus stepped-light shader. A pragmatic mix: 3D-rendered card and character poses baked to 2D sprites, painted over in Krita. That keeps one pipeline for cards, enemies and adult cosmetic variants (same rig, different outfit meshes or layers).

**Services.** Steamworks for achievements, cloud saves, leaderboards and the daily seed; an opt-in telemetry endpoint (a small Rust or TypeScript service writing Parquet to object storage, or self-hosted PostHog); Sentry for crashes. Keep everything replayable from seed plus action list, which makes bug reports, ghost runs and ML datasets the same artefact.

&#91;embedded content: recommended architecture · 5 parts\]

The accent box is the one asset every other part depends on: get the rules core deterministic early, and the game client, the ML lab and the tools all reuse it.

## Leveraging optimization and ML

Your strongest edge is turning your research problem into a game mechanic: a roguelike map is already a graph where the player selects a subset of nodes and a route through them, which is your orienteering / prize-collecting routing work. Make that route-planning layer the game's hook, and use ML mainly behind the scenes for balance, QA and content validation, where it saves a tiny team months.

**Player-facing features**

| Feature | Technique | Why players care | Effort |
| --- | --- | --- | --- |
| **Expedition map as a budgeted routing puzzle** (stamina / time budget, node prizes, risk) | Orienteering and prize-collecting TSP; generator uses CP-SAT or MIP to guarantee interesting trade-offs | A mechanical identity no other deckbuilder has; deep planning without slowing card play | Medium |
| Solver-curated daily seeds | Simulate each candidate seed with agents; keep seeds with target difficulty and route diversity | Daily runs are fair and never dead on arrival | Low once the sim exists |
| Smarter enemy intents | MCTS / ISMCTS with personality weights, or small policies trained by self-play | Enemies feel clever without cheating | Medium |
| Opt-in coach and run post-mortem | Value network estimates win probability per decision; counterfactual replays show where the run was lost | Teaches new players; a strong streamer and community feature | Medium to high |
| Assist mode tuning | Bayesian skill model over run history | Accessibility without touching ranked or daily modes | Low |

**Behind-the-scenes services**

| Service | Technique | Payoff |
| --- | --- | --- |
| Balance lab | Rust sim + Gymnasium; PPO / MCTS agents play millions of runs; card pick and win-rate deltas; Bayesian optimisation or CMA-ES on card numbers to hit target win rates per difficulty | Replaces most human balance passes; catches broken cards before players do |
| Infinite-combo and softlock fuzzing | Random and adversarial agents with loop detection | Automated QA on every commit |
| Card design copilot (internal) | LLM drafts cards in a small card DSL; the simulator scores power level and archetype fit; you approve | Fast content iteration with you as editor |
| Reward and encounter generator | Constraint programming ensures every seed can support at least two archetypes | Fewer "this run was doomed" moments |
| Live analytics | Card ratings in the style of 17lands (pick rate vs win rate), survival curves per act | Patch decisions from data, shown in your TypeScript dashboard |

**Extra avenues.** The simulator and balance lab could become a paper (IEEE CoG, AIIDE) that ties back to your PhD, an open-source library that markets the game, or later a paid tool for other deckbuilder teams. Keep the ML optional at runtime: the shipped game should run offline, with small exported policies (ONNX) at most.

## AI-augmented programming

Use agents at the autonomy level each task deserves, and give them a fast, verifiable feedback loop: the deterministic Rust core plus the simulator is that loop, because any agent change can be checked by running thousands of seeded games.

| Level | Tool | Use it for | You keep |
| --- | --- | --- | --- |
| 1. Ask | Chat in the browser | Rust borrow-checker questions, Godot API lookups, design rubber-ducking | Every line of code |
| 2. Complete | IDE completion | GDScript glue, shader boilerplate, serde structs | Structure and naming |
| 3. Implement a known pattern | CLI agent (Claude Code) in your repo | New card effects in the DSL, UI screens following an existing one, PyO3 bindings, tests | Architecture, review of every diff |
| 4. Build a feature | CLI agent with a written spec, in a git worktree, with [godot-mcp](https://mcpservers.org/de/servers/Coding-Solo/godot-mcp) to run the game and read errors | A whole relic system, the run replayer, the telemetry service | The spec, acceptance tests, final edit pass |
| 5. Background | Agents on CI and PRs | Balance regression reports, fuzzing triage, localisation string extraction | Merge decisions |

**Habits that make this work**

- Keep a project instruction file (CLAUDE.md) describing the architecture diagram above, the card DSL and the testing rules; agents follow it every session.
- Make cards data, not code: a small DSL or RON / JSON schema means most content work is level 3 and safe to delegate.
- Every agent change must pass: unit tests, property tests (proptest), and a 10,000-run seeded simulation whose win-rate drift stays within bounds.
- For your Rust learning goal, write the core types and the first few systems yourself, then delegate repetitive extensions; ask the agent to explain its diffs rather than just accepting them.

## AI-augmented art: artist in the driver's seat

The rule that replaces the prompt slot machine: AI only ever acts on structure you made (a sketch, a 3D blockout, line art, a region mask), and agents take the mechanical steps between your decisions. This is the art equivalent of the coding ladder above, and the tooling for it exists today.

**The toolchain**

| Tool | What it gives you | Role |
| --- | --- | --- |
| [Krita](https://krita.org) | Free, full painting suite with a Python API | Your main canvas |
| [Krita AI Diffusion](https://github.com/Acly/krita-ai-diffusion) | Live painting, per-region prompts, control layers (scribble, line art, pose, depth, normals), inpainting, upscaling; ComfyUI backend; Illustrious, SDXL, Flux 2 models | AI as a brush that follows your lines, not a generator |
| [krita-codex-mcp](https://glama.ai/mcp/servers/n0umu0ndut) | MCP bridge with 13 tools: read layer tree, previews, brushes, paint paths, palettes, layer transforms, exports | Lets an agent see and edit your Krita document; fork it or write your own (it is MIT and Windows-first) |
| Blender + [BlenderMCP](https://mcpservers.org/fr/servers/ahujasid/blender-mcp) | Agent runs Blender Python, inspects the scene, looks at viewport renders, imports Poly Haven / Sketchfab assets, generates base meshes | Blockouts, posing, cameras, batch renders |
| Blender Line Art / Grease Pencil, toon shaders | Cel-shaded renders with outlines | Clean control images and 3D-to-2D bases |
| ComfyUI + an MCP bridge | Reusable, versioned image workflows an agent can run | Batch variants, upscales, LoRA training jobs |
| Spine 2D or Live2D | Skeletal or mesh animation of layered PSD / KRA art | Idle and attack animations for 2D characters |

&#91;embedded content: per-asset pipeline · 7 steps, 4 yours\]

**What agents do, concretely**

- "Block out this character from my front and side sketches, rig it with Rigify, pose it like thumbnail 3, frame at card aspect ratio, render line art and depth."
- "In my open Krita file, create flat-colour layers under each line-art region using palette 'Ayame', name layers by the style guide, and export the SFW and adult outfit variants as separate atlases."
- "Generate 12 colour-palette variants of this enemy for the elite tier and put them side by side for me to pick."

**Guardrails for quality and fidelity**

- Train a style LoRA only on your own finished pieces (start once you have 30 to 50); it makes the AI extend your style rather than someone else's.
- Keep denoise low when the AI paints over your work, and use regions so it never touches faces or hands you have finished.
- Version every asset (git LFS or Krita's own versioning) so agent edits are reviewable and revertible, like code diffs.
- Steam requires disclosing AI-generated content in the store page survey (from memory: since January 2024; re-check the current form). Document which steps used AI.
- Use base models with licences that allow commercial use and avoid character LoRAs of existing IP.

## Learning path for anime-style digital art

Plan on about 18 months at 6 to 8 hours a week to reach shippable card art, with each phase producing something the game actually uses. Fundamentals first, AI second: an artist who can see what is wrong steers AI tools well, and one who cannot gets the slot machine. Resources below are from memory and were not re-checked for this plan.

| Phase | Months | Focus | Practice | Game deliverable | Where AI fits |
| --- | --- | --- | --- | --- | --- |
| 1. Tools and lines | 1 to 2 | Krita basics (layers, brushes, selections, assistants), confident line work, perspective boxes | [Drawabox](https://drawabox.com) lessons 1 to 2; Krita manual; 50 boxes a day | Grey-box UI icons, card frames | None for drawing; ask an LLM to explain Krita features |
| 2. Form and gesture | 2 to 5 | Gesture, construction, simplified anatomy, heads and hands | Line of Action 30-second gestures daily; Proko anatomy; Mark Crilley style anime head studies | Enemy silhouettes, thumbnail sketches | Vision model as critic: "where are the proportions off?"; Blender mannequin for pose reference |
| 3. Anime conventions | 5 to 8 | Eyes, hair masses, face proportions, expression sheets, clothing folds | Master studies of artists you like (private, never shipped); Clip Studio TIPS anime tutorials | Character turnaround and expression sheet for character 1 | BlenderMCP builds a base mesh from your turnaround |
| 4. Colour and cel shading | 8 to 11 | Value, two-tone cel shading, rim light, palettes, colour harmony | Gurney's Color and Light; repaint greyscale studies in 2 to 3 tones | Card art for character 1's starter deck | Krita AI Diffusion with line-art control at low strength; you repaint hands and faces |
| 5. Pipeline and volume | 11 to 15 | Full 7-step pipeline above, layered files for animation and variants | One card illustration a week, timed | Act 1 enemies, SFW and adult outfit layers | Agents run flats, variants, exports; train your style LoRA on your own 30 to 50 pieces |
| 6. 3D toon and animation | 15 to 18 | Blender toon shader, Line Art, Rigify; Spine or Live2D rigging | Lightning Boy Studio style anime shading tutorials; one rigged idle per week | Animated idles and attacks | BlenderMCP for rigs and batch renders; you key the hero poses |

**Habits that accelerate it**

- Daily 15-minute gesture warm-up, even on coding days.
- Keep a dated folder of every piece; re-draw an old one every three months to see progress.
- Post work-in-progress in devlogs: it builds the wishlist audience and gets critique.
- If the art timeline threatens the game, contract a character artist for the key art and keep doing enemies, cards and UI yourself.

## Team, roadmap, budget and risks

Roughly 18 months to Early Access and 30 to a full multi-platform release for a team of one to three, with go / no-go gates where cutting losses is cheap. The wishlist targets below are planning targets, not sourced benchmarks.

&#91;embedded content: roadmap · 4 phases, 3 gates, not to scale\]

**Team shapes**

| Shape | Who | Strength | Gap to cover |
| --- | --- | --- | --- |
| Solo + contractors | You on code, systems, ML, most art; contract music, SFX, key art | Full control, lowest cost | Art speed and marketing |
| Duo (recommended) | You + a 2D anime artist or animator (revenue share or part-time) | Art quality from day one; you keep learning on cards and enemies | Contract terms and IP assignment in writing |
| Trio | Duo + a community / marketing person or composer | Wishlist growth while you build | Payroll or revenue-share complexity |

**Budget sketch (approximate, not re-checked)**

| Item | Cost |
| --- | --- |
| Steam app fee | $100 per app (recouped after $1,000 revenue) |
| Spine Professional or Live2D Cubism Pro | about $300 to $400 per seat, or a yearly fee |
| Music and SFX contracting | about EUR 3k to 10k |
| Key art and capsule art (if contracted) | about EUR 1.5k to 5k |
| GPU for local diffusion and RL (24 GB+ VRAM) or cloud credits | about EUR 1.5k to 3k one-off |
| Localisation (JP, zh-CN at minimum for this audience) | about EUR 5k to 15k at launch |

**Top risks**

| Risk | Likelihood | Mitigation |
| --- | --- | --- |
| Adult content rejected or delisted on Steam | High | Adult pack separate from the base app from day one; adult-friendly stores as the main adult channel |
| Genre saturation (hit rate fell to 5.1% in 2025) | High | The routing-map hook and a distinct art style; validate with the Steam page before full production |
| Art skill ramp too slow | Medium | Duo setup or contracted key art; 3D-to-2D pipeline lowers the bar |
| Player backlash against AI art | Medium | Honest disclosure; show your process in devlogs; AI only on your own structure and style |
| Scope creep | High | Content in the DSL; cut to 1 character for the slice; agents for repetitive content |

## Sources

Pages opened for this plan. Figures marked approximate or from memory were not re-checked.

- [What the hell happened in 2025? (How To Market A Game, Jan 2026)](https://howtomarketagame.com/2026/01/27/what-the-hell-happened-in-2025/)
- [We Have Hit "Peak Roguelite" (Spawn Point Marketing)](https://spawnpointmarketing.substack.com/p/roguelite-fatigue-is-brewing-on-the)
- [Slay the Spire 2 was Steam's best-selling game in March (FRVR, Apr 2026)](https://frvr.com/blog/slay-the-spire-2-sales-best-selling-steam/)
- [Indie Game Statistics 2026 (VoxBooster)](https://voxbooster.com/blog/indie-game-statistics-2026/)
- [Balatro 5 million copies (MobileSyrup, Jan 2025)](https://mobilesyrup.com/2025/01/21/balatro-5-million-copies-sold-update/)
- [Steam tightens adult content rules (Notebookcheck, Jul 2025)](https://www.notebookcheck.net/Steam-tightens-adult-content-rules-after-pressure-from-payment-giants.1059462.0.html)
- [Steam denies banning all NSFW games from Early Access (Notebookcheck, Oct 2025)](https://www.notebookcheck.net/Steam-denies-banning-all-NSFW-games-from-early-access-after-requests-from-payment-processors.1146431.0.html)
- [Games on Steam can no longer be updated with NSFW content post-launch (Automaton, Sep 2025)](https://automaton-media.com/en/news/games-on-steam-can-no-longer-be-updated-with-nsfw-content-post-launch-but-valve-isnt-the-problem-developer-says/)
- [Valve reportedly banning DLC with adult content (GamesMarket, Sep 2025)](https://www.gamesmarket.global/en/games-and-products/harder-crackdowns-valve-reportedly-banning-dlc-with-adult-content-fbf35e7902b48bfb2acb040625d8bd12)
- [Update on NSFW content (itch.io, Jul 2025)](https://itch.io/updates/update-on-nsfw-content)
- [Google Play sexual content policy](https://support.google.com/googleplay/android-developer/answer/9878810)
- [Nutaku 50 million users (TheGamer)](https://www.thegamer.com/nutaku-50-million-users/)
- [Slay the Spire 2 made with Godot (IGN via Lemmy)](https://lemmy.dayl.in/post/241267)
- [Bevy news and releases](https://bevy.org/news/)
- [godot-mcp by Coding-Solo](https://mcpservers.org/de/servers/Coding-Solo/godot-mcp)
- [BlenderMCP](https://mcpservers.org/fr/servers/ahujasid/blender-mcp)
- [krita-codex-mcp](https://glama.ai/mcp/servers/n0umu0ndut)
- [Krita AI Diffusion](https://github.com/Acly/krita-ai-diffusion)
