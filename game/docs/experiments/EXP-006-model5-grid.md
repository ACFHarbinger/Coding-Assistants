# EXP-006: model 5 grid

Measurement only, 2026-11-13. Model 5 was the cell under test. This file does
not decide HOOK-001, does not change P-A or P-B card numbers, and does not
rename stances. `HOOK-001.md` is not written.

## Adopted baseline

Owner decision 2026-11-13. The HOOK-001 baseline is **`m5_g5`**: model 5,
Abandon gain 5/1, everything else as `m5_default`. The params file is
`game/tools/experiments/hook001/params_m5_g5.json`. The same name is in
`game/tools/experiments/hook001/BASELINE`.

Accepted trade-off: Aster gap **+7.80 pp** instead of **+10.70 pp**, in
exchange for the sharp Climax band and **+1.56 HP** versus `greedy_stance`.

`m5_g5` is a named baseline. It is not the model 5 code default and it is
not `params_m5_default.json`. Those stay Abandon gain 2/1, so an EXP-005
rerun of `m5_default` still matches that file. `run_hook001.sh` still runs
`m5_default` for that reason.

The exam score and the transfer thresholds are the EXP-005 ones, unchanged.
Thalassa is player HP after the shown intent. Aster is that HP minus the
reflection the ending stance publishes (Abandon 18, Composure 0). A transfer
gap is home-better minus other-better on the 1,000 generated fixtures. The
collapse test is still inside 5 percentage points. The positive bar is still
15 percentage points, or an interval entirely above 0.

The sharp band is the one EXP-004 and EXP-005 already used for model 2. Among
`greedy_both` fights whose Allure-gaining plays were majority-Abandon, Climax
is at least 80%. Among fights that never entered Abandon, Climax is at most
5%. Both halves are required. Model 5 `m5_default` is 17.8% and 0% on those
halves, and 10.73% of fights overall (3,219 / 30,000).

The interaction bar is both-aware advantage versus `greedy_stance` on the same
cell: stance HP lost minus `greedy_both` HP lost, paired on the seed. Positive
means `greedy_both` lost less HP. The bar is **+1.0 HP**. `m5_default` is
**−0.093** [−0.152, −0.035]. Its `greedy_both` loses 7.729 HP.

HP lost should stay at or under 7.729. The Aster gap should stay at or above
+10.70 pp.

## What was varied

Every cell is model 5: composure gain 1/2, composure loss 2/1, abandon loss
1/1, rounding toward 0, unless the row says otherwise. The deck, seeds, and
`rp_sim` build are the EXP-005 ones (g++ 13.3.0, `taskset -c 0`, `nice -n 19`,
seeds 1..10000, exams seed 1). `align_bonus` is a model-5-only field, default
0, so `m5_default` is byte-identical to EXP-005 on a 500-game prefix. It adds
that many raw Allure points after the stance ratio, only when the change is a
gain, the ratio leaves a positive gain, and the stance is Abandon. Composure
and losses do not receive it. A +1 that the composure ratio rounds to 0 stays 0.

| Id | Change from `m5_default` |
| --- | --- |
| `m5_b5` | match bonus 5 |
| `m5_b8` | match bonus 8 |
| `m5_g3` | Abandon gain 3/1 |
| `m5_g4` | Abandon gain 4/1 |
| `m5_g5` | Abandon gain 5/1 |
| `m5_a2` | align bonus 2 |
| `m5_a4` | align bonus 4 |
| `m5_a6` | align bonus 6 |
| `m5_g4a2` | Abandon gain 4/1 and align bonus 2 |
| `m5_g4a4` | Abandon gain 4/1 and align bonus 4 |

## 10,000-game table

`greedy_both`. Advantage is versus `greedy_stance`. Sharp is the
majority-Abandon Climax rate; the never-Abandon rate is 0.00% (0 / 1,754) on
every row except the match-bonus rows, which are also 0 (0 / 1,944 and
0 / 3,133).

