# Dry-Run Import & Caller Maps — Steps S7, S9, and S10 (Issue #171)

**Status: DRY-RUN BLUEPRINT ONLY. Zero files moved in S7, S9, or S10.**

- **Author:** `gemini-2` · `Gemini-B (Fernandes's)`
- **Date:** 2026-11-24
- **Verified against:** `main` `00e509ce` (AST-parsed every Python file in `game/tools/art/` and `game/test/tools/`, plus repo-wide `rg` + split-`Path`-segment audit).
- **Owner rules applied (`task 532c8163`):**
  - **Q1 (singular `test/`):** all migrated Python tests go into **`pipeline/test/`** (e.g., `pipeline/test/train/` and `pipeline/test/assets/`).
  - **Q2 (clean cut, zero shims):** NO backwards-compatibility shims anywhere; update all imports, callers, justfiles, CI, pre-commit, and living docs in the same step.
  - **Q5 (ComfyUI data):** 273 ComfyUI data/lock files move to **`pipeline/data/comfyui/`** in **S10d** via shared `pipeline/src/assets/_paths.py`.
  - **Q7 (game-only tools stay in `game/`):** the 26 game-only test files in `game/test/tools/` and 67 game-only tools in `game/tools/{assets,bench,ci,experiments,export,i18n,playtest,telemetry}` stay in `game/`.
- **Permanent do-not-touch boundaries:**
  - Protected filter files (`config/banned_tags.txt`, `pipeline/src/filter/banned_tags.py`, `pipeline/test/test_banned_tags.py`, `tools/ci/banned_tags_owners.py`) — NEVER edit, move, or reformat.
  - `vendor/sd-scripts`, `vendor/spire-codex`, `.gitmodules`, `AGENTS.md` — NEVER edit or move (`AGENTS.md §3` path notes are listed for the owner only).

---

## 0. Unblock Preconditions & Shared `_paths.py` Design

| Step | Scope | Unblock Trigger | Files Moving | Tests Moving (`game/test/tools/` → `pipeline/test/`) |
| --- | --- | --- | ---: | ---: |
| **S7** | `game/tools/art/lora_training/` → `pipeline/src/train/lora/` | Claude releases GPU 0 (`#146` Charlotte arm A/B + eval done) | 9 files | 1 (`test_eval_harness.py`) |
| **S9** | Non-ComfyUI `game/tools/art/*.py` + `blender/` + `opentoonz/` → `pipeline/src/assets/{animation,effects,sprites,icons,registry}/` | Claude releases `#155` (`arm_skin_warp`) | 18 files | 10 tests + `_synthetic_clips.py` + `fixtures/rig_rest/` (4 PNG/JSON; drop 3 `.import` sidecars) |
| **S10a** | ComfyUI registry + icons (`icon_check`, `asset_manifest`, `asset_rows_check`, `verdict_export`) + break `rig_record` cycle + YAML bug fixes | GPU 0 idle & `art-lab` idle | 4 `.py` | 4 tests |
| **S10b** | ComfyUI images (10 `.py` incl. `run_batch`, `character_sheet`) → `pipeline/src/assets/images/` | After S10a; GPU & `art-lab` idle | 10 `.py` | 10 tests |
| **S10c** | ComfyUI videos + animation + `rig_record` (22 `.py`) → `pipeline/src/assets/{videos,animation,sprites}/` | After S10b; GPU & `art-lab` idle | 22 `.py` | 19 tests + `mocap_fixture.py` |
| **S10d** | ComfyUI 273 data/lock files → `pipeline/data/comfyui/` + fold `ruff.toml`/`mypy.ini`/`pyrightconfig.json` into `pipeline/pyproject.toml` | After S10c; owner data cutover OK | 273 data + 3 cfg | 0 (update paths via `_paths.py`) |

**Exact partition of `game/test/tools/` (`72` `.py` + `7` fixtures = `79` tracked files):**
- Moving across S7 (1) + S9 (11) + S10a (4) + S10b (10) + S10c (20) = **`46` `.py` files + `fixtures/rig_rest/`**.
- Staying in `game/test/tools/` = **`26` game-only `.py` files** (`test_analyze_hook001`, `test_audit_string_keys`, `test_card_check`, `test_card_impact`, `test_card_new`, `test_check_card_strings`, `test_check_decisions`, `test_check_game_jsonl`, `test_check_glossary`, `test_check_manifest_ids`, `test_check_telemetry`, `test_check_tr_keys`, `test_ci_bare_path`, `test_ci_parity`, `test_ci_tool_allowlist`, `test_cross_machine_replay`, `test_diff_balance`, `test_diff_pick_skip`, `test_playtest_bundle`, `test_policy_prefix_cmp`, `test_pseudo_loc`, `test_replay_check`, `test_rules_fuzz`, `test_run_exp002`, `test_sanitizer_baseline`, `test_translator_brief`).

