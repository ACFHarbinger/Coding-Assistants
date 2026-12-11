"""What the three GraphQL spike servers share (lane G1, throwaway).

* ``use_temp_home``: point ``CA_HOME`` at a fresh temp dir before anything opens the hub.
* Resolver data: agents through ``control/src/agents/routes/agents.py``, events through
  ``control/src/agents/events.py``, memory through ``MemoryStub`` (an in-memory stand-in for
  lane P5, seeded from ``fixtures/golden/store_memory/_seed.json``). Everything returns the
  JSON routes' dicts; a refused call raises ``GraphQLError`` with ``extensions.status``.
* ``serve``: a stdlib ``ThreadingHTTPServer`` with ``POST /graphql``. A request with
  ``Accept: text/event-stream`` runs a subscription as Server-Sent Events (graphql-sse,
  distinct-connections mode).

Only the schema modules differ per library; they import this file.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import tempfile
import threading
import uuid
from collections.abc import AsyncIterator, Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from graphql import GraphQLError

SPIKE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SPIKE_DIR.parents[1]
CONTROL_DIR = REPO_ROOT / "control"
SDL_PATH = SPIKE_DIR / "schema.graphql"
if str(CONTROL_DIR) not in sys.path:
    sys.path.insert(0, str(CONTROL_DIR))

from src.agents import events  # noqa: E402
from src.agents.routes import agents as agent_routes  # noqa: E402
from src.agents.routes import events as event_routes  # noqa: E402
from src.agents.store import agents as store_agents  # noqa: E402
from src.agents.store import open_hub  # noqa: E402
from src.shared.errors import JobError  # noqa: E402
from src.shared.request import Request  # noqa: E402

SDL = SDL_PATH.read_text(encoding="utf-8")
HEARTBEAT = 15.0  # seconds between SSE keep-alive comments
STREAM_WAIT = 25.0  # one EventLog.since() wait inside a subscription


def use_temp_home() -> tempfile.TemporaryDirectory:
    """Set ``CA_HOME`` to a new temp dir and reset the event log. Keep the returned object alive."""
    tmp = tempfile.TemporaryDirectory(prefix="ca-g1-spike-")
    os.environ["CA_HOME"] = tmp.name
    events.reset()
    return tmp


def seed_agents(count: int) -> None:
    with open_hub() as hub:
        for n in range(count):
            store_agents.upsert_agent(hub, f"spike/agent-{n:03d}", f"Spike agent {n}")


def plain(value: object) -> object:
    """An enum member's value, an input object as a dict; anything else unchanged."""
    if hasattr(value, "value") and type(value).__module__ != "builtins":
        return value.value
    if hasattr(value, "__dataclass_fields__"):  # strawberry inputs
        return {k: plain(getattr(value, k)) for k in value.__dataclass_fields__}
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    return value


def _refuse(message: str, status: int = 400, **extra: object) -> GraphQLError:
    return GraphQLError(message, extensions={"status": status, **extra})


def _route(fn: Callable[[Request], object], body: dict | None = None,
           query: dict[str, str] | None = None) -> object:
    request = Request(args=(), query={k: [v] for k, v in (query or {}).items()}, json=body)
    try:
        return fn(request)
    except JobError as err:
        raise _refuse(str(err), err.status) from err


# ---------------------------------------------------------------------------- agents


def agents_list() -> list[dict]:
    return _route(agent_routes.hub_list_agents)


def data_dir() -> str:
    return _route(agent_routes.hub_get_data_dir)


def init() -> str:
    return _route(agent_routes.hub_init)


def set_agent_display_name(agent_id: str, display_name: str) -> dict:
    return _route(agent_routes.hub_set_agent_display_name,
                  {"agent_id": agent_id, "display_name": display_name})


def set_agent_role(agent_id: str, role: str | None) -> dict:
    return _route(agent_routes.hub_set_agent_role, {"agent_id": agent_id, "role": role})


