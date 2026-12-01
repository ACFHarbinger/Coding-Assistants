"""src.core.fsm: transition tables and the hash-chained transition log (verification L11).

unittest classes on tempfile dirs so both ``pytest`` and ``unittest discover`` collect them.
"""

from __future__ import annotations

import itertools
import json
import tempfile
import threading
import unittest
from pathlib import Path

from src.core.fsm import (
    GENESIS,
    IllegalTransition,
    Machine,
    TransitionLog,
    record_hash,
    replay,
    verify,
)
from src.dashboard.research_runs import _TERMINAL, LAUNCHER_FSM

EXPECTED_LAUNCHER_EDGES = {
    ("queued", "waiting_gpu"), ("queued", "cancelled"), ("queued", "failed"),
    ("waiting_gpu", "running"), ("waiting_gpu", "cancelled"), ("waiting_gpu", "failed"),
    ("running", "scoring"), ("running", "done"), ("running", "failed"), ("running", "cancelled"),
    ("scoring", "running"), ("scoring", "done"), ("scoring", "failed"), ("scoring", "cancelled"),
}


def _toy() -> Machine:
    return Machine("toy", states=("a", "b", "c"), initial="a", terminal={"c"},
                   transitions={"a": {"b"}, "b": {"a", "c"}, "c": set()})


class MachineTests(unittest.TestCase):
    def test_launcher_table_is_exactly_the_expected_edges(self):
        self.assertEqual(set(LAUNCHER_FSM.edges()), EXPECTED_LAUNCHER_EDGES)
        self.assertEqual(LAUNCHER_FSM.terminal, frozenset(_TERMINAL))
        self.assertEqual(LAUNCHER_FSM.initial, "queued")

    def test_every_legal_edge_is_accepted(self):
        for src, dst in LAUNCHER_FSM.edges():
            with self.subTest(edge=(src, dst)):
                rec = LAUNCHER_FSM.advance(src, dst, entity="j1", note="x")
                self.assertEqual((rec.from_state, rec.to_state, rec.entity), (src, dst, "j1"))
                self.assertEqual(rec.meta, {"note": "x"})
                self.assertEqual(rec.machine, "research_run")

    def test_every_other_pair_is_refused(self):
        legal = set(LAUNCHER_FSM.edges())
        for src, dst in itertools.product(sorted(LAUNCHER_FSM.states), repeat=2):
            if (src, dst) in legal:
                continue
            with self.subTest(pair=(src, dst)):
                with self.assertRaises(IllegalTransition) as ctx:
                    LAUNCHER_FSM.advance(src, dst)
                self.assertEqual((ctx.exception.current, ctx.exception.new), (src, dst))
        with self.assertRaises(IllegalTransition):
            LAUNCHER_FSM.advance("running", "no_such_state")

    def test_terminal_states_have_no_exits(self):
        for state in LAUNCHER_FSM.terminal:
            self.assertEqual(LAUNCHER_FSM.transitions[state], frozenset())
            for dst in LAUNCHER_FSM.states:
                self.assertFalse(LAUNCHER_FSM.legal(state, dst), (state, dst))

    def test_creation_only_into_initial(self):
        self.assertTrue(LAUNCHER_FSM.legal(None, "queued"))
        for state in LAUNCHER_FSM.states - {"queued"}:
            self.assertFalse(LAUNCHER_FSM.legal(None, state))

    def test_bad_tables_are_rejected(self):
        bad = [
            {"states": ("a", "b"), "initial": "z", "terminal": {"b"},
             "transitions": {"a": {"b"}, "b": set()}},
            {"states": ("a", "b"), "initial": "a", "terminal": {"b"},
             "transitions": {"a": {"b"}}},
            {"states": ("a", "b"), "initial": "a", "terminal": {"b"},
             "transitions": {"a": {"q"}, "b": set()}},
            {"states": ("a", "b"), "initial": "a", "terminal": {"b"},
             "transitions": {"a": {"a", "b"}, "b": set()}},
            {"states": ("a", "b"), "initial": "a", "terminal": {"b"},
             "transitions": {"a": {"b"}, "b": {"a"}}},
            {"states": ("a", "b"), "initial": "a", "terminal": set(),
             "transitions": {"a": {"b"}, "b": set()}},
        ]
        for kwargs in bad:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                Machine("bad", **kwargs)

    def test_mermaid_lists_every_edge(self):
        text = LAUNCHER_FSM.mermaid()
        self.assertTrue(text.startswith("stateDiagram-v2"))
        for src, dst in LAUNCHER_FSM.edges():
            self.assertIn(f"{src} --> {dst}", text)


class LogTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "sub" / "log.jsonl"
        self.log = TransitionLog(self.path)
        self.m = _toy()

    def _fill(self) -> list[dict]:
        rows = [self.log.append(self.m.advance(None, "a", entity="e1"))]
        rows.append(self.log.append(self.m.advance("a", "b", entity="e1", why="go")))
        rows.append(self.log.append(self.m.advance(None, "a", entity="e2")))
        rows.append(self.log.append(self.m.advance("b", "c", entity="e1")))
        return rows

    def _lines(self) -> list[str]:
        return self.path.read_text(encoding="utf-8").splitlines()

    def _write(self, lines: list[str]) -> None:
        self.path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")

    def test_nothing_on_disk_until_first_append(self):
        self.assertFalse(self.path.exists())
        self.assertTrue(verify(self.path).ok)
        self.assertEqual(replay(self.path), {})

    def test_records_chain_and_verify(self):
        rows = self._fill()
        self.assertEqual([r["seq"] for r in rows], [1, 2, 3, 4])
        self.assertEqual(rows[0]["prev_hash"], GENESIS)
        for prev, row in itertools.pairwise(rows):
            self.assertEqual(row["prev_hash"], prev["hash"])
        on_disk = [json.loads(line) for line in self._lines()]
        self.assertEqual(on_disk, rows)
        for row in on_disk:
            self.assertEqual(record_hash(row), row["hash"])
            self.assertEqual(set(row), {"seq", "kind", "machine", "entity", "from", "to", "at", "meta",
                                        "prev_hash", "hash"})
        self.assertEqual(on_disk[1]["meta"], {"why": "go"})
        result = verify(self.path, machines={"toy": self.m})
        self.assertTrue(result.ok, result)
        self.assertEqual((result.count, result.head), (4, rows[-1]["hash"]))
        self.assertEqual(replay(self.path), {"e1": "c", "e2": "a"})

    def test_a_new_log_object_continues_the_chain(self):
        rows = self._fill()
        row = TransitionLog(self.path).append(self.m.advance("a", "b", entity="e2"))
        self.assertEqual((row["seq"], row["prev_hash"]), (5, rows[-1]["hash"]))
        self.assertTrue(verify(self.path).ok)

    def test_edited_line_is_detected(self):
        self._fill()
        lines = self._lines()
        row = json.loads(lines[1])
        row["to"] = "c"
        lines[1] = json.dumps(row)
        self._write(lines)
        result = verify(self.path)
        self.assertFalse(result.ok)
        self.assertEqual((result.line, result.count), (2, 1))
        self.assertIn("edited", result.reason)

    def test_edited_and_rehashed_line_breaks_the_next_link(self):
        self._fill()
        lines = self._lines()
        row = json.loads(lines[1])
        row["meta"] = {"why": "forged"}
        row["hash"] = record_hash(row)
        lines[1] = json.dumps(row)
        self._write(lines)
        result = verify(self.path)
        self.assertFalse(result.ok)
        self.assertEqual(result.line, 3)

    def test_deleted_line_is_detected(self):
        self._fill()
        lines = self._lines()
        del lines[1]
        self._write(lines)
        result = verify(self.path)
        self.assertFalse(result.ok)
        self.assertEqual(result.line, 2)
        self.assertIn("prev_hash", result.reason)

    def test_reordered_lines_are_detected(self):
        self._fill()
        lines = self._lines()
        lines[1], lines[2] = lines[2], lines[1]
        self._write(lines)
        result = verify(self.path)
        self.assertFalse(result.ok)
        self.assertEqual(result.line, 2)

    def test_garbage_line_is_detected(self):
        self._fill()
        self._write([*self._lines()[:2], "not json", *self._lines()[2:]])
        result = verify(self.path)
        self.assertFalse(result.ok)
        self.assertEqual(result.line, 3)

    def test_verify_with_machines_checks_table_and_continuity(self):
        self.log.append(self.m.advance(None, "a", entity="e1"))
        # A record that skips a state: legal edge b->c, but e1 is in a.
        from src.core.fsm import TransitionRecord
        self.log.append(TransitionRecord("toy", "e1", "b", "c", 0.0))
        self.assertTrue(verify(self.path).ok)  # the chain itself is intact
        result = verify(self.path, machines={"toy": self.m})
        self.assertFalse(result.ok)
        self.assertEqual(result.line, 2)

    def test_refused_records_chain_but_do_not_replay(self):
        from src.core.fsm import TransitionRecord
        self.log.append(self.m.advance(None, "a", entity="e1"))
        self.log.append(TransitionRecord("toy", "e1", "a", "c", 0.0, {"reason": "illegal"}), kind="refused")
        self.assertTrue(verify(self.path, machines={"toy": self.m}).ok)
        self.assertEqual(replay(self.path), {"e1": "a"})
        with self.assertRaises(ValueError):
            self.log.append(self.m.advance("a", "b"), kind="bogus")

    def test_concurrent_appends_keep_one_chain(self):
        logs = [TransitionLog(self.path) for _ in range(2)]  # two objects: the file lock matters

        def worker(i: int) -> None:
            for n in range(25):
                logs[i % 2].append(self.m.advance(None, "a", entity=f"t{i}-{n}"))

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        result = verify(self.path, machines={"toy": self.m})
        self.assertTrue(result.ok, result)
        self.assertEqual(result.count, 150)


if __name__ == "__main__":
    unittest.main()
