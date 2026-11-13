# EXP-005: HOOK-001 transfer check, and model 5

Measurement only, 2026-11-13. Follow-up to
[EXP-004](EXP-004-hook001-models.md). This file does not decide HOOK-001, does
not change P-A or P-B card numbers, does not rename stances, and does not lock
balance. Thresholds taken from the test plan stay **[H]**. `HOOK-001.md` is
not written. [EXP-006](EXP-006-model5-grid.md) is the model 5 grid on this
baseline. The exam score in this file is the one that grid keeps.

HP lost, paired intervals, and the McNemar win-rate interval are the same
conventions as EXP-004. The gap in a transfer row is the share of generated
fixtures where the home specialist's outcome is strictly better, minus the
share where the other specialist's is. The interval is mean ± 1.96 · sd/√n on
that paired +1 / 0 / −1.

## Why the control failed

The EXP-004 bullet scored each specialist by exact equality of its whole turn
with the exhaustive public-HP line. On the 1,000 generated fixtures (seed 1,
the same bank):

- Optimum agreement is **53.20%** [50.11%, 56.29%], the EXP-004 figure.
  Conflict is 46.80%.
- Full-line match on model 1 is 6.8% (meter on Thalassa), 7.7% (stance on
  Thalassa), 6.8% (stance on Aster), and 6.1% (meter on Aster). Every gap
  sits inside 5 percentage points. Mean line length is about 3.1 cards.
- Those one-step policies played the **same sequence on Aster and on
  Thalassa in 1,000 of 1,000 fixtures.** The probe scores damage, block,
  Allure, and the flip and Abandon-end bonuses. It does not resolve the shown
  intent. Aster's reflection is published after that intent
  (`publish_reflection`: Abandon arms Attack 9 twice, Composure arms Block 10
  and Weak), so the reflection is not in the probe.
- First-card match is 34–37%. On Thalassa the meter specialist is 1.9
  percentage points behind the stance specialist. On the 468 fixtures where
  the two optima differ, that home gap is −0.9 pp [−3.3, +1.6].

The plan's sentence, "if both specialists are within 5 pp of each other on
both exams, the skills have collapsed," therefore fires on the control, where
no feed exists. Two accuracies on a 7% floor are within 5 pp whether or not
the valuations differ. The specialists' own lines differ on 65.2% of fixtures,
so the skills are not the same play. The 5 pp number is not the defect:
moving it would still leave the Thalassa sign pointing at the stance
specialist.

The one-turn search scores player HP after the shown intent. Ending stance
changes the next intent and does not change that HP. `aster_last_stance` is
stored on the snap and is not copied onto the current intent. That is why a
stance left for Aster could not separate the old score.

## The corrected check

The bars are the ones EXP-004 already applied. A cell fails when both exam
gaps are inside 5 percentage points, or when a home gap is under 15
percentage points and its interval does not lie entirely above 0. A gap of
exactly 5 pp is outside the collapse test (`< 0.05`).

The outcome replaces full-line identity.

- Thalassa: player HP after the shown intent. A Climax skip and a Brace are
  already in that HP. Home specialist: `greedy_meter`.
- Aster: that HP minus the damage of the intent the ending stance publishes.
  Abandon publishes 18. Composure publishes 0. Home specialist:
  `greedy_stance`.

The exam rollout is the policy change. The 10,000-game policies are the
EXP-004 one-step probes. On an exam fixture the meter skill prices the shown
intent (player HP, enemy HP as the tie-break, plus one HP per Allure point,
the same **[H]** weight as the run). It does not add the flat +8 Climax
stand-in, because the skip is already in the HP. The stance skill prices the
myopic damage and block line, the **[H]** flip bonus 2 and Abandon-end bonus
2, and, against Aster only, the published reflection. Model 1's run table
below matches EXP-004 to the reported digit, which is the check that those
probes did not move.

## What ran

Release `rp_sim`, g++ 13.3.0, `taskset -c 0`, `nice -n 19`, through
`game/tools/experiments/run_hook001.sh`. Seeds 1..10000. Deck and run file are
EXP-004's. Exams: the 12 authored pairs plus 1,000 generated fixtures, seed 1.
The script's double run of the first 1,000 shipped-P-A `greedy_meter` games
and of the first 1,000 `greedy_blind_strict` games was byte-identical. Model
1's first 1,000 `greedy_stance` and `greedy_both` rows match a fresh
1,000-game run.

