#!/usr/bin/env bash
# EXP-001 rerun: meter-aware (greedy_meter) against two meter-blind baselines
# on the P-A deck — greedy_blind (damage+block, band effects visible through
# the real probe) and greedy_blind_strict (Allure pinned to the Neutral band
# in the probe, threshold listeners silent). 10,000 seeded games per
# condition, then analysis.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
RP_SIM="${RP_SIM:-$REPO_ROOT/game/build/rp_sim}"
OUT_DIR="${OUT_DIR:-/tmp/rp11a}"
GAMES="${GAMES:-10000}"
SEED="${SEED:-1}"
CARDS="$REPO_ROOT/game/data/cards/p_a"
DECK="$REPO_ROOT/game/data/decks/p_a_full.json"
RUN_FILE="$REPO_ROOT/game/data/runs/p_a_run.json"
ELITE="$REPO_ROOT/game/data/encounters/p_a/elite_rival_adept.json"

if [[ ! -x "$RP_SIM" ]]; then
    echo "Build rp_sim first: cmake --build game/build --target rp_sim" >&2
    exit 1
fi
mkdir -p "$OUT_DIR"

common=(--cards "$CARDS" --deck "$DECK")
run_one() {
    taskset -c 0 nice -n 19 "$RP_SIM" --seed "$SEED" --games "$GAMES" "$@"
}

echo "=== EXP-001: greedy_meter vs greedy_blind / greedy_blind_strict ($GAMES games, seed $SEED) ==="
run_one --policy greedy_blind "${common[@]}" --run "$RUN_FILE" > "$OUT_DIR/blind_run.jsonl"
run_one --policy greedy_meter "${common[@]}" --run "$RUN_FILE" \
    --decisions "$OUT_DIR/meter_run_decisions.jsonl" > "$OUT_DIR/meter_run.jsonl"
run_one --policy greedy_blind_strict "${common[@]}" --run "$RUN_FILE" > "$OUT_DIR/strict_run.jsonl"
run_one --policy greedy_blind "${common[@]}" --encounter "$ELITE" > "$OUT_DIR/blind_elite.jsonl"
run_one --policy greedy_meter "${common[@]}" --encounter "$ELITE" \
    --decisions "$OUT_DIR/meter_elite_decisions.jsonl" > "$OUT_DIR/meter_elite.jsonl"
run_one --policy greedy_blind_strict "${common[@]}" --encounter "$ELITE" > "$OUT_DIR/strict_elite.jsonl"

# Determinism spot check: the first $SPOT games must reproduce exactly.
SPOT=1000
if (( GAMES < SPOT )); then
    SPOT=$GAMES
fi
declare -A PREFIX=( [greedy_meter]=meter [greedy_blind_strict]=strict )
for policy in greedy_meter greedy_blind_strict; do
    prefix="${PREFIX[$policy]}"
    run_one --policy "$policy" --games "$SPOT" "${common[@]}" --run "$RUN_FILE" > "$OUT_DIR/${prefix}_rerun.jsonl"
    if ! head -"$SPOT" "$OUT_DIR/${prefix}_run.jsonl" | cmp -s - "$OUT_DIR/${prefix}_rerun.jsonl"; then
        echo "FAIL: $policy rerun diverges" >&2
        exit 1
    fi
    echo "PASS: $policy rerun is byte-identical on the first $SPOT games."
done

python3 "$REPO_ROOT/game/tools/experiments/analyze_exp001.py" --dir "$OUT_DIR" --cards "$CARDS"
