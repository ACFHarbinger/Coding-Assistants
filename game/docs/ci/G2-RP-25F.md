# G2 evidence record (RP-25F, #13)

Measured 2026-10-30 on this machine. Facts from the runs below. The only pass/fail in this file is the roadmap line `rp_sim` runs ≥1,000 complete games/min on one CPU core. This file is not a full G2 verdict. It does not edit or replace `game/docs/ci/G2-P-A.md` or `game/docs/ci/G2-P-B.md`.

## Machine

- CPU model (`/proc/cpuinfo`, first `model name`): AMD Ryzen 9 9950X3D 16-Core Processor
- Core: 0 (`taskset -c 0`)
- Scheduling: `nice -n 19`
- Every run in this file used both `taskset -c 0` and `nice -n 19`

## Binary and tree

- Binary path: `/home/pkhunter/Repositories/Repo/Project-Rogue-Play/game/build/rp_sim`
- mtime: 2026-10-30 12:35:07.398853237 +0000
- Size: 444712 bytes
- Mode: `0775` (`-rwxrwxr-x`), executable
- sha256: `8a767938e56ed86f767477dec6228dfdc86455d1b22773f8948c3d8e64892297`
- This measurement did not run cmake and did not rebuild `rp_sim`
- git HEAD of this worktree (same hash as `/home/pkhunter/Repositories/Repo/Project-Rogue-Play`): `814141300639aec9ddf2d03ad6864b638c47e336`
- Last commit that touches `game/src`, from `git log -1 -- game/src`: `91a29dee8357ac3a6ca94cc669ba1bf59fce03c0` (2026-10-27 16:32:27 +0000, `feat(game): beam-search seed checker mode for EXP-002 (#30)`). The binary mtime is after that commit. HEAD is a later docs commit and does not change `game/src`

## Data

Absolute paths from this worktree:

- `--cards /home/pkhunter/.grok/worktrees/repo-project-rogue-play/subagent-01a18cf4-11fe-7832-9904-6ce872266096/game/data/cards/p_a`
- `--deck /home/pkhunter/.grok/worktrees/repo-project-rogue-play/subagent-01a18cf4-11fe-7832-9904-6ce872266096/game/data/decks/p_a_full.json`
- `--encounter /home/pkhunter/.grok/worktrees/repo-project-rogue-play/subagent-01a18cf4-11fe-7832-9904-6ce872266096/game/data/encounters/p_a/e1_sparring_partner.json`

## Commands

`BIN` is the binary path above. `CARDS`, `DECK`, and `ENC` are the three data paths above. Stdout went to a file. stderr was empty (0 bytes) on every run. Every process exit code was 0. No command failed.

Throughput, three separate processes. `date +%s.%N` was taken immediately before and after each process. Elapsed seconds = end − start. games/min = 10000 × 60 / elapsed. The elapsed time includes writing the JSONL file.

```bash
start=$(date +%s.%N)
taskset -c 0 nice -n 19 "$BIN" --seed 1 --games 10000 --policy greedy \
  --cards "$CARDS" --deck "$DECK" --encounter "$ENC" > "throughput_${i}.jsonl"
end=$(date +%s.%N)
```

Determinism, three runs per policy:

```bash
taskset -c 0 nice -n 19 "$BIN" --seed 1 --games 200 --policy greedy \
  --cards "$CARDS" --deck "$DECK" --encounter "$ENC" > "greedy_${i}.jsonl"
taskset -c 0 nice -n 19 "$BIN" --seed 1 --games 200 --policy random \
  --cards "$CARDS" --deck "$DECK" --encounter "$ENC" > "random_${i}.jsonl"
```

One game, three runs:

```bash
taskset -c 0 nice -n 19 "$BIN" --seed 1 --games 1 --policy greedy \
  --cards "$CARDS" --deck "$DECK" --encounter "$ENC" > "one_${i}.jsonl"
```

`i` is 1, 2, and 3. The files were written under `/tmp/rp-25f-g2/` and are not in git.

## Throughput

| Run | start (`date +%s.%N`) | end (`date +%s.%N`) | elapsed seconds | games/min | lines | ≥ 1,000 |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 1 | 1793366309.029323608 | 1793366309.875144783 | 0.845821175 | 709369.8026654392992703215310 | 10000 | pass |
| 2 | 1793366309.881673900 | 1793366310.735695901 | 0.854022001 | 702558.0129053373181190445701 | 10000 | pass |
| 3 | 1793366310.743425221 | 1793366311.612422444 | 0.868997223 | 690450.9981385751793133175525 | 10000 | pass |