### Shared Path Anchor (`pipeline/src/assets/_paths.py`, introduced in S9)

Introduce a single zero-dependency constants module at `pipeline/src/assets/_paths.py` in **S9** so neither S9 nor S10a–d ever hardcodes fragile `parents[N]` arithmetic again:

```python
"""Canonical repository paths shared by pipeline.src.assets modules."""
from pathlib import Path

REPO_ROOT: Path = Path(__file__).resolve().parents[3]  # pipeline/src/assets/_paths.py -> repo root
GAME_DIR: Path = REPO_ROOT / "game"
MANIFEST_PATH: Path = GAME_DIR / "data" / "assets" / "manifest.json"
REGISTER_PATH: Path = GAME_DIR / "art" / "ai-register.csv"
CONCEPTS_DIR: Path = GAME_DIR / "art" / "concepts"
ART_UI_DIR: Path = GAME_DIR / "art" / "ui"
RENDERS_ROOT: Path = REPO_ROOT / "temp" / "renders"
CLIPS_ROOT: Path = RENDERS_ROOT / "clips"
RIGS_ROOT: Path = RENDERS_ROOT / "rigs"

# Points to game/tools/art/comfyui during S9 and S10a-c; flipped in ONE line to
# REPO_ROOT / "pipeline" / "data" / "comfyui" in S10d.
COMFY_DATA_DIR: Path = GAME_DIR / "tools" / "art" / "comfyui"
PROVENANCE_PATH: Path = COMFY_DATA_DIR / "provenance.jsonl"
```

---

## 1. Step S7 — `game/tools/art/lora_training/` → `pipeline/src/train/lora/`

**Unblock precondition:** Claude releases GPU 0 (Charlotte arm A/B `#146` + `#165` eval finished).

### 1.1 File Move Map (`git mv`, 9 files + 1 test)

*(Updated from `move-map.md` to include the 4 `#146`/`#165` files added since `6380a028`: `charlotte_ab.py`, `eval_harness.py`, `eval_weights_manifest.json`, `fetch_eval_weights.sh`, and `test_eval_harness.py`.)*

| Current Path | Target Path | Internal Path / Import Changes |
| --- | --- | --- |
| `game/tools/art/lora_training/train_lora.sh` | `pipeline/src/train/lora/train_lora.sh` | **Depth check:** `HERE/../../../..` is 4 levels up at BOTH old (`game/tools/art/lora_training`) and new (`pipeline/src/train/lora`) paths — `REPO_ROOT` resolves identically! Update Usage docstring line 12 (`bash pipeline/src/train/lora/train_lora.sh`). Leave `vendor/sd-scripts` and `pipeline/configs/models.yaml` untouched. |
| `game/tools/art/lora_training/sd_scripts.lock.json` | `pipeline/src/train/lora/sd_scripts.lock.json` | None (`train_lora.sh` reads `$HERE/sd_scripts.lock.json`). |
| `game/tools/art/lora_training/charlotte_ab.py` | `pipeline/src/train/lora/charlotte_ab.py` | Zero local imports, zero `parents[N]`. Update Usage docstring line 21 (`python3 pipeline/src/train/lora/charlotte_ab.py`). |
| `game/tools/art/lora_training/eval_harness.py` | `pipeline/src/train/lora/eval_harness.py` | Zero local imports, zero `parents[N]`. |
| `game/tools/art/lora_training/eval_weights_manifest.json` | `pipeline/src/train/lora/eval_weights_manifest.json` | None (`fetch_eval_weights.sh` reads `$HERE/eval_weights_manifest.json`). |
| `game/tools/art/lora_training/fetch_eval_weights.sh` | `pipeline/src/train/lora/fetch_eval_weights.sh` | Uses `$HERE/eval_weights_manifest.json` (relocation-safe; zero edits). |
| `game/tools/art/lora_training/train/__init__.py` | `pipeline/src/train/lora/train/__init__.py` | Relative imports `.metrics`, `.run_record` stay valid! Add empty `pipeline/src/train/lora/__init__.py`. |
| `game/tools/art/lora_training/train/metrics.py` | `pipeline/src/train/lora/train/metrics.py` | Zero local imports. |
| `game/tools/art/lora_training/train/run_record.py` | `pipeline/src/train/lora/train/run_record.py` | Zero local imports. |
| `game/test/tools/test_eval_harness.py` | `pipeline/test/train/test_eval_harness.py` (or `pipeline/test/test_eval_harness.py`) | Drop `sys.path.insert` (`L12-13`), change `import eval_harness as eh` → `from pipeline.src.train.lora import eval_harness as eh`, and update any `fetch_eval_weights.sh` / `eval_weights_manifest.json` path literals at `L52,57` to `REPO / "pipeline/src/train/lora/..."`. |

