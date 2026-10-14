#!/usr/bin/env python3
"""EXP-001 analysis: meter-aware greedy against two meter-blind baselines.

greedy_meter is compared with greedy_blind (damage+block; band-amplified
damage and threshold effects still land inside its real-state probe) and with
greedy_blind_strict (probe state has Allure pinned to the Neutral band, so
band conditions never hold and threshold listeners never fire).

Reads the output files produced by run_exp001.sh (or overridden with --dir)
and prints the metrics block that game/docs/experiments/EXP-001.md records:
win rates and the paired 95% interval on the difference per baseline, the
same-state decision-divergence rate per baseline, and the Allure cards that
most and least change the bot's choices.
"""

import argparse
import json
from pathlib import Path

ALLURE_EFFECT = "allure"


def load_rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def run_won(row):
    return row["fights_won"] == row["fight_count"]


def fight_won(row):
    return row["outcome"] == "win"


def paired_stats(blind_rows, meter_rows, key_won):
    """Paired win-rate difference with a normal-approximation 95% interval."""
    by_seed_blind = {r["seed"]: r for r in blind_rows}
    if not blind_rows or len(by_seed_blind) != len(blind_rows):
        raise ValueError("blind rows must contain unique seeds and be nonempty")
    meter_seeds = [r["seed"] for r in meter_rows]
    if len(set(meter_seeds)) != len(meter_seeds) or set(meter_seeds) != set(by_seed_blind):
        raise ValueError("conditions must contain the same unique seeds")
    n = 0
    blind_wins = meter_wins = 0
    b = 0  # blind wins, meter loses
    c = 0  # meter wins, blind loses
    for row in meter_rows:
        other = by_seed_blind.get(row["seed"])
        if other is None:
            continue
        n += 1
        meter_won = key_won(row)
        blind_won = key_won(other)
        blind_wins += int(blind_won)
        meter_wins += int(meter_won)
        if blind_won and not meter_won:
            b += 1
        elif meter_won and not blind_won:
            c += 1
    p_meter = meter_wins / n
    p_blind = blind_wins / n
    diff = p_meter - p_blind
    if n and (b + c) - (b - c) ** 2 / n > 0:
        se = ((b + c) - (b - c) ** 2 / n) ** 0.5 / n
    else:
        se = 0.0
    return {
        "n": n,
        "p_blind": p_blind,
        "p_meter": p_meter,
        "diff": diff,
        "ci95": (diff - 1.96 * se, diff + 1.96 * se),
        "discordant_blind_only": b,
        "discordant_meter_only": c,
    }


def decision_stats(decision_rows, differs_field):
    total = 0
    differs = 0
    per_card = {}
    allure_when_diverging = 0
    for row in decision_rows:
        total += 1
        if row.get(differs_field):
            differs += 1
            card = row.get("card_id") or "end_turn"
            per_card[card] = per_card.get(card, 0) + 1
            if row.get("allure", 0) > 0:
                allure_when_diverging += 1
    return {
        "decisions": total,
        "differs": differs,
        "rate": differs / total if total else 0.0,
        "per_card": per_card,
        "allure_pos_when_diverging": allure_when_diverging,
    }


def allure_cards(cards_dir):
    cards = set()
    for path in sorted(Path(cards_dir).glob("*.json")):
        definition = json.loads(path.read_text())
        for effect in definition.get("effects", []):
            if effect.get("type") == ALLURE_EFFECT:
                cards.add(definition["id"])
                break
    return cards


def card_ranking(per_card, allure_set):
    ranked = sorted(
        ((card, per_card.get(card, 0)) for card in allure_set),
        key=lambda item: (-item[1], item[0]),
    )
    return ranked


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", default="/tmp/rp11a")
    parser.add_argument("--cards", default="game/data/cards/p_a")
    args = parser.parse_args()
    base = Path(args.dir)

    conditions = {
        "run": ("_run.jsonl", "meter_run_decisions.jsonl", run_won),
        "elite": ("_elite.jsonl", "meter_elite_decisions.jsonl", fight_won),
    }
    report = {}
    for name, (suffix, dec_f, won_fn) in conditions.items():
        meter_rows = load_rows(base / ("meter" + suffix))
        decisions = load_rows(base / dec_f)
        comparisons = {}
        for baseline in ("blind", "strict"):
            baseline_rows = load_rows(base / (baseline + suffix))
            comparisons[baseline] = {
                "wins": paired_stats(baseline_rows, meter_rows, won_fn),
                "decisions": decision_stats(
                    decisions,
                    "differs_from_blind" if baseline == "blind" else "differs_from_strict",
                ),
            }
        report[name] = comparisons

    allure_set = allure_cards(args.cards)
    ranking = {
        name: {
            baseline: card_ranking(report[name][baseline]["decisions"]["per_card"], allure_set)
            for baseline in report[name]
        }
        for name in report
    }

    out = {
        "report": report,
        "allure_card_ranking": ranking,
        "allure_cards": sorted(allure_set),
    }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
