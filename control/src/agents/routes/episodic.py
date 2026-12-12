"""Episodic memory routes, ``/ca/episodic`` (plan §6, lane M1). No Tauri command came before them.

| Route | Role |
| --- | --- |
| ``GET /ca/episodic/search?query&mode&limit&kind&source&actor&since&until`` | ANY |
| ``GET /ca/episodic/sources`` | ANY |
| ``GET /ca/episodic/event?key`` | ANY |
| ``POST /ca/episodic/ingest`` ``{kind, path?, source?, max_events?, rescan?}`` | OVERSEER |
| ``POST /ca/episodic/ingest`` ``{kind: "vectors", max_events?}`` (embeds events with no vector) | OVERSEER |

**Search** answers a list of events, each with ``score``, best first. ``mode`` is ``fts`` (the
default; score is ``-bm25``), ``vector`` (cosine similarity) or ``hybrid`` (Reciprocal Rank
Fusion). ``limit`` is 1 to 200, default 20. ``since`` and ``until`` bound the event time and
take RFC 3339 times (anything else is 400); an event whose source time was not RFC 3339 never
matches a bound. Every word of ``query`` must match; query syntax is not interpreted; a NUL in
``query`` is 400.

**Sources** answers ``{sources, events, vectors}``: each named source with its kind, location,
cursor and event count, and the store's totals.

Events are ``{key, kind, source, ts, actor, type, task, title, body, refs}``.

**Event** answers the event with that stable key (``rp_bus:ev-...``, ``git:<sha>``, ...), so
later tiers can resolve what they cite; an unknown key is 404.

**Ingest** reads one source (``ingest`` module): ``kind`` is ``ca_captures``, ``ca_bus``,
``ca_messages`` (hub.db, no path), ``rp_bus`` or ``git`` (an absolute ``path``). ``source`` names
the source (defaults per kind); ``max_events`` stops after that many new events; ``rescan``
ignores the cursor. It answers ``{source, kind, scanned, added, duplicates, skipped, more,
cursor, events}``. ``kind: "vectors"`` instead embeds events that have no vector yet through
the memory worker and answers ``{model, added, blank, more}``. Ingest reads paths the caller
names and runs git or the memory worker, so it needs the overseer.

Every ingest call that gets past its checks and reads its source writes one ``audit_events``
row (status ``approved``, so it adds nothing to the review queue), operation ``episodic.ingest``, with ``process_json`` ``{kind, source, sources, added,
skipped}``: ``sources`` is how many sources the call read (1; 0 for vectors), ``added`` and
``skipped`` are event counts (for vectors both are 0, and ``vectors`` and ``blank`` count the
embeddings). Message text is never logged. When the call added events, it also publishes one
``episodic-changed`` event on ``/ca/events`` with ``{added, sources}``. A call that fails
before writing records neither, and a call that adds nothing publishes nothing. While a cloud sync
holds the hub lock the call is refused (400, "hub is locked for cloud sync") before it writes
anything. Nothing else
is written to hub.db.
"""

from __future__ import annotations

from src.agents import events
from src.agents.episodic import ingest, store, vectors
from src.agents.routes import ANY, OVERSEER, Route
from src.agents.routes import _body as b
from src.agents.store import sync_lock
from src.agents.store.audit import record_audit_event, set_audit_status
from src.agents.store.jsontext import to_compact
from src.shared.errors import JobError
from src.shared.request import Request

LIMIT_DEFAULT = 20
LIMIT_MAX = 200
EPISODIC_CHANGED = "episodic-changed"
AUDIT_OPERATION = "episodic.ingest"
AUDIT_PATH = "episodic.db"


def _public(event: dict) -> dict:
    """An event without its integer row id: 63 bits do not survive a JSON double; ``key`` is the id."""
    return {name: value for name, value in event.items() if name != "id"}


def _limit(request: Request) -> int:
    raw = request.q("limit", None)
    if raw is None:
        return LIMIT_DEFAULT
    if not raw.isascii() or not raw.isdigit() or len(raw) > 3 or not 1 <= int(raw) <= LIMIT_MAX:
        raise JobError(f"limit must be a whole number from 1 to {LIMIT_MAX}")
    return int(raw)


def episodic_search(request: Request) -> list[dict]:
    query = b.query_text(request, "query")
    if query is None or not query.strip():
        raise JobError("query must not be empty")
    mode = request.q("mode", None) or "fts"
    limit = _limit(request)
    filters = {key: b.query_text(request, key) for key in ("kind", "source", "actor", "since", "until")}
    with store.opened() as conn:
        hits = vectors.search(conn, query, mode, limit, filters)
    return [{**_public(event), "score": score} for event, score in hits]


def episodic_sources(_request: Request) -> dict:
    with store.opened() as conn:
        return {"sources": store.list_sources(conn), **store.counts(conn)}


def episodic_event(request: Request) -> dict:
    key = b.query_text(request, "key")
    if key is None or not key:
        raise JobError("key must not be empty")
    with store.opened() as conn:
        found = store.get_event(conn, key)
    if found is None:
        raise JobError(f"no episodic event {key}", 404)
    return _public(found)


def _approved_row(hub, process: dict) -> None:
    """Write the ingest's audit row already ``approved``: it only counts what the overseer asked for."""
    event = record_audit_event(hub, str(hub.data_dir), AUDIT_PATH, AUDIT_OPERATION, to_compact(process))
    set_audit_status(hub.conn, event["id"], "approved")


def _record(kind: str, source: str | None, counts: dict) -> None:
    """The ingest's audit row (counts only, never text), then its event if events were added."""
    added = counts.get("added", 0) if kind != "vectors" else 0
    process = {"kind": kind, "source": source, "sources": 0 if kind == "vectors" else 1, "added": added,
               "skipped": counts.get("skipped", 0)}
    if kind == "vectors":
        process.update(vectors=counts["added"], blank=counts["blank"])
    try:
        b.with_hub(lambda hub: _approved_row(hub, process))
    finally:  # the events are stored either way, so a failed audit write must not hide them
        if added:
            events.publish(EPISODIC_CHANGED, {"added": added, "sources": 1})


def _ensure_mutable() -> None:
    """Refuse before anything is written while a cloud sync holds the hub lock (the audit row would be refused)."""
    b.with_hub(lambda hub: sync_lock.ensure_mutable(hub.data_dir))


def episodic_ingest(request: Request) -> dict:
    data = b.body(request)
    kind = b.text(data, "kind")
    path = b.opt_text(data, "path")
    source = b.opt_text(data, "source")
    max_events = b.opt_int(data, "max_events")
    rescan = bool(b.opt_bool(data, "rescan"))
    if max_events is not None and max_events < 1:
        raise JobError("max_events must be a whole number, 1 or more")
    if kind == "vectors":
        if path is not None or source is not None or rescan:
            raise JobError("vectors takes only max_events")
        _ensure_mutable()
        with store.opened() as conn:
            result = vectors.fill(conn, max_events)
        _record(kind, None, result)
        return result
    _ensure_mutable()
    result = ingest.ingest(kind, path=path, source=source, max_events=max_events, rescan=rescan)
    _record(kind, result["source"], result)
    return result


ROUTES = (
    Route("GET", "/ca/episodic/search", ANY, episodic_search),
    Route("GET", "/ca/episodic/sources", ANY, episodic_sources),
    Route("GET", "/ca/episodic/event", ANY, episodic_event),
    Route("POST", "/ca/episodic/ingest", OVERSEER, episodic_ingest),
)