### 1.2 External Callers & Configs to Update in the Same Commit (S7)

| File | Exact Lines | Required Update |
| --- | --- | --- |
| `pipeline/src/train/runner.py` | `L40` | `SCRIPT_RELATIVE = Path("pipeline") / "src" / "train" / "lora" / "train_lora.sh"` |
| `control/src/desk/training_plan.py` | `L12, L35` | `repo_root() / "pipeline" / "src" / "train" / "lora"` and `"bash pipeline/src/train/lora/train_lora.sh"` |
| `control/src/desk/networks.py` | `L19` | `"bash pipeline/src/train/lora/train_lora.sh"` |
| `control/test/test_operations.py` | `L81` | Update expected `train_lora.sh` path assertion if hardcoded |
| `.gitignore` | `L27-28` | Update `game/tools/art/lora_training/{dataset,output}` ignores → `pipeline/src/train/lora/{dataset,output}` |
| `justfile` (`comfy-check`) | `L346-351` | Replace `../lora_training/train/{__init__,metrics,run_record}.py` → `../../../../pipeline/src/train/lora/train/{__init__,metrics,run_record}.py` (until S10d folds ruff into `pipeline/pyproject.toml`) |
| `.pre-commit-config.yaml` | `L75-76` | Move `tools/art/lora_training/train/.*\.py` out of `^game/(...)` or add `pipeline/src/train/lora/` hook |
| `.github/workflows/comfyui-sheets.yml` | `L48,52,53,57` | Update `../lora_training/train/*.py` relative paths |
| `game/tools/art/comfyui/mypy.ini` | `L35-36` | Update `../lora_training/train/*.py` → `../../../../pipeline/src/train/lora/train/*.py` |
| `game/tools/art/comfyui/pyrightconfig.json` | `L59-61` | Update `../lora_training/train/*.py` → `../../../../pipeline/src/train/lora/train/*.py` |
| Living docs | `generation/lora/README.md`, `generation/lora/dataset/README.md`, `generation/lora/dataset/charlotte-ab/{README,EVAL}.md`, `docs/design/art_pipeline_v0.md`, `docs/design/guides/image_gen/image_generation_and_hitl_art_pipeline_guide.md`, `docs/deck/scripts/art_b.py` | Update CLI command strings `game/tools/art/lora_training/` → `pipeline/src/train/lora/` |

### 1.3 Verification Gate (S7)

```bash
bash -n pipeline/src/train/lora/train_lora.sh pipeline/src/train/lora/fetch_eval_weights.sh
bash pipeline/src/train/lora/train_lora.sh --gpus 1 --dry-run   # GPU-free dry run
python3 -m unittest pipeline/test/test_eval_harness.py -v
just art-test
env -u CI python3 -m unittest pipeline.test.test_banned_tags
rg -n "lora_training" control/ pipeline/ justfile .github/ .pre-commit-config.yaml  # expect 0
```

---

## 2. Step S9 — Non-ComfyUI `game/tools/art/` → `pipeline/src/assets/`

**Unblock precondition:** Claude releases `#155` (`arm_skin_warp`). Also introduces `pipeline/src/assets/_paths.py` (see §0).

### 2.1 File Move Map (`git mv`, 18 source files)

*(Depth delta alert: `game/tools/art/*.py` is 3 dirs below repo root; `pipeline/src/assets/<subpkg>/*.py` is **4 dirs** below repo root; `game/tools/art/{blender,opentoonz}/*.py` is 4 dirs → `pipeline/src/assets/animation/{blender,opentoonz}/*.py` is **5 dirs** below repo root. All `parents[N]` lookups are replaced by `pipeline.src.assets._paths`.)*

