"""The G1 spike schema in graphene (code-first: ObjectType classes with resolve_* methods)."""

from __future__ import annotations

import graphene
from graphql.utilities import value_from_ast_untyped

import common as c

M = c.MEMORY
v = c.plain
S, I, B, F, ID = graphene.String, graphene.Int, graphene.Boolean, graphene.Float, graphene.ID


def req(kind):
    return kind(required=True)


def list_of(kind):
    return graphene.List(graphene.NonNull(kind), required=True)


class JSON(graphene.Scalar):
    serialize = staticmethod(lambda value: value)
    parse_value = staticmethod(lambda value: value)

    @staticmethod
    def parse_literal(node, _variables=None):
        return value_from_ast_untyped(node)


MemoryTier = graphene.Enum("MemoryTier", [("short_term", "short_term"), ("episodic", "episodic"),
                                          ("semantic", "semantic")])
MemoryScope = graphene.Enum("MemoryScope", [("global", "global"), ("workspace", "workspace")])
LinkSuggestionMode = graphene.Enum("LinkSuggestionMode", [("off", "off"), ("suggest", "suggest"), ("auto", "auto")])


class AgentCard(graphene.ObjectType):
    name, description = req(S), req(S)
    specializations = list_of(S)
    input_schema, output_format = JSON(), S()


class AgentCardInput(graphene.InputObjectType):
    name, description = req(S), req(S)
    specializations = graphene.List(graphene.NonNull(S))
    input_schema, output_format = JSON(), S()


class Memory(graphene.ObjectType):
    id = req(ID)
    scope, tier, body, tags_json, created_at, updated_at = (req(S) for _ in range(6))
    workspace_path, agent_id, title, source_event_id, tool = S(), S(), S(), S(), S()
    stale = req(B)
    tags = list_of(S)
    links = graphene.List(graphene.NonNull(lambda: MemoryLink), required=True)

    def resolve_tags(parent, _info):
        return c.memory_tags(parent)

    def resolve_links(parent, _info):
        return M.links_of(parent["id"])


class MemoryLink(graphene.ObjectType):
    id, from_memory_id, to_memory_id = req(ID), req(ID), req(ID)
    relation = S()
    created_by, created_at = req(S), req(S)
    from_ = graphene.Field(Memory, name="from")
    to = graphene.Field(Memory)

    def resolve_from_(parent, _info):
        return c.link_end(parent, "from")

    def resolve_to(parent, _info):
        return c.link_end(parent, "to")


class Agent(graphene.ObjectType):
    id = req(ID)
    display_name, created_at = req(S), req(S)
    card_json, avatar_attachment_id, role, oversight_role, effective_oversight_role, vtuber_character = (
        S() for _ in range(6))
    team_member, custom_display_name, animated_avatar = req(B), req(B), req(B)
    card = graphene.Field(AgentCard)
    memories = graphene.List(graphene.NonNull(Memory), required=True, include_stale=B(default_value=False))

    def resolve_card(parent, _info):
        return c.agent_card(parent)

    def resolve_memories(parent, _info, include_stale=False):
        return c.agent_memories(parent, bool(include_stale))


class ScoredMemory(graphene.ObjectType):
    score, memory = req(F), graphene.Field(graphene.NonNull(Memory))


class LinkSuggestion(graphene.ObjectType):
    candidate, score, reason = graphene.Field(graphene.NonNull(Memory)), req(F), req(S)


class TopicGroup(graphene.ObjectType):
    agent_id, memories = req(S), list_of(Memory)


class CompactReport(graphene.ObjectType):
    examined, promoted, kept, skipped = req(I), req(I), req(I), req(I)


class ConsolidationReport(graphene.ObjectType):
    clusters, consolidated, skipped, notice = req(I), req(I), req(I), S()


class WriteMemoryInput(graphene.InputObjectType):
    tier, scope = graphene.NonNull(MemoryTier), graphene.NonNull(MemoryScope)
    agent, workspace, title = S(), S(), S()
    body = req(S)
    tags = graphene.List(graphene.NonNull(S))


