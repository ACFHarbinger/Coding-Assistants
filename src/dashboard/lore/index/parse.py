"""Lore source parsing and building the lore index.

Part of :mod:`src.dashboard.lore.index` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import json
import re
from pathlib import Path


class LoreIndexError(Exception):
    """A lore doc changed shape; the index must not be served."""


def _fnv1a64(text: str) -> str:
    h = 0xCBF29CE484222325
    for byte in text.encode("utf-8"):
        h ^= byte
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return f"{h:016x}"


def _anchor(header_line: str) -> str:
    text = re.sub(r"^#+\s*", "", header_line).strip()
    text = re.sub(r"[^\w\s-]", "", text.lower())
    return "#" + text.replace(" ", "-")


def _read_lines(repo: Path, rel: str) -> list[str]:
    path = repo / rel
    if not path.is_file():
        raise LoreIndexError(f"{rel}: file not found")
    return path.read_text(encoding="utf-8").splitlines()


def _section_span(lines: list[str], header: str, rel: str) -> tuple[int, int]:
    """Return [start, end) line indices of the section with this exact header.

    The header must match character for character (after stripping
    surrounding whitespace): a renamed or removed section fails the build
    loudly instead of silently re-anchoring somewhere else.
    """
    start = None
    for i, line in enumerate(lines):
        if line.strip() == header:
            start = i
            break
    if start is None:
        raise LoreIndexError(f"{rel}: section header not found (renamed or removed?): "
                             f"{header!r}")
    level = len(_HEADER.match(lines[start]).group(1))
    end = len(lines)
    for j in range(start + 1, len(lines)):
        m = _HEADER.match(lines[j])
        if m and len(m.group(1)) <= level:
            end = j
            break
    return start, end


def _quote_line(lines: list[str], start: int, end: int, quote: str, rel: str, anchor: str) -> int:
    for i in range(start + 1, end):
        if quote in lines[i]:
            return i + 1  # 1-based, computed at index time
    raise LoreIndexError(f"{rel} {anchor}: quote not found: {quote!r}")


def _source(rel: str, anchor: str, quote: str, line: int | None) -> dict:
    ref = {"file": rel, "anchor": anchor, "quote": quote}
    ref["line"] = line
    return ref


def _bible_source(lines: list[str], header: str, quote: str, rel: str,
                  include_lines: bool) -> dict:
    start, end = _section_span(lines, header, rel)
    anchor = _anchor(lines[start])
    line = _quote_line(lines, start, end, quote, rel, anchor) if include_lines else None
    return _source(rel, anchor, quote, line)


def _parse_brief(repo: Path, rel: str, include_lines: bool) -> dict:
    lines = _read_lines(repo, rel)
    for i, line in enumerate(lines):
        if line.startswith("# "):
            anchor = _anchor(line)
            quote = line[2:].strip()
            return _source(rel, anchor, quote, i + 1 if include_lines else None)
    raise LoreIndexError(f"{rel}: no H1 title line found")


def _parse_world_map(repo: Path) -> dict:
    rel = WORLD_MAP_REL
    try:
        data = json.loads("\n".join(_read_lines(repo, rel)))
    except json.JSONDecodeError as exc:
        raise LoreIndexError(f"{rel}: invalid JSON: {exc}") from exc
    continent = data.get("continent")
    if not isinstance(continent, dict) or not isinstance(continent.get("regions"), list):
        raise LoreIndexError(f"{rel}: continent.regions missing")
    for key in ("plate_path", "plate_size", "plate_sha256"):
        if not continent.get(key):
            raise LoreIndexError(f"{rel}: continent.{key} missing")
    if not isinstance(data.get("pins"), list):
        raise LoreIndexError(f"{rel}: pins missing")
    return data


def _parse_mermaid(lines: list[str], include_lines: bool) -> dict:
    rel = LORE_BIBLE_REL
    start, end = _section_span(lines, "## 7. Relationship map", rel)
    fence_start = fence_end = None
    for i in range(start + 1, end):
        if lines[i].strip() == "```mermaid":
            fence_start = i
            break
    if fence_start is None:
        raise LoreIndexError(f"{rel}: no mermaid fence in §7 (fence removed?)")
    for i in range(fence_start + 1, end):
        if lines[i].strip() == "```":
            fence_end = i
            break
    if fence_end is None:
        raise LoreIndexError(f"{rel}: unterminated mermaid fence in §7")

    nodes: dict[str, dict] = {}
    subgraphs: dict[str, dict] = {}
    edges: list[dict] = []
    current_subgraph: str | None = None
    for i in range(fence_start + 1, fence_end):
        raw = lines[i]
        stripped = raw.strip()
        if not stripped or stripped == "flowchart TB":
            continue
        sub = _SUBGRAPH.match(raw)
        if sub:
            current_subgraph = sub.group(1)
            subgraphs.setdefault(current_subgraph, {"label": sub.group(2), "members": []})
            continue
        if stripped == "end":
            current_subgraph = None
            continue
        node = _NODE_DECL.match(raw)
        if node and not _EDGE_LINE.match(raw):
            mermaid_id = node.group(1)
            label = node.group(2) if node.group(2) is not None else (node.group(3) or "")
            label = label.replace("\\n", " ")
            nodes[mermaid_id] = {
                "mermaid_id": mermaid_id,
                "display": label,
                "subgraph": current_subgraph,
                "line": i + 1 if include_lines else None,
            }
            if current_subgraph:
                subgraphs[current_subgraph]["members"].append(mermaid_id)
            continue
        edge = _EDGE_LINE.match(raw)
        if edge:
            label = (edge.group(3) or "").replace("\\n", " ").strip()
            edges.append({
                "from_node": edge.group(1),
                "to_node": edge.group(4),
                "style": _EDGE_ARROW_STYLES[edge.group(2)],
                "label": label,
                "quote": stripped,
                "line": i + 1 if include_lines else None,
            })
            continue
        raise LoreIndexError(f"{rel} §7 mermaid: unparsed line {i + 1}: {stripped!r}")
    return {"nodes": nodes, "subgraphs": subgraphs, "edges": edges,
            "anchor": _anchor(lines[start])}


def _resolve_alias(name: str) -> str | None:
    if name in _ALIASES:
        return _ALIASES[name]
    lowered = name.lower()
    for alias, canonical in _ALIASES.items():
        if alias.lower() == lowered:
            return canonical
    return None


def build_index(repo: Path, *, include_lines: bool = True) -> dict:
    """Build the lore index from the checkout at ``repo``.

    Raises :class:`LoreIndexError` on any parse problem. The result is
    deterministic: document order in, sorted keys out, no timestamps.
    """
    repo = Path(repo)
    bible = _read_lines(repo, LORE_BIBLE_REL)
    world_map = _parse_world_map(repo)
    mermaid = _parse_mermaid(bible, include_lines)

    characters: dict[str, dict] = {}
    for (cid, name, kind, squad, brief_rel, header, quote, confidence) in _CHARACTERS:
        if confidence not in CONFIDENCE_VALUES:
            raise LoreIndexError(f"{cid}: bad confidence {confidence!r}")
        entry = {
            "id": cid,
            "name": name,
            "kind": kind,
            "squad": squad,
            "confidence": confidence,
            "aliases": sorted(a for a, target in _ALIASES.items() if target == cid),
            "brief": _parse_brief(repo, f"{CHARACTERS_DIR_REL}/{brief_rel}", include_lines)
                      if brief_rel else None,
            "lore": _bible_source(bible, header, quote, LORE_BIBLE_REL, include_lines)
                    if header else None,
            "squad_source": None,
            "links": [],
        }
        characters[cid] = entry

    squad2_lines = _read_lines(repo, SQUAD2_DOC_REL)
    squad2_anchor = _anchor(squad2_lines[0]) if squad2_lines[0].startswith("# ") else "#"
    squad2_line = None
    if include_lines:
        for i, line in enumerate(squad2_lines):
            if _SQUAD2_QUOTE in line:
                squad2_line = i + 1
                break
        if squad2_line is None:
            raise LoreIndexError(f"{SQUAD2_DOC_REL}: quote not found: {_SQUAD2_QUOTE!r}")
    for cid, entry in characters.items():
        if entry["squad"] == 2:
            entry["squad_source"] = _source(
                SQUAD2_DOC_REL, squad2_anchor, _SQUAD2_QUOTE, squad2_line)

    known_ids = set(characters)

    # Portraits (lane U1): curated mapping + manifest tier, served by the
    # /lore/portrait/<id> route. Deferred import: lore_portraits raises
    # LoreIndexError imported from this module.
    from src.dashboard.lore import portraits as lore_portraits
    portraits = lore_portraits.portrait_map(
        repo, [cid for cid, *_ in _CHARACTERS])
    for cid, entry in characters.items():
        entry["portrait"] = portraits[cid]

    regions: list[dict] = []
    region_ids: set[str] = set()
    for region in world_map["continent"]["regions"]:
        rid = region.get("id")
        if not rid:
            raise LoreIndexError(f"{WORLD_MAP_REL}: region without id")
        region_ids.add(rid)
        links = region.get("characters") or []
        for link in links:
            lid = link.get("id")
            if lid not in known_ids:
                raise LoreIndexError(
                    f"{WORLD_MAP_REL}: region {rid!r} links unknown character {lid!r}")
            characters[lid]["links"].append({
                "region_id": rid,
                "role": link.get("role"),
                "confidence": link.get("confidence"),
                "source": link.get("source"),
            })
        regions.append({
            "id": rid,
            "title": region.get("title"),
            "description": region.get("description"),
            "world_uv": region.get("world_uv"),
            "placement_confidence": region.get("placement_confidence"),
            "coord_confidence": region.get("coord_confidence"),
            "source": region.get("source"),
            "aliases": sorted(_REGION_ALIASES.get(rid, ())),
            "characters": links,
            # U8 (#283/#284): deep-zoom building sites, passed through as-is
            # (spatial data; the map validates and styles them).
            "buildings": region.get("buildings") or [],
        })

    factions: list[dict] = []
    faction_ids: set[str] = set()
    for spec in _FACTIONS:
        fid = spec["id"]
        faction_ids.add(fid)
        members = []
        for member in spec["members"]:
            if member not in known_ids:
                raise LoreIndexError(f"faction {fid}: unknown member {member!r}")
            members.append(member)
        factions.append({
            "id": fid,
            "name": spec["name"],
            "confidence": "inferred",
            "members": members,
            "source": _bible_source(bible, spec["header"], spec["quote"],
                                    LORE_BIBLE_REL, include_lines),
        })

    entity_kind: dict[str, str] = {cid: c["kind"] for cid, c in characters.items()}
    entity_kind.update({rid: "region" for rid in region_ids})
    entity_kind.update({fid: "faction" for fid in faction_ids})

    graph_nodes = []
    for mermaid_id, node in mermaid["nodes"].items():
        canonical = _resolve_alias(mermaid_id) or _resolve_alias(node["display"])
        if canonical is None:
            raise LoreIndexError(
                f"{LORE_BIBLE_REL} §7: node {mermaid_id!r} "
                f"({node['display']!r}) resolves to no known entity")
        if canonical not in entity_kind:
            raise LoreIndexError(
                f"{LORE_BIBLE_REL} §7: node {mermaid_id!r} resolved to unknown id "
                f"{canonical!r}")
        graph_nodes.append({
            "id": canonical,
            "kind": entity_kind[canonical],
            "display": node["display"],
            "mermaid_id": mermaid_id,
            "subgraph": node["subgraph"],
            "line": node["line"],
        })

    graph_edges = []
    for n, edge in enumerate(mermaid["edges"], start=1):
        for end_name in ("from_node", "to_node"):
            if edge[end_name] not in mermaid["nodes"]:
                raise LoreIndexError(
                    f"{LORE_BIBLE_REL} §7: edge {edge['quote']!r} references "
                    f"undeclared node {edge[end_name]!r}")
        src = _resolve_alias(edge["from_node"]) or _resolve_alias(
            mermaid["nodes"][edge["from_node"]]["display"])
        dst = _resolve_alias(edge["to_node"]) or _resolve_alias(
            mermaid["nodes"][edge["to_node"]]["display"])
        key = _fnv1a64(f"{src}|{dst}|{edge['label']}|{edge['style']}")
        graph_edges.append({
            "id": f"e{n:02d}",
            "key": key,
            "from": src,
            "to": dst,
            "label": edge["label"],
            "style": edge["style"],
            "source": _source(LORE_BIBLE_REL, mermaid["anchor"], edge["quote"], edge["line"]),
        })

    keys = [e["key"] for e in graph_edges]
    if len(keys) != len(set(keys)):
        raise LoreIndexError(f"{LORE_BIBLE_REL} §7: duplicate edge keys")

    retired_names = []
    for name, former_of, quote in _RETIRED_NAMES:
        if former_of not in characters:
            raise LoreIndexError(f"retired name {name!r}: unknown slot id {former_of!r}")
        if name in _ALIASES or _resolve_alias(name):
            raise LoreIndexError(f"retired name {name!r} is also a live alias")
        retired_names.append({
            "name": name,
            "former_of": former_of,
            "source": _bible_source(bible, _RETIRED_HEADER, quote, LORE_BIBLE_REL,
                                    include_lines),
        })

    continent = world_map["continent"]
    index = {
        "retired_names": retired_names,
        "index_version": INDEX_VERSION,
        "sources": {
            "lore_bible": LORE_BIBLE_REL,
            "world_map": WORLD_MAP_REL,
            "characters_dir": CHARACTERS_DIR_REL,
        },
        "plate": {
            "asset_id": continent.get("plate_asset_id"),
            "path": continent["plate_path"],
            "size": continent["plate_size"],
            "sha256": continent["plate_sha256"],
        },
        "characters": [characters[cid] for cid, _, *_ in _CHARACTERS],
        "regions": regions,
        "factions": factions,
        "graph": {
            "source_anchor": mermaid["anchor"],
            "nodes": graph_nodes,
            "edges": graph_edges,
            "subgraphs": [
                {"id": sid, "label": sub["label"], "members": sub["members"]}
                for sid, sub in mermaid["subgraphs"].items()
            ],
        },
    }
    _check_unique_names(index)
    return index


def dumps(index: dict) -> str:
    """Deterministic serialization: sorted keys, two-space indent, trailing newline."""
    return json.dumps(index, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


# Sibling imports come last so the modules can import each other in any order.
from .tables import (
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
    _SQUAD2_QUOTE,
    _SUBGRAPH,
    CHARACTERS_DIR_REL,
    CONFIDENCE_VALUES,
    INDEX_VERSION,
    LORE_BIBLE_REL,
    SQUAD2_DOC_REL,
    WORLD_MAP_REL,
    _check_unique_names,
)
