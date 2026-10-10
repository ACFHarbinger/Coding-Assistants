# Anime-Style Roguelike Deckbuilder
## Comprehensive Development Plan & Market Report

**Version:** 2.0
**Date:** October 2026
**Team size:** 1–3 people
**Scope:** Cross-platform (PC-first, mobile-second) roguelike deckbuilding game
with optional adult cosmetic/mechanical content, built with an AI-augmented
human-in-the-loop production pipeline.

---

> **DATA VERIFICATION NOTICE**
> Every statistic marked `[VERIFY]` must be independently confirmed before being
> used for budgeting, pricing, or platform decisions. Figures without that tag
> are either stable general knowledge or clearly-labeled estimates. Market data
> in this genre moves fast; treat all numbers as directional, not authoritative.
> Recommended primary sources: SteamDB, Steam Page Analyzer, VG Insights,
> Gamalytic, official engine/tool repositories.

---

## 1. Executive Summary

The roguelike deckbuilder is one of the most commercially proven indie niches of
the last decade, and simultaneously one of the most saturated. Slay the Spire
(2019) and Monster Train (2020) established the template; a decade of imitators
has followed. The genre still rewards quality disproportionately compared to the
Steam average, but discoverability — not design — is now the binding constraint.

**The core strategic problem:** an anime-styled deckbuilder is no longer a
pitch, it is a category. Differentiation must be structural, not cosmetic.

**The core strategic opportunity:** the combination of (a) a solo/small-team
developer with strong ML and mathematical-optimization skills, (b) mature MCP
tooling that lets LLM agents operate inside Krita and Godot, and (c) a
deliberately integrated adult-content design layer is an unusual and defensible
position. Very few competitors can execute on all three.

**Key strategic bets:**

| Bet | Rationale | Risk |
|---|---|---|
| Godot 4 over Unity 6 | Dramatically faster iteration loop; GDScript maps to Python; Slay the Spire 2 uses Godot | Low |
| Steam-first, SFW base game | Steam's adult tagging demonstrably suppresses algorithmic reach | Medium |
| Adult content as a *mechanics* layer, distributed off-Steam | Differentiates from both pure deckbuilders and gallery-unlock adult games | Medium |
| MCP-based co-op art pipeline (Krita + Godot) | Keeps the human artist in the driver's seat; avoids one-shot prompt slot-machine workflow | Medium |
| ML-driven adaptive difficulty | Genuine, defensible mechanical differentiator; leverages founder skillset | Medium |
| $15–$19.99 price band | Higher price bands correlate strongly with higher review-count attainment | Low |

**Target outcome (24 months):** 50,000+ units sold across PC and mobile,
80%+ positive review score, sustainable live-ops, adult content contributing
20–30% of revenue via off-Steam channels.

---

## 2. Market Analysis

### 2.1 Genre Trajectory

The roguelike deckbuilder niche has grown monotonically since 2017 and shows no
sign of contracting, but the *quality* of the average entrant has fallen as
volume has risen. The practical consequence for a new entrant is that the
"good enough" bar is now well above where it was in 2020.

Release volume, approximate `[VERIFY all]`:

| Year | Steam releases tagged Roguelike Deckbuilder |
|---|---|
| 2024 | ~150 |
| 2025 | ~225 |
| 2026 (partial) | ~315 |

The key insight is not the absolute numbers but the *rate of acceleration*.
Whatever the true figures, the genre is filling faster than the audience is
growing.

### 2.2 Success Distribution

Roguelike deckbuilders outperform the Steam average on review-count attainment,
but the distribution remains heavily skewed toward a small number of winners.

| Threshold | Deckbuilder `[VERIFY]` | All Steam `[VERIFY]` |
|---|---|---|
| 10+ reviews | ~78% | ~53% |
| 100+ reviews | ~38% | ~17% |
| 1,000+ reviews | ~8% | ~4% |

1,000 reviews is the conventional proxy for a commercially viable indie release
(roughly $150k gross at typical price points). Roughly 1 in 13 deckbuilders
reaches it, versus roughly 1 in 24 Steam games overall.

**Practical read:** the genre roughly doubles your odds of a hit. It does not
make a hit likely. Plan for the median outcome and engineer upside.

### 2.3 Price Band Analysis

`[VERIFY]` — but the pattern is consistent across multiple independent analyses
of Steam pricing: higher price bands correlate with materially higher
review-count attainment.

| Price band | 1,000+ review rate `[VERIFY]` |
|---|---|
| < $5 | ~0% |
| $5–$9.99 | ~1% |
| $10–$14.99 | ~9% |
| $15–$19.99 | ~23% |

