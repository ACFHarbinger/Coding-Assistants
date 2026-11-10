# Anime-Style Roguelike Deckbuilder: Full Development, Market, and AI-Production Plan

**Prepared for:** A 1–3 person independent team  
**Primary product:** Desktop-first, later mobile, anime-style roguelike deckbuilding game  
**Creative references:** *Slay the Spire*, *Monster Train*, *Balatro*  
**Special constraints:** SFW core game, optional adult cosmetic content; AI-assisted programming and art; artist-in-the-loop workflow; leverage mathematical optimization and machine-learning expertise.

---

## 1. Executive Summary

This plan recommends building a **premium, single-player, turn-based roguelike deckbuilder for PC first**, with a carefully scoped anime visual identity, optional adult cosmetic content, and a mobile version after PC validation.

The recommended approach is:

- **Engine:** Godot 4, using GDScript for rapid iteration and C# for performance-sensitive systems.
- **Primary storefront:** Steam.
- **Initial price:** $12.99–$16.99, with a launch discount.
- **Scope at Early Access:** 2–3 playable characters, 3 acts, roughly 150+ cards, 40+ relics, multiple bosses, and a complete run loop.
- **Adult content:** Modular, optional, age-gated DLC or patch; never required for core progression.
- **AI strategy:** AI as a disciplined production layer for code, balance simulation, asset variants, documentation, and QA—not as an uncontrolled prompt-to-asset pipeline.
- **Differentiation:** Use the founder’s optimization/ML background to create a game with visible probability manipulation, rigorous balance tooling, and possibly adaptive-but-fair difficulty systems.

The market opportunity is real but competitive. Roguelikes generated approximately **$400 million in Steam gross revenue in 2025**, up about 80% year over year, and the genre was tracking near **$500 million between January and mid-May 2026**. However, only about **2.99% of all 2025 Steam releases reached 1,000 reviews**, while roguelike deckbuilders had a better—but still challenging—**5.1%** success rate. The plan therefore prioritizes a narrow scope, a distinctive hook, early audience building, and disciplined production.

---

## 2. Strategic Thesis

### 2.1 Core thesis

A small team should not attempt to out-produce *Slay the Spire 2*, *Monster Train 2*, or *Balatro*. Instead, it should build a **smaller, sharper, more distinctive game** that succeeds through:

1. A clear mechanical identity.
2. Strong readability and game feel.
3. A compact but memorable anime cast.
4. High-quality UI and card presentation.
5. Fast, transparent balance iteration.
6. A community-first Steam launch strategy.
7. Optional cosmetic monetization rather than predatory monetization.

### 2.2 Why this genre fits the team

A roguelike deckbuilder is unusually well suited to a technically strong but art-inexperienced founder because:

- The core product can be prototyped with placeholder art.
- Combat is turn-based, making implementation and debugging tractable.
- Balance can be tested through automated simulation.
- Card effects can be represented as data, enabling scalable content creation.
- AI can assist with code, content drafts, testing, and asset production.
- The game does not require real-time netcode, large open worlds, or expensive 3D production.

### 2.3 The central product bet

The recommended product bet is:

> **A stylish anime roguelike deckbuilder where the player does not merely draw cards—they understand, manipulate, and exploit probability.**

Possible framing: the player is a “fate gambler,” “probability witch,” “chaos mathematician,” or “arcane strategist” who can inspect odds, reroll outcomes, stack probability modifiers, and turn apparent randomness into a solvable optimization problem.

This creates a natural bridge between the founder’s technical strengths and the game’s fantasy.

---

## 3. Market Analysis

### 3.1 Genre size and growth

The broader roguelike/roguelite market is substantial and growing. One market estimate valued the global roguelike games market at **$1.36 billion in 2025**, projected to reach **$2.83 billion by 2034**, an 8.5% CAGR. A separate estimate valued the roguelite market at **$1.68 billion in 2025**, projected to reach **$3.36 billion by 2034**, an 8.0% CAGR.

On Steam specifically, roguelikes generated approximately:

| Metric | Estimate |
|---|---:|
| 2025 Steam gross revenue | ~$400 million |
| Year-over-year growth, 2024 to 2025 | ~80% |
| Revenue trend, January–mid-May 2026 | ~$500 million |
| New roguelike Steam releases, 2025 | ~1,562 titles |
| Prior-year release count, 2024 | ~1,601 titles |

These figures indicate a large and active market, but also intense competition.

### 3.2 Deckbuilder-specific signals

The roguelike deckbuilder niche remains commercially important:

- *Slay the Spire* remains a benchmark title, with a reported 97% positive review rating and long average playtime.
- *Slay the Spire 2* reportedly launched in Early Access with a 10-person team, sold 4.6 million copies in two weeks, and generated about $92 million on Steam.
- *Balatro* passed 5 million copies by January 2025.
- *Monster Train 2* reportedly reached about 18,500 concurrent players shortly after its May 2025 launch.

These successes prove demand, but they also raise the bar for presentation, polish, and systemic depth.

### 3.3 Competitive reality

The genre is not empty. A new entrant must compete against:

| Competitor | Strength | Implication |
|---|---|---|
| *Slay the Spire* / *Slay the Spire 2* | Deep card synergy, polished progression, massive brand recognition | Avoid being a direct clone |
| *Monster Train* / *Monster Train 2* | Multi-lane combat, strong fantasy identity | Find a different combat structure or fantasy |
| *Balatro* | Elegant poker-based rules, addictive scoring loops | Focus on clarity and immediate feedback |
| *Inscryption* | Strong narrative/horror identity | Consider narrative identity, but do not over-scope |
| *Loop Hero*, *Vault of the Void*, *Dicey Dungeons* | Distinct mechanical twists | A twist alone is not enough; execution matters |

### 3.4 Pricing trends