The script's candidate filter does not exam a `report` cell, so model 3a's
exams were the same `rp_sim` invocation afterwards. Model 5 ran because model
2 `m2_default` and model 3b `m3b_default` were working under this check. The
default was not in the sharp, skills-fail, or collapse bins, so the script
also ran `m5_mild` and `m5_4mild`.

## Model 1 control, reproduced

| Policy | Win rate | Mean HP lost | Climax rate (fights) | Flips / fight |
| --- | ---: | ---: | ---: | ---: |
| `random` | 22.44% | 37.761 | 2.82% | 1.376 |
| `greedy` | 99.98% | 11.949 | 0.00% | 1.084 |
| `greedy_meter` | 99.98% | 12.331 | 1.58% | 0.961 |
| `greedy_stance` | 100.00% | 10.469 | 0.00% | 1.692 |
| `greedy_both` | 100.00% | 11.100 | 0.49% | 1.628 |

Both-aware advantage versus `greedy_stance`: **−0.631 HP** [−0.713, −0.549].
Off-band share of two-faced plays, `greedy_both`: **41.36%** (41,021 / 99,180).
Generated optimum agreement: **53.20%** [50.11%, 56.29%].

Corrected transfer on the 1,000 generated fixtures:

| Exam | Home | Gap | Mean outcome, home minus other |
| --- | --- | --- | ---: |
| Thalassa | `greedy_meter` | **+22.20 pp** [19.07, 25.33] | +1.631 HP |
| Aster | `greedy_stance` | **+8.00 pp** [3.79, 12.21] | +3.006 HP |

Aster is above 5 pp, so the collapse sentence does not fire. It is under 15
pp, and the interval lies entirely above 0, which is the plan's other clause.
Thalassa clears 15 pp. The control passes.

Under this rollout the meter line matches across the two bosses on 52.7% of
fixtures and the stance line on 57.0%. The old rollout was 100% on both.

Authored optima still agree on P01, P02, P04, P05, P07, P11, and P12, and
disagree on P03, P06, P08, P09, and P10. The search objective is the EXP-004
public-HP search, so this split is the same one EXP-004 printed for models
1, 2, 3b, and 4. It is the same split for models 3a and 5 as well.

## Cells against model 1

`greedy_both` HP lost. The diff is candidate minus model 1. Negative HP is
fewer HP lost. Transfer gaps are the corrected ones.

| Cell | HP lost | HP diff vs model 1 | Thalassa gap | Aster gap |
| --- | ---: | --- | --- | --- |
| 2 `m2_default` | 9.918 | **−1.183** [−1.276, −1.089] | **+19.00 pp** [15.90, 22.10] | **+8.60 pp** [4.61, 12.59] |
| 3b `m3b_default` | 8.622 | **−2.478** [−2.564, −2.393] | **+20.40 pp** [17.30, 23.50] | **+8.90 pp** [4.74, 13.06] |
| 3a `m3a_lock` | 14.260 | **+3.160** [3.047, 3.273] | **+19.20 pp** [16.15, 22.25] | **−0.10 pp** [−3.89, 3.69] |
| 4 `m4_default` | 11.517 | **+0.417** [0.354, 0.480] | **+22.50 pp** [19.34, 25.66] | **+6.60 pp** [2.48, 10.72] |
| 5 `m5_default` | 7.729 | **−3.372** [−3.480, −3.264] | **+17.40 pp** [14.31, 20.49] | **+10.70 pp** [6.73, 14.67] |

Climax-rate difference, candidate minus model 1, per seed: model 2 **+0.136**
[0.133, 0.140], model 3b −0.003 [−0.003, −0.002], model 3a +0.011 [0.009,
0.012], model 4 −0.002 [−0.003, −0.002], model 5 **+0.102** [0.099, 0.106].

Generated optimum agreement:

| Cell | Agreement | Versus model 1 (53.20%) |
| --- | ---: | ---: |
| 2 `m2_default` | 52.80% [49.71%, 55.89%] | −0.4 pp |
| 3b `m3b_default` | 52.40% [49.30%, 55.50%] | −0.8 pp |
| 3a `m3a_lock` | 56.10% [53.02%, 59.18%] | +2.9 pp |
| 4 `m4_default` | 52.40% [49.30%, 55.50%] | −0.8 pp |
| 5 `m5_default` | 51.80% [48.70%, 54.90%] | −1.4 pp |

