#!/usr/bin/env python3
"""Report static key references and dynamic-call candidates (#59).

Unreferenced is not proof of unused: catalogs and variables supply keys at
runtime. This heuristic audit neither removes keys nor proves fallback safety.
"""

import csv
from pathlib import Path
import re

from check_tr_keys import extract_literals

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SCENES_DIR = PROJECT_ROOT / "game/scenes"
SCRIPTS_DIR = PROJECT_ROOT / "game/scripts"
TESTS_DIR = PROJECT_ROOT / "game/tests"
STRINGS_CSV = PROJECT_ROOT / "game/i18n/strings.csv"

# Unlike the original 'tr(' search, the identifier boundary excludes str().
_CALL = re.compile(r"\b(?:tr|translate)\s*\(\s*")
_LITERAL_ARG = re.compile(r'''["'][^"'\n]*["']\s*\)''')
_SCENE_TEXT = re.compile(r'^\s*(?:text|tooltip_text|placeholder_text)\s*=\s*"([^"]+)"', re.MULTILINE)


def load_keys_from_csv() -> dict[str, str]:
    with STRINGS_CSV.open(newline="", encoding="utf-8") as handle:
        return {row["keys"]: row["en"] for row in csv.DictReader(handle)}


def find_keys_in_gd_file(file_path: Path, used_keys: set[str]) -> None:
    # Reuse the checker's lexer, including variable-held key literals.
    used_keys.update(key for _, key in extract_literals(file_path.read_text(encoding="utf-8")))


def find_keys_in_tscn_file(file_path: Path, used_keys: set[str]) -> None:
    # Scene text is a literal key auto-translated by Control, never tr() code.
    for key in _SCENE_TEXT.findall(file_path.read_text(encoding="utf-8")):
        if key.startswith(("ui.", "card.", "battle.")):
            used_keys.add(key)


def gd_files() -> list[Path]:
    return sorted(path for root in (SCRIPTS_DIR, TESTS_DIR) for path in root.rglob("*.gd"))


def find_used_keys_in_gd_files() -> set[str]:
    used: set[str] = set()
    for path in gd_files():
        find_keys_in_gd_file(path, used)
    for path in sorted(SCENES_DIR.rglob("*.tscn")):
        find_keys_in_tscn_file(path, used)
    return used


def dynamic_call_lines(text: str) -> list[int]:
    """Unique source lines with nonliteral translation arguments.

    This line heuristic omits full-line comments and includes variable calls;
    candidates still need manual inspection for strings or multiline syntax.
    """
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if any(not _LITERAL_ARG.match(line, match.end()) for match in _CALL.finditer(line)):
            found.append(number)
    return found


def find_dynamic_keys() -> list[str]:
    return [
        f"{path.relative_to(PROJECT_ROOT)}:{number}"
        for path in gd_files()
        for number in dynamic_call_lines(path.read_text(encoding="utf-8"))
    ]


def main() -> None:
    keys = load_keys_from_csv()
    used = find_used_keys_in_gd_files()
    unreferenced = set(keys) - used
    dynamic = find_dynamic_keys()
    print(f"CSV keys: {len(keys)}")
    print(f"Static references (including held literals and scene text): {len(used & set(keys))}")
    print(f"Not statically referenced (may be dynamic): {len(unreferenced)}")
    for key in sorted(unreferenced):
        print(f"  {key}")
    print(f"Dynamic-call candidate lines: {len(dynamic)}")
    for candidate in dynamic:
        print(f"  {candidate}")
    print("Missing translations can display raw keys; this audit does not prove otherwise.")
    print("Use check_card_strings.py for catalog-derived card/face/effect/target families.")


if __name__ == "__main__":
    main()
