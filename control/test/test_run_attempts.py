"""W5: attempt model for benchmark and workbench runs."""

from __future__ import annotations

import random
import tempfile
import unittest
from pathlib import Path

from src.core import fsm_diagram
from src.core.fsm import Machine
from src.core.run_attempts import (
    EVENTS,
    NEEDS_CHECKER,
    RUN_ATTEMPT_MACHINE,
    STATES,
    AttemptRefused,
    RunAttempts,
)
from rp_host import HOST, needs_host

DOC = HOST / "docs" / "planning" / "state-machines.md"
OK = {"name": "checker", "passed": True}
BAD = {"name": "checker", "passed": False}


def table_problems(machine: Machine) -> list[str]:
    """Table properties; empty list means the table is clean."""
    out = []
    t = machine.transitions
    if t["done"] != frozenset({"invalidated"}):
        out.append(f"done must only move to invalidated, got {sorted(t['done'])}")
    for s in ("failed", "invalidated"):
        if t[s]:
            out.append(f"{s} must be terminal")
    if "done" in {tgt for s, ts in t.items() for tgt in ts if s != "running" and s != "unchecked"}:
        out.append("done reachable from a state other than running/unchecked")
    if "running" in {tgt for s, ts in t.items() for tgt in ts if s != "queued"}:
        out.append("running reachable from a state other than queued")
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "attempts.jsonl"
        self.s = RunAttempts(self.path)

    def lines(self) -> int:
        return len(self.s.log.records())

    def to_done(self, run="r"):
        a = self.s.new_attempt(run)
        self.s.apply(a, "start", actor="w")
        self.s.apply(a, "finish", actor="w", checker=OK)
        return a


class TableTests(Base):
    def test_clean_table(self):
        self.assertEqual(table_problems(RUN_ATTEMPT_MACHINE), [])

    def test_states_and_events_match_machine(self):
        self.assertEqual(set(STATES), set(RUN_ATTEMPT_MACHINE.states))
        for (src, _e), dst in EVENTS.items():
            self.assertTrue(RUN_ATTEMPT_MACHINE.legal(src, dst))
        self.assertEqual(set(RUN_ATTEMPT_MACHINE.edges()), {(s, d) for (s, _), d in EVENTS.items()})

    def test_seeded_done_to_running_fails_property(self):
        t = {s: set(ts) for s, ts in RUN_ATTEMPT_MACHINE.transitions.items()}
        t["done"].add("running")
        bad = Machine("bad", STATES, "queued", ("failed", "invalidated"), t)
        problems = table_problems(bad)
        self.assertTrue(problems)
        self.assertTrue(any("done must only move to invalidated" in p for p in problems))

    @needs_host("docs/planning/state-machines.md")
    def test_diagram_doc_matches(self):
        known = {**fsm_diagram.machines(), "RUN_ATTEMPT_MACHINE": RUN_ATTEMPT_MACHINE}
        self.assertEqual(fsm_diagram.stale_blocks(DOC.read_text(encoding="utf-8"), known), [])
        stale = DOC.read_text(encoding="utf-8").replace("queued --> running", "queued --> done", 1)
        self.assertEqual(fsm_diagram.stale_blocks(stale, known), ["RUN_ATTEMPT_MACHINE"])


