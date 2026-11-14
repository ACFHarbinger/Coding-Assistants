"""Banned-tag rule: the only content filter in the repo.

One deny file, ``config/banned_tags.txt`` — one exact tag per line, written by
the owner, no aliases or generated variants. Matching is whole-tag equality
after :func:`normalize` (case-insensitive; ``_``, ``-`` and space are
equivalent). No substring, fuzzy, or probabilistic matching exists here, and
no second filter, list, or check exists anywhere in the repo.

:func:`check` is called at exactly two points:

- before download, on the source's tag list (crawl pre-download chain);
- before an item enters the dataset or catalogue, on its final tags.

Nothing else calls it. Prompts and captions are not checked. On a match the
item is skipped and never stored, and :func:`log_hit` appends one line —
timestamp, source, item id, matched deny-line number — to the local log,
which never contains a keyword.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Iterable

_REPO_ROOT = Path(__file__).resolve().parents[2]
DENY_FILE = _REPO_ROOT / "config" / "banned_tags.txt"
LOG_FILE = _REPO_ROOT / "config" / "banned_tags.log"

_SEPARATORS = str.maketrans({"-": "_", " ": "_"})


class BannedTagsError(Exception):
    """The deny file is missing or empty; refusing to pass anything."""


def normalize(tag: object) -> str:
    """The one tag fold: strip, casefold, ``-`` and space become ``_``."""
    return str(tag or "").strip().casefold().translate(_SEPARATORS)


def parse_tags(text: object) -> list[str]:
    """Comma- or newline-separated tag string -> normalized tags, order kept."""
    out: list[str] = []
    for chunk in str(text or "").replace("\n", ",").split(","):
        tag = normalize(chunk)
        if tag and tag not in out:
            out.append(tag)
    return out


def _lines() -> list[str]:
    try:
        raw = DENY_FILE.read_text(encoding="utf-8")
    except OSError as exc:
        raise BannedTagsError(f"deny file unreadable: {DENY_FILE}: {exc}") from exc
    lines = [normalize(line) for line in raw.splitlines()]
    lines = [line for line in lines if line]
    if not lines:
        raise BannedTagsError(f"deny file is empty: {DENY_FILE}")
    return lines


def check(tags: Iterable[object]) -> int | None:
    """Return the 1-based deny-line number of the first whole-tag hit, else None."""
    index: dict[str, int] = {}
    for number, tag in enumerate(_lines(), 1):
        index.setdefault(tag, number)
    for raw in tags:
        hit = index.get(normalize(raw))
        if hit is not None:
            return hit
    return None


def log_hit(*, source: str, item: str, line: int) -> None:
    """Append one log line: timestamp, source, item id, matched line number.

    The matched tag is never written — only its line number.
    """
    stamp = datetime.now(UTC).isoformat(timespec="seconds")
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as handle:
        handle.write(f"ts={stamp} source={source} item={item} line={line}\n")
