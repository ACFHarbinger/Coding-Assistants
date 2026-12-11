"""The T1 ingesters: CA transcripts, CA bus and messages, Rogue Play JSONL buses, git history.

``ingest(kind, ...)`` is the one entry point. One call reads one named source in one
``BEGIN IMMEDIATE`` transaction: the new events and the source's cursor commit together, or
nothing does. Then the batch goes to the ``seams`` observers.

* **Idempotent.** Every event has a stable key (package docstring); a key already stored is
  counted as a duplicate and skipped.
* **Resumable.** ``max_events`` stops a run after that many new events; the cursor records where,
  and the next run goes on from there. ``rescan`` ignores the cursor and reads from the start
  (safe, since keys dedupe).
* **Deterministic.** Rows hold only what the source holds, so the same inputs give the same rows,
  in one run or several.

Cursors:

* ``ca_*``: ``{"created_at", "id"}`` of the last row read, in ``(created_at, id)`` order. A row
  committed after the read with an older ``created_at`` (a sync import, or a writer that stamped
  its row before a later-stamped one was read) is only seen by a ``rescan``.
* ``rp_bus``: ``{"offset"}``, the bytes of complete lines read. A partial last line waits for its
  newline. A file shorter than the offset is read again from 0. A line that is not a bus event
  is counted in ``skipped`` and passed over.
* ``git``: ``{"head", "done"}``, the commit listed and how many entries of its
  ``git log --reverse --topo-order`` were read. When ``HEAD`` moves, the whole new listing is
  read again (keys dedupe).

Hub tables are read with plain ``SELECT``s through ``open_hub()``; nothing is written to hub.db.
Captures and bus entries are never rewritten once stored. A message's ``body`` can be edited
(``PATCH /ca/messages/{id}``), so a message's key ends in a hash of what T1 copies from it: an
edit is a new event (the old text stays, as T1 keeps what happened) and the same text always has
the same key, whichever data root ingests it. An edit leaves ``created_at`` alone, so only a
``rescan`` finds it. ``status`` and ``acked_at`` are not copied: their changes add nothing. A capture also
posts a message, so a captured turn appears twice: once as ``ca_captures`` (with
``refs.message_id``) and once as ``ca_messages``.
"""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field

from src.agents import serde_json
from src.agents.episodic import seams, store
from src.agents.store import StoreError, open_hub
from src.agents.store.hub import Hub
from src.shared.errors import JobError

HUB_KINDS = ("ca_captures", "ca_bus", "ca_messages")
PATH_KINDS = ("rp_bus", "git")
HUB_LOCATION = "hub.db"
DEFAULT_SOURCES = {"ca_captures": "ca-captures", "ca_bus": "ca-bus", "ca_messages": "ca-messages",
                   "rp_bus": "rp-bus"}
HUB_PAGE = 500
GIT_TIMEOUT = 120.0
RP_EVENT_ID = re.compile(r"ev-[a-z0-9][a-z0-9_-]{3,47}")
RP_FIELDS = ("id", "ts", "from", "type", "title", "task", "body")  # columns; the rest go to refs


@dataclass
class Batch:
    """What one ingest run did."""

    cursor: dict
    scanned: int = 0
    duplicates: int = 0
    skipped: int = 0
    more: bool = False
    added: list[dict] = field(default_factory=list)


def _drop_none(values: dict) -> dict:
    return {key: value for key, value in values.items() if value is not None}


class _Inserter:
    """Inserts a source's events, counts them and stops at the cap."""

    def __init__(self, conn: sqlite3.Connection, kind: str, source: str, batch: Batch, cap: int | None) -> None:
        self.conn, self.kind, self.source, self.batch, self.cap = conn, kind, source, batch, cap

    def full(self) -> bool:
        return self.cap is not None and len(self.batch.added) >= self.cap

    def add(self, native_id: str, **fields: object) -> None:
        self.batch.scanned += 1
        added = store.insert_event(self.conn, key=f"{self.kind}:{native_id}", kind=self.kind,
                                   source=self.source, **fields)  # type: ignore[arg-type]
        if added is None:
            self.batch.duplicates += 1
        else:
            self.batch.added.append(added)


# ---------------------------------------------------------------------------- CA hub tables

