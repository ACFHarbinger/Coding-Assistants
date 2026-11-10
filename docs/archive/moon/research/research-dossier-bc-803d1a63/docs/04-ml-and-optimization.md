# 04 — Mathematical Optimization and ML: where it pays off

The founder's background is the team's unfair advantage, but only if it is pointed at the problems that actually gate a small-team deckbuilder: balance, content throughput, and knowing what players do. Everything here is designed to run **offline** on the headless core from `03`. Runtime generative content is deliberately excluded (Steam disclosure burden, AO prohibition on live generation, player hostility, and it is not where the value is).

## 1. Simulation infrastructure (prerequisite)

Build this first; everything else is a consumer of it.

- `sim-cli`: `sim run --seeds 0..9999 --policy mcts:200 --content base@git-sha --ascension 5 --out runs.parquet`. Target throughput: ≥1,000 full runs/minute/core with a heuristic policy, ≥50/minute with a 200-rollout MCTS; the C++ `sts_lightspeed` simulator shows what a tuned simulator can do (it ships a 412-dim NN observation interface).
- Policies ship with the core: `Random`, `Heuristic` (hand-written priorities), `Greedy1Ply`, `MCTS(n)`, and later `Learned(path)`. Determinism + event log = every anomalous run is replayable in the client.
- Metrics per run: win/loss, floor reached, HP trajectory, damage dealt/taken per encounter, deck composition over time, card pick/skip rates per offer, relic impact, time-to-kill per enemy, "dead turn" count.
- Golden-replay tests: a fixed seed set with checksums on the event log, run in CI; any rules change that alters outcomes must update the goldens deliberately.

## 2. Balance as an optimization problem

### 2.1 Formulation

Let $\theta$ be the numeric content vector (card costs, damage/block values, enemy HP and intents, reward probabilities, shop prices). Let $M(\theta)$ be the simulated metric vector under a reference policy set. Define balance targets as constraints and a loss:

- Win rate per character per ascension within a band (e.g. A0: 55–70% for `MCTS(200)`, 15–25% for `Heuristic`).
- Card pick-rate entropy: no card chosen >X% or <Y% of the time when offered at a given act; archetype coverage (every intended archetype reaches ≥Z% of winning decks).
- Encounter difficulty curve monotone-ish with bounded variance; elite/boss damage-taken distributions with a target median and tail.
- Dead-turn rate below a threshold (fun proxy).

Then minimise

$$\sum_k w_k \,\mathrm{dist}\big(M_k(\theta), T_k\big) + \lambda\,\lVert\theta - \theta_0\rVert_1$$

subject to designer-locked parameters and integrality.

### 2.2 Methods that fit a noisy, expensive, mixed-integer black box

