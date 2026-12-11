"""Lane P7: serde_json's number rules, and side-file failures that are ``io`` errors, not crashes."""

from __future__ import annotations

import math
import shutil
import unittest

from support import ServerCase, TempHome

from src.agents.store import open_hub, tasks
from src.agents.store.errors import StoreError
from src.agents.store.tasks_serde import SerdeError, serde_loads, serde_number, serde_value
from src.agents.store.tasks_steps import parse_step
from src.server import accounts


class SerdeNumberTest(unittest.TestCase):
    def test_integers_keep_u64_and_i64_then_become_f64(self) -> None:
        self.assertEqual(serde_number("18446744073709551615"), 2**64 - 1)
        self.assertEqual(serde_number("-9223372036854775808"), -(2**63))
        self.assertEqual(serde_number("18446744073709551616"), 1.8446744073709552e19)
        self.assertEqual(serde_number("-9223372036854775809"), -9.223372036854776e18)
        self.assertEqual(serde_number("1" + "0" * 29), 1e29)
        zero = serde_number("-0")
        self.assertIsInstance(zero, float)
        self.assertEqual(math.copysign(1.0, zero), -1.0)

    def test_floats_follow_f64_from_parts(self) -> None:
        for text, value in (("0.1", 0.1), ("1.5e3", 1500.0), ("-2E-2", -0.02), ("1e-400", 0.0), ("0e999999999999", 0.0),
                            ("1.7976931348623157e308", 1.7976931348623157e308)):
            with self.subTest(text=text):
                self.assertEqual(serde_number(text), value)
        # Only the leading digits that fit a u64 count; the rest just scale.
        self.assertEqual(serde_number("123456789012345678901234"), 12345678901234567890 * 1e4)

    def test_out_of_range_is_refused(self) -> None:
        for text in ("1e400", "-1e400", "1" + "0" * 400, "1e99999999999", "17976931348623159e292"):
            with self.subTest(text=text), self.assertRaises(SerdeError):
                serde_number(text)

    def test_values_and_text(self) -> None:
        self.assertEqual(serde_value({"a": [10**29, {"b": -1}], "c": "x"}), {"a": [1e29, {"b": -1}], "c": "x"})
        deep: list = []
        for _ in range(5000):  # deeper than any recursion would allow
            deep = [deep]
        serde_value({"d": deep})
        for bad in ({"n": float("nan")}, [float("-inf")], {"k\ud800": 1}, ["a\udfffb"], [10**400]):
            with self.subTest(bad=repr(bad)[:30]), self.assertRaises(SerdeError):
                serde_value(bad)
        self.assertEqual(serde_loads('{"x":"\\ud83d\\ude00","n":1e2}'), {"x": "\U0001F600", "n": 100.0})
        for text in ('"\\ud800"', "[NaN]", "1e400"):
            with self.subTest(text=text), self.assertRaises(SerdeError):
                serde_loads(text)


class SideFileTest(TempHome):
    def test_a_blocked_wake_dir_is_an_io_error(self) -> None:
        # store/tests/schedule_delivery.rs: replace the wake dir with a file; fs::write fails.
        with open_hub() as hub:
            task = tasks.create_task(hub, "t", None, [parse_step({"agent": "a", "instruction": "x"})], 4, False)
            wake_dir = hub.data_dir / "wake"
        shutil.rmtree(wake_dir)
        wake_dir.write_text("blocked", encoding="utf-8")
        with self.assertRaises(StoreError) as caught, open_hub() as hub:
            tasks.advance_task(hub, task["id"], None, None)
        self.assertEqual((caught.exception.kind, caught.exception.status), ("io", 500))


class BudgetFileHttpTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.overseer = accounts.bootstrap_overseer("cross")
        self.start()

    def test_a_nul_in_the_agent_id_is_an_io_error_not_a_crash(self) -> None:
        agent = "nul\u0000x"
        status, _, _ = self.call("POST", "/ca/budget", {"agent": agent, "limit": 3}, token=self.overseer)
        self.assertEqual(status, 200)
        calls = (
            ("/ca/budget/pause", {"args": {"agent": agent, "task": None, "objective": "o", "completed": "c",
                                           "missing": "m", "delegate_to": None}}),
            ("/ca/budget/shutdown", {"args": {"agent": agent, "task": None, "objective": "o", "reason": "r",
                                              "delegate_to": None}}),
        )
        for path, body in calls:
            with self.subTest(path=path):
                status, _, answer = self.call("POST", path, body, token=self.overseer)
                self.assertEqual(status, 500)
                self.assertTrue(answer["error"].startswith("io: "), answer)
