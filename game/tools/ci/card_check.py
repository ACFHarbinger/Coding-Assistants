#!/usr/bin/env python3
"""Validate one draft card file. Does not write, and does not touch the catalog.

Runs the existing rp_validate_cards binary for schema and effect grammar, then
checks string keys and player-facing text. A missing art id is reported as
"no art yet" and is not a failure.
"""

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
GAME = REPO / "game"
DEFAULT_CSV = GAME / "i18n" / "strings.csv"
DEFAULT_MANIFEST = GAME / "data" / "assets" / "manifest.json"
_KEY = re.compile(r"(?:card|ui|battle)\.[A-Za-z0-9_.]+")
_TEXT_FIELDS = ("name", "text")


def _load(name, relative):
    spec = importlib.util.spec_from_file_location(name, GAME / relative)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


_strings = _load("check_card_strings", "tools/i18n/check_card_strings.py")
_manifest = _load("check_manifest_ids", "tools/assets/check_manifest_ids.py")


def validator_bin():
    override = os.environ.get("RP_VALIDATE_CARDS")
    if override:
        return Path(override)
    return GAME / "build" / "rp_validate_cards"


def card_objects(data):
    if isinstance(data, dict) and isinstance(data.get("cards"), list):
        return [card for card in data["cards"] if isinstance(card, dict)]
    if isinstance(data, dict) and isinstance(data.get("id"), str):
        return [data]
    if isinstance(data, list):
        return [card for card in data if isinstance(card, dict)]
    return []


def _text_fields(card, prefix=""):
    for field in _TEXT_FIELDS:
        if field in card:
            yield prefix + field, card[field]
    faces = card.get("faces")
    if isinstance(faces, dict):
        for face_name, face in faces.items():
            if isinstance(face, dict):
                yield from _text_fields(face, f"{prefix}faces.{face_name}.")


def _display_value(card, key):
    """The player-facing field that stands in for this derived key, if any."""
    card_id = card.get("id")
    if not isinstance(card_id, str):
        return None
    if key == f"card.{card_id}":
        return card.get("name") if "name" in card else None
    if key == f"card.{card_id}.text":
        return card.get("text") if "text" in card else None
    faces = card.get("faces")
    if not isinstance(faces, dict):
        return None
    for face_name in ("composure", "abandon"):
        if key != f"card.{card_id}_{face_name}.text":
            continue
        face = faces.get(face_name)
        if isinstance(face, dict) and "text" in face:
            return face.get("text")
    return None


def _art_id(card):
    art = card.get("art")
    if isinstance(art, str) and art != "" and art != "TODO":
        return art
    card_id = card.get("id")
    if isinstance(card_id, str) and card_id != "":
        return f"card.{card_id}.art"
    return None


def schema_problems(path: Path):
    binary = validator_bin()
    if not binary.is_file() or not os.access(binary, os.X_OK):
        return [f"{path}: validator: rp_validate_cards is not built"]
    result = subprocess.run(
        [str(binary), str(path)],
        check=False,
        capture_output=True,
        text=True,
    )
    problems = []
    for stream in (result.stdout, result.stderr):
        for line in stream.splitlines():
            text = line.strip()
            if text:
                problems.append(text)
    if result.returncode != 0 and not problems:
        problems.append(f"{path}: validator: rp_validate_cards exited {result.returncode}")
    return problems


def draft_problems(path: Path, data, keys, asset_ids):
    problems = []
    notes = []
    for card in card_objects(data):
        if not isinstance(card.get("id"), str) or card.get("id") == "":
            problems.append(f"{path}: card.id: missing id")
            continue
        for field, value in _text_fields(card):
            if value == "TODO":
                problems.append(f"{path}: {field}: TODO")
                continue
            if isinstance(value, str) and _KEY.fullmatch(value):
                if value not in keys:
                    problems.append(f"{path}: {field}: missing string key {value}")
                continue
            problems.append(f"{path}: {field}: hard-coded player-facing text")
        if "art" in card and card.get("art") == "TODO":
            problems.append(f"{path}: art: TODO")
        for key in _strings.required_keys(card):
            if key in keys:
                continue
            if _display_value(card, key) == "TODO":
                problems.append(f"{path}: {key}: TODO")
            else:
                problems.append(f"{path}: {key}: missing string key")
        art = card.get("art")
        if art == "TODO":
            continue
        art_id = _art_id(card)
        if art_id is not None and art_id not in asset_ids:
            notes.append(f"{path}: art: no art yet")
    return problems, notes


def check_file(path: Path, csv_path: Path, manifest_path: Path):
    problems = []
    notes = []
    if not path.is_file():
        return [f"{path}: file: path is not a file"], notes
    if path.suffix != ".json":
        problems.append(f"{path}: file: expected a .json draft")
    keys, csv_errors = _strings.read_csv_keys(csv_path)
    if keys is None:
        problems.extend(csv_errors)
        keys = set()
    asset_ids, manifest_errors = _manifest.read_manifest_ids(manifest_path)
    if asset_ids is None:
        problems.extend(manifest_errors)
        asset_ids = set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        problems.append(f"{path}: json: {exc}")
        data = None
    if data is not None and not card_objects(data):
        problems.append(f"{path}: file: no card objects")
    problems.extend(schema_problems(path))
    if data is not None:
        more, notes = draft_problems(path, data, keys, asset_ids)
        problems.extend(more)
    return problems, notes


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate one draft card JSON file. Does not write."
    )
    parser.add_argument("path", type=Path, help="Draft card JSON file")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args(argv)
    problems, notes = check_file(args.path, args.csv, args.manifest)
    for line in problems:
        print(line)
    for line in notes:
        print(line)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
