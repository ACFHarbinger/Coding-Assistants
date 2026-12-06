"""Read-only spellings and source references for the Atlas lexicon."""

from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import posixpath
import re

from src.dashboard.lore import index as lore_index
from src.dashboard.lore import portraits as lore_portraits


_HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_LINK = re.compile(r"!?\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_NAME = re.compile(r"(?<!\w)[^\W\d_]+(?!\w)")
_APOSTROPHES = str.maketrans({"’": "'", "‘": "'"})


def _normalize(value: str) -> str:
    return value.translate(_APOSTROPHES).lower()


def _files(repo: Path) -> list[Path]:
    docs = repo / "docs"
    files = [*(docs / "design/bibles").rglob("*.md"),
             *(docs / "design/characters").rglob("*.md")]
    files.extend(docs / name for name in (
        "GLOSSARY.md", "design/game_design_document.md", "design/run_structure.md")
        if (docs / name).is_file())
    return sorted(files)


def _vocabulary(index: dict) -> tuple[dict, dict, dict]:
    entities = {}
    names = defaultdict(set)
    briefs = defaultdict(set)
    groups = {group: index.get(group, []) for group in ("characters", "regions", "factions")}
    groups["buildings"] = [building for region in groups["regions"]
                           for building in region.get("buildings") or []]
    for group, rows in groups.items():
        for row in rows:
            key = row["id"]
            name = row.get("name") or row.get("title") or key
            aliases = set(row.get("aliases") or [])
            entities[key] = {"id": key, "name": name, "group": group, "aliases": aliases}
            if (brief := row.get("brief")) and brief.get("file"):
                briefs[brief["file"]].add(key)
    # The index exports character and region aliases, while its source table
    # also has faction and graph spellings. Preserve shared names across kinds.
    for alias, key in lore_index._ALIASES.items():
        if key in entities:
            entities[key]["aliases"].add(alias)
    for key, row in entities.items():
        row["aliases"] = sorted(row["aliases"])
        for name in (key, row["name"], *row["aliases"]):
            names[_normalize(name)].add(key)
    return entities, names, briefs


def _near_spellings(entities: dict, names: dict) -> dict[str, set[str]]:
    """Index one-edit variants of single-word, title-cased character aliases."""
    edits = defaultdict(set)
    for spelling, keys in names.items():
        if len(spelling) < 6 or not spelling.isalpha() or len(keys) != 1:
            continue
        key = next(iter(keys))
        row = entities[key]
        if row["group"] != "characters" or (
            spelling.title() not in row["aliases"] and spelling.title() != row["name"]
        ):
            continue
        for i, ch in enumerate(spelling):
            left, right = spelling[:i], spelling[i + 1:]
            edits["delete:" + left + right].add(key)
            edits[left + "*" + right].add(key)
            if i + 1 < len(spelling):
                edits[left + spelling[i + 1] + ch + spelling[i + 2:]].add(key)
        edits["exact:" + spelling].add(key)
    return edits


def _suggest(word: str, edits: dict) -> set[str]:
    keys = set(edits.get(word, ()))
    keys.update(edits.get("delete:" + word, ()))
    for i in range(len(word)):
        left, right = word[:i], word[i + 1:]
        keys.update(edits.get(left + "*" + right, ()))
        keys.update(edits.get("exact:" + left + right, ()))
    return keys


def _lines(path: Path):
    """Yield content with GitHub-style heading anchors and one-based lines."""
    anchor = ""
    fence = None
    seen = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if delimiter := _FENCE.match(line):
            marker = delimiter[1]
            if fence is None:
                fence = marker
            elif marker.startswith(fence) and not line[delimiter.end():].strip():
                fence = None
        elif not fence and (heading := _HEADING.match(line)):
            base = lore_index._anchor(heading[1] + " " + heading[2])
            anchor = base
            suffix = 1
            while anchor in seen:
                anchor = f"{base}-{suffix}"
                suffix += 1
            seen.add(anchor)
        if line.strip():
            yield number, anchor, line


def scan(repo: Path, paths: list[Path], index: dict) -> dict:
    """Build occurrence and advisory-finding rows from an index and Markdown."""
    entities, names, briefs = _vocabulary(index)
    if not entities:
        return {"entities": [], "findings": []}
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(
        re.escape(word) for word in sorted(names, key=lambda word: (-len(word), word))
    ) + r")(?!\w)")
    edits = _near_spellings(entities, names)
    # Retired fiction (#305): reported as `retired`, never as `near_miss`.
    retired = {_normalize(row["name"]): row["former_of"]
               for row in index.get("retired_names") or []}
    retired_pattern = re.compile(r"(?<!\w)(?:" + "|".join(
        re.escape(word) for word in sorted(retired, key=lambda word: (-len(word), word))
    ) + r")(?!\w)") if retired else None
    retired_words = {word for name in retired for word in _NAME.findall(name)}
    occurrences = defaultdict(list)
    findings = []
    for path in paths:
        rel = path.relative_to(repo).as_posix()
        for number, anchor, line in _lines(path):
            source = {"file": rel, "anchor": anchor, "line": number, "context": line.strip()}
            for link in _LINK.finditer(line):
                target = posixpath.normpath(posixpath.join(
                    posixpath.dirname(rel), link[2].split("#", 1)[0]))
                expected = briefs.get(target, set())
                actual = names.get(_normalize(link[1]), set())
                if expected and actual and expected.isdisjoint(actual):
                    findings.append({**source, "kind": "alias_mismatch", "text": link[1],
                                     "entity_ids": sorted(expected), "label_ids": sorted(actual)})
            # Keep the visible labels, excluding link destinations from matching.
            visible = _LINK.sub(r"\1", line)
            normalized = _normalize(visible)
            for hit in pattern.finditer(normalized):
                for key in sorted(names[hit[0]]):
                    occurrences[key].append({**source, "text": visible[hit.start():hit.end()]})
            if retired_pattern:
                for hit in retired_pattern.finditer(normalized):
                    findings.append({**source, "kind": "retired",
                                     "text": visible[hit.start():hit.end()],
                                     "entity_ids": [retired[hit[0]]]})
            for word in sorted(set(_NAME.findall(visible))):
                if len(word) < 5 or not word.istitle():
                    continue
                spelling = _normalize(word)
                if spelling in names or spelling in retired_words:
                    continue
                candidates = _suggest(spelling, edits)
                if len(candidates) == 1:
                    findings.append({**source, "kind": "near_miss", "text": word,
                                     "entity_ids": sorted(candidates)})
    return {
        "entities": [{**row, "occurrences": occurrences[key]}
                     for key, row in sorted(entities.items())],
        "findings": findings,
    }