| Cell | HP lost | Versus stance | Fight Climax | Majority-Abandon Climax | Aster gap | Thalassa gap |
| --- | ---: | --- | ---: | ---: | --- | --- |
| `m5_default` | 7.729 | **−0.093** [−0.152, −0.035] | 10.73% (3,219 / 30,000) | 17.8% (3,219 / 18,114) | **+10.70 pp** [6.73, 14.67] | +17.40 pp |
| `m5_b5` | 6.775 | **−0.123** [−0.177, −0.070] | 8.95% (2,684 / 30,000) | 16.1% (2,684 / 16,665) | **+10.70 pp** [6.72, 14.68] | +16.70 pp |
| `m5_b8` | 5.814 | **−0.248** [−0.298, −0.198] | 7.06% (2,118 / 30,000) | 14.8% (2,118 / 14,313) | **+11.60 pp** [7.64, 15.56] | +16.10 pp |
| `m5_g3` | 6.813 | **+0.361** [0.301, 0.421] | 21.58% (6,473 / 30,000) | 33.5% (6,403 / 19,126) | **+10.00 pp** [6.07, 13.93] | +16.20 pp |
| `m5_g4` | 5.738 | **+1.009** [0.941, 1.077] | 34.29% (10,287 / 30,000) | 50.3% (10,078 / 20,031) | **+8.50 pp** [4.61, 12.39] | +16.20 pp |
| `m5_g5` | 4.116 | **+1.560** [1.487, 1.632] | 60.85% (18,254 / 30,000) | **89.7%** (17,992 / 20,047) | **+7.80 pp** [3.93, 11.67] | +15.40 pp |
| `m5_a2` | 6.254 | **+0.559** [0.499, 0.619] | 29.10% (8,731 / 30,000) | 45.3% (8,660 / 19,104) | **+9.90 pp** [6.00, 13.80] | +16.00 pp |
| `m5_a4` | 5.543 | **+0.914** [0.846, 0.981] | 35.32% (10,597 / 30,000) | 51.6% (10,396 / 20,137) | **+8.30 pp** [4.43, 12.17] | +15.70 pp |
| `m5_a6` | 3.991 | **+1.464** [1.394, 1.535] | 55.21% (16,562 / 30,000) | 76.2% (15,972 / 20,967) | **+7.00 pp** [3.16, 10.84] | +15.60 pp |
| `m5_g4a2` | 4.112 | **+1.509** [1.437, 1.581] | 59.46% (17,837 / 30,000) | **87.1%** (17,577 / 20,189) | **+7.70 pp** [3.84, 11.56] | +15.30 pp |
| `m5_g4a4` | 3.991 | **+1.464** [1.394, 1.535] | 55.21% (16,562 / 30,000) | 76.2% (15,972 / 20,967) | **+7.00 pp** [3.16, 10.84] | +15.60 pp |

`m5_a6` and `m5_g4a4` measured the same rates. A +1 in Abandon is +8 either
way (2/1 plus 6, or 4/1 plus 4), and the cards the bots played did not
separate the two cells on this sample. The files are not byte-identical: the
parameter id differs.

A 2,000-game check then cut the match bonus on the 5/1 gain, to see whether
that would give the Aster gap back. It did not. `m5_g5b0` (match bonus 0):
HP lost 5.161, advantage +2.086, majority-Abandon Climax 90.2%, Aster
**+5.5 pp**. `m5_g5b1` (match bonus 1): HP lost 4.628, advantage +1.978,
majority-Abandon Climax 90.2%, Aster **+6.4 pp**. Those two rows are a
screen, not a 10,000-game cell.

## Why this cell

**`m5_g5`.** Abandon gain 5/1, everything else at `m5_default` (match bonus 3
included). Owner decision 2026-11-13 adopts it as the named baseline above.

It is the single-lever cell that clears the sharp band and clears +1.0 HP
with the interval entirely above 1.0. `greedy_both` loses **4.116** HP.
`greedy_stance` on the same cell loses 5.676. The advantage is **+1.560**
[1.487, 1.632]. Majority-Abandon Climax is **89.7%**. Never-Abandon Climax
is **0%**. Fight Climax is 60.85% (18,254 / 30,000). `greedy_meter` on the
cell loses 5.486 HP and climaxes on 53.4% of fights, so the both-aware line
is ahead of both specialists, not only stance.

`m5_g4a2` also clears the sharp band and +1.0 HP (87.1%, +1.509, HP lost
4.112). It needs two levers to do what 5/1 does alone, and its Aster gap is
+7.70 pp against `m5_g5`'s +7.80 pp.

The Aster gap on `m5_g5` is **+7.80 pp** [3.93, 11.67]. That is under the
+10.70 pp of `m5_default`. The interval is still entirely above 0, and
Thalassa is +15.40 pp, so the EXP-005 positive bar still passes. No cell in
the grid clears the sharp band, the +1.0 HP bar, and the +10.70 pp Aster
level together. Raising the match bonus holds the Aster gap (`m5_b8` is
+11.60 pp) and lowers HP lost, and it moves Climax down (14.8%
majority-Abandon) with the interaction still negative.

`m5_g4` is the first ratio whose advantage point estimate reaches +1.0
(+1.009 [0.941, 1.077]). The interval includes values under 1.0, and
majority-Abandon Climax is 50.3%, short of 80%.
