# G2 measurement on the P-A deck

> Measured 2026-10-14 for round RP-9D (issues #37, #41). Base tree `5152bf2`
> plus the RP-9D changes in the commit that adds this file (`rp_sim --deck`
> support and the `allure_end` JSONL field). No card numbers were changed.

## Machine

- CPU: 12th Gen Intel(R) Core(TM) i9-12900HX (24 hardware threads)
- RAM: 31 GiB
- Runs pinned to one core with `taskset -c 0`, scheduled at `nice -n 19`
- Binary: `game/build/rp_sim` (CMake `Release`)

## Commands

```bash
cmake --build game/build --target rp_sim -j 2
game/build/rp_sim --seed 1 --games 10000 --policy <policy> \
    --cards game/data/cards/p_a --deck game/data/decks/p_a_full.json \
    --encounter game/data/encounters/p_a/<encounter>.json
```

Each configuration ran three times with identical arguments; all three JSONL
outputs were byte-identical (hashes below are md5 of run A; runs B and C
matched). The games/min figure is the run A wall time. Policies: `random`,
`greedy`. Encounters: `e1_sparring_partner`, `e2_street_duelist`,
`e3_twin_blades`, `elite_rival_adept`. Deck: 24-card `p_a_full`
(5 draw / 3 energy per turn, Allure bands 3-6).

## Results (10,000 games per cell)

| Encounter | Policy | Games/min | Win rate | Mean turns | Mean final Allure | Timeouts | md5 (run A) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| E1 Sparring Partner | random | 419,467 | 98.3% | 5.89 | 5.88 | 0 | `db4a7cff70408358e53cb887456c8b1a` |
| E1 Sparring Partner | greedy | 504,671 | 100.0% | 2.47 | 2.98 | 0 | `5a9ea2ce3293360fe3ee8bda066d009f` |
| E2 Street Duelist | random | 330,671 | 90.9% | 7.41 | 6.50 | 0 | `463b5c421818ec17c0d72e41a4af09e7` |
| E2 Street Duelist | greedy | 347,052 | 100.0% | 3.75 | 3.75 | 0 | `0813d13b13baeaa1a8d71d3286cc6b4a` |
| E3 Twin Blades | random | 300,828 | 49.5% | 8.27 | 6.46 | 0 | `56ff9786aa6f17af123a0e76b63108b3` |
| E3 Twin Blades | greedy | 282,323 | 100.0% | 4.86 | 5.21 | 0 | `e259fdd0a964c08ea98ed143e0f42d43` |
| Elite Rival Adept | random | 223,793 | 28.5% | 8.99 | 6.48 | 0 | `95f74f64b73ff4b452a47b4c3e433e07` |
| Elite Rival Adept | greedy | 199,046 | 99.6% | 6.34 | 6.32 | 0 | `eeebf8ef82caf473dc642d23a94b1fe8` |

3-run hash equality: byte-identical for all 8 configurations. Throughput is
far above the 1,000 games/min G2 gate on every encounter and policy.

Review verification (2026-10-14): reran all eight 10,000-game configurations.
Seven published hashes matched; corrected the E2/random hash above after a
second byte-identical run. Original throughput figures remain the RP-9D
measurements, not new timing claims.

## Reading

Greedy wins all 10,000 E1 and E2 games and 9,995/10,000 E3 games
(99.95%, rounded to 100.0% in the table), ending those fights in under five turns, so the first three encounters are too easy for a simple
damage-first policy: the 24-card deck out-damages 22–34 HP before the enemy
cycle can pressure a 40 HP player. The Elite Rival Adept is the only encounter
that slows greedy past six turns and beats it in 0.4% of games, but it is
still effectively solved. The random policy tells the other half: it loses
half its games against E3 and almost three quarters against the Elite, and it
ends with higher mean Allure (~6.5), near the Abandon boundary at 7.
These means alone do not establish how often Climax/Break fires. Greedy
keeps Allure lower on the early fights by winning before the meter builds.
None of this is a balance change: card numbers stay as approved,
and tuning is the owner's call after EXP-001. If any encounter should get
harder before playtests, E1–E3 are the candidates; the Elite is closest to a
real fight.

The cross-machine replay check is still the owner's run: these hashes were
produced on this machine only, and G2 requires the same seeded runs to
reproduce on a second machine. `game/tools/bench/cross_machine_replay.sh`
prints that 10,000-game E1 greedy command; the second machine has not been run.

## How to reproduce

From the repository root, `just replay-check` runs
`game/tools/ci/replay_check.py`. The recipe does not build. It runs the
recorded cell three times: seed 1, 10,000 games, policy `greedy`, cards
`game/data/cards/p_a`, deck `game/data/decks/p_a_full.json`, encounter
`game/data/encounters/p_a/e1_sparring_partner.json`, pinned with
`taskset -c 0` and `nice -n 19` when those commands exist. It prints each
run's md5 next to the recorded md5 `5a9ea2ce3293360fe3ee8bda066d009f` and
writes `replay-check-<hostname>.json` in the current directory. The process
exits non-zero if any run differs from that recorded hash or from the other
runs. Attach that JSON to GitHub issue #37.
