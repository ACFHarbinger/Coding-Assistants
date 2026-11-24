#!/usr/bin/env python3
"""Check an rp_sim game JSONL file. Standard library only.

This is the game rows the replay hashes, not the Godot telemetry log and not
the decisions JSONL. Exits 1 with path:line: message. Prints no timestamps.
A JSON bool is not an integer. A clock field is not accepted.
"""

import argparse
import json
import sys
from pathlib import Path

POLICIES = (
    "random",
    "greedy",
    "greedy_blind",
    "greedy_meter",
    "greedy_blind_strict",
    "greedy_stance",
    "greedy_both",
)
HOOK_MODELS = ("1", "2", "3b", "3a", "4", "5")
HOOK_INT_ARRAYS = (
    "fight_climax_turn",
    "fight_flips",
    "fight_hook_plays",
    "fight_hook_offband",
    "fight_gain_plays",
    "fight_gain_abandon",
    "fight_player_turns",
    "fight_turns_end_abandon",
    "fight_allure_end",
)
HOOK_BOOL_ARRAYS = ("fight_climax", "fight_entered_abandon")
HOOK_FIELDS = ("hook_model", "hook_params_id", *HOOK_BOOL_ARRAYS, *HOOK_INT_ARRAYS, "fight_stance_end")
OUTCOMES = ("win", "loss", "timeout")
LABELS = ("unwinnable", "trivial", "interesting")
INT_FIELDS = (
    "seed",
    "game",
    "turns",
    "enemies_alive_end",
    "allure_end",
    "events",
    "player_hp_end",
)
POLICY_FIELDS = set(INT_FIELDS) | {"policy", "outcome", "log_fnv1a"}
RUN_FIELDS = ("fight_count", "hp_end", "fight_turns", "turns_per_fight")
BEAM_FIELDS = {"search", "label", "search_incomplete"}
HEX = set("0123456789abcdef")


class InputError(Exception):
    pass


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _fail(path, line_no, message):
    raise InputError(f"{path}:{line_no}: {message}")


def _require_int_list(path, line_no, value, name):
    if not isinstance(value, list):
        _fail(path, line_no, f"{name} is not an array")
    for item in value:
        if not _is_int(item):
            _fail(path, line_no, f"{name} is not an array of integers")
    return value


def _check_run_fields(path, line_no, row):
    present = [name for name in RUN_FIELDS if name in row]
    if "fights_won" not in row:
        if present:
            _fail(path, line_no, "run fields without fights_won")
        return
    if not _is_int(row["fights_won"]):
        _fail(path, line_no, "fights_won is not an integer")
    for name in RUN_FIELDS:
        if name not in row:
            _fail(path, line_no, f"missing {name}")
    if not _is_int(row["fight_count"]):
        _fail(path, line_no, "fight_count is not an integer")
    if not _is_int(row["hp_end"]):
        _fail(path, line_no, "hp_end is not an integer")
    if row["hp_end"] != row["player_hp_end"]:
        _fail(path, line_no, "hp_end does not equal player_hp_end")
    fight_turns = _require_int_list(path, line_no, row["fight_turns"], "fight_turns")
    turns_per_fight = _require_int_list(path, line_no, row["turns_per_fight"], "turns_per_fight")
    if fight_turns != turns_per_fight:
        _fail(path, line_no, "turns_per_fight does not match fight_turns")


def _check_fnv(path, line_no, value):
    if not isinstance(value, str) or len(value) != 16 or any(ch not in HEX for ch in value):
        _fail(path, line_no, "log_fnv1a is not 16 lowercase hex characters")