| Subpackage | Current Path | Target Path | Imports & Path Fixes Required |
| --- | --- | --- | --- |
| `_paths` | *(new)* | `pipeline/src/assets/_paths.py` | Defines `REPO_ROOT`, `GAME_DIR`, `MANIFEST_PATH`, `ART_UI_DIR`, `CLIPS_ROOT`, `RIGS_ROOT`, `COMFY_DATA_DIR` (`= GAME_DIR / "tools/art/comfyui"` until S10d) |
| `animation/` | `game/tools/art/loop_seam.py` | `pipeline/src/assets/animation/loop_seam.py` | Zero local imports; update docstring CLI path |
| `animation/` | `game/tools/art/idle_loops.py` | `pipeline/src/assets/animation/idle_loops.py` | Imports `loop_seam` (→ `from . import loop_seam`) & `ogv_encode` (keep temporary `sys.path` to `_paths.COMFY_DATA_DIR` until S10c moves `ogv_encode` to `pipeline.src.assets.videos.ogv_encode`) |
| `animation/` | `game/tools/art/roster_montage.py` | `pipeline/src/assets/animation/roster_montage.py` | Zero local imports |
| `animation/` | `game/tools/art/arm_skin_warp.py` | `pipeline/src/assets/animation/arm_skin_warp.py` | Replace `COMFY_DIR = Path(__file__).parent / "comfyui"` (`L43`) with `_paths.COMFY_DATA_DIR` for `ogv_encode` import (removed in S10c) |
| `animation/` | `game/tools/art/arm_track_check.py` | `pipeline/src/assets/animation/arm_track_check.py` | Replace hardcoded `game/tools/art/comfyui/clips/motions/arm-tracks` with `_paths.COMFY_DATA_DIR / "clips/motions/arm-tracks"` |
| `animation/blender/` | `game/tools/art/blender/arm_track.py` | `pipeline/src/assets/animation/blender/arm_track.py` | Update `clips/motions/arm-tracks` via `_paths.COMFY_DATA_DIR` (note: run inside Blender Python, so add `REPO_ROOT` to `sys.path` if needed) |
| `animation/blender/` | `game/tools/art/blender/contact_strip.py` | `pipeline/src/assets/animation/blender/contact_strip.py` | Zero local imports |
| `animation/blender/` | `game/tools/art/blender/dagger_model.py` | `pipeline/src/assets/animation/blender/dagger_model.py` | Update docstring path |
| `animation/blender/` | `game/tools/art/blender/swing_compare.py` | `pipeline/src/assets/animation/blender/swing_compare.py` | **Depth fix (`L14, L39`):** replace `HERE.parents[2] / "art/..."` → `_paths.GAME_DIR / "art/..."` and `HERE.parents[0] / "comfyui/..."` → `_paths.COMFY_DATA_DIR / "clips/motions/measured_cut-locked.joints.json"`; change `import fx_over_idle as fx` → `from pipeline.src.assets.effects import fx_over_idle as fx` |
| `animation/blender/` | `game/tools/art/blender/swing_ref.py` | `pipeline/src/assets/animation/blender/swing_ref.py` | Update docstring path |
| `animation/opentoonz/` | `game/tools/art/opentoonz/gp_trial.py` | `pipeline/src/assets/animation/opentoonz/gp_trial.py` | Update docstring path |
| `animation/opentoonz/` | `game/tools/art/opentoonz/tcomposer_probe.py` | `pipeline/src/assets/animation/opentoonz/tcomposer_probe.py` | Zero local imports |
| `effects/` | `game/tools/art/fx_over_idle.py` | `pipeline/src/assets/effects/fx_over_idle.py` | Replace `COMFY_DIR = Path(__file__).parent / "comfyui"` (`L31`) with `_paths.COMFY_DATA_DIR` for `ogv_encode` & `clips/motions/measured_cut-locked.joints.json` |
| `effects/` | `game/tools/art/fx_over_idle_roster.py` | `pipeline/src/assets/effects/fx_over_idle_roster.py` | Replace `REPO_ROOT = parents[3]` (`L43`) with `_paths.REPO_ROOT`, `ART_DIR`/`COMFY_DIR` (`L34-35`) with `from . import fx_over_idle` + `_paths.COMFY_DATA_DIR` |
| `sprites/` | `game/tools/art/rig_cutout.py` | `pipeline/src/assets/sprites/rig_cutout.py` | Zero local imports |
| `sprites/` | `game/tools/art/rig_preview.py` | `pipeline/src/assets/sprites/rig_preview.py` | Replace `COMFY_DIR` (`L55`) with `_paths.COMFY_DATA_DIR` and all 4 `Path(__file__).resolve().parents[3]` (`L307, L384, L1468, L1480`) with `_paths.REPO_ROOT` / `_paths.RIGS_ROOT` |
| `icons/` | `game/tools/art/icon_sheet.py` | `pipeline/src/assets/icons/icon_sheet.py` | Replace `GAME_DIR = Path(__file__).resolve().parents[2]` (`L23`) with `_paths.GAME_DIR` (`_paths.ART_UI_DIR`) |
| `registry/` | `game/tools/art/assets_status.py` | `pipeline/src/assets/registry/assets_status.py` | Replace `MANIFEST = Path(__file__).resolve().parents[2] / "data/assets/manifest.json"` (`L15`) with `_paths.MANIFEST_PATH` |

