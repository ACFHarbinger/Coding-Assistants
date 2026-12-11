"""W2: optional ``event`` / ``actor`` on transition records, backward compatible."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from src.core.fsm import GENESIS, Machine, TransitionLog, TransitionRecord, record_hash, verify


def _toy() -> Machine:
    return Machine("toy", states=("a", "b", "c"), initial="a", terminal={"c"},
                   transitions={"a": {"b"}, "b": {"a", "c"}, "c": set()})


def _old_hash(row: dict) -> str:
    """The hashing as it was before event/actor existed, written out independently."""
    body = {k: v for k, v in row.items() if k != "hash"}
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _old_line(seq: int, prev: str, entity: str, src: str | None, dst: str) -> str:
    row = {"seq": seq, "kind": "transition", "machine": "toy", "entity": entity, "from": src,
           "to": dst, "at": 1.5, "meta": {"why": "old"}, "prev_hash": prev}
    row["hash"] = _old_hash(row)
    return json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class EventActorTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "log.jsonl"
        self.m = _toy()

    def _old_log(self) -> list[str]:
        lines, prev = [], GENESIS
        for seq, (src, dst) in enumerate([(None, "a"), ("a", "b"), ("b", "c")], start=1):
            line = _old_line(seq, prev, "e1", src, dst)
            prev = json.loads(line)["hash"]
            lines.append(line)
        return lines

    def test_hand_built_old_format_log_verifies(self):
        self.path.write_text("\n".join(self._old_log()) + "\n", encoding="utf-8")
        result = verify(self.path, machines={"toy": self.m})
        self.assertTrue(result.ok, result)
        self.assertEqual(result.count, 3)

    def test_new_writer_without_event_is_byte_identical_to_old_hashing(self):
        row = TransitionLog(self.path).append(TransitionRecord("toy", "e1", None, "a", 1.5, {"why": "old"}))
        self.assertNotIn("event", row)
        self.assertNotIn("actor", row)
        self.assertEqual(row["hash"], _old_hash(row))
        self.assertEqual(record_hash(row), _old_hash(row))

    def test_new_writer_can_continue_an_old_log(self):
        self.path.write_text("\n".join(self._old_log()) + "\n", encoding="utf-8")
        TransitionLog(self.path).append(self.m.advance(None, "a", entity="e2", event="create", actor="cli"))
        result = verify(self.path, machines={"toy": self.m})
        self.assertTrue(result.ok, result)
        self.assertEqual(result.count, 4)

    def test_log_with_event_and_actor_verifies(self):
        log = TransitionLog(self.path)
        log.append(self.m.advance(None, "a", entity="e1", event="create", actor="alice"))
        row = log.append(self.m.advance("a", "b", entity="e1", event="start", actor="bob", why="x"))
        self.assertEqual((row["event"], row["actor"]), ("start", "bob"))
        self.assertEqual(row["meta"], {"why": "x"})
        self.assertTrue(verify(self.path, machines={"toy": self.m}).ok)
        self.assertEqual(json.loads(self.path.read_text().splitlines()[1])["event"], "start")

    def test_event_alone_or_actor_alone_verifies(self):
        log = TransitionLog(self.path)
        log.append(TransitionRecord("toy", "e1", None, "a", 1.0, event="create"))
        log.append(TransitionRecord("toy", "e1", "a", "b", 2.0, actor="bob"))
        self.assertTrue(verify(self.path, machines={"toy": self.m}).ok)

    def test_tampering_with_event_breaks_the_chain_at_that_line(self):
        log = TransitionLog(self.path)
        for src, dst, ev in [(None, "a", "create"), ("a", "b", "start"), ("b", "c", "finish")]:
            log.append(self.m.advance(src, dst, entity="e1", event=ev, actor="bob"))
        lines = self.path.read_text().splitlines()
        row = json.loads(lines[1])
        row["event"] = "forged"
        lines[1] = json.dumps(row, sort_keys=True, separators=(",", ":"))
        self.path.write_text("\n".join(lines) + "\n")
        result = verify(self.path)
        self.assertFalse(result.ok)
        self.assertEqual((result.line, result.count), (2, 1))

    def test_adding_an_event_to_an_old_line_is_detected(self):
        lines = self._old_log()
        row = json.loads(lines[0])
        row["event"] = "sneaked"
        lines[0] = json.dumps(row, sort_keys=True, separators=(",", ":"))
        self.path.write_text("\n".join(lines) + "\n")
        result = verify(self.path)
        self.assertFalse(result.ok)
        self.assertEqual(result.line, 1)


if __name__ == "__main__":
    unittest.main()