This is partly selection effect (higher-priced games tend to have larger teams
and more content) but is also partly causal: price signals ambition to buyers
and to Steam's discovery algorithms, and it determines the revenue per unit
required to sustain development.

**Recommendation:** price at $17.99–$19.99. Do not launch below $14.99.

### 2.4 The Slay the Spire 2 Benchmark

Slay the Spire 2 entered Early Access in 2026 and became the genre's
ceiling-setter by a wide margin. `[VERIFY all figures]` Reported metrics
include ~$140M revenue, ~7M units, and a peak concurrent player count in the
hundreds of thousands within the first months.

The sequel's advantages were structural, not merely iterative:

- **Cooperative multiplayer** (up to 4 players) — a mode the original lacked
- **Bundle economics** — deep discounting of the original drove massive
  first-week conversion
- **A seven-year tail** of community goodwill, mod support, and content creators
- **Brand recognition** unmatched in the niche

**Implication:** do not compete on production value. Compete on a dimension
Slay the Spire 2 structurally cannot occupy — narrative integration, adaptive
difficulty, adult content, or a mechanical hook that is genuinely novel.

### 2.5 Differentiation Vectors Observed in Recent Releases

`[VERIFY specific titles and mechanics]` Recent entrants have attempted:

- **Hybrid genre layers** — tactical hex grids, auto-battler positioning, or
  real-time elements layered over the deckbuilding core
- **Procedural visual systems** — combining hand-authored 2D art with
  procedurally generated environments
- **Roster/sacrifice mechanics** — party members as expendable resources
- **Seasonal or cyclical systems** — external state that reshapes the run

The pattern: successful differentiators change the *decision space*, not just
the art style or the setting.

### 2.6 The Adult Content Market

The adult gaming market on PC is large, underserved by quality titles, and
under increasing pressure from payment processors. Key dynamics:

- **Platform risk is real and rising.** Visa/Mastercard pressure has forced
  multiple platforms to restrict or delist adult content. Any adult revenue
  strategy must assume platform-level disruption and diversify accordingly.
- **Quality is a differentiator.** Most adult games are mechanically shallow.
  A genuinely good deckbuilder with integrated adult content would face far
  less competition than a SFW deckbuilder does.
- **Steam visibility collapses with adult tags.** The practical effect of
  Steam's content tagging is that tagged titles lose access to most of the
  store's algorithmic surfaces. The base game must be SFW.

---

## 3. Distribution Strategy

### 3.1 Steam — Primary Platform

**Economics:** $100 per-title fee, 30% revenue share (25% above $10M, 20% above
$50M). Review takes days, not weeks.

**Why it matters:** Steam is where the PC audience is, and its Discovery Queue
is the single largest organic traffic source available to an indie game.

**Launch playbook:**

1. **Steam page live 6+ months before launch.** Wishlist velocity is the
   primary signal the algorithm reads. A page with no wishlists is invisible.
2. **Demo at Steam Next Fest.** Next Fest is the highest-leverage discovery
   event available to indies. `[VERIFY current Next Fest schedule and rules]`
3. **Community-first marketing.** Devlogs on YouTube/TikTok, an active Discord,
   and consistent posting outperform paid advertising at this budget level.
4. **Wishlist tracking.** Wishlists/day and wishlists/week are the key
   validation metrics pre-launch. A common heuristic is that launch-week sales
   approximate 10–15% of pre-launch wishlists `[VERIFY]`.
5. **Post-launch cadence.** Regular content updates keep the game in the
   "recently updated" feeds and sustain review velocity.

**Adult content policy:** the Steam build is strictly SFW. No sexual content
tags. Adult content ships separately (see 3.3).

### 3.2 itch.io — Secondary SFW + Demo Host

Free to publish, instant approval, flexible revenue split (10% recommended).
Useful as a DRM-free alternative, a demo host, and a place to build an audience
outside Steam's algorithm. `[VERIFY current adult content payment policies —
itch.io's NSFW policy has been in flux since 2025]`

### 3.3 Adult Content Distribution — Off-Steam

**Guiding principle:** never let adult content touch the Steam listing.

| Channel | Role | Notes |
|---|---|---|
| Patreon | Crowdfunding + recurring support | Dominant but payment-processor constrained |
| SubscribeStar | Secondary subscription | More permissive historically; policy has tightened `[VERIFY]` |
| DLsite | Japanese market | Growing as a Western-processor alternative |
| FANZA / Booth | Japanese market | Proven indie revenue |
| Direct patch download | Free with base game proof | Hosted on own infrastructure |

