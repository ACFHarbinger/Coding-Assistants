#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
RP_SIM="${RP_SIM:-$REPO_ROOT/game/build/rp_sim}"

# Card source and encounter are arguments (env overrides), defaulting to the
# P-A deck and the E1 encounter.
CARDS_DIR="${CARDS_DIR:-$REPO_ROOT/game/data/cards/p_a}"
DECK="${DECK:-$REPO_ROOT/game/data/decks/p_a_full.json}"
ENCOUNTER="${ENCOUNTER:-$REPO_ROOT/game/data/encounters/p_a/e1_sparring_partner.json}"
RUN="${RUN:-}"
GAMES="${GAMES:-1000}"

if [[ ! -x "$RP_SIM" ]]; then
    echo "Error: rp_sim binary not found or not executable at $RP_SIM" >&2
    echo "Build rp_sim first: cmake --build game/build --target rp_sim" >&2
    exit 1
fi

if [[ -n "$RUN" ]]; then
    SIM_ARGS=(--cards "$CARDS_DIR" --deck "$DECK" --run "$RUN")
else
    SIM_ARGS=(--cards "$CARDS_DIR" --deck "$DECK" --encounter "$ENCOUNTER")
fi

TMP_DIR="$(mktemp -d /tmp/rp_g2_bench.XXXXXX)"
cleanup() {
    rm -rf "$TMP_DIR"
}
trap cleanup EXIT

echo "=== Gate G2 Verification ==="
echo "Binary: $RP_SIM"
echo "Cards: $CARDS_DIR (+ $DECK)"
echo "Encounter: $ENCOUNTER"

# Machine info
CPU_MODEL=$(grep "model name" /proc/cpuinfo | head -n 1 | cut -d: -f2 | xargs || echo "Unknown CPU")
CPU_COUNT=$(nproc || echo "1")
echo "CPU: $CPU_MODEL ($CPU_COUNT cores)"

# 1. Determinism check: greedy policy
echo ""
echo "--- 1. Determinism: greedy policy (3 runs, 200 games, seed 1) ---"
"$RP_SIM" --seed 1 --games 200 --policy greedy "${SIM_ARGS[@]}" > "$TMP_DIR/greedy_1.jsonl"
"$RP_SIM" --seed 1 --games 200 --policy greedy "${SIM_ARGS[@]}" > "$TMP_DIR/greedy_2.jsonl"
"$RP_SIM" --seed 1 --games 200 --policy greedy "${SIM_ARGS[@]}" > "$TMP_DIR/greedy_3.jsonl"

if ! cmp -s "$TMP_DIR/greedy_1.jsonl" "$TMP_DIR/greedy_2.jsonl"; then
    echo "FAIL: greedy run 1 and run 2 differ!" >&2
    diff -u "$TMP_DIR/greedy_1.jsonl" "$TMP_DIR/greedy_2.jsonl" | head -n 20 >&2
    exit 1
fi

if ! cmp -s "$TMP_DIR/greedy_2.jsonl" "$TMP_DIR/greedy_3.jsonl"; then
    echo "FAIL: greedy run 2 and run 3 differ!" >&2
    diff -u "$TMP_DIR/greedy_2.jsonl" "$TMP_DIR/greedy_3.jsonl" | head -n 20 >&2
    exit 1
fi
echo "PASS: greedy runs 1, 2, and 3 are byte-identical."

# 2. Determinism check: random policy
echo ""
echo "--- 2. Determinism: random policy (3 runs, 200 games, seed 1) ---"
"$RP_SIM" --seed 1 --games 200 --policy random "${SIM_ARGS[@]}" > "$TMP_DIR/random_1.jsonl"
"$RP_SIM" --seed 1 --games 200 --policy random "${SIM_ARGS[@]}" > "$TMP_DIR/random_2.jsonl"
"$RP_SIM" --seed 1 --games 200 --policy random "${SIM_ARGS[@]}" > "$TMP_DIR/random_3.jsonl"

if ! cmp -s "$TMP_DIR/random_1.jsonl" "$TMP_DIR/random_2.jsonl"; then
    echo "FAIL: random run 1 and run 2 differ!" >&2
    diff -u "$TMP_DIR/random_1.jsonl" "$TMP_DIR/random_2.jsonl" | head -n 20 >&2
    exit 1
fi

if ! cmp -s "$TMP_DIR/random_2.jsonl" "$TMP_DIR/random_3.jsonl"; then
    echo "FAIL: random run 2 and run 3 differ!" >&2
    diff -u "$TMP_DIR/random_2.jsonl" "$TMP_DIR/random_3.jsonl" | head -n 20 >&2
    exit 1
fi
echo "PASS: random runs 1, 2, and 3 are byte-identical."

# 3. Throughput check on a single CPU core
echo ""
echo "--- 3. Throughput: $GAMES games on 1 CPU core (taskset -c 0, greedy policy) ---"
START=$(date +%s.%N)
taskset -c 0 nice -n 19 "$RP_SIM" --seed 1 --games "$GAMES" --policy greedy "${SIM_ARGS[@]}" > /dev/null
END=$(date +%s.%N)

awk -v s="$START" -v e="$END" -v g="$GAMES" 'BEGIN {
    elapsed = e - s;
    if (elapsed <= 0) elapsed = 0.0001;
    gpm = (g * 60.0) / elapsed;
    gps = g / elapsed;
    printf "Elapsed time: %.4f seconds (%d games)\n", elapsed, g;
    printf "Throughput:   %.1f games/min (%.1f games/sec)\n", gpm, gps;
    if (gpm >= 1000.0) {
        printf "GATE G2 PASS: Throughput %.1f games/min >= 1,000 games/min gate.\n", gpm;
    } else {
        printf "GATE G2 FAIL: Throughput %.1f games/min < 1,000 games/min gate.\n", gpm;
        exit 1;
    }
}'

echo ""
echo "=== Local sample checks: PASS; full G2 still needs cross-machine replay verification ==="
