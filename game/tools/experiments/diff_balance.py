#!/usr/bin/env python3
"""Diff two rp_sim game JSONL files (EXP-003). Standard library only.

Prints win rate and mean end HP for each file, then nearest-rank end-HP
percentiles (p10, p50, p90) of the same end-HP value. When both files have
a seed field and the seeds match, also prints the paired difference (second
file minus first) of win rate, mean end HP, and those percentiles. Exits 2
when the absolute win-rate difference exceeds --threshold (default 0.05, a
proposal; §6 does not set it). Percentiles do not affect the exit code.
Exits 1 on malformed input, an empty file, or a seed mismatch. Does not
read a decisions stream, does not compute HP-loss, and does not report
wall-clock time.
"""

import argparse
import json
import sys
from pathlib import Path

# Proposal only. Roadmap §6 does not give a win-rate threshold.
DEFAULT_THRESHOLD = 0.05


class InputError(Exception):
    pass


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _end_hp(row):
    if "player_hp_end" in row:
        return row["player_hp_end"]
    if "hp_end" in row:
        return row["hp_end"]
    return None


def load_games(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(str(exc)) from exc
    rows = []
    saw_seed = False
    saw_no_seed = False
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise InputError(f"{path}:{line_no}: malformed JSON") from exc
        if not isinstance(row, dict):
            raise InputError(f"{path}:{line_no}: row is not an object")
        if "outcome" not in row or not isinstance(row["outcome"], str):
            raise InputError(f"{path}:{line_no}: missing outcome")
        hp = _end_hp(row)
        if not _is_number(hp):
            raise InputError(f"{path}:{line_no}: missing player_hp_end")
        has_seed = "seed" in row
        seed = None
        if has_seed:
            seed = row["seed"]
            if isinstance(seed, bool) or not isinstance(seed, int):
                raise InputError(f"{path}:{line_no}: seed is not an integer")
            saw_seed = True
        else:
            saw_no_seed = True
        rows.append({"outcome": row["outcome"], "hp": hp, "seed": seed, "has_seed": has_seed})
    if not rows:
        raise InputError(f"{path}: empty")
    if saw_seed and saw_no_seed:
        raise InputError(f"{path}: seed field is present on some rows only")
    if saw_seed and len({row["seed"] for row in rows}) != len(rows):
        raise InputError(f"{path}: duplicate seed")
    return rows


def _nearest_rank(ordered, percent):
    """Index ceil(percent/100 * n) - 1, clamped to 0..n-1."""
    count = len(ordered)
    index = (percent * count + 99) // 100 - 1
    if index < 0:
        index = 0
    elif index >= count:
        index = count - 1
    return ordered[index]


def _fmt_number(value):
    if isinstance(value, float) and not value.is_integer():
        return f"{value:.6f}"
    return str(int(value))


def summarize(rows):
    games = len(rows)
    wins = sum(1 for row in rows if row["outcome"] == "win")
    ordered = sorted(row["hp"] for row in rows)
    return {
        "games": games,
        "win_rate": wins / games,
        "mean_hp": sum(ordered) / games,
        "p10": _nearest_rank(ordered, 10),
        "p50": _nearest_rank(ordered, 50),
        "p90": _nearest_rank(ordered, 90),
    }


def paired_delta(previous, current):
    by_seed = {row["seed"]: row for row in current}
    games = len(previous)
    win_delta = 0
    hp_delta = 0.0
    for row in previous:
        other = by_seed[row["seed"]]
        win_delta += int(other["outcome"] == "win") - int(row["outcome"] == "win")
        hp_delta += other["hp"] - row["hp"]
    return win_delta / games, hp_delta / games


def _print_file(path, summary):
    print(
        f"{path}: games={summary['games']} "
        f"win_rate={summary['win_rate']:.6f} "
        f"mean_hp={summary['mean_hp']:.6f}"
    )


def _print_percentiles(summary):
    print(
        f"end_hp_p10 {_fmt_number(summary['p10'])} "
        f"end_hp_p50 {_fmt_number(summary['p50'])} "
        f"end_hp_p90 {_fmt_number(summary['p90'])}"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Diff win rate and mean end HP between two rp_sim game JSONL files."
    )
    parser.add_argument("previous", help="JSONL for the previous build")
    parser.add_argument("current", help="JSONL for the build under test")
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    args = parser.parse_args(argv)
    try:
        previous_rows = load_games(args.previous)
        current_rows = load_games(args.current)
        previous = summarize(previous_rows)
        current = summarize(current_rows)
        both_seeded = previous_rows[0]["has_seed"] and current_rows[0]["has_seed"]
        pair = None
        if both_seeded:
            previous_seeds = {row["seed"] for row in previous_rows}
            current_seeds = {row["seed"] for row in current_rows}
            if previous_seeds != current_seeds:
                raise InputError("seed mismatch")
            pair = paired_delta(previous_rows, current_rows)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    _print_file(args.previous, previous)
    _print_percentiles(previous)
    _print_file(args.current, current)
    _print_percentiles(current)
    if pair is None:
        win_delta = current["win_rate"] - previous["win_rate"]
    else:
        win_delta, hp_delta = pair
        print(f"paired: win_rate_delta={win_delta:+.6f} mean_hp_delta={hp_delta:+.6f}")
        print(
            "paired_end_hp_p10 "
            f"{_fmt_number(current['p10'] - previous['p10'])} "
            "paired_end_hp_p50 "
            f"{_fmt_number(current['p50'] - previous['p50'])} "
            "paired_end_hp_p90 "
            f"{_fmt_number(current['p90'] - previous['p90'])}"
        )
    if abs(win_delta) > args.threshold:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
