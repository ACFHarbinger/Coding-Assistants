# Annex wing budget at 200 runs

All 33 wing levels together cost **8,910 Scrip and 2 Seals**. With 60 wins
paying 100 Scrip and one Seal each, and 140 losses paying 33 Scrip each, a
fresh profile earns 10,620 Scrip and 60 Seals. It can buy every level with
1,710 Scrip and 58 Seals left, assuming the three recruited bosses have been
cleared and the player saves these currencies for wings.

## Where the gates bite

- Command, Parlour and Fixer L1 are free. Infirmary and Archive L1 each cost
  exactly one victory or four losses. These prices let a losing player choose
  an early service.
- Of the 33 levels, only Sparring L3 charges Seals. Its 500 Scrip costs five
  wins by itself, while its two-Seal gate is already satisfied after two wins.
  If Scrip is earned mostly through losses the Seal gate matters more.
- The three roster wings each cost 1,050 Scrip across three levels, after
  their respective prerequisite room reaches L2. Together they account for
  3,150 Scrip. A player losing all 200 runs earns only 6,600 Scrip and zero
  Seals. Sparring L3 is individually impossible and the complete set is
  unaffordable. No single wing is priced out at 30% wins.
- The check orders purchases by the prerequisite keys in the wing data. Boss
  clearance is an external assumption. The current Annex purchase helper
  exposes the prerequisite in its view model but bases affordability on
  currencies and level. Neither the budget nor the combat report establishes
  which bosses a player will actually clear.

## Combat and progression measure different things

Run from the repository root with a current native simulator:

```sh
rp_sim --seed 3 --games 200 --balance-report --hub game/data/hub --profiles game/data/profiles/presets
python3 -I docs/planning/research/meta-economy/model/economy_model.py --players 2000 --seed 1
python3 -I tools/ci/check_annex_budget.py game/data/hub
```

| Preset | Effective player HP | Enemy stat multiplier | Wins / games | Mean turns |
| --- | ---: | ---: | ---: | ---: |
| Fresh | 40 | 100% | 200 / 200 | 3 |
| Mid | 44 | 120% | 200 / 200 | 3 |
| Maxed | 50 | 160% | 200 / 200 | 5 |

The default encounter reached the win-rate ceiling at all three presets.
Ascension lengthened maxed fights even with the player's bonus capped at 25%.
This fixture cannot estimate a player win rate. The CI scenario fixes wins
and losses independently of combat.

The research model's Hamlet advances on losses, then slows at recruit,
currency and win gates. Its all-win path completes in 38 runs under its own
invented queue and costs. With today's Annex prices even perfect play needs
at least 90 wins for the full set from zero. The Annex also pays for early
progress on losses, but late progression is mostly a Scrip grind. Hamlet
adds rare drops and increasing win probability as power is purchased. The
Annex budget has fixed payouts and no assumed skill or power growth.

## Owner decision for a tuning trial

Keep the 100/33 Scrip payouts and the free starter rooms for a first playtest.
Try changing each roster wing's L3 price from **450 Scrip / 0 Seals** to
**350 Scrip / 5 Seals**. That targets the late batch unlocks while preserving
early choice. The proposed full set costs 8,610 Scrip and 17 Seals, leaving
2,010 Scrip and 43 Seals at the test budget. Record the run when the first
and last roster L3 are bought and which currency delayed each purchase before
adopting the change. This proposal only concerns wing spending.
