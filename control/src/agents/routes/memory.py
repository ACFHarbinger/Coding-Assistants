"""Memory routes, ``/ca/memory`` (plan §5 row "memory", 19 commands).

| Tauri command | Route |
| --- | --- |
| ``hub_list_memories`` | ``GET /ca/memory?scope&tier&workspace&include_stale`` |
| ``hub_write_memory`` | ``POST /ca/memory`` ``{tier, scope, agent?, workspace?, title?, body, tags?}`` |
| ``hub_search_memories`` | ``GET /ca/memory/search?query`` |
| ``hub_search_memories_semantic`` | ``GET /ca/memory/search/semantic?query&limit&scope&tier&workspace`` |
| ``hub_search_memories_hybrid`` | ``GET /ca/memory/search/hybrid?query&limit&scope&tier&workspace`` |
| ``hub_memories_for_topic`` | ``GET /ca/memory/topic?query`` |
| ``hub_reindex_memory_vectors`` | ``POST /ca/memory/reindex`` (overseer) |
| ``hub_compact_short_term`` | ``POST /ca/memory/compact`` ``{keep_newest?}`` |
| ``hub_consolidate_memories`` | ``POST /ca/memory/consolidate`` ``{model_config, workspace?}`` (overseer) |
| ``hub_link_memories`` | ``POST /ca/memory/links`` ``{from_memory_id, to_memory_id, relation?, created_by}`` |
| ``hub_unlink_memories`` | ``DELETE /ca/memory/links/{id}`` |
| ``hub_update_memory`` | ``PATCH /ca/memory/{id}`` ``{title?, body, tags?}`` |
| ``hub_delete_memory`` | ``DELETE /ca/memory/{id}`` |
| ``hub_promote_memory`` | ``POST /ca/memory/{id}/promote`` ``{to_tier}`` |
| ``hub_mark_memory_stale`` | ``POST /ca/memory/{id}/stale`` ``{stale}`` |
| ``hub_list_memory_links`` | ``GET /ca/memory/{id}/links`` |
| ``hub_related_memories`` | ``GET /ca/memory/{id}/related?depth`` |
| ``hub_suggest_links_for_memory`` | ``GET /ca/memory/{id}/link-suggestions?limit`` |
| ``hub_apply_link_suggestions`` | ``POST /ca/memory/{id}/link-suggestions`` ``{mode, limit?}`` |
| (none: plan D3, lane S1) | ``GET /ca/memory/graph?memory_id&depth`` |

Memory and link ids are UUIDs, so they go in the path. Bodies and query parameters use the
Rust argument names. Results keep the Rust shapes; search hits are the record plus ``score``
(an f32, written as Tauri wrote it). The defaults are Rust's: ``limit`` 20 for searches and
10 for suggestions, ``depth`` 1, ``keep_newest`` 50.

``/ca/memory/graph`` has no Tauri command: it replaces the GraphQL idea of plan D3 with one
JSON reply for the dashboard's graph view. Its nodes are the memory plus what
``hub_related_memories`` returns for the same ``depth`` (1 to 3, default 1), and its links are
every link between two of those nodes. See ``memory_graph``.

Reindex embeds every memory without a vector, and consolidation rewrites memories through an
LLM, so both need the overseer. In Tauri none of these commands emitted an event or wrote an
audit row, and neither do these routes.
"""

from __future__ import annotations

from src.agents.memory import consolidation
from src.agents.memory.text import f32_shortest
from src.agents.routes import ANY, OVERSEER, Route
from src.agents.store import StoreError, open_hub
from src.agents.store import memories, memory_links, memory_vectors
from src.agents.store.errors import not_found
from src.shared.errors import JobError
from src.shared.request import Request

U8_MAX = 255
GRAPH_DEPTH_MAX = 3
GRAPH_NODE_LIMIT = 200  # nodes in one /ca/memory/graph reply, the centre included
USIZE_MAX = 2**64 - 1  # Tauri's deserializer refused anything larger


# ---------------------------------------------------------------------------- arguments


def _body(request: Request) -> dict:
    body = request.body
    if not isinstance(body, dict):
        raise JobError("request body must be a JSON object")
    return body


