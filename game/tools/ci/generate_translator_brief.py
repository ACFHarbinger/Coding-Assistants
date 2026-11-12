#!/usr/bin/env python3
"""Generate deterministic per-key translator brief and CSV (#59).

Extracts every translation key from game/i18n/strings.csv, scans scenes,
scripts, card data, and catalog sources to determine where each key is used,
identifies printf format placeholders, classifies UI length constraints, and
maps related glossary concepts.

Standard library only.
"""

import argparse
import csv
import io
import json
from pathlib import Path
import re
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_STRINGS_CSV = PROJECT_ROOT / "game" / "i18n" / "strings.csv"
DEFAULT_MD_OUT = PROJECT_ROOT / "docs" / "localization" / "TRANSLATOR_BRIEF.md"
DEFAULT_CSV_OUT = PROJECT_ROOT / "docs" / "localization" / "translator_brief.csv"

# Placeholders like %s, %d, %d%%, etc.
PLACEHOLDER_RE = re.compile(r"%(?:[0-9]*\.?[0-9]*)?[sdfxXo]")

# Presentation scripts build these with concatenation, so the key text never
# appears as a literal. Art ids (`".art"`) and effect/target prefixes do not match.
_CARD_NAME_CALL = re.compile(
    r"""(?:\btr|\btranslate)\s*\(\s*["']card\.["']\s*\+\s*[A-Za-z_][A-Za-z0-9_]*\s*\)"""
)
_CARD_BODY_CONCAT = re.compile(
    r"""["']card\.["']\s*\+\s*[A-Za-z_][A-Za-z0-9_]*\s*\+\s*["']\.text["']"""
)
_CARD_FACE_CONCAT = re.compile(
    r"""["']card\.["']\s*\+\s*[A-Za-z_][A-Za-z0-9_]*\s*\+\s*["']_["']\s*\+"""
)
_CARD_NAME_KEY = re.compile(r"card\.[a-z0-9_]+")
_CARD_BODY_KEY = re.compile(r"card\.[a-z0-9_]+\.text")
_CARD_FACE_KEY = re.compile(r"card\.[a-z0-9_]+_(?:composure|abandon)\.text")


def extract_placeholders(text: str) -> str:
    """Return comma-separated placeholder specifiers, or '-' if none."""
    matches = PLACEHOLDER_RE.findall(text)
    if not matches:
        return "-"
    return ", ".join(matches)


def classify_length_constraint(key: str, en: str) -> str:
    """Classify the UI presentation container and length budget."""
    if key.startswith(("ui.format.", "battle.format.")) or key in (
        "ui.settings.percent",
        "ui.card_browser.count",
        "ui.card_browser.filter.n",
        "ui.card_browser.filter.on",
        "ui.settings.tab.on",
    ):
        return "Format template (strict specifiers)"
    if key.endswith(".text"):
        return "Card Body (wrap, ~80-120 chars)"
    if key.startswith("card.effect."):
        return "Effect Label (≤20 chars)"
    if key.startswith("card.target."):
        return "Target Label (≤20 chars)"
    if key.startswith("card."):
        return "Card Name (≤18 chars)"
    if key in (
        "ui.back",
        "ui.apply",
        "ui.first_run.confirm",
        "ui.first_run.decline",
        "ui.first_run.settings",
        "ui.first_run.continue",
        "ui.settings.telemetry.open",
        "ui.settings.defaults",
        "battle.end_turn",
        "battle.intent.cycle.next",
        "battle.intent.cycle.prev",
    ) or key.startswith("ui.menu."):
        return "Button (≤20 chars)"
    if key.startswith(
        (
            "ui.card_browser.filter.",
            "battle.intent.",
            "battle.stance.",
            "battle.status.",
            "ui.tier.",
            "ui.card_browser.tier.",
        )
    ):
        return "Chip / Badge (≤15 chars)"
    if key.startswith("ui.settings."):
        if key in (
            "ui.settings.telemetry.notice",
            "ui.settings.tier.base",
            "ui.settings.tier.depot",
            "ui.settings.tier.adults",
        ):
            return "Body text (flow wrap)"
        return "Setting label (≤25 chars)"
    if key.startswith("ui.first_run."):
        if key == "ui.first_run.title":
            return "Header (≤30 chars)"
        return "Body text (flow wrap)"
    if key in (
        "ui.title",
        "ui.card_browser.title",
        "ui.settings.title",
        "battle.victory",
        "battle.defeat",
        "battle.draw",
    ):
        return "Header (≤30 chars)"
    return "Standard UI label (≤30 chars)"