Median launch prices for roguelike deckbuilders have compressed substantially:

| Period | Median launch price |
|---|---:|
| 2020 | $17.99 |
| 2022–2025 | $9.99 |
| 2026 year-to-date | ~$9.50 |

Most new releases launch under $15. This suggests that a new small-team title should not assume a $25–$30 price point unless it offers exceptional production value, strong brand awareness, or a major innovation.

**Recommended pricing:**

- **Early Access:** $12.99–$14.99.
- **1.0 launch:** $14.99–$16.99.
- **Launch discount:** 10–20%.
- **Cosmetic DLC:** $2.99–$7.99.
- **Adult cosmetic DLC/patch:** $4.99–$9.99, depending on volume and production quality.

### 3.5 Success-rate context

In 2025, 20,282 games released on Steam and 608 reached 1,000 reviews, a 2.99% success rate. Roguelike deckbuilders had a 5.1% success rate by that measure, roughly 70% better than the platform-wide average.

This does **not** mean the genre is easy. It means the genre has a stronger base rate than many categories—but still requires excellent execution, marketing, and differentiation.

### 3.6 Market implications

| Market fact | Strategic response |
|---|---|
| Strong genre revenue | The category can support premium indie games |
| High competition | Need a visible hook within the first five minutes |
| Price compression | Target $10–$17, not $25+ |
| Established leaders | Do not clone; differentiate through mechanics, fantasy, and presentation |
| AI disclosure normalized | Use AI carefully and disclose player-facing generative content |
| Adult-content volatility | Keep explicit content modular and separable |

---

## 4. Product Vision

### 4.1 One-sentence pitch

**“A stylish anime roguelike deckbuilder where you bend probability itself—turning chaotic card draws, enemy behavior, and dungeon events into a solvable system.”**

### 4.2 Player fantasy

The player is not simply a card battler. They are a **strategist of fate**: someone who sees the hidden mathematics of the dungeon and learns to exploit it.

Possible fantasy names:

- The Probability Witch
- The Fate Gambler
- The Chaos Cartographer
- The Oracle of Broken Odds
- The Arcane Actuary
- The Entropy Duelist

### 4.3 Core pillars

1. **Readable depth**  
   Every mechanic should be understandable in seconds but reward mastery over dozens of runs.

2. **Meaningful choices**  
   Card picks, relics, routes, shops, and combat decisions should create tension.

3. **Visible probability**  
   The game should make randomness legible without removing tension.

4. **Expressive anime identity**  
   Characters, animations, UI, and card art should create a memorable visual brand.

5. **Fair challenge**  
   Difficulty should come from decisions and adaptation, not opaque RNG punishment.

6. **Respectful optional adult content**  
   Adult material should be cosmetic, opt-in, age-gated, and separable from the core game.

### 4.4 Target audience

Primary audience:

- PC players aged 18–40.
- Fans of roguelikes, deckbuilders, turn-based strategy, and anime aesthetics.
- Players who enjoy optimizing systems, discovering synergies, and mastering runs.
- Players who appreciate stylish character-driven games.

Secondary audience:

- Mobile strategy players, after the PC version is proven.
- Adult-content consumers interested in tasteful cosmetic DLC.
- Streamers and content creators who enjoy high-variance, highlight-friendly runs.

### 4.5 Non-goals

Do **not** attempt the following in version 1:

- Multiplayer or co-op.
- Open-world exploration.
- Fully voiced narrative campaign.
- 3D character models.
- Live-service seasonal battle pass.
- Pay-to-win mechanics.
- Mobile-first UI.
- Console launch at the same time as PC.
- Massive card pools at the expense of balance and polish.

---

## 5. Game Design Plan

### 5.1 Core loop

The core loop is:

1. Choose a route on the run map.
2. Enter an encounter.
3. Draw and play cards.
4. Use probability-manipulation mechanics.
5. Earn cards, relics, gold, or other rewards.
6. Make deck-building decisions.
7. Face increasingly difficult encounters.
8. Defeat the act boss.
9. Repeat across acts.
10. Unlock meta-progression and new strategies.

### 5.2 Combat model

Recommended combat model:

- Turn-based, card-driven combat.
- Player has energy, hand, draw pile, discard pile, and exhaust pile.
- Enemies telegraph intents.
- Statuses and buffs create synergies.
- Encounters are designed around archetypal challenges: burst damage, defense, attrition, scaling, control, and resource denial.

### 5.3 Probability-manipulation mechanics

This is the proposed differentiating system. Options include:

| Mechanic | Description | Design value |
|---|---|---|
| **Odds Insight** | Player can inspect exact probabilities for draws, enemy actions, or event outcomes | Makes RNG readable |
| **Fate Tokens** | Spend tokens to reroll draws, enemy intents, or reward choices | Adds strategic resource management |
| **Weighted Deck** | Cards can gain temporary weight, changing draw probability | Creates deckbuilding depth |
| **Certainty** | Convert a probabilistic outcome into a guaranteed one at a cost | Powerful but expensive |
| **Entropy** | A resource that rises with randomness exploited; high entropy unlocks powerful effects but increases risk | Risk/reward tension |
| **Parallel Outcomes** | Preview two possible outcomes and choose one | Strong decision-making mechanic |
| **Cursed Certainty** | Guarantee an outcome but receive a drawback | Creates dramatic decisions |
| **Probability Banking** | Store unused luck for later turns | Rewards long-term planning |

**Recommended starting mechanic:** **Fate Tokens + Odds Insight.**

The player sees important probabilities and can spend Fate Tokens to alter them. This is easy to understand, visually expressible, mechanically deep, and naturally aligned with the game’s fantasy.

### 5.4 Character archetypes

Launch with **two or three characters**, not five or more.

