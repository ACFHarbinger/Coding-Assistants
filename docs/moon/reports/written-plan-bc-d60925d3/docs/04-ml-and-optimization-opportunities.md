# 04 — Where mathematical optimization and ML give this game an edge

This is the part of the plan that only *this* team can execute. Each item lists: the player- or
developer-facing value, the formulation, the data it needs, and when in production it pays off.
Everything assumes the simulation-first architecture in [03](03-tech-stack.md) §2.

Research anchors (see [08](08-sources.md)): Cardiverse (EMNLP 2025) for LLM-generated card games
validated by self-play heuristics; FDG 2026 "Generate Diverse Skills with LLMs" for coherence vs
diversity trade-offs in roguelike content; open-source "instrumented" deckbuilders (Mazocarta,
Holdfast) for deterministic engines with thousand-seed balance probes.

## 1. Automated balancing (developer-facing, from vertical slice onward)

**Value.** Balance is the genre's quality bar and the thing small teams cannot afford to do by
hand. StS2's first-month patch notes were almost entirely balance; Mega Crit explicitly "analyses
all of the data". You can do that before launch with bots.

**Agent zoo** (all against the headless engine):

- Random and scripted heuristics (aggro/defensive/economy) — fast baselines; divergence between
  them is a signal of meaningful choice (Holdfast's rule: if all heuristics converge on the same
  strategy, the game lacks choice).
- **MCTS with determinisation** (information-set MCTS over hidden draw order) — strong,
  training-free, ~1k rollouts/decision is enough for combat; use it as the "competent human"
  proxy.
- **Learned policy** (PPO or AlphaZero-style self-play on combat; a separate bandit/regression
  model for out-of-combat choices such as card rewards and map paths). Train once per content
  milestone; use the policy as the "expert human" proxy and for the run-coach (§4).

**Metrics per build** (nightly CI artefact):

- Win rate by character × ascension × agent; target bands (e.g. MCTS 35–55% at A0).
- Card pick rate vs win-rate-when-picked (the classic StS community statistic) and "never
  picked" / "always picked" outliers.
- Archetype diversity: entropy of winning-deck clusters (see §5 embeddings); number of distinct
  winning archetypes per character ≥ 3.
- Fight length distributions, damage-taken curves by act, time-to-kill per enemy.
- Exploit search: run **adversarial optimisation** (CMA-ES / evolutionary search / Bayesian
  optimisation over deck composition, or MCTS with a "maximise damage in one turn" objective)
  to find degenerate combos before players do. Flag anything above a damage cap.

**Formulations for tuning numbers.**

- Treat each card's numeric parameters \(\theta\) as decision variables and the simulator as a
  black box producing metrics \(m(\theta)\). Minimise a weighted deviation from target bands
  subject to monotonicity constraints (upgrades strictly better, rarity ordering) using
  derivative-free optimisation (Nelder–Mead/CMA-ES/Bayesian optimisation with a GP surrogate).
  Budget: a few thousand sim batches per pass.
- For discrete parameters (costs, counts), a MILP over a pre-computed power-level table
  (power estimated by regression on sim outcomes) with constraints on curve shape per rarity.
- After launch, run **balance patches as bandit experiments** behind feature flags with Thompson
  sampling on telemetry (opt-in), so you measure the effect of a nerf rather than guess.

## 2. Run and map generation by constraint solving (player-facing hook candidate)

