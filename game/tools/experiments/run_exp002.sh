#!/usr/bin/env bash
# EXP-002 beam prefix. Not a verdict. Does not run MCTS.
# Refuses GAMES above 2 unless EXP002_ALLOW_GRID=1, so a 10,000-seed grid
# cannot start by accident. This script does not run that grid.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

# Prefer the main checkout binary when it is present so a worktree can run
# without its own build. Same resolution as game/tools/bench/cross_machine_replay.sh.
MAIN_RP_SIM="/home/pkhunter/Repositories/Repo/Project-Rogue-Play/game/build/rp_sim"
if [[ -z "${RP_SIM:-}" ]]; then
    if [[ -f "$MAIN_RP_SIM" ]]; then
        RP_SIM="$MAIN_RP_SIM"
    else
        RP_SIM="$REPO_ROOT/game/build/rp_sim"
    fi
fi

if [[ -z "${GAMES:-}" ]]; then
    echo "GAMES is required. The 10,000-seed grid was not run." >&2
    exit 1
fi

if [[ ! "$GAMES" =~ ^[1-9][0-9]*$ ]]; then
    echo "GAMES must be a positive integer. The 10,000-seed grid was not run." >&2
    exit 1
fi

# Checked before the binary so a refused grid does not require rp_sim.
if (( GAMES > 2 )) && [[ "${EXP002_ALLOW_GRID:-}" != "1" ]]; then
    echo "The 10,000-seed measurement was not run and is not a verdict." >&2
    exit 2
fi

if [[ ! -e "$RP_SIM" || ! -x "$RP_SIM" ]]; then
    echo "Error: rp_sim binary not found or not executable at $RP_SIM" >&2
    exit 1
fi

prefix=()
if command -v taskset >/dev/null 2>&1; then
    prefix=(taskset -c 0)
fi

"${prefix[@]}" nice -n 19 "$RP_SIM" \
    --seed 1 \
    --games "$GAMES" \
    --search beam \
    --cards "$REPO_ROOT/game/data/cards/p_a" \
    --deck "$REPO_ROOT/game/data/decks/p_a_full.json" \
    --run "$REPO_ROOT/game/data/runs/p_a_run.json" \
    --max-turns 200 \
    --max-actions 10000

echo "EXP-002 beam prefix only. Not a verdict. The 10,000-seed grid was not run." >&2
