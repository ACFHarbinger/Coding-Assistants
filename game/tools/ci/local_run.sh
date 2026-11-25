#!/usr/bin/env bash
# Replay .github/workflows/godot-game.yml on a clean archive of HEAD.
# Reuses an existing godot-cpp static library. Never configures or compiles it.
# Native tests use the linux-release preset directory. The editor smoke loads
# the template_debug library, so the reused archive must be that one.
set -uo pipefail

ROOT=$(git rev-parse --show-toplevel)
COMMIT=$(git -C "$ROOT" rev-parse HEAD)
DATE=$(date -u +%Y-%m-%dT%H:%M:%SZ)
MACHINE=$(uname -srm)
GODOT=${GODOT:-godot}
JOBS=${JOBS:-2}
LOG=${RP_CI_LOG:-/tmp/rp-local-ci.log}
LIB="$ROOT/game/build/linux-debug/bin/libgodot-cpp.linux.template_debug.x86_64.a"
if [[ ! -f "$LIB" ]]; then
	LIB=$(find -H "$ROOT/game/build/bin" -name 'libgodot-cpp.linux.template_debug*.a' -print 2>/dev/null | head -n 1)
fi
if [[ -n "${LIB:-}" && -f "$LIB" ]]; then
	DEPS="$(dirname "$(dirname "$LIB")")/_deps"
else
	DEPS="$ROOT/game/build/linux-debug/_deps"
fi
WORKDIR=$(mktemp -d /tmp/rp-local-ci-XXXX)
RESULTS="$WORKDIR/steps.tsv"
: >"$RESULTS"

_rp_base="$(basename "${LIB:-libgodot-cpp.a}" .a)"
export RP_GODOTCPP_SUFFIX="${_rp_base#libgodot-cpp}"
export RP_GODOT_CPP_SRC="$DEPS/godot-cpp-src"
export RP_GODOT_CPP_GEN="$DEPS/godot-cpp-build/gen/include"
export RP_GODOT_CPP_LIB="${LIB:-}"

exec > >(tee "$LOG") 2>&1

finish() {
	local status=$?
	echo
	echo "===== SUMMARY ====="
	echo "commit: $COMMIT"
	echo "date: $DATE"
	echo "machine: $MACHINE"
	echo "log: $LOG"
	echo "tree: $WORKDIR"
	if [[ -f "$RESULTS" ]]; then
		while IFS=$'\t' read -r code name; do
			printf 'exit %s  %s\n' "$code" "$name"
		done <"$RESULTS"
	fi
	if [[ $status -ne 0 ]]; then
		echo "local CI failed (exit $status)"
	else
		echo "local CI passed"
	fi
	exit "$status"
}
trap finish EXIT

note() {
	local code=$1
	local name=$2
	local detail=$3
	printf '%s\t%s\n' "$code" "$name" >>"$RESULTS"
	echo
	echo "===== STEP: $name ====="
	echo "$detail"
	echo "===== END $name ($code) ====="
}

run_step() {
	local name=$1
	shift
	echo
	echo "===== STEP: $name ====="
	set +e
	"$@"
	local code=$?
	set +e
	printf '%s\t%s\n' "$code" "$name" >>"$RESULTS"
	echo "===== END $name ($code) ====="
	if [[ $code -ne 0 ]]; then
		exit "$code"
	fi
}

echo "commit: $COMMIT"
echo "date: $DATE"
echo "machine: $MACHINE"
echo "jobs: $JOBS"
echo "log: $LOG"
echo "clean tree: $WORKDIR"
echo "godot: $GODOT"
"$GODOT" --version || exit $?

if [[ -z "$LIB" || ! -f "$LIB" ]]; then
	echo "No template_debug libgodot-cpp archive."
	echo "Looked for $ROOT/game/build/linux-debug/bin/libgodot-cpp.linux.template_debug.x86_64.a"
	echo "and $ROOT/game/build/bin/libgodot-cpp.linux.template_debug*.a."
	echo "Build it with: cmake --preset linux-debug && cmake --build --preset linux-debug --target godot-cpp"
	echo "Refusing to fetch or build godot-cpp."
	exit 1
fi
if [[ ! -d "$RP_GODOT_CPP_SRC" || ! -d "$RP_GODOT_CPP_GEN" ]]; then
	echo "Existing godot-cpp source or generated headers are missing under $DEPS."
	echo "Refusing to fetch or build godot-cpp."
	exit 1
