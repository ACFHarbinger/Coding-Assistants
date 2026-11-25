# Project Rogue Play — Root Justfile
# https://github.com/casey/just
# Entry point. Recipes delegate to sub-modules via `mod`.
# Invoke sub-module recipes directly with dot notation, e.g. `just test::smoke`.
#
# The game is game/ (Godot 4.7.2 client + C++20 rules core via GDExtension).

set shell := ["bash", "-c"]

# Godot binary used by the smoke and check recipes. CI pins 4.7.2.
export GODOT := env_var_or_default("GODOT", "godot")

# --- Submodules ---

mod agent 'tools/agent/justfile'
mod art 'tools/art/justfile'
mod build 'tools/build/justfile'
mod ci 'tools/ci/justfile'
mod docs 'tools/docs/justfile'
mod harness 'harness/justfile'
mod helper 'tools/helper/justfile'
mod infra 'tools/infra/justfile'
mod reducer 'tools/reducer/justfile'
mod test 'tools/test/justfile'
mod validation 'tools/validation/justfile'

# --- Default target ---

default: help

# --- Help ---

# Print available commands
help: helper::_print_header
    @echo -e "\033[1mGame — native (game/)\033[0m"
    @echo "  just native-build            Configure and build rules_core_tests"
    @echo "  just native-test             Run the native rules core tests (ctest)"
    @echo "  just extension               Build the rogue_play_core GDExtension"
    @echo "  just smoke                   Build the extension and run the headless Godot smoke test"
    @echo "  just smoke-all               Build the debug extension, run ALL game/test/*_smoke.gd headless"
    @echo ""
    @echo -e "\033[1mLint / Format\033[0m"
    @echo "  just lint-check              gdlint, gdformat --check and godot --check-only over game/"
    @echo "  just format                  Auto-format GDScript in game/"
    @echo ""
    @echo -e "\033[1mCI / Maintenance\033[0m"
    @echo "  just check                   Full local game PR gate: lint -> ctest -> extension -> smoke"
    @echo "  just card-check <file>       Validate one draft card without adding it (#36)"
    @echo "  just card-new <id> <family>  Print a card stub and its strings.csv rows (#36)"
    @echo "  just ci-local                Replay godot-game.yml on a clean tree (see game/docs/ci/LOCAL-RUN-G1.md)"
    @echo "  just sanitizers              ASan/UBSan rules_core and rp_sim cells (manual; not default CI)"
    @echo "  just export-linux            Linux x86_64 playtest export (see game/docs/playtest/README.md)"
    @echo "  just playtest-pack           Headless pack-only Linux playtest export, no templates needed (#149)"
    @echo "  just pre-commit              Run pre-commit hooks against all files"
    @echo "  just path-lint               Offline repo path-reference & dead-link linter (#177)"
    @echo "  just clean                   Remove game/build and game/bin"
    @echo ""
    @echo -e "\033[1mDocs\033[0m"
    @echo "  just build-docs              Build the MkDocs documentation site (strict)"
    @echo ""
    @echo -e "\033[1mArt desk\033[0m"
    @echo "  just art-serve               Loopback control API on 127.0.0.1:8877"
    @echo "  just dashboard               Tauri desk plus the control API"
    @echo "  just dashboard-browser       Vite desk on 127.0.0.1:5177 plus the API"
    @echo "  just art-test                Control tests, benchmark, and layout check"
    @echo "  just task-add                Add an owner dashboard task (no server needed)"
    @echo "  just note-add                File a markdown note with questions for the owner"
    @echo "  just note-answers            Print the owner's answers to a note task"
    @echo "  just tasks                   List owner dashboard tasks"
    @echo "  just task-update             Update a dashboard task status or mark it read"
    @echo "  just board-list              List GitHub Project #34 items (#139)"
    @echo "  just board-claim             Claim an issue on Project #34 (#139)"
    @echo "  just board-start             Start an issue on Project #34 (#139)"
    @echo "  just board-beat              Refresh an issue heartbeat on Project #34 (#139)"
    @echo "  just board-block             Mark an issue Blocked / Needs ACFHarbinger (#139)"
    @echo "  just board-done              Hand off an issue to Review (#139)"
    @echo "  just board-stale             Report stale In progress items (read-only, #139)"
    @echo "  just board-mirror            Mirror desk/tasks.json one-way to Project #34 (#139)"
    @echo "  just pipeline-test           pipeline tests and config check (pipeline/)"
    @echo "  just stitch-harness          GPU-free synthetic stitch/extractor harness"
    @echo "  just stitch-v0               Run clean-room Stitcher v0 benchmark (#143)"
    @echo ""
    @echo -e "\033[1mOptional backend (infra/)\033[0m"
    @echo "  just docker-up               Start the optional backend stack locally"
    @echo "  just docker-down             Stop the optional backend stack"
    @echo ""
    @echo -e "\033[1mAgentic LLM loops (tools/agent/)\033[0m"
    @echo "  just loop-claude             Loop the Claude Code agent on a stateful context"
    @echo "  just loop-grok               Loop the Grok agent on a stateful context"
    @echo "  just loop-gemini             Loop the Gemini agent on a stateful context"
    @echo "  just loop-chatgpt            Loop the ChatGPT (Codex) agent on a stateful context"
    @echo "  just worktree <agent>        Create or reuse that agent's isolated worktree (#107)"
    @echo ""
    @echo "Run 'just <module>::' with no recipe to list that module's recipes, e.g. 'just build::'"

