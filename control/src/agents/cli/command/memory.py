"""``ca memory`` (``command/memory.rs``). RP agents call these (plan §6): keep them identical."""

from __future__ import annotations

from src.agents.cli.errors import CliError
from src.agents.cli.output import print_pretty, println
from src.agents.memory.text import f32_shortest
from src.agents.store import memories, memory_links, memory_vectors, purge
from src.agents.store.errors import not_found


def _opt(parse, value):
    return None if value is None else parse(value)


def patch_memory(hub, memory_id: str, title: str | None, body: str | None, tags: list[str] | None) -> dict:
    """``HubStore::patch_memory``: an omitted title or body keeps the stored one; ``""`` clears the title.

    Rust composes ``get_memory`` and ``update_memory`` the same way.
    """
    current = memories.get_memory(hub, memory_id)
    if current is None:
        raise not_found(memory_id)
    new_title = None if title == "" else (title if title is not None else current["title"])
    return memories.update_memory(hub, memory_id, new_title, body if body is not None else current["body"], tags)


def run(hub, _home, action, io) -> None:
    name, m = action
    out = io.stdout
    if name == "write":
        tier = memories.parse_tier(m.get("tier"))
        scope = memories.parse_scope(m.get("scope"))
        record = memories.write_memory(hub, tier, scope, m.get("agent"), m.get("workspace"), m.get("title"),
                                       m.get("body"), m.get("tags") or [])
        print_pretty(out, record)
    elif name == "list":
        scope = _opt(memories.parse_scope, m.get("scope"))
        tier = _opt(memories.parse_tier, m.get("tier"))
        print_pretty(out, memories.list_memories(hub, scope, tier, m.get("workspace"), m.get("include_stale")))
    elif name == "search":
        print_pretty(out, memories.search_memories(hub, m.get("query")))
    elif name == "update":
        title, body, tags = m.get("title"), m.get("body"), m.get("tags")
        if title is None and body is None and tags is None:
            raise CliError("nothing to update: pass --title, --body and/or --tags")
        if tags is not None:
            tags = [t.strip() for t in tags if t.strip()]
        print_pretty(out, patch_memory(hub, m.get("id"), title, body, tags))
    elif name == "stale":
        memories.mark_memory_stale(hub, m.get("id"), not m.get("unstale"))
        println(out, "ok")
    elif name == "promote":
        to = memories.parse_tier(m.get("to"))
        print_pretty(out, memories.promote_memory(hub, m.get("id"), to))
    elif name == "delete":
        memories.delete_memory(hub, m.get("id"))
        println(out, "ok")
    elif name == "compact":
        print_pretty(out, memories.compact_short_term(hub, m.get("keep")))
    elif name == "purge-stale":
        println(out, f'{{"purged":{purge.purge_stale_memories(hub)}}}')
    elif name == "age-out":
        println(out, f'{{"aged_out":{purge.mark_short_term_stale_older_than(hub, m.get("hours"))}}}')
    elif name == "link":
        print_pretty(out, memory_links.link_memories(hub, m.get("from"), m.get("to"), m.get("relation"),
                                                     m.get("created_by")))
    elif name == "unlink":
        memory_links.unlink_memories(hub, m.get("link_id"))
        println(out, "ok")
    elif name == "links":
        print_pretty(out, memory_links.list_memory_links(hub, m.get("memory_id")))
    elif name == "related":
        print_pretty(out, memory_links.related_memories(hub, m.get("memory_id"), m.get("depth")))
    elif name == "topic":
        print_pretty(out, memory_links.memories_for_topic(hub, m.get("query")))
    elif name == "suggest-links":
        print_pretty(out, memory_links.suggest_links_for_memory(hub, m.get("memory_id"), m.get("limit")))
    elif name == "apply-suggestions":
        raw = m.get("mode")
        mode = memory_links.parse_link_suggestion_mode(raw)
        if mode is None:
            raise CliError(f'unknown link-suggestion mode {_debug(raw)} (expected off|suggest|auto)')
        print_pretty(out, memory_links.apply_link_suggestions(hub, m.get("memory_id"), mode, m.get("limit")))
    elif name in ("semantic-search", "hybrid-search"):
        scope = _opt(memories.parse_scope, m.get("scope"))
        tier = _opt(memories.parse_tier, m.get("tier"))
        search = (memory_vectors.search_memories_semantic if name == "semantic-search"
                  else memory_vectors.search_memories_hybrid)
        hits = search(hub, m.get("query"), m.get("limit"), scope, tier, m.get("workspace"))
        # Vec<(MemoryRecord, f32)>: each hit is a two-element array, the score an f32.
        print_pretty(out, [[found, f32_shortest(score)] for found, score in hits])
    elif name == "reindex":
        println(out, f'{{"reindexed":{memory_vectors.reindex_memory_vectors(hub)}}}')


def _debug(text: str) -> str:
    """Rust's ``{:?}`` of a string."""
    from src.agents.settings.text import rust_debug

    return rust_debug(text)