fi
LIB_STAMP=$(stat -c '%Y %s' "$LIB")
echo "reusing godot-cpp: $LIB ($LIB_STAMP)"

note listed "Install build tools" \
	"Not reproduced. CI runs sudo apt-get install cmake ninja-build g++ git. This host must already provide them."
for tool in cmake g++ git python3 ninja; do
	if ! command -v "$tool" >/dev/null 2>&1; then
		echo "missing required tool: $tool"
		exit 1
	fi
done

note listed "Cache FetchContent deps" \
	"Not reproduced as actions/cache. The clean tree does not download godot-cpp. CMake is pointed at the existing library with CMAKE_PROJECT_TOP_LEVEL_INCLUDES."

for tool in gdlint gdformat; do
	if ! command -v "$tool" >/dev/null 2>&1; then
		echo "missing required tool: $tool"
		exit 1
	fi
done

git -C "$ROOT" archive --format=tar HEAD | tar -C "$WORKDIR" -xf - || exit $?
cd "$WORKDIR" || exit $?

configure() {
	(
		cd game
		cmake --preset linux-release \
			-DCMAKE_PROJECT_TOP_LEVEL_INCLUDES="$WORKDIR/game/cmake/rp_reuse_godot_cpp.cmake"
	)
}

guard_godot_cpp() {
	local now
	now=$(stat -c '%Y %s' "$LIB")
	if [[ "$now" != "$LIB_STAMP" ]]; then
		echo "godot-cpp library changed during the build ($LIB_STAMP -> $now)"
		return 1
	fi
}

run_step "Configure" configure
run_step "Build native tests" bash -c "
	cd game
	nice -n 19 cmake --build --preset linux-release \
		--target rules_core_tests catalog_parts_tests rp_validate_cards rp_validate_cards_tests \
		rp_validate_assets rp_validate_assets_tests rp_validate_hub hub_tests rp_sim rp_sim_tests run_tests -j \"$JOBS\"
"
run_step "godot-cpp was not rebuilt (native)" guard_godot_cpp
run_step "Offline tooling regressions" python3 -m unittest discover -s game/test/tools -v

live_tree_i18n_and_manifest() {
	python3 game/tools/i18n/check_tr_keys.py || return 1
	python3 game/tools/i18n/check_glossary.py || return 1
	python3 game/tools/i18n/check_card_strings.py || return 1
	python3 game/tools/assets/check_manifest_ids.py
}
run_step "Live tree i18n and manifest checks" live_tree_i18n_and_manifest

run_step "ctest" bash -c 'cd game && ctest --preset linux-release --output-on-failure'
run_step "2-game policy prefix cmp (not a verdict)" \
	game/tools/experiments/policy_prefix_cmp.sh

one_game_jsonl_schema() {
	# Subshell so set -e fails the step and EXIT does not replace finish.
	(
		set -euo pipefail
		tmp="$(mktemp)"
		dec="$(mktemp)"
		trap 'rm -f "$tmp" "$dec"' EXIT
		./game/build/linux-release/rp_sim \
			--seed 1 \
			--games 1 \
			--policy greedy \
			--cards game/data/cards/p_a \
			--deck game/data/decks/p_a_full.json \
			--run game/data/runs/p_a_run.json \
			--max-turns 200 \
			--max-actions 10000 \
			--decisions "$dec" \
			>"$tmp"
		python3 game/tools/experiments/check_game_jsonl.py "$tmp"
		python3 game/tools/experiments/check_decisions.py "$dec"
		echo "1-game schema check only. Not a verdict."
	)
}
run_step "1-game JSONL schema check (not a verdict)" one_game_jsonl_schema

validate_cards() {
	./game/build/linux-release/rp_validate_cards game/data/cards/valid game/data/cards/p_a game/data/cards/p_b game/data/decks \
		|| return 1
	./game/build/linux-release/rp_validate_cards game/data/cards/sample_valid.json || return 1
	if ./game/build/linux-release/rp_validate_cards game/data/cards/sample_unknown_effect.json; then
		echo "sample_unknown_effect.json was accepted"
		return 1
	fi
	if ./game/build/linux-release/rp_validate_cards game/data/cards/sample_missing_field.json; then
		echo "sample_missing_field.json was accepted"
		return 1
	fi
	if ./game/build/linux-release/rp_validate_cards game/data/cards/sample_bad_type.json; then
		echo "sample_bad_type.json was accepted"
		return 1
	fi
}
run_step "Validate cards" validate_cards
run_step "Validate assets" ./game/build/linux-release/rp_validate_assets game/data/assets/manifest.json
run_step "Validate hub" ./game/build/linux-release/rp_validate_hub game/data/hub

