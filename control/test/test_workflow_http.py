"""Lane P7 over HTTP: overseer-only rows refuse a partner, and bodies serde would refuse are 400."""

from __future__ import annotations

import json

from support import ServerCase

from src.agents.store import open_hub, tasks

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
        # serde_json refuses such a literal while parsing, so the whole body is refused.
        message = "request body is not valid JSON: number out of range"
        cases = (
            ("/ca/budget", {"agent": "a", "limit": HUGE}),
            ("/ca/budget/usage", {"agent": "a", "amount": HUGE}),
            ("/ca/budget/consume", {"agent": "a", "amount": -HUGE}),
            ("/ca/budget/gate", {"args": {"agent": "a", "amount": HUGE, "objective": "o", "completed": "c",
                                          "missing": "m"}}),
            ("/ca/metrics", {"agent": "a", "tokens_used": HUGE}),
        )
        for path, body in cases:
            with self.subTest(path=path):
                status, _, answer = self.call("POST", path, body, token=self.overseer)
                self.assertEqual((status, answer), (400, {"error": message}))
        # A large value an f64 does hold is still a number.
        status, _, answer = self.call("POST", "/ca/budget", {"agent": "a", "limit": 10**30}, token=self.overseer)
        self.assertEqual(status, 200, answer)

    def create_raw(self, metadata: str, title: str = '"t"') -> tuple[int, object]:
        raw = ('{"args":{"title":%s,"workspace":null,"require_human_approval":false,'
               '"steps":[{"agent":"claude","instruction":"x","handoff_metadata":%s}]}}' % (title, metadata))
        status, _, answer = self.call("POST", "/ca/tasks", raw.encode(), token=self.overseer)
        return status, answer

    def test_literals_serde_refuses_create_no_task(self) -> None:
        # Python's json reads these; serde_json does not, so Tauri never created such a task.
        cases = (
            ('{"priority":NaN}', '"t"', "number out of range"),
            ('{"priority":Infinity}', '"t"', "number out of range"),
            ('{"priority":1e400}', '"t"', "number out of range"),
            ('{"priority":1%s}' % ("0" * 400), '"t"', "number out of range"),
            ('{"priority":1,"zz":-Infinity}', '"t"', "number out of range"),
            ('{"priority":1}', '"a\\ud800b"', "lone surrogate in a string"),
            ('{"reason":"r\\udc00"}', '"t"', "lone surrogate in a string"),
        )
        for metadata, title, reason in cases:
            with self.subTest(metadata=metadata, title=title):
                self.assertEqual(self.create_raw(metadata, title),
                                 (400, {"error": f"request body is not valid JSON: {reason}"}))
        with open_hub() as hub:
            self.assertEqual(tasks.list_tasks(hub), [])
        # A surrogate pair is one character, not a lone surrogate.
        status, answer = self.create_raw('{"reason":"\\ud83d\\ude00"}')
        self.assertEqual(status, 200, answer)
        self.assertEqual(answer["steps"][0]["handoff_metadata"], {"reason": "\U0001F600"})

    def test_metadata_integers_past_u64_are_stored_as_f64(self) -> None:
        status, answer = self.create_raw('{"priority":100000000000000000000000000000}')
        self.assertEqual(status, 200, answer)
        with open_hub() as hub:
            stored = hub.conn.execute("SELECT steps_json FROM tasks WHERE id = ?", (answer["id"],)).fetchone()[0]
        # serde_json writes the f64 through zmij: "1e+29", not the 30 digits.
        self.assertIn('"handoff_metadata":{"priority":1e+29}', stored)
        self.assertEqual(json.loads(stored)[0]["handoff_metadata"], {"priority": 1e29})
        # u64::MAX stays an integer; one more becomes an f64.
        status, answer = self.create_raw('{"priority":18446744073709551615}')
        self.assertEqual(answer["steps"][0]["handoff_metadata"], {"priority": 18446744073709551615})
        status, answer = self.create_raw('{"priority":18446744073709551616}')
        self.assertIsInstance(answer["steps"][0]["handoff_metadata"]["priority"], float)
        # And the task still advances (the audit re-validates the stored metadata).
        status, _, advanced = self.call("POST", "/ca/tasks/advance", {"id": answer["id"], "from": None, "note": None},
                                        token=self.overseer)
        self.assertEqual(status, 200, advanced)
