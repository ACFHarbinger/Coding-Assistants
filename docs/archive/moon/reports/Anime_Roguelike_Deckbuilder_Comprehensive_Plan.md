# Comprehensive Plan and Report: Anime-Style Roguelike Deckbuilder with SFW + Adult Cosmetics

**Document Version:** 1.0  
**Date:** October 10, 2026  
**Prepared for:** Small (1–3 person) team leveraging mathematical optimization, machine learning, and AI-augmented development/art workflows  
**Project Scope:** Cross-platform (desktop-first, then mobile) anime-style roguelike deckbuilder inspired by *Slay the Spire* and *Monster Train*, featuring optional adult cosmetic elements, with deliberate human-in-the-loop AI co-creation for both code and art.

---

## Table of Contents

1. [Executive Summary](#executive-summary)
2. [Market Analysis and Trends](#market-analysis-and-trends)
3. [Game Concept, Design Pillars, and Differentiation](#game-concept-design-pillars-and-differentiation)
4. [Tech Stack Options and Comparison](#tech-stack-options-and-comparison)
5. [Art Production and Learning Workflow (Traditional + Advanced AI)](#art-production-and-learning-workflow-traditional--advanced-ai)
6. [Leveraging Mathematical Optimization and Machine Learning](#leveraging-mathematical-optimization-and-machine-learning)
7. [AI-Augmented Coding and Development Workflow](#ai-augmented-coding-and-development-workflow)
8. [Distribution Platforms, Monetization, and Dual SFW/Adult Strategy](#distribution-platforms-monetization-and-dual-sfwadult-strategy)
9. [Development Roadmap and Timeline](#development-roadmap-and-timeline)
10. [Team Structure, Roles, and Skill Growth](#team-structure-roles-and-skill-growth)
11. [Marketing, Community, and Discovery](#marketing-community-and-discovery)
12. [Risks, Mitigations, and Legal Considerations](#risks-mitigations-and-legal-considerations)
13. [Success Metrics and KPIs](#success-metrics-and-kpis)
14. [Appendices: Resources, Frameworks, and Tools](#appendices-resources-frameworks-and-tools)

---

## Executive Summary

A small team (1–3 people) can realistically ship a commercially viable anime-style roguelike deckbuilder. The genre remains strong with proven multi-million unit successes (*Slay the Spire*, *Balatro*, *Monster Train*), growing market forecasts (roguelite segment ~$1.68B in 2025 toward $3.36B by 2034), and solid anime examples such as *Chrono Ark* (~480k copies, ~$6.7M Steam gross). Adult content represents a high-conversion niche on Steam (estimated $200–250M annual sector) but carries platform and payment-processor risk.

Key advantages for this project:
- Your background in mathematical optimization and machine learning enables superior balance, procedural content, and adaptive systems.
- A deliberate co-creative AI workflow (MCP tools for Krita/Blender + constrained ComfyUI pipelines) multiplies art and code productivity while keeping the human artist/developer in the driver’s seat and supporting deliberate skill growth in digital anime art.
- Desktop-first (Steam) with a clear path to mobile reduces initial complexity.

**Recommended primary path:** Godot 4 (data-driven card framework such as Slay-The-Robot or custom Resources) for rapid desktop vertical slice → Early Access on Steam with SFW core + optional adult cosmetics → mobile evaluation. Parallel adult channels (Nutaku, Patreon, own site) mitigate platform risk.

Success depends on a tight core loop, distinctive visual identity, early wishlist/marketing, and disciplined scope. Outlier success is possible; median outcomes are modest but positive for well-executed titles in this genre.

---

## Market Analysis and Trends

### Genre Size and Growth
- Broader roguelite market: approximately USD 1.68 billion in 2025, forecast to USD 3.36 billion by 2034 (≈8% CAGR in one major report). Deckbuilders noted as one of the faster-growing sub-segments (~12% CAGR in some analyses).
- Steam-specific: Roguelike revenue described as ~$400 million in 2025 (up ~80% year-over-year in trackers), with continued strength into mid-2026.
- Historical note: Deckbuilders have shown higher median sales than many other indie categories.

### Anchor Titles
| Title | Estimated Scale | Notes |
|-------|-----------------|-------|
| Slay the Spire | 10M+ copies multi-platform; Steam base revenue in the high tens of millions | Genre-defining; strong China/Asia sales historically |
| Slay the Spire 2 | Multi-million units in early 2026 Early Access period; very high concurrent peaks | Demonstrates sustained demand |
| Balatro | Multi-million units (5M+ reported); extremely high review scores | Solo-dev outlier; poker twist |
| Monster Train / 2 | Strong sales and positive reception; vertical/multi-floor twist | Direct competitor reference |
| Chrono Ark | ~480k copies, ~$6.7M Steam gross, 90%+ positive | Anime-style party RPG deckbuilder; long Early Access |
| Other notables | Various 100k–200k unit indies in months | Possible with strong hook + marketing |

Anime aesthetics perform well when paired with solid systems (Chrono Ark, various Japanese/Korean titles, gacha-adjacent deckbuilders). Asia-Pacific is a major region for both roguelites and anime-style games.

### Adult Content Segment
- Estimated Steam adult/AO sector: $200–250 million annually in recent years.
- High wishlist-to-purchase conversion rates relative to many genres.
- Volume of AO-tagged titles has grown sharply (hundreds to over a thousand new releases in peak years).
- Risks: Payment-processor pressure has led to delistings/deindexing waves (notably 2025 events on Steam and itch.io). Policies continue to evolve; Valve has refined tags (moving away from broad “NSFW/Mature” toward more descriptive “Sexual Content” etc.) and maintains rules against certain extreme content and live-generated adult AI content.

**Opportunity:** A polished systems-first game with optional adult cosmetics can capture both mainstream deckbuilder players and the dedicated adult audience without forcing the latter as core progression.

### Competitive Landscape
The genre is crowded (thousands of tagged titles). Differentiation via visual identity, mechanical twist, narrative flavor, or systems depth (especially ML-augmented balance and adaptivity) remains viable. Small and solo teams continue to succeed when the core loop is excellent and early discovery is managed.

---

## Game Concept, Design Pillars, and Differentiation

### Core Concept
Anime-style roguelike deckbuilder with:
- Classic run structure: branching procedural map, combat encounters, shops, events, bosses, death-and-reset.
- Card/relic/status systems with deep synergies.
- Distinctive anime visual language (characters, cards, UI, environments).
- Optional adult cosmetic layer (skins, alternate art, gallery, limited scenes) that can be toggled or purchased separately.
- Systems that leverage optimization/ML for balance, procedural generation, and adaptive difficulty/AI.

### Design Pillars
1. **Readable, deep decisions** — Every card choice and run path should feel meaningful (classic StS strength).
2. **Visual charm and consistency** — Anime aesthetic as a primary draw, maintained through disciplined art pipeline.
3. **Replayability via systems** — Build variety, procedural elements, and optional adaptive systems.
4. **Accessible yet skillful** — Approachable for newcomers, deep for optimizers.
5. **Modular content** — Data-driven cards, relics, and events so AI-assisted authoring and balancing scale.

### Differentiation Options (Select 1–2 Primary Hooks)
- **Party / multi-character focus** (Chrono Ark direction): Shared resources, character-specific decks or abilities, light narrative.
- **Spatial / multi-lane combat** (Monster Train direction): Vertical floors, positioning, or grid elements.
- **ML-augmented adaptivity**: Enemy AI that learns player tendencies, dynamic difficulty curves, or optimized encounter generation.
- **Dual presentation**: Full SFW experience + seamless adult cosmetics (outfits, expressions, gallery).
- **High production polish via co-creative AI**: Marketing angle around quality and consistency achieved with modern tools while retaining artistic control.

**Recommended starting hook:** Strong single-character or small-party anime cast with classic energy-based combat + one clear spatial or party twist, plus the adult cosmetics layer as a monetization and audience expander rather than core mechanic.

Adult content should never gate the primary gameplay loop. It functions best as cosmetics, alternate character variants, or optional gallery/rewards.

---

## Tech Stack Options and Comparison

| Criterion | Godot 4 | Unity | Unreal | Custom/Hybrid |
|-----------|---------|-------|--------|---------------|
| Cost / Licensing | Free (MIT) | Free tier + paid at higher revenue | Free below threshold + royalty | Variable |
| Best Fit | 2D, small teams, rapid iteration | Broad platforms, mobile polish, ecosystem | High-end 3D | Maximum control |
| Language | GDScript, C#, C++ | C# | C++, Blueprints | Kotlin, TypeScript, etc. |
| 2D Strength | Excellent (purpose-built) | Good | Possible but heavier | Depends |
| Mobile Path | Supported (Compatibility/Mobile renderers; needs optimization) | Mature (URP, SDKs) | Possible but heavier | Possible |
| AI Coding Friendliness | High (GDScript simple) | High (C#) | Medium | High if familiar |
| Existing Deckbuilder Frameworks | Yes (Slay-The-Robot, tutorials, card frameworks) | Asset Store options | Toolkit exists | Build from scratch |
| MCP / Tool Integration | Emerging | Possible | Possible | Custom |
| Recommendation for this project | **Primary** | Strong alternative | Not ideal for 2D focus | Only if preferred language |

**Primary Recommendation: Godot 4**
- Lightweight editor, fast iteration, zero licensing risk.
- Excellent 2D pipeline ideal for card UI, sprites, and effects.
- Existing open frameworks (e.g., Slay-The-Robot: data-driven cards via JSON, action systems, content packs, relics/artifacts) accelerate development.
- Custom Resources + signals architecture maps well to data-driven design and AI-assisted content authoring.
- Desktop export is solid; mobile export is viable for 2D with attention to draw calls, texture atlases, VRAM compression (ETC2/ASTC), and renderer choice (Compatibility for broad support or Mobile for modern devices).
- Growing MCP ecosystem for engines.

**Alternative: Unity**
- Prefer if prioritizing mature mobile SDKs (ads, IAP, analytics), large asset ecosystem, or ML-Agents integration.
- Heavier editor and potential future licensing considerations.

**Architecture Principles (Any Stack)**
- Fully data-driven cards, relics, enemies, events (JSON, custom Resources, or ScriptableObjects).
- Deterministic simulation harness for automated playtesting and balance.
- Modular action/effect system so new content is mostly data + minimal code.
- Clean separation of rules engine from presentation (enables simulation and future ports).

---

## Art Production and Learning Workflow (Traditional + Advanced AI)

**Goal:** Learn anime-style digital art fundamentals while using advanced AI tools to multiply productivity. Avoid pure one-shot “slot-machine” generation. Keep the artist in the driver’s seat through iterative co-creation.

### Phase 1: Foundations (Ongoing, Parallel to Development)
- Tools: Krita (free, excellent for painting, strong MCP support) as primary; Clip Studio Paint as optional secondary for line art and manga features.
- Daily practice: Anatomy, gesture, faces/eyes/hair, clothing, color theory, lighting, dynamic poses. Structured courses and YouTube series (Krita beginner-to-advanced, anime drawing masterclasses).
- Reference study: Strong anime character design, card frame layouts, UI readability.
- Output goal: Personal style guide, character sheets, and reference libraries that later train or condition generative models.

### Phase 2: Co-Creative MCP Workflow
Existing Krita MCP servers enable an LLM agent to:
- Create/open documents and manage layers.
- Draw shapes, strokes, text, and fills.
- Apply filters and transformations.
- Inspect the canvas (return PNG previews for the agent to “see”).
- Export assets.

**Workflow example:**
1. You sketch rough pose/composition or provide clear direction.
2. Agent executes structured drawing, layer setup, or base coloring inside Krita.
3. You refine lines, anatomy, and expression.
4. Agent assists with secondary elements, variations, or cleanup based on your feedback.
5. Final human polish and export.

Blender MCP servers (highly capable, hundreds of tools) support similar co-creation for 3D reference models, lighting, or assets if needed. Godot MCP options are emerging for direct engine integration.

This mirrors advanced LLM coding workflows: the model handles boilerplate and structured tasks; the human designs architecture, reviews, and iterates.

### Phase 3: Constrained Generative Pipelines (ComfyUI)
- Train a personal style LoRA on your sketches + curated references once sufficient material exists.
- Use ControlNet (pose/OpenPose, depth, Canny edges) for structural control.
- Use IP-Adapter for character identity consistency across poses and outfits.
- Generate under tight constraints → import to Krita for human selection, line correction, and final paint-over.
- Batch character expressions, outfit variants, and card illustrations while maintaining consistency.

**Pipeline sketch:**
Character sheet → Style LoRA + Pose ControlNet → Candidate generations → Human curation → Krita refinement → Engine-ready sprites/UI.

### Asset Pipeline for the Game
- Consistent character turnarounds and expression sheets.
- Card frame system with modular art.
- Enemy silhouettes and intent icons.
- UI that remains readable at various resolutions (desktop and future mobile).
- Version-controlled style guide, LoRAs, and key references.
- Adult cosmetics as alternate layers or separate asset packs (easy to toggle or DLC).

**Learning outcome:** Progressive skill growth. Early prototypes use heavier assistance; later content shows increasing personal authorship. The process itself becomes a documented apprenticeship in modern anime digital art.

---

## Leveraging Mathematical Optimization and Machine Learning

Your background is a genuine differentiator. Apply it early and instrument the game so simulations are cheap and reproducible.

### High-Value Applications
1. **Balance and Economy Optimization**
   - Deterministic combat simulator (same rules engine as the game).
   - Evolutionary algorithms, Bayesian optimization, or simple search to tune card numbers, energy costs, relic powers, and enemy curves.
   - Target metrics: win rates by archetype, build diversity, run length distribution, decision meaningfulness.
   - Literature and practice exist on simulation-driven balancing and PCG via RL.

2. **Procedural Content Generation**
   - Seeded map generation, event weighting, relic/shop pools.
   - Offline optimization of generation parameters so content remains interesting and balanced.

3. **Adaptive Systems**
   - Lightweight models for dynamic difficulty or enemy intent selection based on observed player performance.
   - Start simple (rule-based or small ML models) and expand.

4. **Analytics and Meta**
   - Offline analysis of run data for difficulty spikes, retention predictors, or content performance.
   - Later: optional telemetry.

5. **Content Authoring Assistance**
   - Use models to propose card effect combinations or event text; human filters and balances.

**Implementation approach:** Build the simulation harness in the first months. Export card data to a format easily consumed by Python (or native) optimizers. Run large batches overnight or on cloud instances. Feed results back into the data files.

---

## AI-Augmented Coding and Development Workflow

Treat LLMs as pair programmers and force multipliers, not autonomous replacements.

- **Architecture and design:** Discuss systems, patterns, and trade-offs in chat; implement decided patterns.
- **Boilerplate and scaffolding:** Generate data classes, action systems, UI bindings, save/load, test harnesses.
- **Feature implementation:** Describe a designed system; generate initial code; review, edit, and test.
- **Debugging and refactoring:** Provide error context or desired structure.
- **Tools:** Cursor, Claude Code, Grok, or similar with full repository context. CLI agents for direct file edits when appropriate. Prefer reviewing diffs.

**Best practices:**
- Data-driven design so content is mostly declarative.
- Strong typing / clear interfaces where possible.
- Automated tests and the simulation harness as safety nets.
- Version control everything; small, reviewable commits.
- Document architectural decisions so future AI sessions have context.

This workflow accelerates development while building deeper understanding of the codebase and game systems.

---

## Distribution Platforms, Monetization, and Dual SFW/Adult Strategy

### Platform Options
| Platform | Role | Notes | Adult Suitability |
|----------|------|-------|-------------------|
| Steam | Primary desktop | Strong discovery, genre audience, Early Access | Age-gated; descriptive tags; careful policy compliance; dual builds possible |
| Nutaku | Adult-focused | Actively accepts submissions; publishes on Steam as well | Strong fit for uncensored or adult-focused versions |
| itch.io | Secondary / demo | Flexible but higher payment-processor risk historically | Possible with caution |
| Own site + Patreon | Early access, cosmetics, community | Direct relationship; lower platform cut | Excellent for exclusive adult content and supporters |
| Google Play / App Store | Later mobile | Strict on adult content | SFW version primarily; cosmetics may need restriction |
| Other | Epic, console later | Secondary | Evaluate after Steam success |

### Recommended Dual Strategy
- **Core game:** Fully enjoyable SFW experience on Steam.
- **Adult layer:** Optional cosmetics, alternate art packs, or a separate uncensored build/DLC. Sell via Steam (where policy allows), Nutaku, Patreon, or own store.
- Age gates, clear store-page descriptions, and compliance with each platform’s rules.
- Monitor policy changes; maintain ability to ship SFW-only if needed.

### Monetization Model
- Premium base game ($15–25 typical range).
- Cosmetic DLC or adult unlock packs.
- Possible soundtrack, expansions, or supporter tiers.
- Avoid heavy F2P/gacha for a small team unless deliberately choosing live-ops complexity.

Steam wishlists remain the strongest early success predictor. Adult titles often show higher conversion rates once discovered.

---

## Development Roadmap and Timeline

**Assumptions:** 1–3 people, part-time or full-time mix, desktop-first.

### Phase 0: Setup (Weeks 1–4)
- Finalize engine (Godot 4 recommended) and basic project structure.
- Set up version control, art tools (Krita + MCP), ComfyUI environment, and simulation skeleton.
- Define style guide, 2–3 character concepts, and core loop design document.
- Begin daily art fundamentals practice.

### Phase 1: Vertical Slice (Months 1–4)
- Core loop: map → combat (20–40 cards) → rewards → death/reset.
- Data-driven card/relic system.
- Basic UI, card presentation, and placeholder art evolving to first assisted assets.
- Initial simulation harness for balance probes.
- Internal playable build.

### Phase 2: Content Expansion and Public Demo (Months 4–9)
- Expand content (more cards, enemies, relics, events, one mechanical twist).
- Art pipeline producing consistent character and card assets.
- Optimization/ML tooling for balance passes.
- Public demo (Steam Next Fest candidate).
- Steam page, wishlist campaign, Discord, and basic marketing.

### Phase 3: Early Access Launch (Months 9–15)
- Polish, additional content, balance driven by simulation + player data.
- Dual SFW/adult preparation.
- Marketing push and launch on Steam (and parallel adult channels).
- Post-launch support and iteration.

### Phase 4: Post-EA / 1.0 and Mobile Evaluation
- Full content, expansions, or 1.0 release.
- Mobile port assessment (Godot export or Unity if needed).
- Continued art skill growth and potential content updates.

**Scope control:** Ship a polished core experience first. Additional characters, modes, or deep narrative can come later.

---

## Team Structure, Roles, and Skill Growth

**1-person:** You handle systems, code (AI-augmented), art direction + production (co-creative), balance, and marketing. Prioritize ruthlessly.

**2-person:** Split systems/code vs. art direction + content, or systems vs. design/balance. Shared AI workflows.

**3-person:** Systems/programming, art, design/balance/marketing. Still lean.

**Skill growth tracks:**
- Programming: Deepen engine knowledge and systems design while using AI for acceleration.
- Art: Structured daily practice + co-creative MCP/ComfyUI workflows → progressive ownership of final assets.
- Design/balance: Apply optimization/ML methods; study successful titles.

Document processes so knowledge compounds.

---

## Marketing, Community, and Discovery

- Steam page early with strong capsule art and trailer (even early footage).
- Wishlist campaigns and Steam Next Fest / festival demos.
- Discord for feedback and community.
- Targeted outreach to anime, deckbuilder, and roguelike communities (Reddit, Discord servers, streamers, YouTubers in the niche).
- Process transparency (devlogs showing art co-creation or balance systems) can build interest.
- Adult audience channels: Patreon, specialized forums, Nutaku presence.

Visual identity and a clear hook are critical for standing out in a crowded tag.

---

## Risks, Mitigations, and Legal Considerations

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Market saturation | High | Medium | Distinctive art + systems depth + early marketing |
| Adult content platform restrictions | Medium | High | Dual SFW/adult builds; multiple channels; policy monitoring |
| Art consistency / quality | Medium | High | Style guide, LoRA/ControlNet constraints, human polish, progressive skill |
| Scope creep | High | High | Strict vertical-slice discipline; data-driven content |
| Balance difficulty | Medium | Medium | Simulation harness + optimization from day one |
| Small-team burnout | Medium | High | Sustainable pace, automation, clear milestones |
| AI disclosure / policy | Low–Medium | Low | Steam requires disclosure of generative AI used in content; pre-rendered assisted assets are generally acceptable; live generation has stricter rules |
| Legal (content, IP) | Low | High | Original designs; proper age ratings; clear ToS for any user content |

**Steam AI notes (as of 2026):** Generative AI used for game content generally requires disclosure. Behind-the-scenes tools may have lighter requirements. Live-generated adult content is prohibited. Plan for clear disclosure of assisted asset production.

---

## Success Metrics and KPIs

**Early:**
- Vertical slice playable and fun (internal + external playtests).
- Steam wishlists (target thousands before launch; higher is better).
- Demo engagement and feedback quality.

**Launch / EA:**
- Review score (aim 80%+).
- Sales velocity and revenue.
- Retention / average playtime.
- Community activity.

**Longer-term:**
- Total units and revenue.
- Mobile port viability.
- Personal skill growth in art and systems.
- Ability to continue development sustainably.

Median indie outcomes are modest; strong execution in this genre can exceed that. Treat the first title as both commercial product and skill-building vehicle.

---

## Appendices: Resources, Frameworks, and Tools

### Frameworks and Starting Points
- Godot: Slay-The-Robot (comprehensive data-driven deckbuilder framework), various tutorial series and card frameworks.
- Unity: Asset Store deckbuilder toolkits if chosen.

### Art Tools
- Krita (primary, free, MCP support).
- Clip Studio Paint (optional, strong for line/manga).
- ComfyUI + ControlNet, IP-Adapter, custom LoRAs.
- Existing Krita and Blender MCP servers for agent co-creation.

### AI Coding Tools
- Cursor, Claude Code, Grok, and similar repository-aware agents.
- Local or cloud models for specific tasks.

### Learning Resources
- Structured Krita courses and anime drawing series.
- Study of successful titles (Slay the Spire, Monster Train, Chrono Ark) for systems and presentation.
- Papers and articles on simulation-driven balancing and PCG via RL.

### Key Data Sources Referenced
- Market reports on roguelite/roguelike segments.
- Steam analytics and title-specific estimates (Gamalytic, industry trackers).
- Platform policy updates and adult content analyses.

---

**Conclusion**

This project combines a proven, still-growing genre with a distinctive anime aesthetic, optional high-conversion adult cosmetics, and unique leverage of your optimization/ML expertise plus modern co-creative AI workflows. The recommended path (Godot 4 desktop-first, data-driven systems, dual distribution, deliberate art skill growth) is realistic for a 1–3 person team.

Success requires disciplined scope, an excellent core loop, early discovery efforts, and consistent execution of the art and balance pipelines. The same process that ships the game also advances your skills in digital anime art and AI-augmented creation—keeping you in the driver’s seat throughout.

Start with the vertical slice and simulation harness. Everything else compounds from a fun, playable foundation.
