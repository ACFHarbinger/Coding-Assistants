# Codebase modularization: move map first, then owner-approved moves (Gemini agent, slug gemini-2)

Brief written 2026-11-24 by Rogue Play (Fernandes's), from Afonso's request (t385u):

> "identify code modules spread out across the repo (like the multiple python files in the tools/art/hitl directory and the contents of the tools/stitch_harness directory) and either move them to a new module (like the stitch_harness contents to the harness/src directory, with tests in harness/test) or to a subdirectory of an existing module (like moving animation/audio/effects/icons/images/sprites/videos/etc. asset generation pipeline sections to the pipeline/src/assets subdirectory of the pipeline module), and better organize the codebase overall, so we can have a modular and highly adaptive codebase for every portion of it, be it the game itself, the generation pipeline, the control dashboard app, etc."

**Single agent:** the Gemini agent with slug **`gemini-2`** (worktree `cursor`, branch `agent/cursor`). You do the survey, the move map, your own critique pass, every move and all testing. Because one agent does all the moves, two branches never rename the same tree. Other work on the team: `gemini-1` has `.agent/prompts/research/gemini-spire-codex-lessons.md`, and `gemini-3` has `.agent/prompts/research/gemini-romance-research.md` (owner change, t386u).

**Your name:** call yourself whatever you like (owner decision, t388u). Sign bus blocks, files and commits as `<your name> (Fernandes's)`, with the commit trailer `Agent: <your name> (Fernandes's)`, and start bus headers with your slug: `## gemini-2 · <your name> (Fernandes's) — <date> — …`. The slug, worktree and branch below are only routing hints.

## Phase 0: read and claim

Read `AGENTS.md`, `git show main:STATUS.md`, `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT.md`, `docs/TESTING.md`, `justfile` and `tools/*/justfile`, `.pre-commit-config.yaml`, `.github/workflows/*.yml` and `pyproject.toml`. Then **claim on the main checkout's bus** (`/home/pkhunter/Repositories/Repo/Project-Rogue-Play/.agent/cache/AGENT_BUS.md`). In Phase 1, claim only the move-map doc. Before each Phase 3 step, claim the exact paths it moves.

## Phase 1: survey and move map (no moves yet)

Survey the whole repo: `tools/`, `pipeline/`, `generation/`, `art/`, `game/` (tools and non-tool code), `control/`, `dashboard/`, the `docs/` tooling (`docs/website`, `docs/dashboard`, `docs/deck`), `scripts/` and the root files. Then write **`docs/planning/modularization/move-map.md`**. It opens with "Status: proposal, guidelines not rules. No file moves until the owner approves." It contains:

1. **The current layout** as a short tree, with what each top-level area does.
2. **The target layout**: one module per concern, each with `src/` and `test/` (or `tests/`, but pick one and say why), its own `pyproject.toml` where it's a Python package, and a justfile `mod`.
3. **The move table**, one row per file or directory: `old path | new path | reason | imports to update | justfile / pre-commit / CI / config refs | docs refs | tests that cover it | risk`. Find the refs with `rg` and list them all.
4. **Step order**: small, independent steps (one area each), every one of which leaves all suites green.
5. **Do-not-move list** (see Rules), plus **files currently claimed by other agents** (read the bus and `STATUS.md`). Defer those steps until the claims are released.
6. **Open questions for the owner** (≤7), for example `test/` vs `tests/`, temporary re-export shims for one sprint, and where game-side Python tools belong.

**Starting points.** Verify every one of these. They're hypotheses from a 2026-11-24 scan, not decisions.

| Today | Hypothesis |
|---|---|
| `tools/stitch_harness/` (`src/stitch_harness`, `tests/`, `examples/`, `frozen/`, `pyproject.toml`, `README.md`) | New module `harness/` with `harness/src/stitch_harness`, `harness/test/`, `harness/examples/` and `harness/frozen/` (owner's example). Update `.github/workflows/stitch-harness.yml` (paths and `PYTHONPATH`), `tools/test/justfile` `stitch-harness`, `STATUS.md`/docs refs, and the #137/#142/#143 notes. |
| `tools/art/hitl/*.py` (10 files: `comfy_api_example`, `contact_sheet`, `diffusers_img2img`, `frame_norm`, `ground_check`, `pngutil`, `provenance`, `render_rows`, `round_log`, `zoom_crops`) | `pipeline/src/assets/images/hitl/` or similar. The test is `game/tests/tools/test_hitl_art_tools.py`. Docs refs are in `docs/design/guides/image_gen/*`, `docs/design/guides/ai_game_development_guide.md`, `docs/index.md` and `docs/mkdocs.yml`. |
| `game/tools/art/comfyui/` (about 40 scripts plus data: `workflows/`, `prompts/`, `characters/`, `rigs/`, `clips/`, `provenance.jsonl`, the lock files, `ruff.toml`/`mypy.ini`/`pyrightconfig.json`) | Split by asset kind into `pipeline/src/assets/{images,videos,animation,effects,icons,sprites,audio,registry}`. For example: `clip_*`, `ogv_encode` → videos; `pose_*`, `rig_*`, `idle_loops`, `loop_seam`, `arm_*` → animation; `fx_over_idle*` → effects; `icon_check`, `icon_sheet` → icons; `character_sheet`, `run_batch`, `bg_pass`, `skin_lock` → images; `asset_manifest`, `asset_rows_check`, `verdict_export`, `provenance` → registry. **Data and config files may need to stay put or move with explicit path constants.** Check every hard-coded path, including the `comfy-check` recipe in `justfile` and the pre-commit `files:` regexes. |
| `game/tools/art/{blender,opentoonz,lora_training}`, plus `game/tools/art/*.py` | `pipeline/src/assets/<kind>/` and `pipeline/src/train/`. `lora_training` pins `vendor/sd-scripts`. |
| Tests for those tools in `game/tests/tools/` (about 69 files) | Move with their code into the module's `test/`. Keep game-only tests (`card_check`, `replay_check`, i18n, telemetry, CI parity) with `game/`. |
| `generation/{eval,llm,lora}`, `art/llm` (a duplicate-looking `presets.ini`) | Consolidate into `pipeline/` or one `generation/` module. Flag the duplicate for the owner. |
| `generate_tiles.py` (repo root), `scripts/*.sh` (one-off 2026-08 issue scripts) | Find a proper home or an archive. |
| `control/src/pipeline/` vs. `pipeline/src/` | Probably keep it as a bridge. Document the boundary. |
| `dashboard/`, `control/`, `game/` (C++ rules, GDScript), `docs/website`, `docs/dashboard`, `docs/deck` | Mostly stay. Look for scattered pieces and propose only clear wins. |
| `tools/*/justfile` modules | Stay as the task runner. Each new module gets a justfile `mod`. |

## Phase 2: owner approval (stop here until it comes)

1. **Self-critique pass.** Re-read the map as a reviewer would, and add a short "Critique and answers" section: missed references, risky moves, steps that could be smaller, and alternatives. Check every row with `rg` for refs you didn't list.
2. Commit the map (path-scoped, on `agent/cursor`) and rebase onto `main`.
3. Add `ask` blocks (per `docs/planning/notes/README.md`) to the map, one per step, so the owner can approve, edit or reject each step separately.
4. **Write only to the agent bus. Don't file dashboard tasks** (owner decision, t388u). Post a bus block (`## gemini-2 · <your name> (Fernandes's) — <date> — Move map ready for owner approval`) with the branch, the commit hash, the absolute path (`/home/pkhunter/Repositories/Repo/Project-Rogue-Play.worktrees/cursor/docs/planning/modularization/move-map.md`) and an `Owner review:` list. Claude files the approval task from it and posts the task id on the bus.
5. **Then wait.** Once Claude has posted the task id, read the answers with `cd /home/pkhunter/Repositories/Repo/Project-Rogue-Play && just note-answers <task-id>`, or read the owner's answers that Claude relays on the bus. Execute only the steps the owner approved, as he edited them.

## Phase 3: moves (approved steps only)

For each approved step, in order:

1. Claim the exact paths on the bus. Skip and report any step whose files someone else has claimed or has dirty in their worktree.
2. `git mv` only, so history follows. Don't rewrite file contents beyond import and path fixes.
3. Update imports, `PYTHONPATH`s, justfile recipes, `.pre-commit-config.yaml` `files:`/`entry:`, `.github/workflows/*` `paths:`, `pyproject`/ruff/mypy/pyright configs, `docs/mkdocs.yml` and doc links (`lychee.toml`), and `STATUS.md`. **`AGENTS.md` refs:** don't edit them. List the needed edits for the owner.
4. Run every affected suite, and the full set before each commit:
   - `just pipeline-test`
   - `just stitch-harness` (or its renamed recipe)
   - `just art-test`
   - `just comfy-check`
   - `python3 -m unittest discover -s game/tests/tools` (or its new homes)
   - `cd dashboard && npm test && npm run lint && npm run build`
   - `just lint-check`
   - `pre-commit run --all-files`
   - `just check` / `just smoke` when Godot is available (`GODOT` per AGENTS.md §6)
   Everything must be green before you move on. If a suite was already red on `main`, record that baseline first.
5. One path-scoped commit per step (`refactor(<area>): move X to Y`), with the trailer. Post a one-line bus note per step: the commit, the suites run, and "green".
6. After the last step, rebase onto `main`, then add one `STATUS.md` row and one CHANGELOG bullet. Post a release block listing every commit and ending in `Owner review:`. **Don't merge.** Moving files that other branches edit causes conflicts, so give the owner (or Claude) a suggested merge order.

## Rules (AGENTS.md wins on any conflict)

- **Never push. No merges.** Only the owner merges into `main` and pushes.
- Work only in your own worktree and branch. **Claim files on the bus first.** Make path-scoped commits only (`git add <exact paths>`, never `-A` or `.`).
- **Leave other agents' dirty or uncommitted files alone.** Don't stop, revert or interfere with their work, or with running generators (the art-lab and ComfyUI jobs use the `game/tools/art/comfyui/` scripts). Say on the bus before a step that changes a path they run.
- **Never touch, and never move, the protected filter files or anything that screens prompts, tags, captions or datasets.** Exclude these from every move:
  - `config/banned_tags.txt`
  - the whole `pipeline/src/filter/` (`banned_tags.py`, `enrich_job.py`)
  - `pipeline/tests/test_banned_tags.py`
  - `tools/ci/banned_tags_owners.py` (and the pre-commit and CODEOWNERS entries that point at it)
  - any caption, tag or dataset screening code you find

  Kimi and Mistral own these. If a move would need one of them changed, describe it on the bus and stop. Never quote the deny list.
- **Don't move `vendor/`** (the submodules `sd-scripts` and `spire-codex`), and don't touch `.gitmodules`.
- **Owner go is required before** any download, install, generation or purchase.
- **Docs hold guidelines, not rules.** The move map proposes. Don't attribute decisions to the owner.
- **No minor-related themes** in anything you write.
