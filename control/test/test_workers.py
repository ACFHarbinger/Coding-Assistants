"""The worker protocol, against the echo worker."""

from __future__ import annotations

import io
import json
import unittest

from src.agents import workers
from src.agents.workers.protocol import serve
from src.shared.errors import JobError
from support import TempHome


class WorkerTest(TempHome):
    def setUp(self) -> None:
        super().setUp()
        self.worker = workers.Worker("echo")
        self.addCleanup(self.worker.stop)

    def test_round_trip_keeps_unicode(self) -> None:
        value = {"text": "café ✓", "n": [1, 2.5, None, True]}
        self.assertEqual(self.worker.call("echo", value), value)

    def test_one_process_serves_many_calls(self) -> None:
        first = self.worker.call("pid")
        self.assertEqual(self.worker.call("pid"), first)

    def test_error_reply_becomes_job_error(self) -> None:
        with self.assertRaises(JobError) as caught:
            self.worker.call("fail", "nope")
        self.assertEqual((str(caught.exception), caught.exception.status), ("nope", 422))

    def test_exception_hides_its_message(self) -> None:
        with self.assertRaises(JobError) as caught:
            self.worker.call("crash")
        self.assertEqual(caught.exception.status, 500)
        self.assertNotIn("/secret/path", str(caught.exception))
        log = (self.home / "control" / "workers" / "echo.log").read_text()
        self.assertIn("boom at /secret/path", log)

    def test_unknown_method_is_404(self) -> None:
        with self.assertRaises(JobError) as caught:
            self.worker.call("nowhere")
        self.assertEqual(caught.exception.status, 404)

    def test_non_json_result_is_500(self) -> None:
        with self.assertRaises(JobError) as caught:
            self.worker.call("nan")
        self.assertEqual(caught.exception.status, 500)
        self.assertEqual(self.worker.call("echo", 1), 1)

    def test_timeout_kills_and_the_next_call_restarts(self) -> None:
        first = self.worker.call("pid")
        with self.assertRaises(JobError) as caught:
            self.worker.call("sleep", 5, timeout=0.3)
        self.assertEqual(caught.exception.status, 504)
        self.assertNotEqual(self.worker.call("pid"), first)

    def test_exit_is_503_then_restarts(self) -> None:
        with self.assertRaises(JobError) as caught:
            self.worker.call("exit")
        self.assertEqual(caught.exception.status, 503)
        self.assertEqual(self.worker.call("echo", "back"), "back")

    def test_bad_name_is_refused(self) -> None:
        for name in ("../x", "Echo", "", "a" * 40):
            with self.assertRaises(ValueError):
                workers.Worker(name)


class ProtocolTest(unittest.TestCase):
    def run_lines(self, *lines: str) -> list[dict]:
        out = io.StringIO()
        serve({"echo": lambda params: params}, io.StringIO("".join(line + "\n" for line in lines)), out)
        return [json.loads(line) for line in out.getvalue().splitlines()]

    def test_bad_requests_get_replies(self) -> None:
        replies = self.run_lines("not json", "[1]", '{"id": 7}', "", '{"id": 8, "method": "echo", "params": 2}')
        self.assertEqual([r.get("id") for r in replies], [None, None, 7, 8])
        self.assertEqual([r["error"]["status"] for r in replies[:3]], [400, 400, 400])
        self.assertEqual(replies[3], {"id": 8, "result": 2})


if __name__ == "__main__":
    unittest.main()
