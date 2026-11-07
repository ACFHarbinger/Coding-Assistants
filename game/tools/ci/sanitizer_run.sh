#!/usr/bin/env bash
# ASan + UBSan build of rules_core_tests, rp_sim, and rp_sim_tests.
# Reuses the existing godot-cpp static library. Never configures or compiles it.
# Before the replay compare, rebuild unsanitized game/build/rp_sim from the
# current sources. Do not configure that tree: a configure fetches godot-cpp.
# Manual recipe (just sanitizers). Not on the default CI path.
set -uo pipefail

ROOT=${RP_SANITIZER_ROOT:-$(git rev-parse --show-toplevel)}
cd "$ROOT"

DATE=$(date -u +%Y-%m-%dT%H:%M:%SZ)
MACHINE=$(uname -srm)
LOG=${RP_SANITIZER_LOG:-/tmp/rp-28c-sanitizers.log}
CELL_DIR=${RP_SANITIZER_CELLS:-/tmp/rp-28c-cells}
DEPS="$ROOT/game/build/_deps"
SRC="$DEPS/godot-cpp-src"
GEN="$DEPS/godot-cpp-build/gen/include"
# -H follows a symlinked game/build/bin. Default find does not descend into it.
LIB=$(find -H "$ROOT/game/build/bin" -name 'libgodot-cpp*.a' -print 2>/dev/null | head -n 1)
UNSANITIZED="$ROOT/game/build/rp_sim"
BUILD="$ROOT/game/build/asan"
REUSE=$(mktemp /tmp/rp-asan-reuse-XXXX.cmake)
RESULTS=$(mktemp /tmp/rp-asan-steps-XXXX.tsv)
: >"$RESULTS"

export RP_GODOT_CPP_SRC="$SRC"
export RP_GODOT_CPP_GEN="$GEN"
export RP_GODOT_CPP_LIB="$LIB"

mkdir -p "$(dirname "$LOG")" "$CELL_DIR"
exec > >(tee "$LOG") 2>&1

CXX_FLAGS="-fsanitize=address,undefined -fno-omit-frame-pointer -g"
EXE_FLAGS="-fsanitize=address,undefined"
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1
UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
export ASAN_OPTIONS UBSAN_OPTIONS

finish() {
	local status=$?
	echo
	echo "===== SUMMARY ====="
	echo "date: $DATE"
	echo "machine: $MACHINE"
	echo "log: $LOG"
	echo "cells: $CELL_DIR"
	echo "cxx_flags: $CXX_FLAGS"
	echo "exe_linker_flags: $EXE_FLAGS"
	echo "ASAN_OPTIONS: $ASAN_OPTIONS"
	echo "UBSAN_OPTIONS: $UBSAN_OPTIONS"
	if [[ -f "$RESULTS" ]]; then
		while IFS=$'\t' read -r code name; do
			printf 'exit %s  %s\n' "$code" "$name"
		done <"$RESULTS"
	fi
	if [[ $status -ne 0 ]]; then
		echo "sanitizer run failed (exit $status)"
	else
		echo "sanitizer run passed"
	fi
	rm -f "$REUSE" "$RESULTS"
	exit "$status"
}
trap finish EXIT

run_step() {
	local name=$1
	shift
	local start end seconds code
	echo
	echo "===== STEP: $name ====="
	start=$(date +%s.%N)
	set +e
	"$@"
	code=$?
	set -uo pipefail
	end=$(date +%s.%N)
	seconds=$(python3 -c 'import sys; print(f"{float(sys.argv[2]) - float(sys.argv[1]):.3f}")' "$start" "$end")
	printf '%s\t%s\n' "$code" "$name" >>"$RESULTS"
	echo "wall_s $seconds"
	echo "===== END $name ($code) ====="
	if [[ $code -ne 0 ]]; then
		exit "$code"
	fi
}

configure_asan() {
	cmake -S game -B game/build/asan -G Ninja \
		-DCMAKE_BUILD_TYPE=Debug \
		-DCMAKE_CXX_FLAGS="$CXX_FLAGS" \
		-DCMAKE_EXE_LINKER_FLAGS="$EXE_FLAGS" \
		-DCMAKE_PROJECT_TOP_LEVEL_INCLUDES="$REUSE"
}