| Character | Fantasy | Core mechanic | Player fantasy |
|---|---|---|---|
| **The Oracle** | Sees probability | Fate Tokens, rerolls, prediction | Control and foresight |
| **The Gambler** | High-risk high-reward | Gambling, coin flips, jackpot effects | Explosive swings |
| **The Weaver** | Manipulates probability threads | Card weighting, deck ordering, draw manipulation | Deck engineering |
| **The Hexer** | Curses enemies and events | Curses, misfortune, enemy debuffs | Control and attrition |
| **The Duelist** | Precision and certainty | Guaranteed hits, combo chains, exact-value effects | Consistency and mastery |

**Recommended launch cast:**

1. **The Oracle** — accessible, probability-focused, good tutorial character.
2. **The Gambler** — high variance, streamer-friendly.
3. **The Weaver** — advanced deck-manipulation character, added later if needed.

### 5.5 Card design principles

- Every card should answer: “When would I take this, and when would I not?”
- Avoid cards that are strictly better versions of other cards.
- Design around decisions, not raw numbers.
- Make effects readable at a glance.
- Use consistent terminology.
- Limit launch card pool to a manageable, high-quality set.
- Test every card against the simulation harness.

### 5.6 Relic design

Relics should alter strategy, not merely provide stats.

Examples:

- Gain a Fate Token whenever you would draw a duplicated card.
- Your first card each combat is guaranteed.
- Enemy intents become visible one turn earlier.
- Rerolled rewards have a chance to become rare.
- Gambling effects have improved odds but increase Entropy.

### 5.7 Meta-progression

Use meta-progression to create early motivation without invalidating player skill.

Good options:

- Unlock new cards.
- Unlock relics.
- Unlock alternate starting bonuses.
- Unlock challenge modifiers.
- Unlock cosmetic outfits.
- Unlock lore entries.
- Unlock higher difficulty ascension levels.

Avoid:

- Permanent stat boosts that make the game trivial.
- Time-gated progression.
- Paid power advantages.
- Excessive grind.

### 5.8 Difficulty model

Use layered difficulty:

1. **Base difficulty:** fair, learnable, welcoming.
2. **Ascension levels:** optional modifiers for experienced players.
3. **Challenge runs:** weekly seeded runs or modifiers.
4. **Adaptive tuning:** internal ML/analytics-informed difficulty adjustment, only if it improves fairness.

Do **not** ship invisible adaptive difficulty at launch. Players often perceive it as unfair even when it is mathematically beneficial.

---

## 6. Technical Architecture

### 6.1 Recommended engine: Godot 4

Godot 4 is the recommended engine because it offers:

- Strong 2D support.
- Lightweight runtime.
- Desktop and mobile export paths.
- Open-source licensing.
- Fast iteration.
- GDScript for gameplay prototyping.
- C# support for more structured systems.
- Good fit for a small team building a UI-heavy, turn-based game.

### 6.2 Recommended language strategy

| Layer | Language | Reason |
|---|---|---|
| Gameplay scripts | GDScript | Fast iteration, engine-native |
| Simulation core | C# or GDScript | C# preferred for testability and tooling |
| Tools | Python | Balance analysis, data validation, asset pipelines |
| Backend, if needed later | TypeScript/Node.js or Python/FastAPI | Only add when required |
| Data definitions | JSON, TOML, or SQLite | Data-driven content authoring |

### 6.3 Recommended project structure

```text
/game
  /src
    /core
      combat
      cards
      relics
      enemies
      maps
      events
      save
    /ui
      hud
      card_ui
      menus
      map_ui
    /art
      characters
      cards
      relics
      enemies
      ui
      vfx
    /audio
      music
      sfx
    /data
      cards
      relics
      enemies
      encounters
      maps
      localization
  /tools
    balance_simulator
    card_validator
    asset_pipeline
    telemetry_analyzer
  /tests
    unit_tests
    integration_tests
    balance_tests
```

### 6.4 Deterministic simulation core

The most important technical decision is to build a **deterministic game simulation core**.

This means:

- Combat state is fully represented in data.
- All randomness comes from seeded random-number generators.
- Presentation is separated from simulation.
- A run can be reproduced exactly from its seed.
- Automated agents can play the game.
- Bugs can be reproduced from saved seeds.
- Balance experiments can run at scale.

### 6.5 Card effect system

Avoid hardcoding every card effect.

Use a **card effect DSL** or structured effect schema:

```json
{
  "id": "thread_of_fate",
  "name": "Thread of Fate",
  "cost": 1,
  "type": "skill",
  "rarity": "uncommon",
  "effects": [
    {
      "type": "gain_resource",
      "resource": "fate_token",
      "amount": 1
    },
    {
      "type": "draw_cards",
      "amount": 1
    }
  ],
  "tags": ["fate", "draw"]
}
```

This enables:

- AI-assisted content drafting.
- Automated validation.
- Balance analysis.
- Localization.
- Mod support later.
- Faster iteration.

### 6.6 Save system

Requirements:

- Versioned save format.
- Migration support.
- Cloud-save compatibility.
- Corruption-resistant writes.
- Seed preservation.
- Run replay support.
- Settings separation from run state.

### 6.7 Testing strategy

| Test type | Purpose |
|---|---|
| Unit tests | Card effects, combat rules, resource systems |
| Integration tests | Full encounter resolution, save/load, UI-state transitions |
| Simulation tests | Thousands of automated runs |
| Regression tests | Ensure patches do not break prior seeds |
| UI tests | Critical flows and resolution scaling |
| Performance tests | Load times, memory, mobile frame rate |

### 6.8 Development tooling

- **Version control:** Git.
- **Large files:** Git LFS.
- **Issue tracking:** Linear, GitHub Projects, or Notion.
- **CI/CD:** GitHub Actions.
- **Build targets:** Windows, macOS, Linux; later Android and iOS.
- **Analytics:** Privacy-conscious telemetry during playtests.
- **Crash reporting:** Sentry or equivalent.
- **Documentation:** Markdown in-repo, plus a design wiki.