**Distribution model:** the base game ships SFW. Owners receive (or purchase)
an adult content patch from an off-Steam source. This preserves Steam
discoverability while serving the audience that wants the adult layer.

### 3.4 Mobile — Phase 2

Godot 4 supports Android and iOS export. `[VERIFY current export stability and
plugin ecosystem for your Godot version]`

Key considerations:

- **UI must be redesigned, not scaled.** Touch targets (44pt minimum) break
  desktop layouts. Budget real time for this.
- **Performance profiles differ.** Mobile GPUs need separate optimization.
- **Adult content stays PC-only.** Mobile store policies are far stricter.
- **Alternative Android stores** (Epic Games Store, Aptoide, regional stores)
  can improve the revenue split where Google Play's 30% is prohibitive.

**Recommended path:** Android first (larger addressable install base, easier
sideloading for adult patches), iOS second if metrics justify the review cost.

### 3.5 Console — Optional Phase 3

Switch 2 is the only console with a plausible audience for this genre at indie
scale `[VERIFY current Switch 2 indie submission requirements]`. Note that
Godot's console support is less mature than Unity's; budget for this if console
becomes a goal.

---

## 4. Technology Stack

### 4.1 Engine: Godot 4 (Recommended)

**Why Godot:**

- **Iteration speed.** Godot's project load and script compile times are
  dramatically shorter than Unity's. For a solo developer, this compounds into
  weeks of recovered time over a year. `[VERIFY specific benchmarks — published
  comparisons vary by project and hardware]`
- **Install footprint.** Godot is a ~100–200MB download; Unity is tens of
  gigabytes. This matters for portability and CI.
- **Language fit.** GDScript is Python-like. A Python-fluent developer is
  productive in days, not weeks.
- **Genre precedent.** Slay the Spire 2 was built in Godot, which means the
  community resources for deckbuilder patterns will increasingly target Godot.
- **MCP availability.** Godot has community MCP server implementations that
  allow LLM agents to inspect and mutate scenes, run the game, and drive input.
  `[VERIFY specific packages — see Section 5.2]`
- **Licensing.** MIT, no royalties, no runtime fees, no revenue thresholds.

**Why you might still choose Unity:**

- Console SDK maturity (Switch 2, Xbox) is significantly better in Unity.
- Larger hiring pool if the team grows.
- Asset Store breadth for pre-built systems.

**Recommendation:** Godot 4. If console ports become a hard requirement later,
evaluate a porting partner rather than switching engines.

### 4.2 Card Game Frameworks

`[VERIFY all repository names, star counts, and maintenance status before
committing]`

Candidate Godot card frameworks to evaluate:

- A general-purpose 2D card framework addon (handles rendering, layout, drag,
  deck/discard piles)
- A rules-enforcement framework with prepared scenes and a scripting engine
- ECS-based frameworks for multiplayer or high-card-count scenarios

**Recommendation:** use a rendering/layout framework for the UI layer and build
the combat engine yourself on top of Godot Resources for card data. Full
rules-enforcement frameworks tend to fight you once your mechanics diverge from
their assumptions.

### 4.3 Data-Driven Card Definitions

Card data should live in Godot Resources (`.tres`) or JSON, not in code.
Structure:

CardDefinition
├── id: StringName
├── display_name: String
├── description_template: String
├── cost: int
├── type: enum {Attack, Skill, Power, Curse, Status}
├── rarity: enum {Common, Uncommon, Rare, Special}
├── targeting: enum {None, SingleEnemy, AllEnemies, Self}
├── effects: Array[EffectDefinition]
├── art_sfw: Texture2D
├── art_adult: Texture2D (loaded only if patch present)
└── tags: Array[StringName] (for synergy queries)


This structure is what makes the ML layer (Section 6) possible — you can query,
simulate, and optimize over the card pool as data rather than as code.

### 4.4 Backend (Phase 2+)

- **Supabase** or **Firebase** — auth, cloud saves, leaderboards. Free tiers
  are sufficient at indie scale.
- **PostHog** or **Plausible** — privacy-respecting analytics.
- **Steamworks SDK** — achievements, cloud saves, leaderboards on Steam.
- **Sentry** — crash reporting across PC and mobile.

### 4.5 Architecture

