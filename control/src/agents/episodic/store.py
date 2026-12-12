"""The episodic database, ``<data root>/episodic.db`` (stdlib ``sqlite3`` with FTS5).

Tables:

* ``events``: one row per event, insert-only. Triggers refuse ``UPDATE``, ``DELETE`` and an
  ``INSERT`` whose ``id`` or ``key`` is already stored (so ``INSERT OR REPLACE`` cannot swap a row
  either). ``id`` is the first 63 bits of the SHA-256 of ``key``, so it does not depend on
  insertion order. The guard is on ``events`` and ``vectors``; a writer that edits the
  ``events_fts`` shadow tables directly is not stopped.
* ``events_fts``: an external-content FTS5 index over ``title`` and ``body``, filled by a trigger.
* ``vectors``: one embedding per event and embedder, insert-only the same way, 384 little-endian
  f32 (``vectors``).
* ``sources``: one row per named source: its kind, where it reads from, its cursor and how many
  events it added. The only table that is updated.

Nothing stores a wall-clock time, a random id or a temp path of its own, so the same inputs give
the same rows. ``ts`` is the event's own time in UTC as ``YYYY-MM-DDTHH:MM:SS.fffffffffZ`` when the
source wrote an RFC 3339 time, else the source's text unchanged. Such an event has no time to
compare, so a search bounded by ``since`` or ``until`` never returns it.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.agents import paths
from src.shared.errors import JobError

SCHEMA_VERSION = "1"
BUSY_TIMEOUT_MS = 5000
KINDS = ("ca_captures", "ca_bus", "ca_messages", "rp_bus", "git")
SOURCE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")

SCHEMA = r"""
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY NOT NULL,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY NOT NULL,
    key TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL,
    source TEXT NOT NULL,
    ts TEXT NOT NULL,
    actor TEXT,
    type TEXT,
    task TEXT,
    title TEXT,
    body TEXT NOT NULL,
    refs TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts, id);
CREATE INDEX IF NOT EXISTS idx_events_source_ts ON events(source, ts);
CREATE INDEX IF NOT EXISTS idx_events_actor_ts ON events(actor, ts);

