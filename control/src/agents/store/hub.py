"""Opening hub.db: pragmas, the schema-version gate and the migration (``HubStore::open``).

The control server is threaded and a ``sqlite3.Connection`` must not be shared between
threads, so every request opens its own ``Hub`` and closes it::

    with open_hub() as hub:
        return agents.list_agents(hub)

Rust runs the whole migration on every open. Here it runs on the first open of a hub.db
file in this process (and again if its version row is not current); later opens only
check the schema version.
"""

from __future__ import annotations

import os
import sqlite3
import threading
from pathlib import Path

from src.agents import paths
from src.agents.store import schema
from src.agents.store.errors import StoreError
from src.agents.store.text import parse_i64

# Sub-directories HubStore::open creates beside hub.db.
DATA_SUBDIRS = ("journals", "markdown", "wake", "attachments")
BUSY_TIMEOUT_MS = 5000

_migrated: set[tuple[int, int]] = set()  # (st_dev, st_ino) of each hub.db migrated here
_migrate_lock = threading.Lock()


class Hub:
    """One open hub.db connection and its data dir. Use one per request or thread.

    As a context manager it closes the connection, and turns a ``sqlite3.Error`` into
    ``StoreError("sqlite", ...)``, which reads like Rust's ``sqlite: <message>``.
    """

    def __init__(self, conn: sqlite3.Connection, data_dir: Path) -> None:
        self.conn = conn
        self.data_dir = data_dir

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> Hub:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
        if isinstance(exc, sqlite3.Error):
            raise StoreError("sqlite", str(exc)) from exc


def connect(db: Path) -> sqlite3.Connection:
    """A connection with the pragmas ``HubStore::open`` applies.

    Busy timeout 5 s, foreign keys on, WAL journal. Autocommit (``isolation_level=None``),
    as rusqlite: callers that need a transaction issue ``BEGIN`` themselves.
    """
    try:
        conn = sqlite3.connect(db, timeout=BUSY_TIMEOUT_MS / 1000, isolation_level=None)
    except sqlite3.Error as exc:
        exc.add_note(_OPEN_FAILED)  # sqlite3_open_v2 itself failed (see _open_error_text)
        raise
    try:
        conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL").fetchone()
    except BaseException:
        conn.close()
        raise
    return conn


_OPEN_FAILED = "sqlite3_open_v2 failed"
_SQLITE_CANTOPEN = 14


def _open_error_text(exc: sqlite3.Error, data_dir: object, root: Path) -> str:
    """rusqlite 0.41's ``open_with_flags``: a ``CANTOPEN`` from ``sqlite3_open_v2`` names the path
    (``unable to open database file: <home>/hub.db``), the home joined as given."""
    code = getattr(exc, "sqlite_errorcode", None)
    if _OPEN_FAILED not in getattr(exc, "__notes__", ()) or code is None or code & 0xFF != _SQLITE_CANTOPEN:
        return str(exc)
    home = os.fspath(data_dir) if data_dir is not None else str(root)
    return f"{exc}: {os.path.join(home, 'hub.db')}"


def stored_schema_version(conn: sqlite3.Connection) -> str | None:
    """``meta.schema_version`` as stored, or None when the table or the row is missing."""
    has_meta = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'meta'").fetchone()
    if not has_meta:
        return None
    row = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return None if row is None else row[0]


def check_schema_version(conn: sqlite3.Connection) -> None:
    """Refuse a hub.db this code does not understand, before anything writes to it.

    A missing or older version is fine: the migration raises it to ``SCHEMA_VERSION``, as
    Rust does. A newer version is refused; Rust keeps it and carries on, which lets an old
    build write into a newer schema. A value that is not an integer is refused too (Rust's
    open fails on it with ``UNIQUE constraint failed: meta.key``).
    """
    raw = stored_schema_version(conn)
    if raw is None:
        return
    version = parse_i64(raw) if isinstance(raw, str) else None
    if version is None:
        raise StoreError("schema", f"schema_version {raw!r} is not a number")
    if version > schema.SCHEMA_VERSION:
        raise StoreError(
            "schema",
            f"schema_version {version} is newer than this CA control supports "
            f"({schema.SCHEMA_VERSION}); update CA control to open it",
        )


def hub_schema_version(conn: sqlite3.Connection) -> int:
    """``HubStore::hub_schema_version``."""
    raw = stored_schema_version(conn)
    version = parse_i64(raw) if isinstance(raw, str) else None
    if version is None:
        raise StoreError("invalid", "hub schema_version missing")
    return version


def migrate(hub: Hub) -> None:
    """``HubStore::migrate`` without vec0: tables, the version row, then the seeds.

    Skipped, for the memory worker (``schema.add_memory_vectors``): creating
    ``memory_vectors`` and the ``meta.embedding_model`` marker with its re-embed. Python
    never drops or touches an existing ``memory_vectors``.
    """
    from src.agents.store import seed  # seed uses agents, which imports this module

    conn = hub.conn
    schema.create_tables(conn)
    raw = stored_schema_version(conn)
    version = parse_i64(raw) if isinstance(raw, str) else None
    if raw is None:
        conn.execute(
            "INSERT INTO meta(key, value) VALUES ('schema_version', ?)", (str(schema.SCHEMA_VERSION),)
        )
    elif version is not None and version < schema.SCHEMA_VERSION:
        conn.execute(
            "UPDATE meta SET value = ? WHERE key = 'schema_version'", (str(schema.SCHEMA_VERSION),)
        )
    seed.seed_identities_and_roster(hub)
    seed.seed_default_channels(hub)
    seed.ensure_builtin_roles(hub)
    seed.ensure_starter_role_defaults(hub)


def _file_key(db: Path) -> tuple[int, int]:
    st = os.stat(db)
    return st.st_dev, st.st_ino


def open_hub(data_dir: Path | str | None = None) -> Hub:
    """Open (and on first use create and migrate) ``<data_dir>/hub.db``.

    ``data_dir`` defaults to ``paths.data_root()`` (``CA_HOME``, else
    ``$ROGUE_PLAY_DATA/ca``). Creates the data dir and the sub-directories Rust creates.
    """
    root = Path(data_dir) if data_dir is not None else paths.data_root()
    try:
        for sub in ("", *DATA_SUBDIRS):
            (root / sub).mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise StoreError("io", str(exc)) from exc
    db = root / "hub.db"
    try:
        conn = connect(db)
    except sqlite3.Error as exc:
        raise StoreError("sqlite", _open_error_text(exc, data_dir, root)) from exc
    hub = Hub(conn, root)
    try:
        check_schema_version(conn)
        key = _file_key(db)
        # A new file can reuse a deleted file's inode, so a cached key also needs the
        # current version stored before the migration is skipped.
        current = str(schema.SCHEMA_VERSION)
        if key not in _migrated or stored_schema_version(conn) != current:
            with _migrate_lock:
                migrate(hub)
                _migrated.add(key)
    except sqlite3.Error as exc:
        conn.close()
        raise StoreError("sqlite", str(exc)) from exc
    except BaseException:
        conn.close()
        raise
    return hub