guard_godot_cpp() {
	local now
	now=$(stat -c '%Y %s' "$LIB")
	if [[ "$now" != "$LIB_STAMP" ]]; then
		echo "godot-cpp library changed during the build ($LIB_STAMP -> $now)"
		return 1
	fi
	if find "$BUILD" -name 'libgodot-cpp*' -print | grep -q .; then
		echo "asan build directory contains a godot-cpp library; refusing to continue"
		return 1
	fi
	if [[ -d "$BUILD/_deps/godot-cpp-src" ]]; then
		echo "asan build populated a new godot-cpp source tree"
		return 1
	fi
	echo "godot-cpp stamp unchanged ($LIB_STAMP)"
}

# Rebuild the baseline binary in the existing game/build. A stale rp_sim is a
# different source revision from the sanitized build, so a mismatch would not
# be a sanitizer finding. Refuse to configure this tree.
build_unsanitized_rp_sim() {
	local build_dir="$ROOT/game/build"
	local generated="" newer before after
	if [[ ! -f "$build_dir/CMakeCache.txt" ]]; then
		echo "prerequisite: $build_dir is not configured (no CMakeCache.txt)."
		echo "The unsanitized compare needs rp_sim built from these sources."
		echo "This recipe will not configure game/build, because that fetches godot-cpp."
		echo "Configure that tree, then re-run just sanitizers."
		return 1
	fi
	if [[ -f "$build_dir/build.ninja" ]]; then
		generated="$build_dir/build.ninja"
	elif [[ -f "$build_dir/Makefile" ]]; then
		generated="$build_dir/Makefile"
	else
		echo "prerequisite: $build_dir has no Makefile or build.ninja."
		echo "This recipe will not configure game/build, because that fetches godot-cpp."
		echo "Configure that tree, then re-run just sanitizers."
		return 1
	fi
	if ! newer=$(python3 - "$generated" "$ROOT/game/CMakeLists.txt" "$build_dir/CMakeCache.txt" "$SRC" <<'PY'
import sys
from pathlib import Path

generated = Path(sys.argv[1])
stamp = generated.stat().st_mtime
candidates = [Path(sys.argv[2]), Path(sys.argv[3])]
src = Path(sys.argv[4])
lists = src / "CMakeLists.txt"
if lists.is_file():
    candidates.append(lists)
cmake_dir = src / "cmake"
if cmake_dir.is_dir():
    candidates.extend(path for path in cmake_dir.rglob("*") if path.is_file())
for path in candidates:
    if path.is_file() and path.stat().st_mtime > stamp:
        print(path)
PY
	); then
		echo "prerequisite: could not compare cmake input timestamps"
		return 1
	fi
	if [[ -n "$newer" ]]; then
		echo "prerequisite: cmake inputs are newer than $generated."
		echo "Building rp_sim would reconfigure game/build and can compile godot-cpp."
		echo "Reconfigure that tree yourself, then re-run just sanitizers."
		echo "$newer"
		return 1
	fi
	if [[ -z "${LIB:-}" || ! -f "$LIB" ]]; then
		echo "prerequisite: no libgodot-cpp*.a under $build_dir/bin."
		echo "Refusing to fetch or build godot-cpp."
		return 1
	fi
	echo "unsanitized configure inputs are not newer than $generated"
	before=$(stat -c '%Y %s' "$LIB")
	nice -n 19 cmake --build "$build_dir" --target rp_sim -j 2 || return 1
	after=$(stat -c '%Y %s' "$LIB")
	if [[ "$before" != "$after" ]]; then
		echo "godot-cpp library changed while building unsanitized rp_sim ($before -> $after)"
		return 1
	fi
	if [[ ! -x "$UNSANITIZED" ]]; then
		echo "prerequisite: $UNSANITIZED is missing or not executable after the rp_sim build"
		return 1
	fi
	echo "unsanitized rp_sim built from the current sources: $UNSANITIZED"
	echo "unsanitized mtime: $(stat -c '%y' "$UNSANITIZED")"
	echo "godot-cpp stamp unchanged ($before)"
}