note listed "Second job checkout" \
	"Not reproduced as a second actions/checkout. This run keeps the same clean archive."

note listed "Install build tools (simulation job)" \
	"Not reproduced. CI runs sudo apt-get install cmake ninja-build g++ git unzip for godot-simulation-smoke. unzip is only needed to unpack the Godot zip, which this run does not download."

note listed "Cache FetchContent deps (simulation job)" \
	"Not reproduced as a second actions/cache. The same build directory is kept so godot-cpp is not compiled."

run_step "Configure and build extension" bash -c "
	set -euo pipefail
	cd game
	cmake --preset linux-debug \
		-DCMAKE_PROJECT_TOP_LEVEL_INCLUDES=\"$WORKDIR/game/cmake/rp_reuse_godot_cpp.cmake\"
	nice -n 19 cmake --build --preset linux-debug --target rogue_play_core -j \"$JOBS\"
	test -f bin/librogue_play_core.linux.template_debug.x86_64.so
"
run_step "godot-cpp was not rebuilt (extension)" guard_godot_cpp

note listed "Install Godot 4.7.2" \
	"Not reproduced. CI downloads Godot 4.7.2. This run uses GODOT ($GODOT). Gate G1 needs 4.7.2; a 4.7.1 binary does not satisfy that gate."

note listed "Install gdtoolkit" \
	"Not reproduced. CI runs pip install gdtoolkit==4.5.0. This host must already provide gdlint and gdformat."

lint_gd() {
	local GD_FILES
	GD_FILES=$(find game -name '*.gd' -not -path 'game/.godot/*' -not -path 'game/build/*')
	if [[ -z "$GD_FILES" ]]; then
		echo "No GDScript files found; skipping gdlint and gdformat."
		return 0
	fi
	echo "Linting GDScript files with gdlint..."
	# shellcheck disable=SC2086
	gdlint $GD_FILES || return $?
	echo "Checking GDScript formatting with gdformat..."
	# shellcheck disable=SC2086
	gdformat --check $GD_FILES
}
run_step "GDScript format and lint check" lint_gd

import_project() {
	mkdir -p game/.godot
	printf 'res://rogue_play_core.gdextension\n' >game/.godot/extension_list.cfg
	"$GODOT" --headless --editor --import --path game
}
run_step "Import assets and discover global script classes" import_project

syntax_gd() {
	local GD_FILES file rel
	GD_FILES=$(find game -name '*.gd' -not -path 'game/.godot/*' -not -path 'game/build/*')
	if [[ -z "$GD_FILES" ]]; then
		echo "No GDScript files found; skipping godot --check-only."
		return 0
	fi
	echo "Checking GDScript syntax with godot --check-only..."
	for file in $GD_FILES; do
		rel="${file#game/}"
		"$GODOT" --headless --path game --check-only -s "res://$rel" || return $?
	done
}
run_step "GDScript syntax check" syntax_gd

run_step "rules_core headless smoke" bash -c "
	set -euo pipefail
	mkdir -p game/.godot
	printf 'res://rogue_play_core.gdextension\n' > game/.godot/extension_list.cfg
	\"$GODOT\" --path game --headless --script res://test/rules_core_smoke.gd
"
run_step "Grey-box fight headless smoke" \
	"$GODOT" --path game --headless --script res://test/grey_box_fight_smoke.gd
run_step "Fight outcome headless smoke" \
	"$GODOT" --path game --headless --script res://test/fight_outcome_smoke.gd
run_step "Combat feedback headless smoke" \
	"$GODOT" --path game --headless --script res://test/combat_feedback_smoke.gd
run_step "Pile log headless smoke" \
	"$GODOT" --path game --headless --script res://test/pile_log_smoke.gd
run_step "Profile run headless smoke" \
	"$GODOT" --path game --headless --script res://test/profile_run_smoke.gd