# --- Shorthands ---
# None of these share a name with a `mod` above (just forbids that).

# Loop the Claude Code agent on a stateful context
loop-claude prompt="Continue implementing Rogue Play per docs/moon/ROADMAP.md, updating the CHANGELOG, and committing your work": helper::_print_header
    just agent::loop-claude "{{prompt}}"

# Loop the Grok agent on a stateful context
loop-grok prompt="Continue implementing Rogue Play per docs/moon/ROADMAP.md, updating the CHANGELOG, and committing your work": helper::_print_header
    just agent::loop-grok "{{prompt}}"

# Loop the Gemini agent on a stateful context
loop-gemini prompt="Continue implementing Rogue Play per docs/moon/ROADMAP.md, updating the CHANGELOG, and committing your work": helper::_print_header
    just agent::loop-gemini "{{prompt}}"

# Loop the ChatGPT (Codex) agent on a stateful context
loop-chatgpt prompt="Continue implementing Rogue Play per docs/moon/ROADMAP.md, updating the CHANGELOG, and committing your work": helper::_print_header
    just agent::loop-chatgpt "{{prompt}}"

# Create or reuse one isolated worktree for an agent (#107)
worktree agent *flags: helper::_print_header
    just agent::worktree {{agent}} {{flags}}

# Configure and build the native rules core tests
native-build: helper::_print_header
    just build::native

# Run the native rules core tests (ctest)
native-test: helper::_print_header
    just test::native

# Build the rogue_play_core GDExtension
extension: helper::_print_header
    just build::extension

# Build the extension and run the headless Godot smoke test
smoke: helper::_print_header
    just test::smoke

# Run ALL headless Godot smoke tests (game/test/*_smoke.gd)
smoke-all: helper::_print_header
    just test::smoke-all

# Run the pipeline/ package tests and config check
pipeline-test: helper::_print_header
    just test::pipeline

# GPU-free synthetic stitch/extractor harness (issue #137)
stitch-harness: helper::_print_header
    just test::stitch-harness

# Run gdlint, gdformat --check and godot --check-only over game/
lint-check: helper::_print_header
    just validation::check

# Auto-format GDScript in game/
format: helper::_print_header
    just validation::fix

# Full local game PR gate: lint, ctest, extension, smoke
check: helper::_print_header
    just ci::pr-gate

# Replay .github/workflows/godot-game.yml on a clean archive of HEAD
ci-local:
    ./game/tools/ci/local_run.sh

# ASan/UBSan build and the pinned 1,000-game P-A and P-B cells (manual; not default CI)
sanitizers:
    ./game/tools/ci/sanitizer_run.sh

