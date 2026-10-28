#!/usr/bin/env python3
"""Check an rp_sim --decisions JSONL file. Standard library only.

This is not the Godot telemetry log. A row has no clock, no outcome, and no
list of legal card ids. Exits 1 with path:line: message. Prints no timestamps.
"""

import argparse
import json
import sys
from pathlib import Path

REQUIRED = (
    "game",
    "fight_index",
    "fight",
    "turn",
    "allure",
    "legal_actions",
    "legal_action_count",
    "hand_index",
    "target_index",
    "action_kind",
    "card_id",
    "chosen_action",
    "blind_chosen_action",
    "differs_from_blind",
)
INT_FIELDS = (
    "game",
    "fight_index",
    "fight",
    "turn",
    "allure",
    "legal_actions",
    "legal_action_count",
    "hand_index",
    "target_index",
)
STRICT_FIELDS = ("strict_chosen_action", "differs_from_strict")
STANCE_FIELDS = ("stance_before", "stance_after")
ALLOWED = set(REQUIRED) | set(STRICT_FIELDS) | set(STANCE_FIELDS)
STANCES = ("composure", "abandon")


class InputError(Exception):
    pass


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _fail(path, line_no, message):
    raise InputError(f"{path}:{line_no}: {message}")


def _require_string(path, line_no, row, name):
    value = row[name]
    if not isinstance(value, str):
        _fail(path, line_no, f"{name} is not a string")
    return value


def _check_pair(path, line_no, row, left, right):
    has_left = left in row
    has_right = right in row
    if has_left != has_right:
        _fail(path, line_no, f"{left} and {right} must both be present or both absent")
    return has_left


def check_row(path, line_no, row):
    if not isinstance(row, dict):
        _fail(path, line_no, "row is not an object")
    for name in row:
        if name not in ALLOWED:
            _fail(path, line_no, f"unknown field {name}")
    for name in REQUIRED:
        if name not in row:
            _fail(path, line_no, f"missing {name}")
    for name in INT_FIELDS:
        if not _is_int(row[name]):
            _fail(path, line_no, f"{name} is not an integer")
    if row["fight"] != row["fight_index"]:
        _fail(path, line_no, "fight does not equal fight_index")
    if row["legal_actions"] != row["legal_action_count"]:
        _fail(path, line_no, "legal_actions does not equal legal_action_count")
    kind = row["action_kind"]
    if kind not in ("play_card", "end_turn"):
        _fail(path, line_no, "action_kind is not play_card or end_turn")
    card_id = _require_string(path, line_no, row, "card_id")
    chosen = _require_string(path, line_no, row, "chosen_action")
    _require_string(path, line_no, row, "blind_chosen_action")
    if not isinstance(row["differs_from_blind"], bool):
        _fail(path, line_no, "differs_from_blind is not a bool")
    if kind == "end_turn":
        if card_id != "":
            _fail(path, line_no, "end_turn card_id is not empty")
        if chosen != "end_turn":
            _fail(path, line_no, "end_turn chosen_action is not end_turn")
    else:
        if card_id == "":
            _fail(path, line_no, "play_card card_id is empty")
        if chosen != card_id:
            _fail(path, line_no, "chosen_action does not match card_id")
    if _check_pair(path, line_no, row, *STRICT_FIELDS):
        _require_string(path, line_no, row, "strict_chosen_action")
        if not isinstance(row["differs_from_strict"], bool):
            _fail(path, line_no, "differs_from_strict is not a bool")
    if _check_pair(path, line_no, row, *STANCE_FIELDS):
        for name in STANCE_FIELDS:
            if row[name] not in STANCES:
                _fail(path, line_no, f"{name} is not composure or abandon")


def check_path(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        _fail(path, 1, exc.strerror or "cannot read file")
    saw = False
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        saw = True
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            _fail(path, line_no, "malformed JSON")
        check_row(path, line_no, row)
    if not saw:
        _fail(path, 1, "empty")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check an rp_sim --decisions JSONL file.")
    parser.add_argument("path", nargs="?", help="Decisions JSONL path")
    parser.add_argument("--decisions", help="Decisions JSONL path")
    args = parser.parse_args(argv)
    if (args.path is None) == (args.decisions is None):
        print(
            "usage: check_decisions.py <file.jsonl> | --decisions <file.jsonl>",
            file=sys.stderr,
        )
        return 1
    path = args.path if args.path is not None else args.decisions
    try:
        check_path(path)
    except InputError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