def upsert_agent_card(agent: str, card: object) -> bool:
    # GraphQL inputs arrive with every optional field present (None); serde wants them absent.
    card = {k: val for k, val in plain(card).items() if val is not None}
    _route(agent_routes.hub_upsert_agent_card, {"agent": agent, "card": card})
    return True


def agent_card(agent: dict) -> dict | None:
    return json.loads(agent["card_json"]) if agent.get("card_json") else None


def agent_memories(agent: dict, include_stale: bool = False) -> list[dict]:
    return [m for m in MEMORY.list(include_stale=include_stale) if m["agent_id"] == agent["id"]]


# ---------------------------------------------------------------------------- memory stub

_TERM = re.compile(r"[a-z0-9]{3,}")
TIERS = ("short_term", "episodic", "semantic")


class MemoryStub:
    """An in-memory stand-in for the 19 memory commands, with the Rust record shapes.

    Search and scoring are crude (token overlap); P5 ports the real ones.
    """

    def __init__(self) -> None:
        self.memories: dict[str, dict] = {}
        self.links: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._clock = 0

    def _now(self) -> str:
        self._clock += 1
        return f"2026-12-11T10:{self._clock // 60 % 60:02d}:{self._clock % 60:02d}.000Z"

    def load_seed(self, extra: int = 0) -> None:
        seed = json.loads((REPO_ROOT / "fixtures/golden/store_memory/_seed.json").read_text())
        labels: dict[str, str] = {}

        def real(text):
            if isinstance(text, str) and text.startswith("<uuid:"):
                return labels.setdefault(text, str(uuid.uuid5(uuid.NAMESPACE_URL, text)))
            if isinstance(text, str) and text.startswith("<ts:"):
                return f"2026-12-10T12:00:{int(text[4:-1]):02d}.000Z"
            return text

        for m in seed["manifest"]["memories"]:
            self.memories[real(m["id"])] = {k: real(v) for k, v in m.items()}
        for link in seed["manifest"]["links"]:
            self.links[real(link["id"])] = {k: real(v) for k, v in link.items()}
        for n in range(extra):
            self.write({"tier": TIERS[n % 3], "scope": "global", "agent": f"spike/agent-{n % 50:03d}",
                        "title": f"Bench memory {n}", "body": f"Synthetic memory number {n} about checkout retries",
                        "tags": ["bench", f"t{n % 7}"]})

    def _get(self, memory_id: str) -> dict:
        found = self.memories.get(memory_id)
        if found is None:
            raise _refuse(f"not found: {memory_id}", 404)
        return found

    def list(self, scope=None, tier=None, workspace=None, include_stale=False) -> list[dict]:
        rows = [m for m in self.memories.values()
                if (scope is None or m["scope"] == scope) and (tier is None or m["tier"] == tier)
                and (workspace is None or m["workspace_path"] == workspace)
                and (include_stale or not m["stale"])]
        return sorted(rows, key=lambda m: m["created_at"], reverse=True)

    def search(self, query: str) -> list[dict]:
        if not query.strip():
            raise _refuse("invalid argument: search query must not be empty")
        q = query.lower()
        return [m for m in self.list() if q in (m["title"] or "").lower() or q in m["body"].lower()
                or q in m["tags_json"].lower()]

    @staticmethod
    def _terms(m: dict) -> set[str]:
        return set(_TERM.findall(f"{m['title'] or ''} {m['body']}".lower()))

    def scored(self, query: str, limit=20, scope=None, tier=None, workspace=None,
               kind: str = "semantic") -> list[dict]:
        if not query.strip():
            raise _refuse(f"invalid argument: {kind} search query must not be empty")
        terms = set(_TERM.findall(query.lower()))
        hits = []
        for m in self.list(scope, tier, workspace):
            mine = self._terms(m)
            score = len(terms & mine) / max(1, len(terms | mine))
            if score > 0:
                hits.append({"score": score, "memory": m})
        hits.sort(key=lambda h: (-h["score"], h["memory"]["id"]))
        return hits[:20 if limit is None else limit]

    def links_of(self, memory_id: str) -> list[dict]:
        return [link for link in self.links.values() if memory_id in (link["from_memory_id"], link["to_memory_id"])]

    def related(self, memory_id: str, depth: int = 1) -> list[dict]:
        self._get(memory_id)
        seen, frontier = {memory_id}, [memory_id]
        for _ in range(max(1, 1 if depth is None else depth)):
            nxt = []
            for mid in frontier:
                for link in self.links_of(mid):
                    other = link["to_memory_id"] if link["from_memory_id"] == mid else link["from_memory_id"]
                    if other not in seen:
                        seen.add(other)
                        nxt.append(other)
            frontier = nxt
        return [self.memories[mid] for mid in sorted(seen - {memory_id}) if mid in self.memories]

    def for_topic(self, query: str) -> list[dict]:
        groups: dict[str, list[dict]] = {}
        for m in self.search(query):
            groups.setdefault(m["agent_id"] or "unattributed", []).append(m)
        return [{"agent_id": k, "memories": v} for k, v in sorted(groups.items())]

    def suggest(self, memory_id: str, limit: int = 10) -> list[dict]:
        me = self._get(memory_id)
        tags, terms = set(json.loads(me["tags_json"])), self._terms(me)
        out = []
        for m in self.list():
            if m["id"] == memory_id:
                continue
            shared_tags = sorted(tags & set(json.loads(m["tags_json"])))
            shared_terms = sorted(terms & self._terms(m))
            score = min(1.0, 0.1 * len(shared_tags) + 0.05 * len(shared_terms))
            if score > 0:
                out.append({"candidate": m, "score": round(score, 2),
                            "reason": f"shared tags: {', '.join(shared_tags)}; shared terms: {', '.join(shared_terms)}"})
        out.sort(key=lambda s: (-s["score"], s["candidate"]["id"]))
        return out[:10 if limit is None else limit]

    def write(self, args: dict) -> dict:
        if not args["body"].strip():
            raise _refuse("invalid argument: memory body must not be empty")
        if args["scope"] == "workspace" and not args.get("workspace"):
            raise _refuse("invalid argument: workspace scope requires --workspace")
        with self._lock:
            now = self._now()
            record = {"id": str(uuid.uuid4()), "scope": args["scope"], "workspace_path": args.get("workspace"),
                      "tier": args["tier"], "agent_id": args.get("agent"), "title": args.get("title"),
                      "body": args["body"], "tags_json": json.dumps(args.get("tags") or [], separators=(",", ":")),
                      "created_at": now, "updated_at": now, "stale": False, "source_event_id": None, "tool": None}
            self.memories[record["id"]] = record
        return record

    def update(self, args: dict) -> dict:
        m = self._get(args["id"])
        if not args["body"].strip():
            raise _refuse("invalid argument: memory body must not be empty")
        m.update(title=args.get("title"), body=args["body"], updated_at=self._now())
        if args.get("tags") is not None:
            m["tags_json"] = json.dumps(args["tags"], separators=(",", ":"))
        return m

    def mark_stale(self, memory_id: str, stale: bool) -> bool:
        self._get(memory_id)["stale"] = stale
        return True

    def delete(self, memory_id: str) -> bool:
        self._get(memory_id)
        del self.memories[memory_id]
        for link in self.links_of(memory_id):
            del self.links[link["id"]]
        return True

    def promote(self, memory_id: str, to_tier: str) -> dict:
        m = self._get(memory_id)
        if m["stale"]:
            raise _refuse("invalid argument: cannot promote a stale memory")
        if TIERS.index(to_tier) <= TIERS.index(m["tier"]):
            raise _refuse(f"invalid argument: cannot promote {m['tier']} → {to_tier}")
        m.update(tier=to_tier, updated_at=self._now())
        return m

    def compact(self, keep_newest: int = 50) -> dict:
        short = self.list(tier="short_term")
        keep_newest = 50 if keep_newest is None else keep_newest
        return {"examined": len(short), "promoted": 0, "kept": min(len(short), keep_newest),
                "skipped": max(0, len(short) - keep_newest)}

    def consolidate(self, model_config: dict, workspace: str | None) -> dict:
        return {"clusters": 0, "consolidated": 0, "skipped": 0,
                "notice": "stub: no provider is called in the spike"}

    def link(self, args: dict) -> dict:
        if args["from_memory_id"] == args["to_memory_id"]:
            raise _refuse("invalid argument: a memory cannot be linked to itself")
        self._get(args["from_memory_id"])
        self._get(args["to_memory_id"])
        if not args["created_by"].strip():
            raise _refuse("invalid argument: created_by must not be empty")
        link = {"id": str(uuid.uuid4()), "from_memory_id": args["from_memory_id"],
                "to_memory_id": args["to_memory_id"], "relation": args.get("relation"),
                "created_by": args["created_by"], "created_at": self._now()}
        self.links[link["id"]] = link
        return link

    def unlink(self, link_id: str) -> bool:
        if self.links.pop(link_id, None) is None:
            raise _refuse(f"not found: {link_id}", 404)
        return True

    def reindex(self) -> int:
        return 0

    def apply_suggestions(self, memory_id: str, mode: str, limit: int = 10) -> list[dict]:
        suggestions = self.suggest(memory_id, limit) if mode != "off" else []
        if mode == "auto":
            for s in suggestions:
                if s["score"] >= 0.35:
                    self.link({"from_memory_id": memory_id, "to_memory_id": s["candidate"]["id"],
                               "relation": None, "created_by": "system:auto-link"})
        return suggestions


