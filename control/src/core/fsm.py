"""Explicit state machines with an append-only, hash-chained transition log.

A :class:`Machine` is a transition table: every legal ``from -> to`` edge is listed, terminal
states have no exits, and :meth:`Machine.advance` raises :class:`IllegalTransition` for
anything else. The style follows the task board (``dashboard/overseer/tasks.py``: ``_TRANSITIONS``
as ``dict[state, set[state]]``) and the cloud plane (``pipeline/src/core/interfaces/cloud.py``:
``TRANSITIONS`` plus ``check_transition`` raising ``TransitionError``).

A :class:`TransitionLog` appends one JSON line per record::

    {"seq", "kind", "machine", "entity", "from", "to", "at", "meta", "prev_hash", "hash"}

Two optional keys, ``event`` and ``actor``, are present only when set; a record without
them is byte-identical to the original format.

``kind`` is ``"transition"`` for an accepted change and ``"refused"`` for an illegal one
that the caller refused and wanted on the record. ``hash`` is the sha256 of the canonical
JSON (sorted keys, no spaces, UTF-8) of the record without ``hash``; ``prev_hash`` is the
previous line's ``hash`` (``GENESIS`` for the first line), so editing, deleting or
reordering a line breaks the chain and :func:`verify` names the first broken line.
Dropping lines from the *end* of the file cannot be seen from the file alone; compare the
head hash with one recorded elsewhere for that.

Appends are thread-safe (one lock per log object) and process-safe (``fcntl.flock`` on the
file; the previous hash is read back from the file's last line under that lock, so two
writers never fork the chain). Nothing touches the disk until the first append.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import threading
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

GENESIS = "0" * 64
KINDS = ("transition", "refused")


class IllegalTransition(ValueError):
    """``from -> to`` is not an edge of the machine's table."""

    def __init__(self, machine: str, current: str | None, new: str) -> None:
        super().__init__(f"{machine}: illegal transition {current} -> {new}")
        self.machine = machine
        self.current = current
        self.new = new


@dataclass(frozen=True)
class TransitionRecord:
    machine: str
    entity: str | None
    from_state: str | None
    to_state: str
    at: float
    meta: dict = field(default_factory=dict)
    event: str | None = None  # which event moved the machine (optional, verification W2)
    actor: str | None = None  # who applied it (optional)


class Machine:
    """A named transition table.

    ``transitions`` maps each state to the states it may move to. Every state must be a
    key (terminal states map to an empty set), every target must be a state, and the
    terminal states are exactly the ones with no exits.
    """

    def __init__(self, name: str, states: Iterable[str], initial: str, terminal: Iterable[str],
                 transitions: Mapping[str, Iterable[str]]) -> None:
        self.name = name
        self.states = frozenset(states)
        self.initial = initial
        self.terminal = frozenset(terminal)
        self.transitions = {s: frozenset(t) for s, t in transitions.items()}
        if initial not in self.states:
            raise ValueError(f"{name}: initial state {initial!r} is not a state")
        if not self.terminal <= self.states:
            raise ValueError(f"{name}: terminal states {sorted(self.terminal - self.states)} are not states")
        if set(self.transitions) != self.states:
            raise ValueError(f"{name}: the table must list every state exactly once")
        for src, targets in self.transitions.items():
            if not targets <= self.states:
                raise ValueError(f"{name}: {src} -> {sorted(targets - self.states)} are not states")
            if src in targets:
                raise ValueError(f"{name}: self-loop on {src}; a same-state write is not a transition")
            if (src in self.terminal) != (not targets):
                raise ValueError(f"{name}: {src} must be terminal if and only if it has no exits")

    def legal(self, current: str | None, new: str) -> bool:
        """``current=None`` means the entity is being created: only ``initial`` is legal."""
        if current is None:
            return new == self.initial
        return new in self.transitions.get(current, frozenset())

    def check(self, current: str | None, new: str) -> None:
        if not self.legal(current, new):
            raise IllegalTransition(self.name, current, new)

    def advance(self, current: str | None, new: str, *, entity: str | None = None,
                event: str | None = None, actor: str | None = None,
                **meta: Any) -> TransitionRecord:
        """Validate ``current -> new`` and return the record to log; raise if illegal."""
        self.check(current, new)
        return TransitionRecord(self.name, entity, current, new, time.time(), dict(meta),
                                event, actor)

    def edges(self) -> list[tuple[str, str]]:
        return sorted((s, t) for s, targets in self.transitions.items() for t in targets)

    def mermaid(self) -> str:
        """The table as a Mermaid ``stateDiagram-v2`` (generated, never hand-edited)."""
        lines = ["stateDiagram-v2", f"    [*] --> {self.initial}"]
        lines += [f"    {s} --> {t}" for s, t in self.edges()]
        lines += [f"    {s} --> [*]" for s in sorted(self.terminal)]
        return "\n".join(lines)


# --------------------------------------------------------------------- log

def _canonical(obj: Mapping) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def record_hash(record: Mapping) -> str:
    """sha256 of the canonical JSON of ``record`` without its ``hash`` key."""
    return hashlib.sha256(_canonical({k: v for k, v in record.items() if k != "hash"})).hexdigest()


def _jsonable(meta: Mapping) -> dict:
    """Meta as it will read back from disk, so the hash written equals the hash recomputed."""
    return json.loads(json.dumps(dict(meta), default=str))


