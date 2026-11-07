# CARD-IMPACT-001: per-card ablation of the P-A and P-B starting decks

> Status: **FACTS ONLY. NOT A VERDICT, NOT A BALANCE PROPOSAL.** RP-30E (#41, #57). No EXP-001 question is answered here. Ran 2026-11-07 on `rp_sim` at `78d02b2`-era sources (rules unchanged since; GDScript-only commits in between).
> Method: `game/tools/experiments/card_impact.py`. 10,000 games per condition, seeds `1..10000` (`--seed 1 --games 10000`, game `g` uses seed `1+g`), policy `greedy`, `--max-turns 200 --max-actions 10000`, each run pinned with `taskset -c 0 nice -n 19`. Baseline and ablation share the seed set, so rows pair one-to-one by `seed`.

## What was measured

For each catalog (`p_a`, `p_b`) and each distinct card in that catalog's starting deck (`p_a_full.json` / `p_b_full.json`, 20 distinct cards each), every copy of the card was removed from a scratch copy of the deck (written under the scratch dir only, never under `game/data`; the catalog is untouched) and the full run (`p_a_run.json` / `p_b_run.json`, fights E1–E3) was replayed with the same seeds.

- **Win** of a run: `fights_won == fight_count` (all three fights won).
- **HP lost** over a run: first encounter's starting `player_hp` (40) minus the row's `hp_end` (HP carries through `next_fight`; no healing).
- Per card, the paired difference (ablation − baseline) of win rate and of mean HP lost, with a normal-approximation 95% interval (`mean ± 1.96·sd/√n`, n = 10,000). An interval that includes zero is marked **no detectable effect**.
- Sign convention: **negative Δ win rate / positive Δ HP lost means removing the card hurt** — the card is above the deck's average. Positive Δ win rate means removing the card helped (see the deck-thinning caveat).

Baseline win rates: **p_a 87.91%** (mean HP lost 29.40 of 40), **p_b 100.00%** (mean HP lost 10.85 of 40).

## Results

Raw JSON per catalog: `/tmp/card-impact-001/<catalog>/results.json` (regenerate with the script; `--out-dir`).

### p_a

| card | kind | d win rate | 95% CI | d mean HP lost | 95% CI | verdict |
| --- | --- | --- | --- | --- | --- | --- |
| draw | shared | +3.67 pp | [+2.83, +4.51] | -1.288 | [-1.488, -1.089] | detectable |
| energy | shared | +3.67 pp | [+2.83, +4.51] | -1.288 | [-1.488, -1.089] | detectable |
| weak | shared | +3.67 pp | [+2.83, +4.51] | -1.288 | [-1.488, -1.089] | detectable |
| recover | shared | +3.66 pp | [+2.82, +4.50] | -1.311 | [-1.511, -1.111] | detectable |
| focus | shared | +3.62 pp | [+2.78, +4.46] | -1.311 | [-1.511, -1.111] | detectable |
| tease | catalog | +3.59 pp | [+2.75, +4.43] | -1.325 | [-1.524, -1.125] | detectable |
| afterglow | catalog | +3.56 pp | [+2.71, +4.41] | -1.296 | [-1.497, -1.095] | detectable |
| mutual_gaze | catalog | +3.35 pp | [+2.50, +4.20] | -1.230 | [-1.432, -1.029] | detectable |
| soften | catalog | +3.17 pp | [+2.32, +4.02] | -1.180 | [-1.381, -0.979] | detectable |
| pressure | shared | +2.83 pp | [+1.98, +3.68] | -1.103 | [-1.303, -0.902] | detectable |
| escalate | catalog | +1.59 pp | [+0.71, +2.47] | -0.748 | [-0.950, -0.546] | detectable |
| advance | shared | -1.73 pp | [-2.65, -0.81] | +0.101 | [-0.101, +0.304] | detectable |
| feint | shared | -2.59 pp | [-3.53, -1.65] | +0.685 | [+0.486, +0.885] | detectable |
| withdraw | shared | -3.77 pp | [-4.73, -2.81] | +1.640 | [+1.448, +1.832] | detectable |
| tempt | catalog | -4.16 pp | [-5.12, -3.20] | +0.877 | [+0.677, +1.077] | detectable |
| break_point | catalog | -4.81 pp | [-5.79, -3.83] | +1.042 | [+0.840, +1.243] | detectable |
| parry | shared | -5.77 pp | [-6.76, -4.78] | +2.122 | [+1.929, +2.314] | detectable |
| hold_back | catalog | -5.98 pp | [-6.97, -4.99] | +2.218 | [+2.025, +2.411] | detectable |
| strike | shared | -16.00 pp | [-17.09, -14.91] | +3.248 | [+3.052, +3.445] | detectable |
| block | shared | -16.88 pp | [-17.97, -15.79] | +4.405 | [+4.220, +4.590] | detectable |

### p_b

| card | kind | d win rate | 95% CI | d mean HP lost | 95% CI | verdict |
| --- | --- | --- | --- | --- | --- | --- |
| block | shared | +0.00 pp | [+0.00, +0.00] | +1.325 | [+1.152, +1.497] | detectable |
| weave_guard | catalog | +0.00 pp | [+0.00, +0.00] | +1.115 | [+0.945, +1.286] | detectable |
| parry | shared | +0.00 pp | [+0.00, +0.00] | +0.995 | [+0.827, +1.162] | detectable |
| withdraw | shared | +0.00 pp | [+0.00, +0.00] | +0.548 | [+0.380, +0.716] | detectable |
| anchor | catalog | +0.00 pp | [+0.00, +0.00] | +0.473 | [+0.305, +0.640] | detectable |
| lunge | catalog | +0.00 pp | [+0.00, +0.00] | -0.070 | [-0.234, +0.093] | no detectable effect |
| feint | shared | +0.00 pp | [+0.00, +0.00] | -0.096 | [-0.262, +0.070] | no detectable effect |
| tempo | catalog | +0.00 pp | [+0.00, +0.00] | -0.739 | [-0.900, -0.578] | detectable |
| draw | shared | +0.00 pp | [+0.00, +0.00] | -0.770 | [-0.933, -0.607] | detectable |
| energy | shared | +0.00 pp | [+0.00, +0.00] | -0.770 | [-0.933, -0.607] | detectable |
| weak | shared | +0.00 pp | [+0.00, +0.00] | -0.770 | [-0.933, -0.607] | detectable |
| focus | shared | +0.00 pp | [+0.00, +0.00] | -0.783 | [-0.947, -0.620] | detectable |
| recover | shared | +0.00 pp | [+0.00, +0.00] | -0.791 | [-0.955, -0.627] | detectable |
| pivot | catalog | +0.00 pp | [+0.00, +0.00] | -0.797 | [-0.960, -0.633] | detectable |
| pressure | shared | +0.00 pp | [+0.00, +0.00] | -0.813 | [-0.976, -0.649] | detectable |
| weave_strike | catalog | -0.01 pp | [-0.03, +0.01] | +0.321 | [+0.154, +0.489] | detectable |
| strike | shared | -0.01 pp | [-0.03, +0.01] | +0.223 | [+0.056, +0.389] | detectable |
| advance | shared | -0.01 pp | [-0.03, +0.01] | -0.244 | [-0.409, -0.079] | detectable |
| measured_cut | catalog | -0.02 pp | [-0.05, +0.01] | +2.385 | [+2.214, +2.556] | detectable |
| cross | catalog | -0.04 pp | [-0.08, -0.00] | +0.274 | [+0.099, +0.448] | detectable |

## Reading and caveats

- **Deck thinning.** Ablation removes the card *and* shrinks the deck, so with a fixed draw count the remaining cards cycle faster. Positive Δ win rate on low-impact cards (draw, energy, weak, recover, focus in P-A) is mostly that concentration effect, not proof the card is bad.
- **P-A Allure-feeding caveat.** In P-A, shared cards feed the Allure meter (every play can move it), so a shared-card ablation mixes the card's own effect with the meter's band/threshold/Climax economy. `advance` is included as required: removing it costs **−1.73 pp win rate [−2.65, −0.81]** (HP-lost interval includes zero: no detectable effect on HP) in P-A — read that number with the meter caveat; its direct damage is a 9-damage primitive (rules-v0 Q20 lock), and the measured effect includes whatever Allure it would have fed.
- **P-B win-rate ceiling.** The P-B baseline wins 100.00% of seeds, so every win-rate ablation there is ≈ 0 and marked no detectable effect on that metric; **mean HP lost is the sensitive metric in P-B**. `lunge` and `feint` show no detectable effect on either metric in P-B.
- `strike` and `block` dominate P-A (−16.00 pp and −16.88 pp win rate when removed); in P-B their removal barely moves the ceiling but costs HP (+0.22, +1.33).
- Greedy policy only; one seed base (1). The 95% intervals are normal approximations on paired per-game differences, not bootstrap.
- One condition took ≈ 10 s (10,000 games) per catalog on core 0; 21 conditions per catalog, ≈ 7 min total.
