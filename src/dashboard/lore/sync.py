"""Engine-vs-lore sync report for the atlas (#262, report-only data).

Compares what the engine data says with what the lore docs say, so the
Atlas sync panel can show drift without ever writing to either side:

- Annex wings: ``game/data/hub/annex_wings.json`` (engine truth) vs wing
  names mentioned in the lore docs (bible, character briefs, roster doc,
  home-base spec).
- Annex residents: ``residents_added`` character ids in the wings file vs
  the lore index character ids.

Report-only: this module never fails a build and never writes markdown
or engine data. Stdlib only.

CLI (from ``control/`` with ``PYTHONPATH=.``)::

    python3 -m src.dashboard.lore.sync [--repo PATH]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from common.paths import repo_root
from src.dashboard.lore.index import (
    CHARACTERS_DIR_REL,
    LORE_BIBLE_REL,
    LoreIndexError,
    SQUAD2_DOC_REL,
    build_index,
)

REPO_ROOT = repo_root()

ANNEX_WINGS_REL = "game/data/hub/annex_wings.json"
HOME_BASE_SPEC_REL = "docs/planning/home-base-and-romance-spec-v0.md"

# Docs scanned for Annex wing / resident mentions.
SYNC_SCAN_FILES = (LORE_BIBLE_REL, SQUAD2_DOC_REL, HOME_BASE_SPEC_REL)


def _doc_texts(repo: Path) -> dict[str, str]:
    texts: dict[str, str] = {}
    scan = list(SYNC_SCAN_FILES)
    chars_dir = repo / CHARACTERS_DIR_REL
    if chars_dir.is_dir():
        scan.extend(str(p.relative_to(repo)) for p in sorted(chars_dir.glob("*.md")))
    for rel in scan:
        path = repo / rel
        if path.is_file():
            texts[rel] = path.read_text(encoding="utf-8")
    return texts


def build_sync_report(repo: Path) -> dict:
    """Build the engine-vs-lore sync report. Never raises on lore breakage."""
    repo = Path(repo)
    report: dict = {"report_only": True, "annex_wings": {}, "residents": {}}

    wings_path = repo / ANNEX_WINGS_REL
    if not wings_path.is_file():
        report["annex_wings"] = {"error": f"{ANNEX_WINGS_REL}: not found"}
        return report
    wings_data = json.loads(wings_path.read_text(encoding="utf-8"))
    texts = _doc_texts(repo)

    engine_wings = []
    missing_in_docs = []
    for wing in wings_data.get("wings", []):
        name = wing.get("name", "")
        wid = wing.get("id", "")
        hits = sorted(rel for rel, text in texts.items()
                      if name and name.lower() in text.lower())
        engine_wings.append({
            "id": wid,
            "name": name,
            "named_in_docs": bool(hits),
            "doc_files": hits,
        })
        if not hits:
            missing_in_docs.append(wid)
    report["annex_wings"] = {
        "source": ANNEX_WINGS_REL,
        "engine": engine_wings,
        "missing_in_docs": missing_in_docs,
    }

    resident_ids = sorted({r for w in wings_data.get("wings", [])
                           for lvl in w.get("levels", [])
                           for r in lvl.get("residents_added", [])})
    index_error = None
    known_ids: set[str] = set()
    alias_ids: dict[str, str] = {}
    try:
        index = build_index(repo)
        known_ids = {c["id"] for c in index["characters"]}
        # Engine ids may be a character's alias (annex_wings.json uses "bailiff"
        # for cord_bound_bailiff, #322); resolve them, and report the mapping.
        alias_ids = {alias.casefold(): c["id"]
                     for c in index["characters"] for alias in c.get("aliases", [])}
    except LoreIndexError as exc:
        index_error = str(exc)
    by_alias = {r: alias_ids[r.casefold()] for r in resident_ids
                if r not in known_ids and r.casefold() in alias_ids}
    report["residents"] = {
        "engine_ids": resident_ids,
        "known_in_lore_index": sorted(r for r in resident_ids if r in known_ids or r in by_alias),
        "resolved_by_alias": dict(sorted(by_alias.items())),
        "unknown_in_lore_index": sorted(r for r in resident_ids
                                        if r not in known_ids and r not in by_alias),
        "index_error": index_error,
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Engine-vs-lore sync report (report-only)")
    parser.add_argument("--repo", default=str(REPO_ROOT), help="checkout to read")
    args = parser.parse_args(argv)
    report = build_sync_report(Path(args.repo).resolve())
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0  # report-only: never fails the build


if __name__ == "__main__":
    sys.exit(main())