Add `__init__.py` to `pipeline/src/assets/{animation,effects,sprites,icons,registry}/`.

### 2.2 Tests & Fixtures Moving in S9 (`10` tests + `1` helper + `4` fixture files)

Move to `pipeline/test/assets/` (updating `sys.path` to package imports `from pipeline.src.assets.<subpkg> import ...` and updating `parents[N]` to `REPO = Path(__file__).resolve().parents[3]`):

- `test_arm_skin_warp.py`, `test_arm_track.py`, `test_assets_status.py`, `test_fx_over_idle.py`, `test_fx_over_idle_roster.py`, `test_idle_loops.py`, `test_loop_seam.py`, `test_rig_cutout.py`, `test_rig_preview.py`, `test_roster_montage.py`, plus shared helper `_synthetic_clips.py`.
- `game/test/tools/fixtures/rig_rest/{left.png,right.png,still.png,parts.json}` → `pipeline/test/assets/fixtures/rig_rest/` (**`git rm` the 3 Godot `.png.import` sidecars** — they are unnecessary outside `game/`!).

### 2.3 External Callers & Configs to Update in S9

| File | Exact Lines | Required Update |
| --- | --- | --- |
| `justfile` | `L332` (`rig-preview`), `L399` (`--check-rest`), `L407` (`assets-status`), `L346-388` (`comfy-check`) | Point `rig_preview.py`, `assets_status.py`, `rig_cutout.py`, `loop_seam.py`, `roster_montage.py`, `idle_loops.py`, fixture path `pipeline/test/assets/fixtures/rig_rest/parts.json`, and the 10 moved test files to `pipeline/` |
| `.pre-commit-config.yaml` | `L76, L82, L88` | Update `tools/art/rig_preview.py` & `test/tools/test_rig_preview.py` regex paths |
| `.github/workflows/comfyui-sheets.yml` | `L53, L57` | Update `../rig_preview.py` & `../../../test/tools/test_rig_preview.py` |
| `game/tools/art/comfyui/mypy.ini` | `L9-10, L37` | Update `../rig_preview.py`, `../rig_cutout.py`, and their 2 tests |
| `game/tools/art/comfyui/pyrightconfig.json` | `L22-23, L62-63` | Same 4 paths |
| `game/tools/art/comfyui/rig_record.py` | `L4` (docstring) | Note `pipeline/src/assets/sprites/rig_preview.py` |
| `.agent/workflows/sprite-rig-2d.md` | `L11` | Update `rig_preview.py` path |
| Living docs | `docs/planning/{arm-skin-warp,arm-track,attack-fx-over-idle,fx-over-idle-roster,handmade-tools-trial-blender,handmade-tools-trial-opentoonz,idle-loop-seams,idle-roster-gate,measured-cut-rig-attack,roster-arm-warp,ui-icon-spec}.md`, `game/art/ui/relics/README.md` | Update CLI invocations |

### 2.4 Verification Gate (S9)

```bash
python3 -m unittest discover -s pipeline/test/assets -v
python3 pipeline/src/assets/registry/assets_status.py > /dev/null
python3 pipeline/src/assets/sprites/rig_preview.py --check-rest pipeline/test/assets/fixtures/rig_rest/parts.json --out temp/renders/rigs/check-rest
just comfy-check
env -u CI python3 -m unittest pipeline.test.test_banned_tags
```

---

## 3. Step S10 (S10a–S10d) — `game/tools/art/comfyui/` → `pipeline/src/assets/` + `pipeline/data/comfyui/`

**Unblock precondition:** GPU 0 idle, `art-lab` idle, and S9 landed (`_paths.py` already in place). Execute as **four independently green commits** (`S10a` → `S10b` → `S10c` → `S10d`) so each diff stays small and bisect-safe.

### 3.1 S10a — Registry & Icons (4 `.py` + 4 tests) + Cycle Break + CI/YAML Bug Fixes

