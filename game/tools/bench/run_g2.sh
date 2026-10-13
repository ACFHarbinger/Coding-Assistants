#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
RP_SIM="${RP_SIM:-$REPO_ROOT/game/build/rp_sim}"

if [[ ! -x "$RP_SIM" ]]; then
    echo "Error: rp_sim binary not found or not executable at $RP_SIM" >&2
    echo "Build rp_sim first: cmake --build game/build --target rp_sim" >&2
    exit 1
fi

TMP_DIR="$(mktemp -d /tmp/rp_g2_bench.XXXXXX)"
cleanup() {
    rm -rf "$TMP_DIR"
}
trap cleanup EXIT

echo "=== Gate G2 Verification ==="
echo "Binary: $RP_SIM"

# Machine info
CPU_MODEL=$(grep "model name" /proc/cpuinfo | head -n 1 | cut -d: -f2 | xargs || echo "Unknown CPU")
CPU_COUNT=$(nproc || echo "1")
echo "CPU: $CPU_MODEL ($CPU_COUNT cores)"

# 1. Determinism check: greedy policy
echo ""
echo "--- 1. Determinism: greedy policy (3 runs, 200 games, seed 1) ---"
"$RP_SIM" --seed 1 --games 200 --policy greedy > "$TMP_DIR/greedy_1.jsonl"
"$RP_SIM" --seed 1 --games 200 --policy greedy > "$TMP_DIR/greedy_2.jsonl"
"$RP_SIM" --seed 1 --games 200 --policy greedy > "$TMP_DIR/greedy_3.jsonl"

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
"$RP_SIM" --seed 1 --games 200 --policy random > "$TMP_DIR/random_1.jsonl"
"$RP_SIM" --seed 1 --games 200 --policy random > "$TMP_DIR/random_2.jsonl"
"$RP_SIM" --seed 1 --games 200 --policy random > "$TMP_DIR/random_3.jsonl"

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
echo "--- 3. Throughput: 1,000 games on 1 CPU core (taskset -c 0, greedy policy) ---"
GAMES=1000
START=$(date +%s.%N)
taskset -c 0 "$RP_SIM" --seed 1 --games "$GAMES" --policy greedy > /dev/null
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