@lru_cache(maxsize=4)
def _cached(repo: Path, signature: tuple) -> dict:
    paths = [repo / rel for rel, *_ in signature if rel.endswith(".md")]
    return scan(repo, paths, lore_index.build_index(repo))


def concordance(repo: Path, term: str | None = None) -> dict:
    """Cache by checkout and source metadata, including the world-map input."""
    repo = repo.resolve()
    signature = []
    index_inputs = (lore_index.WORLD_MAP_REL, lore_portraits.MANIFEST_REL,
                    lore_portraits.CONCEPTS_MANIFEST_REL,
                    *(row["path"] for row in lore_portraits.PORTRAITS.values()))
    for path in [*_files(repo), *(repo / rel for rel in index_inputs)]:
        try:
            stat = path.stat()
        except FileNotFoundError:
            continue  # Index builder decides which inputs are required.
        signature.append((path.relative_to(repo).as_posix(), stat.st_mtime_ns,
                          stat.st_ctime_ns, stat.st_size))
    report = _cached(repo, tuple(signature))
    if term is None:
        return report
    needle = _normalize(term.strip())
    matching = [entity for entity in report["entities"]
                if needle in {_normalize(name) for name in
                              (entity["id"], entity["name"], *entity["aliases"])}]
    keys = {entity["id"] for entity in matching}
    return {"entities": matching, "findings": [
        finding for finding in report["findings"]
        if keys.intersection(finding["entity_ids"] + finding.get("label_ids", []))
        or _normalize(finding["text"]) == needle
    ]}