---

## 7. Mathematical Optimization and ML Plan

### 7.1 Balance simulator

Build a simulator early.

It should be able to:

- Play full runs automatically.
- Use heuristic or AI-controlled policies.
- Test specific decks.
- Measure win rates.
- Measure card and relic pick rates.
- Identify dominant strategies.
- Detect unreachable or useless content.
- Generate balance reports.

### 7.2 Optimization techniques

| Technique | Use case |
|---|---|
| Monte Carlo simulation | Estimate win rates and variance |
| Genetic algorithms | Discover powerful deck combinations |
| Bayesian optimization | Tune numerical card/relic parameters |
| Reinforcement learning | Discover emergent strategies |
| Multi-objective optimization | Balance power, fun proxies, complexity, and variety |
| Constraint solving | Ensure encounters are beatable and content is reachable |
| Clustering | Identify redundant cards and archetype gaps |

### 7.3 Metrics to track

| Metric | Why it matters |
|---|---|
| Win rate | Core balance signal |
| Average run length | Pacing and difficulty |
| Card pick rate | Identifies dead or dominant cards |
| Relic pick rate | Identifies dead or dominant relics |
| Boss clear rate | Difficulty calibration |
| First-run completion | Onboarding quality |
| D1/D7/D30 retention | Long-term engagement |
| Session length | Fun and pacing |
| Churn point | Where players quit |
| Refund rate | Potential clarity or quality issue |
| Review sentiment | Qualitative balance and UX signal |

### 7.4 ML feature roadmap

| Phase | ML feature | Shipped to players? |
|---|---|---|
| Prototype | Automated playtester | No |
| Vertical slice | Balance anomaly detection | No |
| Demo | Funnel analytics | No |
| Early Access | Churn analysis | No |
| Early Access | Card clustering | No |
| 1.0 | Optional adaptive difficulty | Only if proven and transparent |
| Post-1.0 | Personalized challenge recommendations | Optional |

### 7.5 Ethical ML constraints

- Do not manipulate players into spending.
- Do not use dark patterns.
- Do not create unfair difficulty behind the scenes.
- Do not use player data without clear consent.
- Do not train on private player data without permission.
- Keep adaptive systems explainable and bounded.

---

## 8. AI-Assisted Programming Workflow

### 8.1 Philosophy

AI should operate like a **junior collaborator with instant recall**, not an autonomous creative director.

The human remains responsible for:

- Product vision.
- Architecture.
- Game feel.
- Balance intent.
- Final code review.
- Merging.
- Shipping decisions.

### 8.2 Programming automation tiers

| Tier | Use case | Human involvement |
|---|---|---|
| **Question assistant** | Explain APIs, debug errors, review designs | High |
| **Boilerplate generator** | Generate UI scaffolding, save systems, data classes | Medium |
| **Pattern implementer** | Implement a specified architecture or feature | Medium |
| **Test writer** | Generate unit and integration tests | Medium |
| **Refactoring assistant** | Improve structure without changing behavior | Medium |
| **Autonomous tester** | Run simulations and report anomalies | Low |
| **Content drafter** | Draft card text, encounter ideas, balance variants | High review |
| **Full feature generator** | Generate a complete feature from a detailed specification | High review |

### 8.3 Recommended AI coding stack

| Need | Tool options |
|---|---|
| IDE assistance | Cursor, VS Code + GitHub Copilot, Zed |
| CLI agents | Claude Code, Codex CLI, Aider, OpenCode |
| Local models | Ollama, LM Studio, llama.cpp |
| Cloud models | Claude, GPT, Gemini |
| Repository context | MCP-enabled file-system and Git servers |
| Testing | pytest, Godot headless tests, custom simulation harness |
| CI | GitHub Actions |

### 8.4 Coding workflow

1. Write a short design specification.
2. Define data schemas and interfaces.
3. Ask AI to propose an implementation plan.
4. Review the plan manually.
5. Have AI generate code against tests.
6. Run tests and the game.
7. Review the diff.
8. Refactor and commit.
9. Add the feature to the changelog.
10. Update documentation.

### 8.5 Rules for safe AI coding

- Never let AI commit directly to `main`.
- Require tests for gameplay logic.
- Review all save, security, and economy-related code.
- Keep architecture documents current.
- Use small, well-defined tasks.
- Avoid accepting large unreviewed diffs.
- Track AI-generated code in pull requests.
- Use deterministic simulation tests for balance-critical logic.

---

## 9. AI-Assisted Art Workflow

### 9.1 Philosophy

The goal is not to replace the artist. The goal is to create a **human-directed, AI-accelerated production pipeline**.

The artist—or artist-developer—remains responsible for:

- Creative direction.
- Composition.
- Anatomy and style correction.
- Color language.
- Character identity.
- Final approval.
- Ethical and legal review.

AI assists with:

- Reference exploration.
- Thumbnail variations.
- Color studies.
- Pose exploration.
- Background drafts.
- Texture and pattern generation.
- Layer preparation.
- Batch export.
- Asset QA.

### 9.2 Anti-slot-machine workflow

Avoid this workflow:

> Prompt → generate 50 images → pick one → ship it.

Instead, use this workflow:

1. Define intent.
2. Collect references.
3. Sketch thumbnails.
4. Generate constrained variations.
5. Select and edit.
6. Redraw or paint over.
7. Validate against the style guide.
8. Finalize and document.

### 9.3 Asset production pipeline

```text
Creative brief
   ↓
Reference board
   ↓
Human thumbnails / composition
   ↓
AI variation pass
   ↓
Human selection
   ↓
Krita cleanup / repaint
   ↓
Style QA
   ↓
Export layers
   ↓
Game integration
   ↓
Human final approval
```

