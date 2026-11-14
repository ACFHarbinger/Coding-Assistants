"""SQLite job persistence on the hot root, shared with the worker CLI."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from src.artlab.jobs import JobError, data_root

KINDS = frozenset({"crawl", "frames", "enrich", "train", "eval", "sweep", "asset"})
OWNER_KINDS = frozenset({"train", "eval", "sweep", "asset"})
TERMINAL = frozenset({"succeeded", "failed", "cancelled", "interrupted"})


def timestamp() -> str:
    return datetime.now(UTC).isoformat()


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
                    started TEXT, finished TEXT, error TEXT, gpu_request TEXT, gpu_lease TEXT
                );
                CREATE INDEX IF NOT EXISTS jobs_queue ON jobs(state, priority DESC, created);
                CREATE TABLE IF NOT EXISTS worker_processes (
                    job_id TEXT PRIMARY KEY, pid INTEGER NOT NULL, identity TEXT
                );
            """)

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
            db.execute("INSERT INTO jobs VALUES (?, ?, ?, 'queued', ?, ?, NULL, NULL, NULL, ?, NULL)",
                       (job_id, kind, json.dumps(payload), priority, timestamp(),
                        json.dumps(gpu_request) if gpu_request is not None else None))
        return self.get(job_id)

    def get(self, job_id: str) -> dict:
        with self.connect() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise JobError("pipeline job not found", 404)
        return self.decode(row)

    def list(self, state: str | None = None, *, limit: int | None = 200) -> list[dict]:
        sql = "SELECT * FROM jobs"
        params = []
        if state is not None:
            sql += " WHERE state=?"
            params.append(state)
        sql += " ORDER BY priority DESC, created, rowid"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)
        with self.connect() as db:
            return [self.decode(row) for row in db.execute(sql, params)]

    def update(self, job_id: str, **fields) -> None:
        allowed = {"state", "started", "finished", "error", "gpu_lease"}
        if not fields or not fields.keys() <= allowed:
            raise ValueError("invalid job update")
        if isinstance(fields.get("gpu_lease"), dict):
            fields["gpu_lease"] = json.dumps(fields["gpu_lease"])
        with self.connect() as db:
            db.execute("UPDATE jobs SET " + ", ".join(f"{key}=?" for key in fields) + " WHERE id=?",
                       (*fields.values(), job_id))

    @staticmethod
    def decode(row) -> dict:
        result = dict(row)
        for key in ("payload", "gpu_request", "gpu_lease"):
            if result[key] is not None:
                result[key] = json.loads(result[key])
        return result
