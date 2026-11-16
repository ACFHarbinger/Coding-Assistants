# Changelog

## [Unreleased]

- chore(art): bring `bg_pass.py`, `contact_sheet.py`, `sweep_batch.py` and `test_sweep_batch.py` under the ComfyUI ruff/mypy/pyright configs, `just comfy-check` and the `comfy-ruff` pre-commit hook, with no behaviour change
- feat(art): add character sheets for standing roster locks `boss-1` (Thalassa), `boss-2`, `boss-3` (Nyxara), and `elite-2` (Nightshade) under `game/tools/art/comfyui/characters/`
- feat(art): add `flustered`, `determined`, and `defeated` expression presets, `left_hand_on_hip`, `salute`, and `open_palm` standing poses (`lhip`, `salute`, `palm` in `pose_maps.py`), and `docs/design/image_gen/comfy-visual-review.md`
- build(game): remove the unused vcpkg manifest and EnTT dependency (declared, never linked or included; owner decision 2026-11-16)
- build(game): pin godot-cpp to 10.0.0-stable commit 507ed9d840c01a3c5b2a39af8bb4000bfac30bf5 for the Godot 4.7 API
- style(game): format playtest_smoke.gd for gdformat
- fix(game): stop loop variables from shadowing the node parameter
- fix(game): finish the Linux playtest smoke in an exported build
- docs: remove descriptions of files that are no longer in the tree