### 9.4 Krita-centered workflow

Krita should be the central 2D tool.

Use it for:

- Character illustration.
- Card art.
- UI painting.
- Texture work.
- Animation frames.
- Layered asset preparation.
- Final cleanup.

Krita MCP integrations can allow AI agents to interact with a running Krita instance, including creating canvases, painting strokes, drawing shapes, filling areas, setting colors and brushes, exporting images, and performing document operations.

### 9.5 Blender-centered workflow

Blender is optional but useful for:

- Background perspective mockups.
- Props and environmental references.
- Grease Pencil animation tests.
- Lighting studies.
- 3D-assisted card backgrounds.
- VFX reference.

Blender MCP-style integrations can support agent-driven scene setup, material work, Grease Pencil drawing, keyframes, and rendering.

### 9.6 MCP-enabled agent workflow

A practical MCP setup could include:

| MCP server | Purpose |
|---|---|
| Filesystem MCP | Read/write project files |
| Git MCP | Inspect diffs, branches, history |
| Krita MCP | Create/edit/export layered art |
| Blender MCP | Scene setup, Grease Pencil, renders |
| Godot MCP / custom bridge | Scene inspection, node creation, script editing |
| Image-generation MCP | Generate references or draft layers |
| Asset-register MCP | Record provenance and licensing |

### 9.7 Example asset request

Instead of:

> “Make an anime witch card art.”

Use:

> “Create three thumbnail variations for *Thread of Fate*, a Skill card for The Oracle.  
> Composition: close-up bust, character facing left, glowing thread connecting two floating cards.  
> Palette: indigo, violet, gold, near-black.  
> Style: clean anime line art, soft cel shading, high readability at card size.  
> Constraints: no text, no watermark, leave upper-right area clear for card UI.  
> Output: 1024x1024 drafts.  
> Then create a Krita file with reference, sketch, color, line, and effect layers.”

The human then selects, repaints, and finalizes.

### 9.8 AI art policy

- Track every AI-assisted asset.
- Record model, version, prompt, references, edits, and final usage.
- Do not imitate a specific living artist.
- Do not generate real-person likenesses.
- Do not use AI-generated assets without review.
- Disclose player-facing generative AI content where required.
- Avoid live-generated adult content.
- Prefer human-finalized art for characters, marketing, and store assets.

---

## 10. Art Direction

### 10.1 Visual identity

The game should feel:

- Stylish.
- Readable.
- Slightly mystical.
- Modern anime-inspired.
- High-contrast.
- Elegant rather than overly busy.

### 10.2 Recommended palette

A strong starting palette:

- **Primary:** Deep indigo.
- **Secondary:** Violet.
- **Accent:** Gold.
- **Highlight:** Cyan or magenta.
- **Base UI:** Near-black charcoal.
- **Text:** Warm off-white.

### 10.3 Character art rules

- Clear silhouettes.
- Strong facial readability.
- Consistent eye style.
- Controlled detail density.
- Distinct costume shapes.
- Readable expressions.
- Consistent proportions across portraits, cards, and UI.

### 10.4 Card art rules

- One clear focal subject.
- Strong value contrast.
- Readable at small size.
- Minimal background clutter.
- Consistent framing.
- Color-coded rarity or card type.
- Space reserved for UI overlays.

### 10.5 UI rules

- Card text must be instantly legible.
- Avoid decorative fonts for gameplay text.
- Use color plus iconography, not color alone.
- Ensure colorblind-safe distinctions.
- Support UI scaling.
- Design for 16:9 desktop first, then adapt for mobile.

### 10.6 Animation priorities

Prioritize:

1. Card play feedback.
2. Damage numbers.
3. Enemy intent changes.
4. Character idle/battle poses.
5. Boss entrances.
6. Victory/defeat moments.
7. Rare card effects.

Do not begin with full character animation for every card. Use effects, screen shake, particles, and UI motion first.

---

## 11. Art Learning Roadmap

The founder wants to learn anime-style digital art while developing the game. The correct approach is to learn through production, with structured fundamentals.

### 11.1 Monthly learning plan

| Months | Focus | Deliverable |
|---|---|---|
| 1–2 | Krita fundamentals, value, shape, perspective, color theory | 10 studies, 1 simple character |
| 3–4 | Anime head construction, eyes, hair, expressions | 5 expression sheets |
| 5–6 | Character design, costume, pose, silhouette | 1 full character sheet |
| 7–8 | Card illustration, composition, focal points | 10 card illustrations |
| 9–10 | UI, icons, VFX, screen composition | Complete UI kit |
| 11–12 | Production pipeline, batch assets, AI-assisted cleanup | 30 production-ready assets |

### 11.2 Weekly practice structure

- **2 hours:** Fundamentals.
- **2 hours:** Game asset work.
- **1 hour:** Reference study.
- **1 hour:** AI-tool workflow experimentation.

### 11.3 Learning resources

Focus on:

- Gesture drawing.
- Construction drawing.
- Perspective.
- Value and lighting.
- Color theory.
- Anime head and figure construction.
- Costume design.
- Digital painting.
- UI/UX design.
- Asset pipeline management.

### 11.4 Quality gate

An asset is ready for the game only when it:

- Matches the visual bible.
- Reads clearly at gameplay size.
- Has consistent line weight and color.
- Uses the correct export format.
- Has documented provenance.
- Has been approved by the human art director.

---

## 12. Content Scope

### 12.1 Recommended Early Access scope

| Content type | Target |
|---|---:|
| Playable characters | 2–3 |
| Acts | 3 |
| Cards | 150–220 |
| Relics | 40–70 |
| Enemies | 25–40 |
| Bosses | 6–9 |
| Events | 20–35 |
| Maps | 3 |
| Endless mode | Optional |
| Daily/weekly challenge | Optional |
| Achievements | 20–40 |
| Languages at launch | English; add localization after validation |

