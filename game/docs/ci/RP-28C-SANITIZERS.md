# RP-28C sanitizer run

Record of one local run on 2026-11-07. This is not a gate verdict. `just sanitizers` is a manual recipe. It is not on the default CI path (`godot-game.yml` and `game/tools/ci/local_run.sh` do not call it).

## What ran

- Tree at the start of the run: `298fdb6400f13f79e15c8f7907c83383ea58a869`
- Date: 2026-11-07T03:13:06Z
- Host: AMD Ryzen 9 9950X3D (32 threads), `Linux 7.0.0-42-generic x86_64`
- Load when the task started (~03:05Z) was about 34. Times below are wall times with `nice -n 19`, not a quiet-machine benchmark.
- Compiler: `c++ (Ubuntu 15.2.0-16ubuntu1) 15.2.0`
- CMake: 4.2.3, generator Ninja
- Ninja: 1.13.2 (`1.13.2.git.kitware.jobserver-pipe-1`) on `PATH`. The distro package `ninja-build` is not installed.
- Script: `game/tools/ci/sanitizer_run.sh` (the `just sanitizers` recipe runs that script)
- Log from this run: `/tmp/rp-28c-sanitizers.log`
- Cell JSONL from this run: `/tmp/rp-28c-cells/`

`game/build` was not configured. There is no `game/build/CMakeCache.txt`. The sanitized build directory is `game/build/asan` only.

This worktree had no `game/build`. The prebuilt godot-cpp library and the unsanitized `rp_sim` live in `/home/pkhunter/Repositories/Repo/Project-Rogue-Play/game/build` and were visible here as symlinks under `game/build/`. The script does not hardcode that path. It refuses to run if `libgodot-cpp*.a` or the generated headers are missing, and it does not download or compile godot-cpp.

godot-cpp reused:

- library: `game/build/bin/libgodot-cpp.linux.template_debug.x86_64.a`
- realpath: `/home/pkhunter/Repositories/Repo/Project-Rogue-Play/game/build/bin/libgodot-cpp.linux.template_debug.x86_64.a`
- stamp before and after: `1793363124 89336264` (unchanged)
- source: `game/build/_deps/godot-cpp-src`
- generated headers: `game/build/_deps/godot-cpp-build/gen/include`

Configure did not clone. `game/build/asan` contains no `libgodot-cpp` and no `godot-cpp-src`. The Ninja steps were only `rules_core`, `rules_io`, `rules_core_tests`, `rp_sim`, and `rp_sim_tests`.

## Compiler flags

Configure command:

```bash
cmake -S game -B game/build/asan -G Ninja \
  -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_CXX_FLAGS="-fsanitize=address,undefined -fno-omit-frame-pointer -g" \
  -DCMAKE_EXE_LINKER_FLAGS="-fsanitize=address,undefined" \
  -DCMAKE_PROJECT_TOP_LEVEL_INCLUDES="$reuse_cmake"
```

`game/build/asan/CMakeCache.txt` stored those values. `CMAKE_BUILD_TYPE` is `Debug`, so the compile line also appends the default Debug `-g`. A `rules_core` object line in `build.ninja` has:

```text
FLAGS = -fsanitize=address,undefined -fno-omit-frame-pointer -g -g -std=gnu++20 -fPIC
```

`game/build/asan/rp_sim` links `libasan.so.8` and `libubsan.so.1`.

Builds, one at a time:

```bash
nice -n 19 cmake --build game/build/asan --target rules_core_tests -j 2
nice -n 19 cmake --build game/build/asan --target rp_sim -j 2
nice -n 19 cmake --build game/build/asan --target rp_sim_tests -j 2
```

Runtime options for ctest and both cells (UBSan does not halt unless asked):

```text
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1
UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
```

## ctest

```bash
ctest --test-dir game/build/asan -R '^(rules_core_tests|rp_sim_tests)$' --output-on-failure
```

| Test | Result | Time |
| --- | --- | ---: |
| `rules_core_tests` | Passed | 0.06 s |
| `rp_sim_tests` | Passed | 11.77 s |

2 of 2 passed. Total ctest time 11.84 s. No ASan or UBSan report.

## Cells

`--max-turns` and `--max-actions` are real flags in `game/src/cpp/rp_sim/main.cpp`. Both cells used them. Each cell was `taskset -c 0 nice -n 19`, seed 1, 1000 games, policy `greedy`.

P-A:

```bash
game/build/asan/rp_sim --seed 1 --games 1000 --policy greedy \
  --cards game/data/cards/p_a --deck game/data/decks/p_a_full.json \
  --encounter game/data/encounters/p_a/e1_sparring_partner.json \
  --max-turns 200 --max-actions 10000
```