┌──────────────────────────────────────────────────────────────┐
│ GAME ARCHITECTURE │
├──────────────────────────────────────────────────────────────┤
│ PRESENTATION LAYER │
│ ├── Godot Scenes (UI, animations, VFX) │
│ ├── Card rendering (data-driven from CardDefinition) │
│ └── Visual novel segments (anime-style story beats) │
├──────────────────────────────────────────────────────────────┤
│ GAME LOGIC LAYER │
│ ├── Card System (effects, targeting, cost, rarity) │
│ ├── Combat Engine (turn order, status effects, seeded RNG) │
│ ├── Run Manager (map generation, encounter tables, shop) │
│ └── Meta Progression (unlocks, ascension levels) │
├──────────────────────────────────────────────────────────────┤
│ DATA LAYER │
│ ├── Card definitions (Godot Resources / JSON) │
│ ├── Enemy definitions │
│ ├── Relic definitions │
│ └── Localization files │
├──────────────────────────────────────────────────────────────┤
│ ML / AI SERVICE LAYER │
│ ├── Difficulty balancer (Bayesian optimization) │
│ ├── Player model (skill estimation) │
│ ├── Content recommender (card/relic suggestions) │
│ └── Concept generation (art ideation, not final assets) │
└──────────────────────────────────────────────────────────────┘


**Design constraint:** the game logic layer must be deterministic given a seed
and an input sequence. This is non-negotiable if you want to run millions of
headless simulations for balance optimization. Build the RNG seam on day one —
retrofitting determinism later is painful.

---

## 5. AI-Augmented Development Pipeline

### 5.1 Overview and Cost Model

The premise: a solo developer with strong engineering skills, augmented by
mature AI tooling, can operate at roughly the output level of a small studio
for the categories of work that are pattern-heavy (code, asset production,
QA). Total monthly tooling cost is on the order of $75–$200, versus thousands
for even part-time contractors.

| Layer | Purpose | Cost/month |
|---|---|---|
| Code AI | Boilerplate, refactors, bug triage, tests | $20–100 |
| Editor AI (MCP) | LLM control of Godot and Krita | $0 (self-hosted) |
| Asset AI | Concept art, textures, iteration | $0–80 |
| Music AI | Soundtrack, SFX | $0–30 |
| Testing AI | Automated playtests, balance sims | $0–20 |
| Marketing AI | Trailers, copy, social | $30–60 |
| **Total** | | **$50–290** |

### 5.2 Editor AI via MCP

The Model Context Protocol (MCP) is an open standard that lets LLM clients call
tools exposed by local servers. For game development, this means an LLM agent
can drive your DCC tools directly rather than you copying outputs between them.

`[VERIFY: search for current, maintained MCP servers before adopting any of
these. The MCP ecosystem moves fast and specific packages may be abandoned,
renamed, or superseded.]`

**Godot MCP server (candidate capabilities):**

- Inspect scene tree, selected nodes, project settings
- Create nodes, attach scripts, connect signals, with undo support
- Read and edit GDScript files; run parse checks
- Run the project headless for automated testing
- Drive input and record replays
- Export builds and profile performance

**Krita MCP server (candidate capabilities):**

Krita exposes a Python plugin API (`pykrita`), which makes an MCP bridge
straightforward in principle. A working bridge typically runs an HTTP server
inside Krita and an MCP server outside it:

MCP Client (Claude / other) ←→ MCP Server ←→ Krita Plugin (local HTTP) ←→ Krita


Candidate tool surface:

| Tool | Function |
|---|---|
| `new_canvas` | Create canvas (w, h, background) |
| `set_color` | Set foreground color (hex) |
| `set_brush` | Set brush preset, size, opacity |
| `stroke` | Paint a stroke through a list of points |
| `fill` | Fill a region at a point |
| `draw_shape` | Rectangle, ellipse, line |
| `get_canvas` | Export canvas to PNG for the agent to inspect |
| `save` | Save canvas to path |
| `undo` / `redo` | History control |
| `get_color_at` | Sample a pixel |
| `list_brushes` | Enumerate brush presets |
| `open_file` | Open .kra / .png / .jpg |

**Setup outline:**