class UpdateMemoryInput(graphene.InputObjectType):
    id, title, body = req(ID), S(), req(S)
    tags = graphene.List(graphene.NonNull(S))


class LinkMemoriesInput(graphene.InputObjectType):
    from_memory_id, to_memory_id, relation, created_by = req(ID), req(ID), S(), req(S)


class ModelConfigInput(graphene.InputObjectType):
    provider, model = req(S), req(S)
    endpoint, endpoint_state, prompt_file, rule_file, workflow_file, skill_file = (S() for _ in range(6))


class Event(graphene.ObjectType):
    seq, topic, payload, at = req(I), req(S), JSON(), req(S)


class EventPage(graphene.ObjectType):
    boot, events, next = req(S), list_of(Event), req(I)


def search_args():
    return {"query": req(S), "limit": I(default_value=20), "scope": MemoryScope(), "tier": MemoryTier(),
            "workspace": S()}


class Query(graphene.ObjectType):
    agents = list_of(Agent)
    data_dir = req(S)
    memories = graphene.List(graphene.NonNull(Memory), required=True, scope=MemoryScope(), tier=MemoryTier(),
                             workspace=S(), include_stale=B(default_value=False))
    search_memories = graphene.List(graphene.NonNull(Memory), required=True, query=req(S))
    search_memories_semantic = graphene.List(graphene.NonNull(ScoredMemory), required=True, **search_args())
    search_memories_hybrid = graphene.List(graphene.NonNull(ScoredMemory), required=True, **search_args())
    memory_links = graphene.List(graphene.NonNull(MemoryLink), required=True, memory_id=req(ID))
    related_memories = graphene.List(graphene.NonNull(Memory), required=True, memory_id=req(ID),
                                     depth=I(default_value=1))
    memories_for_topic = graphene.List(graphene.NonNull(TopicGroup), required=True, query=req(S))
    suggest_links_for_memory = graphene.List(graphene.NonNull(LinkSuggestion), required=True, memory_id=req(ID),
                                             limit=I(default_value=10))
    events = graphene.Field(graphene.NonNull(EventPage), after=I(), wait=F(default_value=0), boot=S())

    def resolve_agents(_root, _info):
        return c.agents_list()

    def resolve_data_dir(_root, _info):
        return c.data_dir()

    def resolve_memories(_root, _info, scope=None, tier=None, workspace=None, include_stale=False):
        return M.list(v(scope), v(tier), workspace, bool(include_stale))

    def resolve_search_memories(_root, _info, query):
        return M.search(query)

    def resolve_search_memories_semantic(_root, _info, query, limit=20, scope=None, tier=None, workspace=None):
        return M.scored(query, limit, v(scope), v(tier), workspace, "semantic")

    def resolve_search_memories_hybrid(_root, _info, query, limit=20, scope=None, tier=None, workspace=None):
        return M.scored(query, limit, v(scope), v(tier), workspace, "hybrid")

    def resolve_memory_links(_root, _info, memory_id):
        return M.links_of(memory_id)

    def resolve_related_memories(_root, _info, memory_id, depth=1):
        return M.related(memory_id, depth)

    def resolve_memories_for_topic(_root, _info, query):
        return M.for_topic(query)

    def resolve_suggest_links_for_memory(_root, _info, memory_id, limit=10):
        return M.suggest(memory_id, limit)

    def resolve_events(_root, _info, after=None, wait=0.0, boot=None):
        return c.events_page(after, wait or 0.0, boot)


