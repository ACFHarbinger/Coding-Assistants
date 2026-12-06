"""Read the sourced partial order in the lore bible's backstory section."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from src.dashboard.lore import concordance as lore_concordance
from src.dashboard.lore import index as lore_index

_HEADER = "## 8. Backstory timeline"
_SPINE = re.compile(r"^(\d+)\.\s+(.+)$")
_TITLE = re.compile(r"^\*\*(.+?)\*\*(.*)$")
_RELATIVE = re.compile(r"^\s*(?:\(§[^)]+\))?\s*,\s*(before|after)\s+([^.;]+)", re.I)
_UNPLACED = "**Not placed:**"
_UNKNOWN_ORDER = re.compile(
    r"\b(?:not dated|not placed|not ordered|undated|order (?:is )?unknown)\b", re.I
)

# The bible refers to the Staying beat by its outcome in the Reward entry.
# This maps that exact phrasing to its named beat without defining a new event.
_REFERENCE_WORDING = {"she has chosen to stay": "staying"}


@dataclass(frozen=True)
class Entry:
    title: str
    quote: str
    line: int
    relation: tuple[str, str, str] | None = None

    @property
    def id(self) -> str:
        return _key(self.title).replace(" ", "-")


def _key(text: str) -> str:
    text = lore_concordance._normalize(text)
    return " ".join(re.findall(r"\w+", text))


def _error(message: str) -> lore_index.LoreIndexError:
    return lore_index.LoreIndexError(f"{lore_index.LORE_BIBLE_REL} §8: {message}")


def _collect(lines: list[str], start: int, end: int) -> list[tuple[int, str]]:
    """Read block starts and join Markdown prose continuations."""
    blocks: list[tuple[int, str]] = []
    for i in range(start + 1, end):
        text = lines[i].strip()
        if not text or text == "Relative order only; unplaced items at the end." or text == "---":
            continue
        if lines[i].startswith(("  ", "\t")) and blocks and lines[i - 1].strip():
            line, old = blocks[-1]
            blocks[-1] = (line, f"{old} {text}")
        else:
            blocks.append((i + 1, text))
    return blocks


def _entry(line: int, text: str) -> Entry:
    match = _TITLE.fullmatch(text)
    if not match:
        raise _error(f"line {line}: expected a bold event title")
    title = match[1].rstrip(".")
    relative = _RELATIVE.match(match[2])
    relation = (relative[1].lower(), relative[2].strip(), relative[0].strip(" ,")
                ) if relative else None
    return Entry(title, text, line, relation)


def _reference(raw: str, spine: list[Entry], titles: dict[str, str]) -> str | None:
    key = _key(raw).removeprefix("the ")
    if match := re.fullmatch(r"item (\d+)", key):
        number = int(match[1])
        return spine[number - 1].id if 1 <= number <= len(spine) else None
    return titles.get(_REFERENCE_WORDING.get(key, key))


def _check_constraints(edges: list[dict], ids: set[str]) -> None:
    successors = {key: set() for key in ids}
    for row in edges:
        successors[row["before"]].add(row["after"])
    finished = set()
    visiting = set()

    def visit(key: str):
        if key in visiting:
            raise _error(f"conflicting constraints form a cycle at {key!r}")
        if key in finished:
            return
        visiting.add(key)
        for neighbor in sorted(successors[key]):
            visit(neighbor)
        visiting.remove(key)
        finished.add(key)

    for key in sorted(ids):
        visit(key)


def parse_timeline(lines: list[str], index: dict) -> dict:
    """Parse sourced events from §8 using the index's canonical vocabulary."""
    rel = lore_index.LORE_BIBLE_REL
    if lines.count(_HEADER) != 1:
        raise _error(f"expected exactly one {_HEADER!r} heading")
    start, end = lore_index._section_span(lines, _HEADER, rel)
    anchor = lore_index._anchor(_HEADER)
    spine: list[Entry] = []
    constrained: list[Entry] = []
    unplaced: list[Entry] = []
    seen_tail = False
    seen_unplaced = False

    for line, text in _collect(lines, start, end):
        if match := _SPINE.fullmatch(text):
            if seen_tail or int(match[1]) != len(spine) + 1:
                raise _error(f"line {line}: expected consecutive numbered spine items "
                             "starting at 1 before the unnumbered material")
            spine.append(_entry(line, match[2]))
            continue
        seen_tail = True
        if text.startswith(_UNPLACED) and not seen_unplaced:
            seen_unplaced = True
            items = [item.strip().rstrip(".") for item in
                     text.removeprefix(_UNPLACED).split(";")]
            if not all(items):
                raise _error(f"line {line}: empty unplaced item")
            unplaced.extend(Entry(item, item, line) for item in items)
            continue
        if seen_unplaced:
            raise _error(f"line {line}: unexpected text after the unplaced list")
        event = _entry(line, text)
        if event.relation:
            constrained.append(event)
        elif _UNKNOWN_ORDER.search(event.quote):
            unplaced.append(event)
        else:
            raise _error(f"line {line}: unnumbered event lacks an explicit placement or "
                         "an unknown-order note")
    if not spine:
        raise _error("numbered spine is missing")

    events = spine + constrained + unplaced
    ids = {event.id for event in events}
    if "" in ids or len(ids) != len(events):
        raise _error("event titles must produce distinct nonempty IDs")

    def source(quote: str, line: int) -> dict:
        return lore_index._source(rel, anchor, quote, line)

    titles = {_key(event.title).removeprefix("the "): event.id
              for event in spine + constrained}
    if len(titles) != len(spine) + len(constrained):
        raise _error("event titles are ambiguous as placement references")
    edges = []
    for event in spine + constrained:
        if event.relation is None:
            continue
        direction, wording, quote = event.relation
        other = _reference(wording, spine, titles)
        if other is None:
            raise _error(f"line {event.line}: unknown placement reference {wording!r}")
        before, after = (event.id, other) if direction == "before" else (other, event.id)
        edges.append({"before": before, "after": after, "source": source(quote, event.line)})
    _check_constraints(edges, ids)

    _, names, _ = lore_concordance._vocabulary(index)
    aliases = (re.compile(r"(?<!\w)(?:" + "|".join(
        re.escape(name) for name in sorted(names, key=lambda name: (-len(name), name))
    ) + r")(?!\w)") if names else None)

    def row(event: Entry) -> dict:
        label = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", event.quote).replace("**", "")
        # Strip only link destinations in entity lookup. Preserve the actual
        # source prose and the Markdown label's wording in the cited fields.
        entity_ids = sorted({key for match in aliases.finditer(lore_concordance._normalize(label))
                             for key in names[match[0]]}) if aliases else []
        return {"id": event.id, "text": event.quote, "entity_ids": entity_ids,
                "source": source(event.quote, event.line)}

    return {"spine": [row(event) for event in spine],
            "constrained": [row(event) for event in constrained],
            "unplaced": [row(event) for event in unplaced],
            "constraints": edges}


def build_timeline(repo: Path) -> dict:
    lines = lore_index._read_lines(repo, lore_index.LORE_BIBLE_REL)
    return parse_timeline(lines, lore_index.build_index(repo))