def _text(body: dict, key: str) -> str:
    value = body.get(key)
    if not isinstance(value, str):
        raise JobError(f"{key} must be a string")
    return value


def _opt_text(body: dict, key: str) -> str | None:
    value = body.get(key)
    if value is not None and not isinstance(value, str):
        raise JobError(f"{key} must be a string or null")
    return value


def _opt_tags(body: dict, key: str = "tags") -> list[str] | None:
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, list) or not all(isinstance(tag, str) for tag in value):
        raise JobError(f"{key} must be a list of strings or null")
    return value


def _opt_count(value: object, key: str, default: int, most: int = USIZE_MAX) -> int:
    """A ``usize`` (or ``u8``) argument: a whole number from 0 to ``most``; ``None`` takes the default."""
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= most:
        raise JobError(f"{key} must be a whole number, 0 or more up to {most}")
    return value


def _query_count(request: Request, key: str, default: int, most: int = USIZE_MAX) -> int:
    raw = request.q(key, None)
    if raw is None:
        return default
    # Check the length first: int() refuses strings past 4300 digits with a ValueError.
    if not raw.isascii() or not raw.isdigit() or len(raw) > len(str(USIZE_MAX)):
        raise JobError(f"{key} must be a whole number, 0 or more up to {most}")
    return _opt_count(int(raw), key, default, most)


def _query_bool(request: Request, key: str) -> bool | None:
    raw = request.q(key, None)
    if raw is None:
        return None
    if raw not in ("true", "false"):
        raise JobError(f"{key} must be true or false")
    return raw == "true"


def _tier(value: str | None) -> str | None:
    return None if value is None else memories.parse_tier(value)


def _scope(value: str | None) -> str | None:
    return None if value is None else memories.parse_scope(value)


def _scored(hits: list[tuple[dict, float]]) -> list[dict]:
    return [{**found, "score": f32_shortest(score)} for found, score in hits]


def _store(work):
    """Run ``work(hub)`` on a fresh hub; a store error becomes the Rust error text."""
    try:
        with open_hub() as hub:
            return work(hub)
    except StoreError as err:
        raise err.job_error() from err


# ---------------------------------------------------------------------------- handlers


def hub_list_memories(request: Request) -> list[dict]:
    def work(hub):
        scope = _scope(request.q("scope", None))
        tier = _tier(request.q("tier", None))
        return memories.list_memories(hub, scope, tier, request.q("workspace", None),
                                      bool(_query_bool(request, "include_stale")))
    return _store(work)


def hub_write_memory(request: Request) -> dict:
    body = _body(request)
    tier_name, scope_name, text = _text(body, "tier"), _text(body, "scope"), _text(body, "body")
    agent, workspace, title = _opt_text(body, "agent"), _opt_text(body, "workspace"), _opt_text(body, "title")
    tags = _opt_tags(body) or []

    def work(hub):
        tier = memories.parse_tier(tier_name)
        scope = memories.parse_scope(scope_name)
        return memories.write_memory(hub, tier, scope, agent, workspace, title, text, tags)
    return _store(work)


def hub_update_memory(request: Request) -> dict:
    body = _body(request)
    title, text, tags = _opt_text(body, "title"), _text(body, "body"), _opt_tags(body)
    return _store(lambda hub: memories.update_memory(hub, request.args[0] or "", title, text, tags))


def hub_search_memories(request: Request) -> list[dict]:
    return _store(lambda hub: memories.search_memories(hub, request.q("query") or ""))


def _vector_search(request: Request, search) -> list[dict]:
    query = request.q("query") or ""
    limit = _query_count(request, "limit", 20)

    def work(hub):
        scope = _scope(request.q("scope", None))
        tier = _tier(request.q("tier", None))
        return _scored(search(hub, query, limit, scope, tier, request.q("workspace", None)))
    return _store(work)


def hub_search_memories_semantic(request: Request) -> list[dict]:
    return _vector_search(request, memory_vectors.search_memories_semantic)


def hub_search_memories_hybrid(request: Request) -> list[dict]:
    return _vector_search(request, memory_vectors.search_memories_hybrid)