1. Install the bridge plugin into Krita's `pykrita` directory
   - Windows: `%APPDATA%\krita\pykrita\`
   - Linux: `~/.local/share/krita/pykrita/`
   - macOS: `~/Library/Application Support/krita/pykrita/`
2. Enable the plugin in Krita → Settings → Configure Krita → Python Plugin Manager
3. Install the MCP server dependencies in a venv
4. Point your MCP client at the server

**Blender MCP** — for any 3D needs (promotional assets, occasional background
elements). Lower priority for a 2D card game.

### 5.3 Asset AI

**Image generation options:**

- **ComfyUI** — node-based local pipeline. Most flexible option; supports
  ControlNet, LoRA, inpainting, and img2img chains. Free if you have a GPU.
- **Stable Diffusion family** — base models plus anime-tuned community models.
- **Flux** — strong prompt adherence; heavier compute.
- **Hosted APIs** (fal.ai, Replicate) — pay-per-generation, no GPU required.

**Anime-specific tooling:** there are many anime-tuned SD checkpoints and LoRA
ecosystems. `[VERIFY current best-in-class models — this changes monthly.]`

**Music generation:**

- **Suno** — full tracks, stem export on paid tiers `[VERIFY]`
- **Udio** — stem/MIDI export, DAW interop `[VERIFY]`
- **Stable Audio** — local-first option `[VERIFY]`

Always check the commercial licensing terms of whichever model or service you
use before shipping generated assets in a paid product. Terms differ
substantially between local models, hosted APIs, and subscription services.

### 5.4 Testing AI

The Godot MCP server's headless-run and input-driving capabilities enable:

- **Automated playtesting.** Run thousands of simulated runs with different
  deck compositions and policy heuristics. Measure win rates, average run
  length, card pick rates, and encounter difficulty.
- **Regression detection.** After a balance change, re-run the simulation suite
  and diff the metrics. Catch unintended consequences before human playtesting.
- **Crash and edge-case discovery.** Fuzz the input space; log failures.

This is where your optimization background pays off most directly. A simulation
harness is the foundation of the entire ML layer in Section 6.

### 5.5 Marketing AI

- **Trailers:** Runway, CapCut AI, or manual editing with AI-assisted rough cuts
- **Store copy:** LLM drafting, human editing
- **Social content:** scheduled posts, clip generation from recorded runs
- **Localization:** LLM first pass, native-speaker review for major markets

### 5.6 The Human-in-the-Loop Art Workflow

This is the central methodological commitment. The goal is to **avoid the
one-shot prompt-to-image slot machine** and instead build a collaborative
loop where the artist directs and the AI assists.

**The loop:**

1. **You block out the composition.** Rough shapes, pose, value structure,
   color palette. Low fidelity, high intent.
2. **AI assists on a bounded region.** "Fill this area with a gradient sky."
   "Apply flat cel shading to this character." "Extend this background pattern."
3. **You correct and refine.** Fix proportions. Adjust line weight. Reassert
   the artistic intent the AI flattened.
4. **AI handles mechanical repetition.** Cloning stamps across frames.
   Consistent color fills across a set of cards. Batch background extensions.
5. **You do the final pass.** Line art cleanup, highlights, rendering,
   consistency check against the established style.

**The key technical enabler:** the MCP bridge lets the AI *see* the canvas
(via `get_canvas`) and respond to its current state. This is what separates
this from blind generation. The model is working on your artwork, not replacing
it.

**Style consistency:** once you have 20–30 consistent pieces in your own style,
train a LoRA on them. This lets you generate draft assets that match your
established look, which you then refine. The LoRA is trained on *your* work —
it amplifies your style rather than importing someone else's.

---

## 6. Machine Learning Feature Layer

This section is the direct application of your mathematical optimization and ML
background. These are features that (a) no current deckbuilder ships, (b)
require exactly your skillset, and (c) create defensible differentiation.

### 6.1 Deterministic Simulation Harness (Foundation)

**Prerequisite for everything else.** Build a headless simulator that can run
the full game loop without rendering, given a seed and a policy.

```python
def simulate_run(seed: int, policy: Policy, card_pool: CardPool) -> RunResult:
    rng = seeded_rng(seed)
    state = init_run(rng, card_pool)
    while not state.terminal:
        action = policy.select_action(state)
        state = state.step(action)
    return RunResult(
        won=state.won,
        floors_reached=state.floor,
        deck=state.final_deck,
        relics=state.relics,
        encounters=state.encounter_log,
    )
```

Run 10k–100k simulations per balance iteration. This is cheap (seconds to
minutes) and replaces hundreds of hours of human playtesting for balance
questions (it does not replace human playtesting for fun questions).

### 6.2 Bayesian Optimization for Balance

Treat balance as a black-box optimization problem over card and enemy
parameters.

**Objective**: match a target difficulty curve across skill levels.

```python
from skopt import gp_minimize

def objective(params):
    sim_results = run_batch(params, n=10_000)
    win_rate = mean(r.won for r in sim_results)
    # Target: ~45% win rate for the median policy
    return abs(win_rate - 0.45)

