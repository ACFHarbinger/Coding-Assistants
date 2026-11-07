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
# be a sanitizer finding. Refuse to configure this tree. The compile step does
# not run cmake_check_build_system, so a missed input cannot fetch godot-cpp.
build_unsanitized_rp_sim() {
	local build_dir="$ROOT/game/build"
	local reasons before after generated_stamp="" lib_before dry=""
	if [[ ! -f "$build_dir/CMakeCache.txt" ]]; then
		echo "prerequisite: $build_dir is not configured (no CMakeCache.txt)."
		echo "The unsanitized compare needs rp_sim built from these sources."
		echo "This recipe will not configure game/build, because that fetches godot-cpp."
		echo "Configure that tree, then re-run just sanitizers."
		return 1
	fi
	if ! reasons=$(python3 - "$build_dir" 2>&1 <<'PY'
import re
import sys
from pathlib import Path

build = Path(sys.argv[1])
cache = (build / "CMakeCache.txt").read_text(encoding="utf-8", errors="replace")
generator = ""
match = re.search(r"^CMAKE_GENERATOR:INTERNAL=(.*)$", cache, re.M)
if match:
    generator = match.group(1).strip()


def resolve(raw):
    path = Path(raw)
    if not path.is_absolute():
        path = build / path
    return path


def makefile_depends():
    listed = build / "CMakeFiles" / "Makefile.cmake"
    if not listed.is_file():
        raise SystemExit("missing CMakeFiles/Makefile.cmake regeneration dependencies")
    text = listed.read_text(encoding="utf-8", errors="replace")
    found = re.search(r"set\(CMAKE_MAKEFILE_DEPENDS(.*?)\)", text, re.S)
    if not found:
        raise SystemExit("missing CMAKE_MAKEFILE_DEPENDS")
    return re.findall(r'"([^"]*)"', found.group(1))


def ninja_depends():
    ninja = build / "build.ninja"
    if not ninja.is_file():
        raise SystemExit("missing build.ninja regeneration edge")
    lines = ninja.read_text(encoding="utf-8", errors="replace").splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.startswith("build build.ninja:") and "RERUN_CMAKE" in line:
            start = index
            break
    if start is None:
        raise SystemExit("missing ninja RERUN_CMAKE edge")
    chunks = []
    for line in lines[start:]:
        piece = line.strip()
        continued = piece.endswith("$")
        if continued:
            piece = piece[:-1].strip()
        chunks.append(piece)
        if not continued:
            break
    joined = " ".join(chunks)
    joined = re.sub(r"^build build\.ninja:\s+RERUN_CMAKE\s*", "", joined)
    deps = []
    for token in joined.split():
        if token in {"|", "||"}:
            continue
        if token.startswith("$"):
            raise SystemExit(f"unexpanded ninja regeneration input {token}")
        deps.append(token)
    if not deps:
        raise SystemExit("ninja RERUN_CMAKE edge has no inputs")
    return deps


def expand_glob(kind, list_dirs, pattern):
    parts = Path(pattern).parts
    wild = None
    for index, part in enumerate(parts):
        if any(mark in part for mark in "*?["):
            wild = index
            break
    if wild is None:
        path = Path(pattern)
        return [str(path)] if path.exists() else []
    if wild != len(parts) - 1:
        raise SystemExit(f"unparsed glob pattern {pattern}")
    base = Path(*parts[:wild])
    name = parts[-1]
    if not base.is_dir():
        found = []
    elif kind == "GLOB_RECURSE":
        found = list(base.rglob(name))
    else:
        found = list(base.glob(name))
    if list_dirs == "false":
        found = [path for path in found if path.is_file()]
    return sorted(str(path) for path in found)


def glob_reasons():
    recorded = build / "CMakeFiles" / "VerifyGlobs.cmake"
    if not recorded.is_file():
        return []
    text = recorded.read_text(encoding="utf-8", errors="replace")
    blocks = re.findall(
        r'file\((GLOB(?:_RECURSE)?)\s+NEW_GLOB\s+LIST_DIRECTORIES\s+(true|false)\s+"([^"]+)"\)\s*'
        r"set\(OLD_GLOB(.*?)\)",
        text,
        re.S,
    )
    if "file(GLOB" in text and not blocks:
        raise SystemExit("could not parse CMakeFiles/VerifyGlobs.cmake")
    reasons = []
    for kind, list_dirs, pattern, old_body in blocks:
        old = re.findall(r'"([^"]*)"', old_body)
        new = expand_glob(kind, list_dirs, pattern)
        if new != old:
            reasons.append(f"would reconfigure: glob mismatch {pattern}")
    return reasons


if generator == "Unix Makefiles":
    generated = build / "Makefile"
    depends = makefile_depends
elif generator == "Ninja":
    generated = build / "build.ninja"
    depends = ninja_depends
else:
    raise SystemExit(f"unsupported CMAKE_GENERATOR {generator or '(missing)'}")
if not generated.is_file():
    raise SystemExit(f"missing generated build file {generated}")
stamp = generated.stat().st_mtime
for raw in depends():
    path = resolve(raw)
    if path == generated:
        continue
    if not path.is_file():
        print(f"would reconfigure: missing {path}")
    elif path.stat().st_mtime > stamp:
        print(f"would reconfigure: {path}")
for reason in glob_reasons():
    print(reason)
PY
	); then
		echo "prerequisite: could not read regeneration dependencies."
		echo "$reasons"
		echo "This recipe will not configure game/build, because that fetches godot-cpp."
		return 1
	fi
	if [[ -n "$reasons" ]]; then
		echo "prerequisite: building rp_sim would reconfigure game/build and can compile godot-cpp."
		echo "Reconfigure that tree yourself, then re-run just sanitizers."
		echo "$reasons"
		return 1
	fi
	if [[ -z "${LIB:-}" || ! -f "$LIB" ]]; then
		echo "prerequisite: no libgodot-cpp*.a under $build_dir/bin."
		echo "Refusing to fetch or build godot-cpp."
		return 1
	fi
	generated_stamp=$(python3 - "$build_dir" <<'PY'
import hashlib
import sys
from pathlib import Path

build = Path(sys.argv[1])
digest = hashlib.sha256()
for name in (
    "Makefile",
    "build.ninja",
    "CMakeCache.txt",
    "CMakeFiles/cmake.verify_globs",
    "CMakeFiles/cmake.check_cache",
):
    path = build / name
    digest.update(name.encode())
    if path.is_file():
        stat = path.stat()
        digest.update(str(stat.st_mtime_ns).encode())
        digest.update(str(stat.st_size).encode())
    else:
        digest.update(b"-")
print(digest.hexdigest())
PY
	) || return 1
	echo "unsanitized regeneration inputs are current"
	lib_before=$(stat -c '%Y %s' "$LIB")
	generator=$(sed -n 's/^CMAKE_GENERATOR:INTERNAL=//p' "$build_dir/CMakeCache.txt")
	if [[ "$generator" == "Unix Makefiles" ]]; then
		if [[ ! -f "$build_dir/CMakeFiles/Makefile2" ]]; then
			echo "prerequisite: $build_dir/CMakeFiles/Makefile2 is missing."
			echo "This recipe will not configure game/build, because that fetches godot-cpp."
			return 1
		fi
		# dir/all does not depend on cmake_check_build_system, so make cannot
		# re-run cmake or VerifyGlobs.cmake for this target.
		nice -n 19 make -C "$build_dir" -f CMakeFiles/Makefile2 -j 2 CMakeFiles/rp_sim.dir/all || return 1
	elif [[ "$generator" == "Ninja" ]]; then
		if ! dry=$(ninja -C "$build_dir" -n rp_sim 2>&1); then
			echo "$dry"
			return 1
		fi
		if grep -E -q 'regenerate-during-build|check-build-system|VerifyGlobs|Re-running CMake' <<<"$dry"; then
			echo "prerequisite: ninja would reconfigure game/build and can compile godot-cpp."
			echo "Reconfigure that tree yourself, then re-run just sanitizers."
			echo "$dry"
			return 1
		fi
		nice -n 19 ninja -C "$build_dir" -j 2 rp_sim || return 1
	else
		echo "prerequisite: unsupported CMAKE_GENERATOR ${generator:-missing}."
		return 1
	fi
	before=$(python3 - "$build_dir" <<'PY'
import hashlib
import sys
from pathlib import Path

build = Path(sys.argv[1])
digest = hashlib.sha256()
for name in (
    "Makefile",
    "build.ninja",
    "CMakeCache.txt",
    "CMakeFiles/cmake.verify_globs",
    "CMakeFiles/cmake.check_cache",
):
    path = build / name
    digest.update(name.encode())
    if path.is_file():
        stat = path.stat()
        digest.update(str(stat.st_mtime_ns).encode())
        digest.update(str(stat.st_size).encode())
    else:
        digest.update(b"-")
print(digest.hexdigest())
PY
	) || return 1
	if [[ "$before" != "$generated_stamp" ]]; then
		echo "game/build was reconfigured while building unsanitized rp_sim"
		return 1
	fi
	after=$(stat -c '%Y %s' "$LIB")
	if [[ "$lib_before" != "$after" ]]; then
		echo "godot-cpp library changed while building unsanitized rp_sim ($lib_before -> $after)"
		return 1
	fi
	if [[ ! -x "$UNSANITIZED" ]]; then
		echo "prerequisite: $UNSANITIZED is missing or not executable after the rp_sim build"
		return 1
	fi
	echo "unsanitized rp_sim built from the current sources: $UNSANITIZED"
	echo "unsanitized mtime: $(stat -c '%y' "$UNSANITIZED")"
	echo "godot-cpp stamp unchanged ($lib_before)"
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
