# Meta-economy model

Status: research sketch. Every number is an assumption. Not a design.

## Run

```
python3 -I economy_model.py                    # default: 2000 players per cell, seed 1
python3 -I economy_model.py --players 4000 --seed 7 --cost-scale 0.4
```

Stdlib only. No files written. Output is markdown tables on stdout.

## What it does

Simulates three candidate shapes (defined as plain lists at the top of the
script): `Tendrils+` (one currency, base with mixed power and options),
`Hamlet` (marks, favor, crests; building tiers; recruits), `Options-only`
(points buy unlocks, zero power). Each simulated player plays runs; each run
is won with probability `base_win + power bought so far`; income depends on
win or loss; a strict purchase queue buys the next sink when affordable and
any win gate is met. It reports runs and hours to key unlocks and to full
unlock, plus an all-win path and an all-loss path.

## Assumptions (all of them, all flagged)

| Assumption | Value | Where |
|---|---|---|
| Runs per hour | casual 1.0, average 1.4, strong 1.8 | `TIERS` |
| Base win rate, no meta power | 8%, 25%, 55% | `TIERS` |
| Win rate cap | 95% | `WIN_CAP` |
| Win and loss payouts | per shape, loss noisy 0.5x to 1.5x | `payout` |
| Rare drops (Hamlet crests) | win 3, loss 1 with p 0.25 | `rare` |
| Sink costs and order | invented, shaped to look plausible | `sinks` |
| Power per sink | absolute win-rate points, 0.01 to 0.03 each | `sinks` |
| Global cost scale | 0.4, a tuning knob with no evidence behind it | `COST_SCALE` |
| Win gates | ascension 1-3 needs 3 wins, etc. | `sinks` |
| Player behaviour | always plays, buys in fixed order, no skill growth | `simulate` |

Not modelled: skill growth with practice, quitting, session length variance,
character choice, co-op, relationship meter, content that gates on stage clears
rather than wins, run-only currency (Conservatory marks), inflation, catch-up
mechanics. "Tendrils+" and "Hamlet" are the brief's labels; the repo does not
define them, so the shapes are interpretations.

## How to use it honestly

Compare shapes against each other and look at which assumptions move the
answer (Table D). Do not quote any hour figure as a prediction.