HUB_TABLES = {
    "ca_captures": ("harness_captures", "id, harness, agent_id, session_id, message_id, body, created_at"),
    "ca_bus": ("bus_entries", "id, agent, topic, body, created_at, issue_ref, task_id"),
    "ca_messages": ("messages", "id, from_agent, to_agent, workspace_path, task_id, kind, subject, body, created_at"),
}


def read_hub_rows(hub: Hub, kind: str, after: tuple[str, str] | None, limit: int) -> list[sqlite3.Row]:
    """Up to ``limit`` rows of ``kind``'s table after ``(created_at, id)``, in that order.

    Read-only SQL on the hub's own schema. Lane P8 owns ``harness_captures`` and has no list
    function yet; when it adds one, ``capture_reader`` should call it.
    """
    table, columns = HUB_TABLES[kind]
    hub.conn.row_factory = sqlite3.Row
    if after is None:
        return hub.conn.execute(
            f"SELECT {columns} FROM {table} ORDER BY created_at, id LIMIT ?", (limit,)).fetchall()
    return hub.conn.execute(
        f"""SELECT {columns} FROM {table} WHERE created_at > ? OR (created_at = ? AND id > ?)
            ORDER BY created_at, id LIMIT ?""", (after[0], after[0], after[1], limit)).fetchall()


# The seam for transcript captures (lane P8's table): swap in P8's reader when it exists.
capture_reader: Callable[[Hub, str, tuple[str, str] | None, int], list] = read_hub_rows


def _hub_fields(kind: str, row: sqlite3.Row) -> dict:
    if kind == "ca_captures":
        return {"ts": row["created_at"], "actor": row["agent_id"], "type": "capture", "body": row["body"],
                "refs": _drop_none({"harness": row["harness"], "session_id": row["session_id"],
                                    "message_id": row["message_id"]})}
    if kind == "ca_bus":  # mapped onto the RP envelope as plan §6 says
        return {"ts": row["created_at"], "actor": row["agent"], "type": row["topic"], "task": row["task_id"],
                "body": row["body"], "refs": {"refs": {"issue": row["issue_ref"]}} if row["issue_ref"] else {}}
    return {"ts": row["created_at"], "actor": row["from_agent"], "type": row["kind"], "task": row["task_id"],
            "title": row["subject"], "body": row["body"],
            "refs": _drop_none({"to": row["to_agent"], "workspace": row["workspace_path"]})}


def message_version(fields: dict) -> str:
    """The first 16 hex digits of the SHA-256 of a message's copied fields (canonical JSON)."""
    return hashlib.sha256(store.canonical_json(fields).encode("utf-8")).hexdigest()[:16]


def _ingest_hub(conn: sqlite3.Connection, kind: str, name: str, _location: str, cursor: dict,
                cap: int | None) -> Batch:
    batch = Batch(cursor=dict(cursor))
    inserter = _Inserter(conn, kind, name, batch, cap)
    after = None
    if isinstance(cursor.get("created_at"), str) and isinstance(cursor.get("id"), str):
        after = (cursor["created_at"], cursor["id"])
    reader = capture_reader if kind == "ca_captures" else read_hub_rows
    try:
        with open_hub() as hub:
            while True:
                if inserter.full():
                    batch.more = bool(reader(hub, kind, after, 1))
                    break
                rows = reader(hub, kind, after, HUB_PAGE)
                for row in rows:
                    if inserter.full():
                        batch.more = True
                        break
                    fields = _hub_fields(kind, row)
                    native = f"{row['id']}:{message_version(fields)}" if kind == "ca_messages" else row["id"]
                    inserter.add(native, **fields)
                    after = (row["created_at"], row["id"])
                    batch.cursor = {"created_at": after[0], "id": after[1]}
                if batch.more or len(rows) < HUB_PAGE:
                    break
    except StoreError as err:
        raise err.job_error() from err
    return batch


# ---------------------------------------------------------------------------- Rogue Play JSONL bus


