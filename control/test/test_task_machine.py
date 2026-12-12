"""W3: TASK_MACHINE is equivalent to the old inline status table; update() is the one setter."""

from __future__ import annotations

import itertools
import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.core.fsm import Machine
from src.dashboard.overseer import tasks
from src.shared.errors import JobError

STATUSES = ("pending", "in_progress", "done", "rejected")
# Frozen copy of the table that update() checked inline before the conversion.
OLD_TRANSITIONS = {
    "pending": {"in_progress", "done", "rejected"},
    "in_progress": {"done", "rejected", "pending"},
    "done": {"pending"},
    "rejected": {"pending"},
}


def old_allows(current: str, new: str) -> bool:
    return new in OLD_TRANSITIONS.get(current, set())


def equivalence_mismatches(machine: Machine) -> list[tuple[str, str]]:
    """Every (from, to) pair of distinct statuses where the machine and the old table disagree."""
    return [(a, b) for a, b in itertools.permutations(STATUSES, 2)
            if machine.legal(a, b) != old_allows(a, b)]


class EquivalenceTests(unittest.TestCase):
    def test_every_pair_matches_the_old_table(self):
        for a, b in itertools.product(STATUSES, STATUSES):
            if a == b:
                continue  # a same-status write never reaches the table
            with self.subTest(frm=a, to=b):
                self.assertEqual(tasks.TASK_MACHINE.legal(a, b), old_allows(a, b))
        self.assertEqual(equivalence_mismatches(tasks.TASK_MACHINE), [])

    def test_states_and_terminals(self):
        self.assertEqual(tasks.TASK_MACHINE.states, frozenset(STATUSES))
        self.assertEqual(tasks.TASK_MACHINE.terminal, frozenset())
        self.assertEqual(tuple(tasks.STATUSES), STATUSES)

    def test_seeded_extra_edge_fails_the_equivalence_check(self):
        table = {s: set(t) for s, t in tasks.TASK_MACHINE.transitions.items()}
        table["done"].add("in_progress")
        seeded = Machine("task_board", STATUSES, "pending", (), table)
        self.assertEqual(equivalence_mismatches(seeded), [("done", "in_progress")])

    def test_seeded_missing_edge_fails_too(self):
        table = {s: set(t) for s, t in tasks.TASK_MACHINE.transitions.items()}
        table["pending"].discard("done")
        seeded = Machine("task_board", STATUSES, "pending", (), table)
        self.assertEqual(equivalence_mismatches(seeded), [("pending", "done")])


class StoreCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = Path(self._tmp.name)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(base / "data"), "ROGUE_PLAY_HOT": str(base / "hot")})
        env.start()
        self.addCleanup(env.stop)


class UpdateBehaviourTests(StoreCase):
    def test_illegal_move_message_and_status_unchanged(self):
        t = tasks.create("t", "d", created_by="test")
        tasks.update(t["id"], status="done")
        with self.assertRaises(JobError) as ctx:
            tasks.update(t["id"], status="in_progress")
        self.assertEqual(str(ctx.exception), "cannot move a done task to in_progress")
        self.assertEqual(tasks.get_task(t["id"])["status"], "done")

    def test_same_status_write_is_accepted(self):
        t = tasks.create("t", "d", created_by="test")
        self.assertEqual(tasks.update(t["id"], status="pending")["status"], "pending")

    def test_unknown_status_message_unchanged(self):
        t = tasks.create("t", "d", created_by="test")
        with self.assertRaises(JobError) as ctx:
            tasks.update(t["id"], status="bogus")
        self.assertEqual(str(ctx.exception), "status must be pending, in_progress, done or rejected")

    def test_update_applies_the_machine_not_a_copy(self):
        t = tasks.create("t", "d", created_by="test")
        table = {s: set(x) for s, x in tasks.TASK_MACHINE.transitions.items()}
        table["pending"].discard("done")
        with patch.object(tasks, "TASK_MACHINE", Machine("task_board", STATUSES, "pending", (), table)):
            with self.assertRaises(JobError):
                tasks.update(t["id"], status="done")


class RandomWalkTests(StoreCase):
    def _walk(self, rng: random.Random, steps: int) -> None:
        t = tasks.create("walk", "d", created_by="test")
        ident, status = t["id"], "pending"
        for _ in range(steps):
            new = rng.choice(STATUSES)
            legal = new == status or old_allows(status, new)
            if legal:
                row = tasks.update(ident, status=new)
                if status in ("done", "rejected") and new != status:
                    self.assertEqual(new, "pending")
                status = new
                self.assertEqual(row["status"], status)
            else:
                with self.assertRaises(JobError):
                    tasks.update(ident, status=new)
            self.assertEqual(tasks.get_task(ident)["status"], status)  # illegal left it alone

    def test_seeded_random_walk(self):
        for seed in range(5):
            with self.subTest(seed=seed):
                self._walk(random.Random(seed), 60)


try:
    from hypothesis import settings, strategies as st
    from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule
except ImportError:  # the repo .venv may lack hypothesis; the seeded walk above still runs
    st = None

if st is not None:

    class TaskBoardModel(RuleBasedStateMachine):
        def __init__(self) -> None:
            super().__init__()
            self._tmp = tempfile.TemporaryDirectory()
            base = Path(self._tmp.name)
            self._env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(base / "data"),
                                                "ROGUE_PLAY_HOT": str(base / "hot")})
            self._env.start()
            self.ident = tasks.create("model", "d", created_by="test")["id"]
            self.status = "pending"

        def teardown(self) -> None:
            self._env.stop()
            self._tmp.cleanup()

        @rule(new=st.sampled_from(STATUSES))
        def move(self, new: str) -> None:
            before = self.status
            try:
                row = tasks.update(self.ident, status=new)
            except JobError:
                self.assertFalse(new == before or old_allows(before, new), (before, new))
                return
            self.status = row["status"]
            if before in ("done", "rejected") and new != before:
                self.assertEqual(new, "pending")

        @invariant()
        def stored_status_matches_model(self) -> None:
            self.assertEqual(tasks.get_task(self.ident)["status"], self.status)

        def assertEqual(self, a, b, msg=None):
            assert a == b, msg or f"{a!r} != {b!r}"

        def assertFalse(self, a, msg=None):
            assert not a, msg

    TaskBoardModel.TestCase.settings = settings(max_examples=40, stateful_step_count=30, deadline=None)
    TestTaskBoardModel = TaskBoardModel.TestCase


if __name__ == "__main__":
    unittest.main()