# Headless pack-only Linux playtest export — no export templates needed (#149).
# Builds the template_release extension, imports, exports a .pck, then restores
# the .import sidecars that --import dirties (see AGENTS.md §6). Full binary
# export with templates stays `just export-linux`. Recipe doc:
# game/docs/playtest/owner-launch-recipe.md
playtest-pack out="game/build/export/rogue-play-linux.pck":
    just build::extension-release
    mkdir -p game/.godot "$(dirname "{{out}}")"
    printf 'res://rogue_play_core.gdextension\n' > game/.godot/extension_list.cfg
    $GODOT --headless --path game --import
    $GODOT --headless --path game --export-pack "Linux" "{{absolute_path(out)}}"
    -git checkout -- game/art/concepts
    -git clean -fdq game/art/concepts
    @echo "Pack: {{out}}"
    @echo "Play: $GODOT --path game --main-pack {{absolute_path(out)}}"
    @echo "Headless check: $GODOT --headless --path game --main-pack {{absolute_path(out)}} --script res://scripts/playtest_smoke.gd"

# Linux x86_64 playtest export (templates required; release imports a prebuilt godot-cpp)
export-linux:
    ./game/tools/export/export_linux.sh

# Run pre-commit hooks against all files
pre-commit: helper::_print_header
    just ci::pre-commit

# Offline repo path-reference and dead-link linter (#177)
path-lint: helper::_print_header
    just ci::path-lint

# Remove game/build and game/bin
clean: helper::_print_header
    just reducer::clean

# Build the MkDocs documentation site (strict)
build-docs: helper::_print_header
    just docs::build

# Start the optional backend stack locally
docker-up: helper::_print_header
    just infra::docker-up

# Stop the optional backend stack
docker-down: helper::_print_header
    just infra::docker-down

# Validate one draft card file. Does not write (#36, #59).
card-check path:
    python3 game/tools/ci/card_check.py "{{path}}"

# Print a card stub and the strings.csv rows to add. --out writes the JSON only (#36, #59).
card-new id family out="":
    #!/usr/bin/env bash
    set -euo pipefail
    if [[ -n "{{out}}" ]]; then
        python3 game/tools/ci/card_new.py "{{id}}" "{{family}}" --out "{{out}}"
    else
        python3 game/tools/ci/card_new.py "{{id}}" "{{family}}"
    fi

# Compare three recorded P-A E1 greedy replays and write replay-check-<host>.json (#37)
replay-check:
    python3 game/tools/ci/replay_check.py

# Zip the Godot log, telemetry JSONL, and stripped settings for a tester (#45)
playtest-bundle:
    python3 game/tools/playtest/playtest_bundle.py

# Serve the loopback art desk on 127.0.0.1:8877
art-serve: helper::_print_header
    just art::serve

# Open the Tauri desk and the loopback control API
dashboard: helper::_print_header
    bash tools/art/launch-dashboard.sh desktop

# Open the Vite desk and the loopback control API
dashboard-browser: helper::_print_header
    bash tools/art/launch-dashboard.sh browser

# Run the art desk unit tests
art-test:
    just art::test

# Add an owner dashboard task. Works without the desk server.
# Example: just task-add title="Review batch" --description "..." --where "Review / concepts" --by codex --item art-lab:game/art/concepts/mob-1/a.png
task-add title *flags:
    PYTHONPATH=control python3 -m src.main task add --title "{{title}}" {{flags}}

# File a markdown note with an answer board. Format: docs/planning/notes/README.md
# Example: just note-add title="Pick the route" file=docs/planning/notes/plan.md by=claude
note-add title file by="claude":
    PYTHONPATH=control python3 -m src.main task add --title "{{title}}" --description "Note with questions: open it in the dashboard." --by "{{by}}" --markdown-file "{{file}}"

# Print the owner's answers to a note task (add --json for raw)
note-answers id *flags:
    PYTHONPATH=control python3 -m src.main task answers "{{id}}" {{flags}}

