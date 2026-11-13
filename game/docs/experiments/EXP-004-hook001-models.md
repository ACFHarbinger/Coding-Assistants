# EXP-004: HOOK-001 sim, models 1–5

Measurement only, 2026-11-13. This file does not decide HOOK-001, does not
change P-A or P-B card numbers, and does not lock balance. Thresholds taken
from the test plan are **[H]** and stay hypotheses. `HOOK-001.md` is not written.
The transfer bullet in this file failed on the control. [EXP-005](EXP-005-hook001-transfer.md)
replaces that score, keeps the 5pp bar, and records model 5. The sim numbers
here stand.

HP lost on the 3-fight run is `40 - hp_end` when `hp_end > 0`, otherwise 40.
A loss is the full starting pool. Win rate is reported. The greedy policies
sit at the ceiling, outside [15%, 90%], so win rate is not a pass line.
Paired means use the sample standard deviation: mean ± 1.96 · sd/√n.
Win-rate intervals, where shown, use
difference = (candidate-only wins − baseline-only wins) / n and
SE = √((discordant pairs) / n²).

## What ran

Release `rp_sim`, g++ 13.3.0, `taskset -c 0`, `nice -n 19`. Seeds 1..10000.
Run file `game/data/runs/p_a_run.json`. Deck `game/data/decks/hook001_combined.json`
(25 cards) over `game/data/cards/hook001/`, which overrides Advance (damage 9
only) and Mutual Gaze's sentence. The damage on Mutual Gaze is still gated by
`"band": "abandon"`. Stance passives are the code rule: Composure +2 block on
every Block effect, Abandon +2 damage on every Damage effect. Flags default
off. The shipped `p_a` and `p_b` catalogs were not edited.

Policies: `random`, `greedy`, `greedy_meter`, `greedy_stance`, `greedy_both`.
`kMeterPointWeight` stays 1 and `kClimaxSkipValue` stays 8. Stance valuation
uses flip value 2 and Abandon-end weight 2, both **[H]**.

Cells: model 1 `m1`; model 2 `m2_default`; model 3b `m3b_default`; model 3a
`m3a_lock`; model 4 `m4_default`. Exams: the 12 authored pairs plus 1,000
generated fixtures (seed 1..1000, empty draw pile, search cap 8 plays, score
is public HP only). Model 5 was not run. The mild and cheap variants were not
run: the defaults were not in the plan's sharp, invisible, or flip-collapsed
sim bins.

## Regression

Hook flags omitted. A double run of the first 1,000 `greedy_meter` games and
of the first 1,000 `greedy_blind_strict` games on the shipped P-A 3-fight run
was byte-identical, including each row's `log_fnv1a`. On model 1, the first
1,000 rows of the 10,000-game `greedy_stance` and `greedy_both` files match a
fresh 1,000-game run. `rp_sim_tests` still matches the checked E1 greedy
golden (seeds 7..16). The EXP-001 JSONL prefix is not stored in the repo, so
this is that double-run plus the golden, not a `cmp` against an archived
EXP-001 file.

## Model 2 sanity table

Default multipliers, floor toward 0. `test_hook001_models` locks these cells.
A Climax reached in Composure still drops the meter to 5. Tease's +1 in
Composure scales to 0 and writes no `MeterChanged`.

| Raw delta | Composure | Abandon |
| ---: | ---: | ---: |
| +1 | +0 | +2 |
| +2 | +1 | +4 |
| +3 | +1 | +6 |
| −1 | −2 | −1 |

## Model 1 control

| Policy | Win rate | Mean HP lost | Climax rate (fights) | Flips / fight |
| --- | ---: | ---: | ---: | ---: |
| `random` | 22.44% | 37.761 | 2.82% | 1.376 |
| `greedy` | 99.98% | 11.949 | 0.00% | 1.084 |
| `greedy_meter` | 99.98% | 12.331 | 1.58% | 0.961 |
| `greedy_stance` | 100.00% | 10.469 | 0.00% | 1.692 |
| `greedy_both` | 100.00% | 11.100 | 0.49% | 1.628 |

Both-aware advantage versus `greedy_stance`: **−0.631 HP** [−0.713, −0.549].
Positive would mean `greedy_both` lost less HP than the better specialist.
Here the interval is entirely below 0: stacking the two valuations is worse
than stance alone. The plan treats that control result as a reason to try a
feed, and sets the feed interaction bar at **+1.0 HP [H]**.

