#!/usr/bin/env bash
# HOOK-001 first batch. Legacy P-A prefix, then model 1 and the default cells
# for models 2, 3b, and 4. Variants and model 5 run only when the [H] bars say so.
# Raw JSONL stays in HOOK001_OUT (default /tmp/hook001), not in the card catalogs.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
SIM="${RP_SIM:-$ROOT/game/build/rp_sim}"
OUT="${HOOK001_OUT:-/tmp/hook001}"
GAMES="${GAMES:-10000}"
EXAM_N="${EXAM_N:-1000}"
ANALYZER="$ROOT/game/tools/experiments/analyze_hook001.py"
CARDS="$ROOT/game/data/cards/hook001"
DECK="$ROOT/game/data/decks/hook001_combined.json"
RUN_FILE="$ROOT/game/data/runs/p_a_run.json"
BANK="$ROOT/game/data/fixtures/hook001_exams.json"
PARAMS="$ROOT/game/tools/experiments/hook001"
PA_CARDS="$ROOT/game/data/cards/p_a"
PA_DECK="$ROOT/game/data/decks/p_a_full.json"

mkdir -p "$OUT"
if [[ ! -x "$SIM" ]]; then
    echo "rp_sim is not executable at $SIM" >&2
    exit 1
fi

prefix=()
if command -v taskset >/dev/null 2>&1; then
    prefix=(taskset -c 0)
fi

run_sim() {
    "${prefix[@]}" nice -n 19 "$SIM" "$@"
}

# Byte-identical double run of an existing policy on the shipped P-A kit.
regress() {
    local policy="$1"
    local games="$2"
    local a="$OUT/reg_${policy}_a.jsonl"
    local b="$OUT/reg_${policy}_b.jsonl"
    if [[ ! -s "$a" || ! -s "$b" ]]; then
        run_sim --seed 1 --games "$games" --policy "$policy" \
            --cards "$PA_CARDS" --deck "$PA_DECK" --run "$RUN_FILE" \
            --max-turns 200 --max-actions 10000 >"$a"
        run_sim --seed 1 --games "$games" --policy "$policy" \
            --cards "$PA_CARDS" --deck "$PA_DECK" --run "$RUN_FILE" \
            --max-turns 200 --max-actions 10000 >"$b"
    fi
    cmp -s "$a" "$b"
    echo "regression ${policy} ${games} games byte-identical"
}

cell() {
    local model="$1"
    local params="$2"
    local policy="$3"
    local games="$4"
    local tag="${model}__${params}__${policy}"
    local out="$OUT/${tag}.jsonl"
    if [[ -s "$out" ]]; then
        echo "keep $tag"
        return 0
    fi
    local dec=()
    if [[ "$policy" == "greedy_both" ]]; then
        dec=(--decisions "$OUT/${tag}.decisions.jsonl")
    fi
    echo "run $tag games=$games"
    run_sim --hook-model "$model" --hook-params "$PARAMS/params_${params}.json" \
        --cards "$CARDS" --deck "$DECK" --run "$RUN_FILE" \
        --policy "$policy" --seed 1 --games "$games" \
        --max-turns 200 --max-actions 10000 \
        "${dec[@]}" >"$out"
}

exams() {
    local model="$1"
    local params="$2"
    local out="$OUT/${model}__${params}.exams.jsonl"
    if [[ -s "$out" ]]; then
        echo "keep exams ${model} ${params}"
        return 0
    fi
    echo "exams ${model} ${params}"
    run_sim --hook-model "$model" --hook-params "$PARAMS/params_${params}.json" \
        --cards "$CARDS" --deck "$DECK" \
        --exam-bank "$BANK" --exam-generate "$EXAM_N" \
        --seed 1 >"$out"
}

grid() {
    local model="$1"
    local params="$2"
    local games="$3"
    local policy
    for policy in random greedy greedy_meter greedy_stance greedy_both; do
        cell "$model" "$params" "$policy" "$games"
    done
}

verdict_of() {
    local model="$1"
    local params="$2"
    python3 "$ANALYZER" --dir "$OUT" | awk -v m="$model" -v p="$params" '$1=="VERDICT" && $2==m && $3==p { print $4 }'
}

