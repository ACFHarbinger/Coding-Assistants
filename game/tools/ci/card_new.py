#!/usr/bin/env python3
"""Print a card stub and the strings.csv rows to add.

Writes the JSON only when --out is set. Refuses the catalog and the art
prompt tree. Does not invent a mechanic: each family is one existing effect.
"""

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
_ID = re.compile(r"[a-z][a-z0-9_]*")
_FORBIDDEN = (
    REPO / "game" / "data",
    REPO / "game" / "art",
    REPO / "pipeline" / "data" / "comfyui",
)


def _damage():
    return {"type": "damage", "target": "single_enemy", "amount": 1}


def primitive_card(card_id):
    return {
        "id": card_id,
        "name": "TODO",
        "cost": 1,
        "text": "TODO",
        "effects": [_damage()],
    }


def allure_card(card_id):
    return {
        "id": card_id,
        "name": "TODO",
        "cost": 0,
        "text": "TODO",
        "effects": [{"type": "allure", "amount": 1}],
    }


def stance_card(card_id):
    face = {
        "name": "TODO",
        "cost": 1,
        "text": "TODO",
        "effects": [_damage()],
    }
    composure = {
        "name": "TODO",
        "cost": 1,
        "text": "TODO",
        "effects": [_damage(), {"type": "flip_stance"}],
    }
    return {
        "id": card_id,
        "name": "TODO",
        "cost": 1,
        "text": "TODO",
        "faces": {"composure": composure, "abandon": face},
    }


_FAMILIES = {
    "primitive": primitive_card,
    "allure": allure_card,
    "stance": stance_card,
}


def csv_rows(card_id, family):
    rows = [f"card.{card_id}", f"card.{card_id}.text"]
    if family == "stance":
        rows.append(f"card.{card_id}_composure.text")
        rows.append(f"card.{card_id}_abandon.text")
    return rows


def render(card_id, family):
    rows = csv_rows(card_id, family)
    card = _FAMILIES[family](card_id)
    lines = ["# strings.csv"]
    lines.extend(f"{key},TODO" for key in rows)
    lines.append("# card")
    lines.append(json.dumps(card, indent=2))
    return "\n".join(lines) + "\n"


def refuse(path: Path):
    resolved = path.resolve()
    for root in _FORBIDDEN:
        try:
            resolved.relative_to(root.resolve())
        except ValueError:
            continue
        return f"card-new: refusing to write inside {root.relative_to(REPO)}"
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Print a card stub and the strings.csv rows to add."
    )
    parser.add_argument("id", help="Card id, lowercase letters, digits, and underscores")
    parser.add_argument(
        "family",
        choices=sorted(_FAMILIES),
        help="primitive, allure, or stance",
    )
    parser.add_argument(
        "--out",
        type=Path,
        help="Write the card JSON here. Never the catalog or the art prompts.",
    )
    args = parser.parse_args(argv)
    if not _ID.fullmatch(args.id):
        print(f"card-new: id '{args.id}' is not a card id", file=sys.stderr)
        return 1
    text = render(args.id, args.family)
    if args.out is not None:
        reason = refuse(args.out)
        if reason is not None:
            print(reason, file=sys.stderr)
            return 1
        card = _FAMILIES[args.family](args.id)
        args.out.write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