class Mutation(graphene.ObjectType):
    init = req(S)
    set_agent_display_name = graphene.Field(graphene.NonNull(Agent), agent_id=req(ID), display_name=req(S))
    set_agent_role = graphene.Field(graphene.NonNull(Agent), agent_id=req(ID), role=S())
    upsert_agent_card = graphene.Boolean(required=True, agent=req(ID), card=graphene.NonNull(AgentCardInput))
    write_memory = graphene.Field(graphene.NonNull(Memory), args={"args": graphene.NonNull(WriteMemoryInput)})  # "args" is a Field keyword
    update_memory = graphene.Field(graphene.NonNull(Memory), args={"args": graphene.NonNull(UpdateMemoryInput)})  # "args" is a Field keyword
    mark_memory_stale = graphene.Boolean(required=True, id=req(ID), stale=req(B))
    delete_memory = graphene.Boolean(required=True, id=req(ID))
    promote_memory = graphene.Field(graphene.NonNull(Memory), id=req(ID), to_tier=graphene.NonNull(MemoryTier))
    compact_short_term = graphene.Field(graphene.NonNull(CompactReport), keep_newest=I(default_value=50))
    consolidate_memories = graphene.Field(graphene.NonNull(ConsolidationReport),
                                          model_config=graphene.NonNull(ModelConfigInput), workspace=S())
    link_memories = graphene.Field(graphene.NonNull(MemoryLink), args={"args": graphene.NonNull(LinkMemoriesInput)})  # "args" is a Field keyword
    unlink_memories = graphene.Boolean(required=True, link_id=req(ID))
    reindex_memory_vectors = req(I)
    apply_link_suggestions = graphene.List(graphene.NonNull(LinkSuggestion), required=True, memory_id=req(ID),
                                           mode=graphene.NonNull(LinkSuggestionMode), limit=I(default_value=10))

    def resolve_init(_root, _info):
        return c.init()

    def resolve_set_agent_display_name(_root, _info, agent_id, display_name):
        return c.set_agent_display_name(agent_id, display_name)

    def resolve_set_agent_role(_root, _info, agent_id, role=None):
        return c.set_agent_role(agent_id, role)

    def resolve_upsert_agent_card(_root, _info, agent, card):
        return c.upsert_agent_card(agent, card)

    def resolve_write_memory(_root, _info, args):
        return M.write(v(args))

    def resolve_update_memory(_root, _info, args):
        return M.update(v(args))

    def resolve_mark_memory_stale(_root, _info, id, stale):
        return M.mark_stale(id, stale)

    def resolve_delete_memory(_root, _info, id):
        return M.delete(id)

    def resolve_promote_memory(_root, _info, id, to_tier):
        return M.promote(id, v(to_tier))

    def resolve_compact_short_term(_root, _info, keep_newest=50):
        return M.compact(keep_newest)

    def resolve_consolidate_memories(_root, _info, model_config, workspace=None):
        return M.consolidate(v(model_config), workspace)

    def resolve_link_memories(_root, _info, args):
        return M.link(v(args))

    def resolve_unlink_memories(_root, _info, link_id):
        return M.unlink(link_id)

    def resolve_reindex_memory_vectors(_root, _info):
        return M.reindex()

    def resolve_apply_link_suggestions(_root, _info, memory_id, mode, limit=10):
        return M.apply_suggestions(memory_id, v(mode), limit)


class Subscription(graphene.ObjectType):
    events = graphene.Field(graphene.NonNull(Event), after=I(), boot=S(), topics=graphene.List(graphene.NonNull(S)))

    async def subscribe_events(_root, _info, after=None, boot=None, topics=None):
        async for event in c.event_stream(after, boot, topics):
            yield event

    def resolve_events(event, _info, **_args):
        return event


schema = graphene.Schema(query=Query, mutation=Mutation, subscription=Subscription, auto_camelcase=False)


def _frame(result) -> dict:
    out = {"data": result.data}
    if result.errors:
        out["errors"] = [e.formatted for e in result.errors]
    return out


def execute(source: str, variables: dict | None = None, op: str | None = None) -> dict:
    return _frame(schema.execute(source, variable_values=variables, operation_name=op))


async def subscribe(source: str, variables: dict | None = None, op: str | None = None):
    result = await schema.subscribe(source, variable_values=variables, operation_name=op)
    if not hasattr(result, "__aiter__"):
        return _frame(result)

    async def frames():
        async for item in result:
            yield _frame(item)
    return frames()
