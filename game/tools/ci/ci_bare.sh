#!/usr/bin/env bash
# RP-29C (#36): replay the cmake-native-tests job of .github/workflows/godot-game.yml
# in the runner's bare environment. The PATH holds only what that job provides:
# the ubuntu-latest base tools plus apt-installed cmake, ninja-build, g++ and git
# (python3 is preinstalled on the runner). It must NOT contain just, uv, or godot —
# the job never installs them, which is why the pre-RP-29A suite failed with
# FileNotFoundError: 'just' on the remote runner.
#
# Usage: ./game/tools/ci/ci_bare.sh [ref]   (default HEAD)
#
# Runs against a clean archive of the ref in a temp dir. Never configures or
# compiles godot-cpp: the existing library is reused through a dependency provider
# and a stamp guard fails the run if the library changes. No downloads.
set -uo pipefail

REF=${1:-HEAD}
ROOT=$(git rev-parse --show-toplevel)
COMMIT=$(git -C "$ROOT" rev-parse "$REF")
DATE=$(date -u +%Y-%m-%dT%H:%M:%SZ)
MACHINE=$(uname -srm)
JOBS=${JOBS:-2}
LOG=${RP_CI_BARE_LOG:-/tmp/rp-ci-bare.log}

# Tools this job's environment does not provide. Everything else in /usr/bin is
# base-image territory and is linked in.
DENYLIST="just uv uvx godot godot4"

DEPS="$ROOT/game/build/_deps"
LIB=$(find "$ROOT/game/build/bin" -name 'libgodot-cpp*.a' -print 2>/dev/null | head -n 1)
WORKDIR=$(mktemp -d /tmp/rp-ci-bare-XXXX)
BIN="$WORKDIR/bin"
RESULTS="$WORKDIR/steps.tsv"
: >"$RESULTS"
mkdir -p "$BIN"

export RP_GODOT_CPP_SRC="$DEPS/godot-cpp-src"
export RP_GODOT_CPP_GEN="$DEPS/godot-cpp-build/gen/include"
export RP_GODOT_CPP_LIB="$LIB"

exec > >(tee "$LOG") 2>&1