def _rp_fields(line: bytes) -> tuple[str, dict] | None:
    """``(event id, columns)`` for one bus line, or None when it is not a bus event."""
    try:
        value = serde_json.loads_bytes(line)
    except ValueError:
        return None
    if not isinstance(value, dict):
        return None
    if not (isinstance(value.get("id"), str) and RP_EVENT_ID.fullmatch(value["id"])):
        return None
    if not all(isinstance(value.get(key), str) for key in ("ts", "from", "type", "body")):
        return None
    if not all(value.get(key) is None or isinstance(value[key], str) for key in ("title", "task")):
        return None
    refs = {key: item for key, item in value.items() if key not in RP_FIELDS}
    return value["id"], {"ts": value["ts"], "actor": value["from"], "type": value["type"],
                         "task": value.get("task"), "title": value.get("title"), "body": value["body"],
                         "refs": refs}


def _ingest_rp_bus(conn: sqlite3.Connection, kind: str, name: str, location: str, cursor: dict,
                   cap: int | None) -> Batch:
    offset = cursor.get("offset", 0)
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        offset = 0
    batch = Batch(cursor={"offset": offset})
    inserter = _Inserter(conn, kind, name, batch, cap)
    try:
        with open(location, "rb") as handle:
            if offset > os.fstat(handle.fileno()).st_size:
                offset = 0  # the file was replaced or cut: read it again (keys dedupe)
            handle.seek(offset)
            while True:
                line = handle.readline()
                if not line.endswith(b"\n"):
                    break  # end of file, or a line still being written
                if inserter.full():
                    batch.more = True
                    break
                offset += len(line)
                text = line[:-2] if line.endswith(b"\r\n") else line[:-1]
                if text.strip():
                    parsed = _rp_fields(text)
                    if parsed is None:
                        batch.skipped += 1
                    else:
                        inserter.add(parsed[0], **parsed[1])
                batch.cursor = {"offset": offset}
    except OSError as exc:
        raise JobError(f"cannot read {location}: {exc.strerror or exc}") from exc
    return batch


# ---------------------------------------------------------------------------- git history

GIT_FORMAT = "%H%x1f%P%x1f%an%x1f%ae%x1f%aI%x1f%cn%x1f%ce%x1f%cI%x1f%B"


def _git_env(repo: str) -> dict[str, str]:
    """No ``GIT_*`` from the server's environment, no user or system config, fixed locale.

    The ceiling is the repo's parent, so a path inside some other repository is not taken for it.
    """
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0",
                "GIT_OPTIONAL_LOCKS": "0", "GIT_CEILING_DIRECTORIES": os.path.dirname(repo) or os.sep,
                "LC_ALL": "C", "LANG": "C", "TZ": "UTC"})
    return env


def run_git(repo: str, *args: str) -> subprocess.CompletedProcess[bytes]:
    """``git -C repo <args>`` with fixed options; no shell."""
    command = ["git", "--no-pager", "-c", "core.fsmonitor=false", "-c", "log.showSignature=false",
               "-c", "core.hooksPath=" + os.devnull, "-C", repo, *args]
    try:
        return subprocess.run(command, env=_git_env(repo), stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=GIT_TIMEOUT, check=False)
    except FileNotFoundError as exc:
        raise JobError("git is not installed", 503) from exc
    except subprocess.TimeoutExpired as exc:
        raise JobError(f"git log timed out after {GIT_TIMEOUT:g} s", 504) from exc
    except OSError as exc:
        raise JobError(f"git could not start ({type(exc).__name__})", 503) from exc


