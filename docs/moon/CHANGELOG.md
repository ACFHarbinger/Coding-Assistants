# Changelog

## [Unreleased]

- docs(art): update `docs/design/image_gen/comfyui-sheets.md` for sprint 3 (merged sheet entries, `repose_positive`, `more_areas`, `--fit-auto --seated`, `--report-json`, RECOLOURED limits) with run-verified commands; extend `test_character_sheet_schema.py` (sheet expressions must name a preset expression or define their own `tags`; bad `more_areas` boxes fail; `repose_positive` confirmed a known `run_batch` param) and sync the `comfyui-sheets.yml` ruff lists with `just comfy-check`
- test(art): extend `test_character_sheet_cli.py` with the sprint-3 edge cases — `--fit-preview` refusing a sheet with no skeleton, `--fit-auto --seated` running on a fresh sheet sized from the detected face width, `--report-json` verdict keys with a stubbed render, and a `--dry-run` of a pose with `more_areas`; `pose_maps.py` joins the `just comfy-check` and `comfy-ruff` gate (it was the last file under `game/tools/art` not covered)
- feat(art): add two-box `left_hand_to_face` (`c3_face` with `area` + `more_areas`) to `character-3.json` and `pose_maps.py`, and record the 3-seed Character 3 crop/eye audit in `docs/design/image_gen/comfy-visual-review.md`
- docs(art): map installed local ComfyUI nodes against the three open sheet problems (prop redraws, the face-box crop tip, recolours the 27×36 grid misses) in `docs/design/image_gen/comfy-node-options.md`; workflow unchanged
- fix(art): update `c2_face` (`repose_positive` + cheek hand placement) and replace `c3_face` with `c3_bed` (`left_arm_on_bed`) on `character-3` so both seated/lying poses avoid chest/pouch overlap (`pose_maps.py`, `characters/character-{2,3}.json`, `docs/design/image_gen/comfy-visual-review.md`)
- feat(art): add `game/tools/art/comfyui/characters/_presets.schema.json` (`rp-character-presets@1`) and extend `test_character_sheet_schema.py` to validate `_presets.json` plus every sheet's `poses`/`expressions` — pose skeletons must be real `pose_maps.POSES` names with ordered `area` boxes — and document the add-a-character / expression / pose flow with run-verified commands in `docs/design/image_gen/comfyui-sheets.md`
- test(art): cover `character_sheet.py` main() CLI paths (`--list`, `--dry-run`, `--validate` refusal, `--init`, the identity guard, a stubbed-server render loop) in `test_character_sheet_cli.py`; bring the LoRA training record/metrics modules under ruff, mypy and pyright with no behaviour change
- docs(art): calibrate `colour_patches` recolour thresholds (keep t=15 on 27×36; boots/potion need a different rule) in `docs/design/image_gen/comfy-recolour-calibration.md`
- feat(art): add seated and lying skeleton fits and poses for `character-2` and `character-3` (`c2_face`, `c2_thigh`, `c3_face`, `c3_pillow` in `pose_maps.py`, per-sheet `poses` in `characters/_schema.json`), with visual review notes in `docs/design/image_gen/comfy-visual-review.md`
- ci(art): add `.github/workflows/comfyui-sheets.yml`, a GPU-less `sheet-checks` job (ruff, ruff format check, mypy, pyright, `game/tests/tools` unittest discover, `run_batch.py --dry-run`) with Python tool versions pinned through the root `uv.lock` (`uv sync --frozen`); no new dependencies
- feat(art): add `game/tools/art/comfyui/characters/_schema.json` (JSON Schema draft 2020-12 for `rp-character-sheet@1`) and `game/tests/tools/test_character_sheet_schema.py`, which validates every sheet against it plus the cross-file rules (tag slots from `_presets.json` `tag_order`, settings keys are known `run_batch` parameters, skeleton `scale`/`offset` shape, lock exists, `--init` output passes); wired into `just comfy-check`, mypy and pyright
- chore(art): bring `bg_pass.py`, `contact_sheet.py`, `sweep_batch.py` and `test_sweep_batch.py` under the ComfyUI ruff/mypy/pyright configs, `just comfy-check` and the `comfy-ruff` pre-commit hook, with no behaviour change
- feat(art): add character sheets for standing roster locks `boss-1` (Thalassa), `boss-2`, `boss-3` (Nyxara), and `elite-2` (Nightshade) under `game/tools/art/comfyui/characters/`
- feat(art): add `flustered`, `determined`, and `defeated` expression presets, `left_hand_on_hip`, `salute`, and `open_palm` standing poses (`lhip`, `salute`, `palm` in `pose_maps.py`), and `docs/design/image_gen/comfy-visual-review.md`
- build(game): remove the unused vcpkg manifest and EnTT dependency (declared, never linked or included; owner decision 2026-11-16)
- build(game): pin godot-cpp to 10.0.0-stable commit 507ed9d840c01a3c5b2a39af8bb4000bfac30bf5 for the Godot 4.7 API
- style(game): format playtest_smoke.gd for gdformat
- fix(game): stop loop variables from shadowing the node parameter
- fix(game): finish the Linux playtest smoke in an exported build
- docs: remove descriptions of files that are no longer in the tree