### 12.2 1.0 scope

| Content type | Target |
|---|---:|
| Playable characters | 3–4 |
| Acts | 3–4 |
| Cards | 250–350 |
| Relics | 80–120 |
| Enemies | 50–80 |
| Bosses | 10–15 |
| Events | 40–70 |
| Endless mode | Yes |
| Challenge mode | Yes |
| Localization | Major languages based on wishlist geography |

### 12.3 Scope-control rules

- No new system without removing or simplifying another.
- Every new card must have a clear strategic role.
- Every character must have a distinct play pattern.
- Every boss must teach or test a mechanic.
- Every feature must be justified by retention, clarity, or differentiation.

---

## 13. Adult Content Strategy

### 13.1 Positioning

Adult content should be:

- Optional.
- Cosmetic.
- Age-gated.
- Clearly labeled.
- Separable from the core game.
- Nonessential for progression.
- Consistent with platform and payment-processor rules.

### 13.2 Recommended content types

| Type | Example |
|---|---|
| Alternate outfits | Swimsuit, formalwear, fantasy lingerie, seasonal costumes |
| Portrait variants | Blushing expressions, playful poses, intimate but non-explicit portraits |
| Card backs | Themed artistic card backs |
| UI themes | Alternate menus, frames, and effects |
| Illustration gallery | Unlockable artwork |
| Voice lines | Optional flirtatious or suggestive lines, where legally and platform-safe |
| Adult patch | Explicit illustrations or scenes, only where platform rules permit |

### 13.3 Platform risk

Steam permits labeled adult games but restricts content that may violate payment-processor standards. itch.io allows correctly marked fictional adult content, but its paid NSFW ecosystem has experienced major policy and payment disruption, including removal of adult content from browse/search and suspension of Stripe card payments for 18+ content in 2025.

Therefore:

- Build the SFW game first.
- Keep adult content in a separate module.
- Do not make adult content necessary to complete the game.
- Avoid prohibited themes.
- Maintain clean public marketing assets.
- Put explicit previews behind age gates.
- Diversify revenue sources.

### 13.4 Prohibited-content guardrails

Avoid:

- Sexual content involving minors or minor-presenting characters.
- Non-consensual scenarios.
- Coercion or blackmail.
- Incest or pseudo-incest.
- Bestiality.
- Real-person likenesses.
- Content that violates platform terms or payment-processor rules.

### 13.5 Adult-content release options

| Option | Pros | Cons |
|---|---|---|
| Steam adult DLC | Simple ownership, integrated updates | Platform scrutiny and policy risk |
| Separate adult patch | Base game remains clean | More distribution complexity |
| itch.io edition | More adult-content flexibility | Policy/payment volatility |
| Direct website sales | Control and margin | Payment processing, taxes, support burden |
| Patreon/SubscribeStar | Community funding and ongoing content | Recurring-content obligation |

**Recommendation:** Launch SFW on Steam. Release adult cosmetics as a separate, clearly labeled DLC or patch after legal and platform review.

---

## 14. Distribution Strategy

### 14.1 Platform strategy

| Platform | Role | Adult content | Priority |
|---|---|---|---|
| **Steam** | Primary premium PC storefront | Allowed if labeled/age-gated | Highest |
| **itch.io** | Indie storefront, demos, direct sales, devlogs | Allowed if marked; volatile for paid NSFW | Medium |
| **GOG** | DRM-free PC distribution | Selective; verify current policy | Medium-low |
| **Epic Games Store** | Additional PC exposure | More restrictive for adult indie content | Low initially |
| **Google Play** | Mobile expansion | Highly restrictive | Later |
| **Apple App Store** | Mobile expansion | Highly restrictive | Later |
| **Patreon / SubscribeStar** | Community and optional adult content | Explicit fictional work may be supported behind paywalls | Medium |
| **Direct website** | Direct sales, patches, community | Payment-processor dependent | Later |

### 14.2 Steam launch plan

1. Create a Steam partner account early.
2. Build a compelling capsule and store page.
3. Publish a demo.
4. Join Steam Next Fest when eligible.
5. Run wishlist campaigns.
6. Launch into Early Access.
7. Maintain a regular update cadence.
8. Launch 1.0 after retention and review signals are strong.
9. Add DLC and expansions.

### 14.3 Marketing assets

Prepare:

- Capsule art.
- Trailer.
- GIFs.
- Character introductions.
- Card-reveal posts.
- Developer diaries.
- Demo landing page.
- Press kit.
- Discord community.
- TikTok/YouTube Shorts/Reels content.

### 14.4 Community strategy

- Start a Discord during vertical slice.
- Publish biweekly devlogs.
- Share art process, not just final assets.
- Run closed playtests.
- Publicly document balance changes.
- Celebrate community-discovered strategies.
- Avoid overpromising.

---

## 15. Monetization Plan

### 15.1 Recommended model

| Revenue stream | Timing | Price |
|---|---|---|
| Base game | Early Access | $12.99–$14.99 |
| Base game | 1.0 | $14.99–$16.99 |
| SFW cosmetic DLC | Post-1.0 | $2.99–$7.99 |
| Adult cosmetic DLC/patch | Post-1.0, after review | $4.99–$9.99 |
| Expansion | Post-1.0 | $6.99–$12.99 |
| Community support | Optional | Patreon/SubscribeStar |

### 15.2 Monetization principles

- Never sell power.
- Never gate core content behind adult purchases.
- Never use loot boxes.
- Never use ads in the premium PC version.
- Never fragment the base game excessively.
- Keep DLC optional and clearly communicated.