Each run is above 1,000 games/min. The minimum is run 3: 690450.9981385751793133175525 games/min. Minimum versus the gate: pass.

## Determinism

`rp_sim` does not write a separate replay file. Each JSONL row's `log_fnv1a` is the FNV-1a of the serialized replay.

Same seed (`--seed 1`), 200 games, three runs, greedy and random. `sha256sum` of the JSONL files:

| Policy | Run | sha256 | lines |
| --- | --- | --- | ---: |
| greedy | 1 | `2d26369766f0ffd70cff667788cedb95b5ad5b1b78cfaed132134553c62253ab` | 200 |
| greedy | 2 | `2d26369766f0ffd70cff667788cedb95b5ad5b1b78cfaed132134553c62253ab` | 200 |
| greedy | 3 | `2d26369766f0ffd70cff667788cedb95b5ad5b1b78cfaed132134553c62253ab` | 200 |
| random | 1 | `60f964d017980991697af6f661de03a8fb7ada6f2c48233a9e08e4dd2e0c1273` | 200 |
| random | 2 | `60f964d017980991697af6f661de03a8fb7ada6f2c48233a9e08e4dd2e0c1273` | 200 |
| random | 3 | `60f964d017980991697af6f661de03a8fb7ada6f2c48233a9e08e4dd2e0c1273` | 200 |

`cmp` exit status was 0 for greedy run 1 vs 2, 1 vs 3, and 2 vs 3, and the same three comparisons for random. Within each policy the three files are byte-identical. The three-run hashes matched.

`log_fnv1a` of game 0 (the row with `"game":0`, the first line) from run 1:

- greedy: `fdea5ac20eaac8a3`
- random: `c7ea937a5d9cc188`

Runs 2 and 3 of each policy are byte-identical to run 1, so those rows match as well.

## One digital fixture

Three runs of `--seed 1 --games 1 --policy greedy` with the same P-A arguments, core 0, `nice -n 19`. Each file is one JSONL row. The row is a finished game.

```json
{"seed":1,"game":0,"policy":"greedy","outcome":"win","turns":4,"player_hp_end":39,"enemies_alive_end":0,"allure_end":6,"events":91,"log_fnv1a":"fdea5ac20eaac8a3"}
```

- outcome: `win`
- turns: 4
- events: 91
- `log_fnv1a`: `fdea5ac20eaac8a3`

`sha256sum` of the three one-game files (bytes include the trailing newline):

| Run | sha256 |
| --- | --- |
| 1 | `3263bba76e29fcc3cea3d89ff01a12b1acee005a53a84983d61745d3069f3f55` |
| 2 | `3263bba76e29fcc3cea3d89ff01a12b1acee005a53a84983d61745d3069f3f55` |
| 3 | `3263bba76e29fcc3cea3d89ff01a12b1acee005a53a84983d61745d3069f3f55` |

`cmp` of run 1 vs 2 and run 1 vs 3 exited 0. The three files are byte-identical. This `log_fnv1a` is the same value as game 0 of the 200-game greedy run.

## Gate

Roadmap gate text (`docs/moon/ROADMAP.md`, Gate G2): pass if `rp_sim` runs ≥1,000 complete games/min on one CPU core. The same seed gives byte-identical replay logs in three runs on two machines. One digital fight is playable start to finish.

Against ≥1,000 games/min only: pass. Minimum of the three runs is 690450.9981385751793133175525 games/min on core 0.

## Clause map

Hashes below were taken from `git log` on this worktree. They are ancestors of `814141300639aec9ddf2d03ad6864b638c47e336`.

| G2 clause | Where |
| --- | --- |
| ≥1,000 complete games/min on one CPU core | This measurement. Not an earlier commit. |
| Local three-run byte-identical output for the same seed | This measurement (greedy and random, 200 games, sha256 and `cmp`). Not an earlier commit. |
| One digital fight playable start to finish | Existing grey-box fight commits, not re-run here (Godot was not launched): `f232ad5f8a44b794722584de94959dfd16672214` `feat(game): grey-box fight scene through the GDExtension (#11)`; `b78f36a369ce0281bb60eefbcdb72743e87d8d57` `fix(game): keep grey-box fight playable across turns`; `9d3b81c75ed451c90fe27e44ee1f15b32a23d092` `feat(game): win and loss states, restart, and visible Allure meter in the fight (#14)`; `fbed138f64a864131a7b14d290e93d708a60b926` `feat(game): grey-box fight uses the P-A paper deck (#14)`. |
| Two-machine replay (same seed, byte-identical logs on two machines) | Not run on this machine. |

No verdict is claimed beyond the ≥1,000 games/min line.
