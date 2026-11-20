#!/usr/bin/env bash
# Double-run a short prefix of each existing policy on the P-A run and cmp
# the two stdout files. Default is 2 games. Not an EXP-002 verdict.
# Binary lookup: RP_SIM if set, else this tree's linux-release preset binary,
# else a legacy game/build/rp_sim, else the main checkout build, else exit 1.
# A worktree with no build falls through to the main checkout. An archive or
# CI checkout that has built rp_sim uses its own binary.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"

MAIN_RP_SIM="/home/pkhunter/Repositories/Repo/Project-Rogue-Play/game/build/rp_sim"
if [[ -z "${RP_SIM:-}" ]]; then
    if [[ -x "$REPO_ROOT/game/build/linux-release/rp_sim" ]]; then
        RP_SIM="$REPO_ROOT/game/build/linux-release/rp_sim"
    elif [[ -x "$REPO_ROOT/game/build/rp_sim" ]]; then
        RP_SIM="$REPO_ROOT/game/build/rp_sim"
    elif [[ -x "$MAIN_RP_SIM" ]]; then
        RP_SIM="$MAIN_RP_SIM"
    else
        echo "Error: rp_sim binary not found or not executable" >&2
        exit 1
    fi
fi

GAMES="${GAMES:-2}"
if ! [[ "$GAMES" =~ ^[1-9][0-9]*$ ]]; then
    echo "Error: GAMES must be a positive integer" >&2
    exit 1
fi

if [[ ! -x "$RP_SIM" ]]; then
    echo "Error: rp_sim binary not found or not executable at $RP_SIM" >&2
    exit 1
fi

CARDS="$REPO_ROOT/game/data/cards/p_a"
DECK="$REPO_ROOT/game/data/decks/p_a_full.json"
RUN_FILE="$REPO_ROOT/game/data/runs/p_a_run.json"

prefix=()
if command -v taskset >/dev/null 2>&1; then
    prefix=(taskset -c 0)
fi

tmp="$(mktemp -d "${TMPDIR:-/tmp}/rp_policy_prefix.XXXXXX")"
cleanup() {
    rm -rf "$tmp"
}
trap cleanup EXIT

policies=(random greedy greedy_blind greedy_meter greedy_blind_strict)

run_once() {
    local policy="$1"
    local out="$2"
    "${prefix[@]}" nice -n 19 "$RP_SIM" \
        --seed 1 \
        --games "$GAMES" \
        --policy "$policy" \
        --cards "$CARDS" \
        --deck "$DECK" \
        --run "$RUN_FILE" \
        --max-turns 200 \
        --max-actions 10000 \
        >"$out"
}

for policy in "${policies[@]}"; do
    run_once "$policy" "$tmp/a.jsonl"
    run_once "$policy" "$tmp/b.jsonl"
    if ! cmp -s "$tmp/a.jsonl" "$tmp/b.jsonl"; then
        echo "FAIL: policy ${policy} diverges" >&2
        exit 1
    fi
    md5="$(md5sum "$tmp/a.jsonl" | awk '{print $1}')"
    echo "policy ${policy} md5 ${md5}"
done

echo "Policy prefix cmp only. 1000-game prefix was not run. Not an EXP-002 verdict."