def git_head(repo: str) -> str | None:
    """The commit ``HEAD`` names; None for a repository with no commits. Not a repository is a 400."""
    if run_git(repo, "rev-parse", "--git-dir").returncode != 0:
        raise JobError(f"not a git repository: {repo}")
    done = run_git(repo, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    if done.returncode != 0:
        return None
    return done.stdout.decode("ascii", "replace").strip()


def git_log(repo: str, head: str) -> list[dict]:
    """Every commit reachable from ``head``, parents before children (``--reverse --topo-order``)."""
    done = run_git(repo, "log", "--reverse", "--topo-order", "-z", "--no-color", "--no-show-signature",
                   "--no-mailmap", "--encoding=UTF-8", f"--format={GIT_FORMAT}", head, "--")
    if done.returncode != 0:
        detail = done.stderr.decode("utf-8", "replace").strip().splitlines()
        raise JobError(f"git log failed: {detail[0] if detail else done.returncode}", 500)
    commits = []
    for raw in done.stdout.split(b"\0"):
        if not raw.strip():
            continue
        parts = raw.decode("utf-8", "replace").split("\x1f", 8)
        if len(parts) != 9:
            raise JobError("git log sent a record it should not have", 500)
        sha, parents, author, author_email, authored, committer, committer_email, committed, message = parts
        message = message.rstrip("\n")
        commits.append({"sha": sha.strip(), "parents": parents.split(), "author": author,
                        "author_email": author_email, "authored": authored, "committer": committer,
                        "committer_email": committer_email, "committed": committed, "message": message})
    return commits


def _ingest_git(conn: sqlite3.Connection, kind: str, name: str, location: str, cursor: dict,
                cap: int | None) -> Batch:
    head = git_head(location)
    batch = Batch(cursor={"head": head, "done": 0})
    if head is None:
        return batch
    commits = git_log(location, head)
    start = 0
    if cursor.get("head") == head and isinstance(cursor.get("done"), int) and not isinstance(cursor["done"], bool):
        start = min(max(cursor["done"], 0), len(commits))
    inserter = _Inserter(conn, kind, name, batch, cap)
    batch.cursor = {"head": head, "done": start}
    for index in range(start, len(commits)):
        if inserter.full():
            batch.more = True
            break
        commit = commits[index]
        inserter.add(commit["sha"], ts=commit["authored"], actor=commit["author"], type="commit",
                     title=commit["message"].split("\n", 1)[0], body=commit["message"],
                     refs={"author_email": commit["author_email"], "committer": commit["committer"],
                           "committer_email": commit["committer_email"], "committed": commit["committed"],
                           "parents": commit["parents"]})
        batch.cursor = {"head": head, "done": index + 1}
    return batch


# ---------------------------------------------------------------------------- the entry point

INGESTERS: dict[str, Callable[[sqlite3.Connection, str, str, str, dict, int | None], Batch]] = {
    "ca_captures": _ingest_hub, "ca_bus": _ingest_hub, "ca_messages": _ingest_hub,
    "rp_bus": _ingest_rp_bus, "git": _ingest_git,
}


def _location(kind: str, path: str | None) -> str:
    if kind in HUB_KINDS:
        if path is not None:
            raise JobError(f"{kind} reads hub.db and takes no path")
        return HUB_LOCATION
    if path is None:
        raise JobError(f"{kind} needs a path")
    if "\0" in path or not os.path.isabs(path):
        raise JobError("path must be an absolute path")
    location = os.path.normpath(path)
    if kind == "rp_bus" and not os.path.isfile(location):
        raise JobError(f"no such file: {location}")
    if kind == "git" and not os.path.isdir(location):
        raise JobError(f"no such directory: {location}")
    return location


def default_source(kind: str, location: str) -> str:
    if kind in DEFAULT_SOURCES:
        return DEFAULT_SOURCES[kind]
    base = re.sub(r"[^A-Za-z0-9_.-]", "-", os.path.basename(location.rstrip(os.sep)))
    return f"git-{base}"[:128] if base else "git"


def ingest(kind: str, *, path: str | None = None, source: str | None = None, max_events: int | None = None,
           rescan: bool = False, db: os.PathLike | None = None) -> dict:
    """Read one source into the episodic store; returns what the run did."""
    if kind not in INGESTERS:
        raise JobError(f"kind must be one of {', '.join(store.KINDS)}")
    if max_events is not None and (isinstance(max_events, bool) or not isinstance(max_events, int)
                                   or max_events < 1):
        raise JobError("max_events must be a whole number, 1 or more")
    location = _location(kind, path)
    name = source if source is not None else default_source(kind, location)
    with store.opened(db) as conn:  # type: ignore[arg-type]
        with store.transaction(conn):
            found = store.source(conn, name, kind, location)
            batch = INGESTERS[kind](conn, kind, name, location, {} if rescan else found["cursor"], max_events)
            store.save_cursor(conn, name, batch.cursor, len(batch.added))
        total = found["events"] + len(batch.added)
    seams.notify(batch.added)
    return {"source": name, "kind": kind, "scanned": batch.scanned, "added": len(batch.added),
            "duplicates": batch.duplicates, "skipped": batch.skipped, "more": batch.more,
            "cursor": batch.cursor, "events": total}