class RuleTests(Base):
    def test_attempt_naming_and_rerun(self):
        a1 = self.s.new_attempt("bench/x")
        self.assertEqual(a1, "bench/x#1")
        with self.assertRaises(AttemptRefused):  # queued
            self.s.new_attempt("bench/x")
        self.s.apply(a1, "start")
        with self.assertRaises(AttemptRefused):  # running
            self.s.new_attempt("bench/x")
        self.s.apply(a1, "fail", reason="boom")
        a2 = self.s.new_attempt("bench/x")
        self.assertEqual(a2, "bench/x#2")
        self.assertEqual(self.s.replay(), {"bench/x#1": "failed", "bench/x#2": "queued"})

    def test_rerun_refused_for_done_and_unchecked_allowed_after_invalidate(self):
        a = self.to_done()
        with self.assertRaises(AttemptRefused):
            self.s.new_attempt("r")
        self.s.apply(a, "invalidate", reason="bad data")
        self.assertEqual(self.s.new_attempt("r"), "r#2")
        b = self.s.new_attempt("u")
        self.s.apply(b, "start")
        self.s.apply(b, "adopt")
        with self.assertRaises(AttemptRefused):
            self.s.new_attempt("u")

    def test_rerun_never_rewrites_old_attempt(self):
        a = self.s.new_attempt("r")
        self.s.apply(a, "start")
        self.s.apply(a, "fail", reason="x")
        before = self.s.log.records()
        self.s.new_attempt("r")
        self.assertEqual(self.s.log.records()[:len(before)], before)
        self.assertEqual(self.s.replay()[a], "failed")

    def test_terminal_states_take_no_events(self):
        a = self.s.new_attempt("r")
        self.s.apply(a, "fail")
        for ev in {e for _, e in EVENTS}:
            n = self.lines()
            with self.assertRaises(AttemptRefused):
                self.s.apply(a, ev, checker=OK, reason="r")
            self.assertEqual(self.lines(), n)
        b = self.to_done("d")
        self.s.apply(b, "invalidate", reason="r")
        for ev in {e for _, e in EVENTS}:
            with self.assertRaises(AttemptRefused):
                self.s.apply(b, ev, checker=OK, reason="r")

    def test_done_only_changes_to_invalidated(self):
        a = self.to_done()
        for ev in {e for _, e in EVENTS} - {"invalidate"}:
            with self.assertRaises(AttemptRefused):
                self.s.apply(a, ev, checker=OK, reason="r")
        self.assertEqual(self.s.replay()[a], "done")
        self.assertEqual(self.s.apply(a, "invalidate", reason="r"), "invalidated")

    def test_finish_without_passing_checker_refused_and_writes_nothing(self):
        a = self.s.new_attempt("r")
        self.s.apply(a, "start")
        n = self.lines()
        for ck in (None, {}, BAD, {"passed": "yes"}, {"passed": 1}):
            with self.assertRaises(AttemptRefused):
                self.s.apply(a, "finish", checker=ck)
        self.assertEqual(self.lines(), n)
        self.assertEqual(self.s.replay()[a], "running")

    def test_done_records_always_carry_passing_checker(self):
        self.to_done("a")
        b = self.s.new_attempt("b")
        self.s.apply(b, "start")
        self.s.apply(b, "adopt")
        self.s.apply(b, "confirm", checker=OK)
        for row in self.s.log.records():
            if row["to"] == "done":
                self.assertIn(row["event"], NEEDS_CHECKER)
                self.assertIs(row["meta"]["checker"]["passed"], True)

    def test_adopt_confirm_and_count(self):
        a = self.s.new_attempt("r")
        self.s.apply(a, "start")
        self.s.apply(a, "adopt", actor="adopter")
        self.assertEqual(self.s.replay()[a], "unchecked")
        self.assertEqual(self.s.count_done(), 0)
        with self.assertRaises(AttemptRefused):
            self.s.apply(a, "confirm", checker=BAD)
        self.assertEqual(self.s.count_done(), 0)
        self.s.apply(a, "confirm", checker=OK)
        self.assertEqual(self.s.count_done(), 1)

    def test_unchecked_can_be_invalidated_not_failed(self):
        a = self.s.new_attempt("r")
        self.s.apply(a, "start")
        self.s.apply(a, "adopt")
        with self.assertRaises(AttemptRefused):
            self.s.apply(a, "fail")
        with self.assertRaises(AttemptRefused):
            self.s.apply(a, "invalidate")  # no reason
        self.s.apply(a, "invalidate", reason="not trusted")
        self.assertEqual(self.s.count_done(), 0)

    def test_reason_required_and_recorded(self):
        a = self.s.new_attempt("r")
        self.s.apply(a, "start")
        for r in (None, "", "  "):
            with self.assertRaises(AttemptRefused):
                self.s.apply(a, "abandon", reason=r)
        self.s.apply(a, "abandon", actor="sweeper", reason="found running after crash")
        last = self.s.log.records()[-1]
        self.assertEqual((last["event"], last["actor"], last["meta"]["reason"]),
                         ("abandon", "sweeper", "found running after crash"))

    def test_skipped_done_run_writes_nothing(self):
        self.to_done("r")
        n = self.lines()
        self.assertTrue(self.s.is_done("r"))
        self.assertFalse(self.s.is_done("other"))
        self.assertEqual(self.lines(), n)

    def test_unknown_attempt_and_bad_id(self):
        with self.assertRaises(AttemptRefused):
            self.s.apply("r#1", "start")
        with self.assertRaises(AttemptRefused):
            self.s.apply("nohash", "start")
        self.assertEqual(self.lines(), 0)

    def test_event_not_in_table_refused(self):
        a = self.s.new_attempt("r")
        for ev in ("finish", "adopt", "confirm", "abandon", "invalidate", "bogus"):
            with self.assertRaises(AttemptRefused):
                self.s.apply(a, ev, checker=OK, reason="r")
        self.assertEqual(self.lines(), 1)