CREATE VIRTUAL TABLE IF NOT EXISTS events_fts USING fts5(
    title, body, content='events', content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS events_fts_insert AFTER INSERT ON events BEGIN
    INSERT INTO events_fts(rowid, title, body) VALUES (new.id, new.title, new.body);
END;
CREATE TRIGGER IF NOT EXISTS events_no_replace BEFORE INSERT ON events
WHEN EXISTS (SELECT 1 FROM events WHERE id = new.id OR key = new.key) BEGIN
    SELECT RAISE(ABORT, 'episodic events are append-only');
END;
CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events BEGIN
    SELECT RAISE(ABORT, 'episodic events are append-only');
END;
CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events BEGIN
    SELECT RAISE(ABORT, 'episodic events are append-only');
END;

CREATE TABLE IF NOT EXISTS vectors (
    event_id INTEGER NOT NULL REFERENCES events(id),
    model TEXT NOT NULL,
    vector BLOB NOT NULL,
    PRIMARY KEY (event_id, model)
);
CREATE TRIGGER IF NOT EXISTS vectors_no_replace BEFORE INSERT ON vectors
WHEN EXISTS (SELECT 1 FROM vectors WHERE event_id = new.event_id AND model = new.model) BEGIN
    SELECT RAISE(ABORT, 'episodic vectors are append-only');
END;
CREATE TRIGGER IF NOT EXISTS vectors_no_update BEFORE UPDATE ON vectors BEGIN
    SELECT RAISE(ABORT, 'episodic vectors are append-only');
END;
CREATE TRIGGER IF NOT EXISTS vectors_no_delete BEFORE DELETE ON vectors BEGIN
    SELECT RAISE(ABORT, 'episodic vectors are append-only');
END;

CREATE TABLE IF NOT EXISTS sources (
    name TEXT PRIMARY KEY NOT NULL,
    kind TEXT NOT NULL,
    location TEXT NOT NULL,
    cursor TEXT NOT NULL DEFAULT '{}',
    events INTEGER NOT NULL DEFAULT 0
);
"""

EVENT_COLUMNS = "id, key, kind, source, ts, actor, type, task, title, body, refs"


def db_path() -> Path:
    return paths.data_root() / "episodic.db"


def connect(db: Path | None = None) -> sqlite3.Connection:
    """Open (creating on first use) the episodic db. Autocommit; callers ``BEGIN`` themselves."""
    target = db if db is not None else db_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(target, timeout=BUSY_TIMEOUT_MS / 1000, isolation_level=None)
    except (OSError, sqlite3.Error) as exc:
        raise JobError(f"episodic store unavailable: {exc}", 500) from exc
    try:
        conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL").fetchone()
        version = _stored_version(conn)
        if version is not None and version != SCHEMA_VERSION:
            raise JobError(f"episodic.db schema version {version} is not supported (want {SCHEMA_VERSION})", 500)
        if version is None:
            conn.executescript(SCHEMA)
            conn.execute("INSERT OR IGNORE INTO meta(key, value) VALUES ('schema_version', ?)", (SCHEMA_VERSION,))
    except sqlite3.Error as exc:
        conn.close()
        raise JobError(f"episodic store unavailable: {exc}", 500) from exc
    except BaseException:
        conn.close()
        raise
    return conn


def _stored_version(conn: sqlite3.Connection) -> str | None:
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'meta'").fetchone():
        return None
    row = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return None if row is None else row[0]


@contextmanager
def opened(db: Path | None = None) -> Iterator[sqlite3.Connection]:
    """``with opened() as conn:``; an SQLite error becomes a 500."""
    conn = connect(db)
    try:
        yield conn
    except sqlite3.Error as exc:
        raise JobError(f"episodic store: {exc}", 500) from exc
    finally:
        conn.close()


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """``BEGIN IMMEDIATE`` ... ``COMMIT``; anything raised rolls the whole batch back."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


# ---------------------------------------------------------------------------- values


def canonical_json(value: object) -> str:
    """Compact JSON with sorted keys: the same value always gives the same text."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def event_id(key: str) -> int:
    """The row id for ``key``: the first 8 bytes of its SHA-256, as a positive 63-bit integer."""
    return int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest()[:8], "big") >> 1


_TS = re.compile(r"(\d{4}-\d{2}-\d{2})[Tt ](\d{2}:\d{2}:\d{2})(?:\.(\d{1,9}))?(Z|z|[+-]\d{2}:\d{2})",
                 re.ASCII)  # ASCII digits only: ``\d`` would take any Unicode digit


# The shape ``utc_time`` gives, as a GLOB: what a time-bounded search can compare.
UTC_SHAPE = ("[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]."
             "[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]Z")


def utc_time(raw: str) -> str | None:
    """An RFC 3339 time in UTC with nine fraction digits and ``Z``; None when ``raw`` is not one."""
    match = _TS.fullmatch(raw.strip())
    if match is None:
        return None
    date, clock, fraction, offset = match.groups()
    try:
        moment = datetime.strptime(f"{date}T{clock}", "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None
    if offset not in ("Z", "z"):
        sign = 1 if offset[0] == "+" else -1
        hours, minutes = int(offset[1:3]), int(offset[4:6])
        if hours > 23 or minutes > 59:
            return None
        try:
            moment -= sign * timedelta(hours=hours, minutes=minutes)
        except OverflowError:
            return None
    if not 1 <= moment.year <= 9999:
        return None
    moment = moment.replace(tzinfo=timezone.utc)
    return f"{moment.strftime('%Y-%m-%dT%H:%M:%S').rjust(19, '0')}.{(fraction or '').ljust(9, '0')}Z"


def normalize_ts(raw: str) -> str:
    """``utc_time(raw)``, or ``raw`` unchanged when it is not an RFC 3339 time."""
    found = utc_time(raw)
    return raw if found is None else found


# ---------------------------------------------------------------------------- events


def insert_event(conn: sqlite3.Connection, *, key: str, kind: str, source: str, ts: str, body: str,
                 actor: str | None = None, type: str | None = None, task: str | None = None,
                 title: str | None = None, refs: dict | None = None) -> dict | None:
    """Insert one event unless its key is already stored. Returns the new event, or None."""
    new_id = event_id(key)
    found = conn.execute("SELECT key FROM events WHERE id = ?", (new_id,)).fetchone()
    if found is not None:
        if found[0] != key:
            raise JobError(f"episodic id collision between {found[0]!r} and {key!r}", 500)
        return None
    row = (new_id, key, kind, source, normalize_ts(ts), actor, type, task, title, body,
           canonical_json(refs or {}))
    conn.execute(f"INSERT INTO events({EVENT_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", row)
    return record(row)


def record(row: tuple) -> dict:
    keys = EVENT_COLUMNS.split(", ")
    out = dict(zip(keys, row))
    out["refs"] = json.loads(out["refs"])
    return out


def get_event(conn: sqlite3.Connection, key: str) -> dict | None:
    row = conn.execute(f"SELECT {EVENT_COLUMNS} FROM events WHERE key = ?", (key,)).fetchone()
    return None if row is None else record(row)


def events_by_id(conn: sqlite3.Connection, ids: list[int]) -> dict[int, dict]:
    found: dict[int, dict] = {}
    unique = list(dict.fromkeys(ids))
    for start in range(0, len(unique), 500):
        chunk = unique[start:start + 500]
        marks = ",".join("?" * len(chunk))
        for row in conn.execute(f"SELECT {EVENT_COLUMNS} FROM events WHERE id IN ({marks})", chunk):
            found[row[0]] = record(row)
    return found


# ---------------------------------------------------------------------------- sources


def source(conn: sqlite3.Connection, name: str, kind: str, location: str) -> dict:
    """The source ``name``, created on first use. A name already bound elsewhere is a 400."""
    if not SOURCE_NAME.fullmatch(name):
        raise JobError("source must be 1 to 128 letters, digits, '_', '.', ':' or '-', "
                       "starting with a letter or digit")
    row = conn.execute("SELECT kind, location, cursor, events FROM sources WHERE name = ?", (name,)).fetchone()
    if row is None:
        conn.execute("INSERT INTO sources(name, kind, location) VALUES (?, ?, ?)", (name, kind, location))
        return {"name": name, "kind": kind, "location": location, "cursor": {}, "events": 0}
    if row[0] != kind or row[1] != location:
        raise JobError(f"source {name} already reads {row[0]} at {row[1]}")
    return {"name": name, "kind": row[0], "location": row[1], "cursor": json.loads(row[2]), "events": row[3]}


def save_cursor(conn: sqlite3.Connection, name: str, cursor: dict, added: int) -> None:
    conn.execute("UPDATE sources SET cursor = ?, events = events + ? WHERE name = ?",
                 (canonical_json(cursor), added, name))


def list_sources(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT name, kind, location, cursor, events FROM sources ORDER BY name").fetchall()
    return [{"name": n, "kind": k, "location": loc, "cursor": json.loads(c), "events": e}
            for n, k, loc, c, e in rows]


def counts(conn: sqlite3.Connection) -> dict:
    events = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    vectors = conn.execute("SELECT COUNT(*) FROM vectors").fetchone()[0]
    return {"events": events, "vectors": vectors}


# ---------------------------------------------------------------------------- search


def match_query(query: str) -> str:
    """A user's words as an FTS5 query: each word a quoted string, all of them required.

    Quoting keeps ``-``, ``:``, ``*``, ``"`` and the words AND/OR/NOT/NEAR from being read as
    query syntax. SQLite ends an FTS5 query at a NUL, so a NUL is refused (400) rather than
    quoted; with that, no other text is a syntax error.
    """
    return " ".join('"' + word.replace('"', '""') + '"' for word in query_words(query))


def query_words(query: str) -> list[str]:
    """The words of a search query; a NUL or no words is a 400 (every search mode checks this)."""
    if "\0" in query:
        raise JobError("query must not contain a NUL character")
    words = query.split()
    if not words:
        raise JobError("query must not be empty")
    return words


def filter_sql(filters: dict) -> tuple[str, list]:
    """``AND ...`` clauses over ``e`` for ``kind``, ``source``, ``actor``, ``since``, ``until``.

    ``since`` and ``until`` must be RFC 3339 times (else 400). A bounded search only returns
    events whose ``ts`` is a normalized UTC time; one kept as the source wrote it never matches.
    """
    clauses, args = [], []
    for column in ("kind", "source", "actor"):
        if filters.get(column) is not None:
            clauses.append(f"e.{column} = ?")
            args.append(filters[column])
    bounds = [(name, op) for name, op in (("since", ">="), ("until", "<=")) if filters.get(name) is not None]
    for name, op in bounds:
        moment = utc_time(filters[name])
        if moment is None:
            raise JobError(f"{name} must be an RFC 3339 time, like 2026-12-11T09:00:00Z")
        clauses.append(f"e.ts {op} ?")
        args.append(moment)
    if bounds:
        clauses.append("e.ts GLOB ?")
        args.append(UTC_SHAPE)
    return "".join(f" AND {clause}" for clause in clauses), args


def search_fts(conn: sqlite3.Connection, query: str, limit: int, filters: dict) -> list[tuple[dict, float]]:
    """``(event, score)`` pairs, best first. Score is ``-bm25`` (higher is better); ties by id."""
    where, args = filter_sql(filters)
    columns = ", ".join(f"e.{c}" for c in EVENT_COLUMNS.split(", "))
    rows = conn.execute(
        f"""SELECT {columns}, bm25(events_fts) AS rank FROM events_fts
            JOIN events e ON e.id = events_fts.rowid
            WHERE events_fts MATCH ?{where}
            ORDER BY rank, e.id LIMIT ?""",
        [match_query(query), *args, limit]).fetchall()
    return [(record(row[:-1]), -row[-1]) for row in rows]
