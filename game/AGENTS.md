# game/ — agent rules

Root rules: [`../AGENTS.md`](../AGENTS.md). Topic rules: [`cpp`](../.agent/rules/cpp.md), [`gdscript`](../.agent/rules/gdscript.md), [`simulation_determinism`](../.agent/rules/simulation_determinism.md), [`testing_qa`](../.agent/rules/testing_qa.md). Recipes: [`add-card-effect`](../.agent/skills/add-card-effect.md), [`build-and-test`](../.agent/skills/build-and-test.md), [`debug-replay-divergence`](../.agent/skills/debug-replay-divergence.md).

## Layout

| Path | Holds |
| --- | --- |
| `src/cpp/rules_core/` | Deterministic C++20 core: state, pure `step(state, action)`, SplitMix64 streams, effect evaluation. No Godot, UI, I/O or wall-clock |
| `src/cpp/register_types.*` | GDExtension entry `rogue_play_library_init`; keep it thin |
| `scenes/`, `scripts/` | GDScript presentation; state comes from `RulesCore` |
| `data/cards/`, `data/decks/`, `data/encounters/`, `data/runs/` | Card, deck, encounter and run JSON. Card numbers live here, never in C++ or GDScript |
| `data/assets/manifest.json` | Asset manifest (tier tags, provenance, `production_blocker`) |
| `i18n/strings.csv` | Every player-facing string, by key |
| `tests/native/`, `tests/*.gd`, `tests/tools/` | ctest sources, headless Godot smokes, Python tool tests |
| `tools/` | Validators, `rp_sim`, CI, bench, experiment and art scripts |
| `docs/decisions/` | Dated decision records (`KEEP-WIPE-001.md`) |

## Commands (from the repo root)

```bash
cmake -S game -B game/build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build game/build -j            # CI builds an explicit target list; see godot-game.yml
ctest --test-dir game/build --output-on-failure
python3 -m unittest discover -s game/tests/tools -v

# Smoke: CI writes the extension list by hand (Godot bug workaround; keep the step)
mkdir -p game/.godot && printf 'res://rogue_play_core.gdextension\n' > game/.godot/extension_list.cfg
godot --path game --headless --script res://tests/rules_core_smoke.gd   # one per tests/*.gd

just check       # gdlint + gdformat --check + godot --check-only
just ci-local    # replays godot-game.yml on a clean archive of HEAD
just sanitizers  # ASan/UBSan + pinned 1,000-game cells (manual)
```

Copying the built `.so` into `game/bin/` is a [`BUILD_CPP.md`](BUILD_CPP.md) step, done by the command there, not by hand.

## Validators (all run in CI)

| Tool | Checks |
| --- | --- |
| `rp_validate_cards <dirs or files>` | Card/deck JSON schema and effect grammar; an unknown effect fails. `sample_unknown_effect/missing_field/bad_type.json` must fail |
| `rp_validate_assets data/assets/manifest.json` | Manifest fields, licence and tier tags. Rejects a T2 asset unless `depot` is `dlc` (predates the base-game T2 decision; unchanged) |
| `tools/i18n/check_tr_keys.py` | `tr()`/`translate()` literals and `ui.*`/`card.*`/`battle.*` literals exist in `strings.csv` (a literal ending in `.` is a prefix) |
| `tools/i18n/check_card_strings.py` | Every card has `card.<id>`, `card.<id>.text`, face, effect and target keys |
| `tools/i18n/check_glossary.py` | `i18n/GLOSSARY.md` matches the English column |
| `tools/assets/check_manifest_ids.py` | Manifest ids the UI requests exist |
| `tools/experiments/check_game_jsonl.py`, `check_decisions.py` | `rp_sim` output schema (1-game check, not a verdict) |
| `tools/telemetry/check_telemetry.py` | Schema-1 telemetry JSONL ([`docs/telemetry.md`](../docs/telemetry.md)) |
| `tools/ci/card_check.py <file>` / `just card-check` | One draft card: validator + keys + text; missing art is not a failure |
| `tools/ci/replay_check.py` / `just replay-check` | Three P-A E1 greedy replays against the published md5 (#37) |

New card: `tools/ci/card_new.py` prints a stub and the `strings.csv` rows; it maps each family to an existing effect.

## Hard constraints

- Same seed → byte-identical replay log. One PRNG stream per subsystem; no `rand()`, wall-clock, address or hash ordering. Details: [`simulation_determinism`](../.agent/rules/simulation_determinism.md).
- A change that alters replay bytes breaks the recorded md5 in `replay_check.py`; say so in the commit.
- Telemetry fields are defined in [`docs/telemetry.md`](../docs/telemetry.md); keep it and `check_telemetry.py` in step.
- No per-step heap allocation in `step()`. Every state change writes a replay entry.
- Every `rules_core` behaviour change gets a ctest case; every GDScript-visible change gets a smoke assertion.
- Effects outside the [`rules-v0.md`](docs/rules-v0.md) grammar are a question for the bus, not code.