def _last_line(fh) -> bytes:
    """The last non-empty line of a binary file opened for reading (seeks from the end)."""
    fh.seek(0, os.SEEK_END)
    end = fh.tell()
    pos, chunk, tail = end, 4096, b""
    while pos > 0:
        step = min(chunk, pos)
        pos -= step
        fh.seek(pos)
        tail = fh.read(step) + tail
        stripped = tail.rstrip(b"\n")
        if b"\n" in stripped:
            return stripped.rsplit(b"\n", 1)[1]
    return tail.rstrip(b"\n")


class TransitionLog:
    """Append-only JSONL log of :class:`TransitionRecord` s, hash-chained."""

    def __init__(self, path: str | os.PathLike) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()

    def append(self, record: TransitionRecord, *, kind: str = "transition") -> dict:
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {KINDS}")
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a+b") as fh:
                fcntl.flock(fh, fcntl.LOCK_EX)
                try:
                    last = _last_line(fh)
                    if last:
                        prev = json.loads(last)
                        seq, prev_hash = int(prev["seq"]) + 1, str(prev["hash"])
                    else:
                        seq, prev_hash = 1, GENESIS
                    row = {"seq": seq, "kind": kind, "machine": record.machine, "entity": record.entity,
                           "from": record.from_state, "to": record.to_state, "at": record.at,
                           "meta": _jsonable(record.meta), "prev_hash": prev_hash}
                    # Optional keys are written only when set, so records without them hash
                    # byte-for-byte as before and old logs keep verifying.
                    if record.event is not None:
                        row["event"] = record.event
                    if record.actor is not None:
                        row["actor"] = record.actor
                    row["hash"] = record_hash(row)
                    fh.seek(0, os.SEEK_END)
                    fh.write(_canonical(row) + b"\n")
                    fh.flush()
                    os.fsync(fh.fileno())
                finally:
                    fcntl.flock(fh, fcntl.LOCK_UN)
            return row

    def records(self) -> list[dict]:
        return read_records(self.path)


def read_records(path: str | os.PathLike) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


@dataclass
class VerifyResult:
    ok: bool
    count: int  # lines that verified before the first break (all of them when ok)
    line: int | None = None  # 1-based line number of the first broken link
    reason: str | None = None
    head: str = GENESIS  # hash of the last verified line


def verify(path: str | os.PathLike, machines: Mapping[str, Machine] | None = None) -> VerifyResult:
    """Recompute the chain; report the first broken link.

    With ``machines`` (name -> Machine) every accepted record is also checked against its
    table, and each entity's ``from`` must equal the ``to`` of its previous accepted record.
    """
    p = Path(path)
    if not p.exists():
        return VerifyResult(True, 0)
    prev_hash, prev_seq, count = GENESIS, 0, 0
    state: dict[tuple[str, str | None], str] = {}
    for number, raw in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
        problem = _check_line(raw, prev_hash, prev_seq, machines, state)
        if isinstance(problem, str):
            return VerifyResult(False, count, number, problem, prev_hash)
        prev_hash, prev_seq, count = problem["hash"], problem["seq"], count + 1
    return VerifyResult(True, count, head=prev_hash)


def _check_line(raw: str, prev_hash: str, prev_seq: int, machines: Mapping[str, Machine] | None,
                state: dict) -> dict | str:
    """The parsed record, or why this line breaks the chain."""
    if not raw.strip():
        return "blank line"
    try:
        row = json.loads(raw)
    except json.JSONDecodeError as exc:
        return f"not JSON: {exc.msg}"
    if not isinstance(row, dict) or "hash" not in row:
        return "not a record"
    if row.get("prev_hash") != prev_hash:
        return "prev_hash does not match the previous line (deleted, inserted or reordered)"
    if row.get("seq") != prev_seq + 1:
        return f"seq {row.get('seq')} after {prev_seq}"
    if record_hash(row) != row["hash"]:
        return "hash does not match the record (edited)"
    if machines is not None and row.get("kind") == "transition":
        machine = machines.get(row.get("machine"))
        if machine is None:
            return f"unknown machine {row.get('machine')!r}"
        key = (row["machine"], row.get("entity"))
        if row.get("from") != state.get(key):
            return f"from {row.get('from')!r} but the entity was {state.get(key)!r}"
        if not machine.legal(row.get("from"), row.get("to")):
            return f"illegal transition {row.get('from')} -> {row.get('to')}"
        state[key] = row["to"]
    return row


def replay(path: str | os.PathLike, machine: str | None = None) -> dict[str | None, str]:
    """Final state per entity from the accepted records (refusals change nothing)."""
    out: dict[str | None, str] = {}
    for row in read_records(path):
        if row.get("kind") != "transition" or (machine is not None and row.get("machine") != machine):
            continue
        out[row.get("entity")] = row["to"]
    return out


# ------------------------------------------------------------------ machines

WORKBENCH_RUN_MACHINE = Machine(
    name="workbench_run",
    states=("queued", "waiting_gpu", "running", "stopping", "done", "failed", "cancelled"),
    initial="queued",
    terminal=("done", "failed", "cancelled"),
    transitions={
        "queued": ("waiting_gpu", "running", "cancelled", "failed"),
        "waiting_gpu": ("running", "cancelled", "failed"),
        "running": ("stopping", "done", "failed", "cancelled"),
        "stopping": ("cancelled", "done", "failed"),
        "done": (),
        "failed": (),
        "cancelled": (),
    },
)

