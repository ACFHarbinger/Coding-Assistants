# G2 measurement on the P-B deck

> Measured 2026-10-14 for round RP-11B / RP-12B (issues #39, #43). Base tree `42be228`
> plus RP-11A (`e0eb242`), RP-12A (`cbac0c7`), and RP-12B. Evaluates the 24-card P-B deck (`p_b_full.json`)
> with duelist stance mechanics (Composure and Abandon). No card numbers were changed.

## Machine

- CPU: 12th Gen Intel(R) Core(TM) i9-12900HX (24 hardware threads)
- RAM: 31 GiB
- Runs pinned to one core with `taskset -c 0`, scheduled at `nice -n 19`
- Binary: `game/build/rp_sim` (CMake `Release`)

## Commands

```bash
cmake --build game/build --target rp_sim -j 2

# Single encounters (P-B)
game/build/rp_sim --seed 1 --games 10000 --policy <policy> \
    --cards game/data/cards/p_b --deck game/data/decks/p_b_full.json \
    --encounter game/data/encounters/p_a/<encounter>.json \
    --decisions /tmp/decisions.jsonl

# 3-fight runs (P-B and P-A)
game/build/rp_sim --seed 1 --games 10000 --policy <policy> \
    --cards game/data/cards/p_b --deck game/data/decks/p_b_full.json \
    --run game/data/runs/p_b_run.json \
    --decisions /tmp/decisions.jsonl
```

Each configuration ran three times with identical arguments; all three JSONL
outputs were byte-identical (hashes below are md5 of run A; runs B and C
matched). The games/min figure is the run A wall time. Policies: `random`,
`greedy`. Encounters: `e1_sparring_partner`, `e2_street_duelist`,
`e3_twin_blades`, `elite_rival_adept`. Decks: 24-card `p_b_full`
(5 draw / 3 energy per turn, stance passives) and 24-card `p_a_full`.
Stance shares (share of turns ended in Composure vs Abandon) and stance flips
are measured directly from core-observed `stance_before` and `stance_after` in `--decisions`.

## Results (10,000 games per cell)

| Configuration | Prototype | Policy | Games/min | Win rate | Mean turns | Mean final HP | Timeouts | Turns in Composure | Turns in Abandon | Flips/fight | md5 (run A) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E1 Sparring Partner | P-B | random | 248,396 | 99.9% | 3.85 | 30.55 | 0 | 55.1% | 44.9% | 1.54 | `5b8f16329a1d656db8d0c7f9ca1a5fb6` |
| E1 Sparring Partner | P-B | greedy | 288,203 | 100.0% | 1.84 | 38.70 | 0 | 55.8% | 44.2% | 0.92 | `c92362d1c98a53958878faefa45ca1b4` |
| E2 Street Duelist | P-B | random | 201,414 | 98.0% | 5.06 | 25.99 | 0 | 52.9% | 47.1% | 1.93 | `7a4a6f5bcb374bc8f815ee3ac0d920e1` |
| E2 Street Duelist | P-B | greedy | 217,456 | 100.0% | 2.61 | 37.65 | 0 | 52.4% | 47.6% | 1.16 | `3c7353dc534ca1c56b2ec913cae1d04f` |
| E3 Twin Blades | P-B | random | 159,722 | 80.1% | 6.21 | 14.59 | 0 | 51.8% | 48.2% | 2.27 | `62e356e1667e4a2b11e963b22d6200cd` |
| E3 Twin Blades | P-B | greedy | 181,354 | 100.0% | 3.23 | 32.83 | 0 | 52.0% | 48.0% | 1.39 | `3dc316689363a05ad10914047f0ad6ed` |
| Elite Rival Adept | P-B | random | 138,910 | 62.1% | 7.44 | 9.17 | 0 | 50.6% | 49.4% | 2.64 | `520cbbb8ee0993e131613fb28bdeb655` |
| Elite Rival Adept | P-B | greedy | 138,455 | 100.0% | 4.29 | 29.68 | 0 | 51.3% | 48.7% | 1.71 | `4a41a06db8aa05706ee37e2c3352c89c` |
| P-B Run (3-fight) | P-B | random | 82,757 | 30.9% | 12.74 | 3.32 | 0 | 54.2% | 45.8% | 1.64 | `628af452c1f726b9f5d44b4a282b0fb7` |
| P-B Run (3-fight) | P-B | greedy | 73,694 | 100.0% | 7.69 | 29.15 | 0 | 53.1% | 46.9% | 1.15 | `5851d3d46917e79ad47123c86142c279` |
| P-A Run (3-fight) | P-A | random | 164,816 | 2.9% | 14.09 | 0.20 | 0 | 100.0% (N/A) | 0.0% (N/A) | 0.00 (N/A) | `cd5f2e8c4a478a8e9b1f23140e937d51` |
| P-A Run (3-fight) | P-A | greedy | 116,756 | 87.9% | 11.00 | 10.60 | 0 | 100.0% (N/A) | 0.0% (N/A) | 0.00 (N/A) | `9765d90733a91f71ab3abc95e898ef78` |

Three-run hash equality passed for 12 configurations.

P-B random: 30.9% wins, 3.32 mean final HP, 12.74 mean turns.
P-B greedy: 100.0% wins, 29.15 mean final HP, 7.69 mean turns.
P-A random: 2.9% wins, 0.20 mean final HP, 14.09 mean turns.
P-A greedy: 87.9% wins, 10.60 mean final HP, 11.00 mean turns.

## Reading

Comparing the 3-fight run between prototypes, P-B is significantly **easier** than P-A for both policies.
For `greedy`, P-B achieves a **100.0%** run win rate with **29.15 mean final HP** and finishes in **7.69 turns total** (averaging ~2.56 turns per fight),
whereas on P-A `greedy` achieves only an **87.9%** run win rate with **10.60 mean final HP** (taking 11.00 turns).
Even for the unguided `random` bot, P-B achieves a **30.9%** run win rate (and 3.32 mean final HP) compared to only **2.9%** on P-A (0.20 mean final HP),
reflecting the strong baseline value of P-B's two-faced cards and dual passives (+2 block in Composure, +2 damage in Abandon).
Core-observed decision stream measurements confirm that `greedy` **routinely flips stance**:
across all P-B single encounters and multi-fight runs, **44.2% to 48.7%** of player turns end in Abandon (**46.9%** on the 3-fight run),
averaging **1.15 stance flips per fight** on the 3-fight run (**0.92** on E1, **1.16** on E2, **1.39** on E3, and **1.71** on Elite).
Because high-impact cards like `weave_strike` (5 damage + flip in Composure, 8 damage in Abandon)
and `cross` (6 damage + flip in Composure, 11 damage + flip in Abandon) score high under greedy damage evaluation,
the bot frequently enters Abandon to capitalize on Abandon's +2 passive damage bonus, and flips back to Composure
when playing `cross` or `anchor` (which deals 5 damage and flips to Composure in Abandon). Duelist stances are therefore
actively and naturally engaged by greedy play without requiring special meter-scoring heuristics. As with P-A, no card or encounter balance changes have been made.