Off-band share of two-faced plays, `greedy_both`: **41.36%** (41,021 / 99,180).
Neutral counts as off-band.

Generated Aster–Thalassa agreement of the public-HP optimum: **53.20%**
[50.11%, 56.29%] on 1,000 fixtures. Conflict rate **46.80%**, above the 15%
floor, so the bank was not extended.

## Cells against model 1, same deck and seeds

`greedy_both` HP lost and per-seed Climax-rate difference are candidate minus
model 1. Negative HP is an improvement.

| Cell | Sim bin | HP lost, both | HP diff vs model 1 | Climax-rate diff | Verdict under the written bars |
| --- | --- | ---: | --- | --- | --- |
| 2 `m2_default` | candidate | 9.918 | **−1.183** [−1.276, −1.089] | **+0.136** [0.133, 0.140] | sim bars favour 2; transfer bullet fails, including on the control |
| 3b `m3b_default` | candidate | 8.622 | **−2.478** [−2.564, −2.393] | −0.003 [−0.003, −0.002] | sim bars favour 3b; transfer bullet fails the same way |
| 3a `m3a_lock` | report | 14.260 | **+3.160** [3.047, 3.273] | +0.011 [0.009, 0.012] | does not favour the lock |
| 4 `m4_default` | candidate | 11.517 | **+0.417** [0.354, 0.480] | −0.002 [−0.003, −0.002] | flips survive and some are refused; HP does not improve |

No cell clears every written bar. Model 5 was not run.

## Different skills

Primary bar, generated fixtures. Model 1 agreement is the baseline A₁ = 53.20%.

| Cell | Agreement | Conflict | Versus A₁ |
| --- | ---: | ---: | --- |
| 1 `m1` | 53.20% | 46.80% | baseline |
| 2 `m2_default` | 52.80% | 47.20% | −0.4 pp |
| 3b `m3b_default` | 52.40% | 47.60% | −0.8 pp |
| 4 `m4_default` | 52.40% | 47.60% | −0.8 pp |
| 3a `m3a_lock` | 56.10% [53.02%, 59.18%] | 43.90% | +2.9 pp |

None reach A₁ + 15 pp or 80% agreement. Conflict stays above half of model 1's
conflict and above 15%. On that primary bar the feeds do not collapse the two
exams.

Authored pairs, model 1. The same agree/disagree split holds for models 2, 3b,
and 4; a few sequences change by a card. P02 and P11 agree, as the control
pairs should. P01, P04, P05, P07, and P12 also agree. P03, P06, P08, P09, and
P10 disagree.

| Id | Agree | Aster optimum | Thalassa optimum |
| --- | --- | --- | --- |
| P01 | yes | strike, tease, tempt, strike, end | same |
| P02 | yes | strike, tease, tempt, strike, end | same |
| P03 | no | tempt, strike, tease, strike, end | hold_back, tease, strike, hold_back, end |
| P04 | yes | weave_guard, tease, weave_guard, end | same |
| P05 | yes | weave_strike, tease, tempt, weave_strike, end | same |
| P06 | no | escalate, break_point, pivot, tempt, end | escalate, weave_strike, pivot, break_point, end |
| P07 | yes | pivot, strike, tease, tempt, strike, end | same |
| P08 | no | anchor, weave_guard, parry, end | anchor, pivot, weave_guard, anchor, end |
| P09 | no | measured_cut, weave_strike, end | measured_cut, tempt, end |
| P10 | no | afterglow, draw, afterglow, escalate, end | hold_back, weave_guard, end |
| P11 | yes | weave_strike, end | same |
| P12 | yes | tempt, pivot, weave_strike, tempt, end | same |

P01 agrees because Allure 9 plus Tease reaches Climax, the Aster hit is
skipped, and the same line also spends the damage cards. Charge does not
punish that line on public HP. Ending stance is not in the score, so a line
whose only difference is the stance left for Aster's next intent ties or loses
to a line with more damage.

Secondary transfer. Share of generated fixtures where the policy's full turn
matches the exhaustive optimum:

| Cell | Meter on Thalassa | Stance on Thalassa | Stance on Aster | Meter on Aster |
| --- | ---: | ---: | ---: | ---: |
| 1 | 6.8% | 7.7% | 6.8% | 6.1% |
| 2 | 8.6% | 7.2% | 6.5% | 7.8% |
| 3b | 7.2% | 8.5% | 7.2% | 7.0% |
| 4 | 6.4% | 7.5% | 6.4% | 5.7% |