### 15.3 Revenue scenarios

These are illustrative, not forecasts.

| Scenario | Units | Price | Gross revenue |
|---|---:|---:|---:|
| Weak launch | 3,000 | $12.99 | ~$39,000 |
| Modest success | 15,000 | $14.99 | ~$225,000 |
| Strong success | 60,000 | $14.99 | ~$900,000 |
| Breakout | 250,000 | $14.99 | ~$3.75 million |

Steam takes a revenue share, taxes vary, refunds reduce net revenue, and regional pricing affects actual results. Treat these as planning ranges, not promises.

---

## 16. Team Structure

### 16.1 Solo developer

Feasible with strict scope.

| Responsibility | Owner |
|---|---|
| Programming | Founder |
| Systems design | Founder |
| Balance | Founder + simulation |
| Art | Founder + AI + contractors |
| Marketing | Founder |
| Production | Founder |
| Audio | Contractor |
| Trailer | Contractor |
| Localization | Contractor |

### 16.2 Two-person team

Recommended configuration:

| Role | Responsibilities |
|---|---|
| Founder | Programming, architecture, tools, balance, AI pipelines |
| Artist/designer | Art direction, characters, UI, animation, social content |
| Shared | Game design, playtesting, marketing |

### 16.3 Three-person team

| Role | Responsibilities |
|---|---|
| Programmer/systems designer | Engine, combat, tools, simulation, telemetry |
| Artist/animator | Characters, cards, UI, VFX, marketing art |
| Designer/writer/producer | Cards, narrative, community, QA, store page, trailers |

### 16.4 Contractor needs

Likely contractor needs:

- Character illustrator.
- Animator.
- Composer.
- Sound designer.
- Trailer editor.
- Localization.
- Legal review for adult content.
- Porting partner, later.

---

## 17. Production Roadmap

### Phase 0: Pre-production — Months 0–2

**Goals:**

- Choose the core hook.
- Build a paper prototype.
- Create the visual bible.
- Set up technical infrastructure.
- Build combat prototype.

**Deliverables:**

- One-page design document.
- Core combat prototype.
- 20 placeholder cards.
- One enemy.
- Art style test.
- Git, CI, issue tracker, and asset pipeline.

**Exit criteria:**

- A player can complete one combat encounter.
- The core mechanic is fun in rough form.
- The team can add a new card in under 30 minutes.

### Phase 1: Vertical slice — Months 3–5

**Goals:**

- Build a complete run loop.
- Establish art direction.
- Build simulation tooling.

**Deliverables:**

- Map, combat, rewards, shops, rest sites, elites, boss.
- One playable character.
- 60–80 cards.
- 20 relics.
- 15 enemies.
- 5 polished character portraits.
- 20 final card illustrations.
- Steam page draft.
- Balance simulator v1.

**Exit criteria:**

- A player can complete a full run.
- The run creates a desire to replay.
- The art direction is coherent.

### Phase 2: Demo and validation — Months 6–8

**Goals:**

- Validate fun, clarity, and market interest.
- Build an audience.

**Deliverables:**

- 30–60 minute demo.
- Closed playtest program.
- Telemetry dashboard.
- Steam page live.
- Trailer.
- Devlog cadence.
- Discord community.
- Steam Next Fest application.

**Exit criteria:**

- Strong demo completion rates.
- Positive qualitative feedback.
- Meaningful wishlist growth.
- Clear understanding of the hook.

### Phase 3: Early Access — Months 9–12

**Goals:**

- Launch a polished, content-rich Early Access version.
- Establish an update cadence.
- Improve retention and balance.

**Deliverables:**

- 2–3 characters.
- 3 acts.
- 150+ cards.
- 40+ relics.
- Multiple bosses.
- Achievements.
- Cloud saves.
- Localization preparation.
- Regular patches.

**Exit criteria:**

- Positive review trend.
- Stable retention.
- Repeatable update process.
- Clear path to 1.0.

### Phase 4: 1.0 launch — Months 13–15

**Goals:**

- Complete the game.
- Launch out of Early Access.
- Begin optional cosmetic monetization.

**Deliverables:**

- Final act and ending.
- 1.0 balance pass.
- Achievements.
- Localization.
- Accessibility.
- Performance optimization.
- SFW cosmetic DLC.
- Adult DLC/patch preparation.

### Phase 5: Mobile and expansion — Months 16–18

**Goals:**

- Expand the audience.
- Add substantial post-launch content.

**Deliverables:**

- SFW mobile version.
- Touch UI.
- Performance optimization.
- New character or major expansion.
- Optional adult content release, if compliant.

---

## 18. Budget Planning

### 18.1 Lean solo budget

| Category | Estimated cost |
|---|---:|
| Engine and core tools | $0–$500 |
| AI subscriptions | $500–$3,000 |
| Art software | $0–$300 |
| Music/SFX | $500–$5,000 |
| Contract art | $2,000–$10,000 |
| Trailer | $500–$3,000 |
| Localization | $0–$5,000 |
| Legal/business | $500–$3,000 |
| Marketing | $500–$5,000 |
| **Estimated external cost** | **$4,500–$34,800** |

### 18.2 Two-person budget

| Category | Estimated cost |
|---|---:|
| Tools and software | $1,000–$4,000 |
| AI subscriptions | $1,000–$6,000 |
| Music/SFX | $1,000–$8,000 |
| Contract art/animation | $5,000–$20,000 |
| Trailer | $2,000–$10,000 |
| Localization | $2,000–$10,000 |
| Legal/business | $1,000–$5,000 |
| Marketing | $2,000–$10,000 |
| **Estimated external cost** | **$15,000–$73,000** |

### 18.3 Three-person budget

