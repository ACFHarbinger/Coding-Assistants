"""Route-level checks that HTTP can no longer reach, because the server refuses such bodies first
(serde-strict parsing). The CLI and other in-process callers still reach them, so test directly."""

from __future__ import annotations

import math
import unittest

from src.agents.routes import _p6_body
from src.agents.store.errors import StoreError
from src.agents.store.schedule import budget_from_json
from src.shared.errors import JobError


class DirectChecksTest(unittest.TestCase):
    def test_non_finite_budgets_are_refused(self) -> None:
        for value in (math.nan, math.inf, -math.inf):
            with self.subTest(value=value):
                with self.assertRaises(StoreError) as caught:
                    budget_from_json({"credit_allowance": value})
                self.assertIn("credit_allowance must be a finite number or null", str(caught.exception))
                with self.assertRaises(StoreError) as caught:
                    budget_from_json({"credit_spent": value})
                self.assertIn("credit_spent must be a finite number", str(caught.exception))

    def test_lone_surrogates_are_refused(self) -> None:
        with self.assertRaises(JobError) as caught:
            _p6_body.text({"target": "a\ud800"}, "target")
        self.assertEqual(str(caught.exception), "target must be valid Unicode")
        self.assertEqual(_p6_body.text({"target": "a\U0001F600"}, "target"), "a\U0001F600")


if __name__ == "__main__":
    unittest.main()
