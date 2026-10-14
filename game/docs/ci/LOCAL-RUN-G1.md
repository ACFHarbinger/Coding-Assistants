# Local replay of godot-game.yml (gate G1 record)

**Not valid for G1.** `/home/pkhunter/.local/bin/godot` is
`4.7.1.stable.official.a13da4feb`. Gate G1 asks for Godot 4.7.2, and it stays
provisional until a green Actions run of `.github/workflows/godot-game.yml`.
Rerun on 4.7.2 with:

```bash
GODOT=/path/to/Godot_v4.7.2-stable_linux.x86_64 just ci-local
```

## Run

The owner ran `GODOT=/home/pkhunter/.local/bin/godot just ci-local` at
2026-10-14T01:46:27Z. That process exited 0. Its log is `/tmp/rp-local-ci.log`.
The script at that moment did not yet run `p_b_run_smoke.gd`, which
`.github/workflows/godot-game.yml` added in `a9eed72`. The table below is the
same command after that step was added. Both runs archived the same commit and
used the same Godot binary.

- Date: 2026-10-14T01:49:00Z
- Archived commit: `0568e4bc2bd19124b8e4f1174b5b544df073819a` (`0568e4b`)
- Command: `GODOT=/home/pkhunter/.local/bin/godot RP_CI_LOG=/tmp/rp-local-ci-0568e4b.log JOBS=2 ./game/tools/ci/local_run.sh`
- Godot: `/home/pkhunter/.local/bin/godot`, version `4.7.1.stable.official.a13da4feb`
- Machine: `pkhunter-Linux-MSI-Vector`, `Linux 7.0.0-38-generic x86_64`
- Clean tree: `/tmp/rp-local-ci-OeoT` (`git archive` of that commit)
- Full log: `/tmp/rp-local-ci-0568e4b.log`
- Result: exit 0 (`local CI passed`)
- godot-cpp: reused `game/build/bin/libgodot-cpp.linux.template_debug.x86_64.a` (mtime 1791677044, size 89336264). The stamp was unchanged after both builds. No godot-cpp objects were compiled.

An earlier exit-0 replay of `0f30fc32d00770166b40206dc9e08172363c96ea` is in
`/tmp/rp-local-ci-rp10d.log`. It predates the P-B smoke and the later round commits.

## Steps

`listed` means the workflow step was not reproduced on this host. Every other step exited 0.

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
| Install Godot 4.7.2 | listed. CI downloads `Godot_v4.7.2-stable_linux.x86_64`. This run used `$GODOT`. |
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

A green run on Godot 4.7.2, and a green GitHub Actions run of the same workflow.
