# Project Rogue Play
## A research-backed plan for a 1–3 person, anime-style roguelike deckbuilder with SFW + adult-cosmetic tracks, built with AI-augmented programming and art

---

## 1. Question

What is a viable, multi-option plan for a 1–3 person team (experienced programmer, beginner artist, with math-optimization and ML background) to build an anime-style roguelike deckbuilder in the vein of *Slay the Spire* / *Monster Train* — desktop first, mobile later — that ships with both SFW and adult cosmetic content, uses AI to augment (and partially automate) programming and art production while keeping the human in the driver's seat, and doubles as a learning journey into anime-style digital art and AI-augmented art workflows?

---

## 2. Executive Summary

1. **The genre is saturated but not dead — it rewards execution and a twist.** 212 roguelike deckbuilders shipped on Steam in 2025 and only 11 (≈5.1%) reached 1,000+ reviews — still nearly double the all-Steam baseline of ~3%, and the genre's ceiling is enormous (*Slay the Spire 2* made ~$92–108M in its first month). Plan for a differentiated hook, not a clone.
2. **Ship the game SFW-first on Steam; treat adult cosmetics as a parallel content track, not the core product.** July 2025 brought a payment-processor-driven crackdown on adult games on both Steam and itch.io. A clean, well-labeled SFW core with an externally distributed R18 cosmetic patch is the lowest-risk architecture — and it's a proven model (NekoNyan, Katawa Shoujo, most VN publishers).
3. **Mobile is SFW-only, full stop.** Google Play (and Apple) prohibit sexual content. The mobile port should be a stripped SFW build monetized as premium (Balatro's mobile port is the template: $1M first week, $9M+ in under five months).
4. **Recommended stack: Godot 4.x + GDScript** (MIT-licensed, best-in-class 2D pipeline, zero platform risk post-Unity-runtime-fee), with a **deterministic, headless, data-driven rules core** — the single most important architectural decision, because it enables both AI-agent-driven development *and* your ML/optimization balance tooling. Use C# only for offline tooling/servers (C# mobile export in Godot is still experimental; web export is unsupported).
5. **Your ML/OR background is a genuine competitive weapon**: simulation-based balance testing with MCTS/agent bots, search-based procedural generation, and telemetry-driven tuning are established research areas almost no small studio actually exploits. Build the simulation harness in Phase 0, not post-launch.
6. **The "artist in the driver's seat" AI pipeline already exists as commodity tooling**: Krita AI Diffusion (ComfyUI backend) for selection-scoped inpainting with ControlNet/IP-Adapter, character LoRAs trained on your own finalized designs for consistency, and MCP-driven Blender for turnaround references and batch asset ops. Your job is to sequence *learning fundamentals* alongside *building the pipeline*, not instead of it.
7. **Steam's AI rules fit your plan, with one hard edge**: development "efficiency tools" (coding agents) are exempt from disclosure; pre-generated AI content shipped in the game *is* disclosed but allowed; **live-generated AI content that is Adults-Only sexual material is banned outright**. Keep adult content pre-generated and disclosed.

---

## 3. Methodology

- **Search angles**: genre sales benchmarks (StS, Balatro, Monster Train, StS2); 2025 Steam genre hit-rate datasets; anime-style game market growth; adult-content platform policies (Steam, itch.io, Google Play, DLsite, Nutaku, Patreon); engine comparisons (Godot/Unity/others) with platform-export status; Steam AI-disclosure policy; AI art tooling (Krita plugin, ComfyUI, LoRA, Blender MCP); AI coding agents; ML/PCG/DDA research.
- **Source types**: industry analytics (Alinea-derived reporting, VG Insights-derived datasets, Gamalytic/Raijin estimators), developer postmortems (GDC/Game Developer), official platform policy pages (Google Play, itch.io, Godot.org, DLsite), academic literature (ACM, AAAI, Springer, arXiv), and practitioner tooling documentation.
- **Limitations**: all per-game Steam revenue figures outside Valve are third-party estimates; market-research CAGR figures (anime/roguelike reports) are low-credibility paywalled research and treated directionally only; platform content policies are volatile (three material Steam/itch.io changes in 2024–2026) — re-verify at each release gate. This plan is a decision framework, not legal advice.

---

## 4. Market Landscape & Statistics

### 4.1 What the benchmark titles actually did

| Game | Team size | Sales / revenue | Notes |
|---|---|---|---|
| **Slay the Spire** (2017–19) | 2 devs | 1.5M copies by early 2019; slow start (800 copies in first 3 days of EA), saved by streamers (incl. a Chinese streamer) | The genre-defining hit ([Game Developer](search-result://gM4UxBL5)) |
| **Balatro** (2024) | 1 dev | 5M copies in first year; 3.5M by Dec 2024, +1.5M after The Game Awards | Mobile port added $9M+ app revenue by Jan 2025 ([The Verge](search-result://sCcUZHaJ), [Statista](search-result://WeAOgVVP)) |
| **Monster Train 2** (2025) | ~10-person studio | ≈415k units, ≈$8.3M gross in first ~7 months | Solid, not spectacular — the realistic "very good genre sequel" outcome ([Raijin](search-result://WlA3ju8u)) |
| **Slay the Spire 2** (Mar 2026) | small team (MegaCrit) | 4.6M copies / ~$92M in 2 weeks; ~5.3M / ~$108M by end of March | One of the biggest indie launches ever; 31% of 2M wishlists converted in week 1 ([Wccftech](search-result://Ayrwlgxa), [GamingBolt](search-result://WokeKMRy), [Overcentral](search-result://C1BA8Lu6)) |

The takeaway is not "you will make $100M" — it's that the genre's demand curve still has an enormous head, that launches are increasingly front-loaded (wishlists matter), and that even the original StS needed streamer luck to escape obscurity.

### 4.2 Saturation, hit rates, and where you actually land

Chris Zukowski's annual Steam census (20,282 games released in 2025, 608 reaching 1,000+ reviews ≈ 3.0%, the best rate in four years; ~$150k+ lifetime gross is the typical revenue correlate of 1,000 reviews) lists **Roguelike (22 hits)** and **Roguelike Deckbuilder (11 of 212 releases)** among Steam's healthiest mid-tier genres, and "Sexual content" as a steady ~9% of all releases with a much weaker 1.1% hit rate ([How To Market A Game](search-result://6QbiiNqB)).

```mermaid
xychart-beta
  title "Share of 2025 Steam releases reaching 1000+ reviews"
  x-axis "Genre" ["Roguelike Deckbuilder", "Simulation", "Management", "Horror", "All Steam", "Idle/Incremental", "Sexual Content"]
  y-axis "% reaching 1000 reviews" 0 --> 6
  bar [5.1, 4.1, 3.4, 3.2, 2.99, 2.79, 1.1]
```

Other reality-check numbers:

- The **median 2025 Steam game grossed ~$249 lifetime**; indie games collectively earned $4.4B (25% of Steam's $17.7B), but the growth flows to a small minority of titles ([Ziva](search-result://cC7UCduB)).
- ~48.6% of 2025 releases ended the year with single-digit review counts; roughly the **top ~10% of games gross enough to pay one person a modest salary over the dev period, and ~4% clear $1M lifetime** ([Steam Page Analyzer](search-result://p9Dn8fcO)).
- Valve's GDC 2026 figures: 5,863 games cleared $100k in 2025, while 5,000+ earned under $100 all year; 86% of solo devs self-fund ([Shane the Gamer](search-result://0kqoH7bD)).

**Planning conclusion**: a genre-competent, well-marketed deckbuilder's realistic good outcome is the Monster Train 2 / 1,000-review band ($150k–$500k gross). Everything above that is a tail event you optimize for but don't plan around.

### 4.3 The anime-style tailwind

- The global anime-style **mobile** gaming market is estimated at ~$3.46B (2025) growing to ~$10.3B by 2035 (~11.5% CAGR), APAC-dominated (62%) ([DataM Intelligence](search-result://NofKNQ7q)).
- On PC, the anime tag on Steam covers 18,000+ games with top titles above $120M net revenue ([Games-Stats](search-result://4aifPA7l)). Anime aesthetics are now a mainstream discovery asset, not a niche — but they raise the art-quality bar, since you're implicitly compared against gacha-game production values. This is exactly why an AI-augmented art pipeline is strategically central to this project rather than a convenience.
- Genre history context: the genre was put on the map by *Dream Quest* (2014) then *Slay the Spire* (2017), which used the Netrunner community for balance testing — an early example of the simulation/community-driven balance discipline this plan formalizes ([Wikipedia](search-result://W4Vx0Hgt)).

### 4.4 The adult-content market and where its money actually is

- Adult games generate **~$1.6–2M+/month on Patreon alone** (top creators $20k–60k/month), plus storefronts: DLsite/FANZA for the Japanese doujin market, Nutaku for Western F2P (top titles up to ~$1M/month gross), and Steam itself where third-party analyses put AO/high-intensity titles around a claimed ~$250M/yr sector — treat that last figure as low-confidence ([WN Hub](search-result://Lhw1RzP2), [ThinkImpact](search-result://02I0YaMU), [WN Hub / Nutaku](search-result://VfaMIAlo), [SpicyGaming](search-result://fmzZapb3)).
- Veteran adult devs report it is *easier* to establish yourself with a quality adult indie game than in the mainstream indie scene, because demand outstrips quality supply; DLsite posts public per-title sales (10k+ sales for top RPGMaker titles) and most devs "pop off" around their 4th–6th release ([Reddit r/gamedev](search-result://SI40oj0g), [Reddit r/nsfwdev](search-result://xQm2hlQ8)).
- **Critical caveat — policy volatility is now the #1 risk in this segment.** In July 2025, after a campaign by the group Collective Shout pressured Visa/Mastercard/PayPal, **both Steam and itch.io delisted/deindexed large numbers of adult games**, and Steam added a rule barring content that "might violate payment processor rules" ([Kotaku](search-result://vsNxLZiu), [PC Gamer](search-result://pelIcICc), [Polygon](search-result://MUoKJxaj), [GamesIndustry.biz](search-result://uVX8IyMF), [itch.io](search-result://UeJmj4y3), [GIGAZINE](search-result://cPM9j1qS)). Adult-content policies now shift mid-project; the plan in §6 is designed for that.

### 4.5 Realistic revenue scenarios (desktop, 1–3 people, ~18–30 months to EA)

| Scenario | Signal | Units (≈$15 avg) | Gross | Net after ~30% cut + ~10% refunds |
|---|---|---|---|---|
| Pessimistic (≈ median) | <30 reviews | ~2,000 | ~$30k | ~$18k |
| Fair | ~150–350 reviews (a "well-marketed" game can earn ~150 reviews on dev effort alone) | ~8–12k | ~$120–180k | ~$75–115k |
| Good | 1,000+ reviews (algorithm + Daily Deals unlock) | ~35k | ~$150k–500k+ | ~$95–315k |
| Strong sequel-tier | MT2-level | ~400k | ~$8M | — |
| Tail event | Balatro / StS2 | 5M+ | $100M+ | — |

Review-to-revenue heuristics and the ~150-review marketing baseline come from the Steam census and developer analyses ([How To Market A Game](search-result://6QbiiNqB), [Steam Page Analyzer](search-result://p9Dn8fcO)). The adult track adds a Patreon/community revenue layer that typically *starts* meaningful only after a public build exists (see §6.6).

---

## 5. Product Positioning & the SFW/Adult Dual-Track Strategy

**Design pillars**

1. **One differentiated hook, chosen early and marketed hard.** The genre punishes "StS but anime" (you'd compete with the actual StS2). Candidate directions that fit your strengths: a *mathematically deep* twist (deterministic puzzles inside runs, optimization-flavored mechanics — nobody in the genre markets depth the way e.g. Factorio does), a *director/adaptive-run* system built on your ML work (risky, see §9.3), or a distinctive structural twist (Monster Train = 3 lanes; Balatro = poker framing; Shroom and Gloom = dual decks/first person). Pick one; prototype it in Phase 0.
2. **SFW-complete core.** The base game must be a complete, rateable (PEGI 12–16 / T–M) experience: characters, story framing, progression. Anime-style cast with strong silhouettes and personality; the "2D character art" bar is the project's main art risk.
3. **Adult content as cosmetics layer, not gameplay lock.** Alternate character art (battle CG, costumes, portraits), delivered via a separate content pack. Nothing gameplay-relevant lives behind the adult track — this preserves streamability (the genre's main discovery engine), store eligibility, and review coherence.
4. **Ascension-style depth ladder + daily seeds** — genre-standard retention, and a natural home for your simulation/balancing systems.

**Why dual-track (and not AO-native):** the adult VN market monetizes well via Patreon, but its Steam hit-rate (1.1%) and its July-2025 policy shock make it a fragile *primary* plan; the roguelike deckbuilder audience (which you actually want) skews toward SFW streamable play. Dual-track = mainstream game + optional adult cosmetics DLC/patch; it also decouples your two revenue communities.

---

## 6. Distribution Platforms — Options & Avenues

### 6.1 Comparison

| Platform | Fit | Fees | Adult content? | Notes |
|---|---|---|---|---|
| **Steam (primary)** | ★★★★★ | 30%; $100/app fee (recouped at $1k); Daily Deals can be unlocked | Yes, with AO rating + age gate — **but under payment-processor pressure since Jul 2025; rules vague and shifting** | Where 90%+ of genre revenue happens; 1.0 + EA both viable; huge wishlist/demo infra ([Reddit r/gamedev](search-result://nIDb8Oz9), [Kotaku](search-result://vsNxLZiu)) |
| **itch.io (secondary)** | ★★★☆ | 0–10% (you choose); free listing | Historically yes, **NSFW deindexed from search since Jul 2025** pending per-creator processor compliance | Use for demos, jams, R18 patch hosting (community model), devlogs; not a revenue engine ([Reddit](search-result://nIDb8Oz9), [itch.io](search-result://UeJmj4y3)) |
| **DLsite / FANZA** | ★★★☆ (for the R18 track) | Less favorable rev-share (~50–70%) | Yes — Japan's doujin standard, unrestricted runtime, public per-title sales | Best fit for the anime + adult overlap; slow build expected, most devs break through around 4th–6th release ([Reddit r/nsfwdev](search-result://xQm2hlQ8), [DLsite](search-result://IneVrYe6)) |
| **Nutaku / JAST / other adult storefronts** | ★★☆ | Negotiated | Yes | Nutaku historically funded adult conversions and its top F2P titles gross ~$1M/mo; demand for content volume is high (3+ months LiveOps content expected) — poor fit for a premium indie unless approached deliberately ([WN Hub](search-result://VfaMIAlo)) |
| **GOG / Epic** | ★☆ | 30% / 12% | Effectively no adult | Curation/approval friction for a niche premium indie; low priority |
| **Mobile (App Store / Google Play) — Phase 4** | ★★★ for the SFW build | 15–30% | **Banned — sexual content prohibited outright** | SFW-only port; Balatro mobile is the proof-of-demand template ($1M first week) ([Google Play policy](search-result://iadIBF3k), [Statista](search-result://WeAOgVVP)) |
| **Patreon / SubscribeStar / Fanbox** | ★★★★ (community + R18 track) | ~8–12% | Yes (Patreon has its own content boundaries and has banned high-profile creators; SubscribeStar is the fallback) | The adult-games category clears ~$1.6–2M+/mo platform-wide; your patron community funds the cosmetic track ([WN Hub](search-result://Lhw1RzP2), [ThinkImpact](search-result://02I0YaMU)) |
| **Own site (DRM-free sales + patch portal)** | ★★☆ | Payment processor risk is *yours* | Risky solo | Use mostly as a redirect/patch host, e.g. via itch-hosted patch pages |

### 6.2 Recommended distribution architecture

1. **Steam SFW base game (Early Access → 1.0)** — the product of record. Wishlists + Next Fest demo + streamer keys from Phase 1 onward; the StS1 and StS2 data show wishlist conversion and streamers are the genre's discovery engines ([Game Developer](search-result://gM4UxBL5), [Overcentral](search-result://C1BA8Lu6)).
2. **R18 cosmetic pack as an external "patch"** hosted off Steam (itch.io page or your own site) — the established model in the VN world (NekoNyan's patch portal; Katawa Shoujo's Steam version requires an external R18 patch) ([NekoNyan](search-result://xeA89USg), [NookGaming](search-result://UDjzOXJS), [itch.io / Katawa Shoujo](search-result://zc8xABJv)). The game ships with a content-toggle that consumes the pack.
3. **Optionally** a properly labeled AO build on Steam later, once the payment-processor dust settles — Valve still permits adult games with correct labeling, but under the July 2025 rules the risk of delisting is real and the criteria are vague ([PC Gamer](search-result://pelIcICc), [Kotaku](search-result://vsNxLZiu)). Don't bet the project on it.
4. **DLsite release of the R18 edition** for the JP market — the audience with the highest anime-adult overlap; expect slow first-release sales and treat it as a long-term channel ([Reddit r/nsfwdev](search-result://xQm2hlQ8)).
5. **Patreon (or SubscribeStar)** as the community/funding spine of the adult track: early-access builds, cosmetic voting, devlogs.
6. **Mobile SFW port last** (Phase 4), premium-priced; no adult content on mobile storefronts, and the R18 pack simply doesn't ship in mobile builds ([Google Play policy](search-result://iadIBF3k)).

**Policy-watch rule:** re-verify Steam's adult-content and AI-content rules at every release gate; they changed materially in 2024, Jan 2026, and July 2025 — twice within a single project cycle ([Polygon](search-result://MUoKJxaj), [LegalMoves](search-result://hQ6orbWH)).

---

## 7. Tech Stack — Options & Recommendation

### 7.1 Engine options

| | **A. Godot 4.x (recommended)** | **B. Unity 6** | **C. GameMaker / LibGDX / MonoGame / custom** |
|---|---|---|---|
| 2D workflow | Purpose-built 2D (dedicated coordinate system, native sprites/tilemaps/2D lights) — the consensus pick for 2D in 2026 ([Meshy](search-result://1BVYLMOZ), [DEV](search-result://miKSXXxe)) | 2D simulated in a 3D engine; capable but bolted-on ([Meshy](search-result://1BVYLMOZ)) | GameMaker: proven 2D; MonoGame/LibGDX: code-first, maximal control, no editor |
| License/cost | MIT, $0, no royalties, zero "rules can change" risk ([DEV](search-result://miKSXXxe)) | Free tiers; runtime fee walked back but trust damage persists ([DEV](search-result://miKSXXxe)) | Free/open (MonoGame, LibGDX); GameMaker licensing tightened |
| Desktop (Win/Mac/Linux, Steam Deck) | First-class; Deck works out of the box ([Kodeco](search-result://xZpxfwjp)) | First-class; mature Steamworks integration | Fine with more manual work |
| Mobile export | Solid (GDScript); **C# export to Android/iOS is experimental** (NativeAOT/.NET 8+); C# → web unsupported ([Godot](search-result://pCChne8S), [Reddit](search-result://YCZ1obfT)) | The safe commercial choice: mature device coverage, ad/IAP SDKs ([RocketBrush](search-result://ZgcDMJo7)) | Varies; MonoGame ships many mobile games |
| Console path | Via publishers/porting houses (W4 Games et al.) — extra cost/step ([Tripo3D](search-result://9V7keFAd)) | Official console support, more porting partners available | Harder |
| Ecosystem for *this* genre | Free full deckbuilder courses, open-source StS-like frameworks exist ([Reddit r/godot](search-result://dHWgZwHc)) | Bigger asset store, more tutorials | Small |
| AI-agent friendliness | Text-based scenes, GDScript is LLM-friendly, fast iteration cycle | C# — excellent LLM support; heavier reimport loops ([DEV](search-result://miKSXXxe)) | Code-first = agent-friendly, but you build all tooling |

**Recommendation: Godot 4.x, GDScript-first.** For a 2D, desktop-first, low-budget, long-horizon project, Godot's 2D pipeline, instant iteration, and MIT license dominate the risk profile; Unity only wins if you decide mobile-first-with-IAP or fast console ports are core. If you strongly prefer C#, either accept Godot's experimental mobile C# export (fine on a desktop-first timeline — it will have matured by your Phase 4) or choose Unity. Unreal is feature-overkill and its 5% royalty is a real cost at thin margins ([DEV](search-result://miKSXXxe)).

### 7.2 Architecture that makes both AI and ML work for you

This is where your CS/OR/ML background changes the build, and it's worth more than the engine choice:

1. **Deterministic, headless rules core.** The game simulation (cards, effects, map, combat) is a pure, seeded, engine-agnostic module with no rendering dependencies. Consequences: (a) AI coding agents get a fast test oracle — they implement a card, run the headless harness, self-verify; (b) the same harness runs 100k-game balance simulations; (c) replays, daily seeds and cross-platform determinism come free.
2. **Content-as-data.** All cards/relics/enemies/events are JSON/resource files validated by schemas, not hard-coded. This is what lets an agent (or you) add content safely, enables modding, and lets your optimization tooling mutate card stats programmatically.
3. **Presentation layer = pure consumer of sim events.** Client (Godot scenes, VFX, UI, voice of characters) subscribes to an event stream. This also makes the future mobile port cheap and keeps the door open to a per-platform renderer.
4. **Telemetry-first.** An opt-in event schema designed in Phase 0 (run outcomes, deck choices, death causes, funnel steps) feeding your own analytics — the raw material for the ML features in §9.
5. **Tooling in whatever you like.** Offline balance/PCG tools in Python (your ML stack), export/CI scripts headless, ComfyUI pipelines in §8. Godot's CLI/headless mode drives all of this.

---

## 8. AI-Augmented Development (Programming & Art)

### 8.1 Operating principles (the "driver's seat" doctrine)

Mirror the LLM-for-coding model you already use, at every level of automation:

| Tier | Autonomy | Programming analogue | Art analogue |
|---|---|---|---|
| 0 | Q&A / reference | Ask an LLM in the browser about Godot APIs, patterns | Research styles, get critique on your sketches, prompt-engineering theory |
| 1 | Guided generation | CLI agent writes boilerplate, tests, refactors inside your repo | Batch *explorations* (silhouettes, palettes) you curate; the "slot machine" mode, confined to exploration |
| 2 | Scoped implementation | Agent implements a designed pattern/card with tests, you review | Selection-scoped inpainting inside Krita: *you* define region + intent, AI fills under your control |
| 3 | Feature-level | Agent builds a whole feature from a spec + tests, then you edit at leisure | Pipeline runs (LoRA + ControlNet) generate full asset sets from *your* lineart/poses; you QC and hand-finish |
| 4 | Agentic ops | Agents run your test/build/release loop via CLI | MCP-driven agents operate DCC tools (Blender scene ops, batch exports, ComfyUI workflow execution) while you direct |

### 8.2 The coding workflow, concretely

- **Tooling in 2026**: the practical split is a terminal-native agent (e.g. Claude Code — strongest for multi-file, long-context, MCP-driven work) and/or an IDE-anchored assistant (Cursor — fastest inline pair-programming); most teams use both; supervised review remains the norm, with async full-task delegation reserved for well-specified, well-tested work ([Digital Applied](search-result://zEbj7Tkl), [Totalum](search-result://scEZca9W), [FutureProofing](search-result://JCdZCPqo)). Budget-wise, solo dev plans run ~$10–40/month per tool ([Lushbinary](search-result://yvBk6NLG)).
- **Repo discipline is the real productivity lever**: the deterministic sim core + content-as-data + exhaustive unit/GDScript test suites from day one convert "AI wrote it, fingers crossed" into "AI wrote it, CI verified it." Agents thrive when there's a cheap oracle; give them one.
- **Spec-first feature delegation**: write short design docs (card text, edge cases, invariants) and let the agent implement + test; you review diffs. This is your Tier-3 pattern and it works best on the data-driven content layer.
- **MCP everywhere it helps**: Blender and ComfyUI are MCP-driveable today (§8.3); for Godot, the agent works via files, Godot's headless CLI, and its scripting API — keep an editor-open/watch setup so agent edits hot-reload into your running scene.

### 8.3 The art learning path + AI-augmented pipeline

You're starting art from near-zero since high school, and the goal is *learning art* while *shipping anime-quality assets* — so the plan interleaves deliberate practice with pipeline leverage rather than hiding the deficit behind generation.

**Phase-art curriculum (parallel to dev, ~1h/day minimum):**

1. **Months 1–3: fundamentals with immediate transfer.** Line control, simple forms, perspective, values/light. Drawabox-style drills + Krita familiarity (brush engines, layers, stabilizers).
2. **Months 3–9: anime-specific craft.** Head construction and anime stylization, hair, hands, cel shading/flat colors, line weight. Study + copy from artists you admire (copying is fine privately; never ship derivatives of living artists' styles).
3. **Months 6+: character design.** Silhouette-first design, expression sheets, turnaround discipline — the exact artifacts your AI pipeline then locks in.

**The pipeline (artist-in-control by construction):**

```mermaid
flowchart TD
  A["Artist: thumbnail silhouettes / pose sketch / lines"] --> B["Curated exploration: ComfyUI batches palettes & renders from YOUR sketch via ControlNet"]
  B --> C["Artist picks direction, refines lineart in Krita"]
  C --> D["Krita AI Diffusion plugin: selection-scoped img2img / inpaint inside YOUR layer stack - artist sets region, strength, prompt"]
  D --> E["Consistency pass: character LoRA trained on your finalized sheet + IP-Adapter for face/identity + ControlNet for pose"]
  E --> F["Artist hand-finish: cel shading, lines, fixes - QC checklist vs style guide"]
  F --> G{"Asset audit"}
  G -->|"pass"| H["Export via scripted/agent-driven batch: sprites, portraits, CG"]
  G -->|"fail"| C
  H --> I["Versioned asset repo - characters become a reusable LoRA corpus"]
```

- **Tool stack**: **Krita + Krita AI Diffusion plugin** (free/open; ComfyUI backend; inpaint/outpaint/refine inside selections, with ControlNet lineart/depth/sketch guidance and IP-Adapter, custom presets with LoRAs) ([GitHub](search-result://YAzbt99s), [Krita AI Diffusion](search-result://YJGmyp8T), [SourcePulse](search-result://SuukbK39)). **ComfyUI** as the batch/exploration engine — its node ecosystem (ControlNet, IP-Adapter, AnimateDiff, LoRA training) is now the standard local pipeline for indie asset work ([StraySpark](search-result://iUWEq5mQ)). **Blender + MCP** so an agent can execute scene operations, block out reference models for turnaround consistency, and run batch exports directly rather than via copy-pasted scripts ([StraySpark](search-result://IWXl99nJ), [3D-Agent](search-result://phVlN1rR)).
- **Consistency = the whole game**: the fielded recipe is a three-layer stack — IPAdapter FaceID for identity (~0.70–0.85 weight), a character LoRA trained on 15–50 images *of your own finalized design* for style/body/clothing (~0.55–0.65), and ControlNet for pose — with a keyframe-first workflow (one good keyframe → controlled multi-view/walk-cycle sets) ([Medium](search-result://6VLMo22x), [StraySpark](search-result://iUWEq5mQ), [ComfyUI.org](search-result://zkgmtxSY)). Practitioners report near-error-free consistent animation sets from per-character/motion LoRAs at ~50s per asset ([Reddit r/aigamedev](search-result://xq2aV2Wq)).
- **Hardware**: budget a 12–16GB VRAM GPU as the sweet spot for FLUX/SD3.5 + ControlNet stacks; 24GB+ unlocks simultaneous LoRA training ([StraySpark](search-result://iUWEq5mQ)).
- **Adult track specifics**: the R18 pack uses the *same* pipeline with the same characters (your LoRAs keep identity stable across both tracks) — but see §8.4's hard rule on live-generated content, and note the adult-market audience is demanding about content volume and quality ([WN Hub](search-result://VfaMIAlo)).
- **Quality gates**: a written style guide (line weight, palette, cel-shading rules, anatomy tolerances) + a per-asset QC checklist. Every shipped asset must survive "would I be proud of this with the AI layer removed?" — the honest test of whether you're an artist using AI or AI using you.

### 8.4 Platform & community policy for AI content

- **Steam**: disclose pre-generated AI content players see/hear (art, audio, text, marketing); dev-efficiency tools including coding agents are exempt; live-generated content needs guardrail descriptions; and **live-generated AI content that is AO sexual material is banned outright**. ~7,800 games had disclosed AI content by mid-2025 (~7% of Steam), so disclosure is routine — but it's a legal attestation, and Valve has no bright-line rule for how much human editing removes the obligation ([Tech-Insider](search-result://xycu2xjc), [Unanswered](search-result://Cr9ifq9a), [Remio](search-result://ifaoZuga), [LegalMoves](search-result://hQ6orbWH), [Reddit r/gamedev](search-result://2ODDcFc7)).
- **Your posture**: pre-generate everything, disclose on Steam, own the human-authored core (characters, keyframes, shading passes are yours), and market the workflow honestly if asked. Expect a slice of the deckbuilder audience to be AI-hostile; the strongest mitigation is art that reads as *authored*, plus your visible hands-on craft. itch.io/DLsite/Patreon have no Steam-style mandatory disclosure, but the Patreon adult-audience in particular reacts badly to undisclosed AI — disclose there too.

---

## 9. Leveraging Mathematical Optimization & ML (Features & Services)

The genre's dirty secret is that balance is done by feel and player reports. You can industrialize it — and it's also a marketable devlog story.

### 9.1 Simulation-based balance testing (build in Phase 0)

- MCTS/heuristic agents playing tens of thousands of headless runs to estimate **win rates by character/card/ascension level**; then treat balance as an optimization problem — tune parameters (card costs, enemy HP curves) to hit target win rates and archetype spread. This directly formalizes what academic work has shown feasible: framing game balancing as PCG + simulation/MDP problems ([AAAI](search-result://Dm1QkXSW)), neural-network-driven difficulty inference in roguelikes ([Springer](search-result://cKsq4GLj)), and difficulty/enjoyment prediction from level-solution heuristics ([ACM](search-result://2DdPDnkp)).
- Ship a *balance explorer* internally: dashboards over sim results (deck archetype success vs seed variance). Your OR background (constraint formulation, sensitivity analysis) applies directly.

### 9.2 Search-based procedural generation

- Beyond hand-authored maps: generate encounter pools/relic tables/event graphs via search-based PCG with quality constraints (e.g., expected run-length variance, archetype coverage), optionally seeded by telemetry. PCGML is an established research field (PCGML survey; LLM-integrated PCG is emerging) — practical small-team value comes from search + simulation rather than heavyweight learning ([ResearchGate](search-result://S7RFtsRA), [arXiv](search-result://tO9s3v2C)).

### 9.3 Player modeling & adaptive difficulty (use with care)

- A "director" system (seed selection, pity systems, optional assist modes informed by player models) can raise median enjoyment — DDA is well-studied ([Wikipedia](search-result://sCHyzYPe)) — **but roguelike audiences are hostile to hidden rubber-banding**. Rule: adaptive systems only where *visible and optional*, never disguised RNG manipulation of a skill game.

### 9.4 Telemetry & live services

- Opt-in analytics → churn/funnel analysis, archetype popularity, daily-seed engagement. A/B tests on cosmetic pricing. Cheap, high-leverage, and only possible because of §7.2's event-stream architecture.
- Service features that fit the genre's retention loop without gacha monetization: daily/weekly challenge servers, profile/replay analysis ("your top 3 mistakes this run" — post-hoc, model-generated), and a lightweight account/cloud-sync layer. Keep servers dumb and optional (genre players expect offline play; StS/Balatro are offline-first).

### 9.5 What *not* to build

No LLM-in-the-game-loop features for the SFW retail build (Steam guardrail overhead + latency + taste risk), no crypto/infra-heavy backend, no live AI content generation at all on the adult track (Steam bars AO live-gen outright; see §8.4).

---

## 10. Team, Budget & Roadmap

### 10.1 Team shapes (pick per phase)

- **Phase 0–1: 1 + contractors.** You (code/systems/ML) + freelance artist for 2–3 anchor pieces (establishes quality bar and style guide) + your own art learning in parallel.
- **Phase 2–3: 1–2.** If revenue/community allow, add a part-time artist (your pipeline makes junior artists productive — that's the point of it) and/or a community/marketing collaborator. Solo is viable; StS was 2 people, Balatro 1, Silksong 3 ([Game Developer](search-result://gM4UxBL5), [The Verge](search-result://sCcUZHaJ), [ScreenRant](search-result://LWfgxr36)).

### 10.2 Budget sketch (solo/small, EUR/USD, dev period)

| Item | Estimate |
|---|---|
| Engine + Godot ecosystem | $0 (MIT) |
| AI coding agents | ~$15–40/mo ([Lushbinary](search-result://yvBk6NLG)) |
| GPU (existing or ~€800–1500 for 12–16GB VRAM) ([StraySpark](search-result://iUWEq5mQ)) | one-time |
| Steam app fee + page assets + store readiness | ~$150 + freelance key-art (€500–2k) |
| Contract art anchor pieces (2–3 characters/CGs) | €1.5–6k |
| Music/SFX (asset packs or commission) | €0.5–3k |
| Localizations (community + LLM-assisted; JP at minimum for anime audience) | €1–3k |
| Marketing (festival entries, streamer keys, ads experiment) | €0.5–3k |
| Contingency 20% | — |
| **Total to 1.0** | **≈ €6–20k cash** (the real cost is 18–30 person-months) |

### 10.3 Roadmap

```mermaid
timeline
  title Indicative Roadmap (2026-2029, adjust to capacity)
  2026 : Phase 0 - Core loop prototype in Godot, headless sim harness, balance bots v0, art fundamentals begin, hook decision
  2027 : Phase 1 - Vertical slice, Krita-ComfyUI pipeline + first character LoRA, Steam page + demo + Next Fest, Patreon opens
  2028 : Phase 2 - Steam Early Access (SFW) - community cadence, balance telemetry loop, R18 cosmetic pack v1 via patch model + DLsite
  2029 : Phase 3 - 1.0 launch, DLC/cosmetics cadence, Phase 4 mobile SFW port evaluation
```

**Milestone gates** (each is a kill/pivot checkpoint):

1. **M1 (end Phase 0, ~M3):** core loop is fun for 10+ runs to *you*; hook validated by 5–10 external playtesters; sim harness can run a full game headless.
2. **M2 (end Phase 1, ~M9–12):** demo wishlist velocity (Zukowski's practical bar: a well-marketed game earns ~150 reviews on dev effort; aim for 5–10k wishlists before EA) ([How To Market A Game](search-result://6QbiiNqB)); pipeline produces one production-quality character/asset set/week sustained.
3. **M3 (EA launch):** first-week reviews + refund rate + conversion review; decide adult-track investment level.
4. **M4 (1.0):** revenue vs. scenario table (§4.5) decides: expand (mobile port, DLC) / consolidate / wrap.

---

## 11. Risks & Mitigations

| Risk | Severity | Mitigation |
|---|---|---|
| Genre saturation (212 deckbuilders in 2025; ~5% hit rate) ([How To Market A Game](search-result://6QbiiNqB)) | High | Differentiated hook (M1 gate); demo-first marketing; streamability of SFW core |
| Adult-platform policy shocks (Jul 2025 Steam/itch delistings under processor pressure) ([Polygon](search-result://MUoKJxaj), [GamesIndustry.biz](search-result://uVX8IyMF)) | High | SFW-first product of record; adult track = external patch + DLsite + Patreon; policy re-check at every gate |
| Payment-processor dependency of *any* store (incl. your own site) ([GIGAZINE](search-result://cPM9j1qS)) | Medium | Multi-store redundancy; keep DRM-free builds ownable by customers |
| Art quality ramp slower than hoped | High | Anchor commissions set the bar early; pipeline carries volume; add contract artist at Phase 2 if needed |
| AI-content community backlash / disclosure friction ([Reddit](search-result://2ODDcFc7)) | Medium | Disclose honestly; human-authored core; visible craft in devlogs |
| Solo burnout / 3.5-year cycle outrunning the market ([Reddit](search-result://UrgxKQ7Z)) | High | Hard scope caps (M1/M2 gates), EA cadence instead of big-bang 1.0, Phase-0 kill discipline |
| Median outcome is ~$250 gross ([Ziva](search-result://cC7UCduB)) | Existential | Treat as learning-project + portfolio upside; keep day-job financing until EA data arrives; Patreon early |
| Godot C# mobile export experimental if you go C# ([Godot](search-result://pCChne8S)) | Low | GDScript-first; desktop-first timeline gives years of maturation before mobile phase |

---

## 12. Open Questions

1. **Presentation style**: pure 2D character art (higher art risk, higher anime payoff) vs 2.5D/Live2D-style rigs (Blender/MCP synergy, cheaper animation, weaker "illustration" appeal)? Decide by end of Phase 0 with one pipeline bake-off.
2. **Hook**: which differentiation axis — structural twist, optimization/depth-forward mechanics, or director/adaptive-run system? (The last is the riskiest; community hostility to hidden DDA is real.)
3. **Degree of adult content**: cosmetic alt-art/CG gallery vs narrative romance routes — scope difference is 3–5x; Patreon patrons will pull toward the latter.
4. **Crowdfunding vs self-funded EA**: a Kickstarter is a marketing event as much as funding; anime+roguelike+adult-optional pitches have decent track records, but campaign production is a 3-month detour.
5. **Localization priority**: JP is the natural second market for anime aesthetics (and the StS Chinese-streamer story shows one streamer can matter ([Game Developer](search-result://gM4UxBL5))) — but CN-only storefront channels add complexity.
6. **Publisher?**: genre-specialist publishers (e.g., those who handled MT2's Big Fan Games path) trade revenue share for porting/marketing muscle — worth exploring at the EA gate, not before.

---

## 13. Recommendations & Next Steps (ranked)

1. **This week:** install Godot 4.x + Krita; start the 27-hour free Godot roguelike-deckbuilder course as a familiarization run (then discard its architecture for your §7.2 design) ([Reddit r/godot](search-result://dHWgZwHc)).
2. **Month 1:** prototype the core loop *headless-first* (sim + console playtest) with an AI coding agent wired into your test loop; write the content schema; pick the hook with 2 throwaway prototypes.
3. **Month 1–3, parallel:** art fundamentals hour daily; commission 2 anchor character designs to define the style guide; stand up ComfyUI + Krita AI Diffusion on a 12–16GB GPU; train your first character LoRA on the anchor design.
4. **Month 3–6:** vertical slice with final-quality pipeline assets; build balance-bots v1 (MCTS agent + win-rate dashboard); open the Steam page + start wishlist accrual early (StS2's 31% wishlist conversion shows how much launch revenue is pre-sold) ([Overcentral](search-result://C1BA8Lu6)).
5. **Month 6–9:** Next Fest demo; open Patreon with SFW devlogs; decide the adult-track scope question (§12.3) with early patron input.
6. **Standing rule:** at every milestone gate, re-read current Steam adult-content + AI disclosure policies before the next content commitment ([Kotaku](search-result://vsNxLZiu), [LegalMoves](search-result://hQ6orbWH)).

---

## 14. Source Notes

| Source | Credibility | Last updated |
|---|---|---|
| [How To Market A Game — 2025 Steam census](search-result://6QbiiNqB) | 4/5 | Jan 2026 |
| [Game Developer — Slay the Spire 1.5M postmortem](search-result://gM4UxBL5) | 4/5 | 2019 |
| [Wccftech — StS2 4.6M copies / $92M](search-result://Ayrwlgxa) | 3/5 | Mar 2026 |
| [GamingBolt — StS2 5.3M / $108M (Alinea estimate)](search-result://WokeKMRy) | 3/5 | Apr 2026 |
| [Overcentral — StS2 wishlist conversion & DAU](search-result://C1BA8Lu6) | 2/5 | 2026 |
| [The Verge — Balatro 5M copies](search-result://sCcUZHaJ) | 4/5 | Jan 2025 |
| [Statista — Balatro unit sales & mobile app revenue](search-result://WeAOgVVP) | 3/5 | 2025 |
| [Raijin — Monster Train 2 revenue estimate](search-result://WlA3ju8u) | 3/5 | 2026 |
| [Ziva — 2025 Steam indie revenue analysis](search-result://cC7UCduB) | 3/5 | 2026 |
| [Steam Page Analyzer — indie income data](search-result://p9Dn8fcO) | 3/5 | 2026 |
| [Shane the Gamer — indie statistics compilation (Valve GDC 2026 figures)](search-result://0kqoH7bD) | 3/5 | 2026 |
| [DataM Intelligence — anime-style mobile gaming market](search-result://NofKNQ7q) | 3/5 | May 2026 |
| [Kotaku — Steam adult-content rules & delistings](search-result://vsNxLZiu) | 4/5 | Jul 2025 |
| [PC Gamer (via Yahoo) — payment-processor rule change](search-result://pelIcICc) | 4/5 | Jul 2025 |
| [Polygon — Steam adult-content crackdown](search-result://MUoKJxaj) | 4/5 | Jul 2025 |
| [GamesIndustry.biz — Steam/itch crackdown explainer](search-result://uVX8IyMF) | 4/5 | Jul 2025 |
| [itch.io — official NSFW content update](search-result://UeJmj4y3) | 5/5 | Jul 2025 |
| [GIGAZINE — itch.io adult-content restrictions](search-result://cPM9j1qS) | 3/5 | Jul 2025 |
| [Google Play — inappropriate content policy](search-result://iadIBF3k) | 5/5 | current |
| [WN Hub — adult games market roundtable](search-result://Lhw1RzP2) | 3/5 | 2024 |
| [ThinkImpact — Patreon category statistics](search-result://02I0YaMU) | 3/5 | 2026 |
| [WN Hub — Nutaku market interview](search-result://VfaMIAlo) | 3/5 | 2024 |
| [SpicyGaming — Steam adult sector analysis](search-result://fmzZapb3) | 2/5 | 2025 |
| [NekoNyan — R18 patch portal (industry model)](search-result://xeA89USg) | 4/5 | current |
| [NookGaming — R18 patch guide](search-result://UDjzOXJS) | 3/5 | current |
| [DLsite — creator registration page](search-result://IneVrYe6) | 4/5 | current |
| [Reddit r/gamedev — Steam vs itch fees & adult leniency](search-result://nIDb8Oz9) | 2/5 | 2024 |
| [Tech-Insider — Steam AI disclosure policy analysis](search-result://xycu2xjc) | 2/5 | Jul 2026 |
| [Unanswered.io — Steam AI disclosure guide](search-result://Cr9ifq9a) | 3/5 | 2026 |
| [Remio — Steam AI policy update (efficiency-tool exemption)](search-result://ifaoZuga) | 3/5 | Jan 2026 |
| [LegalMoves — Steam AI policy legal analysis](search-result://hQ6orbWH) | 3/5 | 2026 |
| [Reddit r/gamedev — Steam AI disclosure form update](search-result://2ODDcFc7) | 2/5 | 2026 |
| [Godot Engine — official C# platform support (4.2)](search-result://pCChne8S) | 5/5 | 2023 |
| [DEV.to — Godot vs Unity 2026 architecture guide](search-result://miKSXXxe) | 3/5 | 2026 |
| [Meshy — Godot vs Unity 2026 verdict](search-result://1BVYLMOZ) | 3/5 | 2026 |
| [RocketBrush — Godot vs Unity commercial comparison](search-result://ZgcDMJo7) | 3/5 | 2026 |
| [Tripo3D — engine choice incl. console porting](search-result://9V7keFAd) | 3/5 | 2026 |
| [Kodeco — Godot on Steam Deck](search-result://xZpxfwjp) | 3/5 | 2023 |
| [Reddit r/godot — free Godot deckbuilder course](search-result://dHWgZwHc) | 2/5 | 2024 |
| [GitHub (Acly) — Krita AI Diffusion plugin](search-result://YAzbt99s) | 4/5 | current |
| [Krita AI Diffusion — official site](search-result://YJGmyp8T) | 4/5 | current |
| [SourcePulse — Krita plugin capability summary](search-result://SuukbK39) | 3/5 | current |
| [StraySpark — ComfyUI game asset pipeline playbook](search-result://iUWEq5mQ) | 3/5 | Apr 2026 |
| [StraySpark — Blender MCP agent workflow](search-result://IWXl99nJ) | 3/5 | May 2026 |
| [3D-Agent — Blender MCP ecosystem overview](search-result://phVlN1rR) | 3/5 | 2026 |
| [Medium — ComfyUI anime character consistency stack](search-result://6VLMo22x) | 2/5 | Aug 2026 |
| [ComfyUI.org — anime asset workflows](search-result://zkgmtxSY) | 2/5 | current |
| [Reddit r/aigamedev — LoRA animation pipeline](search-result://xq2aV2Wq) | 2/5 | 2026 |
| [Digital Applied — AI coding agents 2026 comparison](search-result://zEbj7Tkl) | 3/5 | 2026 |
| [Totalum — Cursor vs Claude Code verdict](search-result://scEZca9W) | 3/5 | 2026 |
| [Lushbinary — AI coding agent pricing comparison](search-result://yvBk6NLG) | 3/5 | Jul 2026 |
| [FutureProofing — agent dev workflow distinction](search-result://JCdZCPqo) | 3/5 | 2026 |
| [Springer — Neural-network DDA in a roguelike (BRACIS 2025)](search-result://cKsq4GLj) | 5/5 | 2026 |
| [AAAI (AIIDE) — game balancing via PCG + simulations](search-result://Dm1QkXSW) | 5/5 | 2025 |
| [ACM (FDG) — solution-path heuristics for roguelike difficulty](search-result://2DdPDnkp) | 5/5 | 2024 |
| [ResearchGate — PCGML survey & roguelike PCG](search-result://S7RFtsRA) | 4/5 | 2018–2020 |
| [arXiv — PCG survey incl. LLM integration](search-result://tO9s3v2C) | 5/5 | Oct 2024 |
| [Wikipedia — roguelike deck-building game (genre history)](search-result://W4Vx0Hgt) | 3/5 | current |
| [Wikipedia — dynamic game difficulty balancing](search-result://sCHyzYPe) | 3/5 | current |
| [Reddit r/gamedev — "another deckbuilder?" saturation thread](search-result://4N1ZWe2O) | 2/5 | 2025 |
| [Reddit r/MonsterTrain — MT2 sales estimate thread](search-result://zpoaagRU) | 2/5 | 2025 |
| [ScreenRant — 2025 solo-dev indie successes](search-result://LWfgxr36) | 3/5 | 2025 |

**Conflicts & caveats.** (1) Revenue figures for StS2/MT2 come from Alinea Analytics estimates relayed by press, not Valve; treat as ±20–30%. (2) The "adult games = $250M Steam sector" claim rests on a niche-site analysis; directionally plausible, numerically unverified. (3) Godot C# mobile export status is described inconsistently across sources (official 2023 post: experimental support exists via .NET 8 NativeAOT; community posts: still experimental/limited) — verify against current Godot docs before committing C# on mobile. (4) Market-research CAGR numbers (roguelike 10.8%, anime-mobile 11.5%) are from commercial report vendors; use as directional signals only. (5) Steam AI-disclosure details come from secondary legal/practitioner analyses of Valve's policy text, not Valve's primary documentation in this research.