def _check_hook_fields(path, line_no, row):
    present = [name for name in HOOK_FIELDS if name in row]
    if not present:
        return
    if len(present) != len(HOOK_FIELDS):
        _fail(path, line_no, "hook fields must be present together")
    if row["hook_model"] not in HOOK_MODELS:
        _fail(path, line_no, "hook_model is not 1, 2, 3b, 3a, 4, or 5")
    if not isinstance(row["hook_params_id"], str) or not row["hook_params_id"]:
        _fail(path, line_no, "hook_params_id is not a non-empty string")
    for name in HOOK_BOOL_ARRAYS:
        value = row[name]
        if not isinstance(value, list) or any(not isinstance(item, bool) for item in value):
            _fail(path, line_no, f"{name} is not an array of bools")
    for name in HOOK_INT_ARRAYS:
        _require_int_list(path, line_no, row[name], name)
    stances = row["fight_stance_end"]
    if not isinstance(stances, list) or any(item not in ("composure", "abandon") for item in stances):
        _fail(path, line_no, "fight_stance_end is not an array of composure or abandon")
    width = len(row["fight_climax"])
    for name in (*HOOK_BOOL_ARRAYS, *HOOK_INT_ARRAYS, "fight_stance_end"):
        if len(row[name]) != width:
            _fail(path, line_no, "hook fight arrays differ in length")
    if "fight_turns" in row and len(row["fight_turns"]) != width:
        _fail(path, line_no, "hook fight arrays do not match fight_turns")


def check_row(path, line_no, row):
    if not isinstance(row, dict):
        _fail(path, line_no, "row is not an object")
    beam = "search" in row
    allowed = (set(INT_FIELDS) | {"outcome", "log_fnv1a"} | BEAM_FIELDS) if beam else set(POLICY_FIELDS)
    allowed |= {"fights_won", *RUN_FIELDS, *HOOK_FIELDS}
    for name in row:
        if name not in allowed:
            _fail(path, line_no, f"unknown field {name}")
    for name in INT_FIELDS:
        if name not in row:
            _fail(path, line_no, f"missing {name}")
        if not _is_int(row[name]):
            _fail(path, line_no, f"{name} is not an integer")
    if "log_fnv1a" not in row:
        _fail(path, line_no, "missing log_fnv1a")
    _check_fnv(path, line_no, row["log_fnv1a"])
    if "outcome" not in row:
        _fail(path, line_no, "missing outcome")
    outcome = row["outcome"]
    if beam:
        for name in ("search", "label", "search_incomplete"):
            if name not in row:
                _fail(path, line_no, f"missing {name}")
        if row["search"] != "beam":
            _fail(path, line_no, "search is not beam")
        if row["label"] not in LABELS:
            _fail(path, line_no, "label is not unwinnable, trivial, or interesting")
        if not isinstance(row["search_incomplete"], bool):
            _fail(path, line_no, "search_incomplete is not a bool")
        if outcome is not None and outcome not in OUTCOMES:
            _fail(path, line_no, "outcome is not null, win, loss, or timeout")
    else:
        if "policy" not in row:
            _fail(path, line_no, "missing policy")
        if row["policy"] not in POLICIES:
            _fail(path, line_no, "policy is not a known policy")
        if outcome not in OUTCOMES:
            _fail(path, line_no, "outcome is not win, loss, or timeout")
    _check_run_fields(path, line_no, row)
    if not beam:
        _check_hook_fields(path, line_no, row)


def check_header(path, line_no, row):
    """First line may be the #163 replay header; validate it, then skip."""
    if row.get("schema") != "rp-replay-header@1":
        return False
    for name in ("seed", "rules_version", "content_version", "snapshot_hash", "profile"):
        if name not in row:
            _fail(path, line_no, f"replay header missing {name}")
    if not _is_int(row["seed"]):
        _fail(path, line_no, "header seed is not an integer")
    if not isinstance(row["rules_version"], str) or not isinstance(row["content_version"], str):
        _fail(path, line_no, "header versions are not strings")
    if not isinstance(row["snapshot_hash"], str) or len(row["snapshot_hash"]) != 16 or any(
        ch not in HEX for ch in row["snapshot_hash"]
    ):
        _fail(path, line_no, "snapshot_hash is not 16 lowercase hex characters")
    if not isinstance(row["profile"], dict) or row["profile"].get("schema") != "rp-profile@1":
        _fail(path, line_no, "header profile is not an rp-profile@1 object")
    return True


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
        if line_no == 1 and check_header(path, line_no, row):
            continue  # #163 replay header line
        check_row(path, line_no, row)
    if not saw:
        _fail(path, 1, "empty")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check an rp_sim game JSONL file.")
    parser.add_argument("path", help="Game JSONL path")
    args = parser.parse_args(argv)
    try:
        check_path(args.path)
    except InputError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