# List owner dashboard tasks (optional: just tasks --status pending)
tasks *flags:
    PYTHONPATH=control python3 -m src.main task list {{flags}}

# Update a task: just task-update id="abc..." --status done --note "ok"
task-update id *flags:
    PYTHONPATH=control python3 -m src.main task update "{{id}}" {{flags}}

# --- GitHub Project #34 task board (#139) ---

# List Project #34 items (e.g. just board-list --ready --lane L1)
board-list *flags:
    PYTHONPATH=control python3 -m src.board list {{flags}}

# Claim a GitHub issue on Project #34 (local flock + GitHub comment tie-break)
board-claim issue agent *flags:
    PYTHONPATH=control python3 -m src.board claim "{{issue}}" --agent "{{agent}}" {{flags}}

# Move a Project #34 issue to In progress with a Now summary
board-start issue now *flags:
    PYTHONPATH=control python3 -m src.board start "{{issue}}" --now "{{now}}" {{flags}}

# Refresh Heartbeat (and optional --now / --next) on a Project #34 issue
board-beat issue *flags:
    PYTHONPATH=control python3 -m src.board beat "{{issue}}" {{flags}}

# Mark a Project #34 issue Blocked (or Needs ACFHarbinger when on="afonso")
board-block issue on *flags:
    PYTHONPATH=control python3 -m src.board block "{{issue}}" --on "{{on}}" {{flags}}

# Hand off a Project #34 issue to Review (never Done)
board-done issue *flags:
    PYTHONPATH=control python3 -m src.board done "{{issue}}" {{flags}}

# Report stale In progress items (strictly read-only; never auto-releases)
board-stale *flags:
    PYTHONPATH=control python3 -m src.board stale {{flags}}

# Mirror $ROGUE_PLAY_DATA/desk/tasks.json one-way to Project #34 (supports --dry-run)
board-mirror *flags:
    PYTHONPATH=control python3 -m src.board mirror {{flags}}

# Run clean-room Stitcher v0 benchmark against harness/ (#143)
stitch-v0 *flags:
    PYTHONPATH=harness/src:. python3 -m pipeline.src.stitch benchmark {{flags}}

# Dry-run one guide from the Fun Control plan. Pass --owner-go to submit after that dry run.
clip-fun guide *args:
    #!/usr/bin/env bash
    set -euo pipefail
    sweep="game/tools/art/comfyui/clips/sweeps/measured-cut-fun-control.json"
    python3 game/tools/art/comfyui/clip_run.py --sweep "$sweep" --only-guide "{{guide}}" --dry-run --no-task {{args}}
    if [[ " {{args}} " == *" --owner-go "* ]]; then
        python3 game/tools/art/comfyui/clip_run.py --sweep "$sweep" --only-guide "{{guide}}" {{args}}
    else
        echo "clip-fun: dry-run only. Pass --owner-go to submit."
    fi

# Dry-run the 20-step fun-slash plan (seeds 7, 23, 101). Pass --owner-go to submit after that dry run.
clip-fun-slash *args:
    #!/usr/bin/env bash
    set -euo pipefail
    sweep="game/tools/art/comfyui/clips/sweeps/measured-cut-fun-slash-20step.json"
    python3 game/tools/art/comfyui/clip_run.py --sweep "$sweep" --dry-run --no-task {{args}}
    if [[ " {{args}} " == *" --owner-go "* ]]; then
        python3 game/tools/art/comfyui/clip_run.py --sweep "$sweep" {{args}}
    else
        echo "clip-fun-slash: dry-run only. Pass --owner-go to submit."
    fi

# Render a rig keyframe file to PNG frames, a contact strip, and an ogv. CPU only.
# Example: just rig-preview game/art/concepts/cards/measured_cut-rig/attack.json
rig-preview keys *args:
    python3 pipeline/src/assets/sprites/rig_preview.py "{{keys}}" {{args}}