def classify_glossary_term(key: str, en: str = "") -> str:
    """Map the key to its governing domain / glossary concept."""
    kl = key.lower()
    enl = en.lower()
    combined = f"{kl} {enl}"
    if "allure" in combined or "climax" in combined or "duel" in combined or "prototype_pa" in kl:
        return "Allure"
    if "stance" in combined or "composure" in combined or "abandon" in combined or "prototype_pb" in kl:
        return "Stance"
    if "tier" in combined or "t0" in combined or "t1" in combined or "t2" in combined or "dlc" in combined or "adult" in combined:
        return "Content Tiers (T0 / T1 / T2)"
    if "telemetry" in combined:
        return "Telemetry"
    if kl.startswith("battle.intent"):
        return "Enemy Intent"
    if kl.startswith(
        ("battle.turn", "battle.end_turn", "battle.result", "battle.fight_index", "battle.format")
    ):
        return "Rules Core (Turn Lifecycle)"
    if kl.startswith("card."):
        parts = kl.split(".")
        cid = parts[1].replace("_composure", "").replace("_abandon", "")
        primitives = {
            "strike",
            "block",
            "draw",
            "energy",
            "weak",
            "feint",
            "parry",
            "advance",
            "withdraw",
            "focus",
            "pressure",
            "recover",
        }
        hooks = {
            "hold_back",
            "tempt",
            "tease",
            "soften",
            "mutual_gaze",
            "escalate",
            "break_point",
            "afterglow",
            "pivot",
            "measured_cut",
            "lunge",
            "anchor",
            "tempo",
            "cross",
            "weave_strike",
            "weave_guard",
        }
        if cid in primitives:
            return "Shared Primitives"
        if cid in hooks:
            return "Hook Cards"
        if parts[1] in ("effect", "target"):
            return "Rules Core (Card Effect / Target)"
    return "-"


def card_key_family(key: str) -> str | None:
    """Return name, body, or face when `key` is built by card UI concatenation."""
    if key.startswith(("card.effect.", "card.target.")):
        return None
    if _CARD_FACE_KEY.fullmatch(key):
        return "face"
    if _CARD_BODY_KEY.fullmatch(key):
        return "body"
    if _CARD_NAME_KEY.fullmatch(key):
        return "name"
    return None


def dynamic_card_consumers(root: Path) -> dict[str, list[str]]:
    """Scripts under game/scripts that construct card name, body, or face keys."""
    found: dict[str, list[str]] = {"name": [], "body": [], "face": []}
    scripts = root / "game" / "scripts"
    if not scripts.is_dir():
        return found
    for path in sorted(scripts.rglob("*.gd")):
        text = path.read_text(encoding="utf-8")
        rel = str(path.relative_to(root))
        if _CARD_NAME_CALL.search(text):
            found["name"].append(rel)
        if _CARD_BODY_CONCAT.search(text):
            found["body"].append(rel)
        if _CARD_FACE_CONCAT.search(text):
            found["face"].append(rel)
    return found