P-B:

```bash
game/build/asan/rp_sim --seed 1 --games 1000 --policy greedy \
  --cards game/data/cards/p_b --deck game/data/decks/p_b_full.json \
  --run game/data/runs/p_b_run.json \
  --max-turns 200 --max-actions 10000
```

Both exited 0 and wrote 1000 JSONL lines. No ASan or UBSan report. No `rules_core` change, and no new ctest, because there was no finding.

## Hashes, with and without sanitizers

The unsanitized binary for this run was the existing `game/build/rp_sim` (realpath `/home/pkhunter/Repositories/Repo/Project-Rogue-Play/game/build/rp_sim`, mtime 2026-10-30 12:35:07 UTC). That tree's CMake cache says `CMAKE_BUILD_TYPE=Release`. It was not rebuilt for this run. `diff -rq` of `game/src/cpp`, `game/tests/native`, `game/CMakeLists.txt`, `game/data/cards`, `game/data/decks`, `game/data/encounters`, and `game/data/runs` against that checkout was empty, so this compare is the same rules sources, not a second build of this commit.

The recipe now rebuilds that unsanitized `rp_sim` from the current sources before the compare. It reads the generator's regeneration inputs (`CMAKE_MAKEFILE_DEPENDS`, or the ninja `RERUN_CMAKE` edge with every output before the colon, such as `build build.ninja <cmake_install.cmake>: RERUN_CMAKE`), including installed CMake modules. Ninja's stamp is the oldest of those outputs: a missing output, or an input newer than that output, regenerates the build. It also compares `CMakeFiles/VerifyGlobs.cmake` with the tree. A dry-run `ninja -n` prints `Re-running CMake` for a `CONFIGURE_DEPENDS` glob even when the recorded glob still matches, because dry-run cannot restat that command, so the recipe does not use dry-run as the veto. If the parsed inputs or the glob record would regenerate the build, it stops with a prerequisite message. The Unix Makefiles compile uses `CMakeFiles/rp_sim.dir/all`, which does not run `cmake_check_build_system`. The Ninja compile is a real `ninja` build of `rp_sim`. This step does not configure `game/build` or fetch godot-cpp.

The same two cells were run on that binary. JSONL was compared byte-for-byte.

| Cell | Result | sha256 (both binaries) | ASan/UBSan Debug | Existing Release |
| --- | --- | --- | ---: | ---: |
| P-A E1 greedy | byte-identical | `77d874362f29a62ce5e005f8583715d066e107acf1d644fefc580d819eee7d51` | 13.711 s | 0.220 s |
| P-B run greedy | byte-identical | `7020c5db30004374a130b1b8e4687e4de33ccb65ef2331e0934124770cf37d71` | 63.414 s | 1.153 s |

Because the files match, every `log_fnv1a` matches.

- P-A `log_fnv1a` first `fdea5ac20eaac8a3`, last `ada58e9082d42ad8` (sha256 of the 1000 hashes `bab19bdade428f3f67aa880fe8b0e311d1badeca0e3e5e14f74760e17e054ff7`)
- P-B `log_fnv1a` first `654256dd18fca8f3`, last `f1ae3602b776be13` (sha256 of the 1000 hashes `9897927ea6d1e276344d27aa1e5e06918c0f98c3bafa3784346448ae458cf53a`)

## Wall time

| Step | Wall |
| --- | ---: |
| Configure | 0.321 s |
| Build `rules_core_tests` | 5.144 s |
| Build `rp_sim` | 5.116 s |
| Build `rp_sim_tests` | 3.240 s |
| ctest | 11.919 s |
| P-A sanitized cell | 13.711 s |
| P-B sanitized cell | 63.414 s |
| P-A unsanitized cell | 0.220 s |
| P-B unsanitized cell | 1.153 s |
| Both compares and the two godot-cpp stamp checks | 0.041 s |

The script's measured steps add up to about 104 s, which matches the process wall time. P-A was about 62× the Release cell (13.711 / 0.220). P-B was 55× (63.414 / 1.153). That ratio is Debug plus ASan and UBSan against the existing Release binary. It is not a sanitizer-only delta. No unsanitized Debug binary was built.

## Recommendation

Keep this as the manual recipe `just sanitizers`. Do not put it on the default CI path.

The compile of these targets was about 13.5 s. The cost that matters is the cells: the 1,000-game P-B run was 63 s on one niced core while the host was busy, about 55× the existing Release binary. That is reasonable when someone asks for a sanitizer pass. It is a second configure and a long single-core run, and a green result here is not a gate, so it should stay off `godot-game.yml` and off `local_run.sh`.
