"""SQLite job persistence on the hot root, shared with the worker CLI."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from src.shared.errors import JobError
from src.shared.paths import data_root

# #202: "extract" and "stitch" are the Round 10 dashboard job kinds; "frames" stays
# as a legacy alias for "extract" (normalized in Supervisor.enqueue).
KINDS = frozenset({"crawl", "frames", "extract", "stitch", "enrich", "embed", "train", "eval", "sweep", "asset", "retain"})
KIND_ALIASES = {"frames": "extract"}
# Overseer-only kinds. The first set also needs an explicit ``confirm: true`` on
# create; the dashboard kinds (extract/stitch, and the "frames" alias) are overseer-only
# but unconfirmed because the dashboard submits them directly.
CONFIRM_KINDS = frozenset({"train", "eval", "sweep", "asset", "retain"})
OVERSEER_KINDS = CONFIRM_KINDS | frozenset({"extract", "stitch"})
# Kinds whose payload gets dry_run=True unless the caller sends a boolean.
DRY_RUN_KINDS = frozenset({"crawl", "retain"})
TERMINAL = frozenset({"succeeded", "failed", "cancelled", "interrupted"})


def timestamp() -> str:
    return datetime.now(UTC).isoformat()


def hash_job_token(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def token_matches(token: str, token_hash: str | None) -> bool:
    if not token or not token_hash or not token.isascii():
        return False
    digest = hash_job_token(token)
    if len(digest) != len(token_hash):
        return False
    return hmac.compare_digest(digest, token_hash)


def database_path() -> Path:
    root = Path(os.environ.get("ROGUE_PLAY_HOT") or data_root() / "hot").expanduser().resolve()
    if root == root.parent:
        raise JobError("hot root must be a project directory")
    return root / "jobs.sqlite3"


class JobStore:
    def __init__(self, path: Path | None = None):
        self.path = (path or database_path()).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL,
                    state TEXT NOT NULL, priority INTEGER NOT NULL, created TEXT NOT NULL,
                    started TEXT, finished TEXT, error TEXT, gpu_request TEXT, gpu_lease TEXT,
                    suspect INTEGER NOT NULL DEFAULT 0,
                    result TEXT, progress REAL, status_text TEXT
                );
                CREATE INDEX IF NOT EXISTS jobs_queue ON jobs(state, priority DESC, created);
                CREATE TABLE IF NOT EXISTS worker_processes (
                    job_id TEXT PRIMARY KEY, pid INTEGER NOT NULL, identity TEXT,
                    token_hash TEXT
                );
            """)
            job_cols = {row["name"] for row in db.execute("PRAGMA table_info(jobs)")}
            if "suspect" not in job_cols:
                db.execute("ALTER TABLE jobs ADD COLUMN suspect INTEGER NOT NULL DEFAULT 0")
            for column, ddl in (("result", "TEXT"), ("progress", "REAL"), ("status_text", "TEXT")):
                if column not in job_cols:
                    db.execute(f"ALTER TABLE jobs ADD COLUMN {column} {ddl}")
            worker_cols = {row["name"] for row in db.execute("PRAGMA table_info(worker_processes)")}
            if "token_hash" not in worker_cols:
                db.execute("ALTER TABLE worker_processes ADD COLUMN token_hash TEXT")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def create(self, kind: str, payload: dict, priority: int, gpu_request: dict | None) -> dict:
        job_id = uuid.uuid4().hex
        with self.connect() as db:
            db.execute(
                "INSERT INTO jobs (id, kind, payload, state, priority, created, gpu_request) "
                "VALUES (?, ?, ?, 'queued', ?, ?, ?)",
                (job_id, kind, json.dumps(payload), priority, timestamp(),
                 json.dumps(gpu_request) if gpu_request is not None else None),
            )
        return self.get(job_id)

    def get(self, job_id: str) -> dict:
        with self.connect() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise JobError("pipeline job not found", 404)
        return self.decode(row)

    def list(self, state: str | None = None, *, limit: int | None = 200,
             newest_first: bool = False) -> list[dict]:
        sql = "SELECT * FROM jobs"
        params = []
        if state is not None:
            sql += " WHERE state=?"
            params.append(state)
        if newest_first:
            sql += " ORDER BY created DESC, rowid DESC"
        else:
            sql += " ORDER BY priority DESC, created, rowid"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)
        with self.connect() as db:
            return [self.decode(row) for row in db.execute(sql, params)]

    def update(self, job_id: str, **fields) -> None:
        allowed = {"state", "started", "finished", "error", "gpu_lease", "suspect",
                   "result", "progress", "status_text"}
        if not fields or not fields.keys() <= allowed:
            raise ValueError("invalid job update")
        if isinstance(fields.get("gpu_lease"), dict):
            fields["gpu_lease"] = json.dumps(fields["gpu_lease"])
        if fields.get("result") is not None:
            fields["result"] = json.dumps(fields["result"])
        if isinstance(fields.get("suspect"), bool):
            fields["suspect"] = int(fields["suspect"])
        with self.connect() as db:
            db.execute("UPDATE jobs SET " + ", ".join(f"{key}=?" for key in fields) + " WHERE id=?",
                       (*fields.values(), job_id))

    def worker_token_hash(self, job_id: str) -> str | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT token_hash FROM worker_processes WHERE job_id=?", (job_id,)
            ).fetchone()
        return None if row is None else row["token_hash"]

    @staticmethod
    def decode(row) -> dict:
        result = dict(row)
        for key in ("payload", "gpu_request", "gpu_lease", "result"):
            if result.get(key) is not None:
                try:
                    result[key] = json.loads(result[key])
                except ValueError:
                    result[key] = None
        for key in ("result", "progress", "status_text"):
            result.setdefault(key, None)
        result["suspect"] = bool(result.get("suspect"))
        return result