def scan_key_usages(root: Path, keys: list[str]) -> dict[str, list[str]]:
    """Scan the repository for static and dynamic usages of each translation key."""
    usages: dict[str, set[str]] = {k: set() for k in keys}

    # 1. Scenes (.tscn)
    scenes_dir = root / "game" / "scenes"
    if scenes_dir.exists():
        for p in sorted(scenes_dir.rglob("*.tscn")):
            rel = str(p.relative_to(root))
            content = p.read_text(encoding="utf-8")
            for k in keys:
                if k in content:
                    usages[k].add(rel)

    # 2. Scripts and test files (.gd)
    for folder in ("scripts", "tests"):
        dir_path = root / "game" / folder
        if dir_path.exists():
            for p in sorted(dir_path.rglob("*.gd")):
                rel = str(p.relative_to(root))
                content = p.read_text(encoding="utf-8")
                for k in keys:
                    if k in content:
                        usages[k].add(rel)

    # 3. Card data (.json)
    cards_dir = root / "game" / "data" / "cards"
    if cards_dir.exists():
        for p in sorted(cards_dir.rglob("*.json")):
            rel = str(p.relative_to(root))
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                cid = data.get("id") if isinstance(data, dict) else None
                if cid:
                    for k in keys:
                        if k == f"card.{cid}" or k == f"card.{cid}.text" or k.startswith(f"card.{cid}_"):
                            usages[k].add(rel)
            except Exception:
                pass

    # 4. Catalog & dynamic UI lookups
    card_consumers = dynamic_card_consumers(root)
    for k in keys:
        if k.startswith("card.effect."):
            usages[k].add("game/scripts/ui/card_browser.gd")
            usages[k].add("game/src/cpp/rules_core/catalog.hpp")
        elif k.startswith("card.target."):
            usages[k].add("game/scripts/ui/card_browser.gd")
            usages[k].add("game/src/cpp/rules_core/catalog.hpp")
        else:
            family = card_key_family(k)
            if family is not None:
                usages[k].update(card_consumers[family])

    # Sort locations deterministically
    return {k: sorted(usages[k]) for k in keys}


def load_keys_from_csv(path: Path) -> list[tuple[str, str]]:
    """Load key-value pairs from strings.csv in original row order."""
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return [(row["keys"], row["en"]) for row in reader if row.get("keys")]


def build_brief_rows(root: Path, strings_csv_path: Path) -> list[dict[str, str]]:
    """Compile the per-key translator brief rows."""
    pairs = load_keys_from_csv(strings_csv_path)
    keys = [k for k, _ in pairs]
    usages = scan_key_usages(root, keys)

    rows: list[dict[str, str]] = []
    for key, en in pairs:
        locs = usages.get(key, [])
        where_used = "; ".join(locs) if locs else "unreferenced (dynamic)"
        placeholders = extract_placeholders(en)
        length_constraint = classify_length_constraint(key, en)
        glossary_term = classify_glossary_term(key, en)

        rows.append(
            {
                "key": key,
                "en": en,
                "where_used": where_used,
                "placeholders": placeholders,
                "length_constraint": length_constraint,
                "glossary_term": glossary_term,
            }
        )
    return rows


def generate_csv_text(rows: list[dict[str, str]]) -> str:
    """Format rows as standard CSV."""
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=[
            "key",
            "en",
            "where_used",
            "placeholders",
            "length_constraint",
            "glossary_term",
        ],
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def escape_markdown(text: str) -> str:
    """Escape pipes and format text safely for markdown tables."""
    return text.replace("|", "\\|").replace("\n", " ")