result = gp_minimize(objective, parameter_space, n_calls=200)
```

**Parameters to optimize**: card damage/block values, energy costs, rarity
weights in the reward pool, enemy HP/damage, elite frequency on the map,
relic drop rates.

**Why Bayesian optimization**: the objective is expensive (10k simulations),
noisy (RNG), and has no gradient. GP-based BO is the right tool. Use
scikit-optimize for small parameter counts, BoTorch/Ax for
higher-dimensional spaces with constraints.

**Caution**: optimize for a band, not a point. A game that hits exactly 45%
win rate is brittle. Aim for a distribution with acceptable spread.

### 6.3 Player Skill Estimation

Model player skill in real time to drive dynamic difficulty.

**Approach**: a Bayesian skill rating adapted for single-player. Observable
signals:

- Combat efficiency (turns taken, HP lost, overkill damage)
- Deck quality relative to floor (proxy for drafting skill)
- Path choices (elite avoidance vs. engagement)
- Card pick rates relative to archetype strength

**Model**: a simple hierarchical Bayesian model with a latent skill parameter
per player, updated after each encounter. Use a particle filter or a Kalman-
style update for online estimation.

**Application**: adjust enemy HP/damage and reward quality within a narrow band
(±10–15%) to keep the player in a flow state. The band must be narrow enough
that skilled players don't feel patronized and weak players don't feel cheated.

### 6.4 Content Recommendation

**In-run**: when a player would receive a card reward, weight the offering
toward cards that synergize with their current deck and with archetypes they
have not yet explored. This increases perceived depth and reduces the
"same build every run" problem.

**Between runs**: recommend an archetype or challenge for the next run based on
play history. Collaborative filtering over (player, archetype) engagement, or
simple content-based rules if the player base is small.

**Careful**: do not over-recommend. Part of the roguelike appeal is
discovering synergies yourself. The recommender should nudge, not steer.

### 6.5 Procedural Concept Generation

Use generative models for ideation, not final assets:

- Generate 50 rough card concepts for an archetype; pick the best 5; refine those by hand with the Krita MCP workflow.
- Generate enemy silhouette variations; select and refine.
- Generate color palette studies; adopt one as the basis for a set.

This is the correct division of labor: AI for breadth, human for depth.

### 6.6 Ethical and Practical Guardrails

- **Do not ship AI-generated final art without human refinement**. It reads as cheap, and the market punishes it.
- **Disclose AI usage** where platforms require it (Steam requires disclosure of AI-generated content [VERIFY current policy]).
- **Respect model licenses**. Some models prohibit commercial use; some prohibit use in adult content. Check before you build a pipeline on one.
- **Keep player data local** by default. Adaptive difficulty should not require sending gameplay telemetry to a server unless the player opts in.

## 7. Art Development Path

### 7.1 Honest Timeline

You are starting from near-zero art experience. Realistic expectations:

| Phase | Duration | Focus | Output |
|---|---|---|---|
| Fundamentals | Months 1–3 | Shapes, line confidence, head proportions, hands, flat color | 20–30 sketchbook pages; 5 simple finished pieces |
| Style development | Months 4–6 | Line weight, palettes, cel shading, reference study | 10 character designs; 5 card frame templates |
| Production art | Months 7–12 | Game assets at shippable quality | 50+ card illustrations; 10+ portraits; UI kit |

The goal is not to become a professional illustrator. It is to produce a
cohesive, appealing visual identity for your game and to use AI tooling to
punch above your technical weight class.

### 7.2 Tools

- **Krita** — free, open source, MCP-compatible. Primary drawing environment.
- **Clip Studio Paint** — paid. Industry standard for anime/manga. Consider if
  Krita's brush engine proves limiting.
- **Blender** — free. For 3D backgrounds or promotional assets if needed.
- **ComfyUI** — local generation pipeline for concept and reference work.

### 7.3 Learning Resources

Verify current editions and availability before purchasing.

- *Anime + Chibi Art Class* — beginner-friendly structured course.
- *Anime Art Class Sketchbook* — facial features, clothing, color theory.
- *Drawing Magical Manga Girls* — character drawing fundamentals.
- Structured app-based courses — many exist; pick one with a linear curriculum.
- **Reference study** — the single highest-value activity. Copy artists you
  admire, deliberately, and analyze what they do differently from you.

### 7.4 AI-Augmented Learning Workflow

1. **Generate references, then draw from them.**
   Use Stable Diffusion to produce pose sheets, color studies, or composition
   thumbnails. Then draw from those references *by hand*. This builds skill;
   tracing does not.

2. **Style analysis.**
   Generate the same subject in several anime styles. Compare them. Articulate
   what differs — line weight, eye proportion, palette saturation, shading
   model.

3. **Iterative refinement on real work.**
   Block out manually → AI fills large areas → you refine details. Repeat until
   the piece reads as yours.

4. **LoRA training.**
   After 20–30 consistent pieces, train a LoRA on your own work. This gives you
   a draft-asset generator that matches your style rather than importing
   someone else's.

---

## 8. Differentiation Strategy

### 8.1 Adult Content as a Mechanics Layer

Most adult games bolt NSFW content on as a gallery. Integrate it:

- **Corruption / affection state** — gates card availability or modifies card
  effects.
- **Romance-path deck evolution** — different relationship routes unlock
  different archetypes.
- **Risk/reward encounters** — powerful cards offered at a narrative or
  mechanical cost.
- **Cosmetic layer** — alternate card arts and character portraits unlocked
  through play, not purchased.

This makes the adult content *load-bearing* rather than decorative, and creates
an honest marketing hook.

### 8.2 Adaptive Difficulty

No mainstream deckbuilder ships real-time skill estimation. Shipping it is a
genuine differentiator, and it directly addresses the most common complaint
about the genre: that difficulty is either trivial or punishing with no middle
ground. See Section 6.3 for implementation.

### 8.3 Optimization-Driven Card Pool Design

Define the design objective formally and optimize toward it. Example:

> Maximize the number of distinct 3-card combinations whose simulated win-rate
> contribution exceeds 55%, subject to no single card exceeding 70% pick rate
> in any archetype.

Then use combinatorial search over the card design space to find gaps. This
produces a card pool with demonstrable depth rather than vibes-based depth.

### 8.4 Visual Novel Layer

The anime aesthetic supports character-driven storytelling. Interleave visual
novel segments between combat encounters, where dialogue choices affect both
the story and the card pool. This distinguishes the game from pure
mechanics-first deckbuilders and justifies the anime art direction beyond
aesthetics.

### 8.5 What Not to Do

- Do not build "Slay the Spire with anime art." That game exists many times
  over.
- Do not ship AI-generated art unretouched.
- Do not launch below $14.99.
- Do not put adult content on the Steam build.
- Do not skip the deterministic simulation harness. Everything in Section 6
  depends on it.

---

## 9. Development Roadmap

### Phase 0 — Foundation (Months 1–2)

| Task | Deliverable |
|---|---|
| Learn Godot 4 (official 2D tutorial) | Card-draw prototype |
| Set up AI toolchain (code AI, ComfyUI, Krita MCP, Godot MCP) | Working MCP connections |
| Learn Krita fundamentals | 10 sketchbook pages |
| Build core card system + deterministic RNG seam | 20 cards, 3 enemies, playable combat |
| Build headless simulation harness | 1,000-run batch in under a minute |

### Phase 1 — Core Loop (Months 3–5)

| Task | Deliverable |
|---|---|
| Run structure (map, encounters, shop, events, boss) | Complete run loop |
| Meta progression (unlocks, ascension) | Progression system |
| AI-assisted card art via Krita MCP | 30–50 card illustrations |
| Steam page live with capsule art and teaser | Live page; wishlist tracking begins |
| First Bayesian balance pass | Tuned difficulty band |

### Phase 2 — Content & Polish (Months 6–9)

| Task | Deliverable |
|---|---|
| Expand card pool | 300+ cards with verified synergies |
| Visual novel segments | Character arcs, branching choices |
| Ship ML difficulty layer | Skill estimation live in build |
| Adult content integration | NSFW scenes, mechanics, alternate art |
| Steam Next Fest demo | 30-minute polished vertical slice |
| Content recommender | In-run reward weighting |

### Phase 3 — Launch & Iterate (Months 10–12)

| Task | Deliverable |
|---|---|
| Early Access launch on Steam | Live game |
| Community building | Discord, devlogs, patch notes cadence |
| Post-launch balance passes | Simulation-driven patches |
| Mobile port preparation | Touch UI redesign, performance profiles |

### Phase 4 — Mobile & Expansion (Months 13–18)

| Task | Deliverable |
|---|---|
| Android launch | Mobile release |
| iOS launch (if metrics justify) | Second mobile platform |
| Adult content patch distribution | Off-Steam channel live |
| Console evaluation | Switch 2 feasibility assessment |

---

## 10. Risk Register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Genre saturation — buried on Steam | High | High | Structural differentiation; community-first marketing; $15–19.99 pricing; Next Fest demo |
| Steam algorithmic invisibility | Medium | High | Wishlist velocity campaign 6+ months pre-launch; consistent devlogs; demo |
| Adult content platform restriction | High | High | SFW base game on Steam; NSFW off-platform; multiple distribution channels |
| Payment processor crackdown | Medium | High | Diversify across Patreon, SubscribeStar, DLsite, direct download |
| AI-generated art reads as cheap | Medium | Medium | Human refinement on every shipped asset; LoRA trained on own style |
| Model license prohibits commercial use | Medium | High | Audit licenses before building pipeline; prefer permissive/local models |
| Art quality insufficient for marketing | Medium | Medium | Commission key art (capsule, trailer) from a professional; use own art in-game |
| Scope creep | High | Medium | Phase gates; Early Access before feature-complete |
| Burnout (solo/small team) | High | High | Sustainable schedule; AI offloads repetitive work; community for motivation |
| Simulation harness diverges from real game | Medium | High | Keep sim and game logic sharing the same code path; integration tests |
| Adaptive difficulty feels manipulative | Medium | Medium | Narrow adjustment band; make it opt-in or invisible; playtest for feel |

---

## 11. Success Metrics

### 6 Months

- Steam page live, 1,000+ wishlists.
- Playable demo, 50+ external testers, net-positive feedback.
- Simulation harness running 10k runs/minute.
- AI pipeline measurably reducing time on art and boilerplate.

### 12 Months

- Early Access launch, 5,000+ first-month sales. *(Benchmark against current
  genre norms before treating this as a target.)*
- 80%+ positive review score.
- Monthly revenue covering development costs.

### 18–24 Months

- Cross-platform: PC + Android, iOS if justified.
- 50,000+ cumulative sales.
- Discord community 2,000+ members.
- Adult content contributing 20–30% of revenue.

---

## 12. Immediate Next Steps

1. **This week.** Install Godot 4. Complete the official 2D tutorial. Build a
   card-draw prototype.

2. **This week.** Install Krita. Set up the MCP bridge. Do one 30-minute
   drawing session.

3. **Next week.** Set up your code AI (Claude Code, Cursor, or equivalent).
   Write a card-effect generator prompt template.

4. **Next week.** Set up ComfyUI with an anime-tuned model. Generate 20 concept
   references.

5. **Month 1.** Write the one-sentence hook. Create the Steam page even without
   a trailer.

6. **Month 1.** Design the first 20 cards on paper *before* coding them. Force
   synergy thinking before implementation.

7. **Month 1.** Build the deterministic RNG seam and headless simulation
   harness. Everything in Section 6 depends on it.

---

## Appendix A — Tool Cost Summary

| Category | Tool | Monthly |
|---|---|---|
| Code AI | Claude Code / Cursor / equivalent | $20–100 |
| Editor AI | Godot MCP, Krita MCP (self-hosted) | $0 |
| Asset AI | ComfyUI + local SD (free) or hosted API | $0–80 |
| Music AI | Suno / Udio / Stable Audio | $0–30 |
| Testing AI | Self-hosted simulation harness | $0–20 |
| Marketing AI | Trailer, copy, scheduling tools | $30–60 |
| **Total** | | **$50–290** |

**One-time costs:** Steam Direct fee ($100), any commissioned key art, GPU if
running local generation.

---

## Appendix B — Primary Research Sources

Use these to replace every `[VERIFY]` tag in the full document:

- **SteamDB** — steamdb.info — release counts, tag data, concurrent players.
- **Steam Page Analyzer** — steampageanalyzer.com — niche review distributions.
- **VG Insights / Gamalytic** — revenue estimates.
- **Steamworks documentation** — partner.steamgames.com — fees, revenue share,
  AI disclosure policy, adult content policy.
- **Godot documentation** — docs.godotengine.org — engine capabilities, export
  targets, version-specific notes.
- **Krita Python API docs** — for MCP bridge development.
- **MCP specification** — modelcontextprotocol.io — protocol details.
- **Platform policy pages** — Patreon, SubscribeStar, itch.io — current adult
  content and payment policies.
- **Model license pages** — whichever generative models you adopt.

---

## Appendix C — Open Questions to Resolve Before Committing

1. What is the actual current release volume and review distribution in the
   genre?
2. Does a maintained Godot MCP server exist that supports your Godot version?
3. Does a maintained Krita MCP bridge exist, and what is its tool surface?
4. What are the current commercial-use terms of your chosen image and music
   models?
5. What is Steam's current AI-content disclosure requirement, and how does it
   apply to your workflow?
6. What are the current adult-content policies on each distribution channel you
   plan to use?
7. What is the realistic Switch 2 indie submission path, and does Godot support
   it?
8. What is the actual conversion rate from wishlists to launch-week sales in
   this genre right now?

---

*Living document. Review and update at each phase gate. Re-verify all market
data before any pricing or platform commitment.*
