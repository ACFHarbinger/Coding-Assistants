#!/usr/bin/env bash
# Double-run the P-A E1 greedy replay on this machine and print its md5 (#37).
# This does not close the cross-machine gate: a second machine has not been run.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

# Binary lookup: RP_SIM if set, else this tree's game/build/rp_sim when it is
# executable, else the main checkout build when that is executable, else exit 1.
# A worktree with no build falls through to the main checkout. An archive or
# CI checkout that has built rp_sim uses its own binary.
MAIN_RP_SIM="/home/pkhunter/Repositories/Repo/Project-Rogue-Play/game/build/rp_sim"
if [[ -z "${RP_SIM:-}" ]]; then
    if [[ -x "$REPO_ROOT/game/build/rp_sim" ]]; then
        RP_SIM="$REPO_ROOT/game/build/rp_sim"
    elif [[ -x "$MAIN_RP_SIM" ]]; then
        RP_SIM="$MAIN_RP_SIM"
    else
        echo "Error: rp_sim binary not found or not executable" >&2
        exit 1
    fi
fi

GAMES="${GAMES:-50}"
CARDS="$REPO_ROOT/game/data/cards/p_a"
DECK="$REPO_ROOT/game/data/decks/p_a_full.json"
ENCOUNTER="$REPO_ROOT/game/data/encounters/p_a/e1_sparring_partner.json"
# Published run-A md5 of the 10,000-game E1 greedy cell in game/docs/ci/G2-P-A.md.
# Not a new measurement.
PUBLISHED_E1_GREEDY_MD5="5a9ea2ce3293360fe3ee8bda066d009f"

if [[ ! -x "$RP_SIM" ]]; then
    echo "Error: rp_sim binary not found or not executable at $RP_SIM" >&2
    echo "Build rp_sim first: cmake --build game/build --target rp_sim" >&2
    exit 1
fi

for path in "$CARDS" "$DECK" "$ENCOUNTER"; do
    if [[ ! -e "$path" ]]; then
        echo "Error: missing $path" >&2
        exit 1
    fi
done

prefix=()
if command -v taskset >/dev/null 2>&1; then
    prefix=(taskset -c 0)
fi

tmp="$(mktemp -d "${TMPDIR:-/tmp}/rp_cross_machine.XXXXXX")"
cleanup() {
    rm -rf "$tmp"
}
trap cleanup EXIT

run_cell() {
    "${prefix[@]}" nice -n 19 "$RP_SIM" \
        --seed 1 \
        --games "$GAMES" \
        --policy greedy \
        --cards "$CARDS" \
        --deck "$DECK" \
        --encounter "$ENCOUNTER"
}

run_cell >"$tmp/a.jsonl"
run_cell >"$tmp/b.jsonl"
cmp "$tmp/a.jsonl" "$tmp/b.jsonl"

md5="$(md5sum "$tmp/a.jsonl" | awk '{print $1}')"
echo "md5 ${md5}"
echo "Cross-machine gate is still open: a second machine has not been run."
echo "Second machine, from the repo root, published 10,000-game E1 greedy cell:"
echo "GAMES=10000 EXPECT_MD5=${PUBLISHED_E1_GREEDY_MD5} game/tools/bench/cross_machine_replay.sh"

if [[ -n "${EXPECT_MD5:-}" && "$md5" != "$EXPECT_MD5" ]]; then
    echo "Error: md5 ${md5} does not match EXPECT_MD5 ${EXPECT_MD5}" >&2
    exit 2
fi