MEMORY = MemoryStub()


def memory_tags(m: dict) -> list[str]:
    return json.loads(m["tags_json"])


def link_end(link: dict, end: str) -> dict | None:
    return MEMORY.memories.get(link[f"{end}_memory_id"])


# ---------------------------------------------------------------------------- events


def _gone(err: events.CursorGone) -> GraphQLError:
    return _refuse(str(err), 410, code="CURSOR_GONE", boot=events.boot(),
                   oldest=err.oldest, latest=err.latest)


def events_page(after: int | None = None, wait: float = 0.0, boot: str | None = None) -> dict:
    """``GET /ca/events`` as a query: the route itself, with 410 turned into an error."""
    query = {"wait": f"{wait:g}"}
    if after is not None:
        query["after"] = str(after)
    if boot is not None:
        query["boot"] = boot
    status, body, _ = _route(event_routes.read, query=query)
    if status == 410:
        raise _refuse(body["error"], 410, code="CURSOR_GONE", boot=body["boot"],
                      oldest=body["oldest"], latest=body["latest"])
    return body


def check_cursor(after: int | None, boot: str | None) -> GraphQLError | None:
    """The 410 cases of GET /ca/events, checked before a stream starts; None when the cursor is fine."""
    log = events.log()
    if boot is not None and boot != log.boot:
        return _gone(events.CursorGone("cursor is from another boot", log.oldest(), log.latest()))
    if after is not None:
        try:
            log.since(after, 0)
        except events.CursorGone as err:
            return _gone(err)
    return None


