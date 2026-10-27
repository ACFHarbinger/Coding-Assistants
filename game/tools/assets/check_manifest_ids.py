#!/usr/bin/env python3
"""Check that manifest ids the UI already requests are present.

Card art, the four default enemy sprites (plus character or art), and the
two backgrounds. Does not read asset bytes and does not call Godot.
Standard library only.
"""

import argparse
import json
import sys
from pathlib import Path

# Repo root is three parents up from game/tools/assets/.
REPO = Path(__file__).resolve().parents[3]
DEFAULT_MANIFEST = REPO / "game" / "data" / "assets" / "manifest.json"
DEFAULT_CARDS = REPO / "game" / "data" / "cards"

# Copied from game/scripts/ui/enemy_card.gd DEFAULT_ENEMY_IDS.
DEFAULT_ENEMY_IDS = (
    "e1_sparring_partner",
    "e2_street_duelist",
    "e3_twin_blades",
    "elite_rival_adept",
)

# game/scripts/main.gd and game/scripts/battle/grey_box_fight.gd.
BACKGROUND_IDS = (
    "background.main_menu.art",
    "background.fight_arena.art",
)

CARD_PROTOTYPES = ("p_a", "p_b")


def read_manifest_ids(path: Path) -> tuple[set[str] | None, list[str]]:
    """Return the id set. None when the file cannot be checked."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return None, [f"manifest: {exc}"]
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None, ["manifest: invalid JSON"]
    if not isinstance(data, dict) or not isinstance(data.get("assets"), list):
        return None, ["manifest: missing assets array"]
    ids: set[str] = set()
    errors: list[str] = []
    for index, entry in enumerate(data["assets"]):
        if not isinstance(entry, dict):
            errors.append(f"manifest: asset {index} has no id")
            continue
        asset_id = entry.get("id")
        if not isinstance(asset_id, str) or asset_id == "":
            errors.append(f"manifest: asset {index} has no id")
            continue
        if asset_id in ids:
            errors.append(f"manifest: duplicate id {asset_id}")
            continue
        ids.add(asset_id)
    return ids, errors


def read_card_ids(cards_dir: Path) -> tuple[list[str] | None, list[str]]:
    """Ids from card objects directly in p_a and p_b."""
    ids: list[str] = []
    errors: list[str] = []
    for name in CARD_PROTOTYPES:
        folder = cards_dir / name
        if not folder.is_dir():
            errors.append(f"cards: {name} is not a directory")
            continue
        for path in sorted(p for p in folder.glob("*.json") if p.is_file()):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                errors.append(f"cards: invalid JSON {path.name}")
                continue
            if not isinstance(data, dict):
                errors.append(f"cards: {path.name} has no id")
                continue
            card_id = data.get("id")
            if not isinstance(card_id, str) or card_id == "":
                errors.append(f"cards: {path.name} has no id")
                continue
            ids.append(card_id)
    if errors:
        return None, errors
    return ids, []


def missing_ids(asset_ids: set[str], card_ids: list[str]) -> list[str]:
    """Ids the UI loads that the manifest does not contain."""
    missing: list[str] = []
    seen: set[str] = set()
    for card_id in card_ids:
        art_id = f"card.{card_id}.art"
        if art_id not in asset_ids and art_id not in seen:
            seen.add(art_id)
            missing.append(art_id)
    for enemy_id in DEFAULT_ENEMY_IDS:
        sprite_id = f"enemy.{enemy_id}.sprite"
        if sprite_id not in asset_ids:
            missing.append(sprite_id)
        character_id = f"enemy.{enemy_id}.character"
        art_id = f"enemy.{enemy_id}.art"
        # character and art are alternatives; both are gaps only when neither is present.
        if character_id not in asset_ids and art_id not in asset_ids:
            missing.append(character_id)
            missing.append(art_id)
    for background_id in BACKGROUND_IDS:
        if background_id not in asset_ids:
            missing.append(background_id)
    return missing


def run(manifest_path: Path, cards_dir: Path) -> int:
    asset_ids, manifest_errors = read_manifest_ids(manifest_path)
    card_ids, card_errors = read_card_ids(cards_dir)
    if asset_ids is None or card_ids is None:
        for message in manifest_errors + card_errors:
            print(message, file=sys.stderr)
        return 1
    messages = list(manifest_errors)
    messages.extend(f"manifest: missing {asset_id}" for asset_id in missing_ids(asset_ids, card_ids))
    if messages:
        for message in messages:
            print(message, file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Check that card, enemy, and background ids the UI already "
            "requests are present in the asset manifest."
        )
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_MANIFEST,
        help="Asset manifest JSON (default: game/data/assets/manifest.json)",
    )
    parser.add_argument(
        "--cards",
        type=Path,
        default=DEFAULT_CARDS,
        help="Directory whose p_a and p_b folders hold one card JSON each",
    )
    args = parser.parse_args(argv)
    return run(args.manifest, args.cards)


if __name__ == "__main__":
    sys.exit(main())
