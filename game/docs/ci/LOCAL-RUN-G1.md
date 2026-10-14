# Local replay of godot-game.yml (gate G1 record)

**Provisional CI evidence for G1.** This run used Godot `4.7.2.stable.official.ed1daf0bf`.
It is the local fallback in ROADMAP v1.4: the same steps as
`.github/workflows/godot-game.yml` on Godot 4.7.2. G1 stays provisional until a
green GitHub Actions run of that workflow on this commit or a later one. A red
remote run reopens it. This file does not decide the other G1 items (paper
prototypes, `rules-v0.md`, `KEEP-WIPE-001.md`, or the editor playtest).

## Run

The owner ran:

```bash
GODOT=/home/pkhunter/Downloads/Applications/Godot_v4.7.2-stable_linux.x86_64 just ci-local
```

- Date: 2026-10-14T01:52:21Z
- Archived commit: `43cba39ccb7b8d40a0cd22b6b8425937b79af292` (`43cba39`)
- Godot: `/home/pkhunter/Downloads/Applications/Godot_v4.7.2-stable_linux.x86_64`, version `4.7.2.stable.official.ed1daf0bf`
- Machine: `pkhunter-Linux-MSI-Vector`, `Linux 7.0.0-38-generic x86_64`
- Clean tree: `/tmp/rp-local-ci-nMMY` (`git archive` of that commit)
- Full log: `game/docs/ci/LOCAL-RUN-G1.log` (copy of `/tmp/rp-local-ci.log`)
- Result: exit 0 (`local CI passed`)
- godot-cpp: reused `game/build/bin/libgodot-cpp.linux.template_debug.x86_64.a` (mtime 1791677044, size 89336264). The stamp was unchanged after both builds. No godot-cpp objects were compiled.

Earlier exit-0 replays used Godot 4.7.1 and do not satisfy this fallback:
`/tmp/rp-local-ci-rp10d.log` (commit `0f30fc3`) and `/tmp/rp-local-ci-0568e4b.log`
(commit `0568e4b`).

## Steps

`listed` means the workflow step was not reproduced on this host. Every other step exited 0. The Godot steps ran on the 4.7.2 binary above. CI's zip download was not repeated.

| Step | Result |
| --- | --- |
| Install build tools | listed. CI runs `sudo apt-get install cmake ninja-build g++ git`. Those tools were already on `PATH`. |
| Cache FetchContent deps | listed. No `actions/cache`. CMake used `CMAKE_PROJECT_TOP_LEVEL_INCLUDES` so the clean tree did not download or build godot-cpp. |
| Configure | 0. Ninja, `Release`, GNU 15.2.0. |
| Build native tests | 0. `nice -n 19 cmake --build … -j 2` (CI uses unbounded `-j`). 30 build steps, all in `rules_core` and the test/tool targets. |
| godot-cpp was not rebuilt (native) | 0. Local guard, not a workflow step. |
| ctest | 0. 6/6 passed. |
| Validate cards | 0. Unknown effect `unknown_effect` was rejected. |
| Validate assets | 0. |
| Second job checkout | listed. Same clean archive, not a second checkout. |
| Install build tools (simulation job) | listed. CI also installs `unzip` to unpack the Godot zip. This run did not download that zip. |
| Cache FetchContent deps (simulation job) | listed. Same build directory, so godot-cpp was not compiled again. |
| Configure and build extension | 0. `nice -n 19 … -j 2` for `rogue_play_core`. Three build steps (two translation units and the link). Both `game/bin` library names were copied. |
| godot-cpp was not rebuilt (extension) | 0. Local guard, not a workflow step. |
| Install Godot 4.7.2 | listed as a download. The engine that ran was the owner's official 4.7.2 binary, not the CI zip. |
| Install gdtoolkit | listed. CI runs `pip install gdtoolkit==4.5.0`. `gdlint` and `gdformat` were already on `PATH`. |
| GDScript format and lint check | 0. `gdlint` clean. `gdformat --check` left 24 files unchanged. |
| Import assets and discover global script classes | 0. `--headless --editor --import` finished, including editor layout. |
| GDScript syntax check | 0. `godot --check-only` on each `game/**/*.gd` outside `.godot` and `build`. |
| rules_core headless smoke | 0. `rules_core_smoke: PASS` |
| Grey-box fight headless smoke | 0. `grey_box_fight_smoke: PASS` |
| Fight outcome headless smoke | 0. `fight_outcome_smoke: PASS` |
| Screens headless smoke | 0. `screens_smoke: PASS` |
| Run headless smoke | 0. `run_smoke: PASS` |
| P-B run headless smoke | 0. `p_b_run_smoke: PASS`. Godot warned that P-B card art has no manifest entry. |
| Telemetry headless smoke | 0. `telemetry_smoke: PASS` |
| Check telemetry JSONL | 0. `python3 game/tools/telemetry/check_telemetry.py /tmp/rp_telemetry_smoke.jsonl` |

## What this does not show

A green GitHub Actions run of `.github/workflows/godot-game.yml`.
