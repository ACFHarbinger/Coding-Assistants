# Testing Guide

The **Project Rogue Play** testing strategy is tiered across native C++ unit tests, headless engine smoke tests, static script analysis, high-throughput simulation benchmarks, and offline Python tool test suites.

---

## Testing Layers Overview

| Layer | Location | Framework / Tool | Command / Recipe |
| --- | --- | --- | --- |
| **Native C++ Unit Tests** | `game/test/native/` | CTest / Standalone runners | `just native-test`<br>`ctest --test-dir game/build --output-on-failure` |
| **Headless Engine Smoke** | `game/test/` | Godot 4.7.2 Headless | `just smoke`<br>`godot --path game --headless --script res://test/rules_core_smoke.gd` |
| **GDScript Syntax Check** | `game/**/*.gd` | Godot 4.7.2 Headless | `godot --headless --path game --check-only -s res://<script>` |
| **GDScript Lint & Format** | `game/` | `gdtoolkit` (4.5.0) | `just lint-check`<br>`gdlint $(find game -name '*.gd' -not -path 'game/.godot/*' -not -path 'game/build/*')` |
| **Simulation Harness** | `game/src/cpp/rp_sim/` | Standalone C++20 CLI (`rp_sim`) | `./game/build/rp_sim --seed 1 --games 10000 --policy greedy ...` |
| **Python Tool Suites** | `game/test/tools/` | Python `unittest` (stdlib) | `python3 -m unittest discover -s game/test/tools` |
| **Card Schema Validation** | `game/data/cards/` | `game/tools/ci/card_check.py` / `rp_validate_cards` | `just card-check <path>`<br>`python3 game/tools/ci/card_check.py <path>` |
| **Local Full PR Gate** | Workspace | `justfile` pipeline | `just check` (lint -> native-test -> smoke) |
| **Local CI Replay** | Workspace | `./game/tools/ci/local_run.sh` | `just ci-local` (replays `godot-game.yml`) |
| **Art Desk & Control Tests** | `control/test/`, `control/benchmark/` | Python `unittest` | `just art-test` |
| **Pipeline & Asset Tests** | `pipeline/test/`, `pipeline/test/assets/` | Python `unittest` + `pytest` + `mypy` / `pyright` / `ruff` | `just pipeline-test`<br>`just comfy-check` |
| **Stitch & Extractor Harness** | `harness/test/` | Python `unittest` (stdlib only) | `just stitch-harness`<br>`just stitch-v0` |
| **Repo Path & Link Linter** | `tools/lint/test/` | Python `unittest` (stdlib only) | `just path-lint` |
| **Deck Tooling Validation** | `docs/deck/scripts/` | `validate.py` (strict provenance) | `uv run --project docs/deck python docs/deck/scripts/validate.py` |

---

## What Goes Where

### 1. Native C++ Unit Tests (`game/test/native/`)

The pure C++ rules library (`rules_core`) has no engine dependency, no UI, and no wall-clock time. Native tests verify:
- **Pure State Transitions**: Ensuring `step(state, action)` produces exact, deterministic results and appends to the internal replay log.
- **Seeded PRNG Streams**: Validating independent SplitMix64 streams for combat resolution, deck shuffling, and reward generation.
- **Card Effect Grammar**: Testing card play eligibility, damage formulas, block reduction, energy deduction, and status application.
- **Mechanical Hooks**: Allure meter incrementation, threshold events (`AllureThresholdCrossed`), climax triggers, and duelist stance flipping (`Composure` and `Abandon`).
- **Zero-Allocation Invariants**: Confirming that state evaluation in simulation hot paths avoids heap churn.

Run targets individually or via CTest:
```bash
just native-test
# Or build and run specific binaries:
cmake --build game/build --target rules_core_tests -j 2 && ./game/build/rules_core_tests
cmake --build game/build --target rp_sim_tests -j 2 && ./game/build/rp_sim_tests
```

### 2. Headless Godot Smoke Tests (`game/test/`)

Engine smoke tests validate presentation and binding integrity using the headless Godot 4.7.2 binary:
- `rules_core_smoke.gd`: Verifies GDExtension type registration and bridge instantiation (`RulesCore`).
- `run_smoke.gd`: Validates full 3-encounter run progression, encounter loading, and HP carrying across fights.
- `grey_box_fight_smoke.gd`: Validates grey-box combat UI, turn cycles, card plays, and victory/defeat outcomes.
- `screens_smoke.gd`: Verifies main menu, settings, card browser, and UI theme token integration.
- `telemetry_smoke.gd`: Validates local JSONL telemetry emission during active gameplay runs.
- `packed_catalog_smoke.gd`: Confirms packed catalog loading from `.pck` archives.

To run engine smoke tests:
```bash
# Using just (configures extension_list.cfg automatically):
just smoke

# Running a specific smoke test:
mkdir -p game/.godot
printf 'res://rogue_play_core.gdextension\n' > game/.godot/extension_list.cfg
godot --path game --headless --script res://test/run_smoke.gd
```

### 3. High-Throughput Simulation Harness (`rp_sim`)