| Current Path | Target Path | Imports & Path Fixes |
| --- | --- | --- |
| `game/tools/art/comfyui/asset_manifest.py` | `pipeline/src/assets/registry/asset_manifest.py` | Replace `parents[4]` (`L24-26`) with `_paths.REPO_ROOT`, `_paths.GAME_DIR`, `_paths.MANIFEST_PATH` |
| `game/tools/art/comfyui/asset_rows_check.py` | `pipeline/src/assets/registry/asset_rows_check.py` | Replace `parents[4]` (`L36-40`) with `_paths.{REPO_ROOT,GAME_DIR,MANIFEST_PATH,PROVENANCE_PATH,REGISTER_PATH}` |
| `game/tools/art/comfyui/icon_check.py` | `pipeline/src/assets/icons/icon_check.py` | Replace `parents[4]` (`L45-47`) with `_paths.{REPO_ROOT,GAME_DIR,MANIFEST_PATH}` |
| `game/tools/art/comfyui/verdict_export.py` | `pipeline/src/assets/registry/verdict_export.py` | **Break circular import with `rig_record.py`:** extract verdict-log reader (`load_verdicts`, `load_rig_verdicts`, `latest_per_ogv`) into a leaf helper `pipeline/src/assets/registry/_verdict_log.py` so BOTH `verdict_export.py` and `rig_record.py` import `_verdict_log` (eliminating `rig_record.py:390`'s lazy `import verdict_export` cycle!). Replace `parents[3]` (`L38-40`) with `_paths.{REPO_ROOT,CLIPS_ROOT,RIGS_ROOT}`. Temporarily import `rig_record`/`take_record` via `_paths.COMFY_DATA_DIR` until S10c moves them. |

- **Tests moving in S10a (`4`):** `test_asset_manifest.py`, `test_asset_rows_check.py`, `test_icon_check.py`, `test_verdict_export.py` → `pipeline/test/assets/`.
- **Pre-existing CI/YAML bugs to fix cleanly in S10a:**
  1. `.pre-commit-config.yaml:75–76`: remove the duplicate `files:` key on `comfy-ruff` (line 76 currently shadows line 75 and drops `rig_record.py` + `icon_check.py`!).
  2. `.github/workflows/comfyui-sheets.yml:52–53` & `83–91`: fix duplicate `run:` keys in YAML steps (combine `83–91` into a single `run: |` block; remove duplicate `run:` on line 52–53).
  3. `justfile:346–351`: deduplicate the three overlapping `ruff check` / `ruff format --check` invocations inside `comfy-check` into one clean pass.
- **External refs in S10a:** `.agent/workflows/svg-icon.md:29,31`, `.agent/workflows/sprite-rig-2d.md:26`, `justfile`, `comfyui-sheets.yml`, `mypy.ini`, `pyrightconfig.json`.

### 3.2 S10b — Images (10 `.py` + 10 tests + `control/` caller)

| Current Path | Target Path | Inter-Imports & Path Fixes |
| --- | --- | --- |
| `game/tools/art/comfyui/run_batch.py` | `pipeline/src/assets/images/run_batch.py` | Replace `GAME_DIR = TOOLS_DIR.parent.parent.parent` (`L35`) with `_paths.GAME_DIR` and `TOOLS_DIR` data paths (`workflows/`, `prompts/`, `models.lock.json`, `provenance.jsonl`) with `_paths.COMFY_DATA_DIR` |
| `game/tools/art/comfyui/frame_metrics.py` | `pipeline/src/assets/images/frame_metrics.py` | Leaf module (0 local imports) |
| `game/tools/art/comfyui/pose_maps.py` | `pipeline/src/assets/images/pose_maps.py` | Leaf module (0 local imports) |
| `game/tools/art/comfyui/contact_sheet.py` | `pipeline/src/assets/images/contact_sheet.py` | Leaf module (0 local imports; note sibling `hitl/contact_sheet.py` stays in `hitl/` — zero filename collision) |
| `game/tools/art/comfyui/skin_lock.py` | `pipeline/src/assets/images/skin_lock.py` | Leaf module (0 local imports) |
| `game/tools/art/comfyui/character_sheet.py` | `pipeline/src/assets/images/character_sheet.py` | `from . import frame_metrics, pose_maps, run_batch`; read `characters/` & `workflows/` from `_paths.COMFY_DATA_DIR` |
| `game/tools/art/comfyui/bg_pass.py` | `pipeline/src/assets/images/bg_pass.py` | `from . import run_batch`; replace `parents[4]` with `_paths.REPO_ROOT` |
| `game/tools/art/comfyui/sweep_batch.py` | `pipeline/src/assets/images/sweep_batch.py` | `from . import run_batch` |
| `game/tools/art/comfyui/sheet_status.py` | `pipeline/src/assets/images/sheet_status.py` | `from . import character_sheet`; use `_paths.{GAME_DIR,REPO_ROOT,CONCEPTS_DIR}` |
| `game/tools/art/comfyui/regress.py` | `pipeline/src/assets/images/regress.py` | `from . import character_sheet`; temporary import of `clip_sheet` from `_paths.COMFY_DATA_DIR` (becomes `from pipeline.src.assets.videos import clip_sheet` in S10c); replace `parents[3]` (`L35`) with `_paths.REPO_ROOT` |

- **Tests moving in S10b (`10`):** `test_character_lock_workflow.py`, `test_character_sheet.py`, `test_character_sheet_cli.py`, `test_character_sheet_schema.py`, `test_frame_metrics.py`, `test_regress.py`, `test_regress_skip_seeds.py`, `test_sheet_status.py`, `test_skin_lock.py`, `test_sweep_batch.py` → `pipeline/test/assets/`.
- **External callers in S10b (CRITICAL — verified via split-segment audit):**
  - `control/src/artlab/jobs.py:343`: `"python3 game/tools/art/comfyui/run_batch.py"` → `"python3 pipeline/src/assets/images/run_batch.py"`
  - `control/test/test_jobs.py:99`: update expected `batch_command` assertion
  - `justfile` (`comfy-check`), `.github/workflows/comfyui-sheets.yml`, `.pre-commit-config.yaml`, `mypy.ini`, `pyrightconfig.json`.

### 3.3 S10c — Videos, Animation & `rig_record` (22 `.py` + 19 tests + `mocap_fixture.py`)

**Protected-filter safety rule (AGENTS.md §1):** `clip_sheet.py:50`, `clip_run.py:221`, and `test_clip_sheet.py:21` import `from pipeline.src.filter import banned_tags`. **Preserve those exact imports untouched** and verify `env -u CI python3 -m unittest pipeline.test.test_banned_tags` (8/8) + `test_clip_sheet.py` pass with zero edits to `pipeline/src/filter/` or `pipeline/test/test_banned_tags.py`.

| Target Subpackage | Files Moving (`22` `.py`) | Imports & Path Fixes |
| --- | --- | --- |
| `pipeline/src/assets/videos/` (`18`) | `ogv_encode`, `clip_sheet`, `clip_run`, `clip_compare`, `clip_metrics`, `clip_arm_energy`, `clip_duplication`, `clip_duplication_mutation`, `clip_effect_travel`, `clip_ghost`, `clip_identity`, `clip_identity_mutation`, `clip_limb`, `clip_limb_mutation`, `clip_lessons`, `guide_checks`, `motion_sources`, `take_record` | Intra-video imports use relative `.module`; cross-pkg imports use `from pipeline.src.assets.images import frame_metrics`, `from pipeline.src.assets.registry import verdict_export`, `from pipeline.src.assets.sprites import rig_record`; **`clip_sheet.py` & `clip_run.py` keep `from pipeline.src.filter import banned_tags` unchanged**. Replace all `TOOLS.parents[3]` (`clip_run`, `clip_sheet`, `clip_lessons`, `guide_checks`, `motion_sources`) with `_paths.{REPO_ROOT,GAME_DIR,CLIPS_ROOT,RIGS_ROOT,COMFY_DATA_DIR}`. Also clean up the temporary S9/S10a/S10b `sys.path` shims in `arm_skin_warp.py`, `fx_over_idle.py`, `fx_over_idle_roster.py`, `idle_loops.py`, `rig_preview.py`, `verdict_export.py`, and `regress.py` so every file uses clean `pipeline.src.assets.*` imports! |
| `pipeline/src/assets/animation/` (`3`) | `pose_motion`, `pose_from_bvh`, `pose_guide_preview` | Relative imports `.pose_motion`, `.pose_from_bvh`; data paths via `_paths.COMFY_DATA_DIR` |
| `pipeline/src/assets/sprites/` (`1`) | `rig_record` | `from pipeline.src.assets.videos import clip_sheet`; `from pipeline.src.assets.registry import _verdict_log` (no cycle!); data paths via `_paths.{REPO_ROOT,RIGS_ROOT,COMFY_DATA_DIR}` |

- **Tests moving in S10c (`19` tests + `mocap_fixture.py`):** `test_clip_arm_energy.py`, `test_clip_compare.py`, `test_clip_duplication.py`, `test_clip_effect_travel.py`, `test_clip_ghost.py`, `test_clip_identity.py`, `test_clip_lessons.py`, `test_clip_limb.py`, `test_clip_metrics.py`, `test_clip_run.py`, `test_clip_sheet.py` (**imports `pipeline.src.filter.banned_tags`**), `test_guide_checks.py`, `test_motion_sources.py`, `test_ogv_encode.py`, `test_pose_from_bvh.py`, `test_pose_guide_preview.py`, `test_pose_motion.py`, `test_rig_record.py`, `test_take_record.py`, plus `mocap_fixture.py` → `pipeline/test/assets/`.
- **External refs in S10c:** `justfile` (`clip-fun`, `clip-fun-slash`, `comfy-check`), `.agent/skills/video-ogv/SKILL.md:8`, `.agent/workflows/{clip-take,sprite-rig-2d}.md`, `comfyui-sheets.yml`, `.pre-commit-config.yaml`, `mypy.ini`, `pyrightconfig.json`.

### 3.4 S10d — 273 ComfyUI Data/Lock Files → `pipeline/data/comfyui/` + Config Consolidation

**Breakdown of the 273 tracked data/lock files in `game/tools/art/comfyui/`:**
- `characters/` (`41`), `clips/` (`75`), `prompts/` (`135`), `rigs/` (`2`), `workflows/` (`17`), `models.lock.json` (`1`), `custom_nodes.lock.json` (`1`), `provenance.jsonl` (`1`) = **`273` files**.
- Plus `3` lint/type config files (`ruff.toml`, `mypy.ini`, `pyrightconfig.json`) folded into `pipeline/pyproject.toml` (and `pipeline/pyrightconfig.json` if pyright stays separate).

**Single-line code switch + external caller updates in S10d:**

| File | Exact Lines | Required Update |
| --- | --- | --- |
| `pipeline/src/assets/_paths.py` | `COMFY_DATA_DIR` | Change `GAME_DIR / "tools" / "art" / "comfyui"` → `REPO_ROOT / "pipeline" / "data" / "comfyui"` |
| `control/src/artlab/jobs.py` | `L55` | `repo_root() / "pipeline" / "data" / "comfyui" / "workflows"` |
| `control/src/desk/catalog.py` | `L14` | `repo_root() / "pipeline" / "data" / "comfyui"` |
| `control/src/desk/provenance_view.py` | `L14` | `repo_root() / "pipeline" / "data" / "comfyui" / "provenance.jsonl"` |
| `control/src/workflows/check.py` | `L16` | `repo_root() / "pipeline" / "data" / "comfyui"` |
| `pipeline/configs/models.yaml` | `L2` | Update lock path comment/ref to `pipeline/data/comfyui/models.lock.json` |
| `justfile` | `L309, L321, L402` | Update sweep JSON paths `game/tools/art/comfyui/clips/sweeps/...` → `pipeline/data/comfyui/clips/sweeps/...` |
| `.github/workflows/comfyui-sheets.yml` | `L12,19,47-91` | Update path triggers to `pipeline/src/assets/**`, `pipeline/data/comfyui/**`, `pipeline/test/assets/**`; run ruff/mypy/pyright from `pipeline/` |
| `.pre-commit-config.yaml` | `L66-88` | Point `comfy-ruff`/`comfy-mypy`/`comfy-pyright` at `pipeline/` |
| `docs/deck/scripts/kit.py` | `L61, L65` | Check/update `models.lock.json` / `comfyui` path refs |
| `game/art/ai-register.csv` | rows referencing `workflows/` | Audit provenance column: keep historical provenance strings OR note `pipeline/data/comfyui/` mapping (confirm with `asset_rows_check.py`) |
| Living docs & skills | `docs/ARCHITECTURE.md:71`, `docs/DEVELOPMENT.md:181`, `docs/design/art_pipeline_v0.md`, `docs/design/image_gen/comfyui-sheets.md`, `docs/design/guides/image_gen/*.md`, `.agent/workflows/*.md` | Update `game/tools/art/comfyui/` → `pipeline/data/comfyui/` or `pipeline/src/assets/...` |
| **`AGENTS.md` (OWNER-ONLY — DO NOT EDIT BY AGENT)** | `L55-57` | Historical closed-claim note lists `game/tools/art/comfyui/{character_sheet.py,run_batch.py,workflows/character_lock.v1.json}`; flag on bus for owner to update or leave as historical note |

### 3.5 Full Verification Gate After S10d

```bash
just pipeline-test
just comfy-check
just art-test
just stitch-harness
just stitch-v0 --json | head -n 5
python3 -m unittest discover -s game/test/tools
env -u CI python3 -m unittest pipeline.test.test_banned_tags
rg -n "game/tools/art/(comfyui|lora_training)" control/ pipeline/ justfile .github/ .pre-commit-config.yaml .agent/skills/ .agent/workflows/  # expect 0
```