finish() {
	local status=$?
	echo
	echo "===== SUMMARY (bare runner, ref $REF -> $COMMIT) ====="
	echo "date: $DATE"
	echo "machine: $MACHINE"
	echo "bare PATH: $BIN"
	echo "log: $LOG"
	echo "tree: $WORKDIR"
	if [[ -f "$RESULTS" ]]; then
		while IFS=$'\t' read -r code name; do
			printf 'exit %s  %s\n' "$code" "$name"
		done <"$RESULTS"
	fi
	if [[ $status -ne 0 ]]; then
		echo "bare run FAILED (exit $status)"
	else
		echo "bare run passed"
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

# --- Build the bare PATH -----------------------------------------------------
# The runner's PATH is /usr/local/bin:/usr/bin:/bin (plus ~/.local/bin for pip
# installs in the smoke job). Mirror the system dirs minus the denylist, then
# add ninja (apt ninja-build on the runner; locally from the incoming PATH or
# the uv cache when the system dirs do not have it).
# RP_CI_BARE_SYSTEM_DIRS is a space-separated test hook. Unset, the dirs are
# /usr/local/bin and /usr/bin.
if [[ -n "${RP_CI_BARE_SYSTEM_DIRS:-}" ]]; then
	read -r -a system_dirs <<< "$RP_CI_BARE_SYSTEM_DIRS"
else
	system_dirs=(/usr/local/bin /usr/bin)
fi
for dir in "${system_dirs[@]}"; do
	[[ -d "$dir" ]] || continue
	for f in "$dir"/*; do
		[[ -e "$f" ]] || continue
		base=$(basename "$f")
		case " $DENYLIST " in
			*" $base "*) continue ;;
		esac
		ln -sf "$f" "$BIN/$base"
	done
done
# Check the constructed bin, not the incoming PATH. A venv or uv-cache ninja
# makes `command -v ninja` succeed and used to skip this link; replacing PATH
# then dropped it and the sanity check aborted.
if [[ ! -e "$BIN/ninja" ]]; then
	ninja_path=$(command -v ninja 2>/dev/null || true)
	if [[ -z "$ninja_path" ]]; then
		ninja_path=$(find "$HOME/.cache/uv" -name ninja -type f -print 2>/dev/null | head -n 1)
	fi
	if [[ -n "$ninja_path" ]]; then
		ln -sf "$ninja_path" "$BIN/ninja"
	fi
fi
export PATH="$BIN"

note listed "Bare PATH built" \
	"PATH=$BIN (system dirs minus: $DENYLIST; ninja from apt-equivalent location)."

for tool in python3 cmake ninja g++ git bash ctest; do
	if ! command -v "$tool" >/dev/null 2>&1; then
		echo "FATAL: bare PATH is missing a tool the runner provides: $tool"
		exit 1
	fi
done
for tool in just uv godot; do
	if command -v "$tool" >/dev/null 2>&1; then
		echo "FATAL: bare PATH leaks $tool — the runner does not provide it"
		exit 1
	fi
done
note listed "Bare PATH sanity" \
	"python3 cmake ninja g++ git bash ctest resolve; just uv godot do not."

# Offline test hook: prove the bare PATH, then stop before configure/build.
if [[ "${RP_CI_BARE_SETUP_ONLY:-}" == 1 ]]; then
	echo "bare ninja: $(command -v ninja)"
	exit 0
fi

# --- godot-cpp reuse guard ---------------------------------------------------
if [[ -z "$LIB" || ! -f "$LIB" ]]; then
	echo "No existing libgodot-cpp*.a under $ROOT/game/build/bin."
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

guard_godot_cpp() {
	local now
	now=$(stat -c '%Y %s' "$LIB")
	if [[ "$now" != "$LIB_STAMP" ]]; then
		echo "godot-cpp library changed during the build ($LIB_STAMP -> $now)"
		return 1
	fi
}

# --- Clean archive of the ref ------------------------------------------------
git -C "$ROOT" archive --format=tar "$REF" | tar -C "$WORKDIR" -xf - || exit $?
cd "$WORKDIR" || exit $?

cat >"$WORKDIR/reuse_godot_cpp.cmake" <<'EOF'
function(rp_reuse_godot_cpp method dep_name)
	if(NOT dep_name STREQUAL "godot-cpp")
		return()
	endif()
	set(src "$ENV{RP_GODOT_CPP_SRC}")
	set(gen "$ENV{RP_GODOT_CPP_GEN}")
	set(lib "$ENV{RP_GODOT_CPP_LIB}")
	if(NOT EXISTS "${lib}")
		message(FATAL_ERROR "godot-cpp library does not exist: ${lib}")
	endif()
	add_library(godot::cpp STATIC IMPORTED GLOBAL)
	set_target_properties(godot::cpp PROPERTIES IMPORTED_LOCATION "${lib}")
	target_include_directories(
		godot::cpp SYSTEM BEFORE INTERFACE "${src}/include" "${gen}" "${src}/gdextension"
	)
	target_compile_definitions(
		godot::cpp
		INTERFACE
			GDEXTENSION
			DEBUG_ENABLED
			HOT_RELOAD_ENABLED
			LINUX_ENABLED
			UNIX_ENABLED
			THREADS_ENABLED
	)
	FetchContent_SetPopulated(godot-cpp SOURCE_DIR "${src}" BINARY_DIR "${src}")
endfunction()

cmake_language(
	SET_DEPENDENCY_PROVIDER rp_reuse_godot_cpp
	SUPPORTED_METHODS FETCHCONTENT_MAKEAVAILABLE_SERIAL
)
EOF

configure() {
	cmake -S game -B game/build -G Ninja -DCMAKE_BUILD_TYPE=Release \
		-DCMAKE_PROJECT_TOP_LEVEL_INCLUDES="$WORKDIR/reuse_godot_cpp.cmake"
}

live_tree_i18n_and_manifest() {
	python3 game/tools/i18n/check_tr_keys.py || return 1
	python3 game/tools/i18n/check_glossary.py || return 1
	python3 game/tools/i18n/check_card_strings.py || return 1
	python3 game/tools/assets/check_manifest_ids.py
}

one_game_jsonl_schema() {
	(
		set -euo pipefail
		tmp="$(mktemp)"
		dec="$(mktemp)"
		trap 'rm -f "$tmp" "$dec"' EXIT
		./game/build/rp_sim \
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

validate_cards() {
	./game/build/rp_validate_cards game/data/cards/valid game/data/cards/p_a game/data/cards/p_b game/data/decks || return 1
	./game/build/rp_validate_cards game/data/cards/sample_valid.json || return 1
	! ./game/build/rp_validate_cards game/data/cards/sample_unknown_effect.json || return 1
	! ./game/build/rp_validate_cards game/data/cards/sample_missing_field.json || return 1
	! ./game/build/rp_validate_cards game/data/cards/sample_bad_type.json || return 1
}

echo "commit: $COMMIT"
echo "ref: $REF"
echo "date: $DATE"
echo "machine: $MACHINE"
echo "jobs: $JOBS"
echo "log: $LOG"
echo "clean tree: $WORKDIR"

# --- cmake-native-tests steps, in workflow order -----------------------------
run_step "Configure" configure
run_step "Build native tests" nice -n 19 cmake --build game/build \
	--target rules_core_tests catalog_parts_tests rp_validate_cards rp_validate_cards_tests \
	rp_validate_assets rp_validate_assets_tests rp_sim rp_sim_tests run_tests -j "$JOBS"
run_step "godot-cpp was not rebuilt" guard_godot_cpp
run_step "Offline tooling regressions" python3 -m unittest discover -s game/tests/tools -v
run_step "Live tree i18n and manifest checks" live_tree_i18n_and_manifest
run_step "ctest" ctest --test-dir game/build --output-on-failure
run_step "2-game policy prefix cmp (not a verdict)" \
	game/tools/experiments/policy_prefix_cmp.sh
run_step "1-game JSONL schema check (not a verdict)" one_game_jsonl_schema
run_step "Validate cards" validate_cards
run_step "Validate assets" ./game/build/rp_validate_assets game/data/assets/manifest.json
