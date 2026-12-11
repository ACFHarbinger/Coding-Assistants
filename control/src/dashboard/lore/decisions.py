"""Read-only overseer-decision ledger for the atlas (#321).

Scans ``docs/design/**/*.md`` for every *dated* overseer decision and the
canon rule lines of lore_bible §1, and answers "what did the overseer decide,
where, and when?" — never writes to the docs.

Patterns captured (per line, first match wins per pattern):

* parentheticals containing "overseer" and a date:
  ``(overseer, 2026-11-28)``, ``(Overseer Cross, 2026-11-28)``,
  ``(overseer decision 2026-11-24)``, ``(overseer, 2026-11-20, #96)``,
  ``(overseer, 27 Nov 2026)`` — human dates are normalized to ISO 8601;
* inline ``overseer decision <date>`` / ``overseer decisions <date>``;
* numbered rule lines in lore_bible ``## 1. Canon rules`` (``date: null``).

Entry contract (consumed by #319; posted on the bus)::

    {"date": "2026-11-24" | null, "text": "...", "quote": "...",
     "file": "docs/design/...", "anchor": "#...", "line": 46,
     "entity_ids": ["sabine"], "supersedes": ["<file>:<line>", ...]}  # optional

``entity_ids`` resolve through the live index (ids, names, aliases — retired
names never resolve, #305). ``supersedes`` is present only on lines that say
"replace(s)/supersede(s)" and lists earlier decisions sharing an entity.
Order is deterministic: sorted by (file, line).

Route (registered in ``api.py``)::

    GET /lore/decisions → {"count": N, "decisions": [...]}

CLI twin (from ``control/`` with ``PYTHONPATH=.``)::

    python3 -m src.dashboard.lore.decisions [--repo PATH]
    python3 -m src.main lore-decisions

Caching mirrors the concordance (#300): results are lru_cached per process,
keyed by the stat signature of every scanned file plus the index inputs, so
repeat route calls are instant and a docs edit invalidates.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from common.paths import repo_root
from src.dashboard.lore.index import (
    LORE_BIBLE_REL,
    WORLD_MAP_REL,
    _anchor,
    build_index,
)
from src.dashboard.lore import portraits as lore_portraits

REPO_ROOT = repo_root()

# Decisions are read from the design docs only (docs/archive is out of scope).
DECISIONS_SCOPE = "docs/design"
CANON_RULES_HEADER = "## 1. Canon rules"

_ISO_DATE = r"20\d{2}-\d{2}-\d{2}"
_HUMAN_DATE = r"\d{1,2} [A-Z][a-z]{2} 20\d{2}"
_DATE = rf"(?:{_ISO_DATE}|{_HUMAN_DATE})"
# A parenthetical that mentions the overseer and contains a date.
_PAREN_RE = re.compile(r"\([^()\n]*\)")
_PAREN_OV_RE = re.compile(r"\boverseer\b", re.IGNORECASE)
_PAREN_DATE_RE = re.compile(rf"\b({_DATE})\b")
# Inline "overseer decision(s) <date>" outside any parenthetical.
_INLINE_RE = re.compile(
    rf"\boverseer(?:\s+cross)?\s+decisions?\s+({_DATE})\b", re.IGNORECASE)
_RULE_LINE_RE = re.compile(r"^\s*\d+\.\s+(.+)$")
_SUPERSEDES_RE = re.compile(r"\b(replaces?|supersedes?)\b", re.IGNORECASE)
_MD_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_MD_BOLD_RE = re.compile(r"[*_]{1,3}")
_MD_LIST_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
_WS_RE = re.compile(r"\s+")


def _normalize_date(raw: str) -> str | None:
    raw = raw.strip()
    if re.fullmatch(_ISO_DATE, raw):
        return raw
    try:
        return datetime.strptime(raw, "%d %b %Y").date().isoformat()
    except ValueError:
        return None


def _clean_text(quote: str) -> str:
    text = _MD_LINK_RE.sub(lambda m: m.group(1), quote)
    text = _MD_BOLD_RE.sub("", text)
    text = _MD_LIST_RE.sub("", text)
    return _WS_RE.sub(" ", text).strip()


def _alias_map(index: dict) -> list[tuple[str, str]]:
    """(surface name, canonical id) pairs from the LIVE index only."""
    pairs: list[tuple[str, str]] = []
    for group in ("characters", "regions", "factions"):
        for entry in index.get(group, []):
            pairs.append((entry["id"], entry["id"]))
            if entry.get("name"):
                pairs.append((entry["name"], entry["id"]))
            for alias in entry.get("aliases", []):
                pairs.append((alias, entry["id"]))
    # Longest first so "Lady Aurelia Vance" wins over "Aurelia".
    return sorted(pairs, key=lambda p: len(p[0]), reverse=True)


def _entity_ids(text: str, alias_pairs: list[tuple[str, str]]) -> list[str]:
    found: set[str] = set()
    lowered = text
    for surface, cid in alias_pairs:
        if not surface:
            continue
        pat = re.compile(r"(?<![0-9A-Za-z_])" + re.escape(surface) +
                         r"(?![0-9A-Za-z_])", re.IGNORECASE)
        if pat.search(lowered):
            found.add(cid)
    return sorted(found)


def scan_decisions(repo: Path, index: dict) -> list[dict]:
    """Pure scan: every decision entry in ``docs/design/**/*.md`` of ``repo``.

    Deterministic order: sorted by (file, line). ``index`` is only used for
    entity resolution, so tests can pass a stub.
    """
    repo = Path(repo)
    alias_pairs = _alias_map(index)
    scope = repo / DECISIONS_SCOPE
    entries: list[dict] = []
    if not scope.is_dir():
        return entries
    for path in sorted(scope.rglob("*.md")):
        rel = path.relative_to(repo).as_posix()
        lines = path.read_text(encoding="utf-8").splitlines()
        header = ""
        for lineno, line in enumerate(lines, 1):
            if line.startswith("#"):
                header = line
            stripped = line.strip()
            is_rule = (rel == LORE_BIBLE_REL
                       and header.strip() == CANON_RULES_HEADER
                       and bool(_RULE_LINE_RE.match(line)))
            date: str | None = None
            matched = False
            if is_rule:
                matched = True  # canon rule line: undated by nature, date=None
            else:
                for paren in _PAREN_RE.finditer(line):
                    text = paren.group(0)
                    if not _PAREN_OV_RE.search(text):
                        continue
                    m = _PAREN_DATE_RE.search(text)
                    if m:
                        date = _normalize_date(m.group(1))
                        matched = date is not None
                        if matched:
                            break
                if not matched:
                    m = _INLINE_RE.search(line)
                    if m:
                        date = _normalize_date(m.group(1))
                        matched = date is not None
            if not matched:
                continue
            quote = stripped
            entry = {
                "date": date,
                "text": _clean_text(quote),
                "quote": quote,
                "file": rel,
                "anchor": _anchor(header) if header else "#",
                "line": lineno,
                "entity_ids": _entity_ids(quote, alias_pairs),
            }
            entries.append(entry)
    entries.sort(key=lambda e: (e["file"], e["line"]))
    # supersedes: lines that say replace/supersede link to earlier decisions
    # sharing at least one entity id.
    for i, entry in enumerate(entries):
        if not _SUPERSEDES_RE.search(entry["quote"]):
            continue
        if not entry["entity_ids"]:
            continue
        keys = [f"{e['file']}:{e['line']}" for e in entries[:i]
                if set(e["entity_ids"]) & set(entry["entity_ids"])]
        if keys:
            entry["supersedes"] = keys
    return entries


def _signature(repo: Path) -> tuple:
    sig = []
    scope = repo / DECISIONS_SCOPE
    paths = sorted(scope.rglob("*.md")) if scope.is_dir() else []
    paths += [repo / LORE_BIBLE_REL, repo / WORLD_MAP_REL,
              repo / lore_portraits.MANIFEST_REL,
              repo / lore_portraits.CONCEPTS_MANIFEST_REL]
    for path in paths:
        try:
            st = path.stat()
        except FileNotFoundError:
            continue
        sig.append((path.relative_to(repo).as_posix(), st.st_mtime_ns,
                    st.st_size))
    return tuple(sig)


@lru_cache(maxsize=4)
def _cached(repo: Path, signature: tuple) -> dict:
    index = build_index(repo)
    decisions = scan_decisions(repo, index)
    return {"count": len(decisions), "decisions": decisions}


def decisions(repo: Path) -> dict:
    """Cached decision ledger for the checkout at ``repo`` (concordance-style)."""
    repo = Path(repo).resolve()
    return _cached(repo, _signature(repo))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Overseer decision ledger (#321, read-only)")
    parser.add_argument("--repo", default=str(REPO_ROOT))
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    report = decisions(repo)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