# Headless Godot load of one .ogv. No scene edit. Example: just ogv-import temp/renders/clips/measured-cut/take.ogv
ogv-import path:
    #!/usr/bin/env bash
    set -euo pipefail
    bin="${GODOT:-}"
    if [[ -z "$bin" || "$bin" == "godot" ]]; then
        bin=$(ls -1 "$HOME/Downloads/Apps"/Godot_v*-stable_linux.x86_64 | sort | tail -1)
    fi
    "$bin" --headless --path game -s res://scripts/dev/ogv_import_check.gd -- "{{path}}"

# Lint, format-check and type-check (mypy, pyright) the ComfyUI sheet tools, then run their tests
comfy-check:
    cd game/tools/art/comfyui && uv run ruff check --config ruff.toml character_sheet.py frame_metrics.py clip_metrics.py clip_compare.py pose_motion.py pose_from_bvh.py pose_guide_preview.py clip_run.py ogv_encode.py run_batch.py pose_maps.py sheet_status.py bg_pass.py contact_sheet.py sweep_batch.py regress.py clip_sheet.py asset_rows_check.py verdict_export.py motion_sources.py clip_lessons.py guide_checks.py ../../../../pipeline/src/assets/_paths.py ../../../../pipeline/src/assets/sprites/rig_cutout.py ../../../../pipeline/src/train/lora/train/__init__.py ../../../../pipeline/src/train/lora/train/metrics.py ../../../../pipeline/src/train/lora/train/run_record.py ../../../test/tools/test_character_sheet.py ../../../test/tools/test_frame_metrics.py clip_metrics.py ../../../test/tools/test_clip_metrics.py ../../../test/tools/test_clip_compare.py ../../../test/tools/mocap_fixture.py ../../../test/tools/test_pose_motion.py ../../../test/tools/test_pose_from_bvh.py ../../../test/tools/test_pose_guide_preview.py ../../../test/tools/test_clip_run.py ../../../test/tools/test_character_lock_workflow.py ../../../test/tools/test_character_sheet_schema.py ../../../test/tools/test_sweep_batch.py ../../../test/tools/test_character_sheet_cli.py ../../../test/tools/test_regress.py ../../../test/tools/test_regress_skip_seeds.py ../../../test/tools/test_clip_sheet.py ../../../test/tools/test_sheet_status.py ../../../test/tools/test_skin_lock.py ../../../test/tools/test_verdict_export.py ../../../test/tools/test_motion_sources.py ../../../test/tools/test_clip_lessons.py ../../../test/tools/test_guide_checks.py ../../../../pipeline/test/assets/test_rig_cutout.py
    cd game/tools/art/comfyui && uv run ruff format --config ruff.toml --check character_sheet.py frame_metrics.py clip_metrics.py clip_compare.py pose_motion.py pose_from_bvh.py pose_guide_preview.py clip_run.py ogv_encode.py run_batch.py pose_maps.py sheet_status.py bg_pass.py contact_sheet.py sweep_batch.py regress.py clip_sheet.py asset_rows_check.py verdict_export.py motion_sources.py clip_lessons.py guide_checks.py ../../../../pipeline/src/assets/_paths.py ../../../../pipeline/src/assets/sprites/rig_cutout.py ../../../../pipeline/src/train/lora/train/__init__.py ../../../../pipeline/src/train/lora/train/metrics.py ../../../../pipeline/src/train/lora/train/run_record.py ../../../test/tools/test_character_sheet.py ../../../test/tools/test_frame_metrics.py clip_metrics.py ../../../test/tools/test_clip_metrics.py ../../../test/tools/test_clip_compare.py ../../../test/tools/mocap_fixture.py ../../../test/tools/test_pose_motion.py ../../../test/tools/test_pose_from_bvh.py ../../../test/tools/test_pose_guide_preview.py ../../../test/tools/test_clip_run.py ../../../test/tools/test_character_lock_workflow.py ../../../test/tools/test_character_sheet_schema.py ../../../test/tools/test_sweep_batch.py ../../../test/tools/test_character_sheet_cli.py ../../../test/tools/test_regress.py ../../../test/tools/test_regress_skip_seeds.py ../../../test/tools/test_clip_sheet.py ../../../test/tools/test_sheet_status.py ../../../test/tools/test_skin_lock.py ../../../test/tools/test_verdict_export.py ../../../test/tools/test_motion_sources.py ../../../test/tools/test_clip_lessons.py ../../../test/tools/test_guide_checks.py ../../../../pipeline/test/assets/test_rig_cutout.py
    cd game/tools/art/comfyui && uv run ruff check --config ruff.toml character_sheet.py frame_metrics.py clip_metrics.py clip_compare.py pose_motion.py pose_from_bvh.py pose_guide_preview.py clip_run.py ogv_encode.py run_batch.py pose_maps.py sheet_status.py bg_pass.py contact_sheet.py sweep_batch.py regress.py clip_sheet.py asset_rows_check.py verdict_export.py motion_sources.py clip_lessons.py guide_checks.py rig_record.py icon_check.py ../../../../pipeline/src/train/lora/train/__init__.py ../../../../pipeline/src/train/lora/train/metrics.py ../../../../pipeline/src/train/lora/train/run_record.py ../../../test/tools/test_character_sheet.py ../../../test/tools/test_frame_metrics.py clip_metrics.py ../../../test/tools/test_clip_metrics.py ../../../test/tools/test_clip_compare.py ../../../test/tools/mocap_fixture.py ../../../test/tools/test_pose_motion.py ../../../test/tools/test_pose_from_bvh.py ../../../test/tools/test_pose_guide_preview.py ../../../test/tools/test_clip_run.py ../../../test/tools/test_character_lock_workflow.py ../../../test/tools/test_character_sheet_schema.py ../../../test/tools/test_sweep_batch.py ../../../test/tools/test_character_sheet_cli.py ../../../test/tools/test_regress.py ../../../test/tools/test_regress_skip_seeds.py ../../../test/tools/test_clip_sheet.py ../../../test/tools/test_sheet_status.py ../../../test/tools/test_skin_lock.py ../../../test/tools/test_verdict_export.py ../../../test/tools/test_motion_sources.py ../../../test/tools/test_clip_lessons.py ../../../test/tools/test_guide_checks.py ../../../test/tools/test_rig_record.py ../../../test/tools/test_icon_check.py
    cd game/tools/art/comfyui && uv run ruff format --config ruff.toml --check character_sheet.py frame_metrics.py clip_metrics.py clip_compare.py pose_motion.py pose_from_bvh.py pose_guide_preview.py clip_run.py ogv_encode.py run_batch.py pose_maps.py sheet_status.py bg_pass.py contact_sheet.py sweep_batch.py regress.py clip_sheet.py asset_rows_check.py verdict_export.py motion_sources.py clip_lessons.py guide_checks.py rig_record.py icon_check.py ../../../../pipeline/src/train/lora/train/__init__.py ../../../../pipeline/src/train/lora/train/metrics.py ../../../../pipeline/src/train/lora/train/run_record.py ../../../test/tools/test_character_sheet.py ../../../test/tools/test_frame_metrics.py clip_metrics.py ../../../test/tools/test_clip_metrics.py ../../../test/tools/test_clip_compare.py ../../../test/tools/mocap_fixture.py ../../../test/tools/test_pose_motion.py ../../../test/tools/test_pose_from_bvh.py ../../../test/tools/test_pose_guide_preview.py ../../../test/tools/test_clip_run.py ../../../test/tools/test_character_lock_workflow.py ../../../test/tools/test_character_sheet_schema.py ../../../test/tools/test_sweep_batch.py ../../../test/tools/test_character_sheet_cli.py ../../../test/tools/test_regress.py ../../../test/tools/test_regress_skip_seeds.py ../../../test/tools/test_clip_sheet.py ../../../test/tools/test_sheet_status.py ../../../test/tools/test_skin_lock.py ../../../test/tools/test_verdict_export.py ../../../test/tools/test_motion_sources.py ../../../test/tools/test_clip_lessons.py ../../../test/tools/test_guide_checks.py ../../../test/tools/test_rig_record.py ../../../test/tools/test_icon_check.py
    cd game/tools/art/comfyui && uv run ruff check --config ruff.toml character_sheet.py frame_metrics.py clip_metrics.py clip_compare.py pose_motion.py pose_from_bvh.py pose_guide_preview.py clip_run.py ogv_encode.py run_batch.py pose_maps.py sheet_status.py bg_pass.py contact_sheet.py sweep_batch.py regress.py clip_sheet.py asset_rows_check.py verdict_export.py motion_sources.py clip_lessons.py guide_checks.py ../../../../pipeline/src/train/lora/train/__init__.py ../../../../pipeline/src/train/lora/train/metrics.py ../../../../pipeline/src/train/lora/train/run_record.py ../../../test/tools/test_character_sheet.py ../../../test/tools/test_frame_metrics.py clip_metrics.py ../../../test/tools/test_clip_metrics.py ../../../test/tools/test_clip_compare.py ../../../test/tools/mocap_fixture.py ../../../test/tools/test_pose_motion.py ../../../test/tools/test_pose_from_bvh.py ../../../test/tools/test_pose_guide_preview.py ../../../test/tools/test_clip_run.py ../../../test/tools/test_character_lock_workflow.py ../../../test/tools/test_character_sheet_schema.py ../../../test/tools/test_sweep_batch.py ../../../test/tools/test_character_sheet_cli.py ../../../test/tools/test_regress.py ../../../test/tools/test_regress_skip_seeds.py ../../../test/tools/test_clip_sheet.py ../../../test/tools/test_sheet_status.py ../../../test/tools/test_skin_lock.py ../../../test/tools/test_verdict_export.py ../../../test/tools/test_motion_sources.py ../../../test/tools/test_clip_lessons.py ../../../test/tools/test_guide_checks.py ../../../../pipeline/src/assets/sprites/rig_preview.py ../../../../pipeline/test/assets/test_rig_preview.py ../../../../pipeline/src/assets/animation/loop_seam.py ../../../../pipeline/test/assets/test_loop_seam.py clip_arm_energy.py ../../../test/tools/test_clip_arm_energy.py ../../../../pipeline/src/assets/animation/roster_montage.py ../../../../pipeline/src/assets/animation/idle_loops.py ../../../../pipeline/test/assets/_synthetic_clips.py ../../../../pipeline/test/assets/test_roster_montage.py ../../../../pipeline/test/assets/test_idle_loops.py clip_limb.py clip_limb_mutation.py ../../../test/tools/test_clip_limb.py clip_ghost.py ../../../test/tools/test_clip_ghost.py clip_duplication.py clip_duplication_mutation.py ../../../test/tools/test_clip_duplication.py clip_identity.py clip_identity_mutation.py ../../../test/tools/test_clip_identity.py clip_effect_travel.py ../../../test/tools/test_clip_effect_travel.py
    cd game/tools/art/comfyui && uv run ruff format --config ruff.toml --check character_sheet.py frame_metrics.py clip_metrics.py clip_compare.py pose_motion.py pose_from_bvh.py pose_guide_preview.py clip_run.py ogv_encode.py run_batch.py pose_maps.py sheet_status.py bg_pass.py contact_sheet.py sweep_batch.py regress.py clip_sheet.py asset_rows_check.py verdict_export.py motion_sources.py clip_lessons.py guide_checks.py ../../../../pipeline/src/train/lora/train/__init__.py ../../../../pipeline/src/train/lora/train/metrics.py ../../../../pipeline/src/train/lora/train/run_record.py ../../../test/tools/test_character_sheet.py ../../../test/tools/test_frame_metrics.py clip_metrics.py ../../../test/tools/test_clip_metrics.py ../../../test/tools/test_clip_compare.py ../../../test/tools/mocap_fixture.py ../../../test/tools/test_pose_motion.py ../../../test/tools/test_pose_from_bvh.py ../../../test/tools/test_pose_guide_preview.py ../../../test/tools/test_clip_run.py ../../../test/tools/test_character_lock_workflow.py ../../../test/tools/test_character_sheet_schema.py ../../../test/tools/test_sweep_batch.py ../../../test/tools/test_character_sheet_cli.py ../../../test/tools/test_regress.py ../../../test/tools/test_regress_skip_seeds.py ../../../test/tools/test_clip_sheet.py ../../../test/tools/test_sheet_status.py ../../../test/tools/test_skin_lock.py ../../../test/tools/test_verdict_export.py ../../../test/tools/test_motion_sources.py ../../../test/tools/test_clip_lessons.py ../../../test/tools/test_guide_checks.py ../../../../pipeline/src/assets/sprites/rig_preview.py ../../../../pipeline/test/assets/test_rig_preview.py ../../../../pipeline/src/assets/animation/loop_seam.py ../../../../pipeline/test/assets/test_loop_seam.py clip_arm_energy.py ../../../test/tools/test_clip_arm_energy.py ../../../../pipeline/src/assets/animation/roster_montage.py ../../../../pipeline/src/assets/animation/idle_loops.py ../../../../pipeline/test/assets/_synthetic_clips.py ../../../../pipeline/test/assets/test_roster_montage.py ../../../../pipeline/test/assets/test_idle_loops.py clip_limb.py clip_limb_mutation.py ../../../test/tools/test_clip_limb.py clip_ghost.py ../../../test/tools/test_clip_ghost.py clip_duplication.py clip_duplication_mutation.py ../../../test/tools/test_clip_duplication.py clip_identity.py clip_identity_mutation.py ../../../test/tools/test_clip_identity.py clip_effect_travel.py ../../../test/tools/test_clip_effect_travel.py
    cd game/tools/art/comfyui && uv run mypy
    cd game/tools/art/comfyui && uv run pyright
    cd game/test/tools && python3 -m unittest discover -s . -p "test_character*.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_regress.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_regress_skip_seeds.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_clip_sheet.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_clip_limb.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_frame_metrics.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_clip_run.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_clip_metrics.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_clip_compare.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_pose_motion.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_pose_from_bvh.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_pose_guide_preview.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_sheet_status.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_skin_lock.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_asset_rows_check.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_take_record.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_ogv_encode.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_clip_arm_energy.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_clip_ghost.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_clip_duplication.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_clip_identity.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_clip_effect_travel.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_asset_manifest.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_verdict_export.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_motion_sources.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_clip_lessons.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_guide_checks.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_rig_record.py"
    cd game/test/tools && python3 -m unittest discover -s . -p "test_icon_check.py"
    python3 -m unittest discover -s pipeline/test/assets -v
    python3 game/tools/art/comfyui/run_batch.py --dry-run
    python3 game/tools/art/comfyui/sheet_status.py > /dev/null
    python3 game/tools/art/comfyui/asset_rows_check.py
    python3 game/tools/art/comfyui/asset_manifest.py --check
    python3 game/tools/art/comfyui/verdict_export.py --check
    python3 game/tools/art/comfyui/motion_sources.py --check
    python3 game/tools/art/comfyui/clip_lessons.py --check
    python3 game/tools/art/comfyui/rig_record.py --check
    python3 game/tools/art/comfyui/icon_check.py --check
    python3 game/tools/art/comfyui/clip_run.py --unjudged
    python3 pipeline/src/assets/sprites/rig_preview.py --check-rest pipeline/test/assets/fixtures/rig_rest/parts.json --out temp/renders/rigs/check-rest
    python3 game/tools/art/comfyui/regress.py --dry-run
    python3 game/tools/art/comfyui/regress.py --kind clip --dry-run
    python3 game/tools/art/comfyui/clip_run.py --sheet measured-cut --dry-run
    python3 game/tools/art/comfyui/clip_run.py --sweep game/tools/art/comfyui/clips/sweeps/measured-cut-variants.json --dry-run

# Asset manifest summary: rows by kind and status, drafts awaiting the owner (T214).
assets-status *args:
    python3 pipeline/src/assets/registry/assets_status.py {{args}}