run_step "Payout headless smoke" \
	"$GODOT" --path game --headless --script res://test/payout_smoke.gd
run_step "Run summary headless smoke" \
	"$GODOT" --path game --headless --script res://test/run_summary_smoke.gd
run_step "Fight input headless smoke" \
	"$GODOT" --path game --headless --script res://test/fight_input_smoke.gd
run_step "Accessibility headless smoke" \
	"$GODOT" --path game --headless --script res://test/accessibility_smoke.gd
run_step "Screens headless smoke" \
	"$GODOT" --path game --headless --script res://test/screens_smoke.gd
run_step "Run headless smoke" \
	"$GODOT" --path game --headless --script res://test/run_smoke.gd
run_step "P-B run headless smoke" \
	"$GODOT" --path game --headless --script res://test/p_b_run_smoke.gd
run_step "Telemetry headless smoke" \
	"$GODOT" --path game --headless --script res://test/telemetry_smoke.gd
run_step "Telemetry opt-in headless smoke" \
	"$GODOT" --path game --headless --script res://test/telemetry_opt_in_smoke.gd
run_step "Packed catalog headless smoke" \
	"$GODOT" --path game --headless --script res://test/packed_catalog_smoke.gd
run_step "First-run notice headless smoke" \
	"$GODOT" --path game --headless --script res://test/first_run_notice_smoke.gd
run_step "Annex camp screen headless smoke" \
	"$GODOT" --path game --headless --script res://test/annex_camp_smoke.gd
run_step "Profile persistence and Annex navigation headless smoke" \
	"$GODOT" --path game --headless --script res://test/profile_persistence_smoke.gd
run_step "Build stamp headless smoke" \
	"$GODOT" --path game --headless --script res://test/build_stamp_smoke.gd
run_step "UI icons headless smoke" \
	"$GODOT" --path game --headless --script res://test/ui_icons_smoke.gd
run_step "HUD icons headless smoke" \
	"$GODOT" --path game --headless --script res://test/hud_icons_smoke.gd
run_step "Intent glyphs headless smoke" \
	"$GODOT" --path game --headless --script res://test/intent_glyphs_smoke.gd
run_step "HUD strip icons headless smoke" \
	"$GODOT" --path game --headless --script res://test/hud_strip_icons_smoke.gd
run_step "Enemy card glyphs headless smoke" \
	"$GODOT" --path game --headless --script res://test/enemy_card_glyphs_smoke.gd
run_step "Rails icons headless smoke" \
	"$GODOT" --path game --headless --script res://test/rails_icons_smoke.gd
run_step "Clip player headless smoke" \
	"$GODOT" --path game --headless --script res://test/clip_player_smoke.gd
run_step "Card frames headless smoke" \
	"$GODOT" --path game --headless --script res://test/card_frames_smoke.gd
run_step "Widget theme headless smoke" \
	"$GODOT" --path game --headless --script res://test/widget_theme_smoke.gd
"$GODOT" --path game --headless --script res://test/audio_smoke.gd
run_step "Keyword chips headless smoke" \
	"$GODOT" --path game --headless --script res://test/keyword_chips_smoke.gd
run_step "Map and relics headless smoke" \
	"$GODOT" --path game --headless --script res://test/map_and_relics_smoke.gd
run_step "Map route lines headless smoke" \
	"$GODOT" --path game --headless --script res://test/map_route_lines_smoke.gd
run_step "Art wiring #39 headless smoke" \
	"$GODOT" --path game --headless --script res://test/art_wiring_39_smoke.gd
run_step "Screens widget theme headless smoke" \
	"$GODOT" --path game --headless --script res://test/screens_widget_theme_smoke.gd
run_step "Card browser clip headless smoke" \
	"$GODOT" --path game --headless --script res://test/card_browser_clip_smoke.gd
run_step "Annex wings headless smoke" \
	"$GODOT" --path game --headless --script res://test/annex_wings_smoke.gd
run_step "Annex purchases headless smoke" \
	"$GODOT" --path game --headless --script res://test/annex_purchases_smoke.gd
run_step "Annex barks headless smoke" \
	"$GODOT" --path game --headless --script res://test/annex_barks_smoke.gd
run_step "Check telemetry JSONL" \
	python3 game/tools/telemetry/check_telemetry.py /tmp/rp_telemetry_smoke.jsonl