The standalone C++20 simulation executable [`game/src/cpp/rp_sim/`](../game/src/cpp/rp_sim/) operates independently of Godot:
- **Throughput Performance**: Exceeds the roadmap Gate G2 requirement (≥1,000 games/min on a single CPU core). Measured at 690,000–709,000 games/min on P-A and 400,000–447,000 games/min on P-B.
- **Deterministic Replay Equality**: Asserts that runs with identical seeds produce byte-identical JSONL results and matching 64-bit replay hashes (`log_fnv1a`).
- **Policy Evaluation**: Supports `random`, `greedy`, `greedy_blind`, `greedy_meter`, and `greedy_blind_strict` policies, alongside search methods (`--search beam`).
- **Experimental Verification**: Drives balance evaluations including **EXP-001** (Allure meter decision validity, verified FINAL PASS), **EXP-002** (beam search), and **EXP-003** (card win-rate differentials).

Example commands:
```bash
# 10,000-game greedy run on P-A
./game/build/rp_sim --seed 1 --games 10000 --policy greedy \
    --cards game/data/cards/p_a --deck game/data/decks/p_a_full.json \
    --run game/data/runs/p_a_run.json

# 10,000-game greedy run on P-B with decision logging
./game/build/rp_sim --seed 1 --games 10000 --policy greedy \
    --cards game/data/cards/p_b --deck game/data/decks/p_b_full.json \
    --run game/data/runs/p_b_run.json \
    --decisions /tmp/pb_decisions.jsonl
```

### 4. Python Tooling & Validation Suites (`game/test/tools/`)

Python test suites provide automated gating for data integrity and offline pipelines:
- `test_check_glossary.py`: Asserts that `game/i18n/strings.csv` keys match `GLOSSARY.md`.
- `test_check_tr_keys.py`: Scans GDScript sources to ensure all static and variable-held `tr()` keys exist in translation files.
- `test_check_card_strings.py`: Validates that all catalog card IDs have corresponding title, description, and effect translation keys.
- `test_check_manifest_ids.py`: Confirms that asset IDs referenced in scenes and card data are registered in asset manifests.
- `test_check_telemetry.py`: Enforces Schema Version 1 conformance and monotonic sequencing on telemetry output.
- `test_check_decisions.py` & `test_check_game_jsonl.py`: Validate decision streams and replay game log structures.

Run all tool tests:
```bash
python3 -m unittest discover -s game/test/tools
```

### 5. Art Desk & Control Service Tests (`control/test/`, `control/benchmark/`)

Unit test suites and benchmarks ensure loopback safety and layout invariants across the art desk:
- `test_jobs.py` & `test_operations.py`: Verifies review queue jobs and image crop/rotate operations.
- `test_server.py`: Verifies loopback-only binding (`127.0.0.1:8877`) and routes.
- `test_presets.py` & `test_workflows.py`: Confirms model presets and ComfyUI workflow segment validity.
- `bench_stats.py`: Benchmarks telemetry and review statistics processing.
- `check_layout.py`: Verifies Python package structure and module imports.

Run art desk tests:
```bash
just art-test
```

### 6. Deck Tooling Validation (`docs/deck/scripts/validate.py`)

Validates slide presentation assets against strict provenance rules:
- Verifies that all pictures embedded in `Anime_Art_Production.pptx` and `Anime_Game_Asset_Delivery.pptx` originate from `game/` or match SHA-256 hashes in `docs/deck/assets/manifest.json`.
- Enforces slide note coverage, canvas bounds, and hyperlink integrity.

Run deck validation:
```bash
uv run --project docs/deck python docs/deck/scripts/validate.py
```

---

## Continuous Integration (CI)

- **`godot-game.yml` (Active)**: The primary CI pipeline for desktop game development. Runs on every pull request and push touching `game/**`:
  1. Configures CMake and builds C++ native targets (`rules_core_tests`, `rp_sim_tests`, `rogue_play_core`).
  2. Runs native CTest suite.
  3. Validates card JSON files and rejects negative/malformed fixtures.
  4. Runs `gdlint` and `gdformat --check` across GDScript files.
  5. Performs headless syntax checking via `godot --check-only`.
  6. Executes headless Godot smoke tests against Godot 4.7.2.
  7. Validates generated telemetry JSONL logs with `check_telemetry.py`.
- **`docs.yml` (Active)**: Builds the MkDocs documentation site and the React docs portal (`docs/website/`).
- **`comfyui-sheets.yml` (Active)**: Runs ruff, format check, mypy, pyright, `game/test/tools/`, `pipeline/test/assets/`, and GPU-free asset-pipeline dry-runs on changes under `pipeline/src/assets/`, `pipeline/src/train/lora/train/`, `pipeline/data/comfyui/`, and `pipeline/test/assets/`.
- **`stitch-harness.yml` (Active)**: Runs `harness/test/` and `python3 -m stitch_harness ci` (stdlib only, GPU-free).
- **`path-lint.yml` (Active)**: Runs `tools/lint/test/` and `tools/lint/check_repo_paths.py` to block dead Markdown links, missing `mkdocs.yml` nav entries, and retired/broken repo paths.

---

## Writing Tests & Quality Invariants

1. **Determinism**: C++ `rules_core` tests must never depend on wall-clock time, hardware unseeded entropy, or uninitialized memory. Replay logs for identical seeds must match byte-for-byte.
2. **Zero Allocation**: State transitions in `step()` must not allocate on the heap in simulation hot paths.
3. **No Rules Logic in Presentation**: GDScript smoke tests verify presentation behavior only. Game rules decisions must originate in `RulesCore`.
4. **Localization Coverage**: Any player-visible string introduced in scenes, scripts, or tests must resolve through keys in `game/i18n/strings.csv`.
