"""Lore index builder for the atlas (``GET /lore/index``).

The design docs are the source of truth; this module reads them and never
writes back (roadmap rule 1). Stdlib only. Every parse problem raises
:class:`LoreIndexError` — the endpoint turns that into a 500, so a broken
doc fails loudly instead of serving a stale index.

Sources read:

- ``game/data/world_map/world_map.json`` — spatial data only (rule 2)
- ``docs/design/bibles/lore_bible.md`` — §2.1 geography, §4 factions, §5/§6
  character lore, §7 relationship mermaid
- ``docs/design/characters/*/*.md`` — card titles (the character index's ``brief`` field)
- ``docs/design/characters/playable/yuzuki.md`` — squad 2 membership (slot line)
- ``game/data/assets/manifest.json`` — portrait tiers (via lore_portraits)

Source references are ``{file, anchor, quote, line}``: ``anchor`` is the
GitHub-style slug of the section header, ``quote`` a verbatim substring of
one line under that section. ``line`` is computed at index time and is
never stored — pass ``include_lines=False`` (the CLI's ``--fixture``) for
the byte-reproducible, committable shape.
"""

from __future__ import annotations

# Module imports kept as package attributes (callers and tests patch some of them).
import json  # noqa: F401
import re  # noqa: F401
from pathlib import Path  # noqa: F401

from .parse import (  # noqa: F401
    LoreIndexError,
    _anchor,
    _bible_source,
    _fnv1a64,
    _parse_brief,
    _parse_mermaid,
    _parse_world_map,
    _quote_line,
    _read_lines,
    _resolve_alias,
    _section_span,
    _source,
    build_index,
    dumps,
)
from .tables import (  # noqa: F401
    _ALIASES,
    _CHARACTERS,
    _EDGE_ARROW_STYLES,
    _EDGE_LINE,
    _FACTIONS,
    _HEADER,
    _NODE_DECL,
    _REGION_ALIASES,
    _RETIRED_HEADER,
    _RETIRED_NAMES,
    _SHARED_NAMES,
    _SQUAD2_QUOTE,
    _SUBGRAPH,
    CHARACTERS_DIR_REL,
    CONFIDENCE_VALUES,
    EDGE_STYLES,
    INDEX_VERSION,
    LORE_BIBLE_REL,
    SQUAD2_DOC_REL,
    WORLD_MAP_REL,
    _check_unique_names,
)