def hub_reindex_memory_vectors(_request: Request) -> int:
    return _store(memory_vectors.reindex_memory_vectors)


def hub_mark_memory_stale(request: Request) -> None:
    stale = _body(request).get("stale")
    if not isinstance(stale, bool):
        raise JobError("stale must be true or false")
    _store(lambda hub: memories.mark_memory_stale(hub, request.args[0] or "", stale))
    return None


def hub_delete_memory(request: Request) -> None:
    _store(lambda hub: memories.delete_memory(hub, request.args[0] or ""))
    return None


def hub_promote_memory(request: Request) -> dict:
    to_tier = _text(_body(request), "to_tier")
    return _store(lambda hub: memories.promote_memory(hub, request.args[0] or "", memories.parse_tier(to_tier)))


def hub_compact_short_term(request: Request) -> dict:
    keep = _opt_count(_body(request).get("keep_newest"), "keep_newest", 50)
    return _store(lambda hub: memories.compact_short_term(hub, keep))


def hub_consolidate_memories(request: Request) -> dict:
    body = _body(request)
    model_config = body.get("model_config")
    if not isinstance(model_config, dict):
        raise JobError("model_config must be an object")
    workspace = _opt_text(body, "workspace")
    try:
        return consolidation.consolidate(model_config, workspace)
    except StoreError as err:
        raise err.job_error() from err


def hub_link_memories(request: Request) -> dict:
    body = _body(request)
    from_id, to_id = _text(body, "from_memory_id"), _text(body, "to_memory_id")
    relation, created_by = _opt_text(body, "relation"), _text(body, "created_by")
    return _store(lambda hub: memory_links.link_memories(hub, from_id, to_id, relation, created_by))


def hub_unlink_memories(request: Request) -> None:
    _store(lambda hub: memory_links.unlink_memories(hub, request.args[0] or ""))
    return None


def hub_list_memory_links(request: Request) -> list[dict]:
    return _store(lambda hub: memory_links.list_memory_links(hub, request.args[0] or ""))


def hub_related_memories(request: Request) -> list[dict]:
    depth = _query_count(request, "depth", 1, U8_MAX)
    return _store(lambda hub: memory_links.related_memories(hub, request.args[0] or "", depth))


def hub_memories_for_topic(request: Request) -> dict[str, list[dict]]:
    return _store(lambda hub: memory_links.memories_for_topic(hub, request.q("query") or ""))


def hub_suggest_links_for_memory(request: Request) -> list[dict]:
    limit = _query_count(request, "limit", 10)
    return _store(lambda hub: memory_links.suggest_links_for_memory(hub, request.args[0] or "", limit))


def hub_apply_link_suggestions(request: Request) -> list[dict]:
    body = _body(request)
    mode_name = _text(body, "mode")
    limit = _opt_count(body.get("limit"), "limit", 10)
    mode = memory_links.parse_link_suggestion_mode(mode_name)
    if mode is None:
        raise JobError(f"unknown link_suggestion_mode: {mode_name}")
    return _store(lambda hub: memory_links.apply_link_suggestions(hub, request.args[0] or "", mode, limit))


# ---------------------------------------------------------------------------- graph (plan D3)


def _graph_depth(request: Request) -> int:
    raw = request.q("depth", None)
    if raw is None:
        return 1
    if not raw.isascii() or not raw.isdigit() or len(raw) > 1 or not 1 <= int(raw) <= GRAPH_DEPTH_MAX:
        raise JobError(f"depth must be a whole number from 1 to {GRAPH_DEPTH_MAX}")
    return int(raw)


