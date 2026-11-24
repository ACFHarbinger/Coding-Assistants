#!/usr/bin/env python3
"""Check a schema-1 telemetry JSONL file. Standard library only."""

import json
import sys

COMMON = ("schema_version", "event", "run_id", "seq", "fight_index", "turn")
FIELDS = {
    # replay_header: rp-replay-header@1 JSON from the run-start snapshot (#184).
    "run_start": ("run_seed", "deck_id", "rules_build", "started_at", "replay_header"),
    "fight_start": ("encounter_id", "fight_seed"),
    "card_played": ("card_id", "target_index", "energy_before", "energy_after"),
    "meter_changed": ("allure_before", "allure_after", "band"),
    "stance_changed": ("stance_from", "stance_to"),
    "fight_end": ("outcome", "turns", "player_hp"),
    "run_end": ("won", "fights_completed"),
}
INT_FIELDS = {
    "schema_version",
    "seq",
    "fight_index",
    "turn",
    "run_seed",
    "target_index",
    "energy_before",
    "energy_after",
    "allure_before",
    "allure_after",
    "band",
    "stance_from",
    "stance_to",
    "turns",
    "player_hp",
    "fights_completed",
}
STR_FIELDS = {
    "event",
    "run_id",
    "deck_id",
    "rules_build",
    "started_at",
    "replay_header",
    "encounter_id",
    "card_id",
    "outcome",
}


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: check_telemetry.py <file.jsonl>", file=sys.stderr)
        return 1
    path = sys.argv[1]
    try:
        text = open(path, encoding="utf-8").read()
    except OSError as exc:
        print(f"{path}:1: {exc}", file=sys.stderr)
        return 1
    if text.endswith("\n"):
        text = text[:-1]
    if not text:
        print(f"{path}:1: no events", file=sys.stderr)
        return 1
    lines = text.split("\n")
    previous = None
    for number, line in enumerate(lines, start=1):
        if not line:
            print(f"{path}:{number}: blank line", file=sys.stderr)
            return 1
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            print(f"{path}:{number}: {exc.msg}", file=sys.stderr)
            return 1
        if not isinstance(row, dict):
            print(f"{path}:{number}: row is not an object", file=sys.stderr)
            return 1
        event = row.get("event")
        if not isinstance(event, str) or event not in FIELDS:
            print(f"{path}:{number}: unknown event", file=sys.stderr)
            return 1
        allowed = set(COMMON) | set(FIELDS[event])
        missing = [name for name in list(COMMON) + list(FIELDS[event]) if name not in row]
        if missing:
            print(f"{path}:{number}: missing {', '.join(missing)}", file=sys.stderr)
            return 1
        extra = [name for name in row if name not in allowed]
        if extra:
            print(f"{path}:{number}: unknown field {extra[0]}", file=sys.stderr)
            return 1
        for name in row:
            if not _type_ok(name, row[name]):
                print(f"{path}:{number}: bad {name}", file=sys.stderr)
                return 1
        seq = _as_int(row["seq"])
        if previous is None:
            if seq != 1:
                print(f"{path}:{number}: seq must start at 1", file=sys.stderr)
                return 1
        elif seq != previous + 1:
            print(f"{path}:{number}: seq must increase by one", file=sys.stderr)
            return 1
        previous = seq
    return 0


def _type_ok(name: str, value: object) -> bool:
    if name == "replay_header":
        # #184: empty when no profile was attached; otherwise the
        # rp-replay-header@1 JSON line from the run-start snapshot.
        return isinstance(value, str) and (
            value == "" or value.startswith('{"schema":"rp-replay-header@1"')
        )
    if name == "fight_seed":
        return (isinstance(value, str) and value.isascii() and value.isdecimal()
                and len(value) <= 20 and int(value) <= 18446744073709551615)
    if name in INT_FIELDS:
        number = _as_int(value)
        if number is None:
            return False
        if name == "schema_version":
            return number == 1
        return True
    if name in STR_FIELDS:
        if not isinstance(value, str) or not value:
            return False
        if name == "started_at":
            return _started_at_ok(value)
        if name == "outcome":
            return value in ("win", "loss")
        return True
    if name == "won":
        return isinstance(value, bool)
    return False


def _started_at_ok(value: str) -> bool:
    if len(value) != 20 or not value.endswith("Z") or value[10] != "T":
        return False
    digits = value[0:4] + value[5:7] + value[8:10] + value[11:13] + value[14:16] + value[17:19]
    seps = (value[4], value[7], value[10], value[13], value[16], value[19])
    return digits.isdigit() and seps == ("-", "-", "T", ":", ":", "Z")


def _as_int(value: object):
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


if __name__ == "__main__":
    sys.exit(main())
