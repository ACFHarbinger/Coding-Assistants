"""Fixture inputs the episodic tests share (no tests here).

Everything is written into temp dirs: a small RP JSONL bus, fixed hub.db rows and a git repo
built with fixed names and dates. Nothing reads the live RP bus, CA data or a real repo.
"""

from __future__ import annotations

import os
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents import events
from src.agents.episodic import ingest
from src.agents.store import open_hub

RP_BUS_LINES = [
    '{"id":"ev-cross-0001","ts":"2026-12-09T17:15:00Z","from":"cross","type":"task","title":"Ship the T1 store",'
    '"task":"m1-episodic","body":"Build the **episodic** store with FTS5.","refs":{"branch":"agent/m1"}}',
    '{"id":"ev-kimi-0002","ts":"2026-12-09T18:16:00+01:00","from":"kimi","type":"claim","task":"m1-episodic",'
    '"to":["claude"],"body":"I take the git ingester."}',
    "this line is not JSON",
    '{"id":"ev-claude-0003","ts":"2026-12-09T17:20:30.5Z","from":"claude","type":"result","title":null,'
    '"task":null,"body":"Déjà vu: the replay was byte-identical.","refs":{"commit":"abc123","files":["a.py"]}}',
    '{"id":"bad id","ts":"2026-12-09T17:21:00Z","from":"x","type":"note","body":"wrong id"}',
    "",
    '{"id":"ev-cross-0001","ts":"2026-12-09T17:15:00Z","from":"cross","type":"task","body":"a repeat of the first id"}',
    '{"id":"ev-mistral-0004","ts":"2026-12-09T17:30:00Z","from":"mistral","type":"question","body":"Is NaN allowed? '
    'No: serde_json refuses it.","options":[{"key":"y","label":"Yes"}],"reply_to":"ev-cross-0001"}',
]

HUB_ROWS = {
    "bus_entries": [
        ("b-0001", "claude", "log", "Started the episodic lane", "2026-12-11T09:00:00+00:00", None, "m1"),
        ("b-0002", "kimi", "status", "Reviewing the ingest cursors", "2026-12-11T09:05:00.250+00:00", "#42", None),
        ("b-0003", "claude", "log", "Same second, later id", "2026-12-11T09:05:00.250+00:00", None, None),
        ("b-0000", "cross", "decision", "Same second, earlier id", "2026-12-11T09:05:00.250+00:00", None, "m1"),
    ],
    "messages": [
        ("m-0001", "cross", "claude", "/work/ca", "m1", "message", "pending", "Kickoff",
         "Please build the T1 store", "2026-12-11T08:00:00+00:00", None),
        ("m-0002", "claude", "cross", None, None, "reply", "acked", None,
         "On it: FTS5 plus vectors", "2026-12-11T08:01:00+00:00", "2026-12-11T08:02:00+00:00"),
    ],
    "harness_captures": [
        ("c-0001", "claude", "claude", "s-1", "hash-1", "m-0002", "Captured assistant turn about tokenizers",
         "2026-12-11T08:01:00+00:00"),
        ("c-0002", "codex", "codex", None, "hash-2", None, "A turn with no session", "2026-12-11T08:03:00+00:00"),
    ],
}