def memory_graph(hub, memory_id: str, depth: int, node_limit: int = GRAPH_NODE_LIMIT) -> dict:
    """The memory, its related memories up to ``depth`` hops, and the links between them.

    Built only from the store's queries: ``get_memory`` for the centre, ``related_memories``
    for the other nodes (so stale memories are left out, as there; the centre is kept even
    when stale) and ``list_memory_links`` for the edges and each node's ``hops``, the fewest
    links from the centre in either direction. Nodes are the centre, then by hops, then in
    ``related_memories`` order (newest first). Past ``node_limit`` nodes the farthest are
    dropped and ``truncated`` is true; ``total_nodes`` is the count before the cut. A link is
    kept when both ends are kept nodes, in node order, then newest first; duplicate edges
    stay, as in the store. A node reached only through a stale memory has no link to the rest.
    """
    centre = memories.get_memory(hub, memory_id)
    if centre is None:
        raise not_found(memory_id)
    related = memory_links.related_memories(hub, memory_id, depth)

    links_of: dict[str, list[dict]] = {}

    def links(node_id: str) -> list[dict]:
        if node_id not in links_of:
            links_of[node_id] = memory_links.list_memory_links(hub, node_id)
        return links_of[node_id]

    hops = {memory_id: 0}
    frontier = [memory_id]
    for hop in range(1, depth + 1):
        reached = []
        for node_id in frontier:
            for link in links(node_id):
                other = link["to_memory_id"] if link["from_memory_id"] == node_id else link["from_memory_id"]
                if other not in hops:
                    hops[other] = hop
                    reached.append(other)
        frontier = reached

    order = {found["id"]: index for index, found in enumerate(related)}
    ranked = sorted(related, key=lambda found: (hops.get(found["id"], depth), order[found["id"]]))
    kept = [{**centre, "hops": 0}]
    kept += [{**found, "hops": hops.get(found["id"], depth)} for found in ranked[:max(node_limit - 1, 0)]]
    kept_ids = {node["id"] for node in kept}

    edges: list[dict] = []
    seen: set[str] = set()
    for node in kept:
        for link in links(node["id"]):
            if link["id"] in seen or link["from_memory_id"] not in kept_ids or link["to_memory_id"] not in kept_ids:
                continue
            seen.add(link["id"])
            edges.append(link)

    total = 1 + len(related)
    return {"memory_id": memory_id, "depth": depth, "nodes": kept, "links": edges,
            "total_nodes": total, "node_limit": node_limit, "truncated": total > len(kept)}


def hub_memory_graph(request: Request) -> dict:
    memory_id = request.q("memory_id", None)
    if not memory_id:
        raise JobError("memory_id is required")
    depth = _graph_depth(request)
    return _store(lambda hub: memory_graph(hub, memory_id, depth, GRAPH_NODE_LIMIT))


# Literal paths come before ``{id}`` rows: the table answers with the first row that matches.
ROUTES = (
    Route("GET", "/ca/memory", ANY, hub_list_memories),
    Route("POST", "/ca/memory", ANY, hub_write_memory),
    Route("GET", "/ca/memory/search", ANY, hub_search_memories),
    Route("GET", "/ca/memory/search/semantic", ANY, hub_search_memories_semantic),
    Route("GET", "/ca/memory/search/hybrid", ANY, hub_search_memories_hybrid),
    Route("GET", "/ca/memory/topic", ANY, hub_memories_for_topic),
    Route("GET", "/ca/memory/graph", ANY, hub_memory_graph),
    Route("POST", "/ca/memory/reindex", OVERSEER, hub_reindex_memory_vectors),
    Route("POST", "/ca/memory/compact", ANY, hub_compact_short_term),
    Route("POST", "/ca/memory/consolidate", OVERSEER, hub_consolidate_memories),
    Route("POST", "/ca/memory/links", ANY, hub_link_memories),
    Route("DELETE", "/ca/memory/links/{id}", ANY, hub_unlink_memories),
    Route("PATCH", "/ca/memory/{id}", ANY, hub_update_memory),
    Route("DELETE", "/ca/memory/{id}", ANY, hub_delete_memory),
    Route("POST", "/ca/memory/{id}/promote", ANY, hub_promote_memory),
    Route("POST", "/ca/memory/{id}/stale", ANY, hub_mark_memory_stale),
    Route("GET", "/ca/memory/{id}/links", ANY, hub_list_memory_links),
    Route("GET", "/ca/memory/{id}/related", ANY, hub_related_memories),
    Route("GET", "/ca/memory/{id}/link-suggestions", ANY, hub_suggest_links_for_memory),
    Route("POST", "/ca/memory/{id}/link-suggestions", ANY, hub_apply_link_suggestions),
)