**Value.** Most games generate maps with hand-tuned random rules. You can *solve* for runs with
pacing guarantees and still have them feel random — and you can tell players this ("every run is
designed for you").

**Formulation.** The act map is a layered DAG. Use **CP-SAT (OR-Tools)** or a MaxSAT solver to
assign node types subject to: elite spacing (no two elites within k steps on any path), at
least one rest before the boss on every path, shop/event quotas per path, a difficulty-curve
envelope (sum of encounter difficulty along any path within bounds), and *novelty* constraints
relative to the player's recent runs (do not repeat the same enemy triad in consecutive runs).
Randomness enters through a random objective (random weights on tie-breaking terms) and random
seeds; determinism is preserved by seeding the solver. Solve time is milliseconds at this size.

**Extensions.**

- Encounter composition as a knapsack: pick enemy groups whose "threat vector" (burst, chip,
  debuff, scaling) complements what the player's current deck is weak against *just enough* —
  with a cap so it is a nudge, not rubber-banding.
- "Daily seed" generation that is solved to be fair across characters (equal expected
  difficulty under the MCTS agent) — a marketing-friendly property.

## 3. Reward offers with diversity guarantees (player-facing, cheap, distinctive)

**Value.** The three-card reward is the core decision in the genre. Pure uniform sampling makes
dead offers; naive "smart" offers make runs feel scripted.

**Formulation.** Sample card offers from a **determinantal point process (DPP)** whose kernel
combines quality (a learned or hand-set per-card utility conditioned on deck state) and a
similarity term from card embeddings (§5). A k-DPP with k=3 gives offers that are individually
reasonable *and* mutually diverse (one scaling card, one defensive, one synergy piece) with
mathematically controlled randomness; expose a single "offer temperature" knob per ascension.
Compute cost is trivial (3×3 kernels).

The same machinery produces shop inventories, event choices and relic pools, and it generalises
to a **pity system** that is provably bounded (Markov chain with absorbing "guaranteed rare"
state) rather than hidden.

## 4. Run-coach and explainability (player-facing, post-EA)

- An optional in-run assistant: "your deck's win probability by agent playouts is 62%; the
  biggest marginal gain among this offer is card X (+4%)". Computed by a few hundred fast
  playouts with the learned policy; shown only on request to keep the game honest.
- Post-run report: a timeline of win-probability, the three most impactful decisions
  (counterfactual replays thanks to determinism), archetype label.
- Accessibility: "suggest a play" button powered by the same agent.

This is also content: the StS community loves run analysis; this is built-in.

## 5. Player modelling and content analytics (developer- and community-facing)

- **Card embeddings** (card2vec from co-occurrence in winning decks, or a graph embedding on the
  synergy graph from the simulator) → archetype clustering, synergy maps, a "synergy web"
  visualisation that can be a feature (unlockable codex page showing cards that have won
  together).
- **Telemetry** (opt-in, anonymised): run logs as compact action lists (determinism makes them
  tiny). Pipeline: client → HTTPS endpoint → Parquet on object storage → DuckDB/Polars notebooks
  → nightly dashboards. Keep it under GDPR consent rules.
- **Anomaly detection** on leaderboard submissions (isolation forests on score/turn/time
  features, plus replay verification by re-simulating the submitted action list — cheating is
  provably detectable because the run is deterministic).
- **Difficulty calibration from real players**: fit an IRT-style model (player skill × encounter
  difficulty) to telemetry; feed the estimates back into the map solver's difficulty envelope.

## 6. Progression and cosmetic economy design (business-facing)

- Unlock pacing as an optimisation: given measured session lengths and retention curves, choose
  unlock thresholds to keep the "next unlock" ETA inside a target band (e.g. 20–40 min) for
  the p25–p75 player — a simple constrained least-squares over thresholds, re-solved per patch.
- Cosmetic rotation (seasonal outfits in a shop with earned currency) scheduled as an assignment
  problem so every character gets fresh items in every window; no gacha.
- The adult layer uses the same unlock system with its own thresholds; no paywall differences.

## 7. LLM-assisted content authoring behind hard validators (developer-facing)

The Cardiverse pattern: generate → validate → evaluate → human picks.

1. A design brief ("a 2-cost rare for the Oracle archetype that converts block into draw").
2. The LLM proposes N candidates in the content DSL.
3. Schema validation rejects malformed cards; a static linter rejects known-degenerate patterns.
4. The simulator estimates power level, pick-rate and archetype fit; the DPP picks a diverse
   shortlist.
5. You choose, rename, rewrite the flavour text, and commission the art recipe (doc 05).

Also: rule-text drafting with a glossary, localisation first-pass with your own terminology
database (human review for CJK), event writing with branching validated by a reachability check,
and automated "tooltip consistency" checks.

## 8. ML in the art pipeline (developer-facing; details in [05](05-ai-assisted-art-pipeline.md))

- A **style LoRA trained on your own finished paintings** so generations converge on your style
  rather than the model's default (and to keep the "partial AI use" classification credible).
- Auto-tagging (WD14/CL tagger) of the asset library for search; palette-consistency checks
  (ΔE against the character's palette); segmentation (SAM) to split your flats into Live2D
  layers; anime-specific upscalers; **texture-atlas packing as 2D bin-packing** (your optimiser,
  not a heuristic); automatic sprite-sheet trimming and pivot detection.

## 9. Sequencing

| Phase | Build this |
| --- | --- |
| Pre-production | Deterministic core, replay format, random + heuristic agents, nightly sim report |
| Vertical slice | MCTS agent, pick/win statistics, exploit search, first map solver |
| Demo | DPP offers, daily seed, card embeddings for the codex |
| Early Access | Telemetry, leaderboard verification, learned policy, run-coach beta, bandit-based balance patches |
| 1.0 | IRT difficulty calibration, unlock-pacing optimiser, full post-run report |
| Post-1.0 | Expansion authored with the LLM-behind-validators pipeline; mod-data ingestion into the sim |

## 10. Why this is also marketing

"Balanced by a million bots and a solver", "every run is designed, not rolled", "built-in run
analysis", "provably fair daily seeds", "you can see the synergy web". Each is a dev-log, a
Reddit post, and a line in the store description. This is the genre whose fans read spreadsheets
for fun; give them the spreadsheet.
