# Codebase Modularization — Survey & Move Map

**Status: proposal, guidelines not rules. No file moves until the owner approves.**

- **Author:** `gemini-2` · `Gemini-B (Fernandes's)` · **Date:** 2026-11-24
- **Branch:** `agent/cursor` (rebased onto `main` `6380a028`)
- **Brief:** `.agent/prompts/research/gemini-modularization.md` (Afonso's request `t385u`)
- **Validation:** Every path, import, config, CI, justfile, and doc reference below was verified with `rg` against `main` `6380a028`. Zero files have been moved. Protected filter files and `vendor/` are excluded from every move.

---

## 1. Current Layout

```text
Project-Rogue-Play/
├── game/                      # Godot 4.7.2 client + C++20 rules_core/rp_sim + 404 files in game/tools/ & 72 in game/tests/tools/
│   ├── src/cpp/               # Pure C++20 simulation (rules_core, rules_io, rp_sim, bridge)
│   ├── scenes/, scripts/, data/, art/, assets/, i18n/, themes/
│   ├── tests/                 # 28 Godot headless smokes, C++ native/, and 72 Python tests in tests/tools/ (46 art/pipeline + 26 game)
│   └── tools/                 # MIXED: 67 game tools (ci, i18n, assets, experiments, export, bench, playtest, telemetry, C++)
│                              #      + 337 art/pipeline/audio files (art/comfyui [312], art/*.py [11], blender [5], opentoonz [2], lora_training [5], audio [1], generate_placeholder_art.py [1])
├── pipeline/                  # Python asset/catalog/crawl/extract/stitch/eval/gpu/train package (pyproject.toml, configs/, src/, tests/)
│   ├── src/filter/            # PROTECTED: banned_tags.py + enrich_job.py (Kimi/Mistral owned)
│   └── tests/                 # PROTECTED: test_banned_tags.py (plus test_extract.py, test_stitch.py)
├── control/                   # Loopback stdlib HTTP control API, art desk, GitHub board CLI, pipeline job supervisor (pyproject.toml, src/, test/)
├── dashboard/                 # Tauri 2 + React 19 + TS art desk UI (package.json, src/, test/, tools/webkit_snapshot.py)
├── tools/                     # MIXED: 10 justfile submodules (tools/*/justfile), protected tools/ci/banned_tags_owners.py,
│                              #        launch-dashboard.sh, PLUS 3 standalone Python trees: stitch_harness/ (21), learned_judge/ (11), art/hitl/ (10)
├── generation/                # Local LLM presets/serve scripts, models-ledger.csv, eval/review.csv, lora/ dataset (49 files)
├── art/                       # OBSOLETE SHIM: 2 files (art/llm/README.md + symlink art/llm/presets.ini -> ../../generation/llm/presets.ini)
├── config/                    # PROTECTED: banned_tags.txt only
├── docs/                      # MkDocs portal (mkdocs.yml), design/planning docs, plus 3 sub-apps: website/ (Vite/React), dashboard/ (esbuild), deck/ (PPTX)
├── scripts/                   # 6 shell scripts: 1 active (agent-worktree.sh), 3 historical 2026-08-11 issue scripts, 2 unwired Godot/playtest utilities
├── git/                       # GitHub backlog sync & commit hooks (scripts/, hooks/, config/)
├── infra/                     # Optional backend scaffolding (Docker, K8s, Helm, Terraform, Ansible)
├── vendor/                    # Git submodules: sd-scripts, spire-codex (DO NOT MOVE)
├── generate_tiles.py          # ORPHANED root 28-line Pillow script writing non-existent game/assets/iso_tiles.png (0 refs)
└── justfile, pyproject.toml, package.json, .pre-commit-config.yaml, lychee.toml, AGENTS.md, STATUS.md
```

**Core structural problems identified:**
1. **`game/tools/` is 83% art/pipeline tooling (337 of 404 files)** — ComfyUI sheet/clip/metric runners, Blender/OpenToonz helpers, LoRA training scripts, and audio synthesis live inside `game/`, pulling 46 art tests into `game/tests/tools/` (which `godot-game.yml` runs on every game PR) and forcing `control/` and `pipeline/` to reach into `game/tools/art/`.
2. **`tools/` mixes task-runner justfiles with full Python packages** (`tools/stitch_harness/`, `tools/learned_judge/`, `tools/art/hitl/`), forcing `pipeline/` to splice `tools/stitch_harness/src` into `sys.path`.
3. **Config & pre-commit drift already bit `game/tools/art/comfyui/`:** `.pre-commit-config.yaml:75–76` has a duplicate `files:` key on `comfy-ruff` (line 76 silently drops `rig_record.py` and `icon_check.py`); `justfile:322–327` runs `ruff check` and `ruff format` three overlapping times; `.github/workflows/comfyui-sheets.yml:52–53,83–91` has duplicate `run:` keys.
4. **Root clutter & dead shims:** `art/llm/` is a 2-file symlink redirect; `generate_tiles.py` has 0 references; `scripts/` mixes active `agent-worktree.sh` with 3 one-off August-2026 GitHub scripts.

---

## 2. Target Layout (Proposal)

One top-level module per concern. Python packages own their own `pyproject.toml`, `src/`, `tests/` (see convention note below), and a `justfile` loaded via `mod` in root `justfile`:

```text
Project-Rogue-Play/
├── game/                      # PURE GAME ONLY: Godot 4.7.2 + C++20 rules_core/rp_sim + 67 game tools + 26 game tool tests
├── pipeline/                  # Asset generation, media processing, training, catalog, crawl, filter (pyproject.toml, configs/, data/, src/, tests/)
│   ├── src/
│   │   ├── assets/            # Split by asset kind:
│   │   │   ├── _paths.py      # Shared REPO_ROOT / GAME_DIR / DATA_DIR constants (eliminates fragile parents[N] drift)
│   │   │   ├── images/        # character_sheet, run_batch, bg_pass, contact_sheet, frame_metrics, pose_maps, regress, sheet_status, skin_lock, sweep_batch + hitl/
│   │   │   ├── videos/        # ogv_encode, clip_run, clip_sheet, clip_metrics, clip_compare, clip_arm_energy, clip_duplication*, clip_effect_travel, clip_ghost, clip_identity*, clip_limb*, clip_lessons, guide_checks, motion_sources, take_record, roster_montage
│   │   │   ├── animation/     # pose_motion, pose_from_bvh, pose_guide_preview, loop_seam, idle_loops, arm_skin_warp, arm_track_check, blender/, opentoonz/
│   │   │   ├── effects/       # fx_over_idle, fx_over_idle_roster
│   │   │   ├── sprites/       # rig_cutout, rig_preview, rig_record
│   │   │   ├── icons/         # icon_check, icon_sheet
│   │   │   ├── audio/         # gen_sfx
│   │   │   └── registry/      # asset_manifest, asset_rows_check, assets_status, verdict_export
│   │   ├── train/             # runner.py + lora/ (train_lora.sh, sd_scripts.lock.json, metrics.py, run_record.py)
│   │   ├── filter/            # PROTECTED — UNTOUCHED (banned_tags.py, enrich_job.py)
│   │   ├── catalog/, crawl/, datasets/, eval/, extract/, gpu/, stitch/, storage/
│   ├── data/comfyui/          # ComfyUI data/specs moved out of game/ (characters/, clips/, prompts/, rigs/, workflows/, provenance.jsonl, *.lock.json) — or kept under pipeline/configs/
│   └── tests/                 # PROTECTED test_banned_tags.py + test_extract.py + test_stitch.py + assets/ (46 migrated art/pipeline tests + fixtures/rig_rest/)
├── harness/                   # NEW standalone benchmark module (from tools/stitch_harness/): pyproject.toml, justfile, src/stitch_harness/, tests/ (or test/), examples/, frozen/
├── judge/                     # NEW standalone advisory judge module (from tools/learned_judge/): pyproject.toml, justfile, src/learned_judge/, tests/ (or test/)
├── generation/                # Local LLM serve scripts/presets, models-ledger.csv, eval/, lora/ dataset (keep top-level data/runtime dir, or fold into pipeline/ — owner choice)
├── control/                   # Loopback control API, art desk, board CLI, subprocess pipeline supervisor (stays; clean subprocess boundary to pipeline/)
├── dashboard/                 # Tauri + React UI (stays)
├── docs/                      # Docs + website/ + dashboard/ + deck/ (stays)
├── tools/                     # Thin justfile submodules (tools/*/justfile), launch-dashboard.sh, and PROTECTED tools/ci/banned_tags_owners.py
├── scripts/                   # Active repo ops only (agent-worktree.sh); one-offs archived in scripts/archive/
├── config/                    # PROTECTED banned_tags.txt (stays)
├── git/, infra/, vendor/      # Stay untouched
```

### Naming convention proposal: `tests/` vs `test/`
Today the repo is split:
- **`tests/`:** `pipeline/tests/` (**locked** — `pipeline/tests/test_banned_tags.py` is a Protected Filter File and `.pre-commit-config.yaml:60` runs `pipeline.tests.test_banned_tags`), `game/tests/`, `tools/stitch_harness/tests/`, `tools/learned_judge/tests/`.
- **`test/`:** `control/test/` (hardcoded in `control/pyproject.toml`, `control/validation/check_layout.py`, `tools/art/justfile`), `dashboard/test/`, `docs/website/test/`.

**Proposal (Option A, recommended):** Standardize **Python modules (`pipeline/`, `game/`, `harness/`, `judge/`) on `tests/`** because `pipeline/tests/` cannot be renamed without editing a protected filter file, and leave `control/test/`, `dashboard/test/`, and `docs/website/test/` untouched (avoiding churn in `check_layout.py` and JS workspaces).
**Alternative (Option B):** Use `test/` on brand-new standalone modules (`harness/test/`, `judge/test/`, matching Afonso's example in `t385u`) while keeping `pipeline/tests/` and `game/tests/` as `tests/`. Ask block included in §8.

### `control/src/pipeline/` vs `pipeline/src/` boundary (keep as bridge)
Verified via `rg`: `control/` has **zero direct Python imports** of `pipeline`. `control/src/pipeline/{broker,catalog_bridge,supervisor}.py` communicate strictly over subprocesses (`[python, "-m", "pipeline.src"]` with `cwd=repo_root() / "pipeline"`, preferring `ROGUE_PLAY_PIPELINE_PYTHON` → `pipeline/.venv/bin/python`). **Proposal:** Keep `control/src/pipeline/` in `control/` as the documented subprocess bridge.

---

## 3. Move Table (`rg`-Verified)

Every row lists verified references from `rg` across the worktree (`6380a028`). `AGENTS.md` refs are listed for the owner and **never edited by this agent**.

| Old Path | Proposed New Path | Reason | Imports / Internal Path Fixes | Justfile / Pre-commit / CI / Config Refs | Docs & `.agent/` Refs | Covering Tests | Risk |
|---|---|---|---|---|---|---|---|
| `art/llm/{presets.ini,README.md}` (2 files; `presets.ini` is a symlink to `generation/llm/presets.ini`) | **Delete** obsolete top-level `art/` shim | Eliminates 2-file redirect; `generation/llm/presets.ini` is canonical | None (`control/src/artlab/presets.py:28` already reads `generation/llm/presets.ini`) | None | `docs/deck/scripts/art_b.py:269` (slide caption text) | `control/test/test_generation.py:33–35` (update/remove symlink test) | **Low** |
| `generate_tiles.py` (root, 28L) | `scripts/archive/generate_tiles.py` (or delete — owner pick) | Orphaned pre-pivot isometric tile script; target `game/assets/iso_tiles.png` does not exist | None (0 refs repo-wide) | None | None | None | **Low** |
| `scripts/{apply_github_issue_updates_20260811,comment_github_progress_20260811,comment_s4_flatbuffers}.sh` (3 files) | `scripts/archive/*.sh` (or delete — owner pick) | Historical one-off 2026-08-11 GitHub issue scripts cluttering `scripts/` | `cd "$(dirname "$0")/.."` → `../..` if archived | `.github/workflows/docs.yml:8,15` (`scripts/**` trigger — narrow to `docs/website/scripts/**`) | None | None | **Low** |
| `scripts/install_godot_export_templates.sh`, `scripts/sync_playtest_session.sh` (2 files) | `game/tools/export/install_godot_export_templates.sh`, `game/tools/playtest/sync_playtest_session.sh` | Game export / playtest utilities belonging with `game/tools/{export,playtest}/` | `sync_playtest_session.sh:14` `ROOT` depth `..` → `../../..` | `.github/workflows/docs.yml:8,15` (see above) | None | None | **Low** |
| `scripts/agent-worktree.sh` (1 file) | **Keep** at `scripts/agent-worktree.sh` (or move to `tools/agent/agent-worktree.sh`) | Active worktree creator; uses `git rev-parse --git-common-dir` (location-independent) | None | `tools/agent/justfile:94` (if moved) | `STATUS.md:186`, `CHANGELOG.md:183` | None | **Low** |
| `tools/art/hitl/*.py` (10 files, 1,123L; verified 0 filter/screening code) | `pipeline/src/assets/images/hitl/*.py` (+ `__init__.py`) | Move scattered HITL image-gen scripts into `pipeline` image module | Sibling `sys.path.insert` in `contact_sheet.py:21`, `frame_norm.py:24`, `ground_check.py:15` stay valid or convert to package imports; update docstrings | Indirectly run via `godot-game.yml:44` & `comfyui-sheets.yml:68` through `test_hitl_art_tools.py` | `docs/design/guides/image_gen/image_generation_and_hitl_art_pipeline_guide.md` (14 path refs), `ai_game_asset_creation_guide.md:113,346`, `docs/planning/roadmap-proposals/gemini.md:40` | `game/tests/tools/test_hitl_art_tools.py` → move to `pipeline/tests/assets/test_hitl_art_tools.py` (update `HITL` path at L9–10) | **Low** |
| `tools/learned_judge/` (11 files, 1,731L) | `judge/` (`pyproject.toml`, `justfile`, `src/learned_judge/`, `tests/` or `test/`) — *alt: `pipeline/src/judge/`* | Promotes standalone advisory judge out of `tools/` with its own `justfile` mod | Zero external Python imports; update literal CLI hint strings in `report.py:75,111` & `README.md` | Add `mod judge 'judge/justfile'` + `just judge-test` in `justfile`; optional CI trigger | `STATUS.md`, `docs/planning/learned-judge-stage0-1-report.md:49,85`, `stitcher-v0-benchmark.md:72` | `judge/tests/test_learned_judge.py` (7 tests) | **Low** |
| `tools/stitch_harness/` (21 files, 2,892L) | `harness/` (`pyproject.toml`, `justfile`, `src/stitch_harness/`, `tests/` or `test/`, `examples/`, `frozen/`) | Owner's explicit example (`t385u`); decouples benchmark harness from `tools/` | **3 hard-coded `sys.path` updates:** `pipeline/src/extract/runner.py:418`, `pipeline/tests/test_extract.py:14`, `pipeline/tests/test_stitch.py:18`; docstrings in `pipeline/src/{extract,stitch}/` | `.github/workflows/stitch-harness.yml:8,13,32,33,37`, `tools/test/justfile:34–37`, `justfile:136–137,279` (`stitch-v0`), add `mod harness` | `STATUS.md`, `stitcher-v0-benchmark.md` (9), `stitch-harness-{gates,generator}-review.md`, `harness/README.md` | `harness/tests/test_harness.py` (25 tests), `pipeline/tests/{test_extract,test_stitch}.py` | **Medium** *(DEFER until Mistral releases `#143`)* |
| `game/tools/audio/gen_sfx.py` (1 file) | `pipeline/src/assets/audio/gen_sfx.py` | Procedural SFX generator is an asset pipeline tool, not game runtime | Update `OUT = REPO_ROOT / "game/assets/audio/sfx"` (currently `parents[2]`/`parents[3]`) | None | `.agent/skills/ffmpeg-audio/SKILL.md:44` | Verified by `game/tests/audio_smoke.gd` | **Low** *(DEFER until Kimi releases `#152/#153`)* |
| `game/tools/art/lora_training/` (`train_lora.sh`, `sd_scripts.lock.json`, `train/{__init__,metrics,run_record}.py` — 5 files) | `pipeline/src/train/lora/` (keeping `vendor/sd-scripts` untouched) | Unifies LoRA training wrapper with `pipeline/src/train/runner.py` | `train_lora.sh` `REPO_ROOT` (`$HERE/../../../..` stays 4 levels up — verify!), `train/__init__.py` docstring; `pipeline/src/train/runner.py:40`; **`control/src/desk/{training_plan.py:12,35, networks.py:19}`** | `justfile:322–327` (`comfy-check`), `.pre-commit-config.yaml:75–76`, `.github/workflows/comfyui-sheets.yml`, `mypy.ini`, `pyrightconfig.json` | `docs/planning/research/model-adaptation/*` | `control/test/test_operations.py:81`, `just comfy-check` | **Medium** *(DEFER until Kimi releases `#145/#146` & Claude GPU lock)* |
| `generation/` (`eval/`, `llm/`, `lora/`, `models-ledger.csv`, `README.md` — 49 files) | **Option A:** Keep top-level `generation/` as clean runtime/data home; **Option B:** Move to `pipeline/data/generation/` | Clarifies whether non-Python local LLM/LoRA datasets belong in `pipeline/` or stay top-level | If moved: `control/src/artlab/presets.py:28`, `control/src/desk/scope.py:11`, `generation/llm/serve-*.sh:11–12`, `generation/lora/output/dataset_config.toml:12` | None | `generation/README.md`, `docs/design/art_pipeline_v0.md:125–130`, `pipeline/src/eval/run.py:470` | `control/test/test_generation.py:27–28` | **Medium** *(DEFER until Kimi `#145/#146`)* |
| `game/tools/art/{loop_seam,idle_loops,roster_montage,arm_skin_warp,arm_track_check}.py` (5 files) + `blender/` (5) + `opentoonz/` (2) | `pipeline/src/assets/animation/` (with `blender/`, `opentoonz/` subdirs) | Separates 2D/3D animation & loop tooling from `game/` | Imports `ogv_encode` (`arm_skin_warp`, `idle_loops`), `loop_seam` (`idle_loops`), `fx_over_idle` (`blender/swing_compare.py`); path refs to `clips/motions/` (`blender/{arm_track,swing_compare,swing_ref}`), `game/art/concepts/`, `game/assets/clips/` | `justfile:326–327,348,363–364`, `.github/workflows/comfyui-sheets.yml` | `docs/planning/{arm-skin-warp,handmade-tools-trial-*,idle-loops}.md`, `.agent/skills/{blender,opentoonz}/SKILL.md` | 5 tests + `_synthetic_clips.py` → `pipeline/tests/assets/` (`test_{loop_seam,idle_loops,roster_montage,arm_skin_warp,arm_track}.py`) | **Medium** *(DEFER until Claude releases `#155`)* |
| `game/tools/art/{fx_over_idle,fx_over_idle_roster}.py` (2 files) | `pipeline/src/assets/effects/` | Separates attack FX & warp compositors from `game/` | Imports `ogv_encode`, `fx_over_idle`; path refs to `clips/motions/*-locked.joints.json`, `game/art/concepts/cards/`, `temp/renders/clips/` | `justfile` / `comfyui-sheets.yml` if added | `docs/planning/{attack-fx-over-idle,fx-over-idle-roster,roster-arm-warp}.md` | 2 tests → `pipeline/tests/assets/test_fx_over_idle*.py` | **Medium** *(DEFER until `#155` & `comfyui` data decision)* |
| `game/tools/art/{rig_cutout,rig_preview}.py` (2 files) | `pipeline/src/assets/sprites/` | Separates 2D sprite/rig cutout & preview tooling from `game/` | `rig_preview.py` imports `ogv_encode` and computes `repo = parents[3]` at L307,384,1468,1480 | `justfile:308,322–327,360,375`, `.pre-commit-config.yaml:76,82,88`, `comfyui-sheets.yml`, `mypy.ini`, `pyrightconfig.json` | `.agent/workflows/sprite-rig-2d.md:11` | `test_{rig_cutout,rig_preview}.py` + `fixtures/rig_rest/` (7 files) → `pipeline/tests/assets/` | **Medium** |
| `game/tools/art/{icon_sheet,assets_status}.py` + `game/tools/art/comfyui/{icon_check,asset_manifest,asset_rows_check,verdict_export}.py` (6 files) | `pipeline/src/assets/icons/{icon_check,icon_sheet}.py` and `pipeline/src/assets/registry/{asset_manifest,asset_rows_check,assets_status,verdict_export}.py` | Separates icon QA and manifest/provenance/verdict registry from ComfyUI batch runners | `asset_rows_check.py` reads `provenance.jsonl` & `game/art/ai-register.csv`; **break circular import `verdict_export` ↔ `rig_record`**; replace `parents[4]`/`parents[3]` with `_paths.REPO_ROOT` | `justfile:322–329,344,354–356,362,367–369,383`, `.pre-commit-config.yaml:75–88`, `comfyui-sheets.yml:75–91`, `mypy.ini`, `pyrightconfig.json` | `.agent/workflows/svg-icon.md:29,31`, `.agent/workflows/sprite-rig-2d.md:26`, `docs/planning/ui-icon-spec.md` | 5 tests → `pipeline/tests/assets/test_{icon_check,asset_manifest,asset_rows_check,assets_status,verdict_export}.py` | **High** *(mutual import cycle + pre-commit/CI/data refs)* |
| `game/tools/art/comfyui/{run_batch,character_sheet,pose_maps,bg_pass,contact_sheet,sweep_batch,regress,sheet_status,skin_lock,frame_metrics}.py` (10 files) | `pipeline/src/assets/images/` | Groups ComfyUI stills/character-sheet generation & image metrics | Inter-imports (`character_sheet` → `run_batch`, `pose_maps`, `frame_metrics`; `bg_pass`/`sweep_batch` → `run_batch`; `sheet_status` → `character_sheet`; `regress` → `character_sheet`, `clip_sheet`); **`control/src/artlab/jobs.py:343` (`run_batch.py`)**, **`control/src/workflows/check.py:16`**, **`control/src/desk/catalog.py:14`** | `justfile:322–332,335,342–343,365–366,376–377`, `.pre-commit-config.yaml:74–88`, `comfyui-sheets.yml`, `mypy.ini`, `pyrightconfig.json`, `ruff.toml` | `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT.md`, `docs/design/image_gen/*`, `docs/design/art_pipeline_v0.md`; **`AGENTS.md:55–59` (owner-only note)** | 11 tests → `pipeline/tests/assets/test_{character_sheet*,character_lock_workflow,frame_metrics,regress*,sheet_status,skin_lock,sweep_batch}.py` + `control/test/test_jobs.py:99` | **High** *(6 `control/` refs + active GPU/art-lab usage)* |
| `game/tools/art/comfyui/{ogv_encode,clip_sheet,clip_run,clip_compare,clip_metrics,clip_arm_energy,clip_duplication*,clip_effect_travel,clip_ghost,clip_identity*,clip_limb*,clip_lessons,guide_checks,motion_sources,take_record,pose_motion,pose_from_bvh,pose_guide_preview,rig_record}.py` (22 files) | `pipeline/src/assets/videos/` (18 clip/ogv/metric files) + `pipeline/src/assets/animation/` (`pose_motion`, `pose_from_bvh`, `pose_guide_preview`) + `pipeline/src/assets/sprites/` (`rig_record`) | Groups Wan/clip video generation, encoding, metrics, and motion guides | **SAFETY:** `clip_sheet.py:50` & `clip_run.py:221` import `pipeline.src.filter.banned_tags` (keep untouched!). Shared `ogv_encode` leaf; break `rig_record` ↔ `verdict_export` cycle; `clip_lessons.py` header emits own path | `justfile:285–300,322–364,370–379`, `.pre-commit-config.yaml:74–88`, `comfyui-sheets.yml`, `mypy.ini`, `pyrightconfig.json` | `.agent/skills/video-ogv/SKILL.md:8`, `.agent/workflows/{clip-take,sprite-rig-2d}.md`, `docs/planning/{clip-lessons,metric-m*}.md` | 21 tests + `mocap_fixture.py` → `pipeline/tests/assets/` (incl. **`test_clip_sheet.py`** which imports `banned_tags`!) | **High** *(filter callers + `art-lab` runs + 21 tests)* |
| `game/tools/art/comfyui/{characters,clips,prompts,rigs,workflows}/` + `{provenance.jsonl,models.lock.json,custom_nodes.lock.json}` (273 data/lock files) + `{ruff.toml,mypy.ini,pyrightconfig.json}` (3 configs) | **Option A:** `pipeline/data/comfyui/` (data/locks) + fold ruff/mypy/pyright into `pipeline/pyproject.toml`; **Option B:** Keep data in `game/tools/art/comfyui/` during code split, move in dedicated Step 10d | Separates 273 non-Python data/lock/workflow JSONs from Python source while consolidating lint/type configs | All data paths routed through `pipeline/src/assets/_paths.py`; **`control/src/{artlab/jobs.py:55, desk/provenance_view.py:14, desk/catalog.py:14, workflows/check.py:16}`**; `pipeline/configs/models.yaml:2` | `justfile:285,297,321–329,379`, `.pre-commit-config.yaml:74–88`, `comfyui-sheets.yml:12,19,47–64,80` | `docs/ARCHITECTURE.md:71`, `docs/DEVELOPMENT.md:181`, `.agent/workflows/{clip-take,sprite-rig-2d}.md`, **`AGENTS.md:57` (owner-only)** | `test_{asset_rows_check,clip_run,clip_sheet,motion_sources,rig_record,take_record,verdict_export}.py` | **High** *(broadest surface area; move only with `_paths.py`)* |
| `game/tools/generate_placeholder_art.py` (1 file) | **Keep** in `game/tools/` (or move to `pipeline/src/assets/images/`) | Standalone Godot placeholder generator (`GAME_DIR = parent.parent`); zero external callers | Update `GAME_DIR` if moved | None | None | None | **Low** |
| `game/scripts/playtest_smoke.gd` (1 file) | **Keep** (or move to `game/tests/playtest_smoke.gd` — clear minor win) | Minor misplaced GDScript smoke test sitting in `game/scripts/` instead of `game/tests/` | Check `res://scripts/playtest_smoke.gd` refs before moving | Check CI/justfile (not wired in `godot-game.yml`) | Check playtest docs | None | **Low** |
| `pipeline/src/enrich/__init__.py` (4-line stub) | **Keep** (or delete after confirming 0 callers) | Empty 4-line note pointing to `pipeline.src.filter.enrich_job` | Verify `rg "pipeline\.src\.enrich"` = 0 code callers | None | None | None | **Low** |

### Areas Evaluated & Proposed to **STAY IN PLACE**
- **`game/`** (C++20 `src/cpp/`, Godot `scenes/`, `scripts/`, `data/`, `art/`, `assets/`, `i18n/`, `themes/`, `tests/*.gd`, `tests/native/`, **67 game-only tools** under `game/tools/{assets,bench,ci,experiments,export,i18n,playtest,telemetry}` + C++ validators, and **26 game-only tests** in `game/tests/tools/`).
- **`control/`** (including `control/src/pipeline/` subprocess bridge) & **`dashboard/`** (keep `dashboard/tools/webkit_snapshot.py` inside `dashboard/`).
- **`docs/{website,dashboard,deck}`**, **`git/`**, **`infra/`**, **`tools/*/justfile`** (task-runner submodules; add new `mod` entries for `harness` and `judge`), **`tools/art/launch-dashboard.sh`** (stays with `tools/art/justfile`).

---

## 4. Proposed Step Order (Small, Independently Green Steps)

Every step is a single atomic, path-scoped commit that leaves all test suites green. Steps 1–4 have **zero active agent claims** and can run immediately once approved. Steps 5–10 are sequenced behind active Round 2 claims.

| Step | Scope | Ready Now or Deferred? | Verification Gate Before Commit |
|---|---|---|---|
| **S1** | Remove obsolete `art/llm/` symlink shim; update `control/test/test_generation.py` & `docs/deck/scripts/art_b.py` | **Ready now** | `just art-test`, `pre-commit run --all-files` |
| **S2** | Clean root `generate_tiles.py` & `scripts/` (archive 3 Aug-2026 one-offs; move `install_godot_export_templates.sh` & `sync_playtest_session.sh` into `game/tools/{export,playtest}/`; narrow `docs.yml` `scripts/**` trigger) | **Ready now** | `just build-docs`, `pre-commit run --all-files`, `bash -n` on moved scripts |
| **S3** | Move `tools/art/hitl/` (10 files) + `game/tests/tools/test_hitl_art_tools.py` → `pipeline/src/assets/images/hitl/` + `pipeline/tests/assets/` + update image-gen guides | **Ready now** | `just pipeline-test`, `python3 -m unittest discover -s game/tests/tools`, `just build-docs` |
| **S4** | Promote `tools/learned_judge/` → `judge/` (or `pipeline/src/judge/`) with `mod judge` + `just judge-test` | **Ready now** | `just judge-test`, `pre-commit run --all-files` |
| **S5** | Promote `tools/stitch_harness/` → `harness/` with `mod harness`; update `pipeline/src/extract/runner.py:418`, `pipeline/tests/{test_extract,test_stitch}.py`, `tools/test/justfile`, `justfile`, `.github/workflows/stitch-harness.yml` | **Defer until Mistral releases `#143`/`#149`** | `just stitch-harness`, `just stitch-v0`, `just pipeline-test` |
| **S6** | Move `game/tools/audio/gen_sfx.py` → `pipeline/src/assets/audio/gen_sfx.py` + `.agent/skills/ffmpeg-audio/SKILL.md` | **Defer until Kimi releases `#152`/`#153`** | `python3 pipeline/src/assets/audio/gen_sfx.py` parity + Godot `audio_smoke.gd` |
| **S7** | Move `game/tools/art/lora_training/` → `pipeline/src/train/lora/` + update `pipeline/src/train/runner.py:40`, `control/src/desk/{training_plan,networks}.py`, `justfile`, `.pre-commit-config.yaml`, `comfyui-sheets.yml` | **Defer until Kimi releases `#145`/`#146` & Claude GPU lock** | `just art-test`, `just comfy-check`, `just pipeline-test` |
| **S8** | `generation/` consolidation (only if owner selects Option B; default proposal is keep top-level `generation/`) | **Defer until Kimi releases `#145`/`#146`** | `just art-test`, `just pipeline-test` |
| **S9** | Introduce `pipeline/src/assets/_paths.py`; move non-ComfyUI `game/tools/art/*.py` + `blender/` + `opentoonz/` + 10 tests + `fixtures/rig_rest/` → `pipeline/src/assets/{animation,effects,sprites,icons,registry}/` + `pipeline/tests/assets/` | **Defer until Claude releases `#155` (`arm-skin-warp`)** | `just comfy-check`, `just pipeline-test`, `python3 -m unittest discover -s game/tests/tools` |
| **S10a** | Move `game/tools/art/comfyui/` **registry + icons** (`icon_check`, `asset_manifest`, `asset_rows_check`, `verdict_export` + break `rig_record` cycle) & 4 tests; fix duplicate `files:` in `.pre-commit-config.yaml` and duplicate `ruff`/`run:` blocks | **Defer until Claude GPU lock / `art-lab` pause** | `just comfy-check`, `just art-test`, `just pipeline-test`, `pre-commit run --all-files` |
| **S10b** | Move `game/tools/art/comfyui/` **images** (10 scripts + 11 tests) → `pipeline/src/assets/images/`; update `control/src/artlab/jobs.py:343`, `control/test/test_jobs.py:99` | **After S10a; GPU idle** | `just comfy-check`, `just art-test`, `just pipeline-test` |
| **S10c** | Move `game/tools/art/comfyui/` **videos + animation + `rig_record`** (22 scripts + 21 tests + `mocap_fixture.py`) → `pipeline/src/assets/{videos,animation,sprites}/`; verify `clip_sheet`/`clip_run`/`test_clip_sheet` keep calling untouched `pipeline.src.filter.banned_tags` | **After S10b; GPU idle** | `just comfy-check`, `just pipeline-test`, `env -u CI python3 -m unittest pipeline/tests/test_banned_tags.py` |
| **S10d** | Move 273 ComfyUI data/lock files (`characters/`, `clips/`, `prompts/`, `rigs/`, `workflows/`, `provenance.jsonl`, `*.lock.json`) → `pipeline/data/comfyui/` (updating `_paths.py`, `control/src/{workflows/check,desk/catalog,desk/provenance_view,artlab/jobs}.py`) + fold `ruff.toml`/`mypy.ini`/`pyrightconfig.json` into `pipeline/pyproject.toml` | **After S10c; owner-approved data cutover** | Full gate: `just pipeline-test`, `just art-test`, `just comfy-check`, `dashboard` test/lint/build, `just lint-check`, `pre-commit run --all-files`, `just check` |

---

## 5. Do-Not-Move List & Currently Claimed Paths

### Permanent Do-Not-Move / Do-Not-Edit List (Rules)
1. **Protected filter files (`AGENTS.md` §1, Kimi & Mistral owned — NEVER touch, edit, move, or reformat):**
   - `config/banned_tags.txt` (and `config/` directory stays at repo root — asserted by `test_banned_tags.py:125–128`)
   - `pipeline/src/filter/` (`__init__.py`, `banned_tags.py`, `enrich_job.py`)
   - `pipeline/tests/test_banned_tags.py` (locks `pipeline/tests/` plural directory name)
   - `tools/ci/banned_tags_owners.py` (and its entries in `.pre-commit-config.yaml:50–63` and `.github/CODEOWNERS:8–11`)
2. **Other tag/caption/dataset screening code (stay untouched in `pipeline/src/`):**
   - `pipeline/src/crawl/{job,query,adapters/base}.py`, `pipeline/src/datasets/import_folder.py`, `pipeline/src/catalog/{broker,db}.py`, `pipeline/src/__main__.py`
   - Callers `clip_sheet.py`, `clip_run.py`, and `test_clip_sheet.py` may move in Step S10c **only** by preserving `from pipeline.src.filter import banned_tags` with zero edits to `pipeline/src/filter/`.
3. **Submodules & root governance:**
   - `vendor/sd-scripts`, `vendor/spire-codex`, `.gitmodules`
   - `AGENTS.md` (owner edits any historical path notes in §3 lines 55–59 after Step S10; this agent will list them, never edit `AGENTS.md`).

### Currently Claimed / Active Round 2 Work (Defer Overlapping Steps)
| Agent | Active Scope (`AGENT_BUS.md` 2026-11-24) | Blocked Steps |
|---|---|---|
| **Kimi** (`agent/kimi`) | `#145` spike prep (`train_lora.sh`, `generation/lora/dataset/README.md`, `import_folder.py`), `#146` Charlotte A/B dry run, `#152` Ardour trial, `#153` Kokoro/Piper VO | **S6, S7, S8** |
| **Mistral** (`agent/mistral`) | `#143` Stitcher v0 vs harness gates, smoke/harness CI & `justfile` wiring, `#149` playtest build/launch | **S5** (and coordinate `justfile`/CI edits) |
| **Claude** (main / GPU lock) | Background `#155` `arm-skin-warp`/`skin4`, GPU lock (`#146` pending go), `meta-economy` research | **S7, S9, S10a–d** |
| **Codex** (`agent/art-lab`) | Scarlett hand passes & `art-lab` ComfyUI cache runs | **S10a–d** (announce on bus before moving ComfyUI paths) |
| **Gemini-1 / Gemini-3** | Read-only research (`spire-codex`, `romance`) | None |

---

## 6. Open Questions for the Owner (≤ 7)

1. **`tests/` vs `test/` for new modules:** Standardize new Python modules (`harness/`, `judge/`) on `tests/` (matching locked `pipeline/tests/` and `game/tests/`), or use `test/` (matching `control/test/` and your `harness/test` example)?
2. **One-sprint re-export shims:** When moving heavily invoked CLI scripts (`game/tools/art/comfyui/*.py`, `train_lora.sh`), should we leave thin 5-line forwarding shims at the old paths for one sprint so muscle memory and active `art-lab` runs don't break, or cut over cleanly in one commit per step?
3. **Home for `tools/learned_judge/`:** Promote to top-level `judge/` (peer to `harness/` and `pipeline/`) or nest inside `pipeline/src/judge/`?
4. **Home for `generation/` (49 files: local LLM presets/scripts, `models-ledger.csv`, LoRA dataset):** Keep top-level `generation/` as a clean runtime-config/data directory, or fold into `pipeline/data/generation/`?
5. **Home for ComfyUI's 273 data/lock files (`workflows/`, `prompts/`, `characters/`, `clips/`, `rigs/`, `provenance.jsonl`, `*.lock.json`):** Move them into `pipeline/data/comfyui/` (Step S10d) once scripts move, or keep them in `game/tools/art/comfyui/` longer while moving only `.py` code first?
6. **Orphan scripts (`generate_tiles.py` + 3 Aug-2026 issue scripts):** Archive under `scripts/archive/` or delete outright (preserved in git history)?
7. **Game-side Python tools (67 files in `game/tools/{assets,bench,ci,experiments,export,i18n,playtest,telemetry}` + 26 tests in `game/tests/tools/`):** Confirm keeping all game-specific validators/benchmarks/i18n/export tools inside `game/` (with `generate_placeholder_art.py` either kept in `game/tools/` or moved to `pipeline/src/assets/images/`).

---

## 7. Critique and Answers (Self-Review Pass)

Re-reading this map as a hostile reviewer and re-running `rg` across the repo caught 6 subtle hazards and forced 3 design upgrades:

1. **Missed `control/` split-path joins (`Path("game") / "tools" / ...`):** A naive `rg "game/tools"` misses Python `Path` segment joins! Re-checking with `rg "comfyui|lora_training|presets\.ini|models-ledger"` surfaced **6 live files + 2 tests in `control/`** (`artlab/jobs.py:55,343`, `workflows/check.py:16`, `desk/catalog.py:14`, `desk/provenance_view.py:14`, `desk/training_plan.py:12,35`, `desk/networks.py:19`, `test_jobs.py:99`, `test_operations.py:81`) plus `pipeline/src/train/runner.py:40`. All are now explicitly listed in §3 and tied to `just art-test` in S7/S10.
2. **Hidden `pipeline/` hard-coded `stitch_harness` paths:** Moving `tools/stitch_harness/` doesn't only touch CI and `justfile` — `pipeline/src/extract/runner.py:418`, `pipeline/tests/test_extract.py:14`, and `pipeline/tests/test_stitch.py:18` all splice `repo_root / "tools" / "stitch_harness" / "src"` into `sys.path`. Missing those would break `just pipeline-test` immediately. Now caught in S5.
3. **Why Step 10 was split into S10a / S10b / S10c / S10d:** Moving all 312 files of `game/tools/art/comfyui/` + 35 tests + 6 `control/` callers + 3 config files in one commit would be huge and risky. Splitting into **S10a (registry/icons + cycle break + pre-commit/CI YAML cleanup)**, **S10b (images + `run_batch` callers)**, **S10c (videos/animation/sprites + filter-caller checks)**, and **S10d (273 data/lock files + `pyproject.toml` config fold)** keeps every commit reviewable and bisect-safe.
4. **Mutual import cycle `rig_record.py` ↔ `verdict_export.py`:** Both scripts import each other today when sitting in the same flat folder. Splitting `verdict_export` (`registry/`) and `rig_record` (`sprites/`) without extracting shared verdict-log loading (`_verdicts.py` or passing log rows) would trigger an `ImportError` on circular package import. Explicitly handled in S10a.
5. **Pre-existing CI/pre-commit YAML bugs discovered during survey:**
   - `.pre-commit-config.yaml:75–76` defines `files:` twice under `comfy-ruff` (line 76 silently overrides line 75).
   - `justfile:322–327` duplicates `ruff check` and `ruff format` 3 times inside `comfy-check`.
   - `.github/workflows/comfyui-sheets.yml:52–53` and `83–91` define duplicate `run:` keys in YAML steps.
   - `.github/workflows/docs.yml:8,15` triggers on root `scripts/**` instead of `docs/website/scripts/**`.
   Fixing these during S2 and S10a (never silently, always noted in commit messages) removes real latent CI defects.
6. **Honest baseline risk on `art-lab` & running ComfyUI jobs:** Moving `game/tools/art/comfyui/` while another worktree (`agent/art-lab`) or Claude's GPU runs invoke `python3 game/tools/art/comfyui/clip_run.py` creates merge conflicts and broken shell commands. Deferring S9/S10 until Round 2 dev branches merge — and optionally leaving 1-sprint forwarding shims if the owner wants them (Q2) — eliminates disruption.

---

## 8. Owner Approval Board (`ask` Blocks)

Approve, edit, or reject cross-cutting conventions and each step independently below. Zero files move until you submit.

```ask
[
  {
    "id": "test_dir_name",
    "type": "single",
    "prompt": "Q1: Test directory name for new Python modules (harness/, judge/)?",
    "hint": "pipeline/tests/ cannot be renamed (protected test_banned_tags.py); control/test/ is locked by check_layout.py.",
    "options": [
      "tests/ for Python modules (matches pipeline/tests/ and game/tests/; leave control/dashboard test/ as-is)",
      "test/ for new standalone modules (harness/test/, judge/test/; keep pipeline/tests/ and game/tests/ as-is)"
    ],
    "other": true
  },
  {
    "id": "reexport_shims",
    "type": "single",
    "prompt": "Q2: Leave temporary 1-sprint forwarding shims at old game/tools/art/ CLI paths?",
    "hint": "Shims keep muscle memory and active art-lab commands working for one sprint; clean cut avoids duplicate files.",
    "options": [
      "Clean cut (update all repo callers, justfile, CI, pre-commit, and docs in the same step)",
      "Keep thin 1-sprint forwarding shims for ComfyUI/LoRA CLI entry points, remove after merge"
    ],
    "other": true
  },
  {
    "id": "judge_home",
    "type": "single",
    "prompt": "Q3: Target home for tools/learned_judge/?",
    "options": [
      "Top-level judge/ (peer to harness/ and pipeline/, with pyproject.toml and mod judge)",
      "Inside pipeline/src/judge/ (single pipeline package)",
      "Keep at tools/learned_judge/ for now"
    ],
    "other": true
  },
  {
    "id": "generation_home",
    "type": "single",
    "prompt": "Q4: Target home for generation/ (local LLM presets/serve scripts, models-ledger.csv, LoRA dataset)?",
    "options": [
      "Keep top-level generation/ (clean runtime-config/data dir; remove obsolete art/llm/ shim only)",
      "Move generation/ into pipeline/data/generation/ (after Kimi releases #145/#146)"
    ],
    "other": true
  },
  {
    "id": "comfyui_data",
    "type": "single",
    "prompt": "Q5: Where should ComfyUI's 273 data/lock files (workflows, prompts, characters, clips, rigs, provenance.jsonl, *.lock.json) live?",
    "options": [
      "Move to pipeline/data/comfyui/ in Step S10d via shared _paths.py (recommended)",
      "Keep data/locks at game/tools/art/comfyui/ for now; move Python scripts only in S10a-c"
    ],
    "other": true
  },
  {
    "id": "orphan_scripts",
    "type": "single",
    "prompt": "Q6: How to handle orphaned generate_tiles.py and the 3 one-off 2026-08-11 GitHub issue scripts?",
    "options": [
      "Archive under scripts/archive/ (reversible, zero history loss)",
      "Delete them (still recoverable from git history)"
    ],
    "other": true
  },
  {
    "id": "game_python_tools",
    "type": "single",
    "prompt": "Q7: Confirm keeping the 67 game-only Python/shell/C++ tools and 26 game tests inside game/ (and decide generate_placeholder_art.py)?",
    "options": [
      "Keep all 67 game tools + 26 tests + generate_placeholder_art.py in game/",
      "Keep 67 game tools + 26 tests in game/, move generate_placeholder_art.py to pipeline/src/assets/images/"
    ],
    "other": true
  }
]
```

### Per-Step Approvals (Steps S1–S10d)

```ask
[
  {
    "id": "step_s1_art_shim",
    "type": "single",
    "prompt": "Step S1 (Ready now): Remove obsolete 2-file art/llm/ symlink shim and update control/test/test_generation.py + docs/deck/scripts/art_b.py?",
    "options": ["Approve", "Approve with edits (explain in other)", "Reject / Skip"],
    "other": true
  },
  {
    "id": "step_s2_root_scripts",
    "type": "single",
    "prompt": "Step S2 (Ready now): Clean root generate_tiles.py & scripts/ (per Q6; move install_godot_export_templates.sh & sync_playtest_session.sh to game/tools/; fix docs.yml scripts/** trigger)?",
    "options": ["Approve", "Approve with edits (explain in other)", "Reject / Skip"],
    "other": true
  },
  {
    "id": "step_s3_hitl",
    "type": "single",
    "prompt": "Step S3 (Ready now): Move tools/art/hitl/ (10 files) + test_hitl_art_tools.py -> pipeline/src/assets/images/hitl/ + pipeline/tests/assets/ and update image-gen guides?",
    "options": ["Approve", "Approve with edits (explain in other)", "Reject / Skip"],
    "other": true
  },
  {
    "id": "step_s4_judge",
    "type": "single",
    "prompt": "Step S4 (Ready now): Move tools/learned_judge/ per Q3 (judge/ or pipeline/src/judge/) with justfile mod?",
    "options": ["Approve", "Approve with edits (explain in other)", "Reject / Skip"],
    "other": true
  },
  {
    "id": "step_s5_harness",
    "type": "single",
    "prompt": "Step S5 (Defer until Mistral releases #143/#149): Move tools/stitch_harness/ -> harness/ and update pipeline/src/extract/runner.py, pipeline/tests/test_{extract,stitch}.py, justfile, and stitch-harness.yml?",
    "options": ["Approve (execute after Mistral releases)", "Approve with edits (explain in other)", "Reject / Skip"],
    "other": true
  },
  {
    "id": "step_s6_audio",
    "type": "single",
    "prompt": "Step S6 (Defer until Kimi releases #152/#153): Move game/tools/audio/gen_sfx.py -> pipeline/src/assets/audio/gen_sfx.py and update ffmpeg-audio skill?",
    "options": ["Approve (execute after Kimi releases)", "Approve with edits (explain in other)", "Reject / Skip"],
    "other": true
  },
  {
    "id": "step_s7_lora",
    "type": "single",
    "prompt": "Step S7 (Defer until Kimi releases #145/#146 & GPU idle): Move game/tools/art/lora_training/ -> pipeline/src/train/lora/ (leaving vendor/sd-scripts untouched) and update runner.py + control/src/desk/?",
    "options": ["Approve (execute after Kimi/Claude release)", "Approve with edits (explain in other)", "Reject / Skip"],
    "other": true
  },
  {
    "id": "step_s9_art_non_comfy",
    "type": "single",
    "prompt": "Step S9 (Defer until Claude releases #155): Move non-ComfyUI game/tools/art/*.py + blender/ + opentoonz/ + 10 tests + fixtures/rig_rest/ -> pipeline/src/assets/{animation,effects,sprites,icons,registry}/?",
    "options": ["Approve (execute after Claude releases #155)", "Approve with edits (explain in other)", "Reject / Skip"],
    "other": true
  },
  {
    "id": "step_s10_comfyui",
    "type": "single",
    "prompt": "Steps S10a-d (Defer until GPU/art-lab idle): Split game/tools/art/comfyui/ (36 scripts + 34 tests + optional 273 data files per Q5) into pipeline/src/assets/{registry,icons,images,videos,animation,sprites}/, break rig_record<->verdict_export cycle, fix pre-commit/CI YAML duplicates?",
    "options": [
      "Approve all S10a-d (execute in 4 sub-commits when GPU/art-lab idle)",
      "Approve S10a-c (Python scripts only; defer S10d data move)",
      "Approve with edits (explain in other)",
      "Reject / Skip"
    ],
    "other": true
  },
  {
    "id": "extra_notes",
    "type": "text",
    "prompt": "Any extra constraints, rename preferences, or merge-order notes for Phase 3?",
    "required": false
  }
]
```

— **Gemini-B (Fernandes's)**