echo "EXP-001 prefix (hook flags omitted)"
regress greedy_meter 1000
regress greedy_blind_strict 1000

echo "Model 1 control"
grid 1 m1 "$GAMES"
# Determinism of the new policies: the first 1000 rows of the 10k file must
# match a fresh 1000-game run.
for policy in greedy_stance greedy_both; do
    fresh="$OUT/det_1__m1__${policy}.jsonl"
    run_sim --hook-model 1 --hook-params "$PARAMS/params_m1.json" \
        --cards "$CARDS" --deck "$DECK" --run "$RUN_FILE" \
        --policy "$policy" --seed 1 --games 1000 \
        --max-turns 200 --max-actions 10000 >"$fresh"
    head -n 1000 "$OUT/1__m1__${policy}.jsonl" >"$OUT/prefix_${policy}.jsonl"
    cmp -s "$fresh" "$OUT/prefix_${policy}.jsonl"
    echo "model 1 ${policy} 1000-game prefix matches"
done

exams 1 m1
if ! python3 "$ANALYZER" --dir "$OUT" --check-bank; then
    echo "STOP: model 1 generated conflict is under 15%. Extend the exam bank before feed models." >&2
    exit 5
fi

echo "Default cells"
grid 2 m2_default "$GAMES"
grid 3b m3b_default "$GAMES"
grid 4 m4_default "$GAMES"
python3 "$ANALYZER" --dir "$OUT"

maybe_variant() {
    local model="$1"
    local params="$2"
    local reading
    reading="$(verdict_of "$model" "$params")"
    echo "reading ${model} ${params} -> ${reading}"
    case "$reading" in
        sharp|invisible|mixed)
            if [[ "$model" == "2" ]]; then
                grid 2 m2_mild "$GAMES"
                grid 2 m2_gain_only "$GAMES"
            fi
            ;;
        soft_fusion|invisible)
            if [[ "$model" == "3b" ]]; then
                grid 3b m3b_mild "$GAMES"
            fi
            ;;
        hook_dies|short_flips|climax_starved)
            if [[ "$model" == "4" ]]; then
                grid 4 m4_cheap "$GAMES"
                grid 4 m4_first_free "$GAMES"
            fi
            ;;
    esac
}

maybe_variant 2 m2_default
maybe_variant 3b m3b_default
maybe_variant 4 m4_default
# 3a is model 3's lock variant. Run it once the default 3b cell exists.
grid 3a m3a_lock "$GAMES"

mapfile -t pending < <(python3 "$ANALYZER" --dir "$OUT" | awk '$1=="VERDICT" && ($4=="needs_exams" || $4=="candidate") { print $2, $3 }')
for item in "${pending[@]:-}"; do
    [[ -n "$item" ]] || continue
    exams $item
done

working2="$(python3 "$ANALYZER" --dir "$OUT" | awk '$1=="VERDICT" && $2=="2" && $4=="working" { print $3; exit }')"
working3="$(python3 "$ANALYZER" --dir "$OUT" | awk '$1=="VERDICT" && $2=="3b" && $4=="working" { print $3; exit }')"
if [[ -n "$working2" && -n "$working3" ]]; then
    echo "Model 5: working 2=${working2} and 3b=${working3}"
    # m5_default stays the EXP-005 cell. The adopted baseline is m5_g5.
    # Owner decision 2026-11-13.
    grid 5 m5_default "$GAMES"
    exams 5 m5_default
    reading="$(verdict_of 5 m5_default)"
    if [[ "$reading" != "collapse" && "$reading" != "skills_fail" && "$reading" != "sharp" ]]; then
        grid 5 m5_mild "$GAMES"
        grid 5 m5_4mild "$GAMES"
        exams 5 m5_mild
        exams 5 m5_4mild
    fi
else
    echo "Model 5 refused: need a working model 2 cell and a working model 3b cell."
fi

python3 "$ANALYZER" --dir "$OUT" --report "$OUT/EXP-004-hook001-models.md" --check-bank
echo "report $OUT/EXP-004-hook001-models.md"
