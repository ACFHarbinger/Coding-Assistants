"""The G1 spike schema in ariadne (schema-first: the SDL file is the schema)."""

from __future__ import annotations

from ariadne import (MutationType, ObjectType, QueryType, ScalarType, SubscriptionType,
                     graphql_sync, make_executable_schema, subscribe as ariadne_subscribe)

import common as c

query, mutation, subscription = QueryType(), MutationType(), SubscriptionType()
agent, memory, link = ObjectType("Agent"), ObjectType("Memory"), ObjectType("MemoryLink")
json_scalar = ScalarType("JSON", serializer=lambda v: v, value_parser=lambda v: v)

# agents
query.set_field("agents", lambda *_: c.agents_list())
query.set_field("data_dir", lambda *_: c.data_dir())
mutation.set_field("init", lambda *_: c.init())
mutation.set_field("set_agent_display_name", lambda _o, _i, agent_id, display_name:
                   c.set_agent_display_name(agent_id, display_name))
mutation.set_field("set_agent_role", lambda _o, _i, agent_id, role=None: c.set_agent_role(agent_id, role))
mutation.set_field("upsert_agent_card", lambda _o, _i, agent, card: c.upsert_agent_card(agent, card))
agent.set_field("card", lambda obj, _i: c.agent_card(obj))
agent.set_field("memories", lambda obj, _i, include_stale=False: c.agent_memories(obj, include_stale))

# memory
M = c.MEMORY
query.set_field("memories", lambda _o, _i, scope=None, tier=None, workspace=None, include_stale=False:
                M.list(scope, tier, workspace, include_stale))
query.set_field("search_memories", lambda _o, _i, query: M.search(query))
query.set_field("search_memories_semantic", lambda _o, _i, query, limit=20, scope=None, tier=None, workspace=None:
                M.scored(query, limit, scope, tier, workspace, "semantic"))
query.set_field("search_memories_hybrid", lambda _o, _i, query, limit=20, scope=None, tier=None, workspace=None:
                M.scored(query, limit, scope, tier, workspace, "hybrid"))
query.set_field("memory_links", lambda _o, _i, memory_id: M.links_of(memory_id))
query.set_field("related_memories", lambda _o, _i, memory_id, depth=1: M.related(memory_id, depth))
query.set_field("memories_for_topic", lambda _o, _i, query: M.for_topic(query))
query.set_field("suggest_links_for_memory", lambda _o, _i, memory_id, limit=10: M.suggest(memory_id, limit))
mutation.set_field("write_memory", lambda _o, _i, args: M.write(args))
mutation.set_field("update_memory", lambda _o, _i, args: M.update(args))
mutation.set_field("mark_memory_stale", lambda _o, _i, id, stale: M.mark_stale(id, stale))
mutation.set_field("delete_memory", lambda _o, _i, id: M.delete(id))
mutation.set_field("promote_memory", lambda _o, _i, id, to_tier: M.promote(id, to_tier))
mutation.set_field("compact_short_term", lambda _o, _i, keep_newest=50: M.compact(keep_newest))
mutation.set_field("consolidate_memories", lambda _o, _i, model_config, workspace=None:
                   M.consolidate(model_config, workspace))
mutation.set_field("link_memories", lambda _o, _i, args: M.link(args))
mutation.set_field("unlink_memories", lambda _o, _i, link_id: M.unlink(link_id))
mutation.set_field("reindex_memory_vectors", lambda *_: M.reindex())
mutation.set_field("apply_link_suggestions", lambda _o, _i, memory_id, mode, limit=10:
                   M.apply_suggestions(memory_id, mode, limit))
memory.set_field("tags", lambda obj, _i: c.memory_tags(obj))
memory.set_field("links", lambda obj, _i: M.links_of(obj["id"]))
link.set_field("from", lambda obj, _i: c.link_end(obj, "from"))
link.set_field("to", lambda obj, _i: c.link_end(obj, "to"))

# events
query.set_field("events", lambda _o, _i, after=None, wait=0.0, boot=None: c.events_page(after, wait, boot))


@subscription.source("events")
def events_source(_obj, _info, after=None, boot=None, topics=None):
    return c.event_stream(after, boot, topics)


subscription.set_field("events", lambda event, _info, **_args: event)

schema = make_executable_schema(c.SDL, query, mutation, subscription, agent, memory, link, json_scalar)


def execute(source: str, variables: dict | None = None, op: str | None = None) -> dict:
    _ok, result = graphql_sync(schema, {"query": source, "variables": variables, "operationName": op})
    return result


async def subscribe(source: str, variables: dict | None = None, op: str | None = None):
    ok, result = await ariadne_subscribe(schema, {"query": source, "variables": variables, "operationName": op})
    if not ok:
        return result

    async def frames():
        async for item in result:
            yield {k: v for k, v in (("data", item.data),
                                     ("errors", [e.formatted for e in item.errors or []] or None)) if v}
    return frames()