def generate_markdown_text(rows: list[dict[str, str]]) -> str:
    """Generate the authoritative TRANSLATOR_BRIEF.md document."""
    lines = [
        "# Localization & Translator Brief",
        "",
        "> **Scope**: Authoritative reference and per-key translator guide for Project Rogue Play (#59).  ",
        "> **Source of Truth**: [`game/i18n/strings.csv`](../../game/i18n/strings.csv) and [`docs/GLOSSARY.md`](../GLOSSARY.md).  ",
        "> **Generated by**: [`game/tools/ci/generate_translator_brief.py`](../../game/tools/ci/generate_translator_brief.py).  ",
        f"> **Total Translation Keys**: {len(rows)} keys.  ",
        "",
        "---",
        "",
        "## 1. Overview & Translation Rules",
        "",
        "Project Rogue Play requires that every player-facing string be referenced via translation keys in [`game/i18n/strings.csv`](../../game/i18n/strings.csv). Translators and automated localization agents must follow these mandatory rules:",
        "",
        "1. **Never alter key identifiers**: The `key` column is immutable code syntax.",
        "2. **Strict placeholder preservation**: Format specifiers (`%s`, `%d`, `%d%%`) must be preserved exactly in count, type, and order. Do not drop or translate placeholders.",
        "3. **Respect length budgets**: Mobile or desktop UI containers have strict spatial budgets (see §2 for container constraints).",
        "4. **Glossary term consistency**: Terms defined in the game glossary (`Allure`, `Stance`, `Composure`, `Abandon`, `Weak`, `Climax`, `Content Tiers`) must use consistent terminology across all cards and UI panels.",
        "5. **Clean vs Adult Tiers**: Strings tagged with `Content Tiers (T0 / T1 / T2)` reference content tags. T0 is the tag for assets with no adult content. T1 is suggestive and T2 is explicit. Owner, 2026-11-12: both may appear in the Steam/PC base game, and explicit content may affect gameplay. The earlier T2-is-DLC rule is superseded. Never insert minor-coded phrasing or prohibited terms. English source strings in the table are copied from strings.csv and may still say the older depot wording.",
        "",
        "---",
        "",
        "## 2. CJK UI Localization Architecture (zh-Hans, Japanese, Korean)",
        "",
        "Translating English desktop roguelike interfaces into East Asian languages (Simplified Chinese `zh-Hans`, Japanese `ja`, and Korean `ko`) involves core typographic and layout differences. The following guidelines govern UI layout adaptations:",
        "",
        "### 2.1 Font Selection & Han Unification Variants",
        "",
        "- **The Han Unification Challenge**: Unicode unifies Han ideographs across Chinese, Japanese, and Korean (CJK) into shared code points. However, national typographic standards dictate distinct glyph stroke shapes (e.g. `返`, `直`, `骨`, `刃`). A single generic font will display incorrect or culturally alien glyph variants for one or more locales.",
        "- **Recommended Solution**: Configure Godot's `Theme` font overrides with distinct locale-specific fallback chains (e.g., *Noto Sans CJK SC* for zh-Hans, *Noto Sans CJK JP* for Japanese, and *Noto Sans CJK KR* for Korean).",
        "- **Korean Precomposed Hangul**: Korean requires fonts containing all 11,172 precomposed Hangul syllables (Unicode block `U+AC00..U+D7A3`), not merely common subsets.",
        "- **Visual Density & Line Height**: CJK ideographs occupy uniform square em-boxes without Latin ascenders or descenders. To avoid vertical crowding in buttons and card text bodies, line heights should be set to 1.35–1.5× font size.",
        "- **Sources**: W3C *Requirements for Japanese Text Layout* (JLREQ §3.1), W3C *Requirements for Chinese Text Layout* (CLREQ §2.1), Adobe *Source Han Sans Technical Specification*.",
        "- > [!WARNING]",
        "- > `[UNVERIFIED IN LOCAL BUILD]`: Godot 4.7.2's `TextServerAdvanced` fallback font chain and binary asset overhead for CJK font packs have not yet been profiled in this repository's Linux/Windows export templates.",
        "",
        "### 2.2 Line Wrapping & Kinsoku Shori (Forbidden Boundary Rules)",
        "",
        "- **Word Boundaries vs Character Wrapping**:",
        "  - **English**: Splits words by whitespace.",
        "  - **Chinese & Japanese**: Contain no spaces between words. Text wraps at character boundaries, subject to strict prohibition rules (*Kinsoku Shori* / 禁則処理).",
        "  - **Korean**: Uses spaces between word units (*eojeol*). In UI boxes, Korean may wrap either by word (preferred for legibility) or by character. Breaking words arbitrarily impairs reading comprehension.",
        "- **Forbidden Line-Start Punctuation (Line-Head Kinsoku)**: Characters that must NEVER appear at the start of a line include closing brackets (`)`, `]`, `}`, `）`, `】`), punctuation marks (`、`, `。`, `,`, `.`, `!`, `?`), and small kana (`っ`, `ゃ`, `ゅ`, `ょ`).",
        "- **Forbidden Line-End Punctuation (Line-End Kinsoku)**: Characters that must NEVER appear at the end of a line include opening brackets (`(`, `[`, `{`, `（`, `【`) and currency symbols.",
        "- **Godot Autowrap Configuration**: Card bodies (`card.<id>.text`) must use `AUTOWRAP_WORD_SMART` with Godot 4 `TextServerAdvanced` (ICU line break engine enabled) to prevent single-character punctuation orphans on subsequent lines.",
        "- **Sources**: Unicode Standard Annex #14 (*Unicode Line Breaking Algorithm*), W3C JLREQ §3.1.7 (*Line Breaking Rules*), Godot Engine 4 Documentation (*Internationalization - Text Server*).",
        "- > [!WARNING]",
        "- > `[UNVERIFIED IN LOCAL BUILD]`: Automated text bounds checking on two-faced stance card frames (`card_frame.gd`) under ICU autowrap has not yet been visually smoke-tested with real CJK text in-editor.",
        "",
        "### 2.3 Pluralization & Classifier Semantics",
        "",
        "- **Absence of Grammatical Plural Inflection**: English enforces grammatical pluralization (`1 card` vs `2 cards`). CJK languages do not conjugate nouns or verbs for plurals. For example, `%d cards` translates directly as `카牌 %d장` (zh-Hans), `%d枚のカード` (ja), or `%d장의 카드` (ko) without requiring branching plural forms (`one` vs `other`).",
        "- **Count Classifiers (Measure Words)**: When translating quantities, appropriate classifiers should be used for game entities:",
        "  - **Cards**: `张` (zh-Hans), `枚` (ja), `장` (ko).",
        "  - **Turns**: `回合` (zh-Hans), `ターン` (ja), `턴` (ko).",
        "  - **Energy**: `点` (zh-Hans), `エネルギー` (ja), `에너지` (ko).",
        "- **Sources**: Unicode Common Locale Data Repository (CLDR) *Plural Rules*, W3C CLREQ §3.2.",
        "- > [!NOTE]",
        "- > `[UNVERIFIED IN LOCAL BUILD]`: Godot `TranslationServer.tr_n()` plural branching is not currently utilized by `strings.csv` format strings. If complex pluralization is introduced in future milestones, CLDR plural evaluation should be validated.",
        "",
        "---",
        "",
        "## 3. Per-Key Translator Brief Table",
        "",
        "The table below enumerates all keys currently defined in the game, their English source, primary code locations, placeholder constraints, length budgets, and governing glossary terms.",
        "",
        "| Key | English Text | Where Used | Placeholders | Length Budget | Glossary Term |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]

    for r in rows:
        key = escape_markdown(r["key"])
        en = escape_markdown(r["en"])
        used = escape_markdown(r["where_used"])
        ph = escape_markdown(r["placeholders"])
        lc = escape_markdown(r["length_constraint"])
        gt = escape_markdown(r["glossary_term"])
        lines.append(f"| `{key}` | {en} | {used} | `{ph}` | {lc} | {gt} |")

    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--strings-csv",
        type=Path,
        default=DEFAULT_STRINGS_CSV,
        help="Path to game/i18n/strings.csv",
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=DEFAULT_MD_OUT,
        help="Path to output markdown brief",
    )
    parser.add_argument(
        "--out-csv",
        type=Path,
        default=DEFAULT_CSV_OUT,
        help="Path to output CSV brief",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check that generated files on disk match generator output",
    )
    args = parser.parse_args(argv)

    root = PROJECT_ROOT
    rows = build_brief_rows(root, args.strings_csv)
    md_content = generate_markdown_text(rows)
    csv_content = generate_csv_text(rows)

    if args.check:
        errors = []
        if not args.out_md.exists():
            errors.append(f"Missing markdown output: {args.out_md}")
        else:
            existing_md = args.out_md.read_text(encoding="utf-8")
            if existing_md != md_content:
                errors.append(f"Out-of-date markdown file: {args.out_md}")

        if not args.out_csv.exists():
            errors.append(f"Missing CSV output: {args.out_csv}")
        else:
            existing_csv = args.out_csv.read_text(encoding="utf-8")
            if existing_csv != csv_content:
                errors.append(f"Out-of-date CSV file: {args.out_csv}")

        if errors:
            for err in errors:
                print(f"generate_translator_brief: {err}", file=sys.stderr)
            return 1
        print(f"generate_translator_brief: PASS ({len(rows)} keys verified)")
        return 0

    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_csv.parent.mkdir(parents=True, exist_ok=True)

    args.out_md.write_text(md_content, encoding="utf-8")
    args.out_csv.write_text(csv_content, encoding="utf-8")
    print(f"generate_translator_brief: Wrote {len(rows)} keys to {args.out_md} and {args.out_csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
