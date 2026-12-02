"""Attempt model for benchmark and workbench runs (verification roadmap W5).

The entity is an *attempt* ``<run>#<n>``. A rerun is a new attempt and never rewrites an
old one. States: queued, running, unchecked, done, failed, invalidated. ``done`` always
carries a passing checker record; ``unchecked`` is a run that ended with exit 0 and no
checker, and is never counted as done. ``failed`` and ``invalidated`` are terminal;
``done`` only moves to ``invalidated``.

The fsm ``Machine`` is a state->state table, so the (state, event) pairs live in
``EVENTS`` here; :meth:`RunAttempts.apply` rejects a missing pair, then advances the
Machine, then appends one record (with ``event`` and ``actor``) to a ``TransitionLog``.
A refused call raises and writes nothing. A run that is already done being skipped is
not an event and is never logged (see :meth:`RunAttempts.is_done`).
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from src.core.fsm import IllegalTransition, Machine, TransitionLog, VerifyResult, verify

STATES = ("queued", "running", "unchecked", "done", "failed", "invalidated")
TERMINAL = ("failed", "invalidated")

# (state, event) -> next state. The single source of truth for the Machine table.
EVENTS: dict[tuple[str, str], str] = {
    ("queued", "start"): "running",
    ("queued", "fail"): "failed",
    ("running", "finish"): "done",
    ("running", "adopt"): "unchecked",
    ("running", "fail"): "failed",
    ("running", "abandon"): "failed",
    ("unchecked", "confirm"): "done",
    ("unchecked", "invalidate"): "invalidated",
    ("done", "invalidate"): "invalidated",
}
NEEDS_CHECKER = frozenset({"finish", "confirm"})
NEEDS_REASON = frozenset({"abandon", "invalidate"})
CREATE_EVENT = "new_attempt"
# new_attempt is allowed when the run has no attempt or the latest is one of these.
RERUNNABLE = frozenset({"failed", "invalidated"})


def _table() -> dict[str, set[str]]:
    table: dict[str, set[str]] = {s: set() for s in STATES}
    for (src, _event), dst in EVENTS.items():
        table[src].add(dst)
    return table


RUN_ATTEMPT_MACHINE = Machine("run_attempt", STATES, "queued", TERMINAL, _table())


class AttemptRefused(ValueError):
    """The event was refused; nothing was written."""


def attempt_id(run: str, n: int) -> str:
    return f"{run}#{n}"


def split_attempt(attempt: str) -> tuple[str, int]:
    run, _, n = attempt.rpartition("#")
    if not run or not n.isdigit():
        raise AttemptRefused(f"not an attempt id: {attempt!r}")
    return run, int(n)


def passing(checker: Mapping | None) -> bool:
    """A checker record passes when it is a mapping with ``passed`` exactly True."""
    return isinstance(checker, Mapping) and checker.get("passed") is True


class RunAttempts:
    """Attempt store over a hash-chained :class:`TransitionLog` file."""

    def __init__(self, path: str | os.PathLike) -> None:
        self.log = TransitionLog(path)
        self.machine = RUN_ATTEMPT_MACHINE

    # ------------------------------------------------------------ reading
    def replay(self) -> dict[str, str]:
        """Current state per attempt from the accepted records."""
        out: dict[str, str] = {}
        for row in self.log.records():
            if row.get("kind") == "transition" and row.get("machine") == self.machine.name:
                out[row["entity"]] = row["to"]
        return out

    def attempts(self, run: str) -> list[str]:
        """Attempt ids of ``run`` ordered by n."""
        found = [a for a in self.replay() if split_attempt(a)[0] == run]
        return sorted(found, key=lambda a: split_attempt(a)[1])

    def latest(self, run: str) -> str | None:
        a = self.attempts(run)
        return a[-1] if a else None

    def is_done(self, run: str) -> bool:
        """True when the latest attempt is done: the caller skips the run and logs nothing."""
        latest = self.latest(run)
        return latest is not None and self.replay()[latest] == "done"

    def count_done(self) -> int:
        """Attempts in ``done``; ``unchecked`` is never counted."""
        return sum(1 for s in self.replay().values() if s == "done")

    def verify(self) -> VerifyResult:
        return verify(self.log.path, {self.machine.name: self.machine})

    # ------------------------------------------------------------ writing
    def new_attempt(self, run: str, *, actor: str | None = None) -> str:
        if not run:
            raise AttemptRefused("empty run name")
        latest = self.latest(run)
        if latest is not None and self.replay()[latest] not in RERUNNABLE:
            raise AttemptRefused(f"{run}: latest attempt {latest} is {self.replay()[latest]}; "
                                 "a new attempt needs none or a failed/invalidated latest")
        n = split_attempt(latest)[1] + 1 if latest else 1
        attempt = attempt_id(run, n)
        rec = self.machine.advance(None, "queued", entity=attempt, event=CREATE_EVENT, actor=actor)
        self.log.append(rec)
        return attempt

    def apply(self, attempt: str, event: str, *, actor: str | None = None,
              checker: Mapping | None = None, reason: str | None = None) -> str:
        """Apply ``event`` to ``attempt``; return the new state. Raises and writes nothing if refused."""
        split_attempt(attempt)
        current = self.replay().get(attempt)
        if current is None:
            raise AttemptRefused(f"unknown attempt {attempt}")
        target = EVENTS.get((current, event))
        if target is None:
            raise AttemptRefused(f"{attempt}: event {event!r} is not allowed from {current}")
        if event in NEEDS_CHECKER and not passing(checker):
            raise AttemptRefused(f"{attempt}: {event} needs a passing checker record")
        if event in NEEDS_REASON and not (reason and reason.strip()):
            raise AttemptRefused(f"{attempt}: {event} needs a reason")
        meta: dict = {}
        if checker is not None and event in NEEDS_CHECKER:
            meta["checker"] = dict(checker)
        if reason:
            meta["reason"] = reason
        try:
            rec = self.machine.advance(current, target, entity=attempt, event=event, actor=actor, **meta)
        except IllegalTransition as exc:  # table and EVENTS disagree
            raise AttemptRefused(str(exc)) from exc
        self.log.append(rec)
        return target
