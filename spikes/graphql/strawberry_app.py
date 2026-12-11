"""The G1 spike schema in strawberry (code-first: type-annotated classes)."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from enum import Enum
from operator import getitem
from typing import Optional

import strawberry
from strawberry.scalars import JSON
from strawberry.schema.config import StrawberryConfig

import common as c

M = c.MEMORY


@strawberry.enum
class MemoryTier(Enum):
    short_term = "short_term"
    episodic = "episodic"
    semantic = "semantic"


@strawberry.enum
class MemoryScope(Enum):
    global_ = strawberry.enum_value("global", name="global")
    workspace = "workspace"


@strawberry.enum
class LinkSuggestionMode(Enum):
    off = "off"
    suggest = "suggest"
    auto = "auto"


def v(value):
    return c.plain(value)


@strawberry.type
class AgentCard:
    name: str
    description: str
    specializations: list[str]
    input_schema: Optional[JSON]
    output_format: Optional[str]


@strawberry.input
class AgentCardInput:
    name: str
    description: str
    specializations: Optional[list[str]] = None
    input_schema: Optional[JSON] = None
    output_format: Optional[str] = None


@strawberry.type
class Memory:
    id: strawberry.ID
    scope: str
    workspace_path: Optional[str]
    tier: str
    agent_id: Optional[str]
    title: Optional[str]
    body: str
    tags_json: str
    created_at: str
    updated_at: str
    stale: bool
    source_event_id: Optional[str]
    tool: Optional[str]

    @strawberry.field
    def tags(self) -> list[str]:
        return c.memory_tags(self)

    @strawberry.field
    def links(self) -> list[MemoryLink]:
        return M.links_of(self["id"])


@strawberry.type
class MemoryLink:
    id: strawberry.ID
    from_memory_id: strawberry.ID
    to_memory_id: strawberry.ID
    relation: Optional[str]
    created_by: str
    created_at: str

    @strawberry.field(name="from")
    def from_(self) -> Optional[Memory]:
        return c.link_end(self, "from")

    @strawberry.field
    def to(self) -> Optional[Memory]:
        return c.link_end(self, "to")


@strawberry.type
class Agent:
    id: strawberry.ID
    display_name: str
    created_at: str
    card_json: Optional[str]
    team_member: bool
    avatar_attachment_id: Optional[str]
    role: Optional[str]
    oversight_role: Optional[str]
    effective_oversight_role: Optional[str]
    custom_display_name: bool
    animated_avatar: bool
    vtuber_character: Optional[str]

    @strawberry.field
    def card(self) -> Optional[AgentCard]:
        return c.agent_card(self)

    @strawberry.field
    def memories(self, include_stale: Optional[bool] = False) -> list[Memory]:
        return c.agent_memories(self, bool(include_stale))


@strawberry.type
class ScoredMemory:
    score: float
    memory: Memory


@strawberry.type
class LinkSuggestion:
    candidate: Memory
    score: float
    reason: str


@strawberry.type
class TopicGroup:
    agent_id: str
    memories: list[Memory]


@strawberry.type
class CompactReport:
    examined: int
    promoted: int
    kept: int
    skipped: int


@strawberry.type
class ConsolidationReport:
    clusters: int
    consolidated: int
    skipped: int
    notice: Optional[str]


@strawberry.input
class WriteMemoryInput:
    tier: MemoryTier
    scope: MemoryScope
    body: str
    agent: Optional[str] = None
    workspace: Optional[str] = None
    title: Optional[str] = None
    tags: Optional[list[str]] = None


@strawberry.input
class UpdateMemoryInput:
    id: strawberry.ID
    body: str
    title: Optional[str] = None
    tags: Optional[list[str]] = None


@strawberry.input
class LinkMemoriesInput:
    from_memory_id: strawberry.ID
    to_memory_id: strawberry.ID
    created_by: str
    relation: Optional[str] = None


@strawberry.input
class ModelConfigInput:
    provider: str
    model: str
    endpoint: Optional[str] = None
    endpoint_state: Optional[str] = None
    prompt_file: Optional[str] = None
    rule_file: Optional[str] = None
    workflow_file: Optional[str] = None
    skill_file: Optional[str] = None


@strawberry.type
class Event:
    seq: int
    topic: str
    payload: Optional[JSON]
    at: str


@strawberry.type
class EventPage:
    boot: str
    events: list[Event]
    next: int


@strawberry.type
class Query:
    @strawberry.field
    def agents(self) -> list[Agent]:
        return c.agents_list()

    @strawberry.field
    def data_dir(self) -> str:
        return c.data_dir()

    @strawberry.field
    def memories(self, scope: Optional[MemoryScope] = None, tier: Optional[MemoryTier] = None,
                 workspace: Optional[str] = None, include_stale: Optional[bool] = False) -> list[Memory]:
        return M.list(v(scope), v(tier), workspace, bool(include_stale))

    @strawberry.field
    def search_memories(self, query: str) -> list[Memory]:
        return M.search(query)

    @strawberry.field
    def search_memories_semantic(self, query: str, limit: Optional[int] = 20, scope: Optional[MemoryScope] = None,
                                 tier: Optional[MemoryTier] = None, workspace: Optional[str] = None) -> list[ScoredMemory]:
        return M.scored(query, limit, v(scope), v(tier), workspace, "semantic")

    @strawberry.field
    def search_memories_hybrid(self, query: str, limit: Optional[int] = 20, scope: Optional[MemoryScope] = None,
                               tier: Optional[MemoryTier] = None, workspace: Optional[str] = None) -> list[ScoredMemory]:
        return M.scored(query, limit, v(scope), v(tier), workspace, "hybrid")

    @strawberry.field
    def memory_links(self, memory_id: strawberry.ID) -> list[MemoryLink]:
        return M.links_of(memory_id)

    @strawberry.field
    def related_memories(self, memory_id: strawberry.ID, depth: Optional[int] = 1) -> list[Memory]:
        return M.related(memory_id, depth)

    @strawberry.field
    def memories_for_topic(self, query: str) -> list[TopicGroup]:
        return M.for_topic(query)

    @strawberry.field
    def suggest_links_for_memory(self, memory_id: strawberry.ID, limit: Optional[int] = 10) -> list[LinkSuggestion]:
        return M.suggest(memory_id, limit)

    @strawberry.field
    def events(self, after: Optional[int] = None, wait: Optional[float] = 0,
               boot: Optional[str] = None) -> EventPage:
        return c.events_page(after, wait or 0.0, boot)


@strawberry.type
class Mutation:
    @strawberry.mutation
    def init(self) -> str:
        return c.init()

    @strawberry.mutation
    def set_agent_display_name(self, agent_id: strawberry.ID, display_name: str) -> Agent:
        return c.set_agent_display_name(agent_id, display_name)

    @strawberry.mutation
    def set_agent_role(self, agent_id: strawberry.ID, role: Optional[str] = None) -> Agent:
        return c.set_agent_role(agent_id, role)

    @strawberry.mutation
    def upsert_agent_card(self, agent: strawberry.ID, card: AgentCardInput) -> bool:
        return c.upsert_agent_card(agent, card)

    @strawberry.mutation
    def write_memory(self, args: WriteMemoryInput) -> Memory:
        return M.write(v(args))

    @strawberry.mutation
    def update_memory(self, args: UpdateMemoryInput) -> Memory:
        return M.update(v(args))

    @strawberry.mutation
    def mark_memory_stale(self, id: strawberry.ID, stale: bool) -> bool:
        return M.mark_stale(id, stale)

    @strawberry.mutation
    def delete_memory(self, id: strawberry.ID) -> bool:
        return M.delete(id)

    @strawberry.mutation
    def promote_memory(self, id: strawberry.ID, to_tier: MemoryTier) -> Memory:
        return M.promote(id, v(to_tier))

    @strawberry.mutation
    def compact_short_term(self, keep_newest: Optional[int] = 50) -> CompactReport:
        return M.compact(keep_newest)

    @strawberry.mutation
    def consolidate_memories(self, model_config: ModelConfigInput, workspace: Optional[str] = None) -> ConsolidationReport:
        return M.consolidate(v(model_config), workspace)

    @strawberry.mutation
    def link_memories(self, args: LinkMemoriesInput) -> MemoryLink:
        return M.link(v(args))

    @strawberry.mutation
    def unlink_memories(self, link_id: strawberry.ID) -> bool:
        return M.unlink(link_id)

    @strawberry.mutation
    def reindex_memory_vectors(self) -> int:
        return M.reindex()

    @strawberry.mutation
    def apply_link_suggestions(self, memory_id: strawberry.ID, mode: LinkSuggestionMode,
                               limit: Optional[int] = 10) -> list[LinkSuggestion]:
        return M.apply_suggestions(memory_id, v(mode), limit)


@strawberry.type
class Subscription:
    @strawberry.subscription
    async def events(self, after: Optional[int] = None, boot: Optional[str] = None,
                     topics: Optional[list[str]] = None) -> AsyncGenerator[Event, None]:
        async for event in c.event_stream(after, boot, topics):
            yield event


schema = strawberry.Schema(Query, Mutation, Subscription,
                           config=StrawberryConfig(auto_camel_case=False, default_resolver=getitem))


def _frame(result) -> dict:
    out = {"data": result.data}
    if result.errors:
        out["errors"] = [e.formatted for e in result.errors]
    return out


def execute(source: str, variables: dict | None = None, op: str | None = None) -> dict:
    return _frame(schema.execute_sync(source, variable_values=variables, operation_name=op))


async def subscribe(source: str, variables: dict | None = None, op: str | None = None):
    result = await schema.subscribe(source, variable_values=variables, operation_name=op)
    if not hasattr(result, "__aiter__"):
        return _frame(result)

    async def frames():
        async for item in result:
            yield _frame(item)
    return frames()