guard_flags() {
	if ! grep -q -- '-fsanitize=address,undefined' "$BUILD/build.ninja"; then
		echo "sanitizer flags are missing from $BUILD/build.ninja"
		return 1
	fi
	echo "rp_sim link:"
	ldd "$BUILD/rp_sim"
	if ! ldd "$BUILD/rp_sim" | grep -q 'libasan'; then
		echo "asan rp_sim is not linked to libasan"
		return 1
	fi
	if ! ldd "$BUILD/rp_sim" | grep -q 'libubsan'; then
		echo "asan rp_sim is not linked to libubsan"
		return 1
	fi
}

summarize_jsonl() {
	local out=$1
	sha256sum "$out"
	python3 - "$out" <<'PY'
import hashlib, json, sys
path = sys.argv[1]
hashes = []
with open(path, encoding="utf-8") as handle:
    for number, line in enumerate(handle, 1):
        text = line.strip()
        if not text:
            continue
        obj = json.loads(text)
        if "log_fnv1a" not in obj:
            raise SystemExit(f"missing log_fnv1a on line {number} of {path}")
        hashes.append(obj["log_fnv1a"])
digest = hashlib.sha256("\n".join(hashes).encode()).hexdigest()
print(f"log_fnv1a_count {len(hashes)}")
print(f"log_fnv1a_first {hashes[0]}")
print(f"log_fnv1a_last {hashes[-1]}")
print(f"log_fnv1a_sha256 {digest}")
PY
}

run_cell() {
	local name=$1
	local bin=$2
	local out=$3
	shift 3
	local code lines
	echo "cell $name -> $out"
	echo "command: taskset -c 0 nice -n 19 $bin $*"
	set +e
	taskset -c 0 nice -n 19 "$bin" "$@" >"$out"
	code=$?
	set -uo pipefail
	lines=$(wc -l <"$out" | tr -d ' ')
	echo "cell_exit $code  lines $lines  $name"
	if [[ $code -ne 0 ]]; then
		echo "cell failed: $name"
		return "$code"
	fi
	if [[ "$lines" -ne 1000 ]]; then
		echo "cell $name wrote $lines lines, expected 1000"
		return 1
	fi
	summarize_jsonl "$out" || return 1
}

compare_cells() {
	local name=$1
	local left=$2
	local right=$3
	if cmp -s "$left" "$right"; then
		echo "$name JSONL byte-identical"
		return 0
	fi
	echo "$name JSONL differs byte-for-byte; comparing log_fnv1a"
	python3 - "$name" "$left" "$right" <<'PY'
import json, sys
name, left, right = sys.argv[1:]

def hashes(path):
    out = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            text = line.strip()
            if not text:
                continue
            out.append(json.loads(text).get("log_fnv1a"))
    return out

a = hashes(left)
b = hashes(right)
if a == b:
    print(f"{name} log_fnv1a values match ({len(a)} games) but other JSONL bytes differ")
    sys.exit(1)
shown = 0
for i, (left_hash, right_hash) in enumerate(zip(a, b), 1):
    if left_hash != right_hash:
        print(f"{name} log_fnv1a mismatch line {i}: asan {left_hash} unsanitized {right_hash}")
        shown += 1
        if shown >= 5:
            break
if len(a) != len(b):
    print(f"{name} log_fnv1a count asan {len(a)} unsanitized {len(b)}")
sys.exit(1)
PY
}

echo "date: $DATE"
echo "machine: $MACHINE"
echo "root: $ROOT"
echo "log: $LOG"
echo "compiler: $(c++ --version | head -n 1)"
echo "cmake: $(cmake --version | head -n 1)"
echo "cxx_flags: $CXX_FLAGS"
echo "exe_linker_flags: $EXE_FLAGS"

for tool in cmake c++ python3 nice; do
	if ! command -v "$tool" >/dev/null 2>&1; then
		echo "missing required tool: $tool"
		exit 1
	fi
done

