# Development Guide

This monorepo houses the **Project Rogue Play** game client under [`game/`](../game/) (Godot 4.7.2 + C++20 `rules_core` via GDExtension), with a dormant Android/Kotlin client under [`android/`](../android/) (deferred until after desktop 1.0).

---

## Prerequisites

- **Godot Engine 4.7.2:** Current pinned engine version (used in CI via `.github/workflows/godot-game.yml`).
- **CMake ≥ 3.22 & C++20 Compiler:** GCC 13+, Clang 16+, or MSVC 2022.
- **Ninja (recommended):** For fast incremental native compilation (`-G Ninja`).
- **Python 3.11+ & uv:** For pre-commit hooks, `gdtoolkit` (`gdlint`, `gdformat`), and tools test suites.
- [`just`](https://github.com/casey/just): Cross-platform command runner wrapping project tasks.
- **Node.js 20 LTS:** For the documentation website in `docs/website/`.

```bash
git clone https://github.com/ACFHarbinger/Project-Rogue-Play.git
cd Project-Rogue-Play
pip install pre-commit && pre-commit install
```

---

## Primary Game Client (`game/`)

Development on the desktop game client centers on the native C++20 rules library (`rules_core`), the GDExtension bridge (`rogue_play_core`), and the Godot 4.7.2 presentation layer.

### Quick Start with `just`

The repository root [`justfile`](../justfile) provides the primary interface for building, testing, and formatting:

```bash
just native-build    # Configure and build native rules_core_tests
just native-test     # Run native CTest suite (rules_core_tests, rp_sim_tests, etc.)
just extension       # Build rogue_play_core GDExtension and copy binaries to game/bin/
just smoke           # Build extension, configure GDExtension list, and run headless smoke
just lint-check      # Run gdlint, gdformat --check, and godot --check-only
just format          # Reformat GDScript files in place with gdformat
just check           # Full local PR gate: lint-check -> native-test -> smoke
just ci-local        # Replay the full CI pipeline (.github/workflows/godot-game.yml)
just clean           # Remove game/build and game/bin
```

---

### Manual CLI Commands

If running commands directly without `just`:

#### 1. Build C++ `rules_core` and Native Tests

```bash
# Configure CMake (Release mode)
cmake -S game -B game/build -DCMAKE_BUILD_TYPE=Release

# Build rules_core_tests (use -j 2 to avoid memory exhaustion during godot-cpp compilation)
cmake --build game/build --target rules_core_tests -j 2

# Run native CTest suite
ctest --test-dir game/build --output-on-failure
```

#### 2. Build GDExtension and Deploy Binaries

```bash
# Build the rogue_play_core GDExtension library
cmake --build game/build --target rogue_play_core -j 2

# Copy compiled shared object to game/bin/ for Godot editor and headless runner
mkdir -p game/bin
cp -f game/build/librogue_play_core.so game/bin/librogue_play_core.so
cp -f game/build/librogue_play_core.so game/bin/librogue_play_core.linux.x86_64.so
```

#### 3. Run Headless Godot Smoke Tests

Godot requires an extension list configuration before loading GDExtensions headlessly:

```bash
mkdir -p game/.godot
printf 'res://rogue_play_core.gdextension\n' > game/.godot/extension_list.cfg
godot --path game --headless --script res://tests/rules_core_smoke.gd
```

#### 4. Run the High-Throughput Simulation Harness (`rp_sim`)

```bash
# Build the standalone simulation CLI
cmake --build game/build --target rp_sim -j 2

# Run single encounter or 3-fight run simulation
./game/build/rp_sim --seed 1 --games 10000 --policy greedy \
    --cards game/data/cards/p_a --deck game/data/decks/p_a_full.json \
    --encounter game/data/encounters/p_a/e1_sparring_partner.json
```

#### 5. Open in Godot Editor

```bash
godot --path game
```

---

## GDScript Linting, Formatting, and Syntax Validation

The project enforces GDScript style and formatting via `gdtoolkit` (pinned to 4.5.0 in CI):

```bash
# Install gdtoolkit
pip install gdtoolkit==4.5.0

# Using just:
just lint-check

# Or manual execution (excluding game/.godot and game/build):
gdlint $(find game -name '*.gd' -not -path 'game/.godot/*' -not -path 'game/build/*')
gdformat --check $(find game -name '*.gd' -not -path 'game/.godot/*' -not -path 'game/build/*')

# Validate syntax headlessly:
godot --headless --path game --check-only -s res://scripts/main.gd
```

To automatically format GDScript files:

```bash
just format
# Or:
gdformat $(find game -name '*.gd' -not -path 'game/.godot/*' -not -path 'game/build/*')
```

---

## Python Tools & Offline Verification Tests

The repository contains offline Python testing tools for card validation, translations, asset manifests, experiment analysis, and telemetry schemas:

```bash
# Run all Python tool tests
python3 -m unittest discover -s game/tests/tools

# Validate card JSON schemas
python3 game/tools/ci/validate_cards.py

# Validate telemetry JSONL logs
python3 game/tools/telemetry/check_telemetry.py /path/to/telemetry.jsonl
```

---

## Documentation Website (`docs/website/`)

The interactive documentation portal is built with **React 19, TypeScript, Vite, and Tailwind CSS**:

```bash
npm install                     # Install root and workspace dependencies
npm run site:dev                # Local dev server (Vite)
npm run site:build              # Production build
npm run site:preview            # Preview production build locally
```

Alternatively, build and browse the static MkDocs documentation site:

```bash
just build-docs                 # Build MkDocs site (strict mode)
# Or:
mkdocs serve --config-file docs/mkdocs.yml  # Local server at http://localhost:8000
```

---

## Dormant Android Client (`android/`)

Mobile development is **dormant** until after the desktop 1.0 release. The Android client under `android/` (`com.acfharbinger.rogueplay`, Kotlin 2.0.20, AGP 9.3.1) is not part of normal feature work, and the root `justfile` includes no recipes for it.

If maintenance or evaluation of the dormant Android module is explicitly requested:

```bash
./gradlew assembleDebug         # Build debug APK
./gradlew testDebugUnitTest     # Run Android unit tests
```

Do not extend or modify `android/` as part of desktop game tasks.

---

## Common Tasks Reference

| Task | Recommended Command | Raw Underlying Command | Scope |
| --- | --- | --- | --- |
| Full PR gate | `just check` | Lint -> native build -> ctest -> extension -> smoke | All game code |
| Replay CI workflow | `just ci-local` | `./game/tools/ci/local_run.sh` | Clean git archive |
| Build C++ tests | `just native-build` | `cmake --build game/build --target rules_core_tests -j 2` | `game/src/cpp/` |
| Run CTest suite | `just native-test` | `ctest --test-dir game/build --output-on-failure` | `game/tests/native/` |
| Build GDExtension | `just extension` | `cmake --build game/build --target rogue_play_core -j 2` | `game/bin/` |
| Run Godot smoke | `just smoke` | `godot --path game --headless --script res://tests/rules_core_smoke.gd` | Headless engine |
| Lint & check GDScript | `just lint-check` | `gdlint` + `gdformat --check` + `godot --check-only` | `game/**/*.gd` |
| Format GDScript | `just format` | `gdformat` | `game/**/*.gd` |
| Run Python tool tests | `python3 -m unittest discover -s game/tests/tools` | Standard library test runner | `game/tests/tools/` |
| Clean build outputs | `just clean` | Remove `game/build` and `game/bin` | Local tree |
| Build MkDocs site | `just build-docs` | `mkdocs build --strict --config-file docs/mkdocs.yml` | `docs/` |
| Run React docs site | `npm run site:dev` | `npm run dev --workspace docs/website` | `docs/website/` |
