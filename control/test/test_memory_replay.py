"""Replays the 19 memory fixtures in ``fixtures/golden/store_memory/`` through ``/ca/memory``.

A port of the recorder in ``crates/hub/src/golden_rec/store_memory.rs``: each fixture starts
from the same seeded hub, runs the same script (``rec_hub_*`` below, one per command), cleans
values the same way (``Rec.clean``) and must equal the fixture byte for byte.

The seed's memories and links are written here. Its messages, channel, workspace, work
session and team (lane P6's) are not: their placeholder numbers are absorbed from
``_seed.json`` (``Normalizer.absorb``), and the channel's ``<ts:1>`` is taken by a stand-in.
Semantic and hybrid cases run on the worker's ``test-hash`` embedder, as they were recorded.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import golden_support as g
from src.agents import events
from src.agents.memory import consolidation
from src.agents.memory.text import f32
from src.agents.routes import memory as memory_routes
from src.agents.store import memories, memory_links, open_hub
from src.agents.store.clock import now_rfc3339
from src.shared.errors import JobError
from src.shared.request import Request
from test_memory_support import needs_worker

AREA = "store_memory"
SEED_KEYS = ("channel", "links", "memories", "memory_symbols")
SEED_MEMORIES = (
    ("alpha", "short_term", "global", "claude", None, "Checkout retry policy",
     "Retry the checkout payment call three times with exponential backoff before failing.",
     ["checkout", "payments"]),
    ("beta", "short_term", "global", "grok", None, "Checkout retry follow-up",
     "Checkout payment retries need backoff and an idempotency key.", ["checkout", "retries"]),
    ("gamma", "episodic", "workspace", "gemini", "/work/alpha", "Release notes cadence",
     "Release notes are drafted from merged pull requests every Friday.", ["release"]),
    ("delta", "semantic", "global", None, None, None,
     "The hub database lives in the data directory as hub.db.", ["hub"]),
    ("eps", "short_term", "workspace", "claude", "/work/beta", "Flaky sync test",
     "The sync merge test is flaky under parallel load.", ["tests"]),
    ("zeta", "short_term", "global", "grok", None, "Old scratch note",
     "Scratch note superseded by the release plan.", ["scratch"]),
)

# Tauri command -> (method, path) of its route
COMMANDS = {
    "hub_consolidate_memories": ("POST", "/ca/memory/consolidate"),
    "hub_write_memory": ("POST", "/ca/memory"),
    "hub_update_memory": ("PATCH", "/ca/memory/{id}"),
    "hub_list_memories": ("GET", "/ca/memory"),
    "hub_search_memories": ("GET", "/ca/memory/search"),
    "hub_mark_memory_stale": ("POST", "/ca/memory/{id}/stale"),
    "hub_delete_memory": ("DELETE", "/ca/memory/{id}"),
    "hub_promote_memory": ("POST", "/ca/memory/{id}/promote"),
    "hub_compact_short_term": ("POST", "/ca/memory/compact"),
    "hub_link_memories": ("POST", "/ca/memory/links"),
    "hub_unlink_memories": ("DELETE", "/ca/memory/links/{id}"),
    "hub_list_memory_links": ("GET", "/ca/memory/{id}/links"),
    "hub_related_memories": ("GET", "/ca/memory/{id}/related"),
    "hub_memories_for_topic": ("GET", "/ca/memory/topic"),
    "hub_suggest_links_for_memory": ("GET", "/ca/memory/{id}/link-suggestions"),
    "hub_apply_link_suggestions": ("POST", "/ca/memory/{id}/link-suggestions"),
    "hub_search_memories_semantic": ("GET", "/ca/memory/search/semantic"),
    "hub_search_memories_hybrid": ("GET", "/ca/memory/search/hybrid"),
    "hub_reindex_memory_vectors": ("POST", "/ca/memory/reindex"),
}


def _route(command: str):
    method, path = COMMANDS[command]
    found = [row for row in memory_routes.ROUTES if row.method == method and row.path == path]
    assert len(found) == 1, (command, found)
    return found[0]


def _query(**values: object) -> dict[str, list[str]]:
    """Query parameters as the server parses them: ``None`` and ``""`` are left out."""
    out: dict[str, list[str]] = {}
    for key, value in values.items():
        if value is None or value == "":
            continue
        out[key] = ["true" if value is True else "false" if value is False else str(value)]
    return out


def _request(command: str, i: dict) -> Request:
    """The HTTP request the dashboard sends for a Tauri invoke payload ``i``."""
    if command in ("hub_write_memory", "hub_link_memories"):
        return Request((), {}, i["args"])
    if command == "hub_consolidate_memories":
        return Request((), {}, i["args"])
    if command == "hub_update_memory":
        a = i["args"]
        return Request((a["id"],), {}, {"title": a["title"], "body": a["body"], "tags": a["tags"]})
    if command == "hub_list_memories":
        return Request((), _query(scope=i["scope"], tier=i["tier"], workspace=i["workspace"],
                                  include_stale=i["includeStale"]))
    if command in ("hub_search_memories", "hub_memories_for_topic"):
        return Request((), _query(query=i["query"]))
    if command == "hub_mark_memory_stale":
        return Request((i["id"],), {}, {"stale": i["stale"]})
    if command == "hub_delete_memory":
        return Request((i["id"],), {})
    if command == "hub_promote_memory":
        return Request((i["id"],), {}, {"to_tier": i["toTier"]})
    if command == "hub_compact_short_term":
        return Request((), {}, {"keep_newest": i["keepNewest"]})
    if command == "hub_unlink_memories":
        return Request((i["linkId"],), {})
    if command == "hub_list_memory_links":
        return Request((i["memoryId"],), {})
    if command == "hub_related_memories":
        return Request((i["memoryId"],), _query(depth=i["depth"]))
    if command == "hub_suggest_links_for_memory":
        return Request((i["memoryId"],), _query(limit=i["limit"]))
    if command == "hub_apply_link_suggestions":
        return Request((i["memoryId"],), {}, {"mode": i["mode"], "limit": i["limit"]})
    if command in ("hub_search_memories_semantic", "hub_search_memories_hybrid"):
        return Request((), _query(query=i["query"], limit=i["limit"], scope=i["scope"], tier=i["tier"],
                                  workspace=i["workspace"]))
    if command == "hub_reindex_memory_vectors":
        return Request((), {}, {})
    raise KeyError(command)


def call(command: str, i: dict) -> object:
    """Run one command through its route: its JSON result, or ``{"error": text}``."""
    if command == "hub_consolidate_memories":
        reply = i["provider_reply"]

        def stub(_config: object, _prompt: str, _workspace: str | None) -> str:
            if reply is None:
                raise RuntimeError("provider error")
            return reply

        consolidation.set_summarizer(stub)
    try:
        out = _route(command).call(_request(command, i))
    except JobError as err:
        return {"error": str(err)}
    finally:
        consolidation.set_summarizer(None)
    if command in ("hub_search_memories_semantic", "hub_search_memories_hybrid"):
        # Tauri sent score as an f32; the recorder widened it to f64 (``json!(score)``).
        out = [{**hit, "score": f32(hit["score"])} for hit in out]
    return out


# ---------------------------------------------------------------------------- the recorder


def _ts_end(s: str, i: int) -> int | None:
    """``ts_end`` in store_memory.rs (on str indexes: every matched char is ASCII)."""
    pattern = "dddd-dd-ddTdd:dd:dd"
    if i + len(pattern) > len(s):
        return None
    for k, p in enumerate(pattern):
        c = s[i + k]
        if not (("0" <= c <= "9") if p == "d" else c == p):
            return None
    j = i + len(pattern)
    if j < len(s) and s[j] == ".":
        j += 1
        while j < len(s) and "0" <= s[j] <= "9":
            j += 1
    if j < len(s) and s[j] == "Z":
        return j + 1
    if (j + 6 <= len(s) and s[j] in "+-" and s[j + 1].isdigit() and s[j + 2].isdigit()
            and s[j + 3] == ":" and s[j + 4].isdigit() and s[j + 5].isdigit()
            and s[j + 1:j + 3].isascii() and s[j + 4:j + 6].isascii()):
        return j + 6
    return None


class Rec:
    """``Rec`` in store_memory.rs, over a fresh ``CA_HOME``."""

    def __init__(self, test: unittest.TestCase, command: str) -> None:
        self.test = test
        self.command = command
        tmp = tempfile.TemporaryDirectory(prefix="ca-golden-memory-")
        test.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        patcher = mock.patch.dict(os.environ, {"CA_HOME": str(self.root), "CA_MEMORY_EMBEDDER": "test-hash"})
        patcher.start()
        test.addCleanup(patcher.stop)
        self.norm = g.Normalizer.new()
        self.norm.add_path(str(self.root), "<hub>")
        real = os.path.realpath(self.root)
        if real != str(self.root):
            self.norm.add_path(real, "<hub>")
        self.syms: dict[str, str] = {}
        self.hashes: dict[str, str] = {}
        self.pending_setup: list[dict] = []
        self.cases: list[dict] = []
        recorded = g.load_fixture(AREA, "_seed.json")["manifest"]
        seed = self.clean(self.seed())
        test.assertEqual(g.to_fixture_text(seed), g.to_fixture_text({k: recorded[k] for k in SEED_KEYS}),
                         "seed")
        self.norm.absorb(recorded)

    def seed(self) -> dict:
        channel = {"builtin": False, "created_at": now_rfc3339(), "id": "design-review",
                   "name": "#design-review", "topic": "UI reviews"}  # stand-in: lane P6 owns channels
        with open_hub() as hub:
            ids = []
            for name, tier, scope, agent, ws, title, body, tags in SEED_MEMORIES:
                written = memories.write_memory(hub, tier, scope, agent, ws, title, body, tags)
                ids.append(written["id"])
                self.syms[f"m.{name}"] = written["id"]
            memories.mark_memory_stale(hub, ids[5], True)
            link1 = memory_links.link_memories(hub, ids[2], ids[3], "supports", "gemini")
            link2 = memory_links.link_memories(hub, ids[3], ids[4], None, "human")
            records = [memories.get_memory(hub, memory_id) for memory_id in ids]
        self.syms["link.gd"] = link1["id"]
        self.syms["link.de"] = link2["id"]
        return {"channel": channel, "links": [link1, link2], "memories": records,
                "memory_symbols": ["alpha", "beta", "gamma", "delta", "eps", "zeta (marked stale)"]}

    # -- symbols and cleaning

    def resolve(self, value: object) -> object:
        if isinstance(value, str):
            if value.startswith("$") and not value.startswith("${"):
                return self.syms[value[1:]]
            return value
        if isinstance(value, list):
            return [self.resolve(v) for v in value]
        if isinstance(value, dict):
            return {k: self.resolve(v) for k, v in value.items()}
        return value

    def bind(self, name: str, result: object) -> None:
        if isinstance(result, str):
            self.syms[name] = result
        elif isinstance(result, list):
            for index, item in enumerate(result):
                self.bind(f"{name}.{index}", item)
        elif isinstance(result, dict):
            self.syms[name] = result["id"]
        else:
            raise AssertionError(f"cannot bind {result!r}")

    def mask_embedded_ts(self, s: str) -> str:
        out: list[str] = []
        i = last = 0
        while i < len(s):
            end = _ts_end(s, i)
            if end is not None and g.is_rfc3339(s[i:end]):
                out.append(s[last:i])
                out.append(self.norm.normalize_str(s[i:end]))
                i = last = end
                continue
            i += 1
        out.append(s[last:])
        return "".join(out)

    def prep(self, value: object) -> object:
        if isinstance(value, str):
            return self.mask_embedded_ts(value)
        if isinstance(value, list):
            return [self.prep(v) for v in value]
        if isinstance(value, dict):
            out = {}
            for key in sorted(value):
                item = value[key]
                if isinstance(item, str) and key.endswith("_hash"):
                    out[key] = self.hashes.setdefault(item, f"<hash:{len(self.hashes) + 1}>")
                else:
                    out[key] = self.prep(item)
            return out
        return value

    def clean(self, value: object) -> object:
        return self.norm.normalize(self.prep(value))

    # -- cases

    def setup(self, op: dict) -> None:
        resolved = self.resolve(op)
        if resolved["op"] == "command":
            result = call(resolved["command"], resolved["input"])
            if isinstance(result, dict) and "error" in result and len(result) == 1:
                raise AssertionError(f"setup {op} failed: {result['error']}")
        elif resolved["op"] == "sql.insert_memory_without_vector":
            a = resolved["args"]
            conn = sqlite3.connect(self.root / "hub.db", isolation_level=None)
            try:
                conn.execute(
                    "INSERT INTO memories(id, scope, workspace_path, tier, agent_id, title, body, "
                    "tags_json, created_at, updated_at, stale, source_event_id) "
                    "VALUES (?1, 'global', NULL, ?2, NULL, ?3, ?4, '[]', ?5, ?5, 0, NULL)",
                    (a["id"], a["tier"], a.get("title"), a["body"], a["created_at"]),
                )
            finally:
                conn.close()
            result = None
        else:
            raise AssertionError(f"unknown setup op {resolved['op']}")
        if "bind" in op:
            self.bind(op["bind"], result)
        self.pending_setup.append({k: v for k, v in resolved.items() if k != "bind"})

    def case(self, i: dict) -> None:
        resolved = self.resolve(i)
        output = call(self.command, resolved)
        case: dict = {}
        if self.pending_setup:
            case["setup"] = self.clean(self.pending_setup)
            self.pending_setup = []
        case["input"] = self.clean(resolved)
        case["output"] = self.clean(output)
        self.cases.append(case)

    def effects(self, value: object) -> None:
        self.cases[-1]["effects"] = self.clean(value)

    def note(self, text: str) -> None:
        self.cases[-1]["note"] = text

    def test_hash(self) -> None:
        self.cases[-1]["embedder"] = "test-hash"

    # -- effect readers

    def memory(self, sym: str) -> object:
        with open_hub() as hub:
            return memories.get_memory(hub, self.syms[sym])

    def all_memories(self) -> object:
        with open_hub() as hub:
            return memories.list_memories(hub, None, None, None, True)

    def links_of(self, sym: str) -> object:
        with open_hub() as hub:
            return memory_links.list_memory_links(hub, self.syms[sym])

    def finish(self) -> None:
        self.test.assertFalse(self.pending_setup, "setup without a case")
        self.test.assertEqual(g.to_fixture_text(self.cases), g.fixture_text(AREA, f"{self.command}.json"),
                              self.command)


# ---------------------------------------------------------------------------- the scripts


def rec_hub_consolidate_memories(r: Rec) -> None:
    args = {"model_config": {"provider": "stub"}, "workspace": None}
    r.case({"args": args, "provider_reply": None})
    r.note("provider_reply stands in for LLMClient::chat_completion; null is a provider error")
    r.effects({"memories": r.all_memories()})
    r.case({"args": args, "provider_reply": "   "})
    r.note("a blank provider summary is skipped like an error")
    r.case({"args": args,
            "provider_reply": "Checkout payments retry three times with backoff and an idempotency key."})
    r.effects({"memories": r.all_memories(), "links_alpha": r.links_of("m.alpha")})
    r.case({"args": args, "provider_reply": "unused"})
    r.note("sources are stale after consolidation, so no cluster remains")


def rec_hub_write_memory(r: Rec) -> None:
    def base(tier, scope, ws, body, tags):
        return {"args": {"tier": tier, "scope": scope, "agent": "claude", "workspace": ws,
                         "title": "Deploy window", "body": body, "tags": tags}}

    r.case(base("short_term", "global", None, "Deploys happen after 16:00 UTC.", ["deploy", "ops"]))
    r.case(base("semantic", "workspace", "/work/alpha", "Alpha ships from the release branch.", None))
    r.case(base("short", "global", None, "Alias tier name.", []))
    r.note("`short` and `short-term` are accepted aliases of short_term")
    r.case(base("long_term", "global", None, "x", []))
    r.case(base("episodic", "team", None, "x", []))
    r.case(base("episodic", "workspace", None, "x", []))
    r.case(base("episodic", "global", None, "   ", []))


def rec_hub_update_memory(r: Rec) -> None:
    r.case({"args": {"id": "$m.alpha", "title": "Checkout retry policy v2",
                     "body": "Retry the checkout payment call five times.", "tags": ["checkout", "v2"]}})
    r.case({"args": {"id": "$m.beta", "title": None, "body": "Retries need an idempotency key.", "tags": None}})
    r.note("tags null keeps the stored tags; title null clears the title")
    r.case({"args": {"id": "missing", "title": None, "body": "x", "tags": None}})
    r.case({"args": {"id": "$m.alpha", "title": None, "body": " ", "tags": None}})


def rec_hub_list_memories(r: Rec) -> None:
    def q(scope, tier, ws, stale):
        return {"scope": scope, "tier": tier, "workspace": ws, "includeStale": stale}

    r.case(q(None, None, None, None))
    r.case(q(None, None, None, True))
    r.case(q("workspace", None, None, None))
    r.case(q(None, "short_term", None, None))
    r.case(q(None, None, "/work/alpha", None))
    r.case(q(None, "long", None, None))
    r.case(q("team", None, None, None))


def rec_hub_search_memories(r: Rec) -> None:
    for query in ("checkout", "release", "hub.db", "superseded", "nothing-matches", "  "):
        r.case({"query": query})
    r.note("empty query is rejected; stale rows (zeta: 'superseded') never match")


def rec_hub_mark_memory_stale(r: Rec) -> None:
    r.case({"id": "$m.alpha", "stale": True})
    r.effects(r.memory("m.alpha"))
    r.case({"id": "$m.alpha", "stale": False})
    r.effects(r.memory("m.alpha"))
    r.case({"id": "missing", "stale": True})


def rec_hub_delete_memory(r: Rec) -> None:
    r.case({"id": "$m.delta"})
    r.effects({"memory": r.memory("m.delta"), "links_gamma": r.links_of("m.gamma")})
    r.note("memory_links rows cascade with the memory")
    r.case({"id": "$m.delta"})


def rec_hub_promote_memory(r: Rec) -> None:
    r.case({"id": "$m.alpha", "toTier": "episodic"})
    r.effects({"source": r.memory("m.alpha")})
    r.case({"id": "$m.gamma", "toTier": "episodic"})
    r.note("same tier returns the source record unchanged")
    r.case({"id": "$m.gamma", "toTier": "short_term"})
    r.case({"id": "$m.alpha", "toTier": "semantic"})
    r.case({"id": "$m.beta", "toTier": "forever"})
    r.case({"id": "missing", "toTier": "semantic"})


def rec_hub_compact_short_term(r: Rec) -> None:
    r.case({"keepNewest": None})
    r.case({"keepNewest": 1})
    r.effects({"memories": r.all_memories()})
    r.case({"keepNewest": 0})


def rec_hub_link_memories(r: Rec) -> None:
    def link(source, target, relation, by):
        return {"args": {"from_memory_id": source, "to_memory_id": target, "relation": relation,
                         "created_by": by}}

    r.case(link("$m.alpha", "$m.beta", "extends", "claude"))
    r.case(link("$m.alpha", "$m.beta", None, "grok"))
    r.note("duplicate edges between the same pair are allowed")
    r.case(link("$m.alpha", "$m.alpha", None, "claude"))
    r.case(link("missing", "$m.beta", None, "claude"))
    r.case(link("$m.alpha", "missing", None, "claude"))
    r.case(link("$m.alpha", "$m.beta", None, "  "))


def rec_hub_unlink_memories(r: Rec) -> None:
    r.case({"linkId": "$link.gd"})
    r.effects(r.links_of("m.delta"))
    r.case({"linkId": "$link.gd"})


def rec_hub_list_memory_links(r: Rec) -> None:
    r.case({"memoryId": "$m.delta"})
    r.case({"memoryId": "$m.alpha"})
    r.case({"memoryId": "missing"})


def rec_hub_related_memories(r: Rec) -> None:
    r.case({"memoryId": "$m.gamma", "depth": None})
    r.case({"memoryId": "$m.gamma", "depth": 2})
    r.case({"memoryId": "$m.gamma", "depth": 0})
    r.case({"memoryId": "$m.alpha", "depth": 3})
    r.case({"memoryId": "missing", "depth": 1})


def rec_hub_memories_for_topic(r: Rec) -> None:
    for query in ("checkout", "hub", "zzz", ""):
        r.case({"query": query})


def rec_hub_suggest_links_for_memory(r: Rec) -> None:
    r.case({"memoryId": "$m.alpha", "limit": None})
    r.case({"memoryId": "$m.gamma", "limit": 5})
    r.case({"memoryId": "$m.alpha", "limit": 0})
    r.case({"memoryId": "missing", "limit": None})


def rec_hub_apply_link_suggestions(r: Rec) -> None:
    for mode in ("off", "suggest"):
        r.case({"memoryId": "$m.alpha", "mode": mode, "limit": None})
        r.effects(r.links_of("m.alpha"))
    r.case({"memoryId": "$m.alpha", "mode": "auto", "limit": None})
    r.effects(r.links_of("m.alpha"))
    r.note("auto links only candidates scoring >= 0.35; beta scores 0.3, so nothing is linked")
    r.setup({"op": "command", "command": "hub_write_memory", "bind": "m.twin", "input": {"args": {
        "tier": "short_term", "scope": "global", "agent": "gemini", "workspace": None,
        "title": "Checkout retry policy",
        "body": "Retry the checkout payment call three times with exponential backoff.",
        "tags": ["checkout", "retry-policy"]}}})
    r.case({"memoryId": "$m.alpha", "mode": "auto", "limit": None})
    r.effects(r.links_of("m.alpha"))
    r.note("candidates at or above 0.35 get a link with created_by system:auto-link; all candidates "
           "are returned. Fixtures keep at most one shared tag per pair: the shared-tag list comes "
           "from a HashSet and its order is not stable")
    r.case({"memoryId": "$m.alpha", "mode": "always", "limit": None})
    r.case({"memoryId": "missing", "mode": "suggest", "limit": None})
    r.case({"memoryId": "missing", "mode": "off", "limit": None})
    r.note("off returns before the memory is looked up")


def rec_search_semantic_or_hybrid(r: Rec) -> None:
    def search(query, limit=None, scope=None, tier=None, ws=None):
        return {"query": query, "limit": limit, "scope": scope, "tier": tier, "workspace": ws}

    for i in (search("checkout payment retry"), search("release notes", 5, tier="episodic"),
              search("hub database", 1, scope="global"), search("flaky test", ws="/work/beta"),
              search("scratch note superseded"), search("checkout"), search("   "),
              search("x", scope="team"), search("x", tier="long")):
        r.case(i)
        r.test_hash()


def rec_hub_reindex_memory_vectors(r: Rec) -> None:
    r.case({})
    r.setup({"op": "sql.insert_memory_without_vector", "args": {
        "id": "00000000-0000-4000-8000-000000000001", "tier": "semantic",
        "title": "Legacy row", "body": "Written before memory vectors existed.",
        "created_at": "2026-01-01T00:00:00Z"}})
    r.case({})
    r.test_hash()
    r.case({})


SCRIPTS = {
    "hub_consolidate_memories": rec_hub_consolidate_memories,
    "hub_write_memory": rec_hub_write_memory,
    "hub_update_memory": rec_hub_update_memory,
    "hub_list_memories": rec_hub_list_memories,
    "hub_search_memories": rec_hub_search_memories,
    "hub_mark_memory_stale": rec_hub_mark_memory_stale,
    "hub_delete_memory": rec_hub_delete_memory,
    "hub_promote_memory": rec_hub_promote_memory,
    "hub_compact_short_term": rec_hub_compact_short_term,
    "hub_link_memories": rec_hub_link_memories,
    "hub_unlink_memories": rec_hub_unlink_memories,
    "hub_list_memory_links": rec_hub_list_memory_links,
    "hub_related_memories": rec_hub_related_memories,
    "hub_memories_for_topic": rec_hub_memories_for_topic,
    "hub_suggest_links_for_memory": rec_hub_suggest_links_for_memory,
    "hub_apply_link_suggestions": rec_hub_apply_link_suggestions,
    "hub_search_memories_semantic": rec_search_semantic_or_hybrid,
    "hub_search_memories_hybrid": rec_search_semantic_or_hybrid,
    "hub_reindex_memory_vectors": rec_hub_reindex_memory_vectors,
}


@needs_worker
class StoreMemoryReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        events.reset()
        self.published: list[tuple[str, object]] = []
        publish = mock.patch("src.agents.events.publish",
                             side_effect=lambda t, p: self.published.append((t, p)) or 0)
        publish.start()
        self.addCleanup(publish.stop)

    def test_every_memory_command_has_a_script_and_a_route(self) -> None:
        self.assertEqual(set(SCRIPTS), set(COMMANDS))
        self.assertEqual(len(SCRIPTS), 19)
        self.assertEqual({(m, p) for m, p in COMMANDS.values()},
                         {(row.method, row.path) for row in memory_routes.ROUTES})

    def test_fixtures_match_byte_for_byte(self) -> None:
        for command, script in SCRIPTS.items():
            with self.subTest(command=command):
                rec = Rec(self, command)
                script(rec)
                rec.finish()
        self.assertEqual(self.published, [], "the Tauri memory commands emitted no events")


if __name__ == "__main__":
    unittest.main()