class CrashAndLogTests(Base):
    def test_crash_fixture_abandon_is_counted(self):
        a = self.s.new_attempt("crashy")
        self.s.apply(a, "start", actor="worker-1")  # worker dies, no owner remains
        self.assertEqual(self.s.replay()[a], "running")
        self.s.apply(a, "abandon", actor="recovery", reason="no owner after crash")
        self.assertEqual(self.s.replay()[a], "failed")
        self.assertEqual(self.s.count_done(), 0)
        self.assertEqual(self.s.new_attempt("crashy"), "crashy#2")
        failed = [r for r in self.s.log.records() if r["to"] == "failed"]
        self.assertEqual(len(failed), 1)

    def test_verify_after_mixed_sequence(self):
        self.to_done("a")
        b = self.s.new_attempt("b")
        self.s.apply(b, "start")
        self.s.apply(b, "adopt")
        self.s.apply(b, "confirm", checker=OK, actor="c")
        self.s.apply(b, "invalidate", reason="r")
        c = self.s.new_attempt("c")
        self.s.apply(c, "start")
        self.s.apply(c, "abandon", reason="crash")
        self.s.new_attempt("c")
        with self.assertRaises(AttemptRefused):
            self.s.apply(c, "start")  # refused: writes nothing
        res = self.s.verify()
        self.assertTrue(res.ok, res.reason)
        self.assertEqual(res.count, self.lines())

    def test_verify_detects_tamper(self):
        self.to_done("a")
        self.path.write_text(self.path.read_text().replace('"running"', '"queued"', 1))
        self.assertFalse(self.s.verify().ok)

    def test_reopen_replays_same_state(self):
        a = self.to_done("a")
        again = RunAttempts(self.path)
        self.assertEqual(again.replay(), {a: "done"})


class RandomWalkTests(Base):
    """Seeded random walk (checked against a plain model); Hypothesis version below."""

    EV = sorted({e for _, e in EVENTS})

    def test_walk(self):
        rng = random.Random(26)
        model: dict[str, str] = {}
        for _ in range(400):
            run = rng.choice("abc")
            if rng.random() < 0.2:
                try:
                    att = self.s.new_attempt(run)
                    model[att] = "queued"
                except AttemptRefused:
                    pass
                continue
            if not model:
                continue
            att = rng.choice(sorted(model))
            ev = rng.choice(self.EV)
            try:
                new = self.s.apply(att, ev, checker=rng.choice([OK, BAD, None]),
                                   reason=rng.choice(["why", None]))
                model[att] = new
            except AttemptRefused:
                pass
        self.assertEqual(self.s.replay(), model)
        self.assertEqual(self.s.count_done(), sum(v == "done" for v in model.values()))
        self.assertTrue(self.s.verify().ok)


try:
    from hypothesis import settings
    from hypothesis import strategies as st
    from hypothesis.stateful import RuleBasedStateMachine, invariant, rule
except ImportError:  # pragma: no cover
    st = None

if st is not None:

    class AttemptMachine(RuleBasedStateMachine):
        def __init__(self):
            super().__init__()
            self._tmp = tempfile.TemporaryDirectory()
            self.s = RunAttempts(Path(self._tmp.name) / "a.jsonl")
            self.model: dict[str, str] = {}

        def teardown(self):
            self._tmp.cleanup()

        @rule(run=st.sampled_from(["a", "b"]))
        def new(self, run):
            runs = [a for a in self.model if a.rpartition("#")[0] == run]
            latest = max(runs, key=lambda a: int(a.rpartition("#")[2]), default=None)
            allowed = latest is None or self.model[latest] in ("failed", "invalidated")
            try:
                att = self.s.new_attempt(run)
            except AttemptRefused:
                assert not allowed
                return
            assert allowed
            self.model[att] = "queued"

        @rule(ev=st.sampled_from(sorted({e for _, e in EVENTS} | {"bogus"})),
              ck=st.sampled_from([OK, BAD, None]), reason=st.sampled_from(["why", None]),
              pick=st.integers(0, 50))
        def event(self, ev, ck, reason, pick):
            if not self.model:
                return
            att = sorted(self.model)[pick % len(self.model)]
            before = len(self.s.log.records())
            nxt = EVENTS.get((self.model[att], ev))
            ok = nxt is not None and (ev not in NEEDS_CHECKER or ck is OK) \
                and (ev not in ("abandon", "invalidate") or reason)
            try:
                got = self.s.apply(att, ev, checker=ck, reason=reason)
            except AttemptRefused:
                assert not ok
                assert len(self.s.log.records()) == before
                return
            assert ok and got == nxt
            self.model[att] = got

        @invariant()
        def agrees(self):
            assert self.s.replay() == self.model
            assert self.s.count_done() == sum(v == "done" for v in self.model.values())
            assert self.s.verify().ok

    AttemptMachine.TestCase.settings = settings(max_examples=25, stateful_step_count=30, deadline=None)
    TestAttemptMachine = AttemptMachine.TestCase


if __name__ == "__main__":
    unittest.main()