- **Bayesian optimization with batch acquisition** (BoTorch/Ax or Optuna's TPE) over 20–80 "live" parameters at a time; each evaluation is 2–10K seeded runs. Use common random numbers (fixed seed sets) to reduce variance between candidates.
- **CMA-ES / evolutionary strategies** when the live parameter count climbs past ~100 and gradients are meaningless.
- **Trust-region / local refinement** around the designer's current values with an L1 penalty, so the optimizer proposes small, explainable deltas rather than rewriting the game ("+1 block on card X, −3 HP on elite Y").
- **Multi-fidelity**: screen candidates with `Heuristic` at 500 runs, promote to `MCTS` at 5,000 runs (successive halving / Hyperband).
- **Sensitivity analysis** (Sobol indices or simple one-at-a-time sweeps) to tell the designer *which* knobs matter — usually more valuable than the optimum itself.

Deliverable: a `balance report` artefact per content change (PR comment from CI) with metric deltas, confidence intervals, and the top sensitivities. This turns balancing from a weeks-of-playtest problem into a review step, which is the main way a 1–3 person team keeps 300+ cards coherent.

### 2.3 What the optimizer must not do

- Chase a single scalar. Optimise to bands and distributions; the designer owns the targets.
- Trust one policy. Human-like play differs from MCTS; keep a diverse policy set and weight the metrics by how human-like each policy is on telemetry (§5).
- Flatten variance. Roguelikes need swingy outliers; constrain the *tails*, not just the means.

## 3. Agents as playtesters (search and RL)

What is known to work on Slay the Spire-class games:

- **MCTS for combat** with a hand-made evaluation function is strong and cheap; the published `sts-rl-agent` keeps MCTS for combat and learns only the non-combat decisions.
- **Small learned policies for judgment decisions** (map path, card reward, shop, rest site, events): a ~100K-parameter MLP trained with REINFORCE moved A0 Ironclad from 31.2 to 42.5 average floors and 6% → 14% win rate over stock heuristics on fixed seeds. Judgment decisions compress into small networks; planning decisions resist (imitation of MCTS combat capped at 0.44 accuracy because the teacher sees future draw order).
- **PPO + LSTM over a faithful combat simulator** (`SlayTheSpireSolve`) works for single-character combat with curriculum learning.
- **LLM agents** can play simplified versions from card text alone with decent long-horizon planning but poor move optimality (ACM 2024 study on a mini-StS) — useful as a *readability* probe ("can a language model understand this card from its text?"), not as a balance oracle.
- **MiniStS** (research testbed) is a reference for rule-mutating card systems if the design goes that way.

Plan:

1. Ship `MCTS(n)` in the core early; it doubles as the "hint" / "undo-preview" feature and as a cheat-detection baseline.
2. Train judgment-decision policies per character once content stabilises (cheap, repeatable).
3. Keep a **population** of agents (random, heuristic, MCTS at several budgets, learned, plus "persona" heuristics: greedy-attack, turtle, synergy-chaser) to approximate the player skill distribution.
4. Use agents for regression: any content PR runs the population on the golden seed set and flags metric drift.

## 4. Procedural generation as constraint solving

- **Map/act generation** as a CSP/ILP: node counts per type, path diversity, minimum distance between elites, guaranteed shop/rest reachability, difficulty budget per path. Solve with OR-Tools CP-SAT at authoring time (ship tables) or at runtime (milliseconds for this size).
- **Encounter composition**: enemy groups chosen to hit a target "threat budget" with archetype variety constraints; same solver.
- **Card pool shaping per run**: adjust offer weights so that the archetype the player is drafting stays reachable without becoming deterministic — a bandit-style controller with a designer-set exploration floor. Disclose nothing: this is deterministic logic, not generative content.
- **Daily/weekly challenge seeds**: search for seeds whose simulated metric profile matches a desired difficulty — an offline selection problem.
- **Boss/enemy intent scripts**: small finite-state machines whose transition weights are tuned by the balancer rather than generated.

## 5. Telemetry and player modelling

- Opt-in telemetry, minimal schema: run id, seed, content version, decisions (as event log deltas), outcome, platform, session length. Self-host (PostHog or ClickHouse) to keep the adult-layer data off third-party clouds and to simplify GDPR.
- Uses: calibrate which simulated policy best matches real players by segment; detect dominant strategies before the subreddit does; identify "trap" cards (high pick, low win contribution — estimated with simple causal adjustments on deck composition); tune Ascension steps; feed the balance optimizer's weights.
- Post-launch cadence: weekly balance report from telemetry + simulation; monthly content patch.

## 6. Smaller wins with high leverage

- **Deck-strength estimator** (gradient-boosted model over deck/relic features → expected win probability) for an in-game "run score", for streamer overlays, and as a sanity check in the reward UI.
- **Card text QA**: rule-based + LLM linting of card text against the effect DSL (does the text match the implemented effect? is it under the length budget in all 10 languages?). Agent-run in CI.
- **Localisation drift detection**: embeddings to flag translations whose meaning diverged after a card change.
- **Difficulty assist**: a rules-based dynamic difficulty option (not hidden), parameterised from the balancer's sensitivity table.
- **Price/discount experiments**: Steam regional pricing and discount depth as a bandit problem across sales events (small but free money).

## 7. What not to build

- Runtime LLM dialogue/content for the adult layer (prohibited for AO live generation on Steam; disclosure and guardrail burden; audience hostility).
- A general "AI art generator" inside the game.
- A proprietary ML platform. Python + Polars/Parquet + Optuna/BoTorch + OR-Tools + PyTorch is enough; the differentiator is the simulator and the formulation, not infrastructure.

## 8. Order of work

1. Headless core + `sim-cli` + golden replays (prototype phase).
2. Heuristic + MCTS policies; balance report in CI (vertical slice).
3. Bayesian balancer on live parameters; sensitivity reports (production).
4. Constraint-based map/encounter generation (production).
5. Learned judgment policies + persona population (content lock).
6. Telemetry ingest + calibration (Early Access).
7. Deck-strength estimator, challenge-seed search, text QA (EA → 1.0).