Every gap is inside 5 percentage points, and model 1 is inside that band too.
The plan's sentence "if both specialists are within 5 pp of each other on both
exams, the skills have collapsed" therefore fires for the control and for
every feed. The one-step greedy policies are not tracking the exhaustive
public-HP optimum (accuracy stays under 9%). That bullet is why no cell is
marked working, and why model 5 was not run. It does not, by itself, say a
feed fused the exams: the control fails the same comparison, and the agreement
rates above do not spike.

## Model 2 `m2_default`

Not the sharp drop. Among `greedy_both` fights whose Allure-gaining plays were
majority-Abandon, Climax rate is **21.1%** (4,239 / 20,069), not ≥ 80%. Among
fights that never entered Abandon, Climax rate is **0%** (0 / 1,058), which is
the ≤ 5% half of that bar on its own. The bar needs both halves. Off-Abandon
end-of-turn share is 58.0% for `greedy_both` and 69.1% for `greedy_meter`, not
under 15%.

Climax is higher than model 1 and not automatic: 14.14% of fights
(4,241 / 30,000) against 0.49%. `greedy_both` HP lost improves by 1.183
[1.089, 1.276]. Both-aware advantage versus `greedy_stance` is **+0.083 HP**
[0.015, 0.150]. The interval excludes 0 and the gain is under the +1.0 HP
**[H]** interaction bar.

On the model 2 sim bars this cell is working: not too sharp, Climax up, HP
improved, primary different-skills bar passed. The transfer bullet fails in
the same way as model 1. The +1.0 interaction bar is not met.

## Model 3b `m3b_default`

Off-band share **37.73%** (34,749 / 92,087), above 20% and not under 10%. Not
a soft fusion on that bar. `greedy_both` HP lost improves by 2.478
[2.393, 2.564]. `greedy_stance` is lower still, at 8.000 HP lost.
Both-aware advantage is **−0.622** [−0.697, −0.548]: the combined valuation is
worse than the stance specialist. The plan says that is not a rule failure by
itself.

On the model 3b sim bars this cell is working. The transfer bullet fails like
the control. Interaction is not +1.0 HP.

## Model 3a `m3a_lock`

`greedy_both` loses 3.160 more HP [3.047, 3.273] than model 1. Mean legal
actions on its decisions fall from 3.92 to 3.68. Off-band share among plays
that still resolve is 30.88% (21,945 / 71,073). Neutral is off-band in the
metric and 3a still allows both faces there, so the share does not go to zero.
Agreement rises 2.9 pp, not a spike. This does not favour the lock.

## Model 4 `m4_default`

Flips per fight for `greedy_both`: **1.446**, which is 88.8% of model 1's
1.628. Above 60% of model 1 and above 0.6. Not the "hook dies" bin (under 40%
or under 0.3).

Climax rate 0.253% (76 / 30,000) against model 1's 0.49%. Half of model 1 is
0.245%. The upper end of model 4's proportion interval is 0.310%, so the rate
is not detectably below half of model 1. Both rates are small.

At Allure 6–9, `greedy_both` refuses a flip that `greedy_stance` takes in
**912 / 10,253** decisions (**8.89%**), above the 5% bar. Decision divergence
versus `greedy_meter` is 10.6% and versus `greedy_stance` is 14.9%
(329,628 decisions).

HP lost is worse by 0.417 [0.354, 0.480]. Both-aware advantage versus stance
is **−1.032** [−1.125, −0.940]. The flip cost does not kill weaving, and the
meter-aware term does refuse some high-Allure flips. It does not improve HP.

## What the bars favour

No parameterization is a full pass. The transfer bullet fails for model 1 and
for every feed, so model 5 was not run: the plan runs it only after a working
model 2 cell and a working model 3b cell.

Set that shared transfer result aside and the sim bars favour **model 2**
(Climax becomes more common without the 80% sharp collapse, and HP lost falls)
and **model 3b** (off-band play stays common, and HP lost falls further).
They do not favour **model 3a**. **Model 4** keeps flips and produces the
high-Allure refusal the plan asked for; it does not improve HP. None of the
feeds reach a both-aware advantage of +1.0 HP over the better specialist.
Model 2 is the only positive interaction, at +0.08 HP.
