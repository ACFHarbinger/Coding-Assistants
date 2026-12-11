"""Lane P7 over HTTP: overseer-only rows refuse a partner, and number bodies never 500."""

from __future__ import annotations

from support import ServerCase

from src.server import accounts

OVERSEER_CALLS = (
    ("POST", "/ca/budget", {"agent": "claude", "limit": 5}),
    ("POST", "/ca/budget/resume", {"agent": "claude"}),
    ("GET", "/ca/scorecard", None),
)
HUGE = 10**400  # an int no f64 holds


class WorkflowHttpTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.overseer = accounts.bootstrap_overseer("cross")
        self.partner = accounts.save_account("pat", "partner")["token"]
        self.start()

    def test_overseer_rows_are_403_for_a_partner(self) -> None:
        for method, path, body in OVERSEER_CALLS:
            with self.subTest(method=method, path=path):
                status, _, answer = self.call(method, path, body, token=self.partner)
                self.assertEqual((status, answer), (403, {"error": "overseer role required"}))
                status, _, _ = self.call(method, path, body, token=self.overseer)
                self.assertEqual(status, 200)
        # The same family's ANY rows stay open to a partner.
        self.assertEqual(self.call("GET", "/ca/budget?agent=claude", token=self.partner)[0], 200)

    def test_out_of_range_numbers_are_400_not_500(self) -> None:
        cases = (
            ("/ca/budget", {"agent": "a", "limit": HUGE}, "limit must be a number"),
            ("/ca/budget/usage", {"agent": "a", "amount": HUGE}, "amount must be a number"),
            ("/ca/budget/consume", {"agent": "a", "amount": -HUGE}, "amount must be a number"),
            ("/ca/budget/gate", {"args": {"agent": "a", "amount": HUGE, "objective": "o", "completed": "c",
                                          "missing": "m"}}, "args.amount must be a number or null"),
        )
        for path, body, message in cases:
            with self.subTest(path=path):
                status, _, answer = self.call("POST", path, body, token=self.overseer)
                self.assertEqual((status, answer), (400, {"error": message}))
        # A large value an f64 does hold is still a number.
        status, _, answer = self.call("POST", "/ca/budget", {"agent": "a", "limit": 10**30}, token=self.overseer)
        self.assertEqual(status, 200, answer)