async def event_stream(after: int | None = None, boot: str | None = None,
                       topics: list[str] | None = None) -> AsyncIterator[dict]:
    """Events after ``after`` (or from now), then each new one. An overrun ends the stream with 410."""
    gone = check_cursor(after, boot)
    if gone is not None:
        raise gone
    log = events.log()
    cursor = log.latest() if after is None else after
    wanted = set(topics) if topics else None
    while True:
        try:
            found = await asyncio.to_thread(log.since, cursor, STREAM_WAIT)
        except events.CursorGone as err:
            raise _gone(err) from err
        except RuntimeError:  # the handler's loop is shutting down: the client went away
            return
        for event in found:
            cursor = event["seq"]
            if wanted is None or event["topic"] in wanted:
                yield event


# ---------------------------------------------------------------------------- HTTP / SSE

Execute = Callable[[str, dict | None, str | None], dict]
Subscribe = Callable[[str, dict | None, str | None], "asyncio.Future"]


def _cursor_from_last_event_id(header: str | None, variables: dict) -> dict:
    """``Last-Event-ID: <boot>:<seq>`` (sent by a reconnecting SSE client) wins over the variables."""
    if not header or ":" not in header:
        return variables
    boot, _, seq = header.partition(":")
    if not seq.isdigit():
        return variables
    return {**variables, "after": int(seq), "boot": boot}


class GraphQLHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: GraphQLHTTPServer

    def log_message(self, *_args) -> None:  # quiet
        return

    def _send_json(self, status: int, payload: object) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:  # noqa: N802
        if self.path.split("?")[0] != "/graphql":
            self._send_json(404, {"error": "not found"})
            return
        length = int(self.headers.get("Content-Length") or 0)
        if length > 65_536:
            self._send_json(413, {"error": "body too large"})
            return
        try:
            req = json.loads(self.rfile.read(length) or b"{}")
            source, variables, op = req["query"], req.get("variables") or {}, req.get("operationName")
        except (ValueError, KeyError, TypeError):
            self._send_json(400, {"error": "body must be {query, variables?, operationName?}"})
            return
        if "text/event-stream" in (self.headers.get("Accept") or ""):
            variables = _cursor_from_last_event_id(self.headers.get("Last-Event-ID"), variables)
            asyncio.run(self._stream(source, variables, op))
            return
        self._send_json(200, self.server.execute(source, variables, op))

    def _frame(self, text: str) -> None:
        self.wfile.write(f"{len(text.encode()):x}\r\n".encode() + text.encode() + b"\r\n")
        self.wfile.flush()

    async def _stream(self, source: str, variables: dict, op: str | None) -> None:
        # Check the cursor before the 200 goes out, so a stale cursor is a plain 410 reply.
        gone = check_cursor(variables.get("after"), variables.get("boot"))
        if gone is not None:
            self._send_json(410, {"errors": [gone.formatted]})
            return
        result = await self.server.subscribe(source, variables, op)
        if isinstance(result, dict):  # validation or resolver error before the stream
            self._send_json(400, result)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        iterator = result.__aiter__()
        pending = asyncio.ensure_future(iterator.__anext__())
        try:
            while True:
                done, _ = await asyncio.wait({pending}, timeout=HEARTBEAT)
                if not done:
                    self._frame(": keep-alive\n\n")
                    continue
                try:
                    payload = pending.result()
                except StopAsyncIteration:
                    break
                except GraphQLError as err:  # raised by the source stream, e.g. an overrun (410)
                    payload = {"errors": [err.formatted]}
                event = ((payload.get("data") or {}).get("events")) or {}
                event_id = f"id: {events.boot()}:{event['seq']}\n" if "seq" in event else ""
                self._frame(f"event: next\n{event_id}data: {json.dumps(payload)}\n\n")
                if payload.get("errors"):
                    break
                pending = asyncio.ensure_future(iterator.__anext__())
            self._frame("event: complete\ndata:\n\n")
            self.wfile.write(b"0\r\n\r\n")
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            pending.cancel()
            await asyncio.gather(pending, return_exceptions=True)
            aclose = getattr(iterator, "aclose", None)
            if aclose is not None:
                try:
                    await aclose()
                except Exception:  # noqa: BLE001 - spike: the client is gone either way
                    pass
            self.close_connection = True


class GraphQLHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, execute: Execute, subscribe: Subscribe) -> None:
        self.execute = execute
        self.subscribe = subscribe
        super().__init__(address, GraphQLHandler)


def serve(execute: Execute, subscribe: Subscribe, port: int = 0) -> GraphQLHTTPServer:
    """Start on 127.0.0.1 (port 0 = any free port) in a daemon thread."""
    server = GraphQLHTTPServer(("127.0.0.1", port), execute, subscribe)
    threading.Thread(target=server.serve_forever, name="g1-graphql", daemon=True).start()
    return server