None reach model 1 + 15 pp or 80% agreement. Conflict stays above half of
model 1's conflict and above 15%. The feeds do not collapse the two exams on
that primary bar.

## Model 5 `m5_default`

Model 2's default ratios (floor toward 0) plus model 3b's match bonus of 3.
Stance modifies Allure gain and loss, and a matching Allure band strengthens
the face by 3. No flip cost.

Climax on `greedy_both`: **10.73%** of fights (3,219 / 30,000), against model
1's 0.49%. Among fights whose Allure-gaining plays were majority-Abandon,
Climax is **17.8%** (3,219 / 18,114). Among fights that never entered
Abandon, Climax is **0%** (0 / 1,754). Not the sharp bin (that bin wants the
first of those at or above 80% and the second at or below 5%, or an
off-Abandon end share under 15%). Off-Abandon end share is 58.5% for
`greedy_both` and 65.6% for `greedy_meter`.

Off-band share **28.83%** (25,513 / 88,502). Above 20% and not under 10%.

`greedy_both` HP lost improves by 3.372 [3.264, 3.480] against model 1.
`greedy_stance` on this cell loses 7.635 HP. Both-aware advantage versus that
specialist is **−0.093 HP** [−0.152, −0.035]. The interval is entirely below
0: stacking the two valuations loses slightly more HP than stance alone. The
+1.0 HP **[H]** interaction bar is not met. Model 2 remains the only positive
interaction in the batch, at +0.083 HP [0.015, 0.150].

Transfer holds: Thalassa +17.40 pp, which clears 15 pp, and Aster +10.70 pp
[6.73, 14.67], above 5 pp with the interval entirely above 0.

The runner also produced two variants because the default was outside the
stop bins.

| Variant | What it changes | HP lost, both | HP diff vs model 1 | Thalassa | Aster | Versus own stance |
| --- | --- | ---: | --- | --- | --- | ---: |
| `m5_mild` | nearer ratios, match bonus 2, round nearest-away | 8.696 | **−2.404** [−2.497, −2.311] | +18.80 pp [15.70, 21.90] | +10.00 pp [5.88, 14.12] | −0.261 [−0.341, −0.182] |
| `m5_4mild` | default ratios and match bonus 3, flip cost 1, first flip free | 7.690 | **−3.410** [−3.518, −3.302] | +17.40 pp [14.31, 20.49] | +10.60 pp [6.64, 14.56] | −0.062 [−0.121, −0.004] |

Both stay working on the corrected transfer bullet. Neither reaches +1.0 HP
over its better specialist. `m5_4mild` is the lowest HP lost in the batch.
Its interaction interval is still entirely below 0.

## The other cells, under the corrected bullet

Model 2 and model 3b stay where EXP-004 put them on the sim bars, and the
transfer bullet now passes. Model 2 is not the sharp drop (majority-Abandon
Climax 21.1%, 4,239 / 20,069; never-Abandon 0 / 1,058). Model 3b's off-band
share stays 37.73% (34,749 / 92,087). Both-aware advantage stays +0.083 HP
for model 2 and −0.622 HP for model 3b.

Model 3a's Aster gap is **−0.10 pp** [−3.89, 3.69]. The interval includes 0,
so the stance specialist does not win the Aster exam under the lock. Thalassa
still shows a meter edge of +19.20 pp. The collapse sentence does not fire,
because the Thalassa gap is large. The positive bar fails on Aster. HP lost
is still worse by 3.160 [3.047, 3.273]. The lock does not keep the stance
edge the corrected exam asks for.

Model 4's transfer gaps pass. Flips per fight stay 1.446 (88.8% of model 1's
1.628). At Allure 6–9, `greedy_both` still refuses a flip that `greedy_stance`
takes in **912 / 10,253** decisions (**8.89%**). HP lost is still worse by
0.417 [0.354, 0.480].

## What the bars favour

The corrected transfer bullet passes for the control and for models 2, 3b, 4,
and 5. It fails for model 3a, on Aster. No cell reaches a both-aware
advantage of +1.0 HP over its better specialist. Model 5 has the large drop
in HP lost versus model 1, with Climax more common than model 1 and short of
the sharp bin, and with off-band play still common. The plan prefers model 5
over a simpler working cell only when model 5's both-aware advantage is the
larger one. Model 5's advantage is −0.093 HP and model 2's is +0.083 HP, so
that preference does not fire. Model 2 is still the only positive interaction.