INSERTS = {
    "bus_entries": "INSERT INTO bus_entries(id, agent, topic, body, created_at, issue_ref, task_id) "
                   "VALUES (?, ?, ?, ?, ?, ?, ?)",
    "messages": "INSERT INTO messages(id, from_agent, to_agent, workspace_path, task_id, kind, status, subject, "
                "body, created_at, acked_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    "harness_captures": "INSERT INTO harness_captures(id, harness, agent_id, session_id, content_hash, "
                        "message_id, body, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
}

COMMITS = [
    # (branch to be on, file, text, message, author date)
    ("main", "a.txt", "one\n", "Add a\n\nThe first commit.", "2026-12-01T10:00:00+02:00"),
    ("main", "b.txt", "two\n", "Add b", "2026-12-01T11:00:00+00:00"),
    ("side", "c.txt", "three\n", "Side work on c\n\nWith ünïcode.", "2026-12-01T12:00:00+00:00"),
    ("main", "d.txt", "four\n", "Add d", "2026-12-01T12:30:00+00:00"),
]


def write_rp_bus(path: Path, lines: list[str] = RP_BUS_LINES, partial: str | None = None) -> Path:
    text = "".join(line + "\n" for line in lines) + (partial or "")
    path.write_bytes(text.encode("utf-8"))
    return path


def seed_hub(rows: dict = HUB_ROWS) -> None:
    with open_hub() as hub:
        for table, values in rows.items():
            hub.conn.executemany(INSERTS[table], values)


def _git_env(date: str) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "LC_ALL": "C", "TZ": "UTC",
                "GIT_AUTHOR_NAME": "Ada Tester", "GIT_AUTHOR_EMAIL": "ada@example.invalid",
                "GIT_COMMITTER_NAME": "Cy Committer", "GIT_COMMITTER_EMAIL": "cy@example.invalid",
                "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date})
    return env


def git(repo: Path, *args: str, date: str = "2026-12-01T00:00:00+00:00") -> str:
    done = subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", "-C", str(repo),
                           *args], env=_git_env(date), capture_output=True, text=True, check=True, timeout=60)
    return done.stdout


def make_repo(repo: Path, commits: list[tuple] = COMMITS, merge: bool = True) -> Path:
    """A repo with a side branch merged into main, every name and date fixed."""
    repo.mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q", "-b", "main")
    current, made = "main", {"main"}
    for branch, name, text, message, date in commits:
        if branch != current:
            git(repo, "checkout", "-q", *(() if branch in made else ("-b",)), branch)
            made.add(branch)
            current = branch
        (repo / name).write_text(text, encoding="utf-8")
        git(repo, "add", name)
        git(repo, "commit", "-q", "-m", message, date=date)
    if merge:
        git(repo, "merge", "-q", "--no-ff", "-m", "Merge side into main", "side", date="2026-12-01T13:00:00+00:00")
    return repo


def add_commit(repo: Path, name: str, message: str, date: str) -> None:
    (repo / name).write_text(message + "\n", encoding="utf-8")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", message, date=date)


def dump(db: Path) -> dict[str, list[tuple]]:
    """The episodic rows in a fixed order: what must be byte-identical between runs."""
    conn = sqlite3.connect(db)
    try:
        return {
            "meta": conn.execute("SELECT * FROM meta ORDER BY key").fetchall(),
            "events": conn.execute("SELECT * FROM events ORDER BY id").fetchall(),
            "vectors": conn.execute("SELECT * FROM vectors ORDER BY event_id, model").fetchall(),
            "sources": conn.execute("SELECT * FROM sources ORDER BY name").fetchall(),
        }
    finally:
        conn.close()


def full_dump(db: Path) -> list[str]:
    """Every statement of ``iterdump``, FTS5 shadow tables included."""
    conn = sqlite3.connect(db)
    try:
        return list(conn.iterdump())
    finally:
        conn.close()


class EpisodicHome(unittest.TestCase):
    """A fresh CA_HOME per test, a shared inputs dir, and the test-hash embedder."""

    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-episodic-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        self.use_home("home")
        events.reset()

    def use_home(self, name: str) -> Path:
        """Point CA_HOME at ``<root>/<name>`` (made fresh) and return it."""
        home = self.root / name
        home.mkdir(exist_ok=True)
        (self.root / "models").mkdir(exist_ok=True)
        env = {"CA_HOME": str(home), "CA_MEMORY_EMBEDDER": "test-hash",
               "CA_MEMORY_MODEL_DIR": str(self.root / "models")}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.home = home
        return home

    @property
    def db(self) -> Path:
        return self.home / "episodic.db"

    def ingest_all(self, bus: Path, repo: Path, max_events: int | None = None,
                   order: tuple[str, ...] = ("ca_captures", "ca_bus", "ca_messages", "rp_bus", "git")) -> None:
        """Every source; with ``max_events``, run each until its cursor says there is no more."""
        paths = {"rp_bus": str(bus), "git": str(repo)}
        names = {"git": "git-repo"}
        for kind in order:
            while True:
                result = ingest.ingest(kind, path=paths.get(kind), source=names.get(kind), max_events=max_events)
                if not result["more"]:
                    break
