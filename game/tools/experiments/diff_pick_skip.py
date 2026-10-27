#!/usr/bin/env python3
"""Diff played-at-least-once card win-rate deltas (EXP-003). Standard library only.

Joins a games JSONL file to a decisions JSONL file on integer game. For each
card, delta is the win rate of games that played it at least once minus the
win rate of games that never played it. Move is current delta minus previous
delta. This is not legal-but-not-chosen: decision rows do not list legal card
ids, and end_turn is not a play. Exits 2 when any comparable card's absolute
move is strictly greater than --threshold (default 0.05, a proposal; §6 does
not set it). A move equal to 0.05 does not exit 2. Exits 1 on bad input.
Does not print a clock, a duration, or a timestamp.
"""

import argparse
import json
import sys
from pathlib import Path

# Proposal only. Roadmap §6 does not give a pick-vs-skip or move threshold.
DEFAULT_THRESHOLD = 0.05


class InputError(Exception):
    pass


def _load_rows(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(str(exc)) from exc
    rows = []
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise InputError(f"{path}:{line_no}: malformed JSON") from exc
        if not isinstance(row, dict):
            raise InputError(f"{path}:{line_no}: row is not an object")
        rows.append((line_no, row))
    if not rows:
        raise InputError(f"{path}: empty")
    return rows


def _game_id(row, path, line_no):
    game = row.get("game", None)
    if isinstance(game, bool) or not isinstance(game, int):
        raise InputError(f"{path}:{line_no}: game is not an integer")
    return game


def load_games(path):
    games = {}
    for line_no, row in _load_rows(path):
        game = _game_id(row, path, line_no)
        if game in games:
            raise InputError(f"{path}:{line_no}: duplicate game")
        outcome = row.get("outcome", None)
        if not isinstance(outcome, str):
            raise InputError(f"{path}:{line_no}: missing outcome")
        games[game] = outcome
    return games


def load_decisions(path, game_ids):
    """Return game -> set of card ids played at least once in that game."""
    played = {}
    cards = set()
    for line_no, row in _load_rows(path):
        game = _game_id(row, path, line_no)
        kind = row.get("action_kind", None)
        if kind not in ("play_card", "end_turn"):
            raise InputError(f"{path}:{line_no}: action_kind is not play_card or end_turn")
        if game not in game_ids:
            raise InputError(f"{path}:{line_no}: decision game missing from games")
        if kind != "play_card":
            continue
        card_id = row.get("card_id", None)
        if not isinstance(card_id, str) or card_id == "":
            raise InputError(f"{path}:{line_no}: play_card card_id is empty or not a string")
        played.setdefault(game, set()).add(card_id)
        cards.add(card_id)
    return played, cards


def _gcd(left, right):
    left, right = abs(left), abs(right)
    while right:
        left, right = right, left % right
    return left or 1


def _normalize(numerator, denominator):
    factor = _gcd(numerator, denominator)
    return numerator // factor, denominator // factor


def card_delta(games, played, card):
    """Played win rate minus not-played win rate, as a reduced fraction.

    None when the played set or the not-played set is empty. The fraction
    stays in integers so a delta of 1/20 compares equal to 0.05 instead of
    landing just above it after binary subtraction.
    """
    played_wins = 0
    played_n = 0
    other_wins = 0
    other_n = 0
    for game, outcome in games.items():
        won = int(outcome == "win")
        if card in played.get(game, ()):
            played_n += 1
            played_wins += won
        else:
            other_n += 1
            other_wins += won
    if played_n == 0 or other_n == 0:
        return None
    numerator = played_wins * other_n - other_wins * played_n
    denominator = played_n * other_n
    return _normalize(numerator, denominator)


def _move(current, previous):
    numerator = current[0] * previous[1] - previous[0] * current[1]
    denominator = current[1] * previous[1]
    return _normalize(numerator, denominator)


def _format_ratio(numerator, denominator):
    return f"{numerator / denominator:.6f}"


def _exceeds(numerator, denominator, threshold):
    return abs(numerator) / denominator > threshold


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Diff played-at-least-once card win-rate deltas between two builds. "
            "Arguments are previous games, previous decisions, current games, "
            "current decisions."
        )
    )
    parser.add_argument("previous_games", help="Game JSONL for the previous build")
    parser.add_argument("previous_decisions", help="Decision JSONL for the previous build")
    parser.add_argument("current_games", help="Game JSONL for the build under test")
    parser.add_argument("current_decisions", help="Decision JSONL for the build under test")
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    args = parser.parse_args(argv)
    try:
        previous_games = load_games(args.previous_games)
        previous_played, previous_cards = load_decisions(args.previous_decisions, previous_games)
        current_games = load_games(args.current_games)
        current_played, current_cards = load_decisions(args.current_decisions, current_games)
        if set(previous_games) != set(current_games):
            raise InputError("game id mismatch")
        comparable = []
        not_comparable = 0
        for card in sorted(previous_cards | current_cards):
            previous_delta = card_delta(previous_games, previous_played, card)
            current_delta = card_delta(current_games, current_played, card)
            if previous_delta is None or current_delta is None:
                not_comparable += 1
                continue
            comparable.append((card, previous_delta, current_delta, _move(current_delta, previous_delta)))
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    for card, previous_delta, current_delta, move in comparable:
        print(
            f"{card} {_format_ratio(*previous_delta)} "
            f"{_format_ratio(*current_delta)} {_format_ratio(*move)}"
        )
    print(f"comparable {len(comparable)} not_comparable {not_comparable}")
    if any(_exceeds(move[0], move[1], args.threshold) for _, _, _, move in comparable):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