if [[ "${1:-}" == "--baseline-only" ]]; then
	build_unsanitized_rp_sim
	exit $?
fi

for tool in ninja taskset; do
	if ! command -v "$tool" >/dev/null 2>&1; then
		echo "missing required tool: $tool"
		exit 1
	fi
done
echo "ninja: $(command -v ninja) ($(ninja --version))"

if [[ -z "$LIB" || ! -f "$LIB" ]]; then
	echo "No existing libgodot-cpp*.a under $ROOT/game/build/bin."
	echo "Refusing to fetch or build godot-cpp."
	exit 1
fi
if [[ ! -d "$SRC" || ! -d "$GEN" ]]; then
	echo "Existing godot-cpp source or generated headers are missing under $DEPS."
	echo "Refusing to fetch or build godot-cpp."
	exit 1
fi
LIB_STAMP=$(stat -c '%Y %s' "$LIB")
echo "reusing godot-cpp: $LIB"
echo "godot-cpp realpath: $(realpath "$LIB")"
echo "godot-cpp stamp: $LIB_STAMP"
echo "generated headers: $GEN"

run_step "Build unsanitized rp_sim" build_unsanitized_rp_sim

cat >"$REUSE" <<'EOF'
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

run_step "Configure" configure_asan
run_step "Build rules_core_tests" nice -n 19 cmake --build "$BUILD" --target rules_core_tests -j 2
run_step "Build rp_sim" nice -n 19 cmake --build "$BUILD" --target rp_sim -j 2
run_step "Build rp_sim_tests" nice -n 19 cmake --build "$BUILD" --target rp_sim_tests -j 2
run_step "godot-cpp was not rebuilt" guard_godot_cpp
run_step "Sanitizer flags linked" guard_flags
run_step "ctest" ctest --test-dir "$BUILD" -R '^(rules_core_tests|rp_sim_tests)$' --output-on-failure

PA_ASAN="$CELL_DIR/p_a_asan.jsonl"
PB_ASAN="$CELL_DIR/p_b_asan.jsonl"
PA_PLAIN="$CELL_DIR/p_a_unsanitized.jsonl"
PB_PLAIN="$CELL_DIR/p_b_unsanitized.jsonl"

run_step "P-A asan cell" run_cell p_a_asan "$BUILD/rp_sim" "$PA_ASAN" \
	--seed 1 --games 1000 --policy greedy \
	--cards game/data/cards/p_a --deck game/data/decks/p_a_full.json \
	--encounter game/data/encounters/p_a/e1_sparring_partner.json \
	--max-turns 200 --max-actions 10000

run_step "P-B asan cell" run_cell p_b_asan "$BUILD/rp_sim" "$PB_ASAN" \
	--seed 1 --games 1000 --policy greedy \
	--cards game/data/cards/p_b --deck game/data/decks/p_b_full.json \
	--run game/data/runs/p_b_run.json \
	--max-turns 200 --max-actions 10000

echo
echo "unsanitized binary: $UNSANITIZED"
echo "unsanitized realpath: $(realpath "$UNSANITIZED")"
run_step "P-A unsanitized cell" run_cell p_a_unsanitized "$UNSANITIZED" "$PA_PLAIN" \
	--seed 1 --games 1000 --policy greedy \
	--cards game/data/cards/p_a --deck game/data/decks/p_a_full.json \
	--encounter game/data/encounters/p_a/e1_sparring_partner.json \
	--max-turns 200 --max-actions 10000
run_step "P-B unsanitized cell" run_cell p_b_unsanitized "$UNSANITIZED" "$PB_PLAIN" \
	--seed 1 --games 1000 --policy greedy \
	--cards game/data/cards/p_b --deck game/data/decks/p_b_full.json \
	--run game/data/runs/p_b_run.json \
	--max-turns 200 --max-actions 10000
run_step "Compare P-A" compare_cells P-A "$PA_ASAN" "$PA_PLAIN"
run_step "Compare P-B" compare_cells P-B "$PB_ASAN" "$PB_PLAIN"

run_step "godot-cpp still unchanged" guard_godot_cpp
echo
echo "manual recipe only; do not add this to the default CI path"
