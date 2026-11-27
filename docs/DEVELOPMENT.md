# Development Guide

This monorepo houses the **Project Rogue Play** game client under [`game/`](../game/) (Godot 4.7.2 + C++20 `rules_core` via GDExtension).

---

## Prerequisites

- **Godot Engine 4.7.2:** Current pinned engine version (used in CI via `.github/workflows/godot-game.yml`). That is the version the project targets, not a filename. On the owner's Linux PCs the editor is not on `PATH`; it lives at `~/Downloads/Apps/Godot_v<version>-stable_linux.x86_64`. Glob for it (`ls ~/Downloads/Apps/Godot_v*-stable_linux.x86_64`) because the version token changes as Godot is updated, then set `GODOT` to that path. See [AGENTS.md](../AGENTS.md) §6.
- **Art tools (owner's Linux PCs):** Blender, Krita and ComfyUI Desktop live next to Godot in `~/Downloads/Apps/`, off `PATH`. Glob for them because the version tokens change: `ls ~/Downloads/Apps/blender-*-linux-x64/blender`, `ls ~/Downloads/Apps/krita-*-x86_64.appimage`, `ls ~/Downloads/Apps/comfyui-desktop-*-x86_64.AppImage` (Blender 5.3.0, Krita 5.3.4.1 and ComfyUI Desktop 1.1.9 as of 2026-11-22). GIMP, FFmpeg and Inkscape (apt) are system packages on `PATH`; OpenToonz is a Flatpak (`flatpak run io.github.OpenToonz`). See [AGENTS.md](../AGENTS.md) §6.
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
godot --path game --headless --script res://test/rules_core_smoke.gd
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

The `godot` command is not on `PATH` on the owner's PCs; set `GODOT` as in
[AGENTS.md](../AGENTS.md) §6, then:

```bash
"$GODOT" --path game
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

## Adding a New Card (End-to-End)

Cards in Project Rogue Play are data-driven JSON files parsed by `rules_core` and validated offline before entering the catalog. A complete reference covering schemas, effect grammars, families, and constraints is provided in the [Card Authoring Guide](design/guides/card_authoring.md).

### The Real Flow

1. **Scaffold with `just card-new`**:
   ```bash
   just card-new <id> <family> [out_path]
   # Example:
   just card-new quick_slash primitive /tmp/quick_slash.json
   ```
   Family presets: `primitive`, `allure`, `stance`. Prints the card JSON stub and required translation keys. `--out` writes only outside protected catalog trees (`game/data/`, `game/art/`, `pipeline/data/comfyui/`).

2. **Fill in Card Effects & Localization Keys**:
   - Edit costs, target modes, amounts, and effect objects in the JSON draft.
   - Append the required translation keys (`card.<id>` and `card.<id>.text`) to [`game/i18n/strings.csv`](../game/i18n/strings.csv). Player-facing text must never be hardcoded in the JSON.

3. **Validate Draft with `just card-check`**:
   ```bash
   just card-check /tmp/quick_slash.json
   ```
   Validates schema compliance and effect grammar via `rp_validate_cards`, verifies string keys exist in `strings.csv`, and checks asset manifest IDs (reports `art: no art yet` if missing, which is non-fatal).

4. **Integrate into Catalog & Decks**:
   - Move the validated JSON into the appropriate catalog directory (`game/data/cards/p_a/` or `game/data/cards/p_b/`).
   - If adding to playable decks, register the card ID in the corresponding deck file (e.g. `game/data/decks/p_a_full.json`).
   - Run catalog-wide validation:
     ```bash
     game/build/rp_validate_cards game/data/cards/p_a
     game/build/rp_validate_cards game/data/cards/p_b
     ```

5. **Pass Required Smokes & Test Suites**:
   ```bash
   just native-test                                  # Native CTest suite (pure rules_core parsing)
   python3 -m unittest discover -s game/test/tools # Offline string, manifest, and schema tests
   just smoke                                        # Headless Godot engine smoke
   ```

6. **What Requires Owner Action**:
   - **Balance & Equation Sign-Off**: Card numerical tuning, energy prices, and meter impact require owner design approval.
   - **Content Tier Classification**: Authorizing whether a card's presentation is T1 (suggestive) or T2 (explicit). Both may appear in the Steam/PC base game (owner, 2026-11-12; ROADMAP D8). T0 (safe for work) is the tier for the UI, menus, icons, environments and other innocuous assets; characters and cards start at T1 (see [GDD §4](design/game_design_document.md)). The earlier AO-DLC limit on T2 is superseded.
   - **Art Generation Go-Ahead**: Production art passes via ComfyUI / Illustrious XL require explicit owner approval per model (allowed models: [`docs/moon/ROADMAP.md`](moon/ROADMAP.md) §7, pinned in `pipeline/data/comfyui/models.lock.json`).

7. **Document in Changelog**:
   Record the new card under `[Unreleased]` in [`docs/moon/CHANGELOG.md`](moon/CHANGELOG.md).

---

## Python Tools & Offline Verification Tests

The repository contains offline Python testing tools for card validation, translations, asset manifests, experiment analysis, and telemetry schemas:

```bash
# Run all Python tool tests
python3 -m unittest discover -s game/test/tools

# Validate one draft card file (wraps rp_validate_cards + i18n/manifest checks)
python3 game/tools/ci/card_check.py /path/to/draft_card.json

# Validate telemetry JSONL logs
python3 game/tools/telemetry/check_telemetry.py /path/to/telemetry.jsonl
```

---

## Art Desk & Control Service (`control/`, `desk/`)

The art desk provides an offline curation and review suite for character illustrations, enemy sprites, and card frames. The desk UI is the native Qt app in `desk/` (the Tauri/React web dashboard was retired in #236).

### Architecture & Network Boundaries
- **Loopback Only**: All services bind strictly to `127.0.0.1` (`8877` for the control API). External egress is prohibited.
- **Working Storage**: Dynamic image bytes, review logs, and curation datasets live under `$ROGUE_PLAY_DATA`.
- **Human Review Gate**: Generated assets can be T0, T1 or T2 ([GDD §4](design/game_design_document.md)). The desk requires a human keep/reject review before any asset can be staged or promoted into `game/` assets; this review cannot be bypassed by automated API calls.

### Commands

```bash
just art-serve           # Start loopback control API on http://127.0.0.1:8877
just dashboard           # Build and launch the native desk (starts the control API itself if :8877 is free)
just desk-build          # Build desk/build/debug/rogue_play_desk (Qt6 + libmpv + ninja)
just desk-test           # ctest incl. offscreen GUI smoke (QT_QPA_PLATFORM=offscreen) — 55/55
just art-test            # Run control unit tests, telemetry benchmark, and layout checks
```

---

## Anime Slide Deck Tooling (`docs/deck/`)

The repository includes tools for generating reference slide courses in PPTX format, porting native drawing primitives from Project Dark Star into Rogue Play's palette:
- **`Anime_Art_Production.pptx`** (56 slides): Direction, models, LoRA training, and review workflows.
- **`Anime_Game_Asset_Delivery.pptx`** (37 slides): Manifest rules, card display scales, sprite baselines, and integration.

Detailed layout and picture guidelines are documented in [`docs/deck/README.md`](deck/README.md).

### Build & Validation Commands

```bash
# Sync isolated environment (python-pptx, Pillow, lxml)
uv sync --project docs/deck

# Build slide decks (fills agenda ranges and calculates chart metrics)
uv run --project docs/deck python docs/deck/scripts/build.py

# Validate canvas bounds, notes, and strict picture provenance
uv run --project docs/deck python docs/deck/scripts/validate.py

# Optional: Export decks to PDF (requires LibreOffice locally)
python3 docs/deck/scripts/export_pdf.py
```

`validate.py` enforces that every image in the decks originates from either `game/` or hashed entries in `docs/deck/assets/manifest.json`.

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

## Common Tasks Reference

| Task | Recommended Command | Raw Underlying Command | Scope |
| --- | --- | --- | --- |
| Full PR gate | `just check` | Lint -> native build -> ctest -> extension -> smoke | All game code |
| Replay CI workflow | `just ci-local` | `./game/tools/ci/local_run.sh` | Clean git archive |
| Build C++ tests | `just native-build` | `cmake --build game/build --target rules_core_tests -j 2` | `game/src/cpp/` |
| Run CTest suite | `just native-test` | `ctest --test-dir game/build --output-on-failure` | `game/test/native/` |
| Build GDExtension | `just extension` | `cmake --build game/build --target rogue_play_core -j 2` | `game/bin/` |
| Run Godot smoke | `just smoke` | `godot --path game --headless --script res://test/rules_core_smoke.gd` | Headless engine |
| Lint & check GDScript | `just lint-check` | `gdlint` + `gdformat --check` + `godot --check-only` | `game/**/*.gd` |
| Format GDScript | `just format` | `gdformat` | `game/**/*.gd` |
| Run Python tool tests | `python3 -m unittest discover -s game/test/tools` | Standard library test runner | `game/test/tools/` |
| Clean build outputs | `just clean` | Remove `game/build` and `game/bin` | Local tree |
| Build MkDocs site | `just build-docs` | `mkdocs build --strict --config-file docs/mkdocs.yml` | `docs/` |
| Run React docs site | `npm run site:dev` | `npm run dev --workspace docs/website` | `docs/website/` |
| Start art desk API | `just art-serve` | Loopback control service on 127.0.0.1:8877 | `control/` |
| Launch native art desk | `just dashboard` | Qt desk app + control service on :8877 | `desk/` |
| Test native art desk | `just desk-test` | ctest incl. offscreen GUI smoke | `desk/` |
| Run art desk tests | `just art-test` | Unit tests + bench + layout check | `control/` |
| Run pipeline tests | `just pipeline-test` | `pipeline/test/` suites + `pipeline.src check-config` | `pipeline/` |
| Check asset pipeline | `just comfy-check` | Ruff, format, mypy, pyright, `pipeline/test/assets/`, 15 dry-runs | `pipeline/` |
| Run stitch harness | `just stitch-harness` | `harness/test/` + `stitch_harness ci` | `harness/` |
| Run Stitcher v0 gate | `just stitch-v0` | `pipeline.src.stitch benchmark` against `harness/` | `pipeline/`, `harness/` |
| Lint repo paths | `just path-lint` | `tools/lint/test/` + `check_repo_paths.py` | Repo-wide |
| Build slide decks | `uv run --project docs/deck python docs/deck/scripts/build.py` | Python deck builder | `docs/deck/` |
| Validate slide decks | `uv run --project docs/deck python docs/deck/scripts/validate.py` | Provenance and bounds check | `docs/deck/` |