| Category | Estimated cost |
|---|---:|
| Tools and software | $2,000–$6,000 |
| AI subscriptions | $2,000–$10,000 |
| Music/SFX | $2,000–$12,000 |
| Contract art/animation | $10,000–$40,000 |
| Trailer | $5,000–$20,000 |
| Localization | $5,000–$20,000 |
| Legal/business | $2,000–$8,000 |
| Marketing | $5,000–$20,000 |
| **Estimated external cost** | **$33,000–$136,000** |

Living costs are excluded because they vary dramatically by location and financial situation.

---

## 19. Risk Register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Scope explosion | High | High | Fixed content budgets, monthly scope reviews |
| Generic gameplay | High | High | Unique probability system, strong fantasy, early playtests |
| Art bottleneck | High | High | Template pipeline, contractors, limited character count |
| AI backlash | Medium | High | Transparency, human finalization, provenance records |
| Poor Steam visibility | High | High | Demo, Next Fest, devlogs, influencer outreach |
| Balance problems | Medium | High | Simulation, telemetry, rapid patching |
| Adult-content platform issues | Medium | High | Modular content, legal review, multiple channels |
| Burnout | High | High | Sustainable schedule, scope cuts, regular playtests |
| Mobile port complexity | Medium | Medium | Desktop-first, responsive UI, delayed mobile launch |
| Legal/IP issues | Low | High | Original characters, licensed assets, provenance tracking |

---

## 20. AI Compliance and Legal Checklist

- [ ] Maintain an AI asset register.
- [ ] Record model, version, prompt, references, and edits.
- [ ] Separate AI reference assets from shipped assets.
- [ ] Review all AI-generated code before merge.
- [ ] Avoid generating real-person likenesses.
- [ ] Avoid imitating identifiable living artists.
- [ ] Avoid training on unlicensed proprietary assets.
- [ ] Disclose player-facing generative AI content on Steam.
- [ ] Do not disclose internal AI efficiency tools where not required.
- [ ] Avoid live-generated adult sexual content.
- [ ] Keep adult content optional and age-gated.
- [ ] Review platform and payment-processor policies before adult release.
- [ ] Use original characters, names, music, and assets.
- [ ] Secure contracts and IP assignment for contractors.
- [ ] Prepare privacy policy and telemetry consent.

---

## 21. Key Performance Indicators

### 21.1 Pre-launch KPIs

| KPI | Target |
|---|---:|
| Steam wishlists before Early Access | 5,000–10,000+ |
| Demo completion rate | 40%+ |
| Demo-to-wishlist conversion | 20%+ |
| Discord members before launch | 500–2,000 |
| Devlog engagement | Consistent growth |
| Playtest satisfaction | 75%+ would recommend |

### 21.2 Early Access KPIs

| KPI | Target |
|---|---:|
| Positive review ratio | 85%+ |
| D1 retention | 35%+ |
| D7 retention | 15%+ |
| Median session length | 30+ minutes |
| First-run completion | 40%+ |
| Refund rate | Monitor; investigate spikes |
| Update cadence | Every 3–6 weeks |

### 21.3 Business KPIs

| KPI | Target |
|---|---:|
| Wishlist conversion to purchase | 5–15% |
| Early Access review velocity | Steady positive growth |
| DLC attach rate | 5–15% for quality cosmetic DLC |
| Community growth | Month-over-month increase |
| Marketing cost per wishlist | Declining over time |

---

## 22. Immediate 30-Day Action Plan

### Week 1: Define and prototype

- Choose the probability-manipulation hook.
- Write a one-page design brief.
- Create a paper prototype.
- Install Godot 4, Krita, Git, and development tools.
- Create repository structure.
- Build a basic combat state machine.

### Week 2: Core combat

- Implement draw pile, hand, discard pile, energy, and card play.
- Add 20 placeholder cards.
- Add one enemy with telegraphed intents.
- Add basic statuses.
- Create a simple win/loss loop.

### Week 3: Art and AI pipeline

- Create a visual bible.
- Make 10 reference boards.
- Draw one character thumbnail.
- Set up Krita workflow.
- Test an AI-assisted art workflow.
- Create the AI asset register.
- Build a simple Krita MCP or scripted export workflow.

### Week 4: Simulation and validation

- Build a basic combat simulator.
- Run automated games with random or heuristic policies.
- Add card/relic data validation.
- Create a one-page Steam pitch.
- Draft Steam capsule copy.
- Begin daily art practice.
- Decide whether the core hook is fun enough to continue.

---

## 23. Recommended Decisions

| Decision | Recommendation |
|---|---|
| Engine | Godot 4 |
| Primary language | GDScript, with C# for core simulation/tooling if beneficial |
| Primary platform | Steam PC |
| Mobile timing | After PC Early Access or 1.0 |
| Launch model | Early Access |
| Base price | $12.99–$16.99 |
| Adult content | Optional, modular, age-gated DLC/patch |
| AI coding role | Specified feature implementation, testing, boilerplate, simulation |
| AI art role | References, variants, cleanup assistance, batch tooling |
| Core differentiation | Visible probability manipulation |
| Initial scope | 2–3 characters, 3 acts, 150+ cards |
| Main risk | Scope, art production, and market visibility |

---

## 24. Final Recommendation

Build a **small, stylish, probability-focused anime roguelike deckbuilder** for Steam PC.

Do not begin by trying to make a massive content-rich game. Begin by proving that one combat encounter, one character, and one distinctive mechanic are fun. Then expand only what players demonstrably enjoy.

Use AI to increase throughput, but keep humans responsible for taste, architecture, balance, and final quality. Build the balance simulator early. Treat art as a learnable production discipline rather than a barrier. Keep adult content optional, modular, and legally separate from the core game.

The most realistic path to success is not “make a bigger *Slay the Spire*.” It is:

> **Make a smaller game with a sharper idea, a stronger visual identity, and a better production pipeline.**